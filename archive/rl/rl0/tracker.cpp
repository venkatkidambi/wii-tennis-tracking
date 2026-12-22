// A fresh, unseeded frozen tracker per episode. No M8 global stream or panel.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "tracker.h"

namespace {
constexpr auto name = "rl0.Tracker";

void destroy(PyObject* capsule) {
    delete static_cast<tennis::Tracker*>(PyCapsule_GetPointer(capsule, name));
}

PyObject* update(PyObject* capsule, PyObject* args) {
    const char* data;
    Py_ssize_t size;
    unsigned long long frame, ticks, vi;
    int x = -1, y = -1;
    if (!PyArg_ParseTuple(args, "y#KKK|ii", &data, &size, &frame, &ticks, &vi, &x, &y))
        return nullptr;
    auto* tracker = static_cast<tennis::Tracker*>(PyCapsule_GetPointer(capsule, name));
    if (!tracker) return nullptr;
    auto m = tracker->update({frame,ticks,vi}, reinterpret_cast<const unsigned char*>(data), size, x, y);
    if (!m) Py_RETURN_NONE;
    return Py_BuildValue("ssfff", m->phase, m->source, m->x, m->y, m->diameter);
}

PyObject* create(PyObject*, PyObject*) {
    static PyMethodDef method = {"update", update, METH_VARARGS, nullptr};
    auto tracker = std::make_unique<tennis::Tracker>();
    PyObject* capsule = PyCapsule_New(tracker.get(), name, destroy);
    if (!capsule) return nullptr;
    tracker.release();
    PyObject* callable = PyCFunction_New(&method, capsule);
    Py_DECREF(capsule);
    return callable;
}

PyMethodDef methods[] = {{"create", create, METH_NOARGS, nullptr}, {}};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "rl0_tracker", nullptr, -1, methods};
}

PyMODINIT_FUNC PyInit_rl0_tracker() { return PyModule_Create(&module); }
