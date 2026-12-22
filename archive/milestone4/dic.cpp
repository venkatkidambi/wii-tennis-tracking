// C++17. Only stdin RGB24 and a hand-selected center enter this process.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sys/resource.h>

namespace {
constexpr int W=640, H=456, R=10;
// Fixed rounded support on the reference, with a guard band around the seed.
constexpr int halfWidth(int y) {
    constexpr int width[R+1]={9,9,9,9,9,8,8,7,6,5,4};
    return width[y<0?-y:y];
}
constexpr int count(int step) {
    int n=0;
    for(int j=-R;j<=R;j+=step) n+=2*(halfWidth(j)/step)+1;
    return n;
}
constexpr int N=count(1), K=count(2);
constexpr int M=41, S=2*M+1, MAX_REPEATS=31;
struct RGB { unsigned char p[H][W][3]; };
struct State {
    float x,y,scale=1, vx=0,vy=0;
    int misses=0;
};
struct Fit {
    float x=0,y=0,s=1,rho=-1,rmse=1,confidence=0,margin=0;
    int iterations=0;
    const char* status="flat";
    bool valid=false;
};

// Saturated warm chroma. Reduce responses to white lines, grass and dark objects.
float channel(const unsigned char* p) {
    float r=p[0], g=p[1], b=p[2];
    return std::clamp((r-0.5f*(g+b)-12.f)/70.f,0.f,1.f)
         * std::clamp((r-85.f)/75.f,0.f,1.f) * std::min(g/55.f,1.f);
}

struct Tile {
    float a[S*S];
    int ox,oy;
    void load(const RGB& image, int px, int py, int half) {
        ox=px-M; oy=py-M;
        for(int j=M-half;j<=M+half;++j) {
            const auto& line=image.p[std::clamp(j+oy,0,H-1)];
            for(int i=M-half;i<=M+half;++i)
                a[j*S+i]=channel(line[std::clamp(i+ox,0,W-1)]);
        }
    }
    float sample(float x,float y,float& gx,float& gy) const {
        int i=int(x), j=int(y);
        float u=x-i,v=y-j;
        const float* p=a+j*S+i;
        float top=p[1]-p[0], bot=p[S+1]-p[S];
        gx=top+v*(bot-top);
        gy=p[S]-p[0]+u*(bot-top);
        return p[0]+u*top+v*gy;
    }
};

template<size_t L>
float normalize(std::array<float,L>& a) {
    double mu=0, var=0;
    for(float v:a) mu+=v;
    mu/=L;
    for(float& v:a) { v-=float(mu); var+=v*v; }
    float sd=std::sqrt(var/L);
    if(sd>0) for(float& v:a) v/=sd;
    return sd;
}

struct Tracker {
    Tile tile;
    std::array<float,N> raw, ref;
    std::array<float,K> coarse;
    float sd;
    bool init(const RGB& image,int x,int y) {
        int n=0,k=0;
        for(int j=-R;j<=R;++j) for(int i=-halfWidth(j);i<=halfWidth(j);++i) {
            float v=channel(image.p[y+j][x+i]);
            raw[n]=ref[n]=v; ++n;
            if(i%2==0 && j%2==0) coarse[k++]=v;
        }
        sd=normalize(ref);
        return normalize(coarse)>0.08f && sd>0.08f;
    }

