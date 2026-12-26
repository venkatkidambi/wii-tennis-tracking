#include "players.h"
#include <cassert>
#include <cstdio>

int main() {
    static unsigned char pixels[640*456*3],blank[sizeof pixels];
    assert(std::fread(pixels,1,sizeof pixels,stdin)==sizeof pixels);
    miis::Players tracker;
    std::array<miis::Seed,2> seeds{{{{181,198,21},{178,216,16}},{{316,343,36},{322,372,27}}}};
    miis::Frame f;
    auto update=[&](std::uint64_t id, bool seed=false) {
        return tracker.update(id,pixels,sizeof pixels,f,seed?&seeds:nullptr);
    };
    assert(!update(1));
    assert(!tracker.update(0,nullptr,sizeof pixels,f,&seeds));
    assert(!tracker.update(0,pixels,sizeof pixels-1,f,&seeds));
    assert(!tracker.update(0,blank,sizeof blank,f,&seeds));
    assert(update(8,true) && f.id==8);
    assert(update(9));
    auto baseline=f;
    assert(!update(9) && !f.players[0].head.valid());
    assert(!update(8) && f.players[0].source==miis::Source::Missing);
    assert(update(12));
    for(auto p:f.players) assert(p.source==miis::Source::Missing && std::isnan(p.x));
    assert(update(13));
    for(auto p:f.players) assert(p.source==miis::Source::Reacquired);
    tracker.reset();
    assert(!update(14));
    assert(update(0,true) && update(1));
    for(int i=0;i<2;++i) {
        auto p=f.players[i],q=baseline.players[i];
        assert(p.source==miis::Source::Both && p.x==q.x && p.y==q.y && p.scale==q.scale);
    }
    seeds[0].head.x=NAN;
    assert(!update(0,true) && !update(2));
    std::puts("API checks passed");
}
