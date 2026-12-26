// RGB-only, one 640 x 456 frame. No emulator state or previous mapping.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <cmath>

namespace {
constexpr int W=640, H=456;
constexpr double service=.54, singles=.75;
struct Image {
    const unsigned char* data;
    const unsigned char* operator()(int x,int y) const { return data+3*(W*y+x); }
    bool line(int x,int y) const {
        auto p=(*this)(x,y);
        return p[2]>154 && p[1]>214 && p[0]>201;
    }
};

// Broadcast camera has level baselines. Projected center and doubles
// half-width are affine functions of row. Anchor at the near service line.
struct Map {
    double s,c,w,dc,dw,k;
    double center(double v) const { return c+dc*(v-s); }
    double width(double v) const { return w+dw*(v-s); }
    double depth(double v) const { return service+k*(v-s)/width(v); }
    double row(double z) const { return s+w*(z-service)/(k-dw*(z-service)); }
};

struct Line {
    double intercept,slope;
    bool fit(Image img,int s,int begin,int end,int radius) {
        double n=0, t=0, tt=0, x=0, tx=0;
        for (int y=begin;y<=end;y+=2) {
            int j=y-s, u=std::lround(intercept+slope*j);
            if (u<radius || u>=W-radius) continue;
            int m=0,sum=0;
            for (int i=u-radius;i<=u+radius;++i) {
                if (img.line(i,y)) { ++m; sum+=i; }
            }
            if (m<1 || m>8) continue;
            double px=double(sum)/m;
            ++n; t+=j; tt+=j*j; x+=px; tx+=j*px;
        }
        if (n<.22*(end-begin) || n*tt-t*t<400*n*n) return false;
        slope=(n*tx-x*t)/(n*tt-t*t);
        intercept=(x-slope*t)/n;
        return true;
    }
};

// Return the longest horizontal stripe, allowing breaks at characters.
bool stripe(Image img,int y,int& left,int& right) {
    int start=0,prev=-100,n=0,best=0;
    for(int x=0;x<W;++x) {
        if (!img.line(x,y)) continue;
        if (x-prev>38) { start=x; n=0; }
        prev=x;
        if (++n>best) { best=n; left=start; right=x; }
    }
    return best>174 && right-left>224 && right-left<356;
}

bool refine(Image img,Map& m,int lo,int hi,int r) {
    Line l{m.c-singles*m.w,m.dc-singles*m.dw};
    Line h{m.c+singles*m.w,m.dc+singles*m.dw};
    if (!l.fit(img,int(m.s),lo,hi,r) || !h.fit(img,int(m.s),lo,hi,r)) return false;
    m.c=(l.intercept+h.intercept)*.5;
    m.w=(h.intercept-l.intercept)/(2*singles);
    m.dc=(l.slope+h.slope)*.5;
    m.dw=(h.slope-l.slope)/(2*singles);
    return m.dw>.52 && m.dw<.75 && std::abs(m.dc)<.48 && m.w>145 && m.w<240;
}

// Find a baseline over the predicted court width, ignoring the stands.
double baseline(Image img,const Map& m,int lo,int hi) {
    int first=-1,last=-1;
    for(int y=std::max(1,lo);y<=std::min(hi,H-1);++y) {
        double w=m.width(y),c=m.center(y);
        int a=std::max(0,int(c-w)), b=std::min(W-1,int(c+w));
        if (w<75 || b-a<145) continue;
        int n=0;
        for (int x=a;x<=b;x+=4) n+=img.line(x,y);
        if (4*n>.58*(b-a)) {
            if (first<0) first=y;
            last=y;
        } else if (first>=0) break;
    }
    return .5*(first+last);
}

bool calibrate(Image img,Map& m) {
    for (int s=184;s<367;++s) {
        int n=0;
        for(int x=0;x<W;x+=4) n+=img.line(x,s);
        if (n<44) continue;
        int a=0,b=0;
        if (!stripe(img,s,a,b)) continue;
        double c=.5*(a+b), w=(b-a-3)/(2*singles);
        m={double(s),c,w,.635*(c-319.5)/w,.635,0};
        if (!refine(img,m,s-58,s+78,13)) continue;
        if (!refine(img,m,s-98,std::min(s+96,H-1),6)) continue;
        // The net and far service line can also be bright. Check that
        // singles stripes meet the two ends of this horizontal line.
        if (std::abs(m.c-c)+singles*std::abs(m.w-w)>12) continue;
        double sy=baseline(img,m,s-2,s+4);
        if (sy<0) continue;
        double f=baseline(img,m,s-int(.86*m.w),s-int(.64*m.w));
        double btm=baseline(img,m,s+int(.43*m.w),s+int(.85*m.w));
        m.c=m.center(sy); m.w=m.width(sy); m.s=sy;
        if (f<0 && btm<0) continue;
        double kf=(1+service)*m.width(f)/(sy-f);
        double kb=(1-service)*m.width(btm)/(btm-sy);
        if (f>=0 && btm>=0 && std::abs(kf-kb)>.07) continue;
        m.k=f<0?kb:btm<0?kf:.5*(kf+kb);
        if (m.k>.86 && m.k<1.4) return true;
    }
    return false;
}

struct Point { double u=NAN,v=NAN; };

// Look along the near-vertical line below the measured ball. Its shadow is
// a small dark grass ellipse with perspective-dependent width and flattening.
Point shadow(Image img,const Map& m,double u,double v,double diameter) {
    if (!(u>=0 && u<W && v>=0 && v<H && diameter>0 && diameter<40)) return {};
    double best=24;
    Point result;
    int lo=std::max({12,int(m.row(-1.55)),int(v+.5*diameter)});
    for(int y=lo;y<H-10;++y) {
        double w=m.width(y);
        // Independent scale check. The ball spans about 5% of a projected
        // doubles half-width. A shadow on another depth plane is suspect.
        if (w<68 || w>340 || diameter*19<.84*w || diameter*19>1.10*w) continue;
        int rx=std::lround(.035*w),ry=std::max(2,int(std::lround(.000095*w*w+1)));
        if (y+ry>=H) continue;
        // Perspective pulls the foot towards image center on high arcs.
        double mid=u+(319.5-u)*(y-v)/3200;
        for (int x=std::max(rx,int(mid)-2);x<=std::min(W-1-rx,int(mid)+3);++x) {
            auto p=img(x,y);
            int g=p[1];
            if (g>134 || g<42 || g<p[0] || g-p[0]>42 || p[2]*3<g || p[2]*3>2*g) continue;
            int l=img(x-rx,y)[1], r=img(x+rx,y)[1], a=img(x,y-ry)[1], b=img(x,y+ry)[1];
            if (std::min(a,b)<g+29 || std::max(l,r)<g+29) continue;
            int inner=rx/3;
            double dark=(2*g+img(x-inner,y)[1]+img(x+inner,y)[1])*.25;
            double bright=0;
            int grass=0;
            for (int j : {-1,1}) for (int i : {-1,0,1}) {
                auto q=img(x+i*rx,y+j*ry);
                bright+=q[1];
                grass+=q[1]>130 && q[1]>q[0] && q[2]+48<q[1];
            }
            if (grass<5 || dark>bright/6*.72) continue;
            // A tiny far shadow may touch a character on one side. Demand
            // a darker core in that case, and reject blue-gray Mii shadows.
            if (std::min(l,r)<g+29 && (w>125 || g>bright/6*.56)) continue;
            if (w<120 && p[2]>.60*g) continue;
            double score=(bright/6-dark)-.3*std::abs(l-r)-.45*std::abs(a-b)
                         -4*std::abs(mid-x)-12*std::abs(diameter*19/w-1);
            if (score>best) { best=score; result={double(x),double(y)}; }
        }
    }
    return result;
}

// The visible stance, not the head center, is on the plane. Collect
// near-neutral shoe pixels below the tracked green torso, excluding lines.
Point feet(Image img,double x,double y,double h) {
    if (!(x>=0 && x<W && y>=0 && y<H && h>12 && h<65)) return {};
    double sx=0,sy=0,n=0;
    int last=0;
    for (int j=int(y+.65*h);j<std::min(double(H),y+1.38*h);++j) {
        int count=0;
        double sum=0;
        for(int i=std::max(0,int(x-.72*h));i<=std::min(W-1,int(x+.72*h));++i) {
            auto p=img(i,j);
            if (p[1]<137 || std::abs(p[0]-p[1])>13 || p[2]+33<p[1] || p[2]>p[1]+5) continue;
            if (p[1]>248 && p[2]<244) continue;
            ++count; sum+=i;
        }
        if (count<2 || count>.86*h) continue;
        n+=count; sx+=sum; sy+=count*j; last=j;
    }
    if (n<.032*h*h || last-y<.79*h || last>H-3) return {};
    return {sx/n,.5*(last+sy/n)};
}

PyObject* analyse(PyObject*,PyObject* args) {
    Py_buffer buf;
    double u,v,d,fx,fy,fh,bx,by,bh;
    if (!PyArg_ParseTuple(args,"y*ddddddddd",&buf,&u,&v,&d,&fx,&fy,&fh,&bx,&by,&bh)) return nullptr;
    if (buf.len!=W*H*3) {
        PyBuffer_Release(&buf);
        return PyErr_Format(PyExc_ValueError,"expected packed 640x456 RGB8");
    }
    Image img{static_cast<const unsigned char*>(buf.buf)};
    Map m{};
    if (!calibrate(img,m)) { PyBuffer_Release(&buf); Py_RETURN_NONE; }
    Point ball=shadow(img,m,u,v,d), front=feet(img,fx,fy,fh), back=feet(img,bx,by,bh);
    PyBuffer_Release(&buf);
    return Py_BuildValue("(dddddd)(dd)(dd)(dd)",m.s,m.c,m.w,m.dc,m.dw,m.k,
                         ball.u,ball.v,front.u,front.v,back.u,back.v);
}
PyMethodDef methods[]={{"analyse",analyse,METH_VARARGS,nullptr},{nullptr,nullptr,0,nullptr}};
PyModuleDef module={PyModuleDef_HEAD_INIT,"court_rgb",nullptr,-1,methods,nullptr,nullptr,nullptr,nullptr};
}
PyMODINIT_FUNC PyInit_court_rgb() { return PyModule_Create(&module); }
