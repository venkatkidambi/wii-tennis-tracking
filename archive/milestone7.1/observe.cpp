// Read-only observation of M4 on the original RGB stream. No labels enter here.
#define main m4_cli
#include "../milestone4/dic.cpp"
#undef main

int main(int argc, char** argv) {
    // For the offline D4 figure only. Display the original scalar image channel.
    if(argc==2 && !std::strcmp(argv[1],"channel")) {
        unsigned char rgb[3];
        while(std::fread(rgb,1,3,stdin)==3)
            std::putchar(int(std::round(255*channel(rgb))));
        return std::ferror(stdin)||std::ferror(stdout);
    }
    if(argc!=3) return 1;
    const int x=std::atoi(argv[1]), y=std::atoi(argv[2]);
    static RGB rgb;
    if(x<R || y<R || x>=W-R || y>=H-R || std::fread(&rgb,1,sizeof(rgb),stdin)!=sizeof(rgb)) return 2;
    Tracker dic;
    if(!dic.init(rgb,x,y)) return 3;
    const auto raw=dic.raw, ref=dic.ref;
    const auto coarse=dic.coarse;
    State state{float(x),float(y)};
    std::puts("index,status,vx,vy,prior_scale,dt,pred_u,pred_v,cx,cy,radius,peak_u,peak_v,fit_u,fit_v,fit_scale,zncc,rmse,margin,confidence,iters");
    int i=0;
    while(size_t count=std::fread(&rgb,1,sizeof(rgb),stdin)) {
        if(count!=sizeof(rgb)) return 4;
        const State s=state;
        const Fit f=dic.track<3>(rgb,state);
        if(raw!=dic.raw || ref!=dic.ref || coarse!=dic.coarse) return 5;
        std::printf("%d,%s,%.6f,%.6f,%.6f,",++i,f.status,s.vx,s.vy,s.scale);
        if(s.misses>=8) {
            std::puts(",,,,,,,,,,,,,,,");
            continue;
        }
        int dt=s.misses+1, rad=std::min(22,11+4*s.misses);
        float px=std::clamp(s.x+dt*s.vx,0.f,float(W-1));
        float py=std::clamp(s.y+dt*s.vy,0.f,float(H-1));
        int ox=dic.tile.ox, oy=dic.tile.oy;
        std::printf("%d,%.6f,%.6f,%d,%d,%d,",dt,px,py,M+ox,M+oy,rad);
        // Read out the integer peak using the original const search on its loaded tile.
        Fit peak;
        peak.s=s.scale;
        if(dic.search(peak,rad,px-ox,py-oy)) {
            if(peak.margin!=f.margin) return 6;
            std::printf("%.0f,%.0f,",peak.x+ox,peak.y+oy);
        } else std::printf(",,");
        if(f.iterations)
            std::printf("%.5f,%.5f,%.6f,%.6f,%.6f,%.6f,%.5f,%d\n",
                f.x,f.y,f.s,f.rho,f.rmse,f.margin,f.confidence,f.iterations);
        else std::puts(",,,,,,0.00000,0");
    }
    return std::ferror(stdin)?7:0;
}
