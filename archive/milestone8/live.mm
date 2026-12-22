// This is a single-session CPython extension. Only the Felk callback owns tracking state.
#include <Python.h>
#include <optional>
#include <mutex>
#include <condition_variable>
#include <atomic>
#import <Cocoa/Cocoa.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#import <IOKit/IOKitLib.h>
#include "frozen.inc"

namespace {
using ID = unsigned long long;
std::optional<Engine<true,true>> engine;
Track track;
ID lastFrame=0, lastTicks=0, lastVI=0;
struct Mark {
    const char *phase="idle", *source="abstain";
    float x=NAN, y=NAN, diameter=NAN;
    double us=0;
    bool valid() const {return std::isfinite(x);}
};
Mark lastMark;
CGPoint trail[12];
int points=0;

void clearTrack() {
    engine.reset();
    points=0;
}
Mark process(const RGB& rgb, int x, int y) {
    Mark m;
    const double start=CACurrentMediaTime();
    if(x>=0) {
        clearTrack();
        if(x<R || x>=W-R || y<R || y>=H-R ||
           !engine.emplace(rgb,x,y).dic.init(rgb,x,y)) {
            engine.reset();
            m.phase="bad seed";
        } else {
            track=Track{{float(x),float(y)},{},{}};
            m={"tracking","seed",float(x),float(y)};
        }
    } else if(engine) {
        auto r=engine->update(rgb,track);
        m.phase=track.phase();
        if(r.output) {
            m.source=r.source; m.x=r.x; m.y=r.y;
            if(!strcmp(r.source,"reinit")) points=0;
        }
    }
    m.us=1e6*(CACurrentMediaTime()-start);
    if(m.valid()) {
        m.diameter=2*seedRadius*track.last.scale;
        if(points==12) {
            std::memmove(trail,trail+1,11*sizeof(CGPoint));
            --points;
        }
        trail[points++]={m.x+.5,H-m.y-.5};
    } else points=0;
    return m;
}

// Write once to shared Metal storage. The incoming PyBytes is never modified.
void composite(CGContextRef g,const RGB& rgb,ID fid,const Mark& m) {
    auto* __restrict dst=static_cast<unsigned char*>(CGBitmapContextGetData(g));
    for(int y=0;y<H;++y) for(int x=0;x<W;++x) {
        const auto& p=rgb.p[y][x];
        *dst++=p[2]; *dst++=p[1]; *dst++=p[0]; *dst++=255;
    }
    const bool pred=!strcmp(m.source,"verified");
    const CGFloat r=pred ? 1.0:.15, b=pred ? .22:1.0;
    if(m.valid()) {
        CGPoint p=trail[points-1];
        CGFloat rad=m.diameter*.5;
        for(int pass=0;pass<2;pass++) {
            if(pass) CGContextSetRGBStrokeColor(g,r,.94,b,.98);
            else CGContextSetRGBStrokeColor(g,.015,.035,.06,.92);
            CGContextSetLineWidth(g,pass ? 1.35:3.35);
            if(points>1) {
                CGContextAddLines(g,trail,points);
                CGContextStrokePath(g);
            }
            CGContextStrokeEllipseInRect(g,CGRectMake(p.x-rad,p.y-rad,rad*2,rad*2));
        }
        CGContextSetRGBFillColor(g,r,.94,b,1);
        CGContextFillEllipseInRect(g,CGRectMake(p.x-1,p.y-1,2,2));
    }
    CGContextSetRGBFillColor(g,.025,.056,.10,.89);
    CGContextFillRect(g,CGRectMake(0,H-26,W,26));
    char label[128];
    if(m.valid())
        snprintf(label,sizeof(label),"#%llu   %s / %s    D %.1f px    %.3f ms",fid,m.phase,m.source,m.diameter,m.us*.001);
    else if(!strcmp(m.phase,"select"))
        snprintf(label,sizeof(label),"#%llu   Select ball center   /   Right-click to cancel   /   10 s",fid);
    else
        snprintf(label,sizeof(label),"#%llu   %s / abstain    %.3f ms    Click to seed",fid,m.phase,m.us*.001);
    static CTFontRef font=CTFontCreateWithName(CFSTR("Menlo-Bold"),13,nullptr);
    UniChar chars[128]; CGGlyph glyphs[128]; CGPoint positions[128];
    int n=int(strlen(label));
    for(int i=0;i<n;++i) {chars[i]=label[i]; positions[i]={10.+i*7.85,H-18.};}
    CTFontGetGlyphsForCharacters(font,chars,glyphs,n);
    CGContextSetRGBFillColor(g,m.valid()?r:1,.94,m.valid()?b:.83,1);
    CTFontDrawGlyphs(font,glyphs,positions,n,g);
}
CGContextRef context(void* bytes) {
    auto color=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    auto g=CGBitmapContextCreate(bytes,W,H,8,4*W,color,
        uint32_t(kCGBitmapByteOrder32Little)|uint32_t(kCGImageAlphaPremultipliedFirst));
    CGColorSpaceRelease(color);
    return g;
}

// Only the native main thread handles pointer events. Accept a selection only
// after the GPU completed this exact frame. Sidecar can omit presentation times.
std::mutex input;
std::condition_variable changed;
enum Input {idle, arm, holding, picked, cancel};
Input action=idle;
ID selectID=0;
int pickX=0, pickY=0;
std::atomic<ID> completed{0};
std::atomic<double> lastComplete{0};
std::atomic<bool> ready{false};
void click(int x,int y,bool right) {
    std::lock_guard lock(input);
    if(right) action=cancel;
    else if(action==holding && completed==selectID && CACurrentMediaTime()-lastComplete>.08) {
        if(x<R || y<R || x>=W-R || y>=H-R) return;
        pickX=x; pickY=y; action=picked;
    } else if(action==idle) action=arm;
    changed.notify_one();
}

NSPanel* panel;
CAMetalLayer* surface;
id<MTLCommandQueue> queue;
dispatch_queue_t submit;
struct Buffer {
    id<MTLBuffer> storage;
    CGContextRef g;
    std::atomic<bool> busy{false};
    double enqueued;
    ID fid;
    int index;
} slots[2];
std::mutex pool;
Buffer* pending=nullptr;
struct Timing {double present=0,gpu=0,completed=0,handler=0;};
Timing samples[512];
std::mutex timing;
} // namespace

