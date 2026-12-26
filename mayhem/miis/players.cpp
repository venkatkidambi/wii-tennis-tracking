#include "players.h"
#include "../../vision/frozen/dic.inc"

namespace miis {
namespace {
using Pixel = const unsigned char*;
struct Color { float r,g,b; };
struct Point { float x,y; };
float square(float v) { return v*v; }
float distance(float dx,float dy) { return std::sqrt(dx*dx+dy*dy); }
float unit(float v) { return std::clamp(v,0.f,1.f); }

Color sample(Pixel image,float x,float y) {
    x=std::clamp(x,0.f,W-1.001f);
    y=std::clamp(y,0.f,H-1.001f);
    Pixel a=image+3*(int(y)*W+int(x)), b=a+3*W;
    float u=x-int(x),v=y-int(y);
    auto at=[&](int i) {
        float top=a[i]+u*(a[i+3]-a[i]);
        return top+v*(b[i]+u*(b[i+3]-b[i])-top);
    };
    return {at(0),at(1),at(2)};
}

// Soft masks for this team's dark hair/skin and green shirts.
float response(Color p,bool head) {
    auto [r,g,b]=p;
    if(head) return unit((148-std::max(g,b))/46)*unit((r-g+35)/29)*unit((r-b+25)/27);
    return unit((g-r-35)/50)*unit((b-r+14)/29)*unit((g-b-15)/34);
}

struct Part {
    Tracker dic{};
    std::array<Color,25> anchor;
    bool head;
    float height;
    Point last, velocity;
    int age;

    // Canonical coordinates keep the frozen 21-row support and 3-parameter solver.
    Point pitch(float scale) const {
        return {(head?.052f:.047f)*height*scale,.069f*height*scale};
    }
    void load(Pixel image,Point center,Point step,int half) {
        for(int j=-half;j<=half;++j) {
            for(int i=-half;i<=half;++i) {
                auto p=sample(image,center.x+i*step.x,center.y+j*step.y);
                dic.tile.a[(M+j)*S+M+i]=response(p,head);
            }
        }
    }
    Color interior(Pixel image,Point center,float scale,int i) const {
        float h=height*scale;
        return sample(image,center.x+(i%5-2)*.093f*h,center.y+(i/5-2)*.135f*h);
    }
    bool init(Pixel image,Box box,bool isHead) {
        head=isHead;
        height=box.height;
        last={box.x,box.y};
        velocity={};
        age=0;
        if(!(height>=10 && height<=80 && last.x>=height/2 && last.x<W-height/2 &&
             last.y>=height/2 && last.y<H-height/2)) return false;
        load(image,last,pitch(1),R);
        int n=0,k=0;
        for(int j=-R;j<=R;++j) for(int i=-halfWidth(j);i<=halfWidth(j);++i) {
            float v=dic.tile.a[(M+j)*S+M+i];
            dic.raw[n]=dic.ref[n]=v;
            ++n;
            if(i%2==0 && j%2==0) dic.coarse[k++]=v;
        }
        for(int i=0;i<25;++i) anchor[i]=interior(image,last,1,i);
        dic.sd=normalize(dic.ref);
        return dic.sd>.13f && normalize(dic.coarse)>.13f && verify(image,last,1)>.55f;
    }
    // Match raw interior RGB to the original palette, independent of correlation.
    float verify(Pixel image,Point center,float scale) const {
        int count=0;
        for(int i=0;i<25;++i) {
            auto p=interior(image,center,scale,i);
            if(response(p,head)<.4f) continue;
            for(auto q:anchor) {
                if(square(p.r-q.r)+square(p.g-q.g)+square(p.b-q.b)<square(65)) {
                    ++count;
                    break;
                }
            }
        }
        return count/25.f;
    }
    Region fit(Pixel image,Point center,float scale,int range) {
        Point step=pitch(scale);
        // range <= 22, plus GN drift 2, support 12.5 and bilinear halo.
        load(image,center,step,range+16);
        Fit f;
        if(!dic.search(f,range,M,M)) return {};
        float x0=f.x,y0=f.y;
        Fit best=f;
        for(int i=0;i<7;++i) {
            double d[3];
            if(!dic.linearize<3>(f,d) || f.rho<=best.rho) break;
            best=f;
            f.x=std::clamp(f.x+float(d[0]),x0-2,x0+2);
            f.y=std::clamp(f.y+float(d[1]),y0-2,y0+2);
            f.s=std::clamp(f.s+float(d[2]),.75f,1.25f);
            if(std::abs(f.x-best.x)+std::abs(f.y-best.y)+R*std::abs(f.s-best.s)<.01f) break;
        }
        if(best.rho<.52f || best.margin<.025f || best.rmse>1.12f*dic.sd) return {};
        Point p{center.x+(best.x-M)*step.x,center.y+(best.y-M)*step.y};
        float s=scale*best.s;
        if(p.x<0 || p.y<0 || p.x>=W || p.y>=H || s<.55f || s>1.55f) return {};
        float rgb=verify(image,p,s);
        if(rgb<(head?.60f:.44f)) return {};
        return {p.x,p.y,s,best.rho,rgb};
    }
    Region predict(Pixel image,float scale) {
        if(age>2) return {};
        Point p{last.x+(1+age)*velocity.x,last.y+(1+age)*velocity.y};
        return fit(image,p,scale,age?20:10);
    }
    void accept(Region r,bool restart) {
        if(!r.valid()) { age=std::min(4,age+1); return; }
        float gain=.7f/(age+1);
        if(restart || age>=3) velocity={};
        else velocity={.3f*velocity.x+gain*(r.x-last.x),.3f*velocity.y+gain*(r.y-last.y)};
        last={r.x,r.y};
        age=0;
    }
};

// Fixed-budget proposals, evaluated only during sustained loss.
struct Shirts {
    struct Cluster { float x,y; int n; };
    std::array<Cluster,24> list{};
    int size=0;
    bool scanned=false;
    void scan(Pixel image) {
        if(scanned) return;
        scanned=true;
        for(int y=1;y<H;y+=3) for(int x=1;x<W;x+=3) {
            Pixel p=image+(y*W+x)*3;
            if(p[1]-p[0]<75 || p[2]-p[0]<9 || p[1]-p[2]<25) continue;
            int i=0;
            while(i<size && square(list[i].x-x)+square(list[i].y-y)>square(18)) ++i;
            if(i==int(list.size())) continue;
            if(i==size) ++size;
            auto& c=list[i];
            ++c.n;
            c.x+=(x-c.x)/c.n;
            c.y+=(y-c.y)/c.n;
        }
    }
};

float quality(const Region& r) { return r.zncc+.35f*r.rgb; }

struct Player {
    static constexpr int maxHeadOnly=6;
    Part head,torso;
    Point offset;
    float scale, minScale, maxScale;
    int incomplete;
    Region pending;

