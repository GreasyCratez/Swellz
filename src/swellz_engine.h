// swellz_engine.h - Swellz DSP: a magnetic-drum echo.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (stereo, one drum per channel, the two drums locked to one motor):
//   dry input is never filtered. It is what you hear under the echo, and it is the whole output when the
//   footswitch is up (bit-exact).
//   the drum:
//     input * CONTROL  +  feedback * LENGTH OF SWELL  +  (BENT) a ghost of the previous revolution
//       -> high-pass, low-pass (the record amp's passive filters) -> a soft magnetic curve
//       -> write
//     four reads, at 1/4, 1/2, 3/4 and 1 of the drum period. Noon on SPEED is 74 / 148 / 222 / 296 ms,
//     the spacing published from a measured drum (1.3 inch heads, 71 RPM). SYNC locks the long head to
//     the MPC and keeps the other three in ratio. A very small motor wander, shared by every head.
//     SWITCH picks which reads are open (the 12 combinations). MODE:
//       Echo   one pass, no feedback
//       Repeat feedback from the open heads
//       Swell  the same, plus a little of the closed heads, so it clouds up like a room
//     TONE is a bass-to-treble tilt on the record low-pass. VOL. SWELL is the echo level.
//     playback gets a gentle presence bump the feedback does not, so the first repeat sits forward and
//     later repeats darken (they go through the record filters again) without turning honky.
//   AGE dulls the drum, opens the wander and adds a little hiss on the echo only.
//   WIDTH spreads odd heads left and even heads right. At 0 the two drums match and a mono source stays mono.
//   LEVEL is the output trim. BYPASS (footswitch up) copies the input and ignores LEVEL.
//
// BENT, all of it inert while Bend is down, and inert while Bend is up but every bend is at zero (Stock):
//   Motor   the drum speed wanders like a finger on the motor
//   Bias    under-biased record: thinner, more bent
//   Gap     the head gap opens: the top falls away
//   Erase   a weak erase head: the previous revolution ghosts back (~2.9 drum periods)
//   Scrape  fast flutter and the odd dropout
//   Bleed   closed heads leak open
//   Var     Stock / Slip (the belt kicks) / Howl (the feedback peaks and sings)
//
// Realtime: nothing allocated in process(). sin() lives in a table built in prepare(). pow() and exp() run
// when the settings change, not per sample.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace swl {

constexpr float kPi = 3.14159265358979f;
constexpr float kHead4 = 0.296f;                 // seconds, SPEED at noon
constexpr float kRev = 2.8846f;                  // full drum revolution / head-4 time (15 in / 5.2 in)
constexpr float kRatio[4] = { 0.25f, 0.5f, 0.75f, 1.0f };
constexpr float kTrim[4] = { 1.0f, 0.98f, 0.96f, 0.94f };

// SWITCH positions, bit 0 = head 1. The published 12 combinations.
constexpr int kMask[12] = {
    0x1, 0x2, 0x4, 0x8, 0x3, 0x6, 0xC, 0x5, 0xA, 0x7, 0xE, 0xF
};
// SYNC: 0 off, then 1/16, 1/8, dotted 1/8, 1/4, dotted 1/4, 1/2, one bar of 4/4. In quarter notes.
constexpr float kDiv[8] = { 0.f, 0.25f, 0.5f, 0.75f, 1.f, 1.5f, 2.f, 4.f };

inline float clamp127(float v) { return v < 0.f ? 0.f : (v > 127.f ? 127.f : v); }
inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
inline bool finite(float x) { return std::isfinite(x); }

inline float levelDb(float v) { v = clamp127(v); return v <= 64.f ? (v - 64.f) / 64.f * 12.f : (v - 64.f) / 63.f * 12.f; }
inline float levelGain(float v) { return std::pow(10.f, levelDb(v) / 20.f); }
inline float speedMs(float v) { return kHead4 * 1000.f * std::pow(2.f, (clamp127(v) - 64.f) / 64.f); }

struct Settings
{
    float level = 64, control = 56, length = 68, vol = 58, tone = 64, speed = 64, age = 14, width = 0;
    int sw = 3, mode = 1, sync = 0;
    bool engage = true, bend = false;
    float bMotor = 0, bBias = 0, bGap = 0, bErase = 0, bScrape = 0, bBleed = 0;
    int bVar = 0;
    float bpm = 120;
};

