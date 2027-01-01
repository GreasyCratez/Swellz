# Swellz

![Swellz](docs/screenshots/swellz.png)

A magnetic-drum echo for Akai MPC standalones. Four playback heads sit on one spinning drum, so the repeats stay in
ratio with each other. Twelve head combinations, and three modes: Echo (one pass), Repeat (the heads feed the drum)
and Swell (the closed heads leak, and the sound clouds up). A warm record path, a level eye, and a BENT page of
circuit bends. Modelled on the Italian magnetic-drum echo machines of the 1960s: our own code and our own face, no
brand, logo or text of the original anywhere in the plugin.

- uid `Swlz`, version 0.1.3, effect (stereo in / stereo out), BENT rev GC-76 (olive board, a vinyl record with a crate
  on the label, hidden in the copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on (Preferences > Enhancements (Beta) > Enable Enhancements
  and External Plugin Support). On the MPC Sample it runs as Knob FX (firmware v1.4.0 or later; MIDI Config > Dev
  Enhancements (Beta), then Custom Plug-In Support). It is an effect, so it does run on the Sample. It does not take
  MIDI and it cannot send MIDI to the MPC.

## Controls

The four front-panel dials are touchable.

- **CONTROL** how hard the drum is recorded. The dry path is never driven.
- **LENGTH OF SWELL** feedback. Echo mode ignores it.
- **ECHO VOLUME** the echo's level. The dry signal is always there, unfiltered.
- **HEAD SELECT** chooses one of twelve combinations. Amber pilots identify the open heads from 1 to 4.
- **The green eye** lights when the echo is engaged.
- **The white lever** on the gold, left of the drum, is the bypass switch. Bypass passes bit-exact dry audio at unity.

The control deck groups the face dials and additional controls into vertical Q-Link banks.

- **TONE** a bass-to-treble tilt of the record. Noon is flat.
- **HEAD SELECT** (SWITCH) the twelve head combinations: 1, 2, 3, 4, 1+2, 2+3, 3+4, 1+3, 2+4, 1+2+3, 2+3+4, All.
- **MODE** Echo, Repeat or Swell.
- **MOTOR** the drum speed. Noon is 296 ms on the long head (74 / 148 / 222 / 296 ms). Free, it runs about an octave
  either way.
- **SYNC** Off, or 1/16, 1/8, 1/8d, 1/4, 1/4d, 1/2, 1 bar. The long head locks to the MPC and MOTOR becomes a small trim.
- **AGE** a duller drum, a little more wander, a little hiss on the echo only.
- **WIDTH** 0 locks the two drums, so a mono source stays mono. Up spreads the heads and adds a few milliseconds on the right.
- **OUTPUT** (LEVEL) parameter 0, a harmless ±12 dB trim. Unity at noon. The host nudges parameter 0 on every load, so this one
  has no side effects.

The FREE / NOON inscription gives the four head times in milliseconds with Sync off and Motor at noon.

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **BENT**. Q-Links are vertical columns of four, read top to bottom. The face is a picture of
the machine with four front-panel dials. The first three mirror the first three SWELL controls. The fourth mirrors
the HEADS selector.

| Column | Q-Links | Controls |
|---|---|---|
| SWELL | 13, 9, 5, 1 | Control, Length, Vol, Tone |
| HEADS | 14, 10, 6, 2 | Switch, Mode, Motor, Sync |
| OURS | 15, 11, 7, 3 | Age, Width, Level, Engage |

Program Mode Q-Links: the same three columns. BENT: 13 / 9 / 5 / 1 = Motor, Bias, Gap, Erase; 14 / 10 / 6 / 2 =
Scrape, Bleed, Var, BEND.

## BENT (REV GC-76)

All inert while BEND is down (bit-identical to the stock machine, tested), and inert while BEND is up but every bend
knob is at zero. Motor: a finger on the drum, the speed wanders. Bias: the record head under-biased, thinner and more
bent. Gap: the head gap opens and the top falls away. Erase: the erase head barely wipes, so the previous revolution
ghosts back. Scrape: flutter and the odd dropout. Bleed: closed heads stay a little open. Var: Stock / Slip (the belt
kicks) / Howl (the loop peaks and sings).

## Programs (17)

Init, Slapback, Rockabilly, Dotted Pair, Skip Beat, All Four, Cloud, Dark Drum, Bright Slap, Slow Motor, On The Grid,
Wide Heads, Driven Record, and four "Bent:" programs (Motor Hunt, Ghost Spin, The Howl, Open Heads).

Init is engaged, Repeat, head 4, Sync off, so the MPC Sample's speed is the free motor and not a dead synced control.

## MPC Sample (Knob FX)

shortName `SWELLZ`. On the MPC Sample there is no screen: these six are the whole machine. Everything else stays at
program 0's value (engaged, Repeat, head 4, Sync off, Speed noon, Age low, Width mono, Level unity).

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Control | Switch |
| 2 | Length | Mode |
| 3 | Vol | Tone |

Install on the Sample through its microSD card in SD Card Access mode (see `docs/knob-fx.md` in the SDK).

## How it works, and what is measured

See `docs/DESIGN.md`. Measured offline by `tests/dsp_test.cpp` (all pass): bypass bit-exact; Bend Off bit-identical
even with the bend knobs up, and Bend On at all zeros matches Bend Off; the four heads land within a few samples of
74 / 148 / 222 / 296 ms at 48 kHz; Echo does not repeat and Repeat does; switch 2+3 opens only heads 2 and 3; Swell
leaks the closed heads quieter; Sync 1/4 at 120 BPM is 500 ms on the long head; every program finite and under full
scale; a long stress render peaks at 0.98.

Levels (house level check, plucked saw and pad against bypass, 44.1 kHz, tempo 120): Init +0.4 / +1.5 dB, peak 0.65.
All 17 programs sit between +0.1 and +3.0 dB, peaks at most 0.75.

## CPU and memory

About 0.44 % of a block on average on this PC in the host simulator (desktop CPU; the worst block in that run was
4.6 %). The MPC is slower and has not been measured. The delay lines are allocated in the constructor (and grown
once in `prepare()` if the sample rate needs it). Nothing is allocated, locked, logged or read from disk while
audio is running. No threads. Wow is a lookup table, not a sine per sample.

## Not implemented / our reading

- The head spacing, the twelve combinations, the Echo / Repeat / Swell behaviour and the record filters are our
  reading of published descriptions of the machines. No machine was measured.
- A multi-head delay moves in time, so it cannot be captured as an impulse response. Nothing was downloaded for this.
- The case, record transport and controls are an original 3D model based on the open-lid reference. See DESIGN.md.

- There is no MIDI, no expression pedal and no send to the MPC.

## Look

The olive-gold case opens onto a satin bronze-grey drum cap with a diagonal ivory Greasy.wtf print under the clear cover. Four fluted, brass-capped dials sit on the
black face with the Greasy.wtf mark and a green engage eye. The three vertical Q-Link banks share a separate
graphite control deck. The left lever and the deck's ECHO key operate the same bypass.

## Status

0.1.2 (2026-12-13): plain bronze-grey drum cap, nickel rim, diagonal Greasy.wtf print. Rebuilt 2026-12-13: host_sim PASS (20 passed, 0 warnings), preset report PASS. Not installed on the MPC yet; not seen or heard.

0.1.1 (2026-12-13) is the local 3D reskin. Both ARM targets build, the validator reports zero errors and warnings,
all 20 host simulator checks pass, and the preset report passes. Both tabs render in the Windows desktop editor. Hardware verification is pending for this version.

0.1.0 (2026-12-13): built and tested offline. `python tools/build_all.py`: DSP tests pass, validator 0 errors / 0
warnings, native + arm32 + arm64, host_sim PASS (20 passed, 0 warnings), preset report PASS. The desktop snapshot
shows both pages (PEDAL and BENT). Installed on the MPC Key 61 (internal drive, MPC OS
3.10.1.12) on 2026-12-13. The MPC app was not restarted, so it has not been seen or heard yet.

## Install

Copy the folder `build/GreasyCratez - VST - Swellz` into a `VST2 Plugins` folder on a drive the MPC can see. MPC OS
3.10.1 or later, and External Plugin Support on (Preferences > Enhancements (Beta)). On an MPC Sample, Knob FX needs
firmware v1.4.0 or later and the microSD install in SD Card Access mode.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code. Barlow Semi Condensed, Montserrat and Sedgwick
Ave (OFL) and DejaVu Serif (Bitstream Vera licence, tools/fonts/LICENSE_DEJAVU) are used for the skin art.

## Changes

* **0.1.3** (2027-01-01): Skin only: the machine and the control deck lie on a butcher-block desk. Tested on the MPC Key 61.
* **0.1.2** (2026-12-13): Plain drum cap with a nickel rim and a printed Greasy.wtf mark.
* **0.1.1** (2026-12-13): 3D open-lid chassis, four live face dials, numbered head pilots, modelled bypass lever,
  revised control deck and clearer BENT lettering.
* **0.1.0** (2026-12-13): First build. Four-head drum echo, twelve combinations, Echo / Repeat / Swell, motor speed
  and MPC sync, age, width, 17 programs, BENT page.
