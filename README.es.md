# WhatsApp Linux

<p align="center">
  <a href="README.md">🇬🇧 English</a> · <b>🇪🇸 Español</b>
</p>

El cliente **oficial de WhatsApp para Windows** (WinUI 3 + WebView2) funcionando en
Linux bajo un Wine parcheado. No es un envoltorio de WhatsApp Web: es la propia app
de Microsoft Store, descargada de Microsoft y ejecutada con Wine.

> ⚠️ Sin relación con Meta. WhatsApp es una marca de Meta Platforms, Inc.
> Experimental: mira los problemas conocidos más abajo.

## Qué funciona

* La ventana WinUI 3 con WhatsApp Web dentro de WebView2 (el Chromium de Edge).
* La barra de título de WhatsApp, con los botones minimizar / maximizar / cerrar
  dibujados por Wine.
* Icono en la bandeja como StatusNotifierItem nativo, con su menú
  («Mostrar/ocultar ventana», «Salir») exportado por `dbusmenu` (COSMIC, KDE…).
* Lanzador y dock con el nombre **WhatsApp** y el icono de la propia app.
* CPU casi a cero en reposo (en `docs/WINE.md` está el bucle de composición que se
  arregló).

Probado en CachyOS con COSMIC (Wayland + Xwayland).

## Instalación

Todo se instala en tu carpeta personal, sin root.

1. Descarga el **WebView2 Fixed Version runtime** (`.cab` x64) de
   <https://developer.microsoft.com/microsoft-edge/webview2/>. Microsoft exige
   aceptar su licencia, así que este paso es a mano.
2. Ejecuta el instalador:

```bash
git clone https://github.com/danielnop/whatsapp-linux.git
cd whatsapp-linux
./install.sh ~/Descargas/Microsoft.WebView2.FixedVersionRuntime.*.x64.cab
```

El instalador hace estos pasos y se salta los que ya estén hechos:

1. mingw-w64 en `~/.local/mingw`.
2. Clona el fork [`wine-ultimate`](https://github.com/ZhymabekRoman/wine-ultimate)
   (rama `ultimate-sync`, commit fijo), aplica
   `docs/wine-experiment/ultimate-sync-whatsapp.patch` y lo compila. Tarda 1-2 h.
3. Descarga el MSIX oficial de WhatsApp de Microsoft Store (FE3).
4. Crea el prefix de Wine y registra los paquetes.
5. Instala WebView2.
6. Crea el lanzador **WhatsApp**.

Hacen falta las dependencias de compilación de Wine (gcc, flex, bison, autoconf,
cabeceras de X11, Vulkan, FreeType, D-Bus…), además de `git`, `curl`, `python3` y `7z`.

Desinstalar:

```bash
./install.sh --uninstall          # solo el lanzador
./install.sh --uninstall --all    # también Wine, el prefix y la app
```

## Problemas conocidos

* Unos 2 de cada 60 arranques fallan: o la app se cierra sola, o muestra «Se produjo
  un error inesperado» porque WebView2 no llegó a arrancar. Vuelve a abrirla.
* Las notificaciones van a `org.freedesktop.Notifications`, pero no se han probado con
  una sesión iniciada.
* Logs: `~/.local/share/whatsapp-wine/run-*.log` (se guardan los últimos).
* `WA_DEBUG=1 docs/wine-experiment/setup-ultimate-sync.sh browser_args` activa el
  puerto de DevTools de Chromium (9222). Va desactivado por defecto porque cualquier
  programa local podría controlar tu sesión por él.

## Cómo funciona

[`docs/WINE.md`](docs/WINE.md) es el registro completo del experimento:
ALPC/CoreMessaging, la composición «lifted», el puente DComp entre WinUI y Chromium,
la barra de título, la bandeja y los arreglos de rendimiento.
[`docs/ALPC.md`](docs/ALPC.md) cubre la parte de ALPC.

## Licencia

MIT para los scripts y parches de este repositorio (ver [`LICENSE`](LICENSE)).
WhatsApp, WebView2 y el Windows App SDK se descargan de Microsoft bajo sus propios
términos.

<p align="center">
  <a href="README.md">🇬🇧 English</a> · <b>🇪🇸 Español</b>
</p>
