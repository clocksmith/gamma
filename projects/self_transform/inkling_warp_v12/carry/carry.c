/* Exclusive, three-packet, one-buffer CPU reference. The active FP32
 * spelling distinguishes four classes without a side map of coordinates. */
#define lift legacy_lift
#include "pair.c"
#undef lift

typedef struct { int32_t n,r,b; } Tag;
typedef struct { int row,col; const Instruction *lib; } Group;
static inline uint32_t bits(float x){uint32_t u;memcpy(&u,&x,4);return u;}
static inline float value(uint32_t u){float x;memcpy(&x,&u,4);return x;}
static inline int lo(int b){return b==7?3:b==3?1:0;}
static inline int width(int b){return b==0||b==1||b==3||b==7;}
static inline int spacing(int b){return 1<<(b-lo(b));}
static inline int fine(int b){return GRID<<b;}
static inline int count(int b){return (110-b+lo(b))*128;}

/* Count strictly positive BF16 magnitudes through raw word w which have
 * an exact multiple-of-one-tick representation, ignoring the upper limit.
 * Below tick 128 there is a BF16 spelling for every positive integer tick. */
static int exact(int w,int b) {
    int p=111-b-(w>>7);
    if(p<=0)return w-(110-b)*128;
    return p>=8?0:(128+(w&127))>>p;
}

static int ordinal(int w,int b){
    return w-exact(w,0)-exact(w,b)+exact(w,lo(b));
}

static int spare(int rank,int b){
    int unit=spacing(b);
    for(int start=256;start<=16384;start*=2){
        int d=start/128<unit?start/128:unit;
        int free_count=start-start/d;
        if(rank<=free_count)return start+rank+(rank-1)/(d-1);
        rank-=free_count;
    }
    return 0;
}

static int spare_index(int k,int b){
    if(k<=256||k>=32768)return 0;
    int before=0,unit=spacing(b);
    for(int start=256;start<=16384;start*=2){
        int d=start/128<unit?start/128:unit;
        if(k<2*start){
            int delta=k-start;
            return delta%d?before+delta-delta/d:0;
        }
        before+=start-start/d;
    }
    return 0;
}

static inline int ok(Tag t) {
    if(t.n<=-LIMIT||t.n>=LIMIT)return 0;
    if(t.b==0)return t.r==0;
    int s=1<<t.b;
    return t.r>=-s/2&&t.r<s/2&&t.r%spacing(t.b)!=0&&abs(t.n*s+t.r)<LIMIT;
}

static inline Tag split(int k,int b){
    int s=1<<b,t=k+s/2;
    int n=t<0?-((-t+s-1)/s):t/s;
    return (Tag){n,k-s*n,b};
}

static inline float show(Tag x) {
    return (float)(x.n*(1<<x.b)+x.r)/fine(x.b);
}

/* All active nonzero values are normal floats. Test integer membership in
 * order of decreasing step. Reject subnormals and negative zero when active. */
static inline int active(uint32_t u,Tag *t) {
    int n=0;
    if(read_code(value(u),&n)==1){*t=(Tag){n,0,0};return 1;}
    uint32_t v=u&0x7fffffffu;
    if(v<bits(1.0f/(1<<30))||v>=bits(1.f))return 0;
    for(int b=1;b<=7;b=b*2+1){
        if(v>=bits((float)LIMIT/fine(b)))return 0;
        float x=value(u)*fine(b);
        int k=(int)x;
        if(x==(float)k){
            *t=split(k,b);
            return ok(*t);
        }
    }
    return 0;
}

/* Prefer the exact native tag. A requested smaller width fixes a different
 * sublattice even if the natural code for this word lies in a wider one. */
static int source(uint32_t u,int desired,Tag *t){
    if((u&65535u)||(u&0x7fffffffu)>=0x40000000u)return 0;
    Tag a;
    if(active(u,&a)){
        if(desired==-1||a.b==desired){*t=a;return 1;}
        if(!a.b||!desired)return 0;
    }else if(desired==0)return 0;
    int b=desired<0?7:desired;
    int w=(int)((u>>16)&32767),neg=(int)(u>>31);
    int rank=w==0?1:neg+count(b)+1-ordinal(w,b);
    if(rank<1||rank>count(b)+neg)return 0;
    int k=spare(rank,b);
    if(!k)return 0;
    *t=split(neg?-k:k,b);
    return ok(*t);
}

static inline int recover(Tag x,uint32_t *out){
    if(!ok(x))return 0;
    uint32_t u=bits(show(x));
    if(!(u&65535u)){*out=u;return 1;}
    if(!x.b)return 0;
    int k=x.n*(1<<x.b)+x.r,idx=spare_index(abs(k),x.b);
    if(!idx)return 0;
    if(k<0&&idx==1){*out=0x80000000u;return 1;}
    idx-=k<0;
    if(idx>count(x.b))return 0;
    int target=count(x.b)+1-idx,low=1,high=16383;
    while(low<high){
        int mid=(low+high)/2;
        if(ordinal(mid,x.b)<target)low=mid+1;else high=mid;
    }
    *out=((uint32_t)low<<16)|(k<0?0x80000000u:0);
    return 1;
}

