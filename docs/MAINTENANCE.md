# Cómo mantener el proyecto vivo

## Qué se rompe y dónde mirar

* **Nueva versión de WhatsApp en Microsoft Store.** `setup-ultimate-sync.sh fetch`
  baja siempre la última. Si deja de arrancar, compara con la anterior en
  `~/.local/share/whatsapp-wine/run-*.log` y mira `docs/WINE.md`.
* **Nuevo WebView2.** Se instala a mano (`install.sh <cab>`); si una versión falla,
  vuelve a la anterior.
* **El fork de Wine avanza.** `FORK_COMMIT` en `setup-ultimate-sync.sh` fija el
  commit sobre el que aplica el parche. Para subir de versión: compila el commit
  nuevo, aplica el parche, resuelve conflictos y regenera el parche.
* **Lentitud.** `kill -HUP $(pgrep -x wineserver)` dos veces deja en el log
  (`PROFILE …`) qué hilos y peticiones cargan al servidor.

## Regenerar el parche

```bash
cd ~/.local/share/whatsapp-wine/build/src
git add -N <ficheros nuevos>
git diff -- <ficheros tocados> > ~/Proyectos/whatsapp-linux/docs/wine-experiment/ultimate-sync-whatsapp.patch
git apply --check --reverse ~/Proyectos/whatsapp-linux/docs/wine-experiment/ultimate-sync-whatsapp.patch
```

## Issues

* Apunta a `docs/WINE.md` en cada issue «no arranca»: casi siempre el log dice en
  qué capa (ALPC, composición, WebView2) se paró.
