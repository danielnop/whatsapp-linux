#!/usr/bin/env bash
# Instala WhatsApp para Windows (WinUI 3 + WebView2) bajo Wine, sin root.
#
#   ./install.sh <Microsoft.WebView2.FixedVersionRuntime.VER.x64.cab>
#   ./install.sh --uninstall [--all]
#
# Pasos (cada uno se salta si ya está hecho):
#   1. mingw-w64 en ~/.local/mingw
#   2. clona el fork wine-ultimate (ultimate-sync), aplica el parche y lo compila (1-2 h)
#   3. baja el MSIX oficial de WhatsApp desde Microsoft Store (FE3)
#   4. crea el prefix y registra los paquetes
#   5. instala WebView2. La descarga exige aceptar la licencia de Microsoft en
#      https://developer.microsoft.com/microsoft-edge/webview2/ (Fixed Version, x64),
#      así que el .cab se pasa a mano.
#   6. crea el lanzador «WhatsApp» con el icono de la app
#
# Necesita: git, gcc, make, autoconf, flex, bison, curl, python3, 7z (p7zip) y
# las cabeceras de X11, Vulkan, FreeType, D-Bus, etc. para compilar Wine.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SETUP="$HERE/docs/wine-experiment/setup-ultimate-sync.sh"
BASE="${WA_WINE_BASE:-$HOME/.local/share/whatsapp-wine}"

if [ "${1:-}" = --uninstall ]; then
  exec "$SETUP" uninstall "${2:-}"
fi

need() { command -v "$1" >/dev/null || { echo "Falta $1" >&2; exit 1; }; }
for c in git gcc make autoconf flex bison curl python3 7z; do need "$c"; done

cab="${1:-}"
if [ ! -f "$BASE/webview2.location" ] && [ -z "$cab" ]; then
  echo "uso: $0 <Microsoft.WebView2.FixedVersionRuntime.VER.x64.cab>" >&2
  echo "Descárgalo (Fixed Version, x64) de https://developer.microsoft.com/microsoft-edge/webview2/" >&2
  exit 1
fi
[ -z "$cab" ] || cab="$(readlink -f "$cab")"

step() { printf '\n==> %s\n' "$*"; }

[ -x "$HOME/.local/mingw/usr/bin/x86_64-w64-mingw32-gcc" ] || { step "mingw-w64"; "$SETUP" toolchain; }
[ -x "$BASE/wine-alpc/bin/wine" ] || { step "Compilando Wine (1-2 h)"; "$SETUP" build; }
[ -f "$BASE/app/WhatsApp.Root.exe" ] || { step "Descargando WhatsApp de Microsoft Store"; "$SETUP" fetch; }
[ -f "$BASE/prefix/system.reg" ] || { step "Creando el prefix"; "$SETUP" prefix; }
if [ -n "$cab" ]; then step "Instalando WebView2"; "$SETUP" webview2 "$cab"; fi
step "Lanzador"
"$SETUP" desktop

cat <<EOF

✓ WhatsApp instalado. Ábrelo desde el menú de aplicaciones («WhatsApp»).
  Desinstalar: $0 --uninstall        (solo el lanzador)
               $0 --uninstall --all  (también Wine, el prefix y la app)
EOF