// ------------------------------------------------------------------------------------------------------------------
class Delay
{
public:
    void prepare(int maxSamples)
    {
        if (!buf_.empty() && maxSamples <= cap_) { max_ = maxSamples; return; }
        int size = 16;
        while (size < maxSamples + 4) size <<= 1;
        buf_.assign((size_t)size, 0.f);
        mask_ = size - 1;
        cap_ = maxSamples;
        max_ = maxSamples;
        w_ = 0;
    }
    void clear()
    {
        if (!buf_.empty()) std::memset(buf_.data(), 0, sizeof(float) * buf_.size());
        w_ = 0;
    }
    void write(float x)
    {
        buf_[(size_t)w_] = x;
        w_ = (w_ + 1) & mask_;
    }
    float read(float d) const
    {
        if (d < 1.f) d = 1.f;
        if (d > (float)max_) d = (float)max_;
        const int i = (int)d;
        const float f = d - (float)i;
        const int i0 = (w_ - i) & mask_;
        const int i1 = (i0 - 1) & mask_;
        const float a = buf_[(size_t)i0];
        return a + f * (buf_[(size_t)i1] - a);
    }
private:
    std::vector<float> buf_;
    int mask_ = 0, max_ = 1, cap_ = 0, w_ = 0;
};

struct Pole
{
    float y = 0, x1 = 0, a = 0.1f;
    void clear() { y = x1 = 0; }
    void lp(float hz, float fs) { a = 1.f - std::exp(-2.f * kPi * clampf(hz, 40.f, fs * 0.45f) / fs); }
    void hp(float hz, float fs) { a = std::exp(-2.f * kPi * clampf(hz, 20.f, fs * 0.45f) / fs); }
    float low(float x) { y += a * (x - y); return y; }
    float high(float x) { float o = a * (y + x - x1); x1 = x; y = o; return o; }
};

struct Biquad
{
    float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    void clear() { z1 = z2 = 0; }
    void reset() { b0 = 1; b1 = b2 = a1 = a2 = z1 = z2 = 0; }
    void peak(float fs, float hz, float q, float db)
    {
        const float A = std::pow(10.f, db / 40.f);
        const float w = 2.f * kPi * clampf(hz, 40.f, fs * 0.45f) / fs;
        const float cw = std::cos(w), sw = std::sin(w);
        const float alpha = sw / (2.f * std::max(0.2f, q));
        const float a0 = 1.f + alpha / A;
        b0 = (1.f + alpha * A) / a0; b1 = (-2.f * cw) / a0; b2 = (1.f - alpha * A) / a0;
        a1 = b1; a2 = (1.f - alpha / A) / a0;
    }
    float run(float x)
    {
        const float y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }
};

// A curve that is a straight wire up to a modest level, then rounds off like a record head. A touch of
// second harmonic, the way a triode does, and it cannot run away.
inline float warm(float x, float bias)
{
    const float knee = 0.62f - 0.28f * bias;          // under-bias clips sooner
    const float a = std::fabs(x);
    float y = x;
    if (a > knee)
    {
        const float s = (a - knee) / (1.f + (a - knee));
        y = std::copysign(knee + (1.f - knee) * s, x);
    }
    y += (0.045f + 0.12f * bias) * y * std::fabs(y);
    if (y > 1.15f) y = 1.15f;
    if (y < -1.15f) y = -1.15f;
    return y;
}

inline float ceiling(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.95f) return x;
    return std::copysign(0.95f + 0.04f * (a - 0.95f) / (1.f + (a - 0.95f)), x);
}

