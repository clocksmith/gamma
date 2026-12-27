/* TC: adaptive token paths . e|d trace <input >output */
#define REVERSE 0
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"invalid: %s\n",#x); exit(2); } } while (0)
#define TOP (UINT64_C(1)<<48)
#define MASK ((TOP<<8)-1)
#define SLOTS (1u<<22)
typedef uint16_t Count[2];
static Count counts[9*SLOTS];
static int32_t weights[3][16][11], stretch[4096];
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

static unsigned longest(Dict *d,unsigned limit,const Byte *s,unsigned n) {
    unsigned p=1+s[0], best=p-1;
    for (unsigned j=1;j<n && j<16;j++) {
        p=d->trie[p].child;
        while (p && d->trie[p].ch!=s[j]) p=d->trie[p].next;
        if (!p) break;
        if (d->trie[p].id<limit) best=d->trie[p].id;
    }
    return best;
}
static int letters(Byte c) { return (c>='a' && c<='z') || (c>='A' && c<='Z'); }
static int digits(Byte c) { return c>='0' && c<='9'; }
static unsigned unit(const Byte *s,unsigned n) {
    if (*s=='&' && n>2) {
        unsigned numeric=s[1]=='#', start=1+numeric, j=start;
        while (j<n && (numeric?digits(s[j]):letters(s[j]))) ++j;
        if (j<n && s[j]==';' && j-start>=(numeric?1u:2u) && j-start<=(numeric?6u:8u))
            return j+1;
    }
    unsigned j=*s==' ';
    if (j<n && letters(s[j])) { while (j<n && letters(s[j])) ++j; return j; }
    if (j<n && s[j]>=128) { while (j<n && s[j]>=128) ++j; return j; }
    if (digits(*s)) { while (j<n && digits(s[j])) ++j; return j; }
    return 1;
}

typedef struct Node Node;
struct Node { Node *child; unsigned m,key,u; };
static Node root;
static uint16_t path[V][18], depth[V], stack[18];
static unsigned branches, nodes;
static Node *append(Node *p,unsigned key) {
    CHECK(p->m<V && ++nodes<=18*V);
    if (!(p->m&(p->m-1))) {
        p->child=realloc(p->child,(p->m?2*p->m:1)*sizeof(Node));
        CHECK(p->child);
    }
    Node *q=&p->child[p->m++];
    *q=(Node){NULL,0,key,0};
    return q;
}
static int compare(const void *x,const void *y) {
    return (int)((const Node *)x)->key-(int)((const Node *)y)->key;
}
static void explicit_tree(Node *p,unsigned d) {
    unsigned m=asset();
    CHECK(m && m<=(1u<<bits) && d<17);
    for (unsigned i=0;i<m;i++) {
        unsigned t=pair();
        CHECK(t<B.n || t==NONE);
        append(p,t);
    }
    for (unsigned i=0;i<m;i++)
        if (p->child[i].key==NONE) explicit_tree(&p->child[i],d+1);
}
static void number(Node *p,unsigned d) {
    CHECK(d<=17);
    if (!p->m) {
        if (hdr[5]==1 || hdr[5]==2) p->key-=V;
        unsigned t=p->key;
        CHECK(d && t<B.n && !depth[t]);
        depth[t]=(uint16_t)d;
        memcpy(path[t],stack,d*sizeof *stack);
        return;
    }
    if (p->m>1) p->u=branches++;
    if (hdr[5]==1 || hdr[5]==2) qsort(p->child,p->m,sizeof(Node),compare);
    for (unsigned i=0;i<p->m;i++) {
        stack[d]=(uint16_t)i;
        number(&p->child[i],d+1);
    }
}
static void tree(void) {
    unsigned type=hdr[5], limit=0;
    CHECK(type<=4 && !!region[1]==(type==1 || type==2));
    CHECK(!!bits==(type>=3) && !!region[2]==(type==3) && !!region[3]==(type==4));
    Dict *small=type==1?&B:&S;
    if (!type) {
        for (unsigned t=0;t<B.n;t++) append(&root,t);
    } else if (type<=2) {
        if (type==1) {
            CHECK(region[1]==2);
            left=2;
            limit=pair();
            CHECK(limit>=256 && limit<=B.n);
        } else {
            dictionary(&S,region[1],0);
            limit=S.n;
        }
        for (unsigned t=0;t<B.n;t++) {
            Word *w=B.w+t;
            Node *p=&root;
            for (unsigned i=0;i<w->n;) {
                unsigned k=longest(small,limit,w->s+i,w->n-i), j=0;
                while (j<p->m && p->child[j].key!=k) ++j;
                p=j==p->m?append(p,k):&p->child[j];
                i+=small->w[k].n;
            }
            append(p,t+V); /* END sorts last. */
        }
    } else if (type==3) {
        left=region[2];
        explicit_tree(&root,0);
        CHECK(!left);
    } else {
        clusters();
        for (unsigned c=0;c<(1u<<bits);c++) {
            Node *p=NULL;
            for (unsigned t=0;t<B.n;t++) if (cls[t]==c) {
                if (!p) p=append(&root,c);
                append(p,t);
            }
        }
    }
    number(&root,0);
    CHECK(branches<B.n);
    for (unsigned t=0;t<B.n;t++) {
        Node *p=&root;
        unsigned pos=0;
        for (unsigned j=0;j<depth[t];j++) {
            CHECK(path[t][j]<p->m);
            p=&p->child[path[t][j]];
            if (limit && p->m) {
                Word *w=small->w+p->key;
                CHECK(pos+w->n<=B.w[t].n && !memcmp(B.w[t].s+pos,w->s,w->n));
                pos+=w->n;
            }
        }
        CHECK(!p->m && p->key==t && (!limit || pos==B.w[t].n));
    }
}

