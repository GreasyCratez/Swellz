// swellz_map.h - defaults, the plain-value -> engine Settings map, and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "swellz_engine.h"
#include "swellz_params.h"

#include <cmath>
#include <initializer_list>

namespace swl {

constexpr float kDef[kNumParams] = {
    64,                       // Level: 0 dB
    56, 68, 58,               // Control, Length of Swell, Vol. Swell
    64,                       // Tone, flat
    3,                        // Switch: head 4, the long one (296 ms at noon)
    1,                        // Mode: Repeat
    64,                       // Speed: the measured drum
    0,                        // Sync: off, so the speed knob is the motor
    14, 0,                    // Age (a hint of life), Width (the real mono machine)
    1,                        // Footswitch down
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    Settings s;
    s.level = v[kLevel]; s.control = v[kControl]; s.length = v[kLength]; s.vol = v[kVol];
    s.tone = v[kTone]; s.sw = i(kSwitch); s.mode = i(kMode); s.speed = v[kSpeed]; s.sync = i(kSync);
    s.age = v[kAge]; s.width = v[kWidth]; s.engage = b(kEngage);
    s.bend = b(kBend);
    s.bMotor = v[kBMotor]; s.bBias = v[kBBias]; s.bGap = v[kBGap]; s.bErase = v[kBErase];
    s.bScrape = v[kBScrape]; s.bBleed = v[kBBleed]; s.bVar = i(kBVar);
    s.bpm = 120.f;
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Slapback", { { kMode, 0 }, { kSwitch, 0 }, { kVol, 72 }, { kTone, 84 }, { kAge, 4 }, { kLength, 20 } } },
        { "Rockabilly", { { kMode, 0 }, { kSwitch, 1 }, { kVol, 68 }, { kTone, 76 }, { kControl, 64 } } },
        { "Dotted Pair", { { kSwitch, 6 }, { kLength, 76 }, { kVol, 60 }, { kTone, 56 } } },
        { "Skip Beat", { { kSwitch, 8 }, { kLength, 66 }, { kVol, 62 }, { kTone, 68 } } },
        { "All Four", { { kSwitch, 11 }, { kLength, 50 }, { kVol, 46 }, { kTone, 60 } } },
        { "Cloud", { { kMode, 2 }, { kSwitch, 11 }, { kLength, 72 }, { kVol, 38 }, { kTone, 48 }, { kAge, 22 } } },
        { "Dark Drum", { { kTone, 14 }, { kAge, 40 }, { kLength, 80 }, { kVol, 54 }, { kControl, 70 } } },
        { "Bright Slap", { { kMode, 0 }, { kSwitch, 0 }, { kTone, 116 }, { kVol, 74 }, { kAge, 0 }, { kControl, 44 } } },
        { "Slow Motor", { { kSpeed, 22 }, { kLength, 62 }, { kVol, 56 }, { kTone, 52 } } },
        { "On The Grid", { { kSync, 4 }, { kSwitch, 6 }, { kLength, 64 }, { kVol, 54 } } },
        { "Wide Heads", { { kWidth, 96 }, { kSwitch, 11 }, { kLength, 46 }, { kVol, 48 } } },
        { "Driven Record", { { kControl, 116 }, { kLength, 58 }, { kVol, 50 }, { kTone, 72 }, { kAge, 8 } } },
        { "Bent: Motor Hunt", { { kBend, 1 }, { kBMotor, 78 }, { kSpeed, 72 }, { kLength, 60 }, { kVol, 48 } } },
        { "Bent: Ghost Spin", { { kBend, 1 }, { kBErase, 96 }, { kAge, 24 }, { kLength, 52 }, { kVol, 50 } } },
        { "Bent: The Howl", { { kBend, 1 }, { kBVar, 2 }, { kLength, 78 }, { kVol, 34 }, { kTone, 74 } } },
        { "Bent: Open Heads", { { kBend, 1 }, { kBBleed, 110 }, { kBGap, 36 }, { kSwitch, 0 }, { kLength, 58 }, { kVol, 44 } } },
    };
    return p;
}

}  // namespace swl
