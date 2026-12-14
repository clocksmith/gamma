/* Keep the original numerical kernels. Change only the selected seven-word runs. */
#include "../phase_many/strides.c"
int boundary(int place, B *out, B *size, B *casts) {
    if (place < 0 || place > 2 || make_cells(out,size,casts)) return -1;
    int runs=0;
    for(int l=0;l<65536;) {
        int r=l+1;
        if((l&32767)<31744)
            while(r<65536 && ((r^l)>>10)==0 && casts[r]==casts[l]) r++;
        if(r-l==7) {
            ++runs;
            int k=l;
            for(int i=0;i<3;i++) {
                int width = (i==place) ? 3 : 2;
                for(int j=k;j<k+width;j++) {
                    start_word[j]=out[j]=(B)k;
                    extent[j]=(uint8_t)(size[j]=(B)width);
                }
                k+=width;
            }
            if (k!=r) return -2;
        }
        l=r;
    }
    return runs;
}
