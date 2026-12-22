#include <cassert>
#include <algorithm>
#include <cstdio>
#include "../firmware/examples/cores3/main/dance_led.h"

int main() {
    using namespace danceled;
    for (uint8_t level=1; level<=3; ++level) {
        Show show;
        uint32_t now=0xffffff40u;
        show.start(level,now);
        int lo[Count], hi[Count]={}, energyMin=10000, energyMax=0;
        std::fill_n(lo,Count,256);
        for (int frame=0;frame<625;frame++) {
            if (frame%23==0) {
                const float prev=show.phase;
                show.start(level,now);
                assert(prev==show.phase);
            }
            assert(!show.expired(now));
            assert(!show.due(now+FrameMs-1));
            now+=FrameMs;
            assert(show.due(now));
            show.advance(now);
            assert(show.phase>=0.f && show.phase<4.f);
            int energy=0;
            for (int i=0;i<Count;++i) {
                const Color c=pixel(show.phase,level,i);
                const int peak=std::max({c.r,c.g,c.b});
                assert(peak>=44 && peak<=238);
                energy+=peak;
                lo[i]=std::min(lo[i],peak);
                hi[i]=std::max(hi[i],peak);
            }
            energyMin=std::min(energyMin,energy);
            energyMax=std::max(energyMax,energy);
        }
        for (int i=0;i<Count;++i) assert(hi[i]-lo[i]>90);
        assert(energyMax-energyMin<18);
        assert(show.expired(show.renewed+LeaseMs));
        assert(!show.expired(show.renewed+LeaseMs-1));
        printf("level %d: 625 frames, 12 lamps, per-lamp peak %d..%d, sum of peaks %d..%d\n",
               level,lo[0],hi[0],energyMin,energyMax);
    }
}
