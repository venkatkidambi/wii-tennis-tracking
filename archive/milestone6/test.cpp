#define RECOVERY_TEST
#include "recovery.cpp"
#include <cassert>

int main() {
    static RGB image;
    State s{320,240,1,3,-2,1};
    History h{3,{}};
    Detector det;
    auto get=[&](){return det.detect(image,s,h);};
    auto box=[&](int dx,int dy,int w,int height) {
        for(int j=0;j<height;++j) for(int i=0;i<w;++i) {
            auto& p=image.p[238+dy+j][323+dx+i];
            p[0]=251; p[1]=227; p[2]=48;
        }
    };
    assert(!get().pixels);
    box(-3,-2,7,5);
    assert(get().pixels==35 && get().x==323 && get().y==238);
    h.previous=get(); s.misses=2;
    assert(get().pixels);  // still close to extrapolation
    image={}; box(4,-4,7,5);
    assert(!get().pixels); // two-frame jump in residual
    s.misses=3;
    assert(!get().pixels);
    s.misses=1;
    image={}; box(-11,-1,23,2);
    assert(!get().pixels); // stripe
    image={}; box(4,-2,7,5);
    assert(!get().pixels); // right color and size, too far
    image={}; box(-5,-3,4,7); box(2,-3,4,7);
    assert(!std::strcmp(get().reason,"multiple"));
    s.x=1;
    assert(!get().pixels);
    s.x=320; s.scale=1.35f; image={}; box(-17,-17,35,35);
    assert(!get().pixels);
    puts("PASS detector gates");
}
