// swellz_params.h - Swellz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The machine's front, left to right: CONTROL (how hard the drum is recorded), LENGTH OF SWELL (feedback), the
// level eye, VOL. SWELL (echo level). The head SWITCH, the ECHO / REPEAT / SWELL mode and the BASS/TREBLE tone sit
// with them on the deck, because the front of the photographed machine only shows the three big knobs. SPEED, SYNC,
// AGE, WIDTH, LEVEL and the footswitch are ours. Knobs are 0..127 like the rest of the family.

#pragma once

namespace swl {

enum P
{
    kLevel,                                     // ours: output trim, +-12 dB. Parameter 0 is nudged by the host on load.
    // --- the front panel ------------------------------------------------------------------------------------------
    kControl,                                   // record drive into the drum
    kLength,                                    // length of swell: feedback
    kVol,                                       // echo level
    // --- the rest of the machine, on the deck ---------------------------------------------------------------------
    kTone,                                      // bass .. treble, flat at noon
    kSwitch,                                    // 12 head combinations
    kMode,                                      // Echo / Repeat / Swell
    kSpeed,                                     // drum motor: noon is the measured 296 ms
    kSync,                                      // Off, or lock head 4 to the MPC
    // --- ours -----------------------------------------------------------------------------------------------------
    kAge,                                       // a tired drum: duller, a little more wander, a little hiss
    kWidth,                                     // spread the heads. 0 = the real mono machine
    kEngage,                                    // the footswitch the machine's remote jack expected
    // --- BENT page ------------------------------------------------------------------------------------------------
    kBMotor, kBBias, kBGap, kBErase, kBScrape, kBBleed, kBVar, kBend,
    kNumParams
};

}  // namespace swl
