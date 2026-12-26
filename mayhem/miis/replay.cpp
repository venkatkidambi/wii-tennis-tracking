#include "players.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <sys/resource.h>

int main(int argc,char** argv) {
    if(argc!=13) return 2;
    std::array<miis::Seed,2> seeds;
    int next=1;
    for(auto& s:seeds) for(auto b:{&s.head,&s.torso}) {
        b->x=std::strtof(argv[next++],nullptr);
        b->y=std::strtof(argv[next++],nullptr);
        b->height=std::strtof(argv[next++],nullptr);
    }
    miis::Players tracker;
    static unsigned char rgb[640*456*3];
    constexpr const char* source[]={"missing","seed","both","head","torso","reacquired"};
    bool first=true;
    std::uint64_t id;
    while(std::fread(&id,1,sizeof id,stdin)==sizeof id) {
        if(std::fread(rgb,1,sizeof rgb,stdin)!=sizeof rgb) return 3;
        miis::Frame out;
        auto start=std::chrono::steady_clock::now();
        if(!tracker.update(id,rgb,sizeof rgb,out,first?&seeds:nullptr)) return 4;
        auto elapsed=std::chrono::steady_clock::now()-start;
        double us=std::chrono::duration<double,std::micro>(elapsed).count();
        first=false;
        for(int i=0;i<2;++i) {
            const auto& p=out.players[i];
            std::printf("%llu,%s,%.3f,%s,%.9g,%.9g,%.9g",
                        (unsigned long long)out.id,i?"back":"front",us,
                        source[int(p.source)],p.x,p.y,p.scale);
            for(const auto& r:{p.head,p.torso})
                std::printf(",%.9g,%.9g,%.9g,%.9g,%.9g",r.x,r.y,r.scale,r.zncc,r.rgb);
            std::puts("");
        }
    }
    rusage usage{};
    if(first || std::ferror(stdin) || getrusage(RUSAGE_SELF,&usage)) return 5;
    std::fprintf(stderr,"%ld\n",usage.ru_maxrss); // bytes on macOS
}

