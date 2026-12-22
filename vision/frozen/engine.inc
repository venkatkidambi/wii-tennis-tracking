namespace {
struct Empty {};
struct Result {
    const char *status="lost", *check="off", *source="abstain", *action="dic";
    float confidence=0,x=0,y=0;
    int candidates=0;
    bool output=false;
    void emit(const char* name,float u,float v) {
        source=name; x=u; y=v; output=true;
    }
};
struct Track {
    State last;
    History history;
    Pool prev;
    const char* phase() const {
        return !last.misses ? "tracking":last.misses<3 ? "uncertain":"searching";
    }
};

template<bool verify,bool acquire>
struct Engine {
    Tracker dic;
    Detector gate;
    std::conditional_t<acquire,Finder,Empty> finder;
    const Anchor anchor;
    Engine(const RGB& first,int x,int y):anchor(first,x,y) {}

    Result update(const RGB& frame,Track& s) {
        Result out;
        auto& last=s.last;
        const int dt=last.misses+1;
        // Retain the original short-gap path. Only commit a fit after verification.
        if(dt<=(acquire ? 4:8)) {
            State trial=last;
            Fit f=dic.track<3>(frame,trial);
            out.status=f.status; out.confidence=f.confidence;
            if(f.valid) {
                const char* reject=verify ? anchor.veto(frame,last,f):nullptr;
                if(!reject) {
                    out.check=verify ? "pass":"off";
                    out.emit("measured",f.x,f.y);
                    s.history.good=last.misses ? 1:s.history.good+1;
                    s.history.previous={"off"}; last=trial;
                    s.prev.size=0; s.prev.overflow=false;
                    return out;
                }
                out.check=reject;
            }
        } else {
            out.action="stopped";
            if constexpr(acquire) out.status="skipped";
        }
        last.misses=dt;
        auto d=gate.detect(frame,last,s.history);
        s.history.previous=d;
        if(d.pixels) out.emit("verified",last.x+dt*last.vx,last.y+dt*last.vy);
        if constexpr(acquire) {
            const bool global=dt>=4;
            const int r=24+20*std::min(dt,3);
            // Expand around the last observation, independently of stale velocity.
            int x=int(last.x+.5f),y=int(last.y+.5f);
            out.action=global ? "global":"local";
            auto found=finder.find(frame,anchor,global ? 0:std::max(0,x-r),
                      global ? 0:std::max(0,y-r),global ? W:std::min(W,x+r+1),
                      global ? H:std::min(H,y+r+1));
            out.candidates=found.size;
            int pick=found.link(s.prev,last);
            if(pick>=0) {
                const auto& c=found.items[pick];
                // Reset pose and velocity only. Both appearance anchors stay immutable.
                last={c.x,c.y,std::clamp(c.r/seedRadius,.22f,1.35f),c.vx,c.vy,0};
                s.history=History{};
                s.prev.size=0; s.prev.overflow=false;
                // Keep only this confirmed RGB track until the first DIC acceptance.
                s.prev.add(c);
                out.emit(c.age>3 && dt==1 ? "continued":"reinit",c.x,c.y);
            } else {
                if(pick==-2) {out.source="abstain"; out.output=false;}
                s.prev=found;
            }
        }
        return out;
    }
};
} // namespace
