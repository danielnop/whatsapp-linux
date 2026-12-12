#!/usr/bin/env bash
# Reconstruye el entorno del experimento Wine con la rama `ultimate-sync` de
# ZhymabekRoman/wine-ultimate (Wine 11.21 + ALPC + WinUI 3), sin root.
#
#   ./setup-ultimate-sync.sh toolchain   # mingw-w64 en ~/.local/mingw
#   ./setup-ultimate-sync.sh build       # clona y compila el fork (1-2 h)
#   ./setup-ultimate-sync.sh fetch       # baja el MSIX oficial vía FE3 (Microsoft)
#   ./setup-ultimate-sync.sh prefix      # crea el prefix y registra los paquetes
#   ./setup-ultimate-sync.sh webview2 <.cab>  # instala el WebView2 Fixed Version (bajado a mano)
#   ./setup-ultimate-sync.sh desktop     # lanzador «WhatsApp» con el icono de la app
#   ./setup-ultimate-sync.sh uninstall [--all]  # quita el lanzador (--all: también Wine y la app)
#   ./setup-ultimate-sync.sh run         # ejecuta WhatsApp.Root.exe
#
# ../../install.sh encadena todos los pasos.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
BASE="${WA_WINE_BASE:-$HOME/.local/share/whatsapp-wine}"
MINGW="$HOME/.local/mingw"
WINE="$BASE/wine-alpc/bin/wine"
export WINEPREFIX="$BASE/prefix" WINEARCH=win64
WU_CATEGORY=3dadc9b1-3603-496c-a6d1-bf2fda81df89   # 9NKSQGP7F2NH (WhatsApp)
# Commit del fork sobre el que se generó ultimate-sync-whatsapp.patch
FORK_COMMIT=e07770e4b27f2de3a1976f1da93ea83bf2ba89e5
# Clase X11 de las ventanas (WINE_WM_CLASS) = nombre del .desktop: así el dock
# asocia la ventana al lanzador y enseña su nombre e icono.
APP_ID=whatsapp-wine

toolchain() {
  mkdir -p "$BASE/dl/mingw" "$MINGW"; cd "$BASE/dl/mingw"
  local M=https://geo.mirror.pkgbuild.com/extra/os/x86_64 idx
  idx=$(curl -sSfL "$M/")
  for p in mingw-w64-binutils mingw-w64-gcc; do
    curl -sSfLO "$M/$(echo "$idx" | grep -oE "\"$p-[0-9][^\"]*-x86_64\.pkg\.tar\.zst\"" | tr -d '"' | sort -V | tail -1)"
  done
  for p in mingw-w64-crt mingw-w64-headers mingw-w64-winpthreads; do
    curl -sSfLO "$M/$(echo "$idx" | grep -oE "\"$p-[0-9][^\"]*-any\.pkg\.tar\.zst\"" | tr -d '"' | sort -V | tail -1)"
  done
  for f in *.pkg.tar.zst; do
    tar --zstd -xf "$f" -C "$MINGW" --exclude=.PKGINFO --exclude=.BUILDINFO --exclude=.MTREE --exclude=.INSTALL
  done
  "$MINGW/usr/bin/x86_64-w64-mingw32-gcc" --version | head -1
}

build() {
  export PATH="$MINGW/usr/bin:$PATH"
  mkdir -p "$BASE/build"; cd "$BASE/build"
  if [ ! -d src ]; then
    git init -q src
    git -C src remote add origin https://github.com/ZhymabekRoman/wine-ultimate.git
    git -C src fetch -q --depth 1 origin "$FORK_COMMIT"
    git -C src checkout -q FETCH_HEAD
  fi
  # GetPackageInfo, FindPackagesByPackageFamily con la firma real, elscore en el
  # build y las exportaciones WinUI* de coremessaging (ver docs/WINE.md)
  if ! git -C src apply --check --reverse "$HERE/ultimate-sync-whatsapp.patch" 2>/dev/null; then
    git -C src apply "$HERE/ultimate-sync-whatsapp.patch"
    (cd src && autoconf)
  fi
  mkdir -p obj; cd obj
  ../src/configure --enable-archs=x86_64 --prefix="$BASE/wine-alpc" > configure.log
  make -j"$(nproc)" > make.log 2>&1
  make install > install.log 2>&1
  "$WINE" --version
}