    bool init(Pixel image,Seed seed,Pose& pose) {
        if(!head.init(image,seed.head,true) || !torso.init(image,seed.torso,false)) return false;
        pending={};
        scale=1;
        minScale=.66f;
        maxScale=1.42f;
        Region h{seed.head.x,seed.head.y,1,1,1}, t{seed.torso.x,seed.torso.y,1,1,1};
        if(!pair(h,t)) return false;
        pose=commit(h,t,Source::Seed);
        return true;
    }
    bool pair(Region h,Region t) const {
        if(!h.valid() || !t.valid()) return false;
        float height=head.height*h.scale;
        float dist=distance(h.x-t.x,h.y-t.y)/height;
        return dist>.27f && dist<1.30f && t.y>h.y-.52f*height &&
               std::abs(h.scale-t.scale)<.55f;
    }
    Pose commit(Region h,Region t,Source source) {
        bool restart=source==Source::Reacquired;
        head.accept(h,restart);
        torso.accept(t,restart);
        if(h.valid() && t.valid()) {
            incomplete=0;
            offset={t.x-h.x,t.y-h.y};
            scale=.75f*h.scale+.25f*t.scale;
        } else {
            ++incomplete;
            if(!h.valid() && !t.valid()) return {};
        }
        float x=h.valid() ? h.x+.5f*offset.x : t.x-.5f*offset.x;
        float y=h.valid() ? h.y+.5f*offset.y : t.y-.5f*offset.y;
        return {h,t,x,y,scale,source};
    }
    bool lost() const {
        // Keep a verified head for a few more frames during a dive.
        return incomplete>=3 && (head.age>0 || incomplete>=maxHeadOnly);
    }
    Pose search(Pixel image,Shirts& shirts) {
        shirts.scan(image);
        Region bestH,bestT;
        float best=0,alternative=0;
        for(int i=0;i<shirts.size;++i) {
            auto c=shirts.list[i];
            if(c.n<4 || c.n<.012f*square(head.height) || c.n>.070f*square(head.height)) continue;
            for(float s:{.85f,1.12f}) {
                Region t=torso.fit(image,{c.x,c.y},s,7);
                if(!t.valid() || t.scale<minScale-.08f || t.scale>maxScale+.08f) continue;
                Region h=head.fit(image,{t.x,t.y-.8f*s*head.height},s,17);
                if(!pair(h,t) || h.scale<minScale || h.scale>maxScale) continue;
                float score=quality(h)+quality(t)-.3f*std::abs(h.scale-t.scale);
                bool same=best && distance(bestT.x-t.x,bestT.y-t.y)<head.height*.6f;
                if(score>best) {
                    if(!same) alternative=best;
                    best=score; bestH=h; bestT=t;
                } else if(!same) alternative=std::max(alternative,score);
            }
        }
        if(best<1.95f || best-alternative<.12f) return {};
        return {bestH,bestT};
    }
    Pose confirm(Region h,Region t) {
        if(pending.valid() && h.valid() && distance(h.x-pending.x,h.y-pending.y)<head.height &&
           std::abs(h.scale-pending.scale)<.24f) {
            pending={};
            return commit(h,t,Source::Reacquired);
        }
        pending=h;
        return {};
    }
    Pose update(Pixel image) {
        Region h=head.predict(image,scale), t=torso.predict(image,scale);
        if(h.valid() && (h.scale<minScale || h.scale>maxScale)) h={};
        if(h.valid() && t.valid() && !pair(h,t)) {
            if(quality(h)>quality(t)) t={}; else h={};
        }
        // Let an independently localized partner correct a failed motion prior.
        if(h.valid() && !t.valid()) {
            t=torso.fit(image,{h.x+offset.x,h.y+offset.y},scale,18);
            if(!pair(h,t)) t={};
        } else if(t.valid() && !h.valid()) {
            h=head.fit(image,{t.x-offset.x,t.y-offset.y},scale,18);
            if(!pair(h,t) || h.scale<minScale || h.scale>maxScale) h={};
        }
        if(h.valid() && t.valid()) return commit(h,t,Source::Both);
        if(quality(h)<.94f) h={};
        if(quality(t)<.94f) t={};
        return commit(h,t,h.valid()?Source::Head:Source::Torso);
    }
};
} // namespace

struct Players::Impl {
    std::array<Player,2> team;
    std::uint64_t last=0;
    bool ready=false;
};
Players::Players():impl(std::make_unique<Impl>()) {}
Players::~Players()=default;
void Players::reset() { impl->ready=false; }

bool Players::update(std::uint64_t id,Pixel image,std::size_t bytes,Frame& out,
                     const std::array<Seed,2>* seeds) {
    out={};
    if(!image || bytes!=W*H*3) return false;
    auto& team=impl->team;
    if(seeds) {
        reset();
        if((*seeds)[0].head.height>=(*seeds)[1].head.height) return false;
        for(int i=0;i<2;++i) {
            if(!team[i].init(image,(*seeds)[i],out.players[i])) { out={}; return false; }
        }
        // Identical teammates, disjoint apparent head sizes in this camera view.
        float split=.5f*(team[0].head.height+team[1].head.height);
        team[0].maxScale=std::min(team[0].maxScale,split/team[0].head.height);
        team[1].minScale=std::max(team[1].minScale,split/team[1].head.height);
        impl->ready=true;
    } else {
        if(!impl->ready || id<=impl->last) return false;
        Shirts shirts;
        bool searching[2];
        auto& poses=out.players;
        for(int i=0;i<2;++i) {
            if(id-impl->last>1) {
                team[i].incomplete=Player::maxHeadOnly;
                team[i].pending={};
            }
            searching[i]=team[i].lost();
            poses[i]=searching[i] ? team[i].search(image,shirts) : team[i].update(image);
        }
        // Neither recovery can claim the other player's shirt.
        auto a=poses[0].torso,b=poses[1].torso;
        bool conflict=a.valid() && b.valid() && distance(a.x-b.x,a.y-b.y)<team[0].head.height;
        for(int i=0;i<2;++i) if(searching[i]) {
            poses[i]=team[i].confirm(conflict?Region{}:poses[i].head,poses[i].torso);
        }
    }
    out.id=id;
    impl->last=id;
    return true;
}
} // namespace miis