#define WINDOW (1u<<21)
static uint16_t ring[WINDOW], ids[3]={NONE,NONE,NONE}, q[16][2];
static uint32_t last[1u<<20], hashes[9];
static unsigned cand,length,expected,coded,implicit;
static void start(unsigned pos) {
    static const unsigned raw[]={1,2,3,4,6};
    for (unsigned i=0;i<9;i++) {
        uint32_t h=fnv(2166136261u,i);
        if (i<=3) for (unsigned j=3-i;j<3;j++) h=feed16(h,ids[j]);
        else for (unsigned j=6-raw[i-4];j<6;j++) h=fnv(h,prev[j]);
        hashes[i]=h;
    }
    if (mode==1 || pos<3) return;
    uint32_t h=2166136261u;
    for (int j=0;j<3;j++) h=feed16(h,ids[j]);
    unsigned slot=h>>12, old=last[slot];
    if (!length && old>=3 && old<pos && pos-old<=WINDOW-3) {
        int j=0;
        while (j<3 && ring[(old-3+j)&(WINDOW-1)]==ids[j]) ++j;
        if (j==3) { length=3; cand=old; }
    }
    last[slot]=pos;
    if (length) expected=ring[cand&(WINDOW-1)];
}
static unsigned decide(unsigned key,unsigned d,unsigned bit,unsigned e,unsigned agree,FILE *trace) {
    unsigned bucket=length>=16?2:length!=0;
    Count *ctx[9];
    int x[11]={0}, n=mode==2?11:10;
    int32_t *w=weights[bucket][d<15?d:15];
    for (unsigned k=0;k<9;k++) {
        unsigned slot=(hashes[k]+key*UINT32_C(0x9e3779b1))>>10;
        ctx[k]=&counts[k*SLOTS+slot];
        const uint16_t *a=*ctx[k];
        int p=4096*(2*a[1]+1)/(2*(a[0]+a[1])+2);
        x[k]=stretch[clip(p,1,4095)];
    }
    uint16_t *conf=&q[length<15?length:15][e];
    if (agree) x[9]=(e?1:-1)*stretch[clip(*conf,1,4095)];
    x[n-1]=256;
    int64_t sum=0;
    for (int k=0;k<n;k++) sum+=(int64_t)x[k]*w[k];
    int p=clip(squash(clip(floor_div(sum,65536),-2047,2047)),1,4095);
    int y=(int)event((unsigned)p,bit);
    unsigned score=(y?p:4096-p)|(length?32768:0);
    CHECK(fputc(score&255,trace)!=EOF && fputc(score>>8,trace)!=EOF);
    for (int k=0;k<9;k++) {
        uint16_t *a=*ctx[k];
        a[y]++;
        if (a[0]+a[1]>1023) { a[0]>>=1; a[1]>>=1; }
    }
    int err=(4096*y-p)*7;
    for (int k=0;k<n;k++)
        w[k]=clip((int64_t)w[k]+floor_div((int64_t)x[k]*err+32768,65536),
                  -4194304,4194304);
    if (agree) *conf=(uint16_t)(*conf+floor_div(4096*(y==(int)e)-*conf,32));
    return (unsigned)y;
}
static unsigned token(unsigned raw,FILE *trace) {
    Node *p=&root;
    unsigned agree=length!=0,d=0;
    for (unsigned j=0;p->m;j++) {
        unsigned scale=1,x=0,b=1;
        while (scale<p->m) scale*=2;
        while ((scale>>=1)) {
            unsigned bit=0,e=agree?(path[expected][j]&scale)!=0:0;
            if ((2*x+1)*scale<p->m) {
                bit=decide((p->u<<16)+b,d++,(path[raw][j]&scale)!=0,e,agree,trace);
            } else ++implicit;
            agree=agree && e==bit;
            b=b*2+bit;
            x=2*x+bit;
        }
        CHECK(x<p->m);
        p=&p->child[x];
    }
    coded+=d;
    CHECK(decoding || p->key==raw);
    return p->key;
}
static void initialize(void) {
    int j=0;
    for (int d=-2047;d<=2047;d++)
        while (j<=squash(d)) stretch[j++]=d;
    while (j<=4095) stretch[j++]=2047;
    int n=mode==2?11:10;
    for (int b=0;b<(mode==2?3:1);b++)
        for (int i=0;i<16;i++)
            for (int k=0;k<n;k++) weights[b][i][k]=65536/n;
    for (int i=0;i<16;i++) q[i][0]=q[i][1]=2048;
}
int main(int argc,char **argv) {
    CHECK(argc==4 && (!strcmp(argv[1],"d") || !strcmp(argv[1],"e")));
    decoding=argv[1][0]=='d';
    unsigned size=read_header(),arm=hdr[4],nt=le(12),split=le(16);
    mode=hdr[7];
    CHECK(!memcmp(hdr,"E9T\1",4) && arm<=32 && (mode==1 || mode==2) && nt<=size);
    int units=arm==10 || arm==11 || arm==20 || arm==21 || arm==29;
    dictionary(&B,region[0],units);
    tree();
    initialize();
    FILE *trace=fopen(argv[2],"wb"), *tokens=fopen(argv[3],"wb");
    CHECK(trace && tokens);
    static Byte data[3000000];
    if (decoding) {
        CHECK(get()==0);
        for (int i=0;i<7;i++) code=(code<<8)|(unsigned)get();
    } else CHECK(fread(data,1,size,stdin)==size);
    unsigned at=0,end=0;
    for (unsigned pos=0;pos<nt;pos++) {
        CHECK(at<size);
        unsigned limit=at<split?split:size, raw=0;
        if (!decoding) {
            if (end==at) end=units?at+unit(data+at,limit-at):limit;
            raw=longest(&B,B.n,data+at,end-at);
        }
        start(pos);
        unsigned t=token(raw,trace);
        CHECK(fputc(t&255,tokens)!=EOF && fputc(t>>8,tokens)!=EOF);
        if (mode==2) {
            if (length && t==expected) {
                if (length<65535) ++length;
                ++cand;
            } else length=0;
            ring[pos&(WINDOW-1)]=(uint16_t)t;
        }
        ids[0]=ids[1]; ids[1]=ids[2]; ids[2]=(uint16_t)t;
        Word *w=B.w+t;
        CHECK(at+w->n<=limit);
        for (unsigned j=0;j<w->n;j++) {
            if (decoding) put(w->s[j]);
            else CHECK(w->s[j]==data[at]);
            memmove(prev,prev+1,5);
            prev[5]=w->s[j];
            ++at;
        }
    }
    CHECK(at==size && !fclose(tokens));
    finish(trace);
    for (unsigned i=0;i<9*SLOTS;i++) { add16(counts[i][0]); add16(counts[i][1]); }
    for (int b=0;b<3;b++) for (int d=0;d<16;d++)
        for (int j=0;j<11;j++) add32(weights[b][d][j]);
    for (int j=0;j<6;j++) state=fnv(state,prev[j]);
    for (int j=0;j<3;j++) add16(ids[j]);
    if (mode==2) {
        for (unsigned j=0;j<WINDOW;j++) add16(ring[j]);
        for (unsigned j=0;j<(1u<<20);j++) add32(last[j]);
        for (int j=0;j<16;j++) { add16(q[j][0]); add16(q[j][1]); }
        add32(length); add32(cand); add32(expected);
    }
    add32(size); add32(nt); add32(mode); add32(coded); add32(implicit);
    add32((uint32_t)width); add32((uint32_t)(width>>32));
    fprintf(stderr,"%08x %u %u\n",state,coded,implicit);
    return 0;
}
