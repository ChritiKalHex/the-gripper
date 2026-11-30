#pragma once
#include <math.h>


// to use create a a TwoActuatorArm arm and pass these points to the constructor (the cariables are from my drawing ill put somewhere)
// P: base pivot
// b: fixed base of actuator 1
// y0: where actuator 1 attaches to the arm
// x0: pivot of the plank
// m2: motor end of the lead screw
// z end: where the screw attaches to the plank
// z tip: bottom of the plank
// arm.solve(dl1, da, p) <- this will tell you if the geometery is possible and update p with the postions
// create 2 LeadScrew objects and set the stepsPerInch variable


struct Vec2 { float x, y; };

static inline Vec2 vsub(Vec2 a, Vec2 b) { return {a.x - b.x, a.y - b.y}; }
static inline Vec2 vadd(Vec2 a, Vec2 b) { return {a.x + b.x, a.y + b.y}; }
static inline float vnorm(Vec2 a) { return sqrtf(a.x * a.x + a.y * a.y); }
static inline float vcross(Vec2 a, Vec2 b) { return a.x * b.y - a.y * b.x; }
static inline Vec2 vrot(Vec2 r, float th) {
    float c = cosf(th), s = sinf(th);
    return {c * r.x - s * r.y, s * r.x + c * r.y};
}


struct ActuatorTriangle {
    float d, r, l0, side, phi0;

    void init(Vec2 pivot, Vec2 base, Vec2 lever) {
        Vec2 a = vsub(base, pivot), c = vsub(lever, pivot);
        d = vnorm(a);
        r = vnorm(c);
        l0 = vnorm(vsub(base, lever));
        side = (vcross(a, c) >= 0.0f) ? 1.0f : -1.0f;
        phi0 = angleFor(l0);
    }

    float angleFor(float l) const {
        float c = (d * d + r * r - l * l) / (2.0f * d * r);
        if (c > 1.0f) c = 1.0f;
        if (c < -1.0f) c = -1.0f;
        return acosf(c);
    }

    bool rotation(float dl, float &dtheta) const {
        float l = l0 + dl;
        float c = (d * d + r * r - l * l) / (2.0f * d * r);
        if (c < -1.0f || c > 1.0f) return false;  // triangle can't close
        dtheta = side * (acosf(c) - phi0);
        return true;
    }
};

struct LeadScrew{
    float stepsPerInch;
    float dlFromSteps(long steps) const { return steps / stepsPerInch; }
    long stepsFromDl(float dl) const { return dl * stepsPerInch; }
};

struct TwoPose {
    Vec2 y, x, m2, zEnd, tip;
    float theta1;  // arm 1 rotation about P
    float theta2;  // z rotation about x
};

class TwoActuatorArm {
public:
    TwoActuatorArm(Vec2 P, Vec2 b, Vec2 y0, Vec2 x0, Vec2 m20, Vec2 zEnd0, Vec2 tip0)
        : P_(P), y0_(y0), x0_(x0), m20_(m20), z0_(zEnd0), t0_(tip0) {
        a1_.init(P, b, y0);
        a2_.init(x0, m20, zEnd0);
    }

    float referenceLength1() const { return a1_.l0; }
    float referenceLengthA() const { return a2_.l0; }

    bool solve(float dl1, float da, TwoPose &out) const {
        float th1, rel2;
        if (!a1_.rotation(dl1, th1)) return false;
        if (!a2_.rotation(da, rel2)) return false;

        out.theta1 = th1;
        out.theta2 = th1 + rel2;
        out.y  = vadd(P_, vrot(vsub(y0_,  P_), th1));
        out.x  = vadd(P_, vrot(vsub(x0_,  P_), th1));
        out.m2 = vadd(P_, vrot(vsub(m20_, P_), th1));
        out.zEnd = vadd(out.x, vrot(vsub(z0_, x0_), out.theta2));
        out.tip  = vadd(out.x, vrot(vsub(t0_, x0_), out.theta2));
        return true;
    }

private:
    Vec2 P_, y0_, x0_, m20_, z0_, t0_;
    ActuatorTriangle a1_, a2_;
};