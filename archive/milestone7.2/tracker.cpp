// One manual seed, then successive unmarked RGB24 frames only.
#define RECOVERY_TEST
#include "../milestone6/recovery.cpp"
#include "appearance.h"
#include <type_traits>
#include <mach/mach.h>

namespace {
struct Empty {};
struct Result {
    const char *status="lost", *check="off", *source="abstain", *action="dic";
    float confidence=0,x=0,y=0;
    int candidates=0;
    bool output=false;
    void emit(const char* name,float u,float v) {
        source=name; x=u; y=v; output=true;
    }
};
struct Track {
    State last;
    History history;
    Pool prev;
    const char* phase() const {
        return !last.misses ? "tracking":last.misses<3 ? "uncertain":"searching";
    }
};

template<bool verify,bool acquire>
struct Engine {
    Tracker dic;
    Detector gate;
    std::conditional_t<acquire,Finder,Empty> finder;
    const Anchor anchor;
    Engine(const RGB& first,int x,int y):anchor(first,x,y) {}

    Result update(const RGB& frame,Track& s) {
        Result out;
        auto& last=s.last;
        const int dt=last.misses+1;
        // Retain the original short-gap path. Only commit a fit after verification.
        if(dt<=(acquire ? 4:8)) {
            State trial=last;
            Fit f=dic.track<3>(frame,trial);
            out.status=f.status; out.confidence=f.confidence;
            if(f.valid) {
                const char* reject=verify ? anchor.veto(frame,last,f):nullptr;
                if(!reject) {
                    out.check=verify ? "pass":"off";
                    out.emit("measured",f.x,f.y);
                    s.history.good=last.misses ? 1:s.history.good+1;
                    s.history.previous={"off"}; last=trial;
                    s.prev.size=0; s.prev.overflow=false;
                    return out;
                }
                out.check=reject;
            }
        } else {
            out.action="stopped";
            if constexpr(acquire) out.status="skipped";
        }
        last.misses=dt;
        auto d=gate.detect(frame,last,s.history);
        s.history.previous=d;
        if(d.pixels) out.emit("verified",last.x+dt*last.vx,last.y+dt*last.vy);
        if constexpr(acquire) {
            const bool global=dt>=4;
            const int r=24+20*std::min(dt,3);
            // Expand around the last observation, independently of stale velocity.
            int x=int(last.x+.5f),y=int(last.y+.5f);
            out.action=global ? "global":"local";
            auto found=finder.find(frame,anchor,global ? 0:std::max(0,x-r),
                      global ? 0:std::max(0,y-r),global ? W:std::min(W,x+r+1),
                      global ? H:std::min(H,y+r+1));
            out.candidates=found.size;
            int pick=found.link(s.prev,last);
            if(pick>=0) {
                const auto& c=found.items[pick];
                // Reset pose and velocity only. Both appearance anchors stay immutable.
                last={c.x,c.y,std::clamp(c.r/seedRadius,.22f,1.35f),c.vx,c.vy,0};
                s.history=History{};
                s.prev.size=0; s.prev.overflow=false;
                // Keep only this confirmed RGB track until the first DIC acceptance.
                s.prev.add(c);
                out.emit(c.age>3 && dt==1 ? "continued":"reinit",c.x,c.y);
            } else {
                if(pick==-2) {out.source="abstain"; out.output=false;}
                s.prev=found;
            }
        }
        return out;
    }
};

template<bool verify,bool acquire>
int run(int x,int y,int reps) {
    using Clock=std::chrono::steady_clock;
    static RGB frame;
    if(std::fread(&frame,1,sizeof(frame),stdin)!=sizeof(frame)) return 3;
    Engine<verify,acquire> engine(frame,x,y);
    if(!engine.dic.init(frame,x,y)) return 4;
    Track state{{float(x),float(y)},{},{}};
    int index=0;
    std::puts("index,before,after,action,dic_status,confidence,check,candidates,source,u,v,us,resident_bytes");
    std::printf("0,seed,tracking,init,seed,,off,0,seed,%d,%d,,\n",x,y);
    while(size_t count=std::fread(&frame,1,sizeof(frame),stdin)) {
        if(count!=sizeof(frame)) return 3;
        double costs[MAX_REPEATS];
        Result out;
        Track pending=state;
        const char* before=state.phase();
        for(int k=0;k<reps;++k) {
            pending=state;
            auto start=Clock::now();
            out=engine.update(frame,pending);
            costs[k]=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
        }
        state=pending;
        std::sort(costs,costs+reps);
        std::printf("%d,%s,%s,%s,%s,%.5f,%s,%d,%s,",++index,before,state.phase(),out.action,
                    out.status,out.confidence,out.check,out.candidates,out.source);
        if(out.output) std::printf("%.5f,%.5f",out.x,out.y);
        else std::putchar(',');
        std::printf(",%.3f,",costs[reps/2]);
        if(reps>1) {
            mach_task_basic_info_data_t info{};
            mach_msg_type_number_t len=MACH_TASK_BASIC_INFO_COUNT;
            if(task_info(mach_task_self(),MACH_TASK_BASIC_INFO,reinterpret_cast<task_info_t>(&info),&len)
                  !=KERN_SUCCESS) return 6;
            std::printf("%zu",size_t(info.resident_size));
        }
        std::putchar('\n');
    }
    rusage usage{};
    getrusage(RUSAGE_SELF,&usage);
    std::fprintf(stderr,"%d,%ld,%zu,%zu\n",index+1,usage.ru_maxrss,sizeof(frame),sizeof(engine)+sizeof(state));
    return std::ferror(stdin)?5:0;
}
} // namespace

int main(int argc,char** argv) {
    if(argc!=5) return 2;
    int x=std::atoi(argv[2]),y=std::atoi(argv[3]),n=std::atoi(argv[4]);
    if(x<R || x>=W-R || y<R || y>=H-R || n<1 || n>MAX_REPEATS || !(n%2)) return 2;
    if(!std::strcmp(argv[1],"baseline")) return run<false,false>(x,y,n);
    if(!std::strcmp(argv[1],"identity")) return run<true,false>(x,y,n);
    if(!std::strcmp(argv[1],"reacquire")) return run<false,true>(x,y,n);
    if(!std::strcmp(argv[1],"combined")) return run<true,true>(x,y,n);
    return 2;
}
