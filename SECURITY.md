# Seguridad
* Reportes: abre un issue privado con el detalle.
* Nunca compartas tu sesión: está en el prefix de Wine
  (`~/.local/share/whatsapp-wine/prefix`).
* El puerto de DevTools de Chromium (9222) va cerrado por defecto; solo se abre con
  `WA_DEBUG=1` (ver README).
* El sandbox de Chromium no funciona bajo Wine (`--no-sandbox`).
