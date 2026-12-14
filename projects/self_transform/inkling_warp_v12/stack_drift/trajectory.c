/* Arithmetic on independent rows. No source pointer enters a move.
 * narrow and wide arrays have the real live element widths. The caller
 * owns reference tiles and compares only after an update has returned. */
#define _POSIX_C_SOURCE 200809L
#include "../narrow_merge/live.c"
#define NB 6
#define NW 6
#define LENGTH 100

static inline float add_shift(float w,float d){return d==0.f?w:w+d;}
static inline float sub_shift(float w,float d){return d==0.f?w:w-d;}

static inline int change16(uint16_t *restrict buf,int from,int to,int project,
                           const float *restrict remove,const float *restrict install){
    for(unsigned i=0;i<COLS;i++){
        float w=sub_shift(expand(buf[i],from),remove[i]);
        buf[i]=rounded(add_shift(project?snap(w):w,install[i]),to);
    }
    return 0;
}

static inline int change32(float *restrict buf,int project,int idle_round,int repair,
                           const float *restrict remove,const float *restrict install){
    if(repair){
        for(unsigned i=0;i<COLS;i++){
            float x;
            if(!decode_source(buf[i],remove[i],&x)||!encode_source(x,install[i],buf+i))return 1;
        }
    }else{
        for(unsigned i=0;i<COLS;i++){
            float w=sub_shift(buf[i],remove[i]);
            float y=add_shift(project?snap(w):w,install[i]);
            buf[i]=idle_round?snap(y):y;
        }
    }
    return 0;
}

/* Statistics over separate row tiles, with a final reference comparison.
 * Logical [arm, step, (wrong word, wrong on BF16 export, max abs error)].
 * Count differences in representations, including signed zero. */
static inline void error16(const uint16_t *a,const uint16_t *b,int format,uint64_t *z){
    uint32_t bad=0,peak=0;
    for(unsigned i=0;i<COLS;i++){
        bad+=a[i]!=b[i];
        uint32_t gap=bits(fabsf(expand(a[i],format)-expand(b[i],format)));
        if(gap>peak)peak=gap;
    }
    z[0]+=bad;
    z[1]+=bad;
    if(peak>z[2])z[2]=peak;
}

static inline void error32(const float *a,const float *b,uint64_t *z){
    uint32_t bad=0,projected=0,peak=0;
    for(unsigned i=0;i<COLS;i++){
        bad+=bits(a[i])!=bits(b[i]);
        projected+=bits(snap(a[i]))!=bits(snap(b[i]));
        uint32_t gap=bits(fabsf(a[i]-b[i]));
        if(gap>peak)peak=gap;
    }
    z[0]+=bad;
    z[1]+=projected;
    if(peak>z[2])z[2]=peak;
}

/* Direct targets for one row in 16 masks and four arithmetic conventions.
 * These references can be checked separately by their original SHA-256.
 * src is used to initialize all independent trajectories only once. */
int trajectory(const uint16_t *src,const float *f,unsigned site,unsigned first,unsigned n,
               const uint32_t *path,uint16_t *direct16,float *direct32,
               uint16_t *live16,float *live32,uint64_t *counts,uint32_t *sample){
    if(!fp_ok()||site>=3||n<1||n>32||first+n>NROW)return 1;
    unsigned width=COLS*n;
    Work work;
    float d[16][COLS];
    for(unsigned j=0;j<n;j++){
        const uint16_t *w=src+COLS*j;
        for(unsigned k=0;k<16;k++){
            displacement(f,site,first+j,k,&work);
            memcpy(d[k],work.delta,sizeof(d[k]));
            for(unsigned i=0;i<COLS;i++){
                size_t ix=k*width+j*COLS+i;
                float x=expand(w[i],BF),delta=d[k][i];
                float y=add_shift(x,delta);
                direct32[ix]=y;
                direct16[ix]=rounded(y,BF);
                direct16[ix+16*width]=k?rounded(y,HALF):w[i];
                if(!encode_source(x,delta,direct32+ix+16*width))return 2;
            }
        }
        for(unsigned trial=0;trial<NB+NW;trial++){
            uint16_t *v16=NULL;
            float *v32=NULL;
            int format=trial<3?BF:HALF;
            if(trial<NB){
                v16=live16+trial*width+j*COLS;
                memcpy(v16,w,2*COLS);
            }else{
                v32=live32+(trial-NB)*width+j*COLS;
                for(unsigned i=0;i<COLS;i++)v32[i]=expand(w[i],BF);
            }
            int partial=trial==0||trial==3||trial==6||trial==9;
            int project=trial==2||trial==5||trial==8;
            int repair=trial==11;
            unsigned previous=0;
            for(unsigned t=0;t<LENGTH;t++){
                unsigned mask=path[t];
                if(mask>15||mask==previous)return 3;
                const float *neg=d[partial?(previous&~mask):previous];
                const float *pos=d[partial?(mask&~previous):mask];
                unsigned target=width*mask+j*COLS;
                uint64_t *rec=counts+3*(LENGTH*trial+t);
                if(trial<NB){
                    int to=mask?format:BF;
                    if(change16(v16,previous?format:BF,to,project,neg,pos))return 4;
                    error16(v16,direct16+target+(format==BF?0:16*width),to,rec);
                }else{
                    int idle_round=(trial==9||trial==10)&&!mask;
                    if(change32(v32,project,idle_round,repair,neg,pos))return 5;
                    error32(v32,direct32+target+(repair?16*width:0),rec);
                }
                if(sample&&j==0){
                    uint32_t *p=sample+COLS*(LENGTH*trial+t);
                    for(unsigned i=0;i<COLS;i++)p[i]=(trial<NB)?v16[i]:bits(v32[i]);
                }
                previous=mask;
            }
        }
    }
    return 0;
}
