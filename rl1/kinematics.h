#pragma once
#include "tracker.h"
#include <array>
#include <cstring>

namespace rl1 {
using Vector = std::array<float,12>;
constexpr int window = 7;
constexpr double clockHz = 729000000.;  // Wii SystemTimers

struct Kinematics {
    struct Sample { std::uint64_t tick; double q[3]; };
    Sample samples[window]{};
    int count = 0;

    Vector update(const tennis::Observation& m) {
        Vector out{};
        out[!std::strcmp(m.phase,"tracking") ? 8 :
            !std::strcmp(m.phase,"uncertain") ? 9 : 10] = 1;
        if (!m.valid()) {
            count = 0;
            return out;
        }
        out[0] = m.x/tennis::width;
        out[1] = m.y/tennis::height;
        out[2] = m.diameter/tennis::width;
        if (!std::strcmp(m.source,"verified")) {
            count = 0; // expose the verified estimate, never fit through a prediction
            return out;
        }
        if (!std::strcmp(m.source,"reinit") || !std::strcmp(m.source,"seed"))
            count = 0;
        if (count==window) {
            for (int i=1; i<window; ++i) samples[i-1]=samples[i];
            --count;
        }
        samples[count++]={m.id.ticks,{out[0],out[1],out[2]}};
        if (count<window) return out;

        // Fit a + b*t + c*t^2 at the newest XFB. Scale time for conditioning,
        // eliminate the intercept by centering both nonconstant columns.
        double t[window], mean=0, mean2=0;
        for (int i=0; i<window; ++i) {
            t[i]=-double(m.id.ticks-samples[i].tick)*(60./clockHz);
            mean+=t[i]/window;
            mean2+=t[i]*t[i]/window;
        }
        double xx=0, xy=0, yy=0, xq[3]{}, yq[3]{};
        for (int i=0; i<window; ++i) {
            double x=t[i]-mean, y=t[i]*t[i]-mean2;
            xx+=x*x; xy+=x*y; yy+=y*y;
            for (int k=0; k<3; ++k) {
                xq[k]+=x*samples[i].q[k];
                yq[k]+=y*samples[i].q[k];
            }
        }
        double det=xx*yy-xy*xy;
        if (!(det>1e-10)) return out;
        for (int k=0; k<3; ++k) {
            out[3+k]=float(60*(yy*xq[k]-xy*yq[k])/det);
            if (k<2) out[6+k]=float(7200*(xx*yq[k]-xy*xq[k])/det);
        }
        out[11]=1;
        return out;
    }
};
} // namespace rl1
