set -euo pipefail
python3 -B source.py
cd build
tectonic -C --keep-logs main.tex
pdfinfo main.pdf |grep Pages
pdftotext -layout main.pdf main.txt
pdftoppm -scale-to 520 -png main.pdf p
