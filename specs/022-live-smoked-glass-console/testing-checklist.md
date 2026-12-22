# Testing Checklist — Spec 022: Consola en Vivo Smoked-Glass

**Estado:** Certificada por QA (21/21 PASA)  
**Especificación:** [spec.md](spec.md)  
**Plan Técnico:** [plan.md](plan.md)  
**Tareas:** [tasks.md](tasks.md)

---

## 1. Guía de Ejecución para el Tester (`sdd-qa`)

- **Objetivo:** Certificar E2E todos los criterios de aceptación (`CA-00` a `CA-12`) y pruebas de estrés, seguridad XSS, portapapeles Win32 y casos límite (`PF-01` a `PF-08`) en ventanas PyWebView reales sin mocks ciegos en frontend.
- **Entorno y Convenciones (`ENVIRONMENT.md`):**
  - Terminal de referencia para usuario: **Git Bash**. Intérprete: `./.venv/Scripts/python.exe`.
  - Prohibido usar `tasklist` (usar `Get-Process`). Prohibido usar `pytest`/`unittest`. Prohibido hacer `git commit`.
  - Antes y después de lanzar `core.py`, limpiar procesos previos por el Mutex Win32:
    ```bash
    taskkill //F //IM pythonw.exe 2>/dev/null || true; taskkill //F //IM python.exe 2>/dev/null || true
    ```
  - Toda prueba que lance `core.py` debe usar `NotificationTimeoutSeconds` (`30–60s`) y bloque `try/finally` para no dejar procesos zombi.
  - Al finalizar, eliminar cualquier archivo temporal en `scratch/` o `%TEMP%` y validar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.

---

## 2. Paso 1 Obligatorio — Auditoría Base (`CA-00`)

- [x] **CA-00: Verificación integral `qa_baseline.py --all --strict-tray --strict-reqs` (RF-12, RNF-1, RNF-4)**
  - **Condición de prueba:** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`.
  - **Comportamiento esperado:** `[PASS] compile`, `[PASS] static`, `[PASS] git`, `[PASS] resources`, `VEREDICTO: PASS`; `tray_manager.py` y `requirements.txt` intactos; `0.0 MB` VRAM en RTX 2060.
  - **Pasa / Falla:** **PASA** si retorna código `0` y `VEREDICTO: PASS`. **FALLA** ante cualquier error o diff prohibido.

---

## 3. Checklist de Criterios de Aceptación (`CA-01` a `CA-12`)

- [x] **CA-01: Activación desde panel modular `⚙` y repliegue automático (RF-1, RF-12)**
  - **Condición de prueba:** En PyWebView real, abrir panel `⚙`, verificar altura `196 px` (`scrollHeight <= clientHeight`) y presencia de `#btn-open-live-console` junto a las 2 ranuras `Próximamente` restantes (`Volumen de voz`, `Repetir audio`); hacer clic en `#btn-open-live-console`.
  - **Comportamiento esperado:** El panel `⚙` se repliega automáticamente (`is_settings_open == False`, Dock vuelve a `339 px` lógicos), `expanded_window` se hace visible en modo consola, y las 2 ranuras `Próximamente` restantes permanecen inertes.
  - **Pasa / Falla:** **PASA** si abre la Consola, repliega `⚙` y conserva `196 px` sin desborde. **FALLA** en caso contrario.

- [x] **CA-02: Captura continua en RAM desde el arranque incluso con `stdout`/`stderr` en `None` (RF-2)**
  - **Condición de prueba:** Probar `LiveConsoleBuffer` + `_StreamTee` + `_ConsoleLogHandler` simulando `sys.stdout = None` y `sys.stderr = None` (modo `pythonw.exe`), emitiendo líneas `INFO`, `WARNING` y `ERROR` por `print()` y `logging`.
  - **Comportamiento esperado:** Todas las entradas quedan registradas en RAM con hora `HH:MM:SS` y severidad correcta (`<= 400` entradas), sin lanzar `AttributeError` y sin alterar ni duplicar `logs/akai.log`.
  - **Pasa / Falla:** **PASA** si captura los 3 niveles con streams en `None` y sin errores. **FALLA** si falla o corrompe logs.