@interface TennisView : NSView
@end
@implementation TennisView
-(BOOL)isFlipped {return YES;}
-(BOOL)acceptsFirstMouse:(NSEvent*)event {return YES;}
-(void)mouseDown:(NSEvent*)event {
    NSPoint p=[self convertPoint:event.locationInWindow fromView:nil];
    click(int(p.x*W/self.bounds.size.width),int(p.y*H/self.bounds.size.height),false);
}
-(void)rightMouseDown:(NSEvent*)event {click(0,0,true);}
@end

namespace {
PyObject* start(PyObject*,PyObject*) {
    dispatch_async(dispatch_get_main_queue(), ^{
        if(panel) return;
        NSRect screen=NSScreen.mainScreen.visibleFrame;
        NSRect rect=NSMakeRect(NSMaxX(screen)-W-16,NSMaxY(screen)-H-52,W,H);
        panel=[[NSPanel alloc] initWithContentRect:rect styleMask:
            NSWindowStyleMaskTitled|NSWindowStyleMaskNonactivatingPanel
            backing:NSBackingStoreBuffered defer:NO];
        panel.title=@"Tennis   |   Click to freeze and seed    ·    Right-click to reset";
        panel.level=NSFloatingWindowLevel;
        panel.collectionBehavior=NSWindowCollectionBehaviorCanJoinAllSpaces|NSWindowCollectionBehaviorFullScreenAuxiliary;
        panel.hidesOnDeactivate=NO;
        TennisView* view=[[TennisView alloc] initWithFrame:NSMakeRect(0,0,W,H)];
        panel.contentView=view;
        view.wantsLayer=YES;
        surface=[CAMetalLayer layer];
        surface.frame=view.bounds;
        surface.device=MTLCreateSystemDefaultDevice();
        surface.pixelFormat=MTLPixelFormatBGRA8Unorm;
        surface.framebufferOnly=NO;
        surface.displaySyncEnabled=NO;
        surface.drawableSize=CGSizeMake(W,H);
        [view.layer addSublayer:surface];
        queue=[surface.device newCommandQueue];
        submit=dispatch_queue_create("tennis.present",DISPATCH_QUEUE_SERIAL);
        for(auto& s:slots) {
            s.storage=[surface.device newBufferWithLength:4*W*H options:MTLResourceStorageModeShared];
            if(!s.storage || !queue) return;
            s.g=context(s.storage.contents);
            if(!s.g) return;
        }
        // A stalled/paused producer must not leave a visible locked position.
        NSTextField* shade=[NSTextField labelWithString:@"Waiting for live 640 x 456 RGB"];
        shade.frame=view.bounds; shade.drawsBackground=YES;
        shade.backgroundColor=NSColor.blackColor; shade.textColor=NSColor.whiteColor;
        shade.hidden=YES;
        [view addSubview:shade];
        [NSTimer scheduledTimerWithTimeInterval:.05 repeats:YES block:^(NSTimer*) {
            std::lock_guard lock(input);
            BOOL hidden=!lastComplete || CACurrentMediaTime()-lastComplete.load()<.20 ||
                (action==holding && selectID==completed);
            if(shade.hidden!=hidden) shade.hidden=hidden;
        }];
        [panel orderFront:nil];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 2*NSEC_PER_SEC),dispatch_get_main_queue(),^{
            NSLog(@"Tennis panel visible=%d occlusion=%lu size=%@ screen=%@",panel.visible,
                  (unsigned long)panel.occlusionState,NSStringFromSize(surface.drawableSize),panel.screen.localizedName);
        });
        ready=true;
    });
    Py_RETURN_NONE;
}

