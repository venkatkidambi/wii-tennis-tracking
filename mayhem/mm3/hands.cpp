// Two independent torso-relative grip registrations. The crop and scratch are reused.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <memory>
#include "../../vision/frozen/dic.inc"

namespace {
using Pixel = const unsigned char*;
constexpr int Side=160, Pixels=Side*Side;
struct Grip {
    float x=NAN,y=NAN,s=NAN,rho=0,conf=0;
    bool valid() const { return std::isfinite(x); }
};
float sat(float x) { return std::clamp(x,0.f,1.f); }
float green(Pixel p) {
    int r=p[0],g=p[1],b=p[2];
    return sat((g-r-32)/45.f)*sat((b-r+10)/26.f)*sat((g-b-9)/28.f);
}

struct Crop {
    unsigned char mask[Pixels];
    int queue[Pixels];
    int left,top,width,height;
    void prepare(Pixel rgb,float tx,float ty,float h) {
        int radius=std::min(79,int(1.55f*h+1));
        left=std::max(0,int(tx)-radius);
        top=std::max(0,int(ty)-radius);
        width=std::min(W,int(tx)+radius+1)-left;
        height=std::min(H,int(ty)+radius+1)-top;
        for(int y=0;y<height;++y) {
            Pixel line=rgb+3*((y+top)*W+left);
            for(int x=0;x<width;++x) mask[y*Side+x]=green(line+3*x)>.49f;
        }
    }
    int blob(int start,float& cx,float& cy) {
        queue[0]=start;
        mask[start]=0;
        int n=1,sx=0,sy=0;
        for(int j=0;j<n;++j) {
            int i=queue[j],x=i%Side,y=i/Side;
            sx+=x; sy+=y;
            auto add=[&](int k) {
                if(mask[k]) { mask[k]=0; queue[n++]=k; }
            };
            if(x) add(i-1);
            if(x+1<width) add(i+1);
            if(y) add(i-Side);
            if(y+1<height) add(i+Side);
        }
        cx=left+float(sx)/n;
        cy=top+float(sy)/n;
        return n;
    }
};

struct Hand {
    Tracker dic{};
    Grip last;
    float dx=0,dy=0,vx=0,vy=0;
    int gap=0;