// ------------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    Engine() { prepare(48000.f); }

    void prepare(float fs)
    {
        fs_ = fs < 8000.f ? 48000.f : fs;
        const int maxD = (int)(fs_ * 7.2f);
        for (int c = 0; c < 2; ++c) drum_[c].prepare(maxD);
        lut_.resize(1024);
        for (int i = 0; i < 1024; ++i)
            lut_[(size_t)i] = std::sin(2.f * kPi * (float)i / 1024.f);
        fadeStep_ = 1.f / std::max(1.f, 0.004f * fs_);
        reset();
    }

    void reset()
    {
        for (int c = 0; c < 2; ++c)
        {
            drum_[c].clear();
            recHp_[c].clear(); recLp_[c].clear(); playLp_[c].clear(); hearLp_[c].clear();
            presence_[c].clear(); howl_[c].clear();
        }
        phase_ = wander_ = scrapePhase_ = 0.f;
        slip_ = slipKick_ = 0.f;
        slipCount_ = drop_ = 0;
        rngA_ = 0xA341316Cu;
        rngB_ = 0xC0FFEE11u;
        live_ = false;
        fade_ = -1.f;
        h4_ = 1.f;
        fb_ = vol_ = drive_ = 0.f;
        for (int h = 0; h < 4; ++h) { gOut_[h] = gFb_[h] = 0.f; }
    }

    void set(const Settings& in)
    {
        s_ = in;
        s_.sw = std::clamp(s_.sw, 0, 11);
        s_.mode = std::clamp(s_.mode, 0, 2);
        s_.sync = std::clamp(s_.sync, 0, 7);
        s_.bVar = std::clamp(s_.bVar, 0, 2);
        if (s_.bpm < 20.f || s_.bpm > 400.f) s_.bpm = 120.f;
        if (!s_.bend)
        {
            s_.bMotor = s_.bBias = s_.bGap = s_.bErase = s_.bScrape = s_.bBleed = 0.f;
            s_.bVar = 0;
        }
        design();
        if (!live_)
        {
            h4_ = h4Target_;
            fb_ = fbTarget_;
            vol_ = volTarget_;
            drive_ = driveTarget_;
            for (int h = 0; h < 4; ++h) { gOut_[h] = gOutT_[h]; gFb_[h] = gFbT_[h]; }
            live_ = true;
        }
    }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const float* in[2] = { inL, inR ? inR : inL };
        float* out[2] = { outL, outR ? outR : outL };
        const float lvl = levelGain(s_.level);
        const bool howl = s_.bend && s_.bVar == 2;
        const bool slip = s_.bend && s_.bVar == 1;
        const float scrape = s_.bend ? clampf(s_.bScrape / 127.f, 0.f, 1.f) : 0.f;
        const float age = clampf(s_.age / 127.f, 0.f, 1.f);
        const float width = clampf(s_.width / 127.f, 0.f, 1.f);
        const float motor = s_.bend ? clampf(s_.bMotor / 127.f, 0.f, 1.f) : 0.f;
        const float hissAmp = age * age * 0.018f;
        const float wideSamp = width * 0.007f * fs_;
        const float targetFade = s_.engage ? 1.f : 0.f;
        if (fade_ < 0.f) fade_ = targetFade;

        for (int i = 0; i < n; ++i)
        {
            h4_ += (h4Target_ - h4_) * 0.0018f;
            fb_ += (fbTarget_ - fb_) * 0.004f;
            vol_ += (volTarget_ - vol_) * 0.004f;
            drive_ += (driveTarget_ - drive_) * 0.004f;
            for (int h = 0; h < 4; ++h)
            {
                gOut_[h] += (gOutT_[h] - gOut_[h]) * 0.02f;
                gFb_[h] += (gFbT_[h] - gFb_[h]) * 0.02f;
            }

            float slipNow = 0.f;
            if (slip)
            {
                if (++slipCount_ > (int)(fs_ * 0.42f))
                {
                    slipCount_ = 0;
                    slipKick_ = (rndB() & 1u) ? 0.028f : -0.028f;
                }
                slipKick_ *= 0.9992f;
                slip_ += (slipKick_ - slip_) * 0.0015f;
                slipNow = slip_;
            }

            const float h4s = std::max(8.f, h4_ * (1.f + slipNow));
            const float depth = 0.00018f * (1.f + age * 8.f) + motor * 0.014f;
            const float w1 = lutAt(phase_) * depth;
            const float w2 = lutAt(wander_) * (0.00008f * (1.f + age * 4.f) + motor * 0.006f);
            float readMul = 1.f + w1 + w2;
            phase_ += revHz_ / fs_;
            if (phase_ >= 1.f) phase_ -= 1.f;
            wander_ += 0.18f / fs_;
            if (wander_ >= 1.f) wander_ -= 1.f;
            if (scrape > 0.f)
            {
                scrapePhase_ += 29.f / fs_;
                if (scrapePhase_ >= 1.f) scrapePhase_ -= 1.f;
                readMul += lutAt(scrapePhase_) * scrape * 0.004f;
                if (drop_ > 0) --drop_;
                else if ((rndB() & 1023u) < (unsigned)(scrape * 3.f)) drop_ = 6 + (int)(rndB() & 7u);
            }

            float echo[2];
            for (int c = 0; c < 2; ++c)
            {
                const float extra = (c == 1) ? wideSamp : 0.f;
                float fbSum = 0.f, outSum = 0.f;
                for (int h = 0; h < 4; ++h)
                {
                    const float tap = drum_[c].read(h4s * kRatio[h] * readMul + extra) * kTrim[h];
                    fbSum += tap * gFb_[h];
                    outSum += tap * gOut_[h];
                }
                float ghost = 0.f;
                if (s_.bErase > 0.5f)
                    ghost = drum_[c].read(h4s * kRev * readMul) * (s_.bErase / 127.f) * 0.48f;

                const float fbSig = playLp_[c].low(fbSum);
                float heard = presence_[c].run(hearLp_[c].low(outSum));
                if (s_.bGap > 0.5f) heard = gapLp_[c].low(heard);

                float fbIn = fbSig * fb_;
                if (howl) fbIn = howl_[c].run(fbIn);

                float x = in[c] ? in[c][i] : 0.f;
                if (!finite(x)) x = 0.f;
                if (x > 2.f) x = 2.f;
                if (x < -2.f) x = -2.f;
                dry_[c] = x;

                float rec = x * drive_ + fbIn + ghost;
                rec = recHp_[c].high(rec);
                rec = recLp_[c].low(rec);
                rec = warm(rec, s_.bend ? clampf(s_.bBias / 127.f, 0.f, 1.f) : 0.f);
                if (drop_ > 0) rec *= 0.15f;
                if (!finite(rec)) rec = 0.f;
                drum_[c].write(rec);
                echo[c] = heard;
            }

            float eL = echo[0], eR = echo[1];
            if (width > 0.001f)
            {
                const float w = width * 0.4f;
                const float a = eL, b = eR;
                eL = a * (1.f - w) + b * w;
                eR = b * (1.f - w) + a * w;
            }
            if (hissAmp > 1.0e-6f)
            {
                const float h = noiseA() * hissAmp;
                eL += h;
                eR += (width > 0.001f) ? noiseA() * hissAmp : h;
            }

            if (fade_ < targetFade) fade_ = std::min(targetFade, fade_ + fadeStep_);
            else if (fade_ > targetFade) fade_ = std::max(targetFade, fade_ - fadeStep_);

            const float side[2] = { eL, eR };
            for (int c = 0; c < 2; ++c)
            {
                const float dry = dry_[c];
                if (fade_ <= 0.f) { out[c][i] = dry; continue; }
                float wet = lvl * (dry + side[c] * vol_);
                wet = ceiling(wet);
                out[c][i] = (fade_ >= 1.f) ? wet : dry + fade_ * (wet - dry);
            }
        }
    }