    // Bounded integer ZNCC search at the previous accepted scale.
    bool search(Fit& f,int range,float px,float py) const {
        int offsets[K], k=0;
        for(int j=-R;j<=R;j+=2) for(int i=-(halfWidth(j)/2)*2;i<=halfWidth(j);i+=2)
            offsets[k++]=int(std::round(j*f.s))*S+int(std::round(i*f.s));
        float scores[45*45], best=-2;
        int bx=0,by=0,n=0;
        const int width=2*range+1;
        for(int y=M-range;y<=M+range;++y) {
            // Accumulate adjacent center hypotheses together for SIMD.
            float sum[45]={},sq[45]={},cross[45]={};
            for(int i=0;i<K;++i) {
                const float* p=tile.a+y*S+M-range+offsets[i];
                for(int k=0;k<width;++k) {
                    sum[k]+=p[k]; sq[k]+=p[k]*p[k]; cross[k]+=p[k]*coarse[i];
                }
            }
            for(int k=0;k<width;++k) {
                int x=M-range+k;
                float var=K*sq[k]-sum[k]*sum[k];
                float dx=x-px,dy=y-py;
                float score=var>9 ? cross[k]/std::sqrt(var)-0.0008f*(dx*dx+dy*dy) : -2;
                scores[n++]=score;
                if(score>best) { best=score; bx=x; by=y; }
            }
        }
        if(best<0.22f) return false;
        float alt=-1;
        n=0;
        float separation=std::max(3.f,7.f*f.s);
        for(int y=M-range;y<=M+range;++y) for(int x=M-range;x<=M+range;++x) {
            if((x-bx)*(x-bx)+(y-by)*(y-by)>separation*separation)
                alt=std::max(alt,scores[n]);
            ++n;
        }
        f.x=bx; f.y=by; f.margin=best-alt;
        return true;
    }

    // Forward-additive Gauss-Newton on zero-mean unit-variance patches.
    // Project out the constant and normalized image directions from the Jacobian.
    template<int D>
    bool linearize(Fit& f, double (&step)[D]) const {
        double h[D][D]={}, sum[D]={}, withI[D]={}, withT[D]={};
        double mu=0, sq=0, cross=0, residual=0;
        int n=0;
        for(int j=-R;j<=R;++j) for(int i=-halfWidth(j);i<=halfWidth(j);++i,++n) {
            float gx,gy;
            float z=tile.sample(f.x+f.s*i,f.y+f.s*j,gx,gy);
            const float g[3]={gx,gy,gx*i+gy*j};
            mu+=z; sq+=z*z; cross+=ref[n]*z;
            float e=z-raw[n]; residual+=e*e;
            for(int a=0;a<D;++a) {
                sum[a]+=g[a]; withI[a]+=g[a]*z; withT[a]+=g[a]*ref[n];
                for(int b=0;b<=a;++b) h[a][b]+=g[a]*g[b];
            }
        }
        mu/=N;
        double var=sq/N-mu*mu;
        if(var<0.0009) return false;
        double sigma=std::sqrt(var);
        f.rho=float(cross/(N*sigma));
        f.rmse=float(std::sqrt(residual/N));
        for(int a=0;a<D;++a) {
            withI[a]=(withI[a]-mu*sum[a])/sigma;
            step[a]=sigma*(withT[a]-f.rho*withI[a]);
            for(int b=0;b<=a;++b)
                h[a][b]-=(sum[a]*sum[b]+withI[a]*withI[b])/N;
        }
        // Cholesky with a small diagonal damping term.
        for(int a=0;a<D;++a) {
            for(int b=0;b<=a;++b) {
                double v=h[a][b];
                for(int c=0;c<b;++c) v-=h[a][c]*h[b][c];
                if(a==b) {
                    if(v<1e-6) return false;
                    h[a][a]=std::sqrt(v*1.001);
                } else h[a][b]=v/h[b][b];
            }
            for(int b=0;b<a;++b) step[a]-=h[a][b]*step[b];
            step[a]/=h[a][a];
        }
        for(int a=D-1;a>=0;--a) {
            for(int b=a+1;b<D;++b) step[a]-=h[b][a]*step[b];
            step[a]/=h[a][a];
        }
        return true;
    }

