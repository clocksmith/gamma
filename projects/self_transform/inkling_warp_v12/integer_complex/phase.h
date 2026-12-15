/* Packed GS12. Each 16-position group visits just three parameter bands
 * (6, 5, 5). No dense row or coefficient tables. The installed coordinates
 * are always signed 16-bit. One orbit spans two GQA triplets. */
#ifndef PHASE_GRID_H
#define PHASE_GRID_H

#define PACKSIZE 4092
#define STRIDE 1348
#define STEPS 3
#define PLANES 192
#define CADENCE (1<<14)
#define CLOSED 7
#define PROOF_SIZE 4

static const int32_t cycle_grid[1024]={
#include "../lifts/cycle.inc"
};

typedef struct { int16_t s[STEPS][NSITES][PLANES]; } Sines;
typedef struct {
    const int8_t *meta;
    const int16_t *s;
    int sign;
} Stage;
typedef struct {Stage order[6];int length;} Chain;

static inline const int8_t *entry_grid(const int8_t *menu,int slot,int site){
    return menu+PACKSIZE*slot+16+site*STRIDE;
}

static inline int coef_grid(int t){
    int64_t scale=(int64_t)CADENCE*CADENCE;
    int64_t denom=scale+t*t;
    int64_t num=2*scale*(t<0?-t:t);
    return (t<0?-1:1)*(int)((num+denom/2)/denom);
}

/* Packet provenance and SHA-256 verification are the owner's responsibility.
 * These shape checks also cover all branches that can affect bounds. */
int phase_sines(const int8_t *menu,Sines *sinus){
    const int sites[]={11,17,23};
    if(!menu||!sinus)return 1;
    for(int i=0;i<STEPS;i++){
        const int8_t *p=menu+PACKSIZE*i;
        if(memcmp(p,"GS12",4)||p[4]!=1||p[5]!=3||
           (uint8_t)p[6]+256*(uint8_t)p[7]!=PACKSIZE)return 1;
        for(int j=0;j<NSITES;j++){
            p=entry_grid(menu,i,j);
            if(p[0]!=sites[j]||p[1]<0||p[1]>1||(p[2]!=3&&p[2]!=4)||p[3]!=2)return 1;
            for(int r=0;r<96;r++)if(p[4+288+r]<0)return 1;
            for(int k=0;k<PLANES;k++){
                const int8_t *f=p+388+5*k;
                sinus->s[i][j][k]=p[2]==4?16*f[1]:coef_grid(16*f[0]);
            }
        }
    }
    return 0;
}

/* Remove only the suffix after the longest common initial subsequence.
 * Sets are installed in canonical order. Oldest removal from ABC costs five. */
static inline Chain transition(const int8_t *menu,const Sines *sinus,int site,int old,int next){
    Chain c={0};
    int first=0;
    while(first<STEPS&&((old^next)&(1<<first))==0)first++;
    for(int i=STEPS-1;i>=first;i--)if(old&(1<<i))
        c.order[c.length++]=(Stage){entry_grid(menu,i,site),sinus->s[i][site],-1};
    for(int i=first;i<STEPS;i++)if(next&(1<<i))
        c.order[c.length++]=(Stage){entry_grid(menu,i,site),sinus->s[i][site],1};
    return c;
}

/* A positive b means 2^b fine steps per integer step. Everything entering
 * a displacement is signed 16 bit and b lies in 0..15. The argument plus
 * 512 is within signed 32-bit limits even at the largest allowed b. */
#if defined(__AVX512F__) && !defined(PHASE_SCALAR)
#define LANES 16
typedef __m512i Word;
static inline Word fillg(int x){return _mm512_set1_epi32(x);}
static inline Word addg(Word x,Word y){return _mm512_add_epi32(x,y);}
static inline Word subg(Word x,Word y){return _mm512_sub_epi32(x,y);}
static inline Word mulg(Word x,Word y){return _mm512_mullo_epi32(x,y);}
static inline Word readg(const uint16_t *w){
    return _mm512_cvtepi16_epi32(_mm256_loadu_si256((const __m256i*)w));
}
static inline void saveg(uint16_t *w,Word x){
    _mm256_storeu_si256((__m256i*)w,_mm512_cvtepi32_epi16(x));
}
static inline Word bands(int x,int y,int z){
    return _mm512_mask_set1_epi32(_mm512_mask_set1_epi32(fillg(x),0x07c0,y),0xf800,z);
}
static inline Word lookup5(const int8_t *v){return bands(v[0],v[5],v[10]);}
static inline Word lookup1(const int16_t *v){return bands(v[0],v[1],v[2]);}
static inline Word rstep(Word x,int n){
    if(n==0)return x;
    x=addg(x,addg(fillg(1<<(n-1)),_mm512_srai_epi32(x,31)));
    return _mm512_srav_epi32(x,fillg(n));
}
static inline Word periodicg(Word x,int b){
    Word i=addg(_mm512_sllv_epi32(x,fillg(b)),fillg(512));
    i=_mm512_and_si512(_mm512_srli_epi32(i,10),fillg(1023));
    return _mm512_i32gather_epi32(i,cycle_grid,4);
}
static inline int outsideg(Word x){
    return _mm512_cmpgt_epu32_mask(addg(x,fillg(32768)),fillg(65535))!=0;
}
#else
#define LANES 1
typedef int32_t Word;
static inline Word fillg(int x){return x;}
static inline Word addg(Word x,Word y){return x+y;}
static inline Word subg(Word x,Word y){return x-y;}
static inline Word mulg(Word x,Word y){return x*y;}
static inline Word readg(const uint16_t *w){return signext(*w);}
static inline void saveg(uint16_t *w,Word x){*w=(uint16_t)x;}
static inline Word lookup5(const int8_t *v){return *v;}
static inline Word lookup1(const int16_t *v){return *v;}
static inline Word rstep(Word x,int n){
    if(!n)return x;
    int h=1<<(n-1);
    return x<0?-((-x+h)>>n):((x+h)>>n);
}
static inline Word periodicg(Word x,int b){
    uint32_t tag=(uint32_t)(x*(1<<b)+512);
    return cycle_grid[(tag>>10)&1023u];
}
static inline int outsideg(Word x){return x< -32768||x>32767;}
#endif

