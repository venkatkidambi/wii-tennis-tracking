# Vision interface

`tracker.h` and `tracker.cpp` form a standalone C++17 component. Compile with `-std=c++17 -O3 -arch arm64`. There are no Python, emulator, camera, controller or UI includes. See [a standalone client](../benchmarks/interface.cpp).

```cpp
tennis::Tracker tracker;  // persistent for one ordered stream
auto observation = tracker.update({frame_id, xfb_ticks, source_vi}, rgb, size, seed_x, seed_y);
// Subsequent frames omit the last two arguments.
```

Supply a 640×456 packed RGB24 buffer with the top row first. It is borrowed synchronously and never retained. Seed coordinates are integer pixel centers in this image. A nonnegative x requests initialization. Call `reset()` to clear the target or construct a fresh tracker after an emulator reboot.

- Empty optional means invalid size, null input, duplicate or old metadata. The stream state is unchanged.
- Otherwise the observation carries the same three identifiers, phase, source and processing time in microseconds. A missing frame ID or source VI clears the target before processing. Ticks must increase.
- Only consume x, y and diameter when `valid()` is true. Geometry is NaN on abstention. `seed` is manual, `measured` is an accepted DIC fit, `verified` is a visually checked prediction, and `reinit` and `continued` follow RGB confirmation. Diameter uses twice the original 6.6 px radius times the last fitted scale.
- One tracker owns one stream. It allocates its state on construction. Its updates use the current clean image and past state only.

The files under `frozen/` contain the original M4 DIC, M6 detector and M7.2 appearance and combined engine definitions, with historical command-line drivers omitted. The build checks hashes. The offline regression also compares each definition directly to [the archive](../archive/INDEX.md).
