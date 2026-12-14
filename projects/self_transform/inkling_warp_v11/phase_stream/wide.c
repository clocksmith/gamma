/* Same real arithmetic, merge rounding, signed alphabet and local inverse as
   the four-position driver. Suppress small-cell entry points in this ABI. */
#define make_cells obsolete_short
#define pairs obsolete_pairs
#define assign obsolete_assign
#define group_addresses obsolete_addresses
#include "../phase_many/strides.c"
#undef make_cells
#undef pairs
#undef assign
#undef group_addresses
int make_cells(B *base,B *size,B *casts){
    ready=0;
    for(int k=0;k<65536;){
        int e=k+1;
        if((k&32767)<31744)
            while(e<65536 && !((k^e)>>10) && cast((B)k)==cast((B)e))e++;
        while(k<e){
            int n=(e-k==9)?2:e-k;
            if(n<=0||n>7)return 1;
            for(int b=0;b<n;b++){
                int j=k+b;
                start_word[j]=base[j]=(B)k;
                extent[j]=(uint8_t)(size[j]=(B)n);
                casts[j]=(j&32767)<31744?cast((B)j):0;
            }
            k+=n;
        }
    }
    ready=1;
    return 0;
}
/* Other users of the type declarations must fail on this wider geometry. */
int pairs(void){return -1;}
int assign(void){return -1;}
int group_addresses(void){return -1;}
