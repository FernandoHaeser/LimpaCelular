#!/bin/bash
# Gera dist/LimpaCelular.exe e dist/LimpaCelular-x86_64.AppImage. Precisa de: docker, wine, ImageMagick, curl, unzip.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PY_WIN=3.12.10
mkdir -p build/linux build/windows dist

for so in linux windows; do
    [ -d build/$so/platform-tools ] && continue
    curl -sSfL -o build/$so.zip https://dl.google.com/android/repository/platform-tools-latest-$so.zip
    unzip -q -o build/$so.zip -d build/$so.tmp
    # só o adb (e, no Windows, as DLLs dele), mais a licença
    mkdir -p build/$so/platform-tools
    cd build/$so.tmp/platform-tools
    if [ $so = linux ]; then cp -r adb NOTICE.txt ../../linux/platform-tools/
    else cp adb.exe AdbWinApi.dll AdbWinUsbApi.dll NOTICE.txt ../../windows/platform-tools/; fi
    cd ../../..
    rm -rf build/$so.tmp build/$so.zip
done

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
wine "$PY" -m PyInstaller -y --log-level WARN --onefile --windowed --name LimpaCelular --icon icone.ico \
    --specpath build --workpath build/pyi --distpath dist --exclude-module tkinter \
    --add-data 'windows/platform-tools;platform-tools' limpacelular.py
[ "$(stat -c %s dist/LimpaCelular.exe)" -gt 5000000 ] || { echo "ERRO: .exe incompleto"; exit 1; }
ls -lh dist