fetch() {
  local D="$BASE/dl/msix"
  # listar primero y bajar solo la versión más reciente de WhatsApp + dependencias x64
  local latest
  latest=$(python3 -I "$HERE/fe3_fetch.py" "$WU_CATEGORY" "$D" | grep -oE '5319275A\.WhatsAppDesktop_[0-9.]+' | sort -V | tail -1)
  python3 -I "$HERE/fe3_fetch.py" "$WU_CATEGORY" "$D" --download "${latest//./\\.}_|_x64__"
  cd "$D"
  rm -rf bundle vclibs "$BASE/app" "$BASE/runtime"
  7z x -y -obundle "${latest}"_*.msixbundle >/dev/null
  7z x -y -o"$BASE/app" bundle/WhatsApp.Root_*_x64.msix >/dev/null
  7z x -y -o"$BASE/runtime" Microsoft.WindowsAppRuntime.2_*_x64__*.msix >/dev/null
  for v in Microsoft.VCLibs*_x64__*.appx; do 7z x -y -ovclibs/"${v%.appx}" "$v" >/dev/null; done
}

prefix() {
  "$WINE" wineboot -i
  "$WINE" wineappx -r "$BASE/runtime"
  # Main y Singleton vienen dentro del framework (runtime/MSIX); en Windows los
  # instala DeploymentAgent.exe, aquí se registran directamente.
  for m in Main Singleton; do
    rm -rf "$BASE/pkgs/$m"; 7z x -y -o"$BASE/pkgs/$m" "$BASE/runtime/MSIX/$m.msix" >/dev/null
    "$WINE" wineappx -r "$BASE/pkgs/$m"
  done
  for v in "$BASE"/dl/msix/vclibs/*/; do "$WINE" wineappx -r "$v"; done
  "$WINE" wineappx -r "$BASE/app"
  # Se usa el CoreMessagingXP.dll REAL del runtime (el coremessaging.dll del fork
  # le reenvía las sesiones; no es un sustituto). Si quedó una copia sustituida de
  # una ejecución anterior, se restaura.
  [ -f "$BASE/runtime/CoreMessagingXP.dll.orig" ] && cp "$BASE/runtime/CoreMessagingXP.dll.orig" "$BASE/runtime/CoreMessagingXP.dll"
  # wined3d con backend GL crea una ventana auxiliar en cada CreateDXGIFactory
  # (wined3d_caps_gl_ctx_create -> CreateWindowExA); los mensajes síncronos que
  # genera reentran en Microsoft.UI.Input ("ContextSession begin counts") y la
  # app hace fail-fast. El backend Vulkan no crea esa ventana.
  "$WINE" reg add 'HKCU\Software\Wine\Direct3D' /v renderer /t REG_SZ /d vulkan /f
  "$BASE/wine-alpc/bin/wineserver" -w
}

webview2() {
  # La descarga del Fixed Version Runtime exige aceptar la licencia de Microsoft
  # en https://developer.microsoft.com/microsoft-edge/webview2/ (x64): se hace a
  # mano y se pasa aquí la ruta del .cab.
  local cab="${2:?uso: $0 webview2 <Microsoft.WebView2.FixedVersionRuntime.VER.x64.cab>}" ver dir
  ver=$(basename "$cab" | sed -E 's/^Microsoft\.WebView2\.FixedVersionRuntime\.([0-9.]+)\.x64\.cab$/\1/')
  mkdir -p "$BASE/dl/webview2"; rm -rf "$BASE/dl/webview2/extract"
  7z x -y -o"$BASE/dl/webview2/extract" "$cab" >/dev/null
  dir="$WINEPREFIX/drive_c/Program Files (x86)/Microsoft/EdgeWebView/Application"
  mkdir -p "$dir"
  ln -sfn "$BASE/dl/webview2/extract/Microsoft.WebView2.FixedVersionRuntime.$ver.x64" "$dir/$ver"
  local loc="C:\\Program Files (x86)\\Microsoft\\EdgeWebView\\Application\\$ver" guid='{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
  "$WINE" reg add "HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\$guid" /v pv /t REG_SZ /d "$ver" /f
  # el cargador incrustado en Microsoft.Web.WebView2.Core.dll lee ClientState\{GUID}\location
  for k in "HKLM\\SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\ClientState\\$guid" "HKLM\\SOFTWARE\\Microsoft\\EdgeUpdate\\ClientState\\$guid"; do
    "$WINE" reg add "$k" /v location /t REG_SZ /d "$loc" /f
  done
  browser_args
  echo "$loc" > "$BASE/webview2.location"
  "$BASE/wine-alpc/bin/wineserver" -w
}

browser_args() {
  # Argumentos extra para Chromium: la variable WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS
  # no llega (WhatsApp pasa los suyos); la directiva AdditionalBrowserArguments
  # del registro, con el nombre del ejecutable como valor, sí se aplica.
  # --no-sandbox: el sandbox de Chromium no funciona bajo Wine.
  # WA_DEBUG=1 abre además el puerto de depuración 9222 (DevTools). Cualquier
  # programa local podría controlar la sesión de WhatsApp por él, así que no va
  # por defecto.
  local args='--no-sandbox'
  [ "${WA_DEBUG:-0}" = 1 ] && args="$args --remote-debugging-port=9222 --remote-allow-origins=*"
  for name in WhatsApp.Root.exe '5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App'; do
    "$WINE" reg add 'HKLM\Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments' /v "$name" /t REG_SZ /d "$args" /f >/dev/null
  done
}

desktop() {
  # Lanzador para el menú y el dock: nombre «WhatsApp» y el icono del paquete
  # (Assets/AppList.targetsize-*_altform-unplated.png, sin fondo).
  local apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  local icons="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" s
  install -m 755 "$HERE/setup-ultimate-sync.sh" "$BASE/whatsapp.sh"
  for s in 16 24 32 48 64 256; do
    install -Dm 644 "$BASE/app/Assets/AppList.targetsize-${s}_altform-unplated.png" "$icons/${s}x${s}/apps/$APP_ID.png"
  done
  mkdir -p "$apps"
  cat > "$apps/$APP_ID.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=WhatsApp
GenericName=Mensajería
Comment=WhatsApp para Windows bajo Wine
Exec=$BASE/whatsapp.sh run
Icon=$APP_ID
Terminal=false
StartupWMClass=$APP_ID
Categories=Network;InstantMessaging;Chat;
Keywords=whatsapp;chat;mensajes;
EOF
  update-desktop-database -q "$apps" 2>/dev/null || true
  gtk-update-icon-cache -q -t "$icons" 2>/dev/null || true
  if [ -f "$WINEPREFIX/system.reg" ]; then
    { browser_args; "$BASE/wine-alpc/bin/wineserver" -w; } >/dev/null 2>&1
  fi
  echo "Lanzador instalado: $apps/$APP_ID.desktop"
}

uninstall() {
  local apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  local icons="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
  "$BASE/wine-alpc/bin/wineserver" -k 2>/dev/null || true
  rm -f "${apps:?}/${APP_ID:?}.desktop" "${icons:?}"/*/apps/"${APP_ID:?}".png
  update-desktop-database -q "$apps" 2>/dev/null || true
  if [ "${2:-}" = --all ]; then
    rm -rf "${BASE:?}" "${MINGW:?}"
    echo "Borrados el lanzador, $BASE y $MINGW."
  else
    echo "Lanzador borrado. Wine, el prefix y la app siguen en $BASE (--all para borrarlos)."
  fi
}

