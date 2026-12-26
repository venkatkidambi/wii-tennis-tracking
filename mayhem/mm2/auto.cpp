// Native image-only seed detection and MM-1 adapter. No emulation APIs.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "../miis/players.h"
#include <algorithm>

namespace {
using namespace miis;
constexpr int W=640,H=456;
using Pixel=const unsigned char*;
using Pair=std::array<Seed,2>;
struct Blob {
    float x=0,y=0;
    int count=0;
    void add(int i,int j) {
        ++count;
        x+=(i-x)/count; y+=(j-y)/count;
    }
};
float dist(float x,float y) { return std::hypot(x,y); }
bool shirt(Pixel p) {
    return p[1]-p[0]>74 && p[2]-p[0]>8 && p[1]-p[2]>24;
}

// Estimate apparent size from the area of the dark hair/skin above a green jersey.
// The score overlay, court and spectators must not become appearance anchors.
bool candidate(Pixel rgb,Blob b,Seed& out) {
    float h=std::clamp(std::sqrt(b.count*4.f/.27f),16.f,46.f);
    if(b.x<h || b.x>=W-h || b.y<1.55f*h || b.y>=H-h) return false;
    Blob head;
    for(int y=int(b.y-1.44f*h);y<b.y-.29f*h;++y) {
        for(int x=int(b.x-.66f*h);x<=b.x+.66f*h;++x) {
            Pixel p=rgb+(y*W+x)*3;
            if(p[1]<121 && p[2]<110 && p[0]+17>=p[1] && p[0]+12>=p[2]) head.add(x,y);
        }
    }
    if(head.count<.26f*h*h || head.count>.82f*h*h) return false;
    h=std::clamp(std::sqrt(head.count/.48f),.87f*h,1.13f*h);
    float dy=(b.y-head.y)/h;
    if(dy<.58f || dy>1.08f || std::abs(head.x-b.x)>.41f*h) return false;
    out={{head.x,head.y,h},{b.x,b.y,.75f*h}};
    return true;
}

bool locate(Pixel rgb,Pair& pair) {
    std::array<Blob,32> parts{};
    int n=0;
    for(int y=1;y<H;y+=2) for(int x=1;x<W;x+=2) {
        if(!shirt(rgb+3*(y*W+x))) continue;
        int i=0;
        while(i<n && (std::abs(x-parts[i].x)>14 || std::abs(y-parts[i].y)>19)) ++i;
        if(i==int(parts.size())) return false;
        if(i==n) ++n;
        parts[i].add(x,y);
    }
    int found=0;
    for(int i=0;i<n;++i) {
        Seed s;
        if(parts[i].count<12 || !candidate(rgb,parts[i],s)) continue;
        if(found==2) return false;
        pair[found++]=s;
    }
    if(found!=2) return false;
    if(pair[0].head.height>pair[1].head.height) std::swap(pair[0],pair[1]);
    auto a=pair[0].head,b=pair[1].head;
    return a.height>=14 && a.height<29 && b.height>=27 && b.height<=50 &&
           b.height>1.26f*a.height && b.y>a.y+1.3f*b.height;
}

struct Stream {
    Players engine;
    Pair previous{};
    float height[2]{};
    int streak=0, lost=0;
    bool ready=false;
    Frame step(std::uint64_t id,Pixel rgb) {
        Frame out{id,{}};
        if(!ready) {
            Pair p;
            if(!locate(rgb,p)) { streak=0; return out; }
            for(int i=0;i<2 && streak;++i) {
                auto a=p[i].head,b=previous[i].head;
                if(dist(a.x-b.x,a.y-b.y)>.38f*a.height ||
                   std::abs(a.height-b.height)>.21f*a.height) streak=0;
            }
            previous=p;
            if(++streak<3) return out;
            if(!engine.update(id,rgb,W*H*3,out,&p)) { streak=0; return {id,{}}; }
            ready=true;
            for(int i=0;i<2;++i) height[i]=p[i].head.height;
        } else {
            if(!engine.update(id,rgb,W*H*3,out)) return {id,{}};
            // Give MM-1 its own recovery interval before trying a fresh pair.
            lost=(out.players[0].source==Source::Missing ||
                  out.players[1].source==Source::Missing) ? lost+1:0;
            if(lost>=30) { ready=false; streak=lost=0; }
        }
        return out;
    }
};

constexpr auto tag="MM2.Players";
void destroy(PyObject* obj) { delete static_cast<Stream*>(PyCapsule_GetPointer(obj,tag)); }
PyObject* update(PyObject* obj,PyObject* args) {
    const char* data;
    Py_ssize_t size;
    unsigned long long id;
    if(!PyArg_ParseTuple(args,"y#K",&data,&size,&id)) return nullptr;
    if(size!=W*H*3) { PyErr_SetString(PyExc_ValueError,"expected 640x456 RGB24"); return nullptr; }
    auto& s=*static_cast<Stream*>(PyCapsule_GetPointer(obj,tag));
    Frame f=s.step(id,reinterpret_cast<Pixel>(data));
    auto* pair=PyTuple_New(2);
    if(!pair) return nullptr;
    constexpr const char* types[]={"missing","seed","both","head","torso","reacquired"};
    for(int i=0;i<2;++i) {
        auto& p=f.players[i];
        auto* v=Py_BuildValue("(sffffffff)",types[int(p.source)],p.x,p.y,p.scale,
                              p.scale*s.height[i],p.head.x,p.head.y,p.torso.x,p.torso.y);
        if(!v) { Py_DECREF(pair); return nullptr; }
        PyTuple_SET_ITEM(pair,i,v);
    }
    return pair;
}
PyObject* create(PyObject*,PyObject*) {
    static PyMethodDef method={"update",update,METH_VARARGS,nullptr};
    auto stream=std::make_unique<Stream>();
    PyObject* obj=PyCapsule_New(stream.get(),tag,destroy);
    if(!obj) return nullptr;
    stream.release();
    auto* callable=PyCFunction_New(&method,obj);
    Py_DECREF(obj);
    return callable;
}
PyMethodDef methods[]={{"create",create,METH_NOARGS,nullptr},{}};
PyModuleDef module={PyModuleDef_HEAD_INIT,"mm2_miis",nullptr,-1,methods};
}
PyMODINIT_FUNC PyInit_mm2_miis() {return PyModule_Create(&module);}