- [x] **CA-03: Reutilización de `expanded_window`, arrastre/resize Win32 y `.dock-deep-focus` (RF-3)**
  - **Condición de prueba:** Contar ventanas PyWebView (`webview.windows`) antes y después de abrir la Consola; validar presencia/funcionamiento de `#drag-handle`, `.resize-handle` (8 bordes) y `setDeepFocus(true)` en `expanded_window`.
  - **Comportamiento esperado:** `len(webview.windows) == 2` (`0` ventanas WebView2 nuevas), arrastre y redimensionamiento operativos, y `.dock-deep-focus` oscurece a `#020102` con borde carmesí.
  - **Pasa / Falla:** **PASA** si reutiliza `expanded_window` al 100%. **FALLA** si crea una 3.ª ventana o rompe arrastre/resize.

- [x] **CA-04: Renderizado en vivo, diferenciación cromática y latencia `≤ 250 ms` / `≤ 200 ms` (RF-4, RNF-2)**
  - **Condición de prueba:** Medir tiempo de apertura con 400 líneas pre-cargadas en RAM y luego emitir nuevas líneas `INFO`, `WARNING` y `ERROR` midiendo tiempo hasta aparición en `#console-log-list` junto con estilos computados y `user-select: text`.
  - **Comportamiento esperado:** Apertura `<= 250 ms`, llegada en vivo `<= 200 ms`, severidades diferenciadas visualmente y texto seleccionable.
  - **Pasa / Falla:** **PASA** si cumple latencias y diferenciación. **FALLA** si excede tiempos o no diferencia niveles.

- [x] **CA-05: Auto-scroll inteligente y botón `↓ Ir al final` (RF-5)**
  - **Condición de prueba:** Estando abajo, emitir un nuevo log y comprobar `scrollTop` pegado al fondo; luego desplazar `#console-scroll-area` hacia arriba (`scrollTop = 0`), emitir otro log y verificar que `scrollTop` no salta y aparece `#btn-console-jump-bottom`; finalmente pulsar `#btn-console-jump-bottom`.
  - **Comportamiento esperado:** Pausa al subir, muestra el botón y al pulsarlo vuelve al fondo reanudando auto-scroll.
  - **Pasa / Falla:** **PASA** si respeta los tres estados. **FALLA** si roba el scroll al leer arriba o no reanuda.

- [x] **CA-06: Filtro rápido `Todos` vs `Avisos y errores` sin pérdida de historial (RF-6)**
  - **Condición de prueba:** Con entradas mixtas (`INFO`, `WARNING`, `ERROR`), pulsar `#btn-filter-warn` y luego volver a `#btn-filter-all`.
  - **Comportamiento esperado:** En `Avisos`, solo son visibles filas `WARNING` y `ERROR`; al volver a `Todos`, reaparecen todas las filas `INFO` intactas en orden cronológico.
  - **Pasa / Falla:** **PASA** si filtra y restaura sin pérdida. **FALLA** si borra entradas o mezcla niveles.

- [x] **CA-07: Copiado al portapapeles respetando filtro + feedback `"Copiado"` (RF-7)**
  - **Condición de prueba:** Con filtro `Avisos` activo (y luego con `Todos`), pulsar `#btn-console-copy`, leer el portapapeles real de Windows (`OpenClipboard`/`CF_UNICODETEXT`) y medir la etiqueta del botón.
  - **Comportamiento esperado:** El portapapeles contiene exactamente las líneas visibles del filtro activo en texto plano legible, y el botón muestra `"Copiado"` regresando a `"Copiar"` tras ~1.5s.
  - **Pasa / Falla:** **PASA** si el texto en portapapeles coincide y el feedback aparece/revierte. **FALLA** en caso contrario.

