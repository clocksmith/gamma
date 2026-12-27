/* X: E3 byte mixer with decoded suffix features . e|d trace <input >output */
#define REVERSE 1
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"invalid: %s\n",#x); exit(2); } } while (0)
#define TOP (UINT64_C(1)<<48)
#define MASK ((TOP<<8)-1)
#define SLOTS (1u<<22)
typedef uint16_t Count[2];
static Count counts[256+65536+7*SLOTS];
static int32_t weights[3][8][11], stretch[4096];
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

#define V 8192
#define NONE 65535
typedef unsigned char Byte;
typedef struct { Byte n, s[16]; } Word;
typedef struct { unsigned next, child, id, ch; } Link;
typedef struct { Word w[V]; Link trie[16*V+1]; unsigned used, n; } Dict;
static Dict B,S;
static unsigned bits, cls[V], region[4], left;
static Byte hdr[128];
static unsigned le(int i) {
    unsigned x=0;
    for (int j=3;j>=0;j--) x=256*x+hdr[i+j];
    return x;
}
static unsigned read_header(void) {
    for (int i=0;i<128;i++) {
        hdr[i]=(Byte)get();
        if (!decoding) put(hdr[i]);
        if (i>=36) CHECK(!hdr[i]);
    }
    for (int i=0;i<4;i++) {
        region[i]=le(20+4*i);
        CHECK(region[i]<=300000);
    }
    CHECK(le(8)<=3000000 && le(16)<=le(8));
    bits=hdr[6];
    CHECK(!bits || (bits>=4 && bits<=6));
    return le(8);
}
static unsigned asset(void) {
    CHECK(left);
    --left;
    unsigned x=(unsigned)get();
    if (!decoding) put(x);
    return x;
}
static unsigned pair(void) {
    unsigned x=asset();
    return x+256*asset();
}
static void dictionary(Dict *d,unsigned bytes,int literal) {
    CHECK(!left);
    left=bytes;
    d->n=bytes?pair():256;
    CHECK(d->n>=256 && d->n<=V);
    d->used=256;
    for (unsigned i=0;i<d->n;i++) {
        Word *w=d->w+i;
        if (i<256) {
            w->n=1;
            w->s[0]=(Byte)i;
            d->trie[i+1].id=i;
            continue;
        }
        if (literal) {
            w->n=(Byte)asset();
            CHECK(w->n>=2 && w->n<=16);
            for (int j=0;j<w->n;j++) w->s[j]=(Byte)asset();
        } else {
            unsigned x=pair(),y=pair();
            CHECK(x<i && y<i);
            Word *a=d->w+x,*b=d->w+y;
            w->n=a->n+b->n;
            CHECK(w->n<=16);
            memcpy(w->s,a->s,a->n);
            memcpy(w->s+a->n,b->s,b->n);
        }
        unsigned p=1+w->s[REVERSE?w->n-1:0];
        for (int j=1;j<w->n;j++) {
            unsigned ch=w->s[REVERSE?w->n-j-1:j];
            unsigned k=d->trie[p].child;
            while (k && d->trie[k].ch!=ch) k=d->trie[k].next;
            if (!k) {
                k=++d->used;
                CHECK(k<=16*V);
                d->trie[k]=(Link){d->trie[p].child,0,NONE,ch};
                d->trie[p].child=k;
            }
            p=k;
        }
        CHECK(d->trie[p].id==NONE);
        d->trie[p].id=i;
    }
    CHECK(!left);
}
static void clusters(void) {
    CHECK(bits && region[3]*8==B.n*bits);
    left=region[3];
    unsigned buf=0,n=0;
    for (unsigned i=0;i<B.n;i++) {
        if (n<bits) { buf|=asset()<<n; n+=8; }
        cls[i]=buf&((1u<<bits)-1);
        buf>>=bits;
        n-=bits;
    }
    CHECK(!left && !n);
}
static uint32_t feed16(uint32_t h,unsigned x) {
    return fnv(fnv(h,x&255),(x>>8)&255);
}
static uint32_t state=2166136261u;
static void add16(unsigned x) { state=feed16(state,x); }
static void add32(uint32_t x) { add16(x); add16(x>>16); }
static void finish(FILE *trace) {
    if (decoding) CHECK(code==0);
    else for (int i=0;i<8;i++) shift();
    CHECK(getchar()==EOF && !ferror(stdin) && !fflush(stdout) && !ferror(stdout));
    CHECK(!fclose(trace));
}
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


