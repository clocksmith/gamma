/* Supplemental clock only. The speed gate uses the original phase_change
 * entry point. This profile needs a registered integer state at BOTH ends.
 * Each cache line of work counters belongs to one worker. */
#include "heads.c"
#include <time.h>

static inline uint64_t stamp_ns(void){
    struct timespec v;
    clock_gettime(CLOCK_MONOTONIC,&v);
    return (uint64_t)v.tv_sec*1000000000u+(uint64_t)v.tv_nsec;
}

static void with_pins(uint8_t *leaves,const int8_t *e,const uint8_t *side,
                     const uint32_t *offset,uint32_t n,const uint8_t *pinned,
                     uint8_t *out){
    if(!pinned){
        state_stamp(leaves,e,side,offset,n,out);
        return;
    }
    uint8_t a[96];
    root(leaves,NULL,out);
    sum256(e,NSITES*NROW,a);
    memcpy(a+32,pinned,64);
    sum256(a,sizeof(a),out+96);
}

int trace_phase(uint16_t *w,const int8_t *menu,const Sines *sinus,int mode,int prev,int next,
                const int8_t *e,uint8_t *side,const uint32_t *offset,uint32_t count,
                uint8_t *leaves,uint8_t *out,const uint8_t *pinned,uint64_t *times){
    if(!w||!menu||!sinus||!e||!leaves||!out||!times||
       (mode!=SIDE&&mode!=INSIDE)||prev<0||prev>7||next<0||next>7||next==prev)return -1;
    if(mode==SIDE){
        if(!side||!offset||offset[0]||offset[LEAVES]!=count)return -2;
        for(int i=0;i<LEAVES;i++)
            if(offset[i+1]<offset[i]||offset[i+1]-offset[i]>DATA_BYTES)return -2;
    }else if(side||offset||count||pinned)return -2;
    int bad=0;
    memset(times,0,sizeof(*times)*8*(SEGMENTS+1));
    uint64_t all=stamp_ns();
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:bad)
#endif
    for(int s=0;s<LEAVES;s++){
#ifdef _OPENMP
        int tid=omp_get_thread_num();
#else
        int tid=0;
#endif
        uint16_t *data=w+s*BLOCK;
        uint64_t *slot=times+tid*8;
        uint64_t start=stamp_ns();
        Chain ch=transition(menu,sinus,s/PER_SITE,prev,next);
        for(int r=0;r<ROWSPERLEAF;r++)
            bad|=grid_row(data+r*COLS,e[s*ROWSPERLEAF+r],(s%PER_SITE)*ROWSPERLEAF+r,&ch,0);
        uint64_t commit=stamp_ns();
        leaf(data,leaves+32*s);
        uint64_t end=stamp_ns();
        slot[0]+=commit-start;
        slot[1]+=end-commit;
        slot[2]++;
        slot[3]=(uint64_t)ch.length;
    }
    uint64_t calc=stamp_ns();
    if(!bad)with_pins(leaves,e,side,offset,count,pinned,out);
    uint64_t stop=stamp_ns();
    times[8*SEGMENTS]=calc-all;
    times[8*SEGMENTS+1]=stop-calc;
    return bad;
}

/* A fault-injection check for the explicitly weaker data-integrity contract.
 * Operates only on fixture arrays. */
int damaged_index(void){
    uint8_t scratch[LEAVES*32]={0},payload[2]={0},before[128],after[128],weak[128],pinned[64];
    int8_t scales[NROW*NSITES]={0};
    uint32_t off[LEAVES+1]={0};
    off[LEAVES]=sizeof(payload);
    sum256(off,sizeof(off),pinned);
    sum256(payload,sizeof(payload),pinned+32);
    state_stamp(scratch,scales,payload,off,sizeof(payload),before);
    payload[1]^=1;
    with_pins(scratch,scales,payload,off,sizeof(payload),pinned,weak);
    state_stamp(scratch,scales,payload,off,sizeof(payload),after);
    return !memcmp(weak,before,sizeof(weak))&&memcmp(before,after,sizeof(before))!=0;
}