- [x] **CA-08: Botón `Reiniciar` con confirmación en 2 clics durante 3 segundos (RF-8)**
  - **Condición de prueba:** En sesión de prueba con `restart_akai` interceptado en memoria para no terminar el harness, pulsar `#btn-console-restart` 1 vez y esperar >3.1s (verificando que NO se llamó reinicio y el botón volvió a `"Reiniciar"`); luego pulsar 2 veces seguidas dentro de 3s.
  - **Comportamiento esperado:** 1er clic muestra `"¿Confirmar?"` sin reiniciar y revierte tras 3s; 2do clic dentro de la ventana invoca `restart_akai_from_ui()` una única vez.
  - **Pasa / Falla:** **PASA** si el flujo de 2 clics y timeout de 3s es exacto. **FALLA** si reinicia al 1er clic o no revierte.

- [x] **CA-09: Convivencia no intrusiva con contenido nuevo y conmutador `Consola`/`Contenido` (RF-9)**
  - **Condición de prueba:** Con la Consola abierta (`hasContent=false`), simular llegada de nueva respuesta visual (`current_left_module_html` + `setHasContentAvailable(true)`); comprobar que la Consola sigue visible, luego pulsar `#btn-mode-content` y volver con `#btn-mode-console`.
  - **Comportamiento esperado:** La Consola no se cierra ni se sobreescribe sola al llegar contenido; el botón `Contenido` se habilita y permite alternar limpiamente entre el HTML del asistente y la Consola viva.
  - **Pasa / Falla:** **PASA** si conviven sin interrupción y conmutan en ambos sentidos. **FALLA** si sobrescribe la consola o pierde el contenido.

- [x] **CA-10: Cierre con `↘` y tecla `Escape` sin matar Akai (RF-10)**
  - **Condición de prueba:** Con foco en la Consola en vivo (`expanded_window`), enviar `WM_KEYDOWN VK_ESCAPE` a `Chrome_RenderWidgetHostHWND`; comprobar que `expanded_window` se oculta, la app sigue viva, el historial sigue en RAM y `#preview-module` reaparece en Dock si había contenido; probar también `#btn-collapse` (`↘`).
  - **Comportamiento esperado:** Ni `Escape` en Consola ni `↘` invocan `close_all()`; ambos guardan geometría de `expanded_window` y cierran únicamente la Consola.
  - **Pasa / Falla:** **PASA** si cierra solo la Consola y preserva Akai viva. **FALLA** si mata la aplicación.

- [x] **CA-11: Ocultamiento automático en Modo Mini y Standby preservando historial en RAM (RF-11)**
  - **Condición de prueba:** Con la Consola abierta, ejecutar `minimize_to_mini()` y luego restaurar y abrir Consola; repetir con `request_standby()`/`standby_completed()` y despertar.
  - **Comportamiento esperado:** Tanto en Modo Mini como en Standby, `expanded_window` se oculta, `live_console_buffer._ui_active` pasa a `False`, y al reabrir la Consola el historial previo en RAM sigue disponible.
  - **Pasa / Falla:** **PASA** si oculta y detiene streaming UI conservando el búfer. **FALLA** en caso contrario.

- [x] **CA-12: Preservación de Bandeja del Sistema y cierre limpio (`CA-12`) (RF-12)**
  - **Condición de prueba:** Cerrar instancias de prueba y ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.
  - **Comportamiento esperado:** `VEREDICTO: PASS`, `tray_manager.py` y `requirements.txt` con diff vacío, `0` procesos zombi y `scratch/` vacío.
  - **Pasa / Falla:** **PASA** si todo pasa en verde. **FALLA** si queda algún residuo o diff prohibido.

---

## 4. Pruebas de Estrés, Seguridad y Casos Límite (`PF-01` a `PF-08`)

- [x] **PF-01: Ráfaga intensa de 200+ logs en < 200 ms (CL-1, RNF-1)**
  - **Condición de prueba:** Emitir 250 líneas en bucle apretado con la Consola abierta y medir tamaño del búfer, memoria estimada del búfer y respuesta del DOM.
  - **Comportamiento esperado:** `len(entries) == 400`, memoria de cadenas en RAM `< 256 KB`, DOM acotado en `<= 400` filas y UI sin congelarse.
  - **Pasa / Falla:** **PASA** si mantiene cotas y fluidez. **FALLA** si desborda 400 o supera 256 KB.