run() {
  # Los iconos de la bandeja los publica winex11 como StatusNotifierItem
  # (D-Bus); un puente xembedsniproxy de antes sobraría (y en COSMIC deja su
  # contenedor como un cuadrado negro).
  pkill -u "$(id -u)" -x xembedsniproxy 2>/dev/null || true
  cd "$BASE/app"
  [ -f "$BASE/webview2.location" ] && export WEBVIEW2_BROWSER_EXECUTABLE_FOLDER="$(cat "$BASE/webview2.location")"
  export WINE_WM_CLASS="$APP_ID"
  # Ya abierto: WhatsApp es de instancia única y la segunda le pasa el relevo a
  # la primera. Aquí no se limpia nada, o se mataría la que está en marcha.
  if pgrep -u "$(id -u)" -f 'WhatsApp\.Root\.exe' >/dev/null; then
    WINEDEBUG=-all "$WINE" WhatsApp.Root.exe >/dev/null 2>&1 || true
    return
  fi
  # Solo se guardan los últimos logs.
  ls -t "$BASE"/run-*.log 2>/dev/null | tail -n +5 | while read -r old; do rm -f -- "$old"; done
  # Hosting normal ("window to visual", el que espera WinUI 3). El modo
  # "window to window" (COREWEBVIEW2_FORCED_HOSTING_MODE) se descartó: ver docs/WINE.md.
  WINEDEBUG="${WINEDEBUG:-err+all,fixme-all}" "$WINE" WhatsApp.Root.exe > "$BASE/run-$(date +%Y%m%d-%H%M%S).log" 2>&1 || true
  # La memoria compartida de Wine/Chromium se queda en /tmp/.wine-$UID si los
  # procesos mueren a la fuerza y puede llenar /tmp: se limpia sin Wine vivo.
  "$BASE/wine-alpc/bin/wineserver" -k 2>/dev/null || true
  sleep 2
  pgrep -u "$(id -u)" -f wineserver >/dev/null || rm -rf "/tmp/.wine-$(id -u)"
}

case "${1:-}" in
  toolchain|build|fetch|prefix|webview2|browser_args|desktop|uninstall|run) "$@" ;;
  *) echo "uso: $0 toolchain|build|fetch|prefix|webview2 <cab>|desktop|uninstall [--all]|run" >&2; exit 1 ;;
esac
