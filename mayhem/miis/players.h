#pragma once
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>

namespace miis {

struct Box { float x, y, height; };
struct Seed { Box head, torso; };
struct Region {
    float x=NAN, y=NAN, scale=NAN, zncc=0, rgb=0;
    bool valid() const { return std::isfinite(x); }
};

enum class Source { Missing, Seed, Both, Head, Torso, Reacquired };
struct Pose {
    Region head, torso;
    float x=NAN, y=NAN, scale=NAN; // midpoint and relative magnification
    Source source=Source::Missing;
};
struct Frame {
    std::uint64_t id;
    std::array<Pose,2> players; // front, back
};

// One ordered stream, borrowing tightly packed RGB24 for the duration of the call.
// Pass both seeds on the first frame or to reinitialize. On failure, out is empty.
class Players {
public:
    Players();
    ~Players();
    void reset();
    bool update(std::uint64_t id, const unsigned char* rgb, std::size_t bytes,
                Frame& out, const std::array<Seed,2>* seeds=nullptr);
private:
    struct Impl;
    std::unique_ptr<Impl> impl;
};

} // namespace miis
