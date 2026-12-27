/* Suby diagnostic. gcc -O3 -std=c11 -Wall -Wextra -Werror -pedantic
   context e|d 0|1|16|22 rawLength trace snapshot|- <input >output
   A0 reads the frozen state, A1 can export it. No class labels are inputs. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"invalid: %s\n",#x); exit(2); } } while (0)
#define TOP (UINT64_C(1)<<48)
#define MASK ((TOP<<8)-1)
#define SLOTS (1u<<22)
typedef uint16_t Count[2];
static Count counts[256+65536+4*SLOTS];
static int32_t weights[3][8][8], stretch[4096];
static uint8_t prev[6];
static unsigned mode;
static int decoding;
static uint64_t width=MASK, low, code;
static unsigned cache, pending;

static int get(void) {
    int x=getchar();
    CHECK(x!=EOF);
    return x;
}
static void put(unsigned x) { CHECK(putchar(x&255)!=EOF); }
static void shift(void) {
    unsigned carry=(unsigned)(low>>56);
    CHECK(carry<=1);
    if (low<255*TOP || carry) {
        put(cache+carry);
        while (pending) { put(255+carry); --pending; }
        cache=(unsigned)(low>>48)&255;
    } else ++pending;
    low=(low&(TOP-1))<<8;
}
static unsigned event(unsigned p, unsigned y) {
    uint64_t unit=width>>12;
    unsigned cut=4096-p;
    if (decoding) {
        CHECK(code<unit*4096);
        y=code>=unit*cut;
        if (y) code-=unit*cut;
    } else if (y) low+=unit*cut;
    width=unit*(y?p:cut);
    while (width<TOP) {
        width<<=8;
        if (decoding) code=(code<<8)|(unsigned)get();
        else shift();
    }
    return y;
}
static int clip(int64_t x, int a, int b) { return x<a?a:x>b?b:(int)x; }
static int floor_div(int64_t x, int n) {
    return (int)(x>=0 ? x/n : -1-((-1-x)/n));
}
static int squash(int d) {
    static const int t[]={1,2,3,6,10,16,27,45,73,120,194,310,488,747,1101,1546,
        2047,2549,2994,3348,3607,3785,3901,3975,4022,4050,4068,4079,4085,4089,4092,4093,4094};
    if (d < -2047) return 0;
    if (d > 2047) return 4095;
    unsigned u=(unsigned)(d+2048), i=u>>7, w=u&127;
    return (t[i]*(128-w)+t[i+1]*w+64)>>7;
}
static uint32_t fnv(uint32_t h, unsigned b) { return (h^b)*UINT32_C(16777619); }
static uint32_t history(unsigned k, int tagged) {
    uint32_t h=UINT32_C(2166136261);
    if (tagged) h=fnv(h,k);
    for (unsigned j=6-k;j<6;j++) h=fnv(h,prev[j]);
    return h;
}

/* CACHE BEGIN */
static uint8_t *ring;
static uint32_t *last, window, cand, length, expected;
static uint16_t q[16][2];
static void match_start(unsigned pos) {
    if (pos<6) return;
    unsigned slot=history(6,0)>>12, old=last[slot];
    if (!length && old>=6 && old<pos && pos-old<=window-6) {
        unsigned j=0;
        while (j<6 && ring[(old-6+j)&(window-1)]==prev[j]) ++j;
        if (j==6) { length=6; cand=old; }
    }
    last[slot]=pos;
    if (length) expected=ring[cand&(window-1)];
}
static void match_end(unsigned pos, unsigned byte) {
    if (length && byte==expected) {
        if (length<65535) ++length;
        ++cand;
    } else length=0;
    ring[pos&(window-1)]=(uint8_t)byte;
}
static void match_init(void) {
    window=1u<<mode;
    ring=calloc(window,1);
    last=calloc(1u<<20,sizeof *last);
    CHECK(ring && last);
    for (int i=0;i<16;i++) q[i][0]=q[i][1]=2048;
}
/* CACHE END */

