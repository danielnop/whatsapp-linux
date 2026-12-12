# WhatsApp Linux

<p align="center">
  <b>🇬🇧 English</b> · <a href="README.es.md">🇪🇸 Español</a>
</p>

The **official WhatsApp for Windows** client (WinUI 3 + WebView2) running on Linux
under a patched Wine. It is not a WhatsApp Web wrapper: it is the Microsoft Store app
itself, downloaded from Microsoft and run with Wine.

> ⚠️ Not affiliated with Meta. WhatsApp is a trademark of Meta Platforms, Inc.
> Experimental: see the known issues below.

## What works

* The WinUI 3 window with WhatsApp Web inside WebView2 (Edge's Chromium).
* WhatsApp's own title bar, with minimize / maximize / close buttons drawn by Wine.
* Tray icon as a native StatusNotifierItem, with its menu
  (*Show/hide window*, *Quit*) exported over `dbusmenu` (COSMIC, KDE, …).
* Launcher and dock entry named **WhatsApp**, with the app's own icon.
* Idle CPU close to zero (see `docs/WINE.md` for the fixed composition loop).

Tested on CachyOS with COSMIC (Wayland + Xwayland).

## Installation

Everything goes to your home folder; no root needed.

1. Download the **WebView2 Fixed Version runtime** (x64 `.cab`) from
   <https://developer.microsoft.com/microsoft-edge/webview2/>. Microsoft requires
   you to accept its license, so this step is manual.
2. Run the installer:

```bash
git clone https://github.com/danielnop/whatsapp-linux.git
cd whatsapp-linux
./install.sh ~/Downloads/Microsoft.WebView2.FixedVersionRuntime.*.x64.cab
```

The installer runs these steps and skips any that are already done:

1. mingw-w64 in `~/.local/mingw`.
2. Clones the [`wine-ultimate`](https://github.com/ZhymabekRoman/wine-ultimate) fork
   (`ultimate-sync` branch, pinned commit), applies
   `docs/wine-experiment/ultimate-sync-whatsapp.patch` and builds it. This takes 1–2 h.
3. Downloads the official WhatsApp MSIX from the Microsoft Store (FE3).
4. Creates the Wine prefix and registers the packages.
5. Installs WebView2.
6. Creates the **WhatsApp** launcher.

You need Wine's build dependencies (gcc, flex, bison, autoconf, X11, Vulkan, FreeType,
D-Bus headers…) plus `git`, `curl`, `python3` and `7z`.

Uninstall:

```bash
./install.sh --uninstall          # launcher only
./install.sh --uninstall --all    # also Wine, the prefix and the app
```

## Known issues

* About 2 in 60 launches fail at startup: either the app closes, or it shows
  *"An unexpected error occurred"* because WebView2 did not start. Open it again.
* Notifications are wired to `org.freedesktop.Notifications` but have not been
  checked with a logged-in session.
* Logs: `~/.local/share/whatsapp-wine/run-*.log` (the last few are kept).
* `WA_DEBUG=1 docs/wine-experiment/setup-ultimate-sync.sh browser_args` turns on
  Chromium's DevTools port (9222). It is off by default because any local program
  could control your session through it.

## How it works

[`docs/WINE.md`](docs/WINE.md) is the full log of the experiment: ALPC/CoreMessaging,
lifted composition, the DComp bridge between WinUI and Chromium, the title bar, the
tray and the performance fixes. [`docs/ALPC.md`](docs/ALPC.md) covers the ALPC part.

## License

MIT for this repository's scripts and patches — see [`LICENSE`](LICENSE). WhatsApp,
WebView2 and the Windows App SDK are downloaded from Microsoft under their own terms.

<p align="center">
  <b>🇬🇧 English</b> · <a href="README.es.md">🇪🇸 Español</a>
</p>
