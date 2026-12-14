// Swellz.cpp - Swellz: a magnetic-drum echo for standalone MPCs.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/swellz_engine.h (signal flow in its header), the parameter list in src/swellz_params.h, the
// defaults and factory programs in src/swellz_map.h. This file feeds the engine and writes the value text.
//
// Threads (the MoodRing 0.1.3 way): Swellz never calls the host (the exception: a short report after a preset pick,
// see gc_preset_report.h), never writes its own parameters and starts no threads. prepare() / reset() can arrive on
// the UI thread while process() runs, so they only raise a flag and the engine is reset on the audio thread.
// The level eye and the footswitch lamp are drawn by the skin from the footswitch parameter.
//
// MIDI: effects get none on the MPC, and this one has none. SYNC reads the host tempo inside process().

#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include "swellz_engine.h"
#include "swellz_map.h"
#include "swellz_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace swl;

class Swellz : public mpc::Plugin
{
public:
    Swellz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        knob("control", "Control", kControl);
        knob("length", "Length", kLength);
        knob("vol", "Vol", kVol);
        knob("tone", "Tone", kTone);
        addParam(choiceParam("switch", "Switch", {
            "1", "2", "3", "4", "1+2", "2+3", "3+4", "1+3", "2+4", "1+2+3", "2+3+4", "All" }, (int)kDef[kSwitch]));
        addParam(choiceParam("mode", "Mode", { "Echo", "Repeat", "Swell" }, (int)kDef[kMode]));
        knob("speed", "Speed", kSpeed);
        addParam(choiceParam("sync", "Sync", { "Off", "1/16", "1/8", "1/8d", "1/4", "1/4d", "1/2", "1 bar" }, (int)kDef[kSync]));
        knob("age", "Age", kAge);
        knob("width", "Width", kWidth);
        sw("engage", "Engage", kEngage);
        knob("b_motor", "Motor", kBMotor);
        knob("b_bias", "Bias", kBBias);
        knob("b_gap", "Gap", kBGap);
        knob("b_erase", "Erase", kBErase);
        knob("b_scrape", "Scrape", kBScrape);
        knob("b_bleed", "Bleed", kBBleed);
        addParam(choiceParam("b_var", "Var", { "Stock", "Slip", "Howl" }, 0));
        addParam(boolParam("b_bend", "Bend", false));
        if (numParams() != kNumParams) mpc::log("Swellz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { engine_.prepare((float)newFs); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        Settings s = toSettings(v);
        if (ctx.transport.tempoValid && ctx.transport.bpm >= 20.0 && ctx.transport.bpm <= 400.0)
            s.bpm = (float)ctx.transport.bpm;
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kLevel:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)levelDb(v)); out = buf; return true;
            case kControl: case kLength: case kVol: case kAge: case kWidth:
                out = pct(v); return true;
            case kTone:
            {
                const int n = (int)std::lround((v - 64.0f) / 63.0f * 10.0f);
                if (n == 0) out = "Flat";
                else if (n < 0) { std::snprintf(buf, sizeof buf, "Bass %d", -n); out = buf; }
                else { std::snprintf(buf, sizeof buf, "Treble %d", n); out = buf; }
                return true;
            }
            case kSpeed:
                std::snprintf(buf, sizeof buf, "%.0f ms", (double)speedMs(v)); out = buf; return true;
            case kBMotor: case kBBias: case kBGap: case kBErase: case kBScrape: case kBBleed:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Swellz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('S', 'w', 'l', 'z');
        i.version = 100;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 384000;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    Engine engine_;
    std::atomic<double> pendingFs_{ 48000.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Swellz)
