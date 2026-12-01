# Tareas — Spec 022: Consola en Vivo Smoked-Glass

**Plan Técnico:** [plan.md](plan.md)  
**Especificación:** [spec.md](spec.md)

- [x] **T1. Implementar motor de captura en RAM (`LiveConsoleBuffer`, `_StreamTee`, `_ConsoleLogHandler`) en `src/backend/core.py`.** RF-2, RNF-1, RNF-2, RNF-5, CL-1, CL-3
  - Hecho cuando: la captura intercepta `sys.stdout` (incluso si es `None`), `sys.stderr` y `logging` en un `deque(maxlen=400)` con truncamiento defensivo, deduplicación ligera, coalescing batch de 50 ms activo solo cuando la UI de consola está abierta, y guardia anti-recursión `threading.local` sin afectar `logs/akai.log`.

- [x] **T2. Implementar modo dual de `expanded_window` y métodos IPC en `AkaiApi` (`src/backend/core.py`).** RF-1, RF-3, RF-7, RF-8, RF-9, CL-4, CL-5
  - Hecho cuando: `AkaiApi` expone `open_live_console()`, `switch_expanded_mode()`, `get_console_logs()`, `copy_text_to_clipboard()` (Win32 `CF_UNICODETEXT` Unicode) y `restart_akai_from_ui()`, reutilizando `expanded_window` vía `_show_expanded_window()` sin crear nuevas ventanas.

- [x] **T3. Integrar convivencia no intrusiva y limpieza de ciclo de vida en `src/backend/core.py`.** RF-9, RF-10, RF-11, RNF-1
  - Hecho cuando: nuevas respuestas en `on_command_detected()` no reemplazan la consola abierta (habilitan `setHasContentAvailable(true)`), `expand_to_large()` fuerza modo contenido, y `collapse_to_dock()`, `minimize_to_mini()`, `request_standby()`, `standby_completed()` y standby verbal desactivan el streaming UI (`set_ui_active(False)`) conservando el búfer en RAM.

- [x] **T4. Activar botón `Consola en vivo` en el panel modular (`src/frontend/index.html`, `styles.css`, `app.js`).** RF-1, RF-12, RNF-4
  - Hecho cuando: `#btn-open-live-console` reemplaza a `#slot-live-console` manteniendo `196 px` exactos en `#settings-module` sin overflow, conserva `#slot-voice-volume` y `#slot-voice-replay` como `Próximamente`, y al pulsarlo repliega el panel `⚙` y llama `open_live_console()`.

- [x] **T5. Maquetar y estilizar Modo Consola *Smoked-Glass* en `src/frontend/expanded.html` y `src/frontend/expanded.css`.** RF-3, RF-4, RF-5, RF-6, RF-8, RNF-4
  - Hecho cuando: `expanded_window` muestra barra superior dual (`Consola`/`Contenido`, filtro `Todos`/`Avisos`, `Copiar`, `Reiniciar`), listado monoespaciado `#console-view` con diferenciación `INFO`/`WARN`/`ERROR`, estado vacío, botón flotante `↓ Ir al final` y compatibilidad `.dock-deep-focus` en CSS nativo.

- [x] **T6. Implementar controlador interactivo de la Consola en `src/frontend/expanded.js`.** RF-4..RF-10, RNF-1..RNF-5, CL-1..CL-5
  - Hecho cuando: `enterConsoleMode`, `enterContentMode`, `appendConsoleEntries` (solo `textContent` anti-XSS), `setHasContentAvailable`, auto-scroll inteligente, filtro en vivo, copia con feedback `"Copiado"` (1.5s), botón `Reiniciar` con confirmación en 2 clics (3s) y `Escape` cerrando solo la Consola funcionan sin `setInterval`.

- [x] **T7. Verificación de línea base y prueba en vivo en PyWebView.** RF-12, RNF-1..RNF-5
  - Hecho cuando: `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies` pasa con `VEREDICTO: PASS` (`tray_manager.py` y `requirements.txt` intactos) y la prueba manual en ventana PyWebView confirma apertura, logs en vivo, filtro, copia, conmutador y cierre limpio.
