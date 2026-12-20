// Offline SDK hypothesis for the single group 10 gap. D is window 2.
#include "rapp_data.h"
#define D(e,v) window(2,e,v)
static void patch_d(U e,U mask,U bits) {
    D(e,(D(e,-1)&~mask)|bits);
}
static void rapp(void) {
    patch_d(81,3,0);
    for(U i=0;i<128 && !failed;i++) {
        patch_d(92,16,16);
        patch_d(93,127,i);
        U old=D(92,-1);
        D(94,rapp_low[i]);
        D(92,old|32); // all 128 values have bit 8 set
        patch_d(92,16,0);
    }
    for(U i=0;i<3 && !failed;i++) {
        U high=D(88,-1);
        U extra=i==2?D(92,-1):0;
        U shift=3*i;
        D(89+i,i==2?144:160);
        D(88,(high&~(7u<<shift))|(i==2?64:0));
        if(i==2) D(92,extra&~1u);
        U power=i==2?147414:208228;
        high=D(81,-1);
        D(82+2*i,(B)power);
        D(83+2*i,(B)(power>>8));
        shift=2+2*i;
        D(81,(high&~(3u<<shift))|((power>>16)<<shift));
    }
    patch_d(81,3,2);
}
#undef D
