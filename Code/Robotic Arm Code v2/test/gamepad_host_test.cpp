#include <cstdio>
#include <cmath>
#include "motion.h"
#include "wrist.h"
using namespace mot;

// emulate the 20 kHz ISR + 1 kHz planner loop
static void run(Axis** g, int n, float seconds, void(*cb)(float)=nullptr) {
  int ticksPerMs = TICK_HZ/1000;
  int ms = (int)(seconds*1000);
  for (int m=0;m<ms;m++){
    updateGroup(g,n,0.001f);
    for (int t=0;t<ticksPerMs;t++) for(int k=0;k<n;k++) g[k]->gen.tick();
    if (cb) cb(m*0.001f);
  }
}

int main(){
  // 1) single MOVE: exact landing
  {
    Axis a; moveBy(a, 1000, 2000, ACCEL); Axis* g[]={&a};
    run(g,1,1.0f);
    printf("MOVE 1000: pos=%d mode=%d done=%d v=%.1f\n",(int)a.gen.pos,a.mode,a.done,a.v);
    Axis b; moveBy(b, -37, 2000, ACCEL); Axis* g2[]={&b}; run(g2,1,0.5f);
    printf("MOVE -37 : pos=%d done=%d\n",(int)b.gen.pos,b.done);
    Axis c; c.gen.pos=0; moveBy(c, 5000, 2000, ACCEL); Axis* g3[]={&c}; run(g3,1,0.5f);
    jog(c,0); // zero request must not cancel
    printf("zero-jog keeps MOVE: mode=%d (2=MOVE)\n", c.mode);
  }
  // 2) wrist pitch only -> A and B identical; roll only -> opposite
  {
    Axis A,B; Axis* g[]={&A,&B};
    float a,b; wrist::jointToMotor(30,0,a,b); printf("pitch30 -> A=%.1f B=%.1f steps\n",a,b);
    wrist::jointToMotor(0,30,a,b); printf("roll30  -> A=%.1f B=%.1f steps\n",a,b);
    float p,r; wrist::motorToJoint(a,b,p,r); printf("roundtrip -> pitch=%.2f roll=%.2f\n",p,r);
    // jog diag, check A/B velocity ratio stays constant during ramp
    float vA,vB; wrist::jointToMotor(60,20,vA,vB);
    jog(A,vA); jog(B,vB);
    float maxdev=0;
    for(int m=0;m<300;m++){ updateGroup(g,2,0.001f);
      if (fabsf(A.v)>1) { float dev=fabsf(B.v/A.v - vB/vA); if(dev>maxdev) maxdev=dev; } }
    printf("jog ramp: final A=%.0f B=%.0f (want %.0f %.0f), ratio dev during ramp=%.4f\n",A.v,B.v,vA,vB,maxdev);
    // clamp preserves ratio
    float x=20000,y=10000; wrist::clampPair(x,y,SPEED_LIMIT); printf("clamp -> %.0f %.0f (2:1 kept)\n",x,y);
  }
  // 3) coordinated home from (30deg pitch, -50deg roll): both should finish together
  {
    Axis A,B; Axis* g[]={&A,&B};
    float tA,tB; wrist::jointToMotor(30,-50,tA,tB);
    A.gen.pos=(int32_t)lroundf(tA); B.gen.pos=(int32_t)lroundf(tB);
    int32_t dA=-A.gen.pos, dB=-B.gen.pos;
    float dmax=fmaxf(fabsf((float)dA),fabsf((float)dB));
    float big=WRIST_MOVE_DPS*wrist::k();
    float rA=fabsf((float)dA)/dmax, rB=fabsf((float)dB)/dmax;
    moveBy(A,dA,fmaxf(big*rA,1),fmaxf(ACCEL*rA,100));
    moveBy(B,dB,fmaxf(big*rB,1),fmaxf(ACCEL*rB,100));
    int tdoneA=-1,tdoneB=-1; float maxPathErr=0;
    int32_t sA=A.gen.pos,sB=B.gen.pos;
    for(int m=0;m<6000;m++){
      updateGroup(g,2,0.001f);
      for(int t=0;t<20;t++){A.gen.tick();B.gen.tick();}
      if(A.done&&tdoneA<0)tdoneA=m; if(B.done&&tdoneB<0)tdoneB=m;
      // path error: how far off the straight line (in steps) A/B progress fractions differ
      float fa=(float)(A.gen.pos-sA)/(float)dA, fb=(float)(B.gen.pos-sB)/(float)dB;
      float e=fabsf(fa-fb); if(e>maxPathErr)maxPathErr=e;
    }
    printf("home: dA=%d dB=%d  A done @%dms, B done @%dms, final pos A=%d B=%d, max progress mismatch=%.3f\n",
      dA,dB,tdoneA,tdoneB,(int)A.gen.pos,(int)B.gen.pos,maxPathErr);
  }
  // 4) direction reversal while jogging passes through zero cleanly
  {
    Axis a; Axis* g[]={&a}; jog(a,2000); run(g,1,0.5f); int32_t p1=a.gen.pos; jog(a,-2000); run(g,1,0.8f);
    printf("reversal: pos after fwd=%d after rev=%d v=%.0f\n",(int)p1,(int)a.gen.pos,a.v);
  }
  // 5) max rate check at SPEED_LIMIT: count steps in 1s
  {
    Axis a; Axis* g[]={&a}; jog(a,8000); run(g,1,1.0f); int32_t p0=a.gen.pos; run(g,1,1.0f);
    printf("steps in 1s at 8000 sps cmd: %d\n",(int)(a.gen.pos-p0));
  }
}