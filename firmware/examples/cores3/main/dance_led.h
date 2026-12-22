#pragma once

#include <stdint.h>
#include <math.h>

// One oscillator shared by both banks. Only the loop task writes I2C.
// A heartbeat changes speed and extends the deadline without restarting the wave.
namespace danceled {
constexpr uint32_t FrameMs = 32, LeaseMs = 2300;
constexpr float Tau = 6.28318530718f;
constexpr uint8_t Count = 12;

struct Color { uint8_t r, g, b; };

inline float triangle(float offset) {
    float x = offset - floorf(offset);
    return fminf(1.f, fmaxf(0.f, fabsf(6.f*x-3.f)-1.f));
}

inline Color pixel(float phase, uint8_t level, unsigned index) {
    // Each light has its own hue and intensity. Two highlights flow against
    // the color gradient, with a broader travelling wave underneath.
    const float u = index/float(Count);
    const float hue = u + phase + .11f*sinf(Tau*(.5f*phase-u));
    const float crest = .5f + .5f*cosf(Tau*(2.f*u-1.75f*phase));
    const float wash = .5f + .5f*sinf(Tau*(u+.75f*phase));
    const float light = 44.f + (80.f+38.f*level)*(.32f*wash+.68f*crest*crest);
    const float glint = 16.f*crest*crest*crest;
    auto channel = [light,glint](float h) {
        return uint8_t(glint + (light-glint)*triangle(h) + .5f);
    };
    return {channel(hue), channel(hue-1.f/3.f), channel(hue+1.f/3.f)};
}

struct Show {
    uint8_t level=0;
    uint32_t renewed=0, last=0, frames=0;
    float phase=0;
    bool failed=false;

    void start(uint8_t speed, uint32_t now) {
        if (!level) {
            phase=0;
            last=now;
            frames=0;
        }
        level=speed;
        renewed=now;
    }
    bool expired(uint32_t now) const { return level && now-renewed>=LeaseMs; }
    bool due(uint32_t now) const { return level && now-last>=FrameMs; }
    void advance(uint32_t now) {
        const float rate = level==1 ? .42f : level==2 ? .76f : 1.12f;
        phase += (now-last) * .001f * rate;
        // 4 whole turns is a period of every component.
        phase -= 4.f*floorf(phase*.25f);
        last=now;
    }
};
} // namespace danceled
