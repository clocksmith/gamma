/* This translation unit owns no weight pointer. Registration proves the
 * finite set of eight canonical states once, before any live update. */
#include "../integer_bridge/bridge.c"
#include "phase.h"

typedef struct {uint16_t words[BLOCK];Payload info;} PhaseCheck;

size_t phase_scratch(void){return sizeof(PhaseCheck);}
size_t phase_temp(void){return sizeof(Payload)+sizeof(Chain)+6*sizeof(int);}
int phase_lanes(void){return LANES;}

static int phase_inspect(const uint16_t *w,int8_t *e,int slot,int mode,unsigned *ledger,
                         const int8_t *menu,const Sines *sinus){
    if(!fp_ok()||choose_rows(w,e))return 1;
    const int path[]={0,1,3,7,6,4,5,2,0};
    PhaseCheck p;
    int err=0;
    if(encode_leaf(p.words,w,e,mode,&p.info,ledger)){err=2;goto done;}
    for(size_t k=1;k<sizeof(path)/sizeof(*path);k++){
        Chain ch=transition(menu,sinus,slot/PER_SITE,path[k-1],path[k]);
        for(int r=0;r<ROWSPERLEAF;r++){
            int row=(slot%PER_SITE)*ROWSPERLEAF+r;
            if(grid_row(p.words+r*COLS,e[r],row,&ch,1)){err=4;goto done;}
        }
    }
    if(decode_leaf(p.words,e,mode,&p.info)||memcmp(p.words,w,sizeof(p.words)))err=8;
done:
    discard(&p,sizeof(p));
    return err;
}

int phase_check(const uint16_t *w,int mode,int8_t *e,unsigned *ledger,
                    const int8_t *menu,Sines *sinus){
    if(!w||!e||!ledger||(mode!=INSIDE&&mode!=SIDE)||phase_sines(menu,sinus))return -1;
    int bad=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:bad)
#endif
    for(int g=0;g<LEAVES;g++)
        bad|=phase_inspect(w+g*BLOCK,e+g*ROWSPERLEAF,g,mode,ledger+3*g,menu,sinus);
    return bad;
}

static inline int phase_tile(uint16_t *w,const int8_t *e,const int8_t *menu,const Sines *sinus,
                        int slot,int mode,int prev,int next,uint8_t *index,unsigned bytes,uint8_t *out){
    if(!fp_ok()||bytes>DATA_BYTES)return 1;
    if(prev<0){
        Payload p;
        if(encode_leaf(w,w,e,mode,&p,NULL))return 2;
        if(mode==SIDE){
            if(bytes!=(p.size+7u)/8u)return 2;
            memcpy(index,p.bytes,bytes);
        }
        discard(&p,sizeof(p));
        prev=0;
    }
    int goal=next<0?0:next;
    if(prev!=goal){
        Chain ch=transition(menu,sinus,slot/PER_SITE,prev,goal);
        for(int r=0;r<ROWSPERLEAF;r++)
            if(grid_row(w+r*COLS,e[r],(slot%PER_SITE)*ROWSPERLEAF+r,&ch,0))return 4;
    }
    if(next<0){
        Payload p;
        if(mode==SIDE){
            p.size=8u*bytes;
            memcpy(p.bytes,index,bytes);
            memset(index,0,bytes);
        }
        if(decode_leaf(w,e,mode,&p))return 8;
        discard(&p,sizeof(p));
    }
    leaf(w,out);
    return 0;
}

/* Private writer for the exclusively owned, immutable, registered menu.
   Any error after a write poisons the entire live state at the caller. */
int phase_change(uint16_t *w,const int8_t *menu,const Sines *sinus,int mode,int prev,int next,
                 const int8_t *e,uint8_t *side,const uint32_t *offset,uint32_t count,
                 uint8_t *leaves,uint8_t *out){
    if(!w||!menu||!sinus||!e||!leaves||!out||!fp_ok()||
       (mode!=SIDE&&mode!=INSIDE)||prev< -1||prev>7||next< -1||next>7||prev==next)return -1;
    if(mode==SIDE){
        if(!side||!offset||offset[0]||offset[LEAVES]!=count)return -2;
        for(int i=0;i<LEAVES;i++)
            if(offset[i+1]<offset[i]||offset[i+1]-offset[i]>DATA_BYTES)return -2;
    }else if(side||offset||count)return -2;
    int bad=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:bad)
#endif
    for(int g=0;g<LEAVES;g++)
        bad|=phase_tile(w+g*BLOCK,e+g*ROWSPERLEAF,menu,sinus,g,mode,prev,next,
                     side?side+offset[g]:NULL,side?offset[g+1]-offset[g]:0,leaves+g*32);
    if(!bad)state_stamp(leaves,e,side,offset,count,out);
    return bad;
}

#ifdef PHASE_TEST
/* Only the test build exports a row mutation surface. Preflight in scratch. */
int phase_test_row(uint16_t *w,int exp,int row,int site,const int8_t *menu,int old,int next){
    uint16_t tmp[COLS];Sines sinus;
    if(!w||row<0||row>=NROW||site<0||site>=NSITES||
       old<0||old>7||next<0||next>7||phase_sines(menu,&sinus))return -1;
    Chain c=transition(menu,&sinus,site,old,next);
    memcpy(tmp,w,sizeof(tmp));
    if(grid_row(tmp,exp,row,&c,1))return 1;
    memcpy(w,tmp,sizeof(tmp));
    return 0;
}
#endif
