/* Synthetic fixtures. The production mover does not link this harness. */
#include "fold.c"
#include <stdio.h>
#include <assert.h>
static float f[4*NSITES*PER];
static uint16_t w[BLOCK],before[BLOCK];
static uint8_t tag[NROW*NSITES],rooted[128];
static int32_t limits[2];
static unsigned totals[3];

static void clear_all(uint16_t word){
    memset(f,0,sizeof(f));
    for(unsigned j=0;j<BLOCK;j++)w[j]=word;
    memcpy(before,w,sizeof(w));
}

static int attempt(void){
    int code=register_block(w,f,0,tag,totals,limits);
    assert(!memcmp(before,w,sizeof(w)));
    return code;
}

int main(void){
    for(unsigned x=0;x<65536;x++){
        unsigned y=x&32767;
        int q=y>=16384?(int)y-32768:(int)y;
        assert(signed15((uint16_t)x)==q);
        assert((signext((uint16_t)x)==q)==(q>=0?x<32768:x>=32768));
    }
    for(int d=-1;d<=1;d+=2){
        for(unsigned k=0;k<COLS;k++)f[k]=(float)d;
        f[COLS*FRANK]=power2(-16);
        for(int b=0;b<=1;b++){
            for(int r=0;r<64;r++){
                for(int k=0;k<SPAN;k++){
                    int q=-16384+r*SPAN+k;
                    if(q+d < -16384||q+d>16383)q=0;
                    w[k]=(uint16_t)((q&32767)|(b<<15));
                }
                memcpy(before,w,sizeof(w));
                add(w,f,0,(uint8_t)(-16-EMIN),0,1);
                for(int i=0;i<SPAN;i++)
                    assert(signed15(w[i])==signed15(before[i])+d && (w[i]>>15)==b);
                add(w,f,0,(uint8_t)(-16-EMIN),1,0);
                assert(!memcmp(w,before,sizeof(w)));
            }
        }
    }
    /* No safe run in any row, and a tiny word needing an ordinal. */
    clear_all(0x3f40u);
    w[0]=before[0]=1;
    assert(attempt()==16);
    /* All entries ambiguous except row peaks. Fields exceed payload. */
    clear_all(0);
    for(int k=0;k<BLOCK;k+=COLS)w[k]=before[k]=0x3e00;
    assert(attempt()==2);
    clear_all(0x3f40u);
    f[0]=0.5f;
    f[COLS*FRANK]=1.0f;
    assert(attempt()==8);
    clear_all(0x3f40u);
    w[0]=before[0]=0x7f81u;
    assert(attempt()==1);
    clear_all(0x3e80u);
    for(unsigned r=0;r<ROWSPERLEAF;r++)w[r*COLS+2048]=before[r*COLS+2048]=0x3f40;
    w[1]=before[1]=0x8000;
    w[2]=before[2]=0;
    w[3]=before[3]=0x8001;
    assert(!attempt() && totals[2]==1);
    tag[0]=224; /* 7, invalid */
    assert(dense_move(w,f,-1,0,tag,NULL,rooted)==-2);
    tag[0]=31;
    assert(dense_move(w,f,-1,0,tag,NULL,rooted)==-2);
    assert(!memcmp(w,before,sizeof(w)));
    puts("signed width, both mark values, crossings, signed zero, invalid tags, capacity and overflow passed");
    return 0;
}
