// Move the existing Cocoa game window on the main thread. No extra windows.
#import <Cocoa/Cocoa.h>
#include <atomic>

static std::atomic<int> visible{-1};
extern "C" int is_tiled() { return visible.load(); }

extern "C" void tile(int index) {
    dispatch_async(dispatch_get_main_queue(), ^{
        NSString* label=[NSString stringWithFormat:@"RL-4 Worker %d",index+1];
        [NSTimer scheduledTimerWithTimeInterval:0.20 repeats:YES block:^(NSTimer*) {
            NSWindow* w=nil;
            for (NSWindow* candidate in NSApp.windows) {
                if (!candidate.isVisible || candidate.isMiniaturized ||
                    !(candidate.styleMask & NSWindowStyleMaskTitled) || candidate.frame.size.width<240)
                    continue;
                if (!w || w.frame.size.width<candidate.frame.size.width) w=candidate;
            }
            if (!w) {
                if (visible.exchange(0)!=0) fprintf(stderr,"RL4_WAITING_FOR_WINDOW\n");
                return;
            }
            NSRect area=NSScreen.screens.firstObject.visibleFrame;
            CGFloat width=floor(area.size.width/2);
            CGFloat height=floor((area.size.height-164)/2);
            NSRect f=NSMakeRect(area.origin.x+width*(index%2),
                NSMaxY(area)-height*(1+index/2),width,height);
            if (!NSEqualRects(w.frame,f)) [w setFrame:f display:YES];
            if (![w.subtitle isEqualToString:label]) w.subtitle=label;
            if (![w.title hasPrefix:label]) w.title=label;
            if (w.level!=NSFloatingWindowLevel) w.level=NSFloatingWindowLevel;
            int ok=(fabs(w.frame.origin.x-f.origin.x)<2 && fabs(w.frame.origin.y-f.origin.y)<2 &&
                    fabs(w.frame.size.width-width)<2 && fabs(w.frame.size.height-height)<2 &&
                    (w.occlusionState & NSWindowOcclusionStateVisible));
            int last=visible.exchange(ok);
            if (ok!=last) {
                fprintf(stderr,"RL4_TILE %d %d %.0f %.0f %.0f %.0f\n",index+1,ok,
                    w.frame.origin.x,w.frame.origin.y,w.frame.size.width,w.frame.size.height);
                fflush(stderr);
            }
        }];
    });
}
