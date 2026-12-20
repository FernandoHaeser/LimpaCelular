#!/bin/bash
# Roda DENTRO de um contêiner ubuntu:24.04 (glibc 2.39), para o AppImage servir em distros mais antigas.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends python3 python3-venv libpython3.12 binutils file wget ca-certificates \
    libgl1 libegl1 libfontconfig1 libfreetype6 libdbus-1-3 libglib2.0-0t64 libx11-xcb1 libxkbcommon0 libxkbcommon-x11-0 \
    libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 \
    libxcb-sync1 libxcb-xfixes0 libxcb-xinerama0 libxcb-xkb1 libwayland-client0 libwayland-cursor0 libwayland-egl1 libgssapi-krb5-2 >/dev/null
python3 -m venv /tmp/venv
/tmp/venv/bin/pip install -q pyinstaller==6.16.0 PySide6-Essentials==6.8.3
cd /src
/tmp/venv/bin/pyinstaller -y --log-level WARN --distpath /tmp/dist --workpath /tmp/work linux.spec
mkdir -p /tmp/AppDir/usr
cp -a /tmp/dist/limpacelular /tmp/AppDir/usr/app
cp build/icone.png /tmp/AppDir/limpacelular.png
printf '#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/app/limpacelular" "$@"\n' > /tmp/AppDir/AppRun
chmod +x /tmp/AppDir/AppRun
printf '[Desktop Entry]\nType=Application\nName=LimpaCelular\nExec=limpacelular\nIcon=limpacelular\nCategories=Utility;\n' \
    > /tmp/AppDir/limpacelular.desktop
VERSAO=$(cd /src && python3 -c "from _versao import VERSAO; print(VERSAO)")
echo "X-AppImage-Version=$VERSAO" >> /tmp/AppDir/limpacelular.desktop
cd /tmp
wget -q https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x appimagetool-x86_64.AppImage
./appimagetool-x86_64.AppImage --appimage-extract >/dev/null
VERSION="$VERSAO" ARCH=x86_64 ./squashfs-root/AppRun --no-appstream AppDir /src/dist/LimpaCelular-x86_64.AppImage
chown "$DONO" /src/dist/LimpaCelular-x86_64.AppImage
