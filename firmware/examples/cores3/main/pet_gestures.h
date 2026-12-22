#pragma once
#include <stdint.h>

namespace pet {
enum class Input : uint8_t { Idle, Down, Up, ToFront, ToBack };
enum Kind : int8_t { None=-1, Tap=0, DoubleTap=1, Forward=2, Backward=3, Hold=4 };
constexpr uint32_t DoubleMs=320, HoldMs=950;
constexpr int GroupSize=3, Groups=5;
constexpr uint8_t Voice=1, Face=2, Neck=4, All=7;

// Only dispatch a finished gesture. A swipe starts as a press; waiting for
// release avoids two reactions and keeps the neck still under the user's hand.
struct Recognizer {
    bool down=false, pending=false, second=false;
    uint32_t pressed=0, released=0;
    Kind swipe=None;
    void clear() { down=pending=second=false; swipe=None; }
    Kind step(Input event, uint32_t now) {
        Kind result=None;
        if (pending && now-released>DoubleMs) { pending=false; result=Tap; }
        if (event==Input::Down && !down) {
            down=true; pressed=now; second=pending; pending=false; swipe=None;
        } else if (down) {
            if (event==Input::ToFront) swipe=Forward;
            if (event==Input::ToBack) swipe=Backward;
            if (event==Input::Up) {
                down=false;
                if (swipe!=None) return swipe;
                if (now-pressed>=HoldMs) return Hold;
                if (second) return DoubleTap;
                pending=true; released=now;
            }
        }
        return result;
    }
};

// A three-card bag per gesture. Each round visits all three, without
// repeating the last card when a new round starts.
struct Bags {
    uint8_t remaining[Groups]={}, last[Groups]={};
    int next(Kind kind, uint32_t random) {
        const int group=static_cast<int>(kind);
        if (group<0 || group>=Groups) return -1;
        uint8_t& mask=remaining[group];
        if (!mask) mask=7;
        uint8_t choices=mask & ~last[group];
        if (!choices) choices=mask;
        int k=random % __builtin_popcount(unsigned(choices));
        for (int i=0; i<GroupSize; ++i) {
            const uint8_t bit=uint8_t(1u<<i);
            if ((choices & bit) && k--==0) {
                mask &= ~bit;
                last[group]=bit;
                return group*GroupSize+i;
            }
        }
        return -1;
    }
};

enum Motion : uint8_t { Peek, Nod, Look, Dance, Bounce, Shy, Shake, Sway, Sleep };
struct Pose { int8_t yaw, pitch; uint16_t ms; };
// Offsets relative to the measured position. Every sequence returns to (0,0).
static constexpr Pose moves[][6] = {
    {{0,9,270},{0,9,240},{0,0,360}},
    {{0,7,285},{0,0,270}},
    {{10,3,310},{-9,4,410},{0,0,340}},
    {{9,6,290},{-9,8,350},{8,4,340},{0,0,310}},
    {{0,7,240},{0,1,260},{0,7,245},{0,0,280}},
    {{-11,2,420},{-11,2,230},{0,0,420}},
    {{-6,4,220},{6,4,235},{-5,4,240},{0,0,260}},
    {{8,4,490},{-8,6,590},{0,0,500}},
    {{0,5,630},{0,0,680}},
};
} // namespace pet
