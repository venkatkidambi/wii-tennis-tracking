// One callable per episode. Link vision/tracker.cpp as an unchanged translation unit.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "kinematics.h"
#include "frozen/dic.inc"
#include "frozen/recovery.inc"
#include "frozen/appearance.h"

namespace {
struct Initializer {
    Finder finder;
    Pool previous;

    bool locate(const RGB& rgb, int& x, int& y) {
        // Use Anchor's own no-sample color defaults until a real seed exists.
        static RGB blank;
        static const Anchor generic(blank,6,6);
        Pool current=finder.find(rgb,generic,0,0,W,H);
        State unknown{};
        unknown.misses=21; // disable the frozen short-gap gate with no prior pose
        int pick=current.link(previous,unknown);
        previous=current;
        if (pick<0) return false;
        const auto& c=current.items[pick];
        // The frozen template assumes a near-size ball with full support.
        if (c.r<4.5f || c.r>8.7f || c.x<R || c.x>=W-R || c.y<R || c.y>=H-R)
            return false;
        x=int(std::lround(c.x));
        y=int(std::lround(c.y));
        return true;
    }
};

struct Stream {
    std::unique_ptr<Initializer> init{new Initializer};
    tennis::Tracker tracker;
    rl1::Kinematics motion;
    tennis::FrameId last{};
};

constexpr auto name="rl1.Stream";
void destroy(PyObject* obj) {
    delete static_cast<Stream*>(PyCapsule_GetPointer(obj,name));
}

PyObject* update(PyObject* obj, PyObject* args) {
    const char* bytes;
    Py_ssize_t size;
    unsigned long long frame,ticks,vi;
    if (!PyArg_ParseTuple(args,"y#KKK",&bytes,&size,&frame,&ticks,&vi)) return nullptr;
    auto* s=static_cast<Stream*>(PyCapsule_GetPointer(obj,name));
    if (!s) return nullptr;
    tennis::FrameId id{frame,ticks,vi};
    if (!s->tracker.accepts(id,size) || (s->last.frame &&
        (frame!=s->last.frame+1 || vi!=s->last.sourceVI+1))) {
        PyErr_SetString(PyExc_ValueError,"invalid RGB or nonconsecutive RL-1 stream");
        return nullptr;
    }
    auto* data=reinterpret_cast<const unsigned char*>(bytes);
    int x=-1, y=-1;
    if (s->init) s->init->locate(*reinterpret_cast<const RGB*>(bytes),x,y);
    auto m=s->tracker.update(id,data,size,x,y);
    if (!m) {
        PyErr_SetString(PyExc_RuntimeError,"frozen tracker rejected input");
        return nullptr;
    }
    if (s->init && m->valid()) s->init.reset();
    s->last=id;
    auto q=s->motion.update(*m);
    return Py_BuildValue("s(ffffffffffff)",m->source,
        q[0],q[1],q[2],q[3],q[4],q[5],q[6],q[7],q[8],q[9],q[10],q[11]);
}

PyObject* create(PyObject*, PyObject*) {
    static PyMethodDef method={"update",update,METH_VARARGS,nullptr};
    auto stream=std::make_unique<Stream>();
    PyObject* obj=PyCapsule_New(stream.get(),name,destroy);
    if (!obj) return nullptr;
    stream.release();
    PyObject* callable=PyCFunction_New(&method,obj);
    Py_DECREF(obj);
    return callable;
}
PyMethodDef methods[]={{"create",create,METH_NOARGS,nullptr},{}};
PyModuleDef module={PyModuleDef_HEAD_INIT,"rl1_vision",nullptr,-1,methods};
}
PyMODINIT_FUNC PyInit_rl1_vision() {return PyModule_Create(&module);}