static void initialize(void) {
    int j=0;
    for (int d=-2047;d<=2047;d++)
        while (j<=squash(d)) stretch[j++]=d;
    while (j<=4095) stretch[j++]=2047;
    int n=mode>1?8:7;
    for (int b=0;b<(mode>1?3:1);b++)
        for (int i=0;i<8;i++)
            for (int k=0;k<n;k++) weights[b][i][k]=65536/n;
    if (mode>1) match_init();
}
static unsigned process(unsigned raw, FILE *trace) {
    uint32_t hash[]={history(2,1),history(3,1),history(4,1),history(6,1)};
    unsigned c=1, agree=length!=0, bucket=length>=16?2:length!=0;
    unsigned char rec[16];
    for (int i=0;i<8;i++) {
        Count *ctx[6]={&counts[c], &counts[256+256*prev[5]+c]};
        for (unsigned k=0;k<4;k++) {
            unsigned slot=(hash[k]+c*UINT32_C(0x9e3779b1))>>10;
            ctx[k+2]=&counts[256+65536+k*SLOTS+slot];
        }
        int x[8]={0};
        int32_t *w=weights[bucket][i];
        for (int k=0;k<6;k++) {
            const uint16_t *a=*ctx[k];
            int p=4096*(2*a[1]+1)/(2*(a[0]+a[1])+2);
            x[k]=stretch[clip(p,1,4095)];
        }
        unsigned e=(expected>>(7-i))&1;
        uint16_t *conf=&q[length<15?length:15][e];
        if (agree) x[6]=(e?1:-1)*stretch[clip(*conf,1,4095)];
        int n=mode>1?8:7;
        x[n-1]=256;
        int64_t sum=0;
        for (int k=0;k<n;k++) sum+=(int64_t)x[k]*w[k];
        int p=clip(squash(clip(floor_div(sum,65536),-2047,2047)),1,4095);
        int y=(int)event((unsigned)p,(raw>>(7-i))&1);
        unsigned score=(y?p:4096-p)|(length?32768:0);
        rec[i*2]=(uint8_t)score;
        rec[i*2+1]=(uint8_t)(score>>8);
        if (mode) {
            for (int k=0;k<6;k++) {
                uint16_t *a=*ctx[k];
                a[y]++;
                if (a[0]+a[1]>1023) { a[0]>>=1; a[1]>>=1; }
            }
            int err=(4096*y-p)*7;
            for (int k=0;k<n;k++)
                w[k]=clip((int64_t)w[k]+floor_div((int64_t)x[k]*err+32768,65536),
                          -4194304,4194304);
            if (agree) {
                agree=((unsigned)y==e);
                *conf=(uint16_t)(*conf+floor_div(4096*(int)agree-*conf,32));
            }
        }
        c=2*c+(unsigned)y;
    }
    CHECK(fwrite(rec,1,sizeof rec,trace)==sizeof rec);
    return c-256;
}

/* Canonical LE snapshot on the specified x86-64 host. No uninitialized fields. */
static void snapshot(const char *path, int save) {
    uint16_t one=1;
    CHECK(*(uint8_t *)&one==1);
    FILE *fp=fopen(path,save?"wb":"rb");
    CHECK(fp);
    if (save) CHECK(fwrite(counts,sizeof counts,1,fp)==1);
    else CHECK(fread(counts,sizeof counts,1,fp)==1);
    for (int i=0;i<8;i++) {
        int32_t *w=weights[0][i];
        if (save) CHECK(fwrite(w,4,7,fp)==7);
        else CHECK(fread(w,4,7,fp)==7);
    }
    if (!save) CHECK(fgetc(fp)==EOF && !ferror(fp));
    CHECK(!fclose(fp));
}
static uint32_t state_hash(uint32_t h,const void *data,size_t n) {
    const uint8_t *p=data;
    for (size_t i=0;i<n;i++) h=fnv(h,p[i]);
    return h;
}
int main(int argc,char **argv) {
    CHECK(argc==6 && (!strcmp(argv[1],"d") || !strcmp(argv[1],"e")));
    decoding=argv[1][0]=='d';
    mode=(unsigned)strtoul(argv[2],NULL,10);
    CHECK(mode==0 || mode==1 || mode==16 || mode==22);
    unsigned long size=strtoul(argv[3],NULL,10);
    CHECK(size<=3000000);
    initialize();
    if (!mode) snapshot(argv[5],0);
    FILE *trace=fopen(argv[4],"wb");
    CHECK(trace);
    unsigned char header[128]={'E','9','R',1,(unsigned char)mode};
    for (int i=0;i<4;i++) header[5+i]=(uint8_t)(size>>(8*i));
    for (int i=0;i<128;i++) {
        if (decoding) CHECK(get()==header[i]);
        else put(header[i]);
    }
    if (decoding) {
        CHECK(get()==0);
        for (int i=0;i<7;i++) code=(code<<8)|(unsigned)get();
    }
    for (unsigned pos=0;pos<size;pos++) {
        if (mode>1) match_start(pos);
        unsigned byte=process(decoding?0:(unsigned)get(),trace);
        if (decoding) put(byte);
        if (mode>1) match_end(pos,byte);
        memmove(prev,prev+1,5);
        prev[5]=(uint8_t)byte;
    }
    if (decoding) CHECK(code==0);
    else for (int i=0;i<8;i++) shift();
    CHECK(getchar()==EOF && !ferror(stdin) && !fflush(stdout) && !ferror(stdout));
    CHECK(!fclose(trace));
    if (mode==1 && strcmp(argv[5],"-")) snapshot(argv[5],1);
    uint32_t h=state_hash(2166136261u,counts,sizeof counts);
    h=state_hash(h,weights,sizeof weights);
    h=state_hash(h,prev,sizeof prev);
    if (mode>1) {
        h=state_hash(h,ring,window);
        h=state_hash(h,last,(1u<<20)*sizeof *last);
        h=state_hash(h,q,sizeof q);
        h=state_hash(h,&length,sizeof length);
        h=state_hash(h,&cand,sizeof cand);
    }
    fprintf(stderr,"%08x\n",h);
    free(ring);
    free(last);
    return 0;
}
