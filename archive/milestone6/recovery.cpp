// Reuse M4's private types and exact implementation in this translation unit.
#define main milestone4_cli
#include "../milestone4/dic.cpp"
#undef main

namespace {
struct Detection {
    const char* reason = "none";
    float x=0, y=0, dx=0, dy=0;
    int pixels=0;
};

struct History {
    int good=1;             // consecutive DIC observations including seed
    Detection previous;     // previous miss only, never fed to DIC
};

struct Detector {
    // max radius = 6.5 * 1.35, plus a border for 8-connected flood fill
    static constexpr int L=41;
    unsigned char mask[L*L];
    short queue[L*L];

    Detection detect(const RGB& image, const State& s, const History& h) {
        const int dt=s.misses;
        if(dt<1 || dt>2 || h.good<2 || (dt==2 && !h.previous.pixels))
            return {"history"};
        const float px=s.x+dt*s.vx, py=s.y+dt*s.vy, r=6.5f*s.scale;
        const int n=int(std::ceil(2*r+1)), cx=int(std::round(px)), cy=int(std::round(py));
        if(n>L/2-1 || cx<n || cy<n || cx>=W-n || cy>=H-n) return {"edge"};
        const int w=2*n+3, size=w*w, ox=cx-n-1, oy=cy-n-1;
        std::memset(mask,0,size);
        for(int j=1;j<w-1;++j) for(int i=1;i<w-1;++i) {
            const auto& p=image.p[oy+j][ox+i];
            mask[j*w+i]=p[0]>=210 && p[1]>=180 && p[0]+15>=p[1] &&
                         p[2]<=105 && p[0]-p[2]>=130;
        }
        Detection candidate{"no_blob"};
        const int step[]={-w-1,-w,-w+1,-1,1,w-1,w,w+1};
        const float area=3.141593f*r*r;
        for(int i=w;i<size-w;++i) {
            if(!mask[i]) continue;
            mask[i]=0; queue[0]=short(i);
            int count=1, sx=0,sy=0, left=w,right=0,top=w,bottom=0;
            for(int k=0;k<count;++k) {
                int idx=queue[k], x=idx%w, y=idx/w;
                sx+=x; sy+=y;
                left=std::min(left,x); right=std::max(right,x);
                top=std::min(top,y); bottom=std::max(bottom,y);
                for(int offset:step) if(mask[idx+offset]) {
                    mask[idx+offset]=0;
                    queue[count++]=short(idx+offset);
                }
            }
            int a=right-left+1, b=bottom-top+1;
            if(left==1 || right==w-2 || top==1 || bottom==w-2 ||
               count<5 || count<.2f*area || count>.8f*area ||
               std::max(a,b)>2.25f*r || std::min(a,b)<.4f*std::max(a,b) ||
               count<.4f*a*b) continue;
            const float dx=ox+float(sx)/count-px, dy=oy+float(sy)/count-py;
            if(dx*dx+dy*dy>.64f*r*r) continue;
            // Reject a change in motion inconsistent with the first observed cap.
            if(dt==2) {
                const float x=dx-h.previous.dx, y=dy-h.previous.dy;
                if(x*x+y*y>.36f*r*r) continue;
            }
            if(candidate.pixels) return {"multiple"};
            // Yellow covers a rotating fraction of the ball. Shrink its centroid
            // offset toward the motion prediction, with no prediction-only output.
            candidate={"color",px+.5f*dx,py+.5f*dy,dx,dy,count};
        }
        return candidate;
    }
};
} // namespace

#ifndef RECOVERY_TEST
int main(int argc,char** argv) {
    if(argc!=4) return 2;
    int x=std::atoi(argv[1]), y=std::atoi(argv[2]), reps=std::atoi(argv[3]);
    if(x<R || x>=W-R || y<R || y>=H-R || reps<1 || reps>MAX_REPEATS || reps%2==0) return 2;
    static RGB image;
    Tracker dic;
    State state{float(x),float(y)};
    Detector detector;
    History history;
    using Clock=std::chrono::steady_clock;
    using Us=std::chrono::duration<double,std::micro>;
    std::puts("index,dic_status,dic_u,dic_v,fallback,pixels,u,v,dic_us,extra_us,total_us");
    int index=0;
    while(size_t n=std::fread(&image,1,sizeof(image),stdin)) {
        if(n!=sizeof(image)) return 3;
        if(!index) {
            if(!dic.init(image,x,y)) return 4;
            std::printf("0,seed,%d,%d,off,0,%d,%d,,,\n",x,y,x,y);
        } else {
            double base[MAX_REPEATS],extra[MAX_REPEATS],total[MAX_REPEATS];
            Fit fit;
            State next=state;
            History pending=history;
            for(int k=0;k<reps;++k) {
                next=state; pending=history;
                auto start=Clock::now();
                fit=dic.track<3>(image,next);
                auto mid=Clock::now();
                if(fit.valid) {
                    pending.good=state.misses ? 1 : history.good+1;
                    pending.previous={"off"};
                } else {
                    pending.previous=detector.detect(image,next,history);
                }
                auto end=Clock::now();
                base[k]=Us(mid-start).count(); extra[k]=Us(end-mid).count();
                total[k]=Us(end-start).count();
            }
            state=next; history=pending;
            const auto& d=history.previous;
            auto median=[reps](double* a){ std::sort(a,a+reps); return a[reps/2]; };
            std::printf("%d,%s,",index,fit.status);
            if(fit.valid) std::printf("%.5f,%.5f",fit.x,fit.y);
            else std::putchar(',');
            std::printf(",%s,%d,",d.reason,d.pixels);
            if(fit.valid) std::printf("%.5f,%.5f",fit.x,fit.y);
            else if(d.pixels) std::printf("%.5f,%.5f",d.x,d.y);
            else std::putchar(',');
            std::printf(",%.3f,%.3f,%.3f\n",median(base),median(extra),median(total));
        }
        ++index;
    }
    rusage usage{};
    getrusage(RUSAGE_SELF,&usage);
    std::fprintf(stderr,"%d,%ld,%zu,%zu\n",index,usage.ru_maxrss,sizeof(image),
                 sizeof(dic)+sizeof(detector)+sizeof(history));
    return index && !std::ferror(stdin)?0:5;
}
#endif
