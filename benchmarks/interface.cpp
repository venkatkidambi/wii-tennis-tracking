// Standalone C++ client. No Python runtime, emulator, telemetry or UI.
#include "tracker.h"
#include <cassert>
#include <cstring>

int main() {
    static unsigned char rgb[tennis::rgbBytes]{};
    for(int j=-6;j<=6;++j) for(int i=-6;i<=6;++i) if(i*i+j*j<=36) {
        auto p=rgb+3*((100+j)*tennis::width+100+i);
        p[0]=255; p[1]=i<0 ? 150:230;
    }
    tennis::Tracker a,b;
    const tennis::FrameId first{20,2000,9};
    const auto seed=a.update(first,rgb,sizeof rgb,100,100);
    assert(seed && seed->valid() && !std::strcmp(seed->source,"seed"));
    assert(seed->id.frame==20 && seed->id.ticks==2000 && seed->id.sourceVI==9);
    assert(seed->x==100 && seed->y==100 && seed->diameter>0);
    assert(!a.update(first,rgb,sizeof rgb));
    assert(!a.update({21,2001,10},rgb,sizeof rgb-1));
    const auto idle=b.update(first,rgb,sizeof rgb);
    assert(idle && !idle->valid() && !std::strcmp(idle->phase,"idle"));
    const auto gap=a.update({22,2002,11},rgb,sizeof rgb);
    assert(gap && !gap->valid() && std::isnan(gap->diameter));
    a.reset();
    assert(!a.update(first,rgb,sizeof rgb));
}