// Never queue a Python buffer. Each slot owns a complete annotated frame until
// the GPU has finished reading it. Replace the pending image if a drawable stalls.
bool display(const RGB& rgb,ID fid,const Mark& m,int index) {
    if(!ready) return false;
    {
        std::lock_guard lock(pool);
        bool waiting=pending!=nullptr;
        if(!waiting) for(auto& slot:slots) if(!slot.busy.exchange(true)) {pending=&slot; break;}
        if(!pending) return false;
        composite(pending->g,rgb,fid,m);
        pending->fid=fid; pending->index=index; pending->enqueued=CACurrentMediaTime();
        if(waiting) return true;
    }
    dispatch_async(submit, ^{@autoreleasepool {
        id<CAMetalDrawable> d=[surface nextDrawable];
        Buffer* s;
        {
            std::lock_guard lock(pool);
            s=pending; pending=nullptr;
        }
        const int index=s->index;
        const ID fid=s->fid;
        if(!d || d.texture.width!=W || d.texture.height!=H ||
           CACurrentMediaTime()-s->enqueued>.075) {s->busy=false; return;}
        id<MTLCommandBuffer> cmd=[queue commandBuffer];
        id<MTLBlitCommandEncoder> enc=[cmd blitCommandEncoder];
        [enc copyFromBuffer:s->storage sourceOffset:0 sourceBytesPerRow:4*W
            sourceBytesPerImage:4*W*H sourceSize:MTLSizeMake(W,H,1)
            toTexture:d.texture destinationSlice:0 destinationLevel:0
            destinationOrigin:MTLOriginMake(0,0,0)];
        [enc endEncoding];
        [d addPresentedHandler:^(id<MTLDrawable> drawable) {
            double t=drawable.presentedTime;
            std::lock_guard lock(timing);
            if(index>=0) {samples[index].present=t; samples[index].handler=CACurrentMediaTime();}
        }];
        [cmd addCompletedHandler:^(id<MTLCommandBuffer> buffer) {
            s->busy=false;
            std::lock_guard lock(timing);
            if(buffer.status==MTLCommandBufferStatusCompleted) {
                if(completed<fid) {lastComplete=buffer.GPUEndTime; completed=fid;}
                if(index>=0) {
                    samples[index].gpu=buffer.GPUEndTime-buffer.GPUStartTime;
                    samples[index].completed=buffer.GPUEndTime;
                }
            }
        }];
        [cmd addScheduledHandler:^(id<MTLCommandBuffer>){[d present];}];
        [cmd commit];
    }});
    return true;
}