- [x] **PF-02: Estado vacío en filtro `Avisos y errores` (CL-2)**
  - **Condición de prueba:** Cargar solo entradas `INFO` y activar filtro `Avisos`.
  - **Comportamiento esperado:** `#console-empty-state` visible con mensaje claro (`"Sin avisos ni errores registrados en esta sesión."`) y cero errores JS.
  - **Pasa / Falla:** **PASA** si muestra estado vacío limpio. **FALLA** si queda en blanco o lanza error.

- [x] **PF-03: Seguridad anti-inyección HTML / XSS (RNF-3)**
  - **Condición de prueba:** Emitir `<img src=x onerror="window.__xss_hit=1"><script>window.__xss_hit=2</script>` hacia el log y renderizarlo en la Consola.
  - **Comportamiento esperado:** Se muestra literalmente como texto en la fila y `window.__xss_hit === undefined`.
  - **Pasa / Falla:** **PASA** si `window.__xss_hit === undefined` y el texto se ve literal. **FALLA** si ejecuta HTML/JS.

- [x] **PF-04: Guardia anti-recursión ante fallo de `evaluate_js` (CL-3, RNF-5)**
  - **Condición de prueba:** Simular excepción dentro de `expanded_window.evaluate_js` durante `_flush_pending_to_ui()` con la Consola activa.
  - **Comportamiento esperado:** La excepción se absorbe silenciosamente, no entra en recursión infinita ni cierra la app.
  - **Pasa / Falla:** **PASA** si no hay recursión ni crash. **FALLA** si cuelga o genera `RecursionError`.

- [x] **PF-05: Apertura de Consola cuando `expanded_window` ya estaba en modo Contenido (CL-4)**
  - **Condición de prueba:** Abrir `expanded_window` con `expand_to_large()` mostrando contenido HTML, luego abrir panel `⚙` y pulsar `#btn-open-live-console`.
  - **Comportamiento esperado:** La misma ventana cambia limpiamente a Consola sin parpadear, repliega `⚙`, y permite volver a Contenido mediante `#btn-mode-content`.
  - **Pasa / Falla:** **PASA** si cambia de modo limpiamente conservando el contenido. **FALLA** si pierde contenido o falla la transición.

- [x] **PF-06: Caracteres especiales, rutas Unicode, JSON y emojis (CL-5)**
  - **Condición de prueba:** Registrar rutas con `’` (`U+2019`), espacios, JSON con llaves/comillas, trazas multilínea y emojis (`🚀✅`), renderizar y copiar al portapapeles.
  - **Comportamiento esperado:** Renderizado fiel y texto copiado al portapapeles Win32 idéntico carácter a carácter.
  - **Pasa / Falla:** **PASA** si no trunca ni corrompe Unicode. **FALLA** si hay mojibake o pérdida.

- [x] **PF-07: Auditoría Zero-Bloatware — Cero timers y `0.0 MB` VRAM (RNF-1)**
  - **Condición de prueba:** Inspeccionar `expanded.js`/`app.js` verificando `0` `setInterval`, comprobar `_flush_timer is None` con consola cerrada y medir VRAM en `nvidia-smi` y CPU en reposo.
  - **Comportamiento esperado:** `0` `setInterval`, `0` timers activos con consola cerrada y `0.0 MB` VRAM asignada a Python/Akai.
  - **Pasa / Falla:** **PASA** si cumple Zero-Bloatware. **FALLA** si existe polling o consumo extra.

- [x] **PF-08: Limpieza de árbol Git (`git status --short`)**
  - **Condición de prueba:** Ejecutar `git status --short` al concluir las pruebas.
  - **Comportamiento esperado:** Únicamente los 7 archivos de Spec 022 (`core.py`, `index.html`, `styles.css`, `app.js`, `expanded.html`, `expanded.css`, `expanded.js`) más `specs/022-live-smoked-glass-console/`.
  - **Pasa / Falla:** **PASA** si no hay archivos extra ni temporales. **FALLA** si existe contaminación.
