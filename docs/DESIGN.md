# Swellz: design notes

## What it recreates

A magnetic-drum echo: a metal drum, an erase head, a record head and four playback heads at fixed spacing, so every
repeat is a ratio of the longest one. The user's reference is the open olive-gold machine in
`briefs/Swellz-ref/photo_front.jpg` (the photo they sent, 456 x 336, a three-quarter view with the lid up). This is
our reading of that machine. No brand name, logo or text of the original is in the plugin.

Sources, numbers and topology only, no text copied:

- The public write-ups of the drum memory (head spacing 1.3 inch, drum about 4.7 inch, about 71 RPM, so the four
  playback times are 74 / 148 / 222 / 296 ms and a full revolution is about 2.88 times the longest head).
- The public table of the twelve head-selector positions, and the three modes: one pass, feedback from the open
  heads, and feedback plus a leak from the closed heads.
- The Wikipedia page the request linked, which names the machine and little else.

Anything those sources do not give is marked "our reading" below. A multi-head delay is time-varying, so it cannot
be captured as an impulse response. Nothing was downloaded. No machine was measured.

## Engine (src/swellz_engine.h)

One drum per channel. The two drums share one motor, so at WIDTH 0 a mono source stays mono.

- Dry is unfiltered and always present. The footswitch up is a bit-exact copy of the input. LEVEL is ignored then.
- The record path is input times CONTROL, plus feedback times LENGTH OF SWELL, plus (only when BENT Erase is up) a
  ghost of the previous revolution. That sum is high-passed, low-passed and run through a soft magnetic curve, then
  written. The dry path is not in that curve.
- Four reads at 0.25, 0.50, 0.75 and 1.00 of the long head. Noon on MOTOR is 296 ms on head 4, so 74 / 148 / 222 /
  296 ms. Free speed is about an octave either way (148 to 592 ms), clamped to 40 ms .. 2 s. SYNC locks head 4 to
  the MPC (1/16 through 1 bar) and MOTOR becomes a trim of about ±8 %.
- SWITCH is the twelve combinations. Masks, bit 0 = head 1: 0x1, 0x2, 0x4, 0x8, 0x3, 0x6, 0xC, 0x5, 0xA, 0x7, 0xE,
  0xF.
- MODE: Echo is one pass (no feedback). Repeat feeds the open heads back. Swell does the same and leaks the closed
  heads (about 0.20 to the output, about 0.05 into the feedback). Our leak amounts.
- Open heads sum a little quieter as more of them are on, so All Four does not jump 12 dB. Our curve.
- TONE tilts the record low-pass, flat at noon. AGE dulls the drum, opens the wander and adds a little hiss on the
  echo only. Playback has a gentle presence bump the feedback does not, so the first repeat sits forward and later
  repeats darken. Our reading.
- WIDTH spreads odd and even heads and adds about 7 ms plus a little crossfeed on the right. Ours.
- LEVEL is ±12 dB, parameter 0, no side effects.
- Wow is a 1024-point table built in `prepare()`. `pow` and `exp` run when the settings change, not per sample.
  The delay lines are allocated in the constructor at 48 kHz and only grow if a later `prepare()` needs more.

### BENT

Gated on the Bend toggle. Bend down is bit-identical to the stock machine, including when the bend knobs are not at
zero. Bend up with every bend at zero matches Bend down. Each bend has its own noise generator.

- Motor: slow wander on the drum speed.
- Bias: under-biased record, thinner, more bent. It also raises the record high-pass.
- Gap: an extra low-pass, the top falls away.
- Erase: a read from about 2.88 drum periods ago, mixed into the record path.
- Scrape: fast flutter and occasional dropouts.
- Bleed: closed heads leak a little more than Swell already does.
- Var: Stock, Slip (the belt kicks the speed) or Howl (a peak in the feedback, so the loop can sing).

### Measured (tests/dsp_test.cpp)

At 48 kHz, noon, the four head peaks land within 1, 1, 2 and 3 samples of 74 / 148 / 222 / 296 ms. Echo's second
repeat over the first is 0. Repeat's is 0.613. Switch index 5 (2+3) opens only heads 2 and 3. Swell leaks the closed
heads quieter than the open one. Sync 1/4 at 120 BPM peaks at sample 24005 against a target of 24000 (500 ms).
Seventeen programs, all finite, peak under 1.05. A stress render peaks at 0.982. Bypass is bit-exact. Bend Off is
bit-identical with the bend knobs wild. Bend On at all zeros matches Bend Off.

Level check (44.1 kHz, tempo 120, plucked saw and a pad, against bypass): Init +0.4 / +1.5 dB, peak 0.65. The 17
programs span +0.1 .. +3.0 dB, peaks at most 0.75.

CPU: 0.44 % of a block on average in host_sim on this PC (worst block 4.6 % in that run).

There is no MIDI. Effects do not send MIDI to the MPC, and this one does not listen either. There is no CC map.

## Reskin 2026-12-13

The visual reference is the open machine in `briefs/Swellz-ref/photo_front.jpg`. The photo shows a fourth
front-panel dial on the right. Swellz 0.1.1 gives it the existing twelve-position head selector. The publication
reference describes the magnetic drum.

| Hardware reference | Swellz treatment |
|---|---|
| Hinged olive-gold case with a deep lid and a black face | Modelled sheet-metal returns, hinge knuckles, rubber feet, front gasket and satin enamel under studio lighting. The lid carries a raised Swellz badge. |
| Shallow clear cover over the drum and pickup blocks | Refractive cover, nickel posts, wound flywheel and six head blocks. The 0.1.2 cap follows the supplied close-up. Its satin bronze-grey top sits inside a thin nickel rim, with the Greasy.wtf mark screen-printed diagonally in ivory. |
| Four black dials with bright metal caps | Black phenolic flutes, brass caps and live ivory pointers. The projected cap coordinates locate each touch strip. |
| Light switch bat and green pilot | Two rendered lever positions switch Engage. A separate green eye shows its state on the face. |
| Gold lettering on the dark face | The house Greasy.wtf mark, readable control legends and the free-motor noon calibration. |

Four numbered positions run left to right on the near side of the transport. Their amber pilots show the selected
head combination. The time inscription is a calibration at free motor noon. The live MOTOR readout is on the
right-hand deck. Its three columns retain the original Q-Link assignments. A double-tap on a dial opens the knob
overlay. The BENT board keeps revision GC-76 and has its warranty sticker and footer in open areas of the board.

### Rebuilding the art

`tools/render_chassis.py` models the machine, materials, camera and lights in Blender 5.1. To rebake the artwork
from the plugin folder, run `blender -b -P tools/render_chassis.py`. The colour plate, two lever states and camera
coordinates are stored in `tools/chassis/`. The normal `python tools/build_all.py` path reads those assets and
builds the live controls with Pillow. The MPC only loads the generated skin images and mappings.

The narrower perspective and the separate control deck are deliberate adaptations for touch. The reference's
exact control tapers, inscriptions and mechanical dimensions were not measured.

## MIDI

None. No notes, no CC, no clock out. Tempo comes from the host when SYNC is not Off.

## Tone3000

Not applicable. The echo moves in time (motor wander, and four heads at once), so a capture would not be the machine.
