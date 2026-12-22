#pragma once
// Included by cores3/main.cpp after the servo, display, audio and protocol helpers.
// State transitions and servo transactions run only in loop(); no blocking pose waits.
namespace pet {
static Recognizer input;
static Bags bag;
static uint32_t started=0, duration=0, sequence=0;
static uint8_t lastActions=0;
static int lastCue=-1;
static bool byButton=false;
static bool showing=false;
static bool neckReleased=false, neckBusy=false;
static uint32_t neckAt=0;
static const Pose* pose=nullptr;
static int originYaw=0, originPitch=0, mirror=1;
static uint32_t movedAt=0;
static uint16_t waitMs=0;

static void initialize() {
    Preferences p;
    if (p.begin("petreaction",true)) {
        mask=p.getUChar("flags",All)&All;
        p.end();
    }
}

static void manualNeck(bool released) {
    pose=nullptr;
    neckReleased=released;
    neckBusy=true;
    neckAt=millis();
}

static void hideFace() {
    if (!showing) return;
    showing=false;
    basic::reaction.store(0,std::memory_order_relaxed);
    if (!g_image_face_active) {
        avatar.setExpression(g_face_idle_expression);
        if (!g_wav_playing) avatar.setMouthOpenRatio(g_face_idle_mouth);
    }
}

static bool showFace(const char* face) {
    if (!g_head_touch_avatar || g_image_face_active || g_mic_recording) return false;
    const unsigned id=basic::find(face);
    if (!id) return false;
    if (!showing) avatar.setExpression(Expression::Neutral);
    showing=true;
    basic::reaction.store(id,std::memory_order_relaxed);
    if (!g_wav_playing) avatar.setMouthOpenRatio(basic::styles[id-1].defaultMouth/100.f);
    return true;
}

static bool validPose(const Pose& p) {
    int y=originYaw + lroundf(p.yaw*mirror*NECK_STEPS_PER_DEGREE);
    int t=originPitch + lroundf(p.pitch*NECK_STEPS_PER_DEGREE);
    if (!validNeckPosition(y,t)) return false;
    float yaw=(y-servo.getZeroYaw())/NECK_STEPS_PER_DEGREE;
    float pitch=(t-servo.getZeroPitch())/NECK_STEPS_PER_DEGREE;
    return yaw>=YAW_SAFE_MIN_DEG && yaw<=YAW_SAFE_MAX_DEG &&
           pitch>=PITCH_SAFE_MIN_DEG && pitch<=PITCH_SAFE_MAX_DEG;
}

static bool startMotion(Motion movement) {
    if (!g_servo_ready || !g_home_calibrated || neckReleased || neckBusy || g_mic_recording) return false;
    servoLock();
    originYaw=servo.readPos(SERVO_ID_YAW);
    originPitch=servo.readPos(SERVO_ID_PITCH);
    servoUnlock();
    if (!validNeckPosition(originYaw,originPitch)) return false;
    mirror=(esp_random()&1u) ? -1 : 1;
    const Pose* plan=moves[movement];
    for (const Pose* p=plan; p->ms; ++p) if (!validPose(*p)) return false;
    pose=plan;
    waitMs=0;
    return true;
}

static void tickNeck(uint32_t now) {
    if (neckBusy && now-neckAt>=1500) neckBusy=false;
    if (!pose || now-movedAt<waitMs) return;
    if (!pose->ms || g_mic_recording || neckReleased || !g_home_calibrated || !g_servo_ready) {
        pose=nullptr;
        return;
    }
    // If the user touches the head again, wait for release before the next pose.
    if (input.down) return;
    servoLock();
    ensureTorqueOn();
    const int yaw=originYaw+lroundf(pose->yaw*mirror*NECK_STEPS_PER_DEGREE);
    const int pitch=originPitch+lroundf(pose->pitch*NECK_STEPS_PER_DEGREE);
    const bool ok=servo.writePos(SERVO_ID_YAW,yaw,pose->ms) &&
                  servo.writePos(SERVO_ID_PITCH,pitch,pose->ms);
    if (!ok) {
        servo.enableTorque(SERVO_ID_YAW,false);
        servo.enableTorque(SERVO_ID_PITCH,false);
        g_servo_torque=false;
        neckReleased=true;
    }
    servoUnlock();
    movedAt=millis();
    waitMs=pose->ms;
    pose=ok ? pose+1 : nullptr;
}

static void stop() {
    input.clear();
    pose=nullptr;
    duration=0;
    hideFace();
}

static bool busy() {
    return duration || pose || g_mic_recording || g_wav_playing || !wavQueueEmpty();
}

static bool react(int index, uint8_t flags, bool test) {
    if (index<0 || index>=Count || busy()) return false;
    const Cue& cue=cues[index];
    uint8_t actual=0;
    if ((flags & Face) && showFace(cue.face)) actual|=Face;
    if (g_head_pet_sound && (flags & Voice)) {
        auto* buf=static_cast<uint8_t*>(ps_malloc(cue.clip.len));
        if (buf) {
            memcpy(buf,cue.clip.data,cue.clip.len);
            if (wavQueuePush(buf,cue.clip.len)) actual|=Voice;
            else free(buf);
        }
    }
    if (g_head_pet_sound && (flags & Neck) && startMotion(cue.motion)) actual|=Neck;
    if (!actual) return false;
    lastCue=index; byButton=test; lastActions=actual; ++sequence;
    started=millis();
    duration=(actual & Voice) ? cue.duration+140u : 1500u;
    serialLock();
    Serial.printf("{\"event\":\"head_pet_sound\",\"played\":%s,\"cue\":%d,\"actions\":%u,\"test\":%s,\"at\":%lu}\n",
                  (actual & Voice)?"true":"false", index, unsigned(actual), test?"true":"false",
                  static_cast<unsigned long>(started));
    serialUnlock();
    return true;
}

static void poll() {
    const uint32_t now=millis();
    if (duration && now-started>=duration) {
        duration=0;
        hideFace();
    }
    tickNeck(now);
}

static void touch(Si12T::Gesture g, uint32_t now) {
    Input ev=Input::Idle;
    switch (g) {
        case Si12T::Gesture::Press: ev=Input::Down; break;
        case Si12T::Gesture::Release: ev=Input::Up; break;
        case Si12T::Gesture::SwipeForward: ev=Input::ToFront; break;
        case Si12T::Gesture::SwipeBackward: ev=Input::ToBack; break;
        default: break;
    }
    const Kind kind=input.step(ev,now);
    if (busy() || !mask) {
        input.pending=false;
        return;
    }
    if (ev==Input::Down && (mask & Face)) showFace("stare");
    if (kind!=None) {
        hideFace();
        if (!input.down) react(bag.next(kind,esp_random()),mask,false);
    }
    if (showing && !duration && !input.down && !input.pending) hideFace();
}

static void reply() {
    char extra[190];
    snprintf(extra,sizeof(extra),
             "\"pet_mask\":%u,\"pet_id\":%d,\"pet_seq\":%lu,\"actions\":%u,\"test\":%s,\"active\":%s,\"overlay\":%u",
             unsigned(mask),lastCue,static_cast<unsigned long>(sequence),unsigned(lastActions),
             byButton?"true":"false",busy()?"true":"false",unsigned(basic::reaction.load()));
    sendAckOk(extra);
}

static void command(const char* arg) {
    if (!strcmp(arg,"read")) { reply(); return; }
    int end=0,index=-1,flags=-1;
    if (sscanf(arg,"save,%1d%n",&flags,&end)==1 && !arg[end] && flags>=0 && flags<=All) {
        if (flags!=mask) {
            Preferences prefs;
            if (!prefs.begin("petreaction",false)) { sendAckError("pet storage failed"); return; }
            const bool ok=prefs.putUChar("flags",uint8_t(flags))==1;
            prefs.end();
            if (!ok) { sendAckError("pet storage failed"); return; }
            mask=uint8_t(flags);
            if (!(mask & Face)) hideFace();
            if (!mask) input.clear();
        }
        reply();
        return;
    }
    if (sscanf(arg,"try,%2d,%1d%n",&index,&flags,&end)==2 && !arg[end] &&
        index>=0 && index<Count && flags>0 && flags<=All) {
        if (busy() || input.down || input.pending) { sendAckError("pet busy"); return; }
        if (!react(index,uint8_t(flags),true)) { sendAckError("pet unavailable"); return; }
        reply();
        return;
    }
    sendAckError("invalid pet request");
}
} // namespace pet
