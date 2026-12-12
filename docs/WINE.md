# Experimento: ejecutar el `.exe` de WhatsApp (Windows) en Linux

> Estado al **08-nov-2026**. Todo lo descrito aquí está reproducible con los scripts/mensajes
> registrados. No se distribuye el binario de WhatsApp: la app descarga el paquete
> **oficial** desde los servidores de Microsoft Store.

## Log

1. **Conseguir el paquete oficial.** El instalador de la web (`WhatsAppSetup.exe`) ya no
 existe: la Store es la única vía. Se consultó el catálogo (`displaycatalog.mp.microsoft.com`)
 y se llamó a `store.rg-adguard.net` con Chromium headless para obtener los enlaces
 `tlu.dl.delivery.mp.microsoft.com` del MSIX de
 `5319275A.WhatsAppDesktop_2.2642.101.0` (298 MB).

2. **Nota:** el binario es un **bundle MSIX** (zip) con `WhatsApp.Root_...x64.msix`
 dentro. Descompresión con `7z x` — sin firmas bloqueantes.

3. **Crear prefix dedicado.**
   ```bash
   export WINEPREFIX=~/.local/share/whatsapp-wine/prefix
   export WINEARCH=win64
   wineboot -i
   ```

4. **Primera ejecución.** `wine WhatsApp.Root.exe` arrancó .NET 8
 (`coreclr.dll` está empaquetado dentro del MSIX) y falló al buscar la clase:
   ```text
   fixme:combase:RoGetActivationFactory (DeploymentInitializeOptions): semi-stub
   err:combase:RoGetActivationFactory Failed to find library for
       L"Microsoft.Windows.ApplicationModel.WindowsAppRuntime.DeploymentInitializeOptions"
   Unhandled exception. System.Runtime.InteropServices.COMException (0x80040154 REGDB_E_CLASSNOTREG)
   ```

5. **Registrar las clases WinRT.** El Windows App Runtime
 (WinAppSDK 2.6.5) declara un catálogo inmenso de clases en su manifiesto. Se generó un
 `.reg` con `DllPath` apuntando a la carpeta descomprimida y se importó con
 `wine regedit /S`. Importante: en los `.reg` las barras invertidas de los valores deben
 escaparse (`\\`) o el registro queda con rutas rotas.

6. **Error 2.** `DeploymentManager.Initialize()` devuelve
 `0x80073D54` = `APPMODEL_ERROR_NO_PACKAGE`. La API quiere identidad de paquete (MSIX),
 que Wine no simula.

7. **Parche de IL.** Se neutralizó el *auto-inicializador* generado por el SDK
 parcheando el cuerpo del método `InitializeWindowsAppSDK` (`ret`). El CLR ahora
 reporta `System.InvalidProgramException` en ese método — el cuerpo reescrito no pasa la
 verificación.

8. **Parche IL definitivo.** El parche que funcionó (`docs/wine-experiment/patch_boot_il.py`)
   no reescribe cuerpos completos (eso daba `InvalidProgramException`): sustituye el
   `call <AccessWindowsAppSDK>` dentro de `InitializeWindowsAppSDK` por **NOPs** y vacía
   `AccessWindowsAppSDK`/`get_Options`. Con esto la app ya no necesita identidad de
   paquete para el bootstrap.

9. **Victoria sobre `NtCreateWaitCompletionPacket`.** El runtime WinRT
   (`CoreMessagingXP.dll`) importa tres funciones de ntdll que **ningún** Wine
   implementa (verificado binariamente en Wine 11.21 del sistema, en
   `wine-11.21-staging-tkg` de Kron4ek y en **GE-Proton 11-12**, y por fuente en
   upstream). Truco que **funcionó**: reescribir los nombres de import en el PE para
   redirigirlos a funciones equivalentes implementadas:

   ```text
   NtCreateWaitCompletionPacket  -> NtCreateEvent    (misma firma, handle válido)
   NtAssociateWaitCompletionPacket -> NtSetEvent
   NtCancelWaitCompletionPacket  -> NtResetEvent
   ```

   Ver `docs/wine-experiment/patch_coremessaging_imports.py`. Tras esto el proceso
   supera la activación de `Microsoft.UI.Xaml.Application`.

10. **Bloqueo final (estructural).** `CoreMessagingXP` intenta conectarse al broker
    del sistema vía ALPC:

    ```text
    fixme:alpc:NtAlpcConnectPort 0xff0a78,
      L"\\BaseNamedObjects\\CoreMessagingRegistrar-32:00000000-...",
      ... stub!
    err:seh:NtRaiseException Unhandled exception code c0000602
    ```

    Wine no implementa puertos ALPC (infraestructura de kernel de Windows) y
    CoreMessaging no tiene modo in-proc: la mensajería de WinRT exige un broker en
    otro proceso. Implementar ALPC en ntdll es un proyecto de meses, no un parche.
    **Aquí termina el experimento**, con el proceso fallando en la excepción
    `c0000602` (fail-fast de CoreMessaging).

## ¿Por qué no hay truco?

* El ejecutable de la Store no se ejecuta “luego”: es un apphost .NET que
  activa clases WinRT del runtime de Windows, no algo que se pueda portar a Wine.
* WinUI 3 depende de `WinRT` + `dcomp` + `DWM`, que Wine no implementa.
* La mensajería WinRT (`CoreMessagingXP`) exige un **broker del sistema** vía
  puertos ALPC de kernel: Wine no implementa ALPC y CoreMessaging no tiene modo in-proc.
* WebView2 (Chromium embebido) no está disponible bajo Wine.
* El formato MSIX exige instalarlo como paquete con identidad, algo inexistente en Wine
  (aunque el parche IL de este directorio lo salta).

## Qué hacer si quieres seguir el experimento

El punto de partida ya no es el paso 7: el parche IL y la redirección de imports
(`docs/wine-experiment/`) están hechos y funcionan. Para avanzar desde el bloqueo
del paso 10 haría falta:

1. Implementar `NtAlpcConnectPort`/`NtAlpcSendWaitReceivePort` (o un broker
   simulado) — requiere tocar ntdll de Wine a nivel de kernel y emular el
   servicio `CoreMessagingRegistrar`.
2. Después vendrían DWM/composición para pintar la ventana WinUI 3 y WebView2,
   que tampoco existen en Wine.
3. Recomendación práctica: **no seguir por aquí**; usa la app no oficial de este
   repo, que consume el mismo endpoint (`web.whatsapp.com`) que la app de Windows.

## Actualización (12-nov-2026): sí existe ALPC, y WhatsApp arranca casi entero

Los puntos anteriores quedaron desfasados. Resumen de lo conseguido con el fork
[`ZhymabekRoman/wine-ultimate`](https://github.com/ZhymabekRoman/wine-ultimate)
(Wine 11.10 con ALPC real, `coremessaging` propio e identidad de paquete por
variables de entorno); detalle en [`docs/ALPC.md`](ALPC.md).

Secuencia verificada con `WINEPREFIX=~/.local/share/whatsapp-wine/prefix`:

1. `CONNECT_ALPC_PORT` / `ACCEPT_ALPC_CONN` y puerto
   `\BaseNamedObjects\CoreMessagingRegistrar-32:00000000-…` → **el handshake de
   CoreMessaging funciona**.
2. Sustituyendo el `CoreMessagingXP.dll` del WinAppSDK por el `coremessaging.dll`
   del fork (que implementa `GetDispatcherQueueForCurrentThread`, alias
   `WinUIGetDispatcherQueueForCurrentThread`, `WinUICreateDispatcherQueueController`
   y `CoreUIEnableCrossProcessPrototyping`) se superan los `unimplemented function`.
3. Identidad de framework por entorno
   (`WINE_PACKAGE_FULL_NAME=Microsoft.WindowsAppRuntime.2_2.6.5.0_x64__8wekyb3d8bbwe`,
   `WINE_PACKAGE_PATH=…/runtime`) → desaparece el `XamlParseException` de
   `ms-appx:///Microsoft.UI.Xaml/Themes/themeresources.xaml`.
4. Se crea la ventana `Windows.UI.Core.CoreWindow` y arrancan VoIP
   (`wa_media_api.c`), `MediaFilesService`, `WebLifecycleController` y el canal
   de notificaciones push.

### Bloqueos actuales (ya no son ALPC ni DWM genérico)

- **IID privado de composición** `{5e03ab98-c7e0-4449-8518-568d62e9b396}`
  solicitado al factory de `Windows.UI.Composition.Compositor` (lo usa
  `dcompi.dll`, la composición *lifted* del WinAppSDK 2.6). Wine responde
  `E_NOINTERFACE` → `RoFailFastWithErrorContextInternal2(E_FAIL)`.
- Con un alias experimental a `ICompositorDesktopInterop`, XAML sigue y pide
  `RtlFindActivationContextSectionString(ACTIVATABLE_CLASS,
  "Windows.UI.Composition.Compositor")`; Wine devuelve
  `STATUS_SXS_KEY_NOT_FOUND` → `0x800736B7`. Wine no expone clases WinRT en el
  activation context.

### Herramientas y artefactos que quedan en la máquina

| Ruta | Contenido |
|---|---|
| `~/.local/share/whatsapp-wine/wine-alpc/` | Wine 11.10 + ALPC instalado (`bin/wine`) |
| `~/.local/share/whatsapp-wine/prefix/` | prefix win64 con la app y su log (`applog.txt`) |
| `~/.local/share/whatsapp-wine/app/` | MSIX desempaquetado + DLLs MSVC `*_APP` + `CoreMessagingXP.dll` del fork |
| `~/.local/share/whatsapp-wine/runtime/` | runtime WinAppSDK 2.6.5 (identidad de framework) |
| `~/.local/share/whatsapp-wine/build/wine-ultimate-ultimate/` | fuente parcheada + build (5 GB) |
| `~/.local/mingw/` | toolchain mingw-w64 rootless (1.7 GB) |
| `/tmp/alpc/` | venv (pefile/capstone), logs de las ejecuciones y MSIX de VCLibs |

Reproducir una ejecución:

```bash
BASE=~/.local/share/whatsapp-wine
export WINEPREFIX="$BASE/prefix" WINEARCH=win64
export WINE_PACKAGE_FULL_NAME="Microsoft.WindowsAppRuntime.2_2.6.5.0_x64__8wekyb3d8bbwe"
export WINE_PACKAGE_FAMILY_NAME="Microsoft.WindowsAppRuntime.2_8wekyb3d8bbwe"
export WINE_PACKAGE_AUMID="Microsoft.WindowsAppRuntime.2_8wekyb3d8bbwe!App"
export WINE_PACKAGE_PATH="$BASE/runtime"
cd "$BASE/app" && "$BASE/wine-alpc/bin/wine" WhatsApp.Root.exe
```

El parche IL de `docs/wine-experiment/patch_boot_il.py` sigue aplicado; la app
llega hasta el window-proc de XAML con él. Probar el DLL prístino (sin parche)
es la vía más prometedora para que el bootstrapper real registre las clases
WinRT, pero requiere volver a descargar el MSIX (~300 MB).

## Actualización (28-nov-2026): rama `ultimate-sync`, sin parche IL

Todo el entorno se reconstruyó desde cero con la rama
[`ultimate-sync`](https://github.com/ZhymabekRoman/wine-ultimate/tree/ultimate-sync)
del fork (Wine **11.21** + ALPC + WinUI 3), que cambió bastante respecto a la de
noviembre. Se reproduce entero con
[`docs/wine-experiment/setup-ultimate-sync.sh`](wine-experiment/setup-ultimate-sync.sh)
(`toolchain` → `build` → `fetch` → `prefix` → `run`).

### Qué cambia respecto al experimento anterior

| Antes (12-nov) | Ahora (28-nov) |
|---|---|
| MSIX vía `store.rg-adguard.net` | Ahora tiene desafío de Cloudflare. [`fe3_fetch.py`](wine-experiment/fe3_fetch.py) pide los paquetes directamente al servicio FE3 de Windows Update (portado de `dlls/windows.applicationmodel/store_fe3.c` del fork) y los baja del CDN de Microsoft. TLS verificado contra *Microsoft Root CA 2011* (`msroot2011.pem`, SHA-256 `84:7D:F6…7C:61`). |
| WhatsApp 2.2642.101.0 + WinAppSDK 2.6.5 | WhatsApp **2.2646.103.0** + WindowsAppRuntime **2.7.0.0** |
| `.reg` a mano con 1.033 clases WinRT | `wineappx -r <paquete>`: identidad de paquete real, dependencias y clases desde el `AppxManifest` |
| Variables `WINE_PACKAGE_*` | Ya no existen en el fork; la identidad sale del registro `AppModel` |
| Parche IL obligatorio (`patch_boot_il.py`) | **No hace falta.** `WhatsApp.Root.dll` prístino y `DeploymentManager.Initialize` real |

### Cadena de bloqueos resueltos

Todos los cambios a Wine están en
[`ultimate-sync-whatsapp.patch`](wine-experiment/ultimate-sync-whatsapp.patch)
(se aplica solo con `setup-ultimate-sync.sh build`).

1. **`KERNEL32.GetPackageInfo` no implementada** → `DeploymentManager.Initialize`
   abortaba (`unimplemented function`, `SEHException`). Implementada en
   `kernelbase/version.c` reutilizando la serialización de `GetCurrentPackageInfo`
   (cabeza + dependencias según `PACKAGE_FILTER_HEAD/DIRECT`) y exportada en
   kernel32/kernelbase.
2. **`FindPackagesByPackageFamily` con firma inventada** → el fork usaba
   `(family, count, full_names, len, PACKAGE_INFO*, …)` en vez de la de
   `appmodel.h` `(family, filters, *count, **full_names, *buffer_len, buffer,
   *properties)`. El WinAppSDK la llama como consulta de tamaño y recibía
   `ERROR_INVALID_PARAMETER`. Reescrita con el contrato real (y su test).
3. **Faltaban los paquetes Main/Singleton** del runtime
   (`MicrosoftCorporationII.WinAppRuntime.Main.2`, `.Singleton`): vienen dentro
   del framework en `runtime/MSIX/`. En Windows los instala `DeploymentAgent.exe`;
   aquí se registran con `wineappx`. Con esto **la app deja de salir con código
   126 y sigue viva**: carga sus propias vistas XAML (`WhatsApp.*View`).
4. **`elscore.dll` no se compilaba**: el fork tiene `dlls/elscore` (lo usa
   `WinUIEdit.dll`), pero sin `Makefile.in` ni entrada en `configure.ac`.
   Añadido al build.
5. **`DispatcherQueue` sin `IWeakReferenceSource`**: el `coremessaging.dll` del
   fork (que da `Windows.System.DispatcherQueue`) no implementaba referencias
   débiles y `Microsoft.UI.Xaml.Window` hacía fail-fast al pedir una.
   Implementado. *(Corrección: en un primer intento se sustituyó el
   `CoreMessagingXP.dll` del runtime por el `coremessaging.dll` del fork. Es un
   error: el del fork reenvía las sesiones `CoreMsg*`/`CoreUICall*` al
   `CoreMessagingXP` real y no tiene la interfaz privada `{383ce5be-…}` que pide
   `dcompi.dll`. Hay que usar el real.)*

El bloqueo de noviembre del IID privado de composición `{5e03ab98-…}` **ya no
aparece**: el `dcomp.dll` del fork carga y responde a las `DCompPrivates_*`.

### ✅ Hito: la interfaz WinUI 3 de WhatsApp se pinta

![Diálogo de WhatsApp pidiendo WebView2, renderizado bajo Wine](wine-experiment/img/2026-11-28-winui-webview2-dialog.png)

El último bloqueo era una **reentrada de mensajes**. Con el `CoreMessagingXP`
real, la app crea superficies DXGI/D3D11, swapchain, usa `dcomp` y abre
conexiones de red, y entonces hacía fail-fast en `Microsoft.UI.Input.dll` con la
aserción interna **"ContextSession begin counts"**. Con el backtrace ampliado a
128 frames la cadena es:

```
Microsoft.ui.xaml (bucle de mensajes)
 └ CoreMessagingXP (callback) → Windowing.Core → Microsoft.UI.Input   ← abre ContextSession
    └ dcompi → CreateDXGIFactory → dxgi_factory_init → wined3d_create
       └ wined3d_adapter_gl_create → wined3d_caps_gl_ctx_create → CreateWindowExA
          └ mensajes síncronos → WM_NCHITTEST a la ventana de WhatsApp
             └ WndProc .NET → comctl32 → Windowing.Core → Microsoft.UI.Input
                └ segunda ContextSession → RaiseFailFastException
```

El backend OpenGL de wined3d crea una ventana auxiliar en **cada**
`CreateDXGIFactory`. En Windows eso no toca ninguna ventana. Solución:
**`HKCU\Software\Wine\Direct3D\renderer = vulkan`** (Mesa ANV en Intel UHD).
Con ello la app no aborta, queda viva y pinta su ventana `WinUIDesktopWin32WindowClass`
con la interfaz real: un diálogo que pide instalar **Microsoft Edge WebView2 Runtime**.

### WebView2: Chromium de Edge arranca bajo Wine

WhatsApp dibuja los chats en WebView2. Pasos y bloqueos resueltos:

1. **Runtime.** Se instala el *WebView2 Fixed Version Runtime* x64 oficial
   (158.0.4370.45, `.cab` de 438 MB bajado a mano tras aceptar la licencia de
   Microsoft) con `setup-ultimate-sync.sh webview2 <cab>`: se enlaza en
   `C:\Program Files (x86)\Microsoft\EdgeWebView\Application\<ver>`.
2. **Detección.** El diálogo "Instalar WebView2" no venía de que faltara el
   runtime: el `applog.txt` propio de WhatsApp
   (`AppData\Local\5319275A.WhatsAppDesktop_cv1g1gvanyjgm\LocalState\applog.txt`)
   muestra `FileNotFoundException … WebView2 start-up failed`. WhatsApp no usa
   su `WebView2Loader.dll` sino el cargador incrustado en
   `Microsoft.Web.WebView2.Core.dll`, que lee
   **`EdgeUpdate\ClientState\{F3017226-…}\location`** (no `Clients`) o la variable
   `WEBVIEW2_BROWSER_EXECUTABLE_FOLDER`. El script pone ambas.
3. **`Windows.Security.Authorization.AppCapabilityAccess.AppCapability` no
   existía en Wine** (solo el IDL). El control WebView2 de WinUI 3 la activa para
   comprobar capacidades (cámara, micrófono…) y XAML hacía fail-fast. Nuevo módulo
   `dlls/windows.security.authorization.appcapabilityaccess` (en el parche):
   `Create`/`CheckAccess`/`RequestAccessAsync` responden `Allowed`.

Resultado: **se lanza `msedgewebview2.exe`** (Chromium de Edge) bajo Wine.

### Puente de composición resuelto (`ContentExternalOutputLink`)

Tras lanzar Edge, XAML hacía `RoFailFastWithErrorContextInternal2(E_NOINTERFACE)`.
Desensamblando el punto de fallo: XAML llama a `IVisualCollection::InsertAtTop`
(slot 9) de una colección *lifted* (`dcompi.dll`) con un visual **del sistema**
(`windows.ui.composition` del fork). `dcompi` pide al visual su interfaz de
identidad privada `{7d099463-1e1d-4495-828a-d36bd8ebeeb7}` (no llama a métodos:
lee el campo `+0x8`), el visual del sistema no la tiene y la inserción falla.

Con la traza de `combase` se ve el origen: XAML activa
**`Microsoft.UI.Content.ContentExternalOutputLink`** (el puente que usa WebView2
para colocar contenido del sistema dentro del árbol *lifted*) y el fork lo
enviaba a su `windows.ui.xaml.dll` por una ruta fija en
`dlls/combase/roapi.c`, que devuelve un `ContainerVisual` del sistema como
`PlacementVisual`. Para apps WinAppSDK 2 el fork ya deja que el manifiesto gane
en `Microsoft.UI.Xaml.*` (`is_microsoft_ui_xaml_class`), pero no en
`Microsoft.UI.Content.*`, que el runtime declara en `Microsoft.UI.Input.dll`.
Arreglo (en el parche): `is_winappsdk_deferred_class()` incluye
`Microsoft.UI.Content.*` en las clases que se toman del manifiesto.

Con esto Chromium de Edge arranca entero: crea el perfil en
`LocalCache\EBWebView\Default` y lanza `browser` + `crashpad-handler`.

### ✅ Hito: web.whatsapp.com carga dentro de WebView2 (en español)

![Pantalla de carga de WhatsApp con WebView2](wine-experiment/img/2026-11-28-winui-splash-webview2.png)

Tres arreglos más y la cadena completa llega a la web:

1. **`dcomp.dll` ordinal 1038** (en el parche, `DCompositionCreateExternalOutputLink`
   en `dlls/dcomp/shared_surface.c`): el lado de sistema de
   `ContentExternalOutputLink`. Reconstruido desde `Microsoft.UI.Input.dll`
   (`ContentExternalOutputLink.cpp`): recibe el handle de visual compartido del
   `PlacementVisual` *lifted* (campo `+0xa0`, que el destructor cierra con
   `CloseHandle`) y devuelve un objeto `IUnknown` con vtable privada: `3`
   `GetTarget` (visual de sistema donde se engancha WebView2, creado con
   `create_visual_from_shared_visual_handle`), `4`/`5` desconocidos, `6`/`7`
   color de fondo, `8`/`9` `IsAboveContent`, `10`/`11` modo de borde.
2. **`windows.system.threading.dll` no se compilaba** (thread pool de WinRT):
   el fork tiene su código y `combase` le enruta las clases, pero faltaba en
   `configure.ac` (igual que `windows.graphics.printing`). Añadidos al build.
3. **Argumentos para Chromium.** `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` no se
   aplica (WhatsApp pasa los suyos); la directiva
   `HKLM\Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments`
   con valor `WhatsApp.Root.exe` sí. Con ella Chromium corre **sin sandbox**
   (`--no-sandbox`) y con depuración remota en `127.0.0.1:9222`.

Resultado (comprobado por el puerto de depuración con
[`tools/cdp.py`](wine-experiment/tools/cdp.py)): `msedgewebview2.exe` levanta
su árbol completo (navegador + 5 hijos), la ventana WinUI se muestra con la
pantalla de carga de WhatsApp y la página navega a
`https://web.whatsapp.com/?…` con título "WhatsApp" y el texto de la pantalla
de inicio de sesión **en español** ("Te damos la bienvenida a WhatsApp…
Iniciar sesión").

Nota de diagnóstico: este fork crea los procesos con un *zygote*, así que en
`ps` todos heredan la línea de comandos del zygote. Para ver los procesos de
Windows hay que usar `winedbg` (`info process`).

### ✅ Hito: Chromium renderiza WhatsApp Web dentro de la app

![Fotograma de Chromium con la pantalla de carga de WhatsApp Web](wine-experiment/img/2026-11-28-chromium-render-whatsapp-web.png)

Con el modo de hosting por defecto ("window to visual", visuales de
DirectComposition) el renderer de Chromium se bloqueaba y no producía
fotogramas (`Page.captureScreenshot` no terminaba, `Runtime.evaluate` daba
timeout y WhatsApp registraba `CoreWebView2ProcessFailed … Unresponsive`).

El runtime de WebView2 acepta **`COREWEBVIEW2_FORCED_HOSTING_MODE=COREWEBVIEW2_HOSTING_MODE_WINDOW_TO_WINDOW`**:
Chromium pinta en una ventana hija normal en lugar de en visuales DComp. Con
ella la web carga en ~15 s y Chromium produce fotogramas: la captura de arriba
es un `Page.captureScreenshot` real (1016×595, el tamaño de la ventana) con la
pantalla de carga de WhatsApp Web, justo antes del código QR.

El script lo pone en el paso `run`.

### Qué se ve y por qué (vuelta al modo visual)

Con todos los arreglos anteriores el modo de hosting **normal** ("window to
visual", el que espera WinUI 3) funciona: la web carga en ~10 s, el renderer
responde, la página está `visible` y Chromium produce fotogramas. Lo que se ve
en la ventana es la **pantalla de carga de XAML** de WhatsApp (barra de título
WinUI con minimizar/maximizar/cerrar y el logo, que sale como "TC" porque falta
la fuente de iconos), que WhatsApp mantiene **encima** de la vista web hasta que
la web le confirma el arranque.

(El modo "window to window" se descartó: Chromium pinta en una ventana emergente
de otro proceso, la deja con `SetLayeredWindowAttributes(alpha=0)` y no le
presenta fotogramas porque el contenedor de WebView2 dentro de WhatsApp mide
0×0 y nunca recibe la ventana. Herramientas usadas: `tools/wintree.c`,
`tools/xfind.py`, `tools/winalpha.c`, `tools/winrestore.c`.)

### Actualización (11-dic-2026): los puentes estaban bien; el bloqueo es la presentación

Decompilando `WhatsApp.Root.dll` (ILSpy, `MainWindow.ConfigureWebViewBridges`)
el diagnóstico anterior resultó **equivocado**:

- Los host objects no se llaman como sus clases. `LifecycleBridge` se registra
  como **`ConnectionBridge`**, `TouchpadFixBridge` como **`TouchpadFix`**, y
  `MetaConfigBridge` solo si el AbProp `McEnabled` está activo. Desde la página,
  `await chrome.webview.hostObjects.ConnectionBridge` y `.TouchpadFix` responden
  bien. **Los 27 puentes que tocan están registrados.**
- `bridgeError=1` **no indica un error**: `BuildQueryParameters()` lo añade
  siempre a la URL, junto a `windows=1`, `windowsBuild`, etc.
- `IncompleteLaunch` solo significa que la web aún no llamó a
  `WebUpdateBridge.UpdateWebRevision` (`Session.IsLaunched` = revisión no vacía).
  Solo provoca un intento de actualización, que se ignora.
- El error `OnMainWebMessageReceived … Value does not fall within the expected
  range` viene de `TryGetWebMessageAsString()` cuando el mensaje no es texto. Es
  inofensivo.

La pantalla de carga de XAML (`BrowserLoadingSplashScreen`) se oculta cuando
`WebView2NavigationStatusMonitor` recibe `NavigationCompleted` de la última
navegación. En ejecuciones antiguas el log decía `navCompletedCount=0`.

**Comprobado por el puerto de depuración** (Wine nativo, sin escritorio virtual):
la página llega a `readyState=complete` (evento `load` a los ~21 s), y al pulsar
"Iniciar sesión" WhatsApp Web **genera el código QR** dentro del cliente de
Windows. Lo que falla es solo **lo que se ve**:

- La ventana WinUI arranca minimizada (`-32000,-31999`, `IsIconic=1`) y la
  página queda con `document.visibilityState = "hidden"`. Con `winrestore.exe`
  pasa a `visible`.
- Restaurada, la ventana sale **negra** en COSMIC (Wayland + Xwayland): no se ve
  ni la pantalla de carga ni la web.
- Con escritorio virtual de Wine (`HKCU\Software\Wine\Explorer\Desktop`) la
  ventana pinta el fondo blanco de XAML, pero `msedgewebview2.exe` no llega a
  abrir el puerto 9222 en varios minutos. Se revirtió.

### La ventana negra: era la ventana de Edge encima (arreglado)

Con una prueba mínima de D3D11 ([`tools/d3dred.c`](wine-experiment/tools/d3dred.c),
borra su ventana a rojo) y contando píxeles en capturas de `grim`:

- Sola, la prueba se ve roja con este Wine (Vulkan y GL) y con el Wine 11.23 del
  sistema. **Con WhatsApp abierto, no se ve**: algo la tapa.
- Lo que tapa es la ventana principal de Edge (`Chrome_WidgetWin_1`, título
  "WhatsApp Web", proceso `msedgewebview2.exe`). En el hosting de WinUI 3 su
  contenido lo recoge dcomp (`CreateSurfaceFromHwnd` → `dcomp_hide_captured_hwnd`)
  y el fork se salta su presentación X a propósito, así que su ventana X queda
  **negra, mapeada y encima** de la de WhatsApp. En Windows estaría oculta.
- En Xwayland (COSMIC) no sirve ni una forma X vacía ni alfa por capas: solo
  desmapearla. Con `XUnmapWindow` a mano la ventana de WhatsApp deja de verse
  negra.

Arreglo (en el parche):

- `dcomp`: `dcomp_hide_captured_hwnd` marca la ventana con
  `__wine_dcomp_captured_rgn` y le pone una región Win32 vacía (`SetWindowRgn`).
  Win32 la sigue viendo visible, así que Chromium sigue pintando.
- `winex11.drv`: `sync_window_region_hidden()` mantiene **desmapeada** la ventana
  X de cualquier ventana con esa marca y región vacía, y `window_set_wm_state`
  no la vuelve a mapear.

Comprobado: la ventana de Edge queda `mapped=False` con `IsWindowVisible=1`, la
página sigue `visibilityState=visible` y la ventana de WhatsApp ya no sale negra.

### El contenido de WhatsApp ya se ve (arreglado)

Tras ocultar la ventana de Edge, la ventana mostraba solo el fondo de WinUI.
Edge pintaba bien: su memoria compartida (`Local\wine_dcomp_shm_<handle>`, se
lee con [`tools/shmdump.c`](wine-experiment/tools/shmdump.c)) contenía la
pantalla de bienvenida. Fallaban cinco cosas del lado de WhatsApp, todas en
`dcomp` (más el arreglo de `x11drv` anterior):

1. **`IDCompositionExternalOutputLink`, slot 3, es `SetRoot`, no `GetTarget`.**
   `Microsoft.UI.Input.dll` le pasa un visual suyo (un contenedor con el visual
   compartido que rellena Edge). Nuestra versión escribía un puntero *encima*
   de ese visual. Ahora publica ese visual como raíz del handle del enlace,
   como un `IDCompositionTarget::SetRoot`.
2. **`AddVisual` no guardaba una referencia al hijo.** WinUI suelta la suya
   justo después de `AddVisual`, y el visual del enlace se destruía estando aún
   en el árbol. Ahora el padre referencia a sus hijos (`AddVisual` hace AddRef;
   `RemoveVisual`, `RemoveAllVisuals` y la destrucción del padre los sueltan).
3. **Los handles compartidos anidados no se resolvían.** La recogida de handles
   no bajaba por la raíz resuelta de otro visual compartido, así que nunca se
   preguntaba al servidor por el de Edge. Ahora baja.
4. **WinUI pone el enlace debajo de su capa y a veces la pinta opaca.** Los
   proxies de otros procesos se pintan al final de su destino.
5. **El proxy solo subía píxeles cuando Edge publicaba un fotograma nuevo.** Con
   la página estática, la primera subida (o una textura creada en otro
   dispositivo) dejaba la ventana en blanco. Ahora la textura se recrea si
   cambia el dispositivo, se vuelve a subir cada segundo, y los destinos con
   contenido de Edge se vuelven a presentar cada segundo. Además, al vaciar la
   región de la ventana capturada, se manda al fondo del orden Z para que las de
   debajo recalculen su región visible.

Resultado: arrancando con `setup-ultimate-sync.sh run` y sin tocar nada a mano,
la ventana del cliente oficial muestra la carga ("Cifrado de extremo a extremo")
y luego "Te damos la bienvenida a WhatsApp" con el botón **Iniciar sesión**.
Justo después de cambiar de tamaño puede verse en blanco uno o dos segundos,
hasta la siguiente subida.

Pendiente: probar la entrada (clics y teclado sobre la WebView) y el inicio de
sesión con QR desde la propia ventana.

**Cierre al maximizar (arreglado).** Al pulsar el botón de maximizar, el proceso
moría con `c000001d` en el hilo de composición de WinUI: `dcomp` llamaba a
`Release` sobre la `physical_surface` de una superficie ya liberada
(`composition_surface_resize`, `surface.c`). Venía de una carrera en el
*fallback* de `collect_visual_frames`, que reutiliza `g_last_rendered_surface`:
comprobaba `ref > 0` y luego hacía `AddRef`, mientras `surface_Release()` ya había
bajado la cuenta a cero (fuera del lock) e iba a liberarla. El fotograma se
quedaba con un puntero colgante, y su `Release` corrompía otra superficie. Ahora la
referencia se toma de forma atómica, solo si la cuenta sigue por encima de cero, y
el *fallback* ya no rellena un subárbol que contiene visuales compartidos (antes
metía píxeles ajenos donde va la WebView, y por eso se veía oscuro al
maximizar). Comprobado: cuatro ciclos de maximizar y restaurar sin caerse, y la
bienvenida se ve a pantalla completa. La prueba se hizo con los mensajes Win32
del botón (`WM_NCLBUTTONDOWN/UP` con `HTMAXBUTTON`), no con un clic real; el
cierre original tampoco se reprodujo así, es intermitente porque depende de la
carrera.

**Destello negro al maximizar (casi eliminado).** Al maximizar, la ventana se
ponía negra un momento (hasta ~0,7 s, a veces entera). Midiendo píxeles de la
ventana X cada 30 ms mientras se maximiza salieron tres causas, todas arregladas:

1. `winex11.drv` creaba las ventanas con `background_pixel = 0`: al crecer, el
   servidor X las pintaba de negro enteras. Ahora el fondo es `None` y se
   conserva el contenido anterior.
2. La copia de la ventana interna (XComposite + XRender, `init.c`) se hacía justo
   después de redimensionarla, antes de que el servidor aplicara el primer
   fotograma nuevo (que llega por otra conexión X), y copiaba un pixmap vacío:
   el fotograma negro entero. Tras un cambio de tamaño ahora espera 30 ms una
   sola vez.
3. Edge publica un búfer más grande que su contenido mientras se redimensiona; la
   parte sin dibujar es transparente (`00000000`), pero el proxy se dibujaba
   opaco y salía como una banda negra. Ahora el proxy se mezcla con alfa
   premultiplicado.

Queda un destello en la zona recién añadida de 40–140 ms, el tiempo hasta el
primer fotograma tras el cambio de tamaño.

**Otro cierre al redimensionar (arreglado).** En las pruebas apareció un segundo
cierre (`c0000005` en `wined3d`, escribiendo en la cola de órdenes desde
`SwapDeviceContextState`). `dcomp` activa `SetMultithreadProtected(TRUE)`, pero
el `d3d11` de Wine solo guarda el flag y no bloquea las llamadas del contexto
inmediato como hace Windows. El compositor de WinUI y el hilo de composición de
`dcomp` comparten dispositivo, así que podían reservar el mismo paquete de la
cola a la vez. La cola multihilo de `wined3d` (`cs.c`) ahora tiene un lock de
productor desde la reserva hasta el envío, que no se toma en el propio hilo de la
CS. Con eso: ocho ciclos seguidos de maximizar y restaurar sin cierres.

**Icono en la bandeja del sistema (arreglado).** WhatsApp registra su icono
(`Shell_NotifyIcon` con `NIF_GUID`, versión 4), pero no funcionaba por varias
razones, todas arregladas:

1. El icono se crea oculto (`NIS_HIDDEN`) y luego se muestra con un `NIM_MODIFY`
   que lo identifica solo por GUID, con `hWnd = 0`. Ahora `shell32` guarda el GUID
   de cada icono y rellena `hWnd`/`uID` antes de pasarlo a la bandeja.
2. Wine solo sabía usar bandejas XEmbed, y COSMIC (como GNOME o KDE en Wayland)
   solo ofrece StatusNotifierItem por D-Bus. Un primer intento con el puente
   `xembedsniproxy` salió mal: su contenedor se veía como un cuadrado negro
   abajo a la derecha, y COSMIC no retira los iconos que una conexión registra
   en nombre de otra, así que cada arranque dejaba un icono muerto. Ahora
   `winex11` implementa `pNotifyIcon` (`systray_sni.c`): cada icono es un
   StatusNotifierItem con su propia conexión D-Bus, que él mismo registra y
   cierra al borrarse (COSMIC lo retira solo). Si la bandeja se reinicia, cada
   icono se vuelve a registrar (escucha `NameOwnerChanged` del watcher). Un hilo Unix atiende el bus; los
   clics despiertan al hilo de `explorer` con un `ClientMessage` X y este entrega
   a WhatsApp `WM_*BUTTON*`, `NIN_SELECT` y `WM_CONTEXTMENU` con el punto del clic.
3. El `shell32` del fork respondía `NIM_SETVERSION` sin avisar a la bandeja, que
   trataba el icono como de versión antigua y le pasaba a WhatsApp (0,0) como
   punto: el menú salía en la esquina. Ahora la versión también llega a la
   bandeja.
4. El menú salía en chino tradicional (y sin fuente CJK, como un cuadro vacío).
   WhatsApp lee sus textos con `ResourceLoader` de UWP, que en el fork resuelve
   el `.pri` con `include/wine/winrt_pri.h`. La búsqueda no traía calificador
   `Language`, todos los idiomas empataban y ganaba el primero del archivo
   (`ZH-TW`). Ahora, sin `Language` en el contexto, se usan los idiomas del
   usuario (`es-MX;es;en-US`), y la comparación sigue BCP-47: etiqueta exacta,
   luego idioma neutro (`ES`), luego otra región del mismo idioma.

Comprobado: el icono aparece en la bandeja de COSMIC; el clic derecho abre el
menú en el punto del clic con «Mostrar/ocultar ventana» y «Salir»; el izquierdo
oculta y vuelve a mostrar la ventana; al cerrar Wine el icono desaparece; al
reiniciar `com.system76.CosmicStatusNotifierWatcher.service` el icono vuelve.
Los iconos huérfanos que dejó el puente antiguo solo se van reiniciando ese
servicio (`systemctl --user restart com.system76.CosmicStatusNotifierWatcher`).

**Menú del icono: cuadro negro vacío (arreglado).** El applet de COSMIC no
llama a `ContextMenu` del `StatusNotifierItem`: lee el menú por
`com.canonical.dbusmenu` (`GetLayout`) y lo dibuja él. El icono anunciaba
`Menu = /NO_DBUSMENU`, así que COSMIC abría un menú sin elementos. Ahora
`systray_sni.c` exporta `/MenuBar` con `com.canonical.dbusmenu` (`GetLayout`,
`GetGroupProperties`, `GetProperty`, `Event`, `AboutToShow`). Para conocer el
menú, Wine le manda a la app el clic derecho de siempre, con la propiedad
`__wine_sni_menu` puesta en su ventana. Entonces `NtUserTrackPopupMenuEx`
(`win32u/menu.c`) no abre el menú: lo serializa (`id\tflags\ttexto`) en un
átomo global, `__wine_sni_menu_data`, y vuelve. Al elegir un elemento en COSMIC,
el mismo truco hace que `TrackPopupMenu` devuelva ese identificador
(`TPM_RETURNCMD`) o publique el `WM_COMMAND`. Comprobado por D-Bus: `GetLayout`
devuelve «Mostrar/ocultar ventana» y «Salir», y `Event clicked` sobre el
primero oculta y vuelve a mostrar la ventana.

**Lentitud: un bucle de composición sin pausa (arreglado).** En reposo, el
proceso GPU de Edge gastaba ~58 % de CPU y `wineserver` ~45 %. Con el
perfilador del servidor (ver abajo) se vio un solo hilo haciendo ~90 000
peticiones por segundo (`get_window_property` de `__wine_dcomp_captured_hwnd`
y `get_class_windows`). Era el hilo de composición de `dcomp` dentro del
proceso GPU de Chromium. Su destino es la ventana «capturada», cuyo contenido
se publica a WhatsApp en otro proceso. `composite_device()` se lo salta, así
que la versión compuesta del swapchain no se actualizaba, `sc_updated` seguía
siempre a `TRUE` y, como la marca de tiempo de la última composición tampoco
avanzaba, el bucle no esperaba nunca al vblank: ~100 000 vueltas por segundo.
Ahora cada pasada marca la hora aunque no componga, y el bucle va a la cadencia
del refresco. Medido tras el arreglo: GPU de Edge ~0,4 %, `wineserver` ~5 %,
y la página sigue a 60 fps (`requestAnimationFrame`).

Además, `wineserver` escribía en stderr, sin condición, una línea por cada
temporizador y operación de cola (SNT/TCB/FET/GMQ/STQ/CWQ): unos 40 MB en
9 minutos, desde un servidor de un solo hilo. Esas trazas solo salen ahora con
`debug_level > 1`.

*Perfilador del servidor:* `kill -HUP $(pgrep -x wineserver)` empieza a contar
peticiones por tipo y por hilo; un segundo `SIGHUP` imprime en el log
(`PROFILE …`) las más frecuentes, con el proceso de cada hilo. Sirve para
encontrar el próximo bucle que machaque al servidor.

**Una sola barra de título, con los botones de Windows (arreglado).** La
ventana tenía dos barras: la de COSMIC encima y debajo la de WhatsApp, que
tenía el icono y el título pero no los botones de minimizar, maximizar y
cerrar. WhatsApp es una ventana WinUI 3 (`WinUIDesktopWin32WindowClass`) que
extiende su contenido a la barra de título: quita el título con
`WM_NCCALCSIZE`, pinta la barra con XAML y deja la esquina derecha libre, porque
en Windows esos botones los dibuja el sistema (su `WM_NCHITTEST` responde
`HTMAXBUTTON` ahí). Ahora `winex11` (`caption.c`) detecta esas ventanas (clase
WinUI con `WS_CAPTION` y sin altura de título en el área no cliente):

- pide al gestor de ventanas que no las decore (`_MOTIF_WM_HINTS` sin
  decoraciones), así que desaparece la barra de COSMIC;
- pone encima una ventana X hija con −, □ (o el de restaurar si está
  maximizada) y ×, dibujados con suavizado al estilo de Windows 11: el fondo y
  la altura se copian de la barra de la app (se vuelven a medir tras los
  fotogramas), resaltan al pasar el ratón, la × se pone roja y los iconos se
  atenúan si la ventana no está activa; al pulsar mandan `SC_MINIMIZE`,
  `SC_MAXIMIZE`/`SC_RESTORE` o `SC_CLOSE`;
- añade bordes invisibles de 4 px que inician un redimensionado del gestor de
  ventanas (`_NET_WM_MOVERESIZE`), ocultos cuando está maximizada.

Arrastrar la ventana sigue siendo cosa de WhatsApp: su barra responde
`HTCAPTION`. Para volver a la barra del sistema:
`WINE_WINUI_SYSTEM_TITLEBAR=1`.

**Cierre al arrancar en `ApplicationDataCompositeValue` (arreglado).** Tras
una ejecución en segundo plano, WhatsApp guarda el estado de su «circuit
breaker» en un `ApplicationDataCompositeValue`, y desde entonces cada arranque
moría con `System.AccessViolationException`. El `PropertySet` de `wintypes`
respondía a la consulta `ITaggedImpl` de .NET ({5c13e51c-…}, con la que
`ComWrappers` reconoce sus propios objetos) como si fuera `IMapView`, y .NET
llamaba a un método que no existía. Ese IID estaba mal etiquetado como
`IMapView<String,IInspectable>`; ya no se responde.

**Nombre e icono en el dock (arreglado).** El fork pone como `WM_CLASS` el
nombre de la clase Win32 de la ventana, y en WhatsApp es
`WinUIDesktopWin32WindowClass`. Ningún `.desktop` lo reclamaba, así que COSMIC
mostraba una app genérica de Windows. Ahora `winex11` usa `WINE_WM_CLASS`, si
está definida, para todas las ventanas del proceso. `run` la fija a
`whatsapp-wine`, el mismo nombre que el lanzador que crea `desktop`
(`StartupWMClass=whatsapp-wine`, `Name=WhatsApp`), con el icono del paquete
(`Assets/AppList.targetsize-*_altform-unplated.png`) en `hicolor`.

**Revisión de otras funciones de escritorio:**

- Notificaciones: el fork ya las envía a `org.freedesktop.Notifications`
  (`twinapi.appcore`). Sin sesión iniciada no se han podido provocar.
- Cerrar la ventana: WhatsApp quita su icono y termina, pero al salir falla en
  `CoreMessagingXP.dll` (`e0464645`, después de un acceso a la dirección 0 en otro
  hilo). Pendiente; solo afecta al cierre.
- Arranque al iniciar sesión (`windows.startupTask` del manifiesto): Wine no lo
  traduce a un autostart de Linux.
- Errores sueltos en el registro: la clase COM `{daa52b27-8897-50af-ada5-c6c71bb64e17}`
  sin registrar (apareció durante los ciclos de maximizar, sin efecto visible) y
  clases WinRT ausentes (`InputHapticsManager`, `ProcessDiagnosticInfo`,
  `PlatformTelemetryRegistrationSettings`) que WhatsApp tolera.

Otros datos de esta sesión:

- WhatsApp arranca minimizado: su hilo de interfaz llama a
  `ShowWindow(SW_MINIMIZE)` antes de mostrarse (con `window.state=Normal`
  guardado). A veces se restaura solo con `SW_RESTORE`; si no,
  [`winrestore.exe`](wine-experiment/tools/winrestore.c).
- A veces Edge no arranca (no se abre el puerto 9222): es el bloqueo del lock del
  cargador ya anotado abajo. Reiniciar lo resuelve.
- Herramientas nuevas: [`tools/winshot.c`](wine-experiment/tools/winshot.c)
  (posición de una ventana y captura por GDI), [`tools/d3dred.c`](wine-experiment/tools/d3dred.c),
  [`tools/winprops.c`](wine-experiment/tools/winprops.c) (marcas dcomp, región y
  superficie publicada de las ventanas de Edge), [`tools/shmdump.c`](wine-experiment/tools/shmdump.c)
  (vuelca un fotograma publicado en memoria compartida a BMP).

### Fallo del motor de mensajería: arreglado

El fail-fast intermitente de `CoreMessagingXP` (`STATUS_INVALID_DEVICE_REQUEST`)
venía de peticiones síncronas que el **servidor** ALPC envía al cliente sin
id de mensaje: el fork no las registraba, así que la respuesta del cliente (id
0, 80 bytes de datos) "no contestaba a nada" y se rechazaba. En Windows el
kernel les asigna id al entregarlas. Arreglo en `server/alpc.c` (en el parche):
se asigna id solo a esas peticiones del servidor. Dos intentos más amplios
(aceptar y descartar la respuesta, o asignar id a todas las peticiones
síncronas) evitaban el cierre pero bloqueaban la app.

### Ojo con `/tmp`

La memoria compartida de Wine/Chromium vive en `/tmp/.wine-$UID`. Si los
procesos mueren a la fuerza (`wineserver -k`, `kill -9`) quedan archivos
huérfanos: tras muchas pruebas llegó a 4,6 GB y llenó la cuota de `/tmp`. El
script la vacía al terminar `run` si no queda Wine vivo.

### Otros bloqueos conocidos

- **Bloqueo del lock del cargador** en el proceso de Edge en algunas
  ejecuciones (`loader_section … blocked by …`), con el hilo dueño a punto de
  entrar en `CoInitializeEx`.
- **Cierre intermitente al arrancar** (2 de unas 60 ejecuciones): un hilo ALPC
  de CoreMessaging lanza `RaiseFailFastException` (`e0464645`, parámetro
  `d0000010`) antes de que arranque Edge. Volver a abrir WhatsApp lo evita.
  Otras veces WhatsApp enseña «Se produjo un error inesperado» porque WebView2
  no llegó a arrancar; «Reiniciar» o volver a abrirlo lo resuelve.

Nota: WhatsApp para Windows es la web `https://web.whatsapp.com/spin?subplatform=win_hybrid`
dentro de WebView2 más una carcasa nativa (VoIP, notificaciones). Sustituir el
Edge de Windows por un navegador de Linux exigiría reimplementar la API COM de
WebView2 como puente; sin la carcasa, el resultado equivale al cliente Electron.

### Otros pendientes

- **Idioma.** La interfaz sale en chino tradicional aunque el prefix está en
  `es-MX`: lo decide la resolución de recursos (MRT/PRI) del WinAppSDK o
  `Windows.Globalization` del fork, no la configuración regional.
- **Upstream:** que `wined3d` no cree la ventana auxiliar GL dentro de
  `CreateDXGIFactory`, para no depender del renderer Vulkan.

### Notas

- `wineboot` intenta un paso `Wow64Install` con `syswow64\rundll32.exe`
  (`c0000135`) porque el build es solo x86_64; es inofensivo.
- El prefix por defecto del fork trae una entrada `AppModel` de la Store que apunta
  a una ruta de la máquina del autor; no afecta.
- Artefactos en `~/.local/share/whatsapp-wine/` (`build/src` con el parche
  aplicado, `wine-alpc/`, `prefix/`, `app/`, `runtime/`, `pkgs/`, logs `run*.log`).