PyObject* frame(PyObject*, PyObject* args) {
    const char* bytes; Py_ssize_t size;
    ID fid,ticks,vi;
    int x=-1,y=-1,index=-1;
    if(!PyArg_ParseTuple(args,"y#KKK|iii",&bytes,&size,&fid,&ticks,&vi,&x,&y,&index)) return nullptr;
    if(size!=sizeof(RGB) || index>=512 || fid<=lastFrame || ticks<=lastTicks || vi<=lastVI)
        Py_RETURN_NONE;
    if(lastFrame+1!=fid || lastVI+1!=vi) clearTrack();
    lastFrame=fid; lastTicks=ticks; lastVI=vi;
    const auto& rgb=*reinterpret_cast<const RGB*>(bytes);
    bool hold=false;
    {
        std::lock_guard lock(input);
        if(action==cancel) {clearTrack(); action=idle; x=-1;}
        if(action==arm || x==-2) {
            action=holding; selectID=fid; hold=true; clearTrack();
        }
    }
    Mark m;
    bool queued;
    if(hold) {
        queued=display(rgb,fid,{"select"},index);
        // Explicit manual hold only. No async tracker work or advancing gameplay.
        Py_BEGIN_ALLOW_THREADS
        std::unique_lock lock(input);
        if(queued) changed.wait_for(lock,std::chrono::seconds(10),[]{return action!=holding;});
        if(action==picked) m=process(rgb,pickX,pickY);
        action=idle;
        Py_END_ALLOW_THREADS
    } else {
        m=process(rgb,x,y);
        queued=display(rgb,fid,m,index);
    }
    lastMark=m;
    return Py_BuildValue("ssffffii",m.phase,m.source,m.x,m.y,m.diameter,m.us,points,int(queued));
}
// Optional stills for auditing compositing. Always called immediately after frame().
PyObject* preview(PyObject*,PyObject* args) {
    const char* bytes; Py_ssize_t size; ID fid;
    if(!PyArg_ParseTuple(args,"y#K",&bytes,&size,&fid)) return nullptr;
    if(size!=sizeof(RGB) || fid!=lastFrame) Py_RETURN_NONE;
    auto out=PyBytes_FromStringAndSize(nullptr,4*W*H);
    if(!out) return nullptr;
    auto g=context(PyBytes_AS_STRING(out));
    composite(g,*reinterpret_cast<const RGB*>(bytes),fid,lastMark);
    CGContextRelease(g);
    return out;
}
PyObject* timings(PyObject*,PyObject*) {
    std::lock_guard lock(timing);
    PyObject* list=PyList_New(512);
    for(int i=0;i<512;++i)
        PyList_SET_ITEM(list,i,Py_BuildValue("dddd",samples[i].present,samples[i].gpu,
                                             samples[i].completed,samples[i].handler));
    return list;
}
PyObject* usage(PyObject*,PyObject*) {
    @autoreleasepool {
    static auto gpu=IOServiceGetMatchingService(kIOMainPortDefault,IOServiceMatching("AGXAccelerator"));
    NSDictionary* stats=gpu ? CFBridgingRelease(IORegistryEntryCreateCFProperty(
        gpu,CFSTR("PerformanceStatistics"),kCFAllocatorDefault,0)) : nil;
    NSNumber* busy=stats[@"Device Utilization %"];
    return PyFloat_FromDouble(busy ? busy.doubleValue:-1);
    }
}
// Validation-only injection through the panel's own mouse handler. No system input.
PyObject* testClick(PyObject*,PyObject* args) {
    int x,y;
    if(!PyArg_ParseTuple(args,"ii",&x,&y)) return nullptr;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC/3),dispatch_get_main_queue(),^{
        NSPoint p=[panel.contentView convertPoint:NSMakePoint(x+.5,y+.5) toView:nil];
        [panel.contentView mouseDown:[NSEvent mouseEventWithType:NSEventTypeLeftMouseDown
            location:p modifierFlags:0 timestamp:CACurrentMediaTime() windowNumber:panel.windowNumber
            context:nil eventNumber:0 clickCount:1 pressure:1]];
    });
    Py_RETURN_NONE;
}
PyMethodDef methods[]={
    {"start",start,METH_NOARGS,nullptr},
    {"frame",frame,METH_VARARGS,nullptr},
    {"timings",timings,METH_NOARGS,nullptr},
    {"gpu",usage,METH_NOARGS,nullptr},
    {"test_click",testClick,METH_VARARGS,nullptr},
    {"preview",preview,METH_VARARGS,nullptr},
    {nullptr,nullptr,0,nullptr}
};
PyModuleDef module={PyModuleDef_HEAD_INIT,"tennis_live",nullptr,-1,methods,nullptr,nullptr,nullptr,nullptr};
}
PyMODINIT_FUNC PyInit_tennis_live() {return PyModule_Create(&module);}
