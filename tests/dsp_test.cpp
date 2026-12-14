// dsp_test.cpp - Swellz engine tests. Built and run by tools/run_tests.py.
//
// SPDX-License-Identifier: MIT

#include "swellz_engine.h"
#include "swellz_map.h"
#include "swellz_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>

using namespace swl;

static int gFail = 0;
static void check(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++gFail;
}

constexpr float FS = 48000.0f;

static std::vector<float> values()
{
    std::vector<float> v(kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = kDef[i];
    return v;
}

static void render(const Settings& s, const std::vector<float>& inL, const std::vector<float>& inR,
                   std::vector<float>& oL, std::vector<float>& oR, int block = 128)
{
    auto e = std::make_unique<Engine>();
    e->prepare(FS);
    e->set(s);
    const int n = (int)inL.size();
    oL.assign((size_t)n, 0.f); oR.assign((size_t)n, 0.f);
    for (int i = 0; i < n; i += block)
    {
        const int m = std::min(block, n - i);
        e->process(inL.data() + i, inR.data() + i, oL.data() + i, oR.data() + i, m);
    }
}

static int peakAt(const std::vector<float>& x, int center, int rad)
{
    int best = center;
    float p = -1.f;
    const int a = std::max(0, center - rad);
    const int b = std::min((int)x.size() - 1, center + rad);
    for (int i = a; i <= b; ++i)
    {
        const float aabs = std::fabs(x[(size_t)i]);
        if (aabs > p) { p = aabs; best = i; }
    }
    return best;
}

static float peakAbs(const std::vector<float>& x, int center, int rad)
{
    float p = 0.f;
    const int a = std::max(0, center - rad);
    const int b = std::min((int)x.size() - 1, center + rad);
    for (int i = a; i <= b; ++i) p = std::max(p, std::fabs(x[(size_t)i]));
    return p;
}

static Settings timing()
{
    auto v = values();
    v[kMode] = 0;          // one pass, so the second copy cannot be feedback
    v[kAge] = 0;
    v[kWidth] = 0;
    v[kControl] = 40;
    v[kVol] = 110;
    v[kLength] = 0;
    v[kTone] = 64;
    v[kSpeed] = 64;
    v[kSync] = 0;
    v[kLevel] = 64;
    v[kEngage] = 1;
    v[kBend] = 0;
    return toSettings(v.data());
}

static void impulse(std::vector<float>& wet, const Settings& s, int n)
{
    std::vector<float> in((size_t)n, 0.f), oL, oR;
    in[0] = 0.45f;
    render(s, in, in, oL, oR, 128);
    wet.resize((size_t)n);
    for (int i = 0; i < n; ++i) wet[(size_t)i] = oL[(size_t)i] - in[(size_t)i];
}

int main()
{
    // --- bypass is the input, exactly, whatever the knobs say -------------------------------------------------------
    {
        auto v = values();
        v[kEngage] = 0; v[kLevel] = 100; v[kControl] = 127; v[kLength] = 127; v[kVol] = 127; v[kBend] = 1; v[kBMotor] = 100;
        std::vector<float> in(8000), oL, oR;
        for (int i = 0; i < 8000; ++i) in[(size_t)i] = 0.3f * std::sin(2.f * kPi * 220.f * i / FS);
        render(toSettings(v.data()), in, in, oL, oR, 96);
        bool exact = true;
        for (int i = 0; i < 8000; ++i) if (oL[(size_t)i] != in[(size_t)i] || oR[(size_t)i] != in[(size_t)i]) exact = false;
        check(exact, "bypass is bit-exact (level, drive and bends ignored)");
    }

    // --- Bend down ignores the bend knobs; Bend up at zero is the same machine --------------------------------------
    {
        std::mt19937 rng(7);
        std::uniform_real_distribution<float> u(0.f, 127.f);
        auto a = values(), b = values(), c = values();
        for (int k = kBMotor; k <= kBBleed; ++k) a[(size_t)k] = u(rng);
        a[kBVar] = 2; a[kBend] = 0;
        b[kBend] = 0;
        c[kBend] = 1;                 // knobs stay 0, Var stays Stock
        std::vector<float> in(12000), oA, oB, oC, r;
        for (int i = 0; i < 12000; ++i) in[(size_t)i] = 0.25f * std::sin(2.f * kPi * 180.f * i / FS);
        render(toSettings(a.data()), in, in, oA, r, 64);
        render(toSettings(b.data()), in, in, oB, r, 64);
        render(toSettings(c.data()), in, in, oC, r, 128);
        bool off = true, zero = true;
        for (int i = 0; i < 12000; ++i)
        {
            if (oA[(size_t)i] != oB[(size_t)i]) off = false;
            if (oC[(size_t)i] != oB[(size_t)i]) zero = false;
        }
        check(off, "Bend off is bit-identical whatever the bend knobs say");
        check(zero, "Bend on with every bend at zero matches Bend off");
    }

    // --- the four heads land on the measured spacing ----------------------------------------------------------------
    {
        const int expect[4] = {
            (int)std::lround(0.074f * FS), (int)std::lround(0.148f * FS),
            (int)std::lround(0.222f * FS), (int)std::lround(0.296f * FS)
        };
        bool ok = true;
        for (int h = 0; h < 4; ++h)
        {
            Settings s = timing();
            s.sw = h;
            std::vector<float> wet;
            impulse(wet, s, (int)(0.50f * FS));
            const int at = peakAt(wet, expect[h], 80);
            const int err = std::abs(at - expect[h]);
            std::printf("      head %d peak at %d samples (want %d, off by %d)\n", h + 1, at, expect[h], err);
            if (err > 40 || peakAbs(wet, expect[h], 80) < 0.02f) ok = false;
        }
        check(ok, "heads at 74 / 148 / 222 / 296 ms");
    }

    // --- Echo is one pass; Repeat comes back ------------------------------------------------------------------------
    {
        Settings echo = timing();
        echo.sw = 0; echo.mode = 0; echo.length = 120;
        Settings rep = echo; rep.mode = 1;
        const int d = (int)std::lround(0.074f * FS);
        std::vector<float> wE, wR;
        impulse(wE, echo, d * 3);
        impulse(wR, rep, d * 3);
        const float e1 = peakAbs(wE, d, 80), e2 = peakAbs(wE, d * 2, 80);
        const float r1 = peakAbs(wR, d, 80), r2 = peakAbs(wR, d * 2, 80);
        std::printf("      echo second/first %.3f, repeat second/first %.3f\n", e2 / std::max(1e-6f, e1), r2 / std::max(1e-6f, r1));
        check(e1 > 0.02f && e2 < e1 * 0.08f, "Echo mode does not repeat");
        check(r2 > r1 * 0.35f, "Repeat mode feeds the drum back");
    }

    // --- position 6 is heads 2 and 3, not 1 or 4 --------------------------------------------------------------------
    {
        Settings s = timing();
        s.sw = 5;
        std::vector<float> wet;
        impulse(wet, s, (int)(0.40f * FS));
        const int d1 = (int)std::lround(0.074f * FS);
        const float a = peakAbs(wet, d1, 60), b = peakAbs(wet, d1 * 2, 60);
        const float c = peakAbs(wet, d1 * 3, 60), d = peakAbs(wet, d1 * 4, 60);
        std::printf("      switch 2+3 peaks  %.4f %.4f %.4f %.4f\n", a, b, c, d);
        check(b > a * 4.f && c > a * 4.f && b > d * 4.f && c > d * 4.f, "switch 2+3 opens heads 2 and 3 only");
    }

    // --- Swell lets a closed head through ---------------------------------------------------------------------------
    {
        Settings s = timing();
        s.mode = 2; s.sw = 0;          // head 1 selected; swell should leak the others
        std::vector<float> wet;
        impulse(wet, s, (int)(0.40f * FS));
        const int d1 = (int)std::lround(0.074f * FS);
        const float h1 = peakAbs(wet, d1, 60), h4 = peakAbs(wet, d1 * 4, 60);
        check(h1 > 0.02f && h4 > h1 * 0.05f && h4 < h1 * 0.6f, "Swell leaks the closed heads, quieter than the open one");
    }

    // --- SYNC locks head 4 to a quarter note at 120 -----------------------------------------------------------------
    {
        Settings s = timing();
        s.sync = 4; s.sw = 3; s.bpm = 120.f; s.speed = 64;
        std::vector<float> wet;
        impulse(wet, s, (int)(0.70f * FS));
        const int want = (int)std::lround(0.5f * FS);
        const int at = peakAt(wet, want, 100);
        std::printf("      synced quarter peak at %d (want %d)\n", at, want);
        check(std::abs(at - want) < 50 && peakAbs(wet, want, 100) > 0.02f, "Sync 1/4 at 120 BPM is 500 ms on head 4");
    }

    // --- every program is finite, bounded, and not silent -----------------------------------------------------------
    {
        bool ok = true;
        int nProg = 0;
        for (const ProgDef& pd : programs())
        {
            auto v = values();
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            Settings s = toSettings(v.data());
            const int n = (int)(0.8f * FS);
            std::vector<float> in((size_t)n), oL, oR;
            for (int i = 0; i < n; ++i) in[(size_t)i] = 0.22f * std::sin(2.f * kPi * (110.f + 40.f * (i > n / 2)) * i / FS);
            render(s, in, in, oL, oR, 200);
            double pk = 0, e = 0;
            bool fin = true;
            for (int i = 0; i < n; ++i)
            {
                const float a = oL[(size_t)i], b = oR[(size_t)i];
                if (!std::isfinite(a) || !std::isfinite(b)) fin = false;
                pk = std::max(pk, (double)std::fabs(a));
                pk = std::max(pk, (double)std::fabs(b));
                e += (double)a * a;
            }
            if (!fin || pk > 1.05 || e < 1.0) { ok = false; std::printf("      BAD program %s peak %.3f energy %.2f\n", pd.name, pk, e); }
            ++nProg;
        }
        std::printf("      %d programs\n", nProg);
        check(ok && nProg >= 16, "every program finite, under full scale, not silent");
    }

    // --- a repeat program still has a tail after the note -----------------------------------------------------------
    {
        auto v = values();
        Settings s = toSettings(v.data());
        const int n = (int)(1.2f * FS);
        std::vector<float> in((size_t)n, 0.f), oL, oR;
        for (int i = 0; i < (int)(0.2f * FS); ++i) in[(size_t)i] = 0.4f * std::sin(2.f * kPi * 220.f * i / FS);
        render(s, in, in, oL, oR, 128);
        double tail = 0;
        for (int i = (int)(0.55f * FS); i < (int)(0.90f * FS); ++i) tail += (double)oL[(size_t)i] * oL[(size_t)i];
        check(tail > 0.01, "Init keeps repeating after the note");
    }

    // --- stress: random knobs, random block sizes -------------------------------------------------------------------
    {
        std::mt19937 rng(11);
        std::uniform_real_distribution<float> u(0.f, 127.f);
        std::uniform_int_distribution<int> blocks(1, 512);
        Engine e;
        e.prepare(FS);
        const int n = (int)(8.f * FS);
        double pk = 0;
        bool fin = true;
        int done = 0;
        while (done < n)
        {
            auto v = values();
            for (int k = 0; k < kNumParams; ++k) v[(size_t)k] = (k == kEngage) ? 1.f : u(rng);
            v[kSwitch] = (float)((int)u(rng) % 12);
            v[kMode] = (float)((int)u(rng) % 3);
            v[kSync] = (float)((int)u(rng) % 8);
            v[kBVar] = (float)((int)u(rng) % 3);
            e.set(toSettings(v.data()));
            const int m = std::min(blocks(rng), n - done);
            std::vector<float> in((size_t)m), oL((size_t)m), oR((size_t)m);
            for (int i = 0; i < m; ++i) in[(size_t)i] = 0.35f * std::sin(0.13f * (done + i));
            e.process(in.data(), in.data(), oL.data(), oR.data(), m);
            for (int i = 0; i < m; ++i)
            {
                if (!std::isfinite(oL[(size_t)i]) || !std::isfinite(oR[(size_t)i])) fin = false;
                pk = std::max(pk, (double)std::fabs(oL[(size_t)i]));
                pk = std::max(pk, (double)std::fabs(oR[(size_t)i]));
            }
            done += m;
        }
        std::printf("      stress peak %.3f\n", pk);
        check(fin && pk < 1.2, "8 s of random settings stay finite and bounded");
    }

    // --- a rough CPU figure, printed for the README -----------------------------------------------------------------
    {
        Engine e;
        e.prepare(FS);
        e.set(toSettings(values().data()));
        const int n = (int)(3.f * FS);
        std::vector<float> in((size_t)n), oL((size_t)n), oR((size_t)n);
        for (int i = 0; i < n; ++i) in[(size_t)i] = 0.2f * std::sin(2.f * kPi * 180.f * i / FS);
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < n; i += 128) e.process(in.data() + i, in.data() + i, oL.data() + i, oR.data() + i, 128);
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("      CPU %.2f %% of one core (%.0f x real time) over 3 s\n", 100.0 * sec / 3.0, 3.0 / sec);
        check(sec < 3.0, "keeps up with real time on this PC");
    }

    std::printf(gFail ? "\n%d FAILED\n" : "\nall passed\n", gFail);
    return gFail;
}