    Hand() {
        // Circular green glove, slightly taller than wide in XFB pixels.
        // Keep this reference immutable when the shaft changes orientation.
        int n=0,k=0;
        for(int j=-R;j<=R;++j) for(int i=-halfWidth(j);i<=halfWidth(j);++i) {
            float z=sat(3.4f-3.f*std::sqrt(i*i/25.f+j*j/42.f));
            dic.raw[n]=dic.ref[n]=z;
            ++n;
            if(i%2==0 && j%2==0) dic.coarse[k++]=z;
        }
        dic.sd=normalize(dic.ref);
        normalize(dic.coarse);
    }
    Grip fit(Pixel rgb,float cx,float cy,float h,float prior) {
        const float step=.022f*h;
        for(int j=-18;j<=18;++j) {
            float y=cy+step*j;
            int iy=int(y);
            float v=y-iy;
            Pixel line=rgb+3*(iy*W);
            for(int i=-18;i<=18;++i) {
                float x=cx+step*i;
                Pixel p=line+3*int(x);
                float u=x-int(x);
                float a=(1-u)*green(p)+u*green(p+3);
                float b=(1-u)*green(p+3*W)+u*green(p+3*W+3);
                dic.tile.a[(M+j)*S+M+i]=a+v*(b-a);
            }
        }
        Fit f;
        if(!dic.search(f,3,M,M)) return {};
        Fit best=f;
        for(int j=0;j<6;++j) {
            double d[3];
            if(!dic.linearize<3>(f,d) || f.rho<=best.rho) break;
            best=f;
            f.x=std::clamp(f.x+float(d[0]),M-3.f,M+3.f);
            f.y=std::clamp(f.y+float(d[1]),M-3.f,M+3.f);
            f.s=std::clamp(f.s+float(d[2]),.67f,1.36f);
            if(std::abs(d[0])+std::abs(d[1])+6*std::abs(d[2])<.015) break;
        }
        if(best.rho<.56f || best.rmse>.41f) return {};
        float x=cx+step*(best.x-M),y=cy+step*(best.y-M);
        // Evidence independent of the ZNCC fit. Dark grip ends and nearby blue shaft.
        int black=0,blue=0;
        int r=int(.46f*h);
        for(int j=-r;j<=r;++j) for(int i=-r;i<=r;++i) {
            int xx=int(x)+i, yy=int(y)+j;
            if(xx<0 || yy<0 || xx>=W || yy>=H) continue;
            Pixel p=rgb+3*(yy*W+xx);
            if(i*i+j*j<.095f*h*h && std::max({p[0],p[1],p[2]})<74) ++black;
            if(p[2]-p[0]>45 && p[2]-p[1]>18) ++blue;
        }
        float dark=black/(h*h),color=blue/(h*h);
        if(dark<.009f || (color<.003f && (dark<.020f || best.rho<.72f))) return {};
        float confidence=best.rho*.64f+.15f*sat(dark/.04f)+.13f*sat(color/.018f)+.08f*prior;
        return {x,y,best.s,best.rho,confidence};
    }
    Grip update(Pixel rgb,Crop& crop,float tx,float ty,float h) {
        Grip best;
        float second=0;
        if(std::isfinite(tx) && std::isfinite(ty) && tx>=0 && tx<W && ty>=0 && ty<H && h>=10 && h<=65) {
            crop.prepare(rgb,tx,ty,h);
            for(int y=0;y<crop.height;++y) for(int x=0;x<crop.width;++x) {
                int i=y*Side+x;
                if(!crop.mask[i]) continue;
                float cx,cy;
                int n=crop.blob(i,cx,cy);
                if(n<.013f*h*h) continue;
                // A glove can touch the shirt. Look for a small lobe with
                // strong green-to-background contrast next to the black grip.
                if(n>.092f*h*h) {
                    float rank=0;
                    int radius=std::max(3,int(.17f*h));
                    for(int j=0;j<n;j+=2) {
                        int u=crop.queue[j]%Side+crop.left, v=crop.queue[j]/Side+crop.top;
                        if(u<radius || u>=W-radius || v<radius || v>=H-radius ||
                           std::hypot(u-tx,v-ty)<.23f*h) continue;
                        int dark=0,inside=0,outside=0;
                        for(auto d:{-1,1}) for(auto k:{-1,0,1}) {
                            for(int step:{d+k*W,k+d*W}) {
                                Pixel p=rgb+3*(v*W+u+step*radius);
                                dark+=std::max({p[0],p[1],p[2]})<74;
                                outside+=green(p)>.4f;
                                inside+=green(rgb+3*(v*W+u+step*(radius/3)))>.4f;
                            }
                        }
                        float score=inside-outside+.25f*dark;
                        if(dark>=2 && score>rank) { rank=score; cx=u; cy=v; }
                    }
                    if(rank<8) continue;
                }
                float dist=std::hypot(cx-tx,cy-ty)/h;
                if(dist<.16f || dist>1.48f || cx<h*.41f || cx>W-2-h*.41f ||
                   cy<h*.41f || cy>H-2-h*.41f) continue;
                float prior=last.valid()?sat(1-std::hypot((cx-tx)/h-dx-vx,(cy-ty)/h-dy-vy)/.6f):0;
                Grip g=fit(rgb,cx,cy,h,prior);
                if(g.conf>best.conf) { second=best.conf; best=g; }
                else second=std::max(second,g.conf);
            }
        }
        if(best.conf<(last.valid()?.63f:.68f) || best.conf-second<.08f) best={};
        if(best.valid()) {
            float x=(best.x-tx)/h,y=(best.y-ty)/h;
            vx=last.valid()?.65f*(x-dx)+.35f*vx:0;
            vy=last.valid()?.65f*(y-dy)+.35f*vy:0;
            dx=x; dy=y;
            gap=0;
        } else gap=std::min(gap+1,100);
        last=best;
        return best;
    }
};
struct Stream {
    Crop crop;
    Hand hands[2];
    unsigned long long last=0;
};
constexpr auto tag="mm3.Hands";
void destroy(PyObject* o) { delete static_cast<Stream*>(PyCapsule_GetPointer(o,tag)); }
PyObject* update(PyObject* o,PyObject* args) {
    const char* rgb;
    Py_ssize_t size;
    unsigned long long id;
    float x[2],y[2],h[2];
    if(!PyArg_ParseTuple(args,"y#Kffffff",&rgb,&size,&id,&x[0],&y[0],&h[0],&x[1],&y[1],&h[1]))
        return nullptr;
    auto& s=*static_cast<Stream*>(PyCapsule_GetPointer(o,tag));
    if(size!=W*H*3 || (s.last && s.last+1!=id)) {
        PyErr_SetString(PyExc_ValueError,"invalid hand stream"); return nullptr;
    }
    s.last=id;
    auto* pair=PyTuple_New(2);
    if(!pair) return nullptr;
    for(int i=0;i<2;++i) {
        auto& hand=s.hands[i];
        bool recovery=hand.gap>0;
        auto g=hand.update(reinterpret_cast<Pixel>(rgb),s.crop,x[i],y[i],h[i]);
        auto* row=Py_BuildValue("(fffffi)",g.x,g.y,g.s,g.rho,g.conf,int(g.valid() && recovery));
        if(!row) { Py_DECREF(pair); return nullptr; }
        PyTuple_SET_ITEM(pair,i,row);
    }
    return pair;
}
PyObject* create(PyObject*,PyObject*) {
    static PyMethodDef method={"update",update,METH_VARARGS,nullptr};
    auto stream=std::make_unique<Stream>();
    auto* obj=PyCapsule_New(stream.get(),tag,destroy);
    if(!obj) return nullptr;
    stream.release();
    auto* callable=PyCFunction_New(&method,obj);
    Py_DECREF(obj);
    return callable;
}
PyMethodDef methods[]={{"create",create,METH_NOARGS,nullptr},{}};
PyModuleDef module={PyModuleDef_HEAD_INIT,"mm3_hands",nullptr,-1,methods};
}
PyMODINIT_FUNC PyInit_mm3_hands() {return PyModule_Create(&module);}
