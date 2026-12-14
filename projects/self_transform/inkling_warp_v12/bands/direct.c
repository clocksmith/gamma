/* Small active-domain runtime. The table gives the lattice common to a
 * band. Every addition uses the existing signed integer lift, even when
 * the partner changes between the two supported pairing orders. */
#include "carry.c"

static inline int live_ok(Tag z){
    if(z.n<=-LIMIT||z.n>=LIMIT)return 0;
    return !z.r||abs(z.n*(1<<z.b)+z.r)<LIMIT;
}

static int free_slot(int j,int p){
    for(int begin=256;begin<=16384;begin*=2){
        int stride=begin/128<p?begin/128:p;
        int pool=begin-begin/stride;
        if(j<=pool)return begin+j+(j-1)/(stride-1);
        j-=pool;
    }
    return 0;
}

static int find_rank(int k,int p){
    if(k<257||k>=32768)return 0;
    int off=0;
    for(int begin=256;begin<=16384;begin*=2){
        int stride=begin/128<p?begin/128:p;
        if(k<2*begin){
            int offset=k-begin;
            return offset%stride?off+offset-offset/stride:0;
        }
        off+=begin-begin/stride;
    }
    return 0;
}

static inline int direct_in(uint32_t u,int b,int open,Tag *out){
    if(open&&((u&65535u)||(u&0x7fffffffu)>bits(19.f/32)))return 0;
    int n;
    if(read_code(value(u),&n)==1){
        *out=(Tag){n,0,b};
        return 1;
    }
    uint32_t mag=u&0x7fffffffu;
    if(mag>=bits((float)LIMIT/fine(b)))return 0;
    if(mag>=bits(1.f/fine(b))){
        float mult=value(u)*fine(b);
        int k=(int)mult;
        if((float)k==mult){*out=split(k,b);return live_ok(*out);}
    }
    if(!open)return 0;
    int neg=(int)(u>>31),w=(int)(mag>>16);
    int total=(110-b)*128;
    int pos=w?neg+total+1-w+exact(w,b):1;
    if(pos<1||pos>total+neg)return 0;
    int k=free_slot(pos,1<<b);
    if(!k)return 0;
    *out=split(neg?-k:k,b);
    return live_ok(*out);
}

static inline int direct_out(Tag z,int close,uint32_t *v){
    if(!live_ok(z))return 0;
    uint32_t u=bits(show(z));
    if(!close){*v=u;return 1;}
    if((u&0x7fffffffu)>bits(19.f/32))return 0;
    if(!(u&65535u)){*v=u;return 1;}
    if(!z.r)return 0;
    int k=z.n*(1<<z.b)+z.r;
    int pos=find_rank(abs(k),1<<z.b);
    if(!pos)return 0;
    if(k<0&&pos==1){*v=0x80000000u;return 1;}
    int total=(110-z.b)*128;
    pos-=(k<0);
    if(pos>total)return 0;
    int l=1,h=((111-z.b)<<7)-1,rank=total+1-pos;
    while(l<h){
        int mid=(l+h)/2;
        if(mid-exact(mid,z.b)<rank)l=mid+1;else h=mid;
    }
    *v=((uint32_t)l<<16)|(k<0?0x80000000u:0);
    return 1;
}

static inline int advance_band(Tag z[4],Group g,int index,int sign){
    Instruction q=g.lib[index];
    q.sign=sign;
    int row=q.factors[g.row]*(1<<q.shift);
    for(int i=0;i<2;i++){
        int a=2*i,b=2*(i^q.axis)+1;
        const int8_t *v=q.factors+H+5*(g.col+128*i);
        if(!one(&z[a].n,&z[b].n,v,row,&q)||!live_ok(z[a])||!live_ok(z[b]))return 0;
    }
    return 1;
}

static int fits(const Tag z[4],Group g,int used){
    for(int j=0;j<3;j++)if(!(used&(1<<j))){
        Tag y[4];memcpy(y,z,sizeof(y));
        if(!advance_band(y,g,j,1)||!fits(y,g,used|(1<<j)))return 0;
    }
    return 1;
}

static const int offsets[4]={0,128,384,512};
static const int widths[3]={1,3,7};

/* Require a valid whole source, including untouched third heads. The
 * three-bit mask intersects feasible choices, with no monotonicity guess. */
