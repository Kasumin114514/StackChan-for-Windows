#pragma once
#include <Avatar.h>
#include <atomic>
#include <cstring>
#include "basic_parts.h"

// Extra monochrome M5Stack-Avatar Drawables. The stock six expressions keep
// using upstream Eye and Mouth. Switching looks never reallocates Face/canvas.
namespace basic {
static std::atomic<uint32_t> selection{0};
static std::atomic<uint32_t> draws{0};
static std::atomic<uint32_t> reaction{0};
static_assert(count < 256, "selection packs a one-based ID and two percentages");

inline unsigned find(const char *name) {
    for (unsigned i=0; i<count; ++i) {
        if (strcmp(styles[i].name, name) == 0) return i+1;
    }
    return 0;
}

inline void select(unsigned id, unsigned left=100, unsigned right=100) {
    selection.store(id | (left << 8) | (right << 16), std::memory_order_relaxed);
}

inline unsigned current() {
    return selection.load(std::memory_order_relaxed) & 255u;
}

inline const char* name() {
    const unsigned id = current();
    return id ? styles[id-1].name : "";
}

inline int step(float ratio, int maxStep) {
    return !(ratio > 0.f) ? 0 : ratio >= 1.f ? maxStep : int(ratio*maxStep+.5f);
}

inline void paint(M5Canvas *canvas, int x, int y, uint16_t glyph, m5avatar::DrawContext *ctx) {
    const uint16_t color = ctx->getColorDepth()==1 ? 1 : ctx->getColorPalette()->get(COLOR_PRIMARY);
    const int8_t *p=strokes+offsets[glyph], *end=strokes+offsets[glyph+1];
    for (; p<end; p+=3) canvas->drawFastHLine(x+p[0],y+p[1],p[2],color);
}

class EyePart final : public m5avatar::Drawable {
    bool left;
    m5avatar::Eye stock;
public:
    explicit EyePart(bool l) : left(l), stock(8,l) {}
    void draw(M5Canvas *canvas, m5avatar::BoundingRect box, m5avatar::DrawContext *ctx) override {
        const uint32_t snapshot = selection.load(std::memory_order_relaxed);
        const unsigned overlay = reaction.load(std::memory_order_relaxed);
        const unsigned id = overlay ? overlay : (snapshot & 255u);
        if (!id || ctx->getExpression()!=m5avatar::Expression::Neutral) {
            stock.draw(canvas,box,ctx);
            return;
        }
        const Parts& parts=styles[id-1];
        const unsigned limit=overlay ? (left ? styles[id-1].defaultLeft : 100) :
                                  ((snapshot >> (left?8:16)) & 255u);
        const float open=left ? ctx->getLeftEyeOpenRatio() : ctx->getRightEyeOpenRatio();
        // Preserve the user's setting across automatic blinks.
        const int i = (overlay || open>0.f) ? (limit*eyeSteps+50)/100 : 0;
        auto gaze = left ? ctx->getLeftGaze() : ctx->getRightGaze();
        paint(canvas,box.getCenterX()+int(gaze.getHorizontal()*3),
              box.getCenterY()+int(gaze.getVertical()*3),
              left ? parts.left[i] : parts.right[i],ctx);
    }
};

class MouthPart final : public m5avatar::Drawable {
    m5avatar::Mouth stock{50,90,4,60};
public:
    void draw(M5Canvas *canvas, m5avatar::BoundingRect box, m5avatar::DrawContext *ctx) override {
        const unsigned overlay=reaction.load(std::memory_order_relaxed);
        const unsigned id=overlay ? overlay : current();
        if (!id || ctx->getExpression()!=m5avatar::Expression::Neutral) {
            stock.draw(canvas,box,ctx);
            return;
        }
        const int i=step(ctx->getMouthOpenRatio(),mouthSteps);
        paint(canvas,box.getLeft(),box.getTop(),styles[id-1].mouth[i],ctx);
        draws.fetch_add(1, std::memory_order_relaxed);
    }
};

inline m5avatar::Face* createFace() {
    return new m5avatar::Face(new MouthPart(), new EyePart(false), new EyePart(true),
                              new m5avatar::Eyeblow(32,0,false), new m5avatar::Eyeblow(32,0,true));
}
} // namespace basic
