set -eu
source settings.sh cases.json
nice -n 10 timeout 12m python3 -B basis/omp.py >basis/capture.json 2>basis/omp.log
