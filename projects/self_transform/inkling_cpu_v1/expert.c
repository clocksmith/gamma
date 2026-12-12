#include <stdint.h>
#include <math.h>
// One row per (token, selected expert, output). Reading packed checkpoint
// blocks directly avoids a dequantized bank or an additional checkpoint.
void expert(float *out, const float *x, const int64_t *ids, const uint8_t *data,
            const uint8_t *scales, const float *fp8, const float *outer,
            int routes, int cols, int rows, int up, int fp4) {
    const float nibble[16]={0,.5,1,1.5,2,3,4,6,0,-.5,-1,-1.5,-2,-3,-4,-6};
    #pragma omp parallel for schedule(static) num_threads(6)
    for(int pos=0;pos<routes*rows;pos++){
        int r=pos/rows, e=ids[r], j=pos%rows;
        const float *input=x+(up?r/8:r)*cols;
        int idx=e*rows+j;
        float sum=0;
        if(fp4){
            const uint8_t *p=data+idx*(cols/2),*s=scales+idx*(cols/16);
            for(int b=0;b<cols/16;b++){
                float dot=0;
                for(int k=0;k<8;k++){
                    int v=p[8*b+k];
                    dot+=input[16*b+2*k]*nibble[v&15]+input[16*b+2*k+1]*nibble[v>>4];
                }
                sum+=dot*fp8[s[b]];
            }
            sum*=outer[e];
        }else{
            const uint8_t *p=data+idx*cols,*s=scales+idx*(cols/32);
            for(int b=0;b<cols/32;b++){
                float dot=0;
                for(int k=0;k<32;k++)dot+=input[32*b+k]*fp8[p[32*b+k]];
                sum+=ldexpf(dot,(int)s[b]-127);
            }
        }
        out[pos]=sum;
    }
}
