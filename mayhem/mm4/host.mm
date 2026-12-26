// Only the render window is moved. Never move other apps or fall back to the primary screen.
#import <Cocoa/Cocoa.h>
#import <IOKit/IOKitLib.h>
#include <atomic>
#include <mach/mach.h>
#include <sys/sysctl.h>
#include <libproc.h>

static NSScreen* sidecar() {
    for (NSScreen* screen in NSScreen.screens)
        if ([screen.localizedName localizedCaseInsensitiveContainsString:@"Sidecar"]) return screen;
    return nil;
}

static std::atomic<int> visible{-1};
extern "C" int is_tiled() { return visible.load(); }

extern "C" void tile(int i) {
    dispatch_async(dispatch_get_main_queue(), ^{
        NSString* label = [NSString stringWithFormat:@"MM-4 Worker %d",i+1];
        [NSTimer scheduledTimerWithTimeInterval:0.20 repeats:YES block:^(NSTimer*) {
            NSWindow* w = nil;
            for (NSWindow* c in NSApp.windows)
                if (c.visible && !c.miniaturized && (c.styleMask & NSWindowStyleMaskTitled) &&
                    c.frame.size.width>=240 && (!w || w.frame.size.width<c.frame.size.width)) w=c;
            NSScreen* screen=sidecar();
            if (!w || !screen) { visible.store(0); return; }
            NSRect area=screen.visibleFrame;
            CGFloat width=floor(area.size.width/4), height=floor(area.size.height/3);
            NSRect f=NSMakeRect(area.origin.x+width*(i%4), NSMaxY(area)-height*(1+i/4),width,height);
            if (!NSEqualRects(w.frame,f)) [w setFrame:f display:YES];
            if (![w.subtitle isEqualToString:label]) w.subtitle=label;
            if (![w.title hasPrefix:label]) w.title=label;
            if (w.level!=NSFloatingWindowLevel) w.level=NSFloatingWindowLevel;
            bool ok = w.screen==screen && fabs(w.frame.origin.x-f.origin.x)<2 &&
                fabs(w.frame.origin.y-f.origin.y)<2 && fabs(w.frame.size.width-width)<2 &&
                fabs(w.frame.size.height-height)<2 && (w.occlusionState & NSWindowOcclusionStateVisible);
            if (visible.exchange(ok)!=ok)
                fprintf(stderr,"MM4_TILE %d %d %.0f %.0f %.0f %.0f\n",i+1,ok,w.frame.origin.x,
                    w.frame.origin.y,w.frame.size.width,w.frame.size.height);
        }];
    });
}

extern "C" int sample_host(uint64_t* s) {
    @autoreleasepool {
        static auto gpu=IOServiceGetMatchingService(kIOMainPortDefault,IOServiceMatching("AGXAccelerator"));
        NSDictionary* stats=gpu ? CFBridgingRelease(IORegistryEntryCreateCFProperty(
            gpu,CFSTR("PerformanceStatistics"),kCFAllocatorDefault,0)) : nil;
        NSNumber* busy=stats[@"Device Utilization %"];
        if (!busy || !sidecar()) return 0;
        s[0]=busy.unsignedLongLongValue;
        s[1]=NSProcessInfo.processInfo.thermalState;
        int pressure=0;
        size_t size=sizeof(pressure);
        if (sysctlbyname("kern.memorystatus_vm_pressure_level",&pressure,&size,nullptr,0)) return 0;
        s[2]=pressure;
        struct xsw_usage swap;
        size=sizeof(swap);
        if (sysctlbyname("vm.swapusage",&swap,&size,nullptr,0)) return 0;
        s[3]=swap.xsu_used;
        vm_statistics64_data_t vm;
        mach_msg_type_number_t count=HOST_VM_INFO64_COUNT;
        static mach_port_t host=mach_host_self();
        if(host_statistics64(host,HOST_VM_INFO64,(host_info64_t)&vm,&count)!=KERN_SUCCESS) return 0;
        s[4]=vm.swapouts*vm_kernel_page_size;
        s[5]=uint64_t(vm.compressor_page_count)*vm_kernel_page_size;
        host_cpu_load_info_data_t cpu;
        count=HOST_CPU_LOAD_INFO_COUNT;
        if(host_statistics(host,HOST_CPU_LOAD_INFO,(host_info_t)&cpu,&count)!=KERN_SUCCESS) return 0;
        s[6]=cpu.cpu_ticks[CPU_STATE_USER]+cpu.cpu_ticks[CPU_STATE_SYSTEM]+cpu.cpu_ticks[CPU_STATE_NICE];
        s[7]=s[6]+cpu.cpu_ticks[CPU_STATE_IDLE];
        return 1;
    }
}

extern "C" int process_sample(int pid, uint64_t* s) {
    struct rusage_info_v2 r;
    if(proc_pid_rusage(pid,RUSAGE_INFO_V2,(rusage_info_t*)&r)) return 0;
    s[0]=r.ri_user_time+r.ri_system_time;
    s[1]=r.ri_phys_footprint;
    return 1;
}
