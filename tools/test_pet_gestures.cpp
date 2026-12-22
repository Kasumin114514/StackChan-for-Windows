#include <cassert>
#include <initializer_list>
#include <cstdint>
#include <cstdio>
#if defined(_MSC_VER) && !defined(__clang__)
static int __builtin_popcount(unsigned n) {
 int cnt=0; while(n){cnt+=n&1;n>>=1;}return cnt;
}
#endif
#include "../firmware/examples/cores3/main/pet_gestures.h"
using namespace pet;
int main(){
 for(uint32_t t : {uint32_t(100),uint32_t(0xffffff20u)}) {
    Recognizer r;
    assert(r.step(Input::Down,t)==None);
    assert(r.step(Input::Up,t+80)==None);
    assert(r.step(Input::Idle,t+400)==None);
    assert(r.step(Input::Idle,t+410)==Tap);
    assert(r.step(Input::Idle,t+900)==None);
    assert(r.step(Input::Down,t+1000)==None);
    assert(r.step(Input::Up,t+1090)==None);
    assert(r.step(Input::Down,t+1300)==None);
    assert(r.step(Input::Up,t+1400)==DoubleTap);
    assert(r.step(Input::Idle,t+1800)==None);
    assert(r.step(Input::Down,t+2000)==None);
    assert(r.step(Input::ToFront,t+2080)==None);
    assert(r.step(Input::Up,t+2200)==Forward);
    assert(r.step(Input::Idle,t+2700)==None);
    assert(r.step(Input::Down,t+3000)==None);
    assert(r.step(Input::ToBack,t+3100)==None);
    assert(r.step(Input::Up,t+3200)==Backward);
    assert(r.step(Input::Down,t+4000)==None);
    assert(r.step(Input::Idle,t+5000)==None);
    assert(r.step(Input::Up,t+5300)==Hold);
    assert(r.step(Input::Idle,t+6000)==None);
 }
 Bags b;uint32_t rng=42;
 for(int i=0;i<5;i++) {
   int prev=-1,used=0;
   for(int j=1;j<=3000;++j) {
     rng=1664525u*rng+1013904223u;
     int id=b.next(Kind(i),rng);
     assert(id>=0 && id/3==i && id!=prev);
     used|=1<<(id%3);prev=id;
     if(j%3==0){assert(used==7);used=0;}
   }
 }
 for(auto &m:moves) {
    int end=-1;
    for(int i=0;i<6;++i) {
      const Pose& p=m[i];
      if (!p.ms) break;
      assert(p.yaw>=-11 && p.yaw<=11 && p.pitch>=0 && p.pitch<=9);
      assert(p.ms>=200);end=i;
    }
    assert(end>=1 && end<5 && m[end].yaw==0 && m[end].pitch==0);
 }
 puts("5 gestures; timer rollover; 15,000 selections; 9 bounded motion paths OK");
}
