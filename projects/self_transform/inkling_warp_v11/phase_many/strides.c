/* Locations are original pairs, in the native_library physical order.
   Sort their four widths stably. A reversible index depends only on
   the cells. The price coordinate also uses the ordinary merge. */
#include "../phase_bank/blocks.c"
static inline int pack4(int n,const B *w,const uint32_t *where,uint32_t *z){
    int bins=0;
    for(int j=0;j<4;j++){
        uint32_t p=where[j];
        if(p>=(uint32_t)n)return -1;
        int d=extent[w[p]];
        if(d<2||d>3||((j&1)&&d!=3))return -1;
        if(d==2)bins++;
    }
    int b=0,c=bins;
    for(int j=0;j<4;j++){
        uint32_t p=where[j];
        z[extent[w[p]]==2?b++:c++]=p;
    }
    return bins;
}
int group_addresses(int n,const B *w,const uint32_t *where,int groups,uint8_t *addr){
    if(!ready||n<1||n>WIDTH||groups<0||4*groups>n)return -1;
    for(int k=0;k<groups;k++,where+=4){
        uint32_t z[4];
        int b=pack4(n,w,where,z);
        if(b<0)return -2;
        int v=0;
        for(int i=3;i>=0;i--){
            B a=w[z[i]];
            v=extent[a]*v+a-start_word[a];
        }
        addr[k]=(uint8_t)(v+(b==2?0:b==1?36:90));
    }
    return 0;
}
