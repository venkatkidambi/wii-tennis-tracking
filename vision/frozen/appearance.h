// Included after M6. All scales and coordinates are in original RGB pixels.
namespace {
constexpr float seedRadius=6.6f;
float sq(float x) {return x*x;}
float distance2(float x,float y) {return sq(x)+sq(y);}

struct Anchor {
    int yellowGap=0, redGap=0;
    explicit Anchor(const RGB& frame,int cx,int cy) {
        int ny=0,nr=0;
        for(int y=-6;y<=6;++y) for(int x=-6;x<=6;++x) if(x*x+y*y<=36) {
            const auto& p=frame.p[cy+y][cx+x];
            int d=p[0]-p[1];
            if(p[0]<130 || p[0]-p[2]<95) continue;
            if(d>=-8 && d<45) {yellowGap+=d; ++ny;}
            if(d>=55) {redGap+=d; ++nr;}
        }
        // Separate the two cap colors using their seed R-G contrast.
        yellowGap=ny ? std::clamp(yellowGap/ny+24,30,45):40;
        redGap=nr ? std::clamp(redGap/nr/2,45,60):50;
    }
    enum { Other,Yellow,Red,Seam };
    int color(const unsigned char* p) const {
        int r=p[0],g=p[1],b=p[2],d=r-g;
        if(r>=145 && d>=-7 && d<=yellowGap && g>=120 && g-b>=88) return Yellow;
        // The red cap is redder than the orange hands and faces.
        if(r>=100 && d>=redGap && r-b>=65 && g>=b+8 && 2*d>=3*(g-b)) return Red;
        return r>=215 && g>=210 && b>=160 ? Seam:Other;
    }
    struct Evidence {
        float fill,outer,offset;
        int yellow,red,seam,deepRed;
        bool compact() const {return fill>=.31f && fill>outer+.11f && offset<.56f;}
    };
    // A disk and a surrounding annulus, independent of DIC's scalar channel.
    Evidence inspect(const RGB& frame,float x,float y,float r) const {
        int n=0,m=0,ring=0,ny=0,nr=0,nw=0,deep=0;
        float sx=0,sy=0;
        float inner=sq(r+.35f),outer=sq(r*1.58f+.75f);
        int bound=int(r*1.58f+2);
        for(int j=std::max(0,int(y)-bound);j<=std::min(H-1,int(y)+bound);++j)
            for(int i=std::max(0,int(x)-bound);i<=std::min(W-1,int(x)+bound);++i) {
                float d=distance2(i-x,j-y);
                if(d>outer) continue;
                const auto& p=frame.p[j][i];
                int c=color(p);
                bool cap=c==Yellow || c==Red;
                if(d<=inner) {
                    ++n; ny+=c==Yellow; nr+=c==Red; nw+=c==Seam;
                    deep+=c==Red && p[0]-p[1]>=85 && 2*(p[1]-p[2])<=p[0]-p[1];
                    if(cap) {sx+=i-x; sy+=j-y;}
                } else {++m; ring+=cap;}
            }
        return {float(ny+nr)/std::max(n,1),float(ring)/std::max(m,1),
                std::sqrt(distance2(sx,sy))/(r*std::max(ny+nr,1)),ny,nr,nw,deep};
    }
    const char* veto(const RGB& image,const State& last,const Fit& f) const {
        float r=std::max(1.8f,seedRadius*f.s);
        auto e=inspect(image,f.x,f.y,r);
        if(!e.compact()) return "geometry";
        int dt=last.misses+1;
        float jump=distance2(f.x-last.x-dt*last.vx,f.y-last.y-dt*last.vy);
        bool both=e.yellow && e.red;
        if(jump>sq(1.2f+.80f*r+.55f*last.misses) && (!both || e.fill<.42f)) return "motion";
        // A rotating ball may show just one face on a smooth trajectory.
        if(!e.yellow && ((!e.seam && e.deepRed*4<e.red) || jump>sq(1.0f+.45f*r))) return "appearance";
        if(jump>sq((3+1.7f*r)*dt) ||
           (std::abs(f.s-last.scale)>.21f*last.scale && jump>sq((1+r)*dt)))
            return "history";
        return nullptr;
    }
};

struct Candidate {
    float x,y,r,vx=0,vy=0;
    int age=1;
};
struct Pool {
    static constexpr int capacity=24;
    Candidate items[capacity];
    int size=0;
    bool overflow=false;
    void add(Candidate c) {
        if(size<capacity) items[size++]=c;
        else overflow=true;
    }
    // Three consecutive observations. Reject ambiguous predecessor links.
    int link(const Pool& prev,const State& last) {
        if(overflow || prev.overflow) return -2;
        int pick=-1;
        for(int i=0;i<size;++i) {
            auto& a=items[i];
            // Short gaps still constrain travel. The bound grows to cover the field.
            int dt=last.misses;
            if(dt<=20 && distance2(a.x-last.x,a.y-last.y)>
                sq(6+dt*(5+3.5f*seedRadius*last.scale+dt))) continue;
            const Candidate* match=nullptr;
            for(int j=0;j<prev.size;++j) {
                auto& b=prev.items[j];
                float dx=a.x-b.x,dy=a.y-b.y;
                if(std::abs(a.r-b.r)>1+.28f*b.r || distance2(dx,dy)>sq(5+3.5f*b.r)) continue;
                if(b.age>=2 && distance2(dx-b.vx,dy-b.vy)>sq(2.1f+.48f*b.r)) continue;
                if(match) {match=nullptr; break;}
                match=&b;
            }
            if(!match) continue;
            a.vx=a.x-match->x; a.vy=a.y-match->y; a.age=match->age+1;
            if(a.age<3 || distance2(a.vx+match->vx,a.vy+match->vy)<sq(1.5f)) continue;
            pick=pick==-1 ? i:-2;
        }
        return pick;
    }
};

struct Finder {
    // Two-pixel guard for stepping over a one-pixel white seam.
    static constexpr int stride=W+4, cap=768;
    unsigned char mask[(H+4)*stride];
    int queue[cap];
    Pool find(const RGB& image,const Anchor& anchor,int x0,int y0,int x1,int y1) {
        Pool out{};
        int w=x1-x0+4;
        for(int y=y0;y<y1+4;++y) {
            auto* row=mask+y*stride+x0;
            if(y<y0+2 || y>=y1+2) { std::memset(row,0,w); continue; }
            row[0]=row[1]=row[w-2]=row[w-1]=0;
            for(int x=x0;x<x1;++x) row[x-x0+2]=anchor.color(image.p[y-2][x]);
        }
        constexpr int adj[]={1,-1,stride,-stride,stride+1,stride-1,-stride+1,-stride-1};
        for(int y=y0+2;y<y1+2;++y) for(int x=x0+2;x<x1+2;++x) {
            int root=y*stride+x;
            if(mask[root]!=Anchor::Yellow) continue;
            queue[0]=root; mask[root]=0;
            int count=1,sx=0,sy=0,l=x,t=y,r=x,b=y;
            bool vividYellow=false,vividRed=false;
            for(int k=0;k<count;++k) {
                int idx=queue[k],i=idx%stride,j=idx/stride;
                const auto& p=image.p[j-2][i-2];
                // A pale highlight on a shirt or seat can satisfy the loose mask.
                vividYellow|=p[0]-p[1]<=anchor.yellowGap && p[1]-p[2]>=110;
                vividRed|=p[0]-p[1]>=60 && p[0]-p[2]>=100 && p[2]<=90;
                sx+=i; sy+=j;
                l=std::min(l,i); r=std::max(r,i); t=std::min(t,j); b=std::max(b,j);
                for(int step:adj) {
                    int q=idx+step;
                    if(mask[q]==Anchor::Seam) q+=step;
                    if((mask[q]==Anchor::Yellow || mask[q]==Anchor::Red) && count<cap) {
                        mask[q]=0; queue[count++]=q;
                    }
                }
            }
            int a=r-l+1,h=b-t+1;
            if(count<8 || count>365 || !vividRed || !vividYellow || a<3 || h<3 || a>23 || h>23 ||
               std::min(a,h)<.53f*std::max(a,h) || count<.36f*a*h ||
               l==x0+2 || t==y0+2 || r==x1+1 || b==y1+1) continue;
            float cx=.5f*(float(sx)/count+.5f*(l+r))-2,cy=.5f*(float(sy)/count+.5f*(t+b))-2;
            float best=.28f,scale=0;
            // Evaluate multiple physical radii near the component diameter.
            for(float radius : {1.8f,2.3f,2.9f,3.6f,4.5f,5.6f,7.f,8.7f,10.5f}) {
                if(radius<.16f*(a+h) || radius>.36f*(a+h)) continue;
                auto e=anchor.inspect(image,cx,cy,radius);
                float score=e.fill-e.outer-e.offset*.5f;
                if(e.compact() && e.yellow && e.red && score>best) {
                    best=score; scale=radius;
                }
            }
            if(scale) out.add({cx,cy,scale});
        }
        return out;
    }
};
} // namespace
