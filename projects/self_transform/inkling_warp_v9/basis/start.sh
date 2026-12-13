set -eu
source settings.sh cases.json
sha256sum -c basis/PLAN.sha256
gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror basis/transpose.c -lm -o transpose.so
nice -n 10 timeout 9m python3 -B basis/probe.py > basis/probe.log
