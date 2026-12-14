/* Caller owns a lock and validates every dimension, scale and byte factor.
 * 4 * 127^2 * (2^31-1) + 2^21 < 2^47. Addition stays in int64_t. */
#include <stdint.h>
#include <stddef.h>

int rank_move(int16_t *restrict q, const int32_t *restrict mul,
              const int8_t *restrict u, const int8_t *restrict v,
              int rows, int cols, int direction, int write) {
    if (!q || !mul || !u || !v || rows<=0 || cols<=0 ||
        (direction!=1 && direction!=-1) || (write!=0 && write!=1)) return 2;
    int bad=0;
    #pragma omp parallel for reduction(|:bad) schedule(static)
    for (int i=0; i<rows; ++i) {
        const int64_t a=(int64_t)mul[0]*u[4*i];
        const int64_t b=(int64_t)mul[1]*u[4*i+1];
        const int64_t c=(int64_t)mul[2]*u[4*i+2];
        const int64_t d=(int64_t)mul[3]*u[4*i+3];
        int16_t *row=q+(size_t)i*cols;
        int out=0;
        #pragma omp simd reduction(|:out)
        for (int j=0;j<cols;++j) {
            const int64_t x=a*v[j]+b*v[cols+j]+c*v[2*cols+j]+d*v[3*cols+j];
            const int64_t pos=(x<0 ? -x : x)+(1<<21);
            const int64_t step=x<0 ? -(pos>>22) : pos>>22;
            const int64_t y=row[j]+direction*step;
            out |= (y<INT16_MIN || y>INT16_MAX);
            if (write) row[j]=(int16_t)y;
        }
        bad|=out;
    }
    return bad;
}