private:
    void design()
    {
        const float age = clampf(s_.age / 127.f, 0.f, 1.f);
        const float bias = s_.bend ? clampf(s_.bBias / 127.f, 0.f, 1.f) : 0.f;
        const float gap = s_.bend ? clampf(s_.bGap / 127.f, 0.f, 1.f) : 0.f;
        const float tone = (clamp127(s_.tone) - 64.f) / 63.f;          // -1 bass .. +1 treble
        const float tilt = std::pow(2.f, tone * 1.35f);

        float h4sec;
        if (s_.sync > 0)
        {
            const float trim = std::pow(2.f, (clamp127(s_.speed) - 64.f) / 64.f * 0.12f);
            h4sec = (60.f / s_.bpm) * kDiv[s_.sync] * trim;
        }
        else
            h4sec = kHead4 * std::pow(2.f, (clamp127(s_.speed) - 64.f) / 64.f);
        h4sec = clampf(h4sec, 0.040f, 2.0f);
        h4Target_ = h4sec * fs_;
        revHz_ = 1.f / (h4sec * kRev);

        const int mask = kMask[s_.sw];
        int nOn = 0;
        for (int h = 0; h < 4; ++h) if (mask & (1 << h)) ++nOn;
        if (nOn < 1) nOn = 1;
        const float bleed = s_.bend ? clampf(s_.bBleed / 127.f, 0.f, 1.f) : 0.f;
        const float outN = 1.f / std::pow((float)nOn, 0.55f);
        const float fbN = 1.f / std::sqrt((float)nOn);
        for (int h = 0; h < 4; ++h)
        {
            const bool on = (mask & (1 << h)) != 0;
            float o = on ? 1.f : 0.f;
            float f = on ? 1.f : 0.f;
            if (!on && s_.mode == 2) { o = std::max(o, 0.20f); f = std::max(f, 0.05f); }
            if (!on && bleed > 0.f) { o = std::max(o, bleed * 0.9f); f = std::max(f, bleed * 0.45f); }
            gOutT_[h] = o * outN;
            gFbT_[h] = f * fbN;
        }
        fbTarget_ = (s_.mode == 0) ? 0.f : std::pow(clamp127(s_.length) / 127.f, 1.30f);
        volTarget_ = std::pow(clamp127(s_.vol) / 127.f, 1.35f) * 0.82f;
        driveTarget_ = 0.50f + std::pow(clamp127(s_.control) / 127.f, 1.40f) * 2.5f;
        driveTarget_ *= 1.f + bias * 1.7f;

        float lp = 7000.f * tilt;
        lp *= (1.f - 0.78f * age);
        lp *= (1.f - 0.55f * bias);
        lp = clampf(lp, 700.f, 14000.f);
        const float hp = 105.f + bias * 240.f;
        for (int c = 0; c < 2; ++c)
        {
            recLp_[c].lp(lp, fs_);
            recHp_[c].hp(clampf(hp, 40.f, 800.f), fs_);
            const float playHz = clampf(9800.f * (1.f - 0.55f * age), 1200.f, 14000.f);
            playLp_[c].lp(playHz, fs_);
            hearLp_[c].lp(playHz, fs_);
            presence_[c].peak(fs_, 1550.f, 0.85f, 2.1f - 1.2f * age);
            if (gap > 0.f) gapLp_[c].lp(clampf(9000.f * (1.f - 0.92f * gap) + 500.f, 450.f, 12000.f), fs_);
            if (s_.bend && s_.bVar == 2) howl_[c].peak(fs_, 1450.f, 3.6f, 9.f);
            else howl_[c].reset();
        }
    }

    float lutAt(float phase) const
    {
        const int i = (int)(phase * 1024.f) & 1023;
        return lut_[(size_t)i];
    }
    uint32_t rndA() { rngA_ ^= rngA_ << 13; rngA_ ^= rngA_ >> 17; rngA_ ^= rngA_ << 5; return rngA_; }
    uint32_t rndB() { rngB_ ^= rngB_ << 13; rngB_ ^= rngB_ >> 17; rngB_ ^= rngB_ << 5; return rngB_; }
    float noiseA() { return (float)(rndA() & 65535u) / 32768.f - 1.f; }

    Settings s_;
    float fs_ = 48000.f;
    float h4Target_ = 1, h4_ = 1, revHz_ = 1;
    float fbTarget_ = 0, fb_ = 0, volTarget_ = 0, vol_ = 0, driveTarget_ = 1, drive_ = 1;
    float gOutT_[4] = {}, gOut_[4] = {}, gFbT_[4] = {}, gFb_[4] = {};
    float phase_ = 0, wander_ = 0, scrapePhase_ = 0, slip_ = 0, slipKick_ = 0;
    float fade_ = -1, fadeStep_ = 0.01f;
    int slipCount_ = 0, drop_ = 0;
    bool live_ = false;
    uint32_t rngA_ = 1, rngB_ = 1;
    float dry_[2] = {};
    Delay drum_[2];
    Pole recHp_[2], recLp_[2], playLp_[2], hearLp_[2], gapLp_[2];
    Biquad presence_[2], howl_[2];
    std::vector<float> lut_;
};

}  // namespace swl
