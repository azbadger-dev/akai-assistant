# Hotfix HF-019: Eliminación de Cuadros Opacos (Gris/Blanco) en Transparencia DWM/WebView2 y Calibración de Vértices del Mini-Visualizador

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-08
- **Archivos Afectados:** `src/backend/core.py`, `src/frontend/visualizer.js`
- **Área:** Backend / Frontend (Win32 DWM + WebView2 + Three.js)

## 1. Síntoma o Requisito Express
1. Tras cerrar la Spec 029, reaparecen intermitentemente rectángulos opacos cubriendo el área transparente alrededor del Dock (`514 × 580`, color `#202020` gris oscuro sin recorte de región) y del Mini-Visualizador (`120 × 120`, color `#FFFFFF` blanco puro).
2. En el Mini-Visualizador (`88 × 88`), la malla icosaédrica (`detail = 3`, `320` caras) se percibe demasiado gruesa/low-poly frente al Dock (`210 × 210`, `detail = 16`, `5,780` caras); se requiere aumentar sus vértices y reducir proporcionalmente el tamaño de los triángulos/puntos para igualar visualmente la densidad del modo desplegado sin sobrecargar el canvas pequeño.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. **Mica `#202020` vía `UserPreferenceChanged`:** `BrowserForm` de `pywebview` (`winforms.py`) suscribe `SystemEvents.UserPreferenceChanged += self.on_system_theme_changed`, invocando `DwmSetWindowAttribute(hwnd, 38, 2)` (`DWMSBT_MAINWINDOW` = gris Mica `#202020`) ante eventos de sistema/pantalla/tema. Al introducir `_dwm_initialized_hwnds` en Spec 029, `configure_window_transparency(window)` omitía re-aplicar `DWMSBT_NONE (1)`, `DwmExtendFrameIntoClientArea(-1)` y `DefaultBackgroundColor` en subsecuentes `set_window_visible(..., True)` o cambios de tamaño (`Dock <-> Mini`).
  2. **Cuadro blanco `#FFFFFF` y thrashing `WS_EX_LAYERED`:** `WebView2.BackColor` heredaba `Color [Control]` y `pywebview` inicializa `DefaultBackgroundColor = Color.Transparent` (`A=0, R=255, G=255, B=255` blanco transparente). Además, `set_window_visible()` alternaba `form.Opacity = 0.0 <-> 1.0` en cada Standby/Wake (agregando y quitando `WS_EX_LAYERED`), lo que junto al redimensionamiento `SetBounds` entre `514×580` y `120×120` desestabilizaba la composición DirectComposition/DWM de WebView2 y desincronizaba `SetWindowRgn`.
  3. **Proporción de malla Mini (`88 / 210 = 0.419`):** `detail = 3` (`4` segmentos/arista) daba triángulos ~1.78× más grandes en pantalla que `detail = 16` (`17` segmentos/arista en `210 px`). Con `detail = 6` (`7` segmentos/arista, `980` caras, razón `7/17 = 0.412 ≈ 88/210`), la densidad visual de malla es equivalente 1:1 al Dock desplegado siendo ~83% más ligera.
- **Intervención:**
  1. En `src/backend/core.py`:
     - Configurar `WEBVIEW2_DEFAULT_BACKGROUND_COLOR="0x00000000"`, desacoplar `SystemEvents.UserPreferenceChanged -= form.on_system_theme_changed` e instalar subclasificación `WndProc` 64-bit (`_install_dwm_wndproc`) para autocurar transparencia ante `WM_DWMCOMPOSITIONCHANGED`, `WM_THEMECHANGED` y `WM_DISPLAYCHANGE`.
     - Fijar también `form.browser.webview.BackColor = Color.Black` junto a `form.BackColor = Color.Black` y `DefaultBackgroundColor = Color.FromArgb(0, 0, 0, 0)`.
     - En transiciones con cambio de tamaño (`Dock <-> Mini`) o visibilidad (`set_window_visible(..., True)`), ejecutar desmontaje/remontaje limpio del visual DWM (`form.Hide() -> SetBounds() -> form.Show() + SWP_FRAMECHANGED + DeleteTab` mientras el DOM sigue en `opacity: 0` con `.mini-pre-spring`/`.dock-pre-spring`), forzar `recommit_webview=True` sobre `_coreWebView2Controller` (`NotifyParentWindowPositionChanged()` + toggle `Color.Black -> Color.FromArgb(0, 0, 0, 0)` para evitar caché COM en WebView2 `158.0`) y sincronizar post-resize (`0.08s` / `0.22s`) vía `_schedule_post_resize_dwm_sync()`, manteniendo `0` llamadas DWM en toggles CSS internos (`Settings`/`Preview`).
     - Evitar alternar `form.Opacity = 0.0 <-> 1.0` tras el arranque (mantener `Opacity = 1.0` estable después de `form.Hide()` inicial), re-sincronizar `update_dock_hit_region()` tras `form.Show()` y llamar `NotifyParentWindowPositionChanged()` al finalizar `_drag_mini_thread()`.
  2. En `src/frontend/visualizer.js`:
     - En `setMiniMode(true)`, ajustar `THREE.IcosahedronGeometry(this.baseRadius, 6)` (`980` caras, proporción `7/17 = 0.412` equivalente a `88/210`) y calibrar `this.pointsMaterial.size = 0.095` para nodos nítidos sin empastado.

## 3. Tareas Atómicas
- [x] T1: Endurecer transparencia DWM/WebView2 y sincronización `SetWindowRgn` en `src/backend/core.py`.
- [x] T2: Calibrar densidad proporcional de malla (`detail = 6`, `pointsMaterial.size = 0.095`) en `src/frontend/visualizer.js`.
- [x] T3: Auditoría técnica (`qa_baseline.py --all --strict-tray --strict-reqs`) y verificación funcional/visual.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] Validación empírica en tiempo de ejecución: `DWMWA_SYSTEMBACKDROP_TYPE == 1`, `DefaultBackgroundColor == (0,0,0,0)`, `WebView2.BackColor == Black`, handler `UserPreferenceChanged` desacoplado, `SetWindowRgn` activo tras `Show()` y tras `Dock <-> Mini`, cero cuadros opacos `#202020`/`#FFFFFF`.
- [x] Mini-Visualizador `88×88` renderiza con `detail = 6` (`980` caras / `2940` vértices no indexados) sin regresión de FPS ni artefactos WebGL.
- [x] Cero excepciones o trazas de error nuevas en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