    template<int D>
    Fit track(const RGB& image, State& state) {
        Fit f;
        if(state.misses>=8) { f.status="lost"; return f; }
        int dt=state.misses+1, range=std::min(22,11+4*state.misses);
        float px=std::clamp(state.x+dt*state.vx,0.f,float(W-1));
        float py=std::clamp(state.y+dt*state.vy,0.f,float(H-1));
        tile.load(image,int(px+0.5f),int(py+0.5f),range+18);
        f.s=state.scale;
        if(!search(f,range,px-tile.ox,py-tile.oy)) {
            ++state.misses; f.status="no_peak"; return f;
        }
        float x0=f.x,y0=f.y;
        Fit best=f;
        for(int it=1;it<=9;++it) {
            double d[D];
            if(!linearize<D>(f,d) || f.rho<=best.rho) break;
            best=f; best.iterations=it;
            f.x=std::clamp(f.x+float(d[0]),x0-2.f,x0+2.f);
            f.y=std::clamp(f.y+float(d[1]),y0-2.f,y0+2.f);
            if constexpr(D==3)
                f.s=std::clamp(f.s+float(d[2]),std::max(.22f,state.scale*.76f),
                               std::min(1.35f,state.scale*1.25f));
            if(std::abs(f.x-best.x)+std::abs(f.y-best.y)+R*std::abs(f.s-best.s)<.002f) break;
        }
        best.x+=tile.ox; best.y+=tile.oy;
        float err=best.rmse/sd;
        best.confidence=std::max(0.f,best.rho)*std::exp(-0.5f*err*err);
        if(best.rho<.60f) best.status="low_corr";
        else if(best.confidence<.44f) best.status="residual";
        else if(best.margin<.035f) best.status="ambiguous";
        else if(best.x<R*best.s || best.y<R*best.s || best.x>=W-R*best.s || best.y>=H-R*best.s)
            best.status="edge";
        else {
            best.valid=true;
            best.status=state.misses ? "recovered":"ok";
            float alpha=state.misses ? .85f:.74f;
            state.vx+=alpha*((best.x-state.x)/dt-state.vx);
            state.vy+=alpha*((best.y-state.y)/dt-state.vy);
            state.x=best.x; state.y=best.y; state.scale=best.s; state.misses=0;
        }
        if(!best.valid) ++state.misses;
        return best;
    }
};
} // namespace

int main(int argc,char** argv) {
    if(argc!=5 || (std::strcmp(argv[1],"translation") && std::strcmp(argv[1],"scale"))) return 2;
    int x=std::atoi(argv[2]), y=std::atoi(argv[3]), repeat=std::atoi(argv[4]);
    if(x<R || x>=W-R || y<R || y>=H-R || repeat<1 || repeat>MAX_REPEATS) return 2;
    bool scale=!std::strcmp(argv[1],"scale");
    static RGB image;
    Tracker tracker;
    State state{float(x),float(y)};
    using Clock=std::chrono::steady_clock;
    std::puts("index,status,u,v,scale,zncc,rmse,margin,confidence,iterations,us");
    int index=0;
    while(size_t bytes=std::fread(&image,1,sizeof(image),stdin)) {
        if(bytes!=sizeof(image)) return 3;
        if(index==0) {
            if(!tracker.init(image,x,y)) return 4;
            std::printf("0,seed,%d,%d,1,,,,,,\n",x,y);
        } else {
            double costs[MAX_REPEATS];
            Fit result;
            State next=state;
            for(int r=0;r<repeat;++r) {
                next=state;
                auto start=Clock::now();
                result=scale?tracker.track<3>(image,next):tracker.track<2>(image,next);
                costs[r]=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
            }
            state=next;
            std::sort(costs,costs+repeat);
            std::printf("%d,%s,",index,result.status);
            if(result.valid) std::printf("%.5f,%.5f,%.5f",result.x,result.y,result.s);
            else std::printf(",,");
            if(result.iterations) std::printf(",%.5f,%.5f,%.5f,%.5f,%d,%.3f\n",
                result.rho,result.rmse,result.margin,result.confidence,result.iterations,costs[repeat/2]);
            else std::printf(",,,,0,0,%.3f\n",costs[repeat/2]);
        }
        ++index;
    }
    rusage usage{};
    getrusage(RUSAGE_SELF,&usage);
    std::fprintf(stderr,"%d,%ld,%zu,%zu\n",index,usage.ru_maxrss,sizeof(image),sizeof(tracker));
    return index && !std::ferror(stdin)?0:5;
}