int register_bands(const float *w,int h,const Instruction *ops,uint8_t *map,int64_t *stats){
    if(!w||h<1||h>H||!library(ops)||!map||!stats)return -1;
    uint8_t valid[96];
    memset(valid,7,sizeof(valid));
    memset(stats,0,5*sizeof(*stats));
    for(int row=0;row<h;row++)for(int head=0;head<8;head+=2)for(int d=0;d<128;d++){
        const float *p=w+W*row+384*head+d;
        int needs=0,n;
        for(int j=0;j<6;j++){
            uint32_t u=bits(p[128*j]);
            if((u&65535u)||(u&0x7fffffffu)>bits(19.f/32))return -2;
            if(j%3!=2&&read_code(p[128*j],&n)!=1)needs++;
        }
        if(!needs)continue;
        stats[0]++;
        stats[1]+=needs;
        int id=24*(head/2)+(24*d)/128;
        Group g={row,128*head+d,ops};
        for(int idx=0;idx<3;idx++){
            if(!(valid[id]&(1<<idx)))continue;
            Tag z[4];
            for(int j=0;j<4;j++)if(!direct_in(bits(p[offsets[j]]),widths[idx],1,z+j))return -3;
            if(!fits(z,g,0))valid[id]&=(uint8_t)~(1<<idx);
        }
    }
    memset(map,0,24);
    for(int id=0;id<96;id++){
        if(!(valid[id]&1))return -4;
        int selected=(valid[id]&4)?2:(valid[id]&2)?1:0;
        stats[2+selected]++;
        map[id/4]|=(uint8_t)(selected<<(2*(id%4)));
    }
    return 0;
}

int apply_bands(float *w,int h,const Instruction *ops,const uint8_t *map,int n,const int *path,
                int open,int close,int commit,int64_t *stats){
    if(!w||h<1||h>H||!library(ops)||!map||!path||!stats||n<1||n>6||
       (open!=0&&open!=1)||(close!=0&&close!=1)||open+close>1||
       (commit!=0&&commit!=1))return -1;
    for(int j=0;j<n;j++)if(!path[j]||path[j]<-3||path[j]>3)return -2;
    int width_at[96];
    for(int i=0;i<96;i++){
        int v=(map[i/4]>>(2*(i%4)))&3;
        if(v==3)return -3;
        width_at[i]=widths[v];
    }
    memset(stats,0,3*sizeof(*stats));
    for(int row=0;row<h;row++)for(int head=0;head<8;head+=2)for(int d=0;d<128;d++){
        float *p=w+W*row+384*head+d;
        int width=width_at[24*(head/2)+(24*d)/128];
        Group g={row,128*head+d,ops};
        Tag z[4];
        uint32_t after[4];
        int ok=1;
        for(int j=0;j<4;j++)if(!direct_in(bits(p[offsets[j]]),width,open,z+j))ok=0;
        for(int j=0;ok&&j<n;j++)ok=advance_band(z,g,abs(path[j])-1,path[j]>0?1:-1);
        for(int j=0;ok&&j<4;j++)ok=direct_out(z[j],close,after+j);
        if(!ok){stats[0]++;continue;}
        stats[1]+=4;
        for(int j=0;j<4;j++){
            stats[2]+=bits(p[offsets[j]])!=after[j];
            if(commit)p[offsets[j]]=value(after[j]);
        }
    }
    return 0;
}

/* An independent single unpaired low-rank increment. Direct seven only.
 * Integer addition cannot use the active sign as its clean-domain marker. */
int apply_q(float *w,int h,int count,const uint8_t *rows,const int16_t *inc,
            int direction,int commit,int64_t *stats){
    if(!w||!rows||!inc||!stats||h<1||h>H||count<1||count>255||
       (direction!=1&&direction!=-1)||(commit!=0&&commit!=1))return -1;
    for(int r=0;r<h;r++)if(rows[r]>=count)return -2;
    memset(stats,0,3*sizeof(*stats));
    for(int r=0;r<h;r++)for(int k=0;k<W;k++){
        Tag q;
        uint32_t out,u=bits(w[r*W+k]);
        if(!direct_in(u,7,direction>0,&q)){stats[0]++;continue;}
        q.n+=direction*inc[W*rows[r]+k];
        if(!direct_out(q,direction<0,&out)){stats[0]++;continue;}
        stats[1]++;
        stats[2]+=out!=u;
        if(commit)w[r*W+k]=value(out);
    }
    return 0;
}

int scalar_direct(uint32_t u,int b,uint32_t *v){
    if(!b||!width(b)||!v)return 0;
    Tag x,y;
    uint32_t t;
    return direct_in(u,b,1,&x)&&direct_out(x,0,&t)&&direct_in(t,b,0,&y)&&
           y.n==x.n&&y.r==x.r&&direct_out(y,1,v);
}
