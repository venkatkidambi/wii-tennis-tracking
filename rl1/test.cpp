// Unit checks for nonuniform timestamps and discontinuities in tracker output.
#include "kinematics.h"
#include <cassert>
#include <cstdio>

int main() {
    rl1::Kinematics k;
    tennis::Observation m;
    m.id.ticks=40000000000ULL;
    auto sample=[&](const char* source,int i) {
        m.source=source;
        m.phase=!std::strcmp(source,"verified") ? "uncertain" : "tracking";
        m.id.ticks+=(i%2 ? 11685000 : 12600000);
        double t=(m.id.ticks-40000000000ULL)/rl1::clockHz;
        m.x=100+30*t+125*t*t;
        m.y=200-18*t-60*t*t;
        m.diameter=13-3*t+2*t*t;
        return k.update(m);
    };
    auto streak=[&](const char* first) {
        for (int i=0; i<7; ++i) {
            auto v=sample(i ? "measured" : first,i);
            assert(v[8]==1 && v[9]==0 && v[10]==0 && v[11]==(i==6));
            if (i<6) {
                for (int j=3; j<8; ++j) assert(v[j]==0);
                continue;
            }
            double t=(m.id.ticks-40000000000ULL)/rl1::clockHz;
            assert(std::abs(v[3]*640-(30+250*t))<.01);
            assert(std::abs(v[4]*456-(-18-120*t))<.01);
            assert(std::abs(v[5]*640-(-3+4*t))<.01);
            assert(std::abs(v[6]*640-250)<.1);
            assert(std::abs(v[7]*456+120)<.1);
        }
    };
    streak("seed");
    auto prediction=sample("verified",7);
    assert(prediction[0]>0 && prediction[9]==1 && prediction[11]==0);
    for (int i=3;i<8;++i) assert(prediction[i]==0);
    streak("measured");
    streak("reinit");
    m=tennis::Observation{"searching","abstain",NAN,NAN,NAN,0,m.id};
    auto empty=k.update(m);
    for (int i=0;i<12;++i) assert(empty[i]==(i==10));
    streak("continued");
    std::puts("Irregular clock, derivative units and history barriers passed");
}
