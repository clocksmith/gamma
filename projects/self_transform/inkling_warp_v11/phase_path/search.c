/* Viterbi over the last four bits of the coefficient stream. No assumed final state. */
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
#include <stddef.h>
#include <float.h>

enum { S = 16 };
int pt_path(int batch, int length, int b, const double *src, const double *table,
            double scale, uint8_t *symbols, double *costs) {
    if (batch <= 0 || batch > 8192 || length <= 0 || length > 65536 ||
        b < 1 || b > 3 || !src || !table || !symbols || !costs ||
        !isfinite(scale) || scale <= 0.0) return -1;
    const int width = 1 << (b*2);
    uint16_t *hist = malloc(sizeof(*hist)*(size_t)length*S);
    if (!hist) return -2;
    double old[S], now[S], tab[2*64*S];
    for (int k=0; k<2*width*S; ++k) tab[k]=scale*table[k];
    for(int row=0;row<batch;++row) {
        old[0]=0.0;
        for(int s=1;s<S;++s) old[s]=INFINITY;
        for(int i=0;i<length;++i) {
            const double x=*src++, y=*src++;
            uint16_t *to = hist+S*i;
            for(int t=0;t<S;++t) now[t]=INFINITY;
            for(int s=0;s<S;++s) {
                if (!isfinite(old[s])) continue;
                for(int k=s*width; k<(s+1)*width; ++k) {
                    double a=tab[2*k]-x, d=tab[2*k+1]-y;
                    double error=old[s]+(a*a+d*d);
                    int t=k&(S-1);
                    if(error<now[t]) { now[t]=error; to[t]=(uint16_t)k; }
                }
            }
            for(int s=0;s<S;++s) old[s]=now[s];
        }
        int t=0;
        for (int u=1;u<S;++u) if(old[u]<old[t]) t=u;
        if(!isfinite(old[t])) {free(hist);return -3;}
        costs[row]=old[t];
        for(int i=length-1;i>=0;--i) {
            int k=hist[S*i+t];
            symbols[(size_t)row*length+i]=(uint8_t)(k&(width-1));
            t=k>>(2*b);
        }
        if(t) {free(hist);return -4;}
    }
    free(hist);
    return 0;
}