static unsigned mask, inputs;
static unsigned suffix(Dict *d,unsigned *end) {
    if (!*end) return NONE;
    unsigned p=1+ring[(*end-1)&(window-1)], best=p-1;
    for (unsigned j=2;j<=16 && j<=*end;j++) {
        unsigned ch=ring[(*end-j)&(window-1)];
        p=d->trie[p].child;
        while (p && d->trie[p].ch!=ch) p=d->trie[p].next;
        if (!p) break;
        if (d->trie[p].id!=NONE) best=d->trie[p].id;
    }
    *end-=d->w[best].n;
    return best;
}
static unsigned group(unsigned t) { return t==NONE?1u<<bits:cls[t]; }
static uint32_t feature(unsigned tag,unsigned a,unsigned b) {
    return feed16(feed16(fnv(2166136261u,tag),a),b);
}
static void initialize(void) {
    int j=0;
    for (int d=-2047;d<=2047;d++)
        while (j<=squash(d)) stretch[j++]=d;
    while (j<=4095) stretch[j++]=2047;
    int n=(int)inputs+2;
    for (int b=0;b<(3);b++)
        for (int i=0;i<8;i++)
            for (int k=0;k<n;k++) weights[b][i][k]=65536/n;
    match_init();
}
static unsigned process(unsigned pos,unsigned raw, FILE *trace) {
    uint32_t hash[7]={history(2,1),history(3,1),history(4,1),history(6,1)};
    unsigned end=pos,m=4;
    if (mask&3) {
        unsigned t1=suffix(&B,&end),t2=suffix(&B,&end);
        if (mask&1) hash[m++]=feature(16,t1,t2);
        if (mask&2) hash[m++]=feed16(feature(17,group(t1),group(t2)),group(suffix(&B,&end)));
    }
    if (mask&4) {
        end=pos;
        unsigned s1=suffix(&S,&end);
        hash[m++]=feature(18,s1,suffix(&S,&end));
    }
    unsigned c=1, agree=length!=0, bucket=length>=16?2:length!=0;
    unsigned char rec[16];
    for (int i=0;i<8;i++) {
        Count *ctx[9]={&counts[c], &counts[256+256*prev[5]+c]};
        for (unsigned k=0;k<m;k++) {
            unsigned slot=(hash[k]+c*UINT32_C(0x9e3779b1))>>10;
            ctx[k+2]=&counts[256+65536+k*SLOTS+slot];
        }
        int x[11]={0};
        int32_t *w=weights[bucket][i];
        for (unsigned k=0;k<inputs;k++) {
            const uint16_t *a=*ctx[k];
            int p=4096*(2*a[1]+1)/(2*(a[0]+a[1])+2);
            x[k]=stretch[clip(p,1,4095)];
        }
        unsigned e=(expected>>(7-i))&1;
        uint16_t *conf=&q[length<15?length:15][e];
        if (agree) x[inputs]=(e?1:-1)*stretch[clip(*conf,1,4095)];
        int n=(int)inputs+2;
        x[n-1]=256;
        int64_t sum=0;
        for (int k=0;k<n;k++) sum+=(int64_t)x[k]*w[k];
        int p=clip(squash(clip(floor_div(sum,65536),-2047,2047)),1,4095);
        int y=(int)event((unsigned)p,(raw>>(7-i))&1);
        unsigned score=(y?p:4096-p)|(length?32768:0);
        rec[i*2]=(uint8_t)score;
        rec[i*2+1]=(uint8_t)(score>>8);
        {
            for (unsigned k=0;k<inputs;k++) {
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


int main(int argc,char **argv) {
    CHECK(argc==3 && (!strcmp(argv[1],"d") || !strcmp(argv[1],"e")));
    decoding=argv[1][0]=='d';
    unsigned size=read_header();
    CHECK(!memcmp(hdr,"E9R\1",4) && hdr[5]==0 && hdr[7]==22 && le(12)==size);
    mode=22;
    mask=hdr[4]&7;
    CHECK(hdr[4]<16 && mask && mask!=6 && !region[2]);
    CHECK(!!(mask&3)==!!region[0] && !!(mask&4)==!!region[1]);
    CHECK(!!(mask&2)==!!region[3] && !!bits==!!region[3]);
    if (mask&3) dictionary(&B,region[0],hdr[4]&8);
    if (mask&4) dictionary(&S,region[1],0);
    if (mask&2) clusters();
    inputs=6+(mask&1)+((mask>>1)&1)+((mask>>2)&1);
    initialize();
    FILE *trace=fopen(argv[2],"wb");
    CHECK(trace);
    if (decoding) {
        CHECK(get()==0);
        for (int i=0;i<7;i++) code=(code<<8)|(unsigned)get();
    }
    for (unsigned pos=0;pos<size;pos++) {
        match_start(pos);
        unsigned byte=process(pos,decoding?0:(unsigned)get(),trace);
        if (decoding) put(byte);
        match_end(pos,byte);
        memmove(prev,prev+1,5);
        prev[5]=(Byte)byte;
    }
    finish(trace);
    for (unsigned i=0;i<sizeof counts/sizeof *counts;i++)
        for (int j=0;j<2;j++) add16(counts[i][j]);
    for (int b=0;b<3;b++) for (int d=0;d<8;d++)
        for (int j=0;j<11;j++) add32(weights[b][d][j]);
    for (int j=0;j<6;j++) state=fnv(state,prev[j]);
    for (unsigned j=0;j<window;j++) state=fnv(state,ring[j]);
    for (unsigned j=0;j<(1u<<20);j++) add32(last[j]);
    for (int j=0;j<16;j++) { add16(q[j][0]); add16(q[j][1]); }
    add32(length); add32(cand); add32(expected); add32(size); add32(mask);
    add32((uint32_t)width); add32((uint32_t)(width>>32));
    fprintf(stderr,"%08x %u 0\n",state,8*size);
    free(ring);
    free(last);
    return 0;
}
