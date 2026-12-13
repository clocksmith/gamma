set -euo pipefail
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
sha256sum -c SOURCE.sha256
sha256sum -c upstream.sha256
for kernel in fast transpose;do
    gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror "$kernel.c" -lm -o "$kernel.so"
done
python3 -B build.py
python3 -B map.py
