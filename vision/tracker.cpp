#include "tracker.h"
#include <type_traits>
#include "frozen/dic.inc"
#include "frozen/recovery.inc"
#include "frozen/appearance.h"
#include "frozen/engine.inc"

namespace tennis {
static_assert(W==width && H==height && sizeof(RGB)==rgbBytes && alignof(RGB)==1);

struct Tracker::State {
    std::optional<Engine<true,true>> engine;
    Track track;
};

Tracker::Tracker():state(std::make_unique<State>()) {}
Tracker::~Tracker()=default;

bool Tracker::accepts(FrameId id, std::size_t size) const {
    return size==rgbBytes && id.frame>last.frame && id.ticks>last.ticks && id.sourceVI>last.sourceVI;
}

void Tracker::reset() {state->engine.reset();}

std::optional<Observation> Tracker::update(FrameId id, const unsigned char* data,
                                            std::size_t size, int x, int y) {
    if(!data || !accepts(id,size)) return std::nullopt;
    if(last.frame+1!=id.frame || last.sourceVI+1!=id.sourceVI) reset();
    last=id;
    const auto& rgb=*reinterpret_cast<const RGB*>(data);
    auto& engine=state->engine;
    auto& track=state->track;
    Observation m;
    using Clock=std::chrono::steady_clock;
    const auto start=Clock::now();
    if(x>=0) {
        reset();
        if(x<R || x>=W-R || y<R || y>=H-R ||
           !engine.emplace(rgb,x,y).dic.init(rgb,x,y)) {
            reset();
            m.phase="bad seed";
        } else {
            track=Track{{float(x),float(y)},{},{}};
            m={"tracking","seed",float(x),float(y)};
        }
    } else if(engine) {
        auto r=engine->update(rgb,track);
        m.phase=track.phase();
        if(r.output) {
            m.source=r.source; m.x=r.x; m.y=r.y;
        }
    }
    m.us=std::chrono::duration<double,std::micro>(Clock::now()-start).count();
    m.id=id;
    if(m.valid()) m.diameter=2*seedRadius*track.last.scale;
    return m;
}
} // namespace tennis
