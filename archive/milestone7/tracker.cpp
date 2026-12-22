// Single-point, causal RGB24 tracker. Reuse the unchanged M4 registration and M6 gate.
#define RECOVERY_TEST
#include "../milestone6/recovery.cpp"

enum class Mode { DIC, Blend, Motion, Verified };

template<Mode mode>
int run(int x,int y,int repeats) {
    using Clock=std::chrono::steady_clock;
    using Us=std::chrono::duration<double,std::micro>;
    constexpr bool visual=mode==Mode::Blend || mode==Mode::Verified;
    static RGB image;
    Tracker dic;
    State state{float(x),float(y)};
    Detector verifier;
    History history;
    int index=0,misses=0;
    std::puts("index,dic_status,confidence,gate,source,u,v,us");
    while(size_t n=std::fread(&image,1,sizeof(image),stdin)) {
        if(n!=sizeof(image)) return 3;
        if(!index) {
            if(!dic.init(image,x,y)) return 4;
            std::printf("0,seed,,off,seed,%d,%d,\n",x,y);
        } else {
            double costs[MAX_REPEATS];
            State next=state;
            History pending=history;
            Fit f;
            int age=0;
            const char* source="";
            bool output=false;
            for(int k=0;k<repeats;++k) {
                next=state; pending=history;
                auto start=Clock::now();
                f=dic.track<3>(image,next);
                age=f.valid ? 0 : misses+1;
                output=f.valid;
                source=f.valid ? "measured":"abstain";
                if constexpr(visual) {
                    if(f.valid) {
                        pending.good=state.misses ? 1 : history.good+1;
                        pending.previous={"off"};
                    } else {
                        auto d=verifier.detect(image,next,history);
                        pending.previous=d;
                        if(d.pixels) {
                            output=true;
                            if constexpr(mode==Mode::Blend) {
                                source="blended"; f.x=d.x; f.y=d.y;
                            } else {
                                source="verified"; f.x=state.x+age*state.vx; f.y=state.y+age*state.vy;
                            }
                        }
                    }
                } else if constexpr(mode==Mode::Motion) {
                    if(!f.valid) {
                        output=true; source="ungated";
                        f.x=state.x+age*state.vx; f.y=state.y+age*state.vy;
                    }
                }
                costs[k]=Us(Clock::now()-start).count();
            }
            // Only the original DIC update affects the next registration.
            state=next; history=pending; misses=age;
            std::sort(costs,costs+repeats);
            std::printf("%d,%s,%.5f,%s,%s,",index,f.status,f.confidence,
                        visual ? history.previous.reason:"off",source);
            if(output) std::printf("%.5f,%.5f",f.x,f.y);
            else std::putchar(',');
            std::printf(",%.3f\n",costs[repeats/2]);
        }
        ++index;
    }
    rusage usage{};
    getrusage(RUSAGE_SELF,&usage);
    std::fprintf(stderr,"%d,%ld,%zu,%zu\n",index,usage.ru_maxrss,sizeof(image),
                 sizeof(dic)+sizeof(state)+(visual ? sizeof(verifier)+sizeof(history):0));
    return index && !std::ferror(stdin) ? 0:5;
}

int main(int argc,char** argv) {
    if(argc!=5) return 2;
    int x=std::atoi(argv[2]),y=std::atoi(argv[3]),r=std::atoi(argv[4]);
    if(x<R || x>=W-R || y<R || y>=H-R || r<1 || r>MAX_REPEATS || r%2==0) return 2;
    if(!std::strcmp(argv[1],"dic")) return run<Mode::DIC>(x,y,r);
    if(!std::strcmp(argv[1],"blend")) return run<Mode::Blend>(x,y,r);
    if(!std::strcmp(argv[1],"motion")) return run<Mode::Motion>(x,y,r);
    if(!std::strcmp(argv[1],"verified")) return run<Mode::Verified>(x,y,r);
    return 2;
}
