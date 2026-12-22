#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>

namespace tennis {
constexpr int width=640, height=456;
constexpr std::size_t rgbBytes=width*height*3;

struct FrameId {
    std::uint64_t frame, ticks, sourceVI;
};

struct Observation {
    const char *phase="idle", *source="abstain";
    float x=NAN, y=NAN, diameter=NAN;
    double us=0;
    FrameId id{};
    bool valid() const { return std::isfinite(x); }
};

// One instance per ordered stream. The caller owns the tightly packed RGB24
// bytes, which are borrowed only for this call. A nonnegative x seeds the frame.
class Tracker {
public:
    Tracker();
    ~Tracker();
    bool accepts(FrameId id, std::size_t size) const;
    // nullopt rejects invalid input. A valid frame may still yield abstention.
    std::optional<Observation> update(FrameId id, const unsigned char* rgb,
                                      std::size_t size, int x=-1, int y=-1);
    void reset(); // Forget the target, retain the stream's high-water mark.
private:
    struct State;
    std::unique_ptr<State> state;
    FrameId last{};
};
} // namespace tennis