int scalar_map(uint32_t u,int desired,int *n,int *r,int *b,uint32_t *code){
    Tag t;
    if((desired!=-1&&!width(desired))||!source(u,desired,&t))return 0;
    *n=t.n;*r=t.r;*b=t.b;*code=bits(show(t));
    return 1;
}

int scalar_unmap(uint32_t code,uint32_t *u){
    Tag x;
    return active(code,&x)&&recover(x,u);
}

/* One item in the exact ordering. Return mask of failed coordinates. */
static inline int advance(Tag z[4],Group g,int index,int direction){
    Instruction q=g.lib[index];
    q.sign=direction;
    int row=q.factors[g.row]*(1<<q.shift),mask=0;
    for(int i=0;i<2;i++){
        int a=2*i,b=2*(i^q.axis)+1;
        const int8_t *v=q.factors+H+5*(g.col+128*i);
        if(!one(&z[a].n,&z[b].n,v,row,&q))return 15;
        if(!ok(z[a]))mask|=1<<a;
        if(!ok(z[b]))mask|=1<<b;
    }
    return mask;
}

static int first_bad(const Tag z[4],Group g,int used){
    for(int j=0;j<3;j++)if(!(used&(1<<j))){
        Tag y[4];memcpy(y,z,sizeof(y));
        int mask=advance(y,g,j,1);
        if(mask)return mask;
        if((mask=first_bad(y,g,used|(1<<j))))return mask;
    }
    return 0;
}

static int choose(const uint32_t raw[4],Tag z[4],Group g,int *steps){
    int count=0;
    for(int j=0;j<4;j++){
        if(!source(raw[j],-1,z+j))return 0;
        count+=z[j].b!=0;
    }
    *steps=0;
    if(!count)return 1;
    for(;;){
        int mask=first_bad(z,g,0);
        if(!mask)return 1;
        for(int j=0;j<4;j++)if(mask&(1<<j)){
            int b=lo(z[j].b);
            if(!b||++*steps>8||!source(raw[j],b,z+j))return 0;
        }
    }
}

static int library(const Instruction *ops){
    if(!ops)return 0;
    for(int j=0;j<3;j++){
        const Instruction *q=ops+j;
        if(q->mode<0||q->mode>REAL||q->axis<0||q->axis>1||q->shift<0||
           q->shift>5||q->sign!=1||!q->factors)return 0;
        for(int i=0;i<H;i++)if(q->factors[i]==-128)return 0;
    }
    return 1;
}

static inline int route(Tag z[4],Group g,int n,const int *path){
    for(int j=0;j<n;j++){
        int v=path[j];
        if(advance(z,g,abs(v)-1,v>0?1:-1))return 0;
    }
    return 1;
}

static inline int group_op(uint32_t words[4],Group g,int n,const int *path,int open,int close,int64_t *stats){
    Tag z[4];
    if(open){
        int shortened;
        for(int j=0;j<4;j++)if((words[j]&0x7fffffffu)>bits(19.f/32))return 0;
        if(!choose(words,z,g,&shortened))return 0;
        stats[5]+=shortened;
    }else for(int j=0;j<4;j++)if(!active(words[j],z+j))return 0;
    for(int j=0;j<4;j++)stats[z[j].b==7?4:z[j].b==3?3:z[j].b==1?2:1]++;
    if(!route(z,g,n,path))return 0;
    for(int j=0;j<4;j++){
        uint32_t next;
        if(close){
            if(!recover(z[j],&next)||(next&0x7fffffffu)>bits(19.f/32))return 0;
        }else next=bits(show(z[j]));
        stats[6]+=next!=words[j];
        words[j]=next;
    }
    return 1;
}

/* Registered commands come only from the exclusive owner. A failed dry
 * run refuses the entire bank, including matrices earlier in the order. */
int carry(float *w,int h,const Instruction *ops,int n,const int *path,int open,int close,int commit,int64_t *stats){
    if(!w||!path||!stats||h<1||h>H||n<=0||n>6||!library(ops)||
       (open!=0&&open!=1)||(close!=0&&close!=1)||open+close>1||
       (commit!=0&&commit!=1))return -1;
    for(int j=0;j<n;j++)if(path[j]<-3||path[j]>3||!path[j])return -2;
    memset(stats,0,7*sizeof(*stats));
    const int indices[4]={0,128,384,512};
    for(int row=0;row<h;row++)for(int head=0;head<8;head+=2)for(int d=0;d<128;d++){
        float *p=w+W*row+384*head+d;
        if(open){
            uint32_t c=bits(p[256]),f=bits(p[640]);
            if((c|f)&65535u||(c&0x7fffffffu)>bits(19.f/32)||(f&0x7fffffffu)>bits(19.f/32)){
                stats[0]++;
                continue;
            }
        }
        uint32_t a[4];
        for(int j=0;j<4;j++)a[j]=bits(p[indices[j]]);
        Group g={row,128*head+d,ops};
        if(!group_op(a,g,n,path,open,close,stats)){
            stats[0]++;
            continue;
        }
        if(commit)for(int j=0;j<4;j++)p[indices[j]]=value(a[j]);
    }
    return 0;
}

int check_active(uint32_t u,int *n,int *r,int *b){
    Tag t;
    if(!active(u,&t))return 0;
    *n=t.n;*r=t.r;*b=t.b;
    return 1;
}
