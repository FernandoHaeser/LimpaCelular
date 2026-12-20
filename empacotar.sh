#!/bin/bash
# Gera dist/LimpaCelular.exe e dist/LimpaCelular-x86_64.AppImage. Precisa de: docker, wine, ImageMagick, curl, python3.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PY_WIN=3.12.10
mkdir -p build dist
python3 gerar_versao.py

magick -background none icone.svg -resize 256x256 build/icone.png
echo "== AppImage"
docker run --rm -v "$PWD:/src" -e DONO="$(id -u):$(id -g)" ubuntu:24.04 bash /src/appimage.sh

echo "== Windows"
export WINEPREFIX="$PWD/build/wine" WINEDEBUG=-all
PY="$WINEPREFIX/drive_c/py/python.exe"
if [ ! -f "$PY" ]; then
    curl -sSfL -o build/python.exe https://www.python.org/ftp/python/$PY_WIN/python-$PY_WIN-amd64.exe
    wineboot -i >/dev/null 2>&1
    wine build/python.exe /quiet InstallAllUsers=0 TargetDir='C:\py' Include_tcltk=0 Include_test=0 Include_doc=0
    wineserver -w
fi
wine "$PY" -m pip install -q pyinstaller==6.16.0 PySide6-Essentials==6.8.3
magick icone.svg -define icon:auto-resize=256,64,48,32,16 build/icone.ico
wine "$PY" -m PyInstaller -y --log-level WARN --onefile --windowed --name LimpaCelular --icon icone.ico --version-file versao_win.txt \
    --specpath build --workpath build/pyi --distpath dist --exclude-module tkinter \
    limpacelular.py
[ "$(stat -c %s dist/LimpaCelular.exe)" -gt 5000000 ] || { echo "ERRO: .exe incompleto"; exit 1; }

echo "== Pacotes para distribuir"
rm -f dist/LimpaCelular.zip dist/LimpaCelular-linux.tar.gz dist/SHA256SUMS
(cp LEIA-ME.txt LICENSE dist/ && cd dist && chmod +x LimpaCelular-x86_64.AppImage &&
    python3 -m zipfile -c LimpaCelular.zip LimpaCelular.exe LEIA-ME.txt LICENSE &&
    tar -czf LimpaCelular-linux.tar.gz LimpaCelular-x86_64.AppImage LEIA-ME.txt LICENSE &&
    rm LEIA-ME.txt LICENSE &&
    sha256sum LimpaCelular.zip LimpaCelular-linux.tar.gz > SHA256SUMS)
ls -lh dist