static inline int compose_pair(Word *xp,Word *yp,const Stage *t,int band,int row,int b,int proof){
    Word x=*xp,y=*yp;
    const int8_t *f=t->meta+388+5*band;
    Word a=mulg(lookup5(f),fillg(16));
    Word s=lookup1(t->s+band);
    int real=t->meta[2]==4;
    Word c=real?mulg(lookup5(f+2),fillg(16)):a;
    Word dx=rstep(mulg(fillg(row),lookup5(f+3)),b);
    Word dy=rstep(mulg(fillg(row),lookup5(f+4)),b);
    /* Each step's inverse uses the same rounded displacement from its
       unaltered partner. A sign replacement inside the lookup is incorrect. */
#define SAFE_GRID(z) do{if(proof&&outsideg(z))return 1;}while(0)
    if(t->sign>0){
        x=subg(x,rstep(mulg(a,y),14));SAFE_GRID(x);
        y=addg(y,rstep(mulg(s,x),14));SAFE_GRID(y);
        x=subg(x,rstep(mulg(c,y),14));SAFE_GRID(x);
        if(!real){
            x=addg(x,rstep(mulg(lookup5(f+1),periodicg(y,b)),b+6));SAFE_GRID(x);
            y=addg(y,rstep(mulg(lookup5(f+2),periodicg(x,b)),b+6));SAFE_GRID(y);
        }
        x=addg(x,dx);SAFE_GRID(x);
        y=addg(y,dy);SAFE_GRID(y);
    }else{
        y=subg(y,dy);SAFE_GRID(y);
        x=subg(x,dx);SAFE_GRID(x);
        if(!real){
            y=subg(y,rstep(mulg(lookup5(f+2),periodicg(x,b)),b+6));SAFE_GRID(y);
            x=subg(x,rstep(mulg(lookup5(f+1),periodicg(y,b)),b+6));SAFE_GRID(x);
        }
        x=addg(x,rstep(mulg(c,y),14));SAFE_GRID(x);
        y=subg(y,rstep(mulg(s,x),14));SAFE_GRID(y);
        x=addg(x,rstep(mulg(a,y),14));SAFE_GRID(x);
    }
#undef SAFE_GRID
    *xp=x;*yp=y;
    return 0;
}

static inline int grid_row(uint16_t *w,int exp,int r,const Chain *ch,int proof){
    int b=23+exp;
    if(b<0||b>15)return 1;
    int rows[6];
    for(int k=0;k<ch->length;k++){
        const int8_t *m=ch->order[k].meta+4;
        rows[k]=(1-2*(((uint8_t)m[r>>3]>>(r&7))&1))*m[288+r/24]*4;
    }
    for(int g=0;g<8;g+=2)for(int d=0;d<128;d+=LANES){
        uint16_t *line=w+384*g+d;
        Word x0=readg(line),y0=readg(line+128);
        Word x1=readg(line+384),y1=readg(line+512);
        int j=g*24+3*d/16;
        for(int k=0;k<ch->length;k++){
            const Stage *step=ch->order+k;
            Word *a=step->meta[1]?&y1:&y0,*b2=step->meta[1]?&y0:&y1;
            if(compose_pair(&x0,a,step,j,rows[k],b,proof)||
               compose_pair(&x1,b2,step,j+24,rows[k],b,proof))return 1;
        }
        saveg(line,x0);saveg(line+128,y0);
        saveg(line+384,x1);saveg(line+512,y1);
    }
    return 0;
}

#endif
