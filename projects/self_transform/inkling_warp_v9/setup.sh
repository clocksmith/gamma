set -eu
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror fast.c -lm -o fast.so
sed -e 's@<= 144@<= 512@' -e '/^    code = src.decode/a\    code = code.replace("./expert.so", "./fast.so")' tail_probe.py > fast_prefix.py
sed 's/from tail_probe import library/from fast_prefix import library/' capture.py > screen.py
