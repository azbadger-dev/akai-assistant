# Testing Checklist — Spec 021: Panel de Configuración Modular en el Dock Compacto

**Estado:** Certificada por QA (21/21 PASA)  
**Especificación:** [spec.md](spec.md)  
**Plan Técnico:** [plan.md](plan.md)  
**Tareas:** [tasks.md](tasks.md)

---

## 1. Guía de Ejecución para el Tester (`sdd-qa`)

- **Objetivo:** Certificar E2E todos los criterios de aceptación (`CA-00` a `CA-12`) y pruebas de estrés, geometría Win32, multi-DPI y casos límite (`PF-01` a `PF-08`) en ventanas PyWebView reales sin mocks ciegos en frontend.
- **Entorno y Convenciones (`ENVIRONMENT.md`):**
  - Terminal de referencia para usuario: **Git Bash**. Intérprete: `./.venv/Scripts/python.exe`.
  - Prohibido usar `tasklist` (usar `Get-Process`). Prohibido usar `pytest`/`unittest`. Prohibido hacer `git commit`.
  - Antes y después de lanzar `core.py`, limpiar procesos previos por el Mutex Win32:
    ```bash
    taskkill //F //IM pythonw.exe 2>/dev/null || true; taskkill //F //IM python.exe 2>/dev/null || true
    ```
  - Toda prueba que lance `core.py` debe usar `NotificationTimeoutSeconds` (`30–60s`) y bloque `try/finally` para no dejar procesos zombi.
  - Al finalizar, eliminar cualquier archivo temporal creado en `scratch/` o `%TEMP%` y verificar `tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.

---

## 2. Paso 1 Obligatorio — Auditoría Base (`CA-00`)

- [x] **CA-00: Verificación integral `qa_baseline.py --all --strict-tray --strict-reqs` (RF-11, RNF-1, RNF-4)**
  - **Condición de prueba:** Con todas las instancias previas de Akai cerradas, ejecutar:
    `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs`
  - **Comportamiento esperado:**
    - `[PASS] compile`, `[PASS] static`, `[PASS] git`, `[PASS] resources`, `VEREDICTO: PASS`.
    - `src/backend/tray_manager.py` y `requirements.txt` tienen `git diff` completamente vacío.
    - 0 MB de VRAM en la RTX 2060 asignados a Python/Akai.
  - **Pasa / Falla:** **PASA** si el comando retorna código `0` y `VEREDICTO: PASS`. **FALLA** ante cualquier error o diff no autorizado.

---

## 3. Checklist de Criterios de Aceptación (`CA-01` a `CA-12`)

- [x] **CA-01: Botón de engranaje (`⚙`) visible y simétrico en `#visualizer-module` (RF-1)**
  - **Condición de prueba:** Despertar el Dock Compacto en PyWebView real e inspeccionar `#btn-settings-dock` respecto a `#btn-minimize-dock` (`—`) y `#btn-close-dock` (`✕`).
  - **Comportamiento esperado:** Tamaño `28×28 px`, posición superior izquierda (`top: 10px; left: 10px;`), estética `.btn-dock-action` coherente y sin solapar el orbe 3D ni los botones derechos.
  - **Pasa / Falla:** **PASA** si cumple dimensiones, alineación y contraste visual. **FALLA** si está desalineado, ausente o con estilos rotos.

- [x] **CA-02: Ocultamiento del botón `⚙` y cierre en Modo Mini (RF-2, RF-10)**
  - **Condición de prueba:** Abrir el panel modular con `⚙`, luego pulsar minimizar (`—`) para entrar a Modo Mini (`88×88 px`).
  - **Comportamiento esperado:** El panel modular se cierra, la ventana pasa limpiamente a `120×120 px` lógicos (`88×88` visual) y `#btn-settings-dock` queda completamente oculto. Al hacer clic en el Mini-Visualizador para restaurar el Dock, el panel reaparece replegado (`339 px` de alto lógico).
  - **Pasa / Falla:** **PASA** si el panel no queda abierto ni el botón `⚙` visible en Modo Mini, y restaura replegado. **FALLA** en caso contrario.

- [x] **CA-03: Alternancia de despliegue/repliegue y estado activo del botón `⚙` (RF-3, RNF-2)**
  - **Condición de prueba:** Pulsar `#btn-settings-dock` para abrir y volver a pulsar para cerrar.
  - **Comportamiento esperado:** Al abrir, `#settings-module` aparece sobre `#visualizer-module`, `#btn-settings-dock` refleja estado activo (`.is-active` + `aria-expanded="true"`) en `≤ 250 ms` sin parpadeos; al cerrar, `#settings-module` se oculta y `aria-expanded` vuelve a `"false"`.
  - **Pasa / Falla:** **PASA** si alterna limpiamente en ambas direcciones. **FALLA** si hay desfase o parpadeo visible.

- [x] **CA-04: Expansión vertical hacia arriba con 0 px de desplazamiento inferior (RF-4, RNF-3)**
  - **Condición de prueba:** Medir vía Win32 `GetWindowRect(hwnd)` las coordenadas `(left, top, right, bottom)` de `dock_window` antes de abrir `⚙`, con `⚙` abierto y tras cerrar `⚙`.
  - **Comportamiento esperado:** `rect.bottom` y `rect.left`/`rect.right` permanecen **idénticos (`0 px` de delta)**; únicamente `rect.top` sube y `height` crece por el valor exacto escalado (`208 * scale`, salvo límite contra `rcWork.top`).
  - **Pasa / Falla:** **PASA** si `delta(bottom) == 0` y `delta(left) == 0` en apertura y cierre. **FALLA** si el Dock salta o se mueve verticalmente desde su anclaje inferior.

- [x] **CA-05: Convivencia con `#preview-module` izquierdo visible (RF-5)**
  - **Condición de prueba:** Inyectar contenido en `#preview-module` (`setSplitView`) para que el Dock tenga `514 px` lógicos de ancho y luego pulsar `⚙` para abrir y cerrar el panel.
  - **Comportamiento esperado:** `#preview-module` conserva su altura fija de `307 px` alineado en la esquina inferior izquierda, `#settings-module` (`210 px`) se despliega únicamente sobre `#visualizer-module`, y `rect.bottom` sigue con `0 px` de variación.
  - **Pasa / Falla:** **PASA** si no hay estiramiento ni recorte de `#preview-module`. **FALLA** si se deforma o desalinea.

- [x] **CA-06: Indicador vivo de estado operativo y perfil cognitivo (RF-6, RF-9)**
  - **Condición de prueba:** Con el panel modular abierto, disparar transiciones reales de UI (`setWaiting`, `setListening`, `setProcessing`, `playAkaiVoice`, `setFallbackStatus(true, ...)`, `setDeepFocus(true)` y snapshot IPC `get_settings_panel_state()`).
  - **Comportamiento esperado:** El panel permanece abierto durante toda la interacción, `#settings-status-label` y `#settings-status-dot` cambian en vivo según cada estado, `#settings-profile-label` muestra perfil Base vs. Avanzado y `.dock-deep-focus` aplica el estilo oscuro carmesí también sobre `#settings-module`.
  - **Pasa / Falla:** **PASA** si todos los estados y `Deep Focus` se reflejan sin cerrar el panel. **FALLA** si queda congelado o sin estilo Deep Focus.

- [x] **CA-07: Botones rápidos `Logs` y `Config` lado a lado en Explorador de Windows (RF-7)**
  - **Condición de prueba:** Verificar la disposición en 1 fila de `#btn-open-logs` y `#btn-open-config`, invocar ambos desde la UI / IPC (`open_logs_folder`, `open_config_folder`) y comprobar que no se abren ventanas de consola CMD ni diálogos de error, cerrando después las ventanas del Explorador abiertas en prueba si aplica.
  - **Comportamiento esperado:** Ambos métodos retornan `True`, `logs/` se abre en el Explorador (creándose si faltaba) y `Config` abre el Explorador mostrando/seleccionando `config.json` sin bloquear PyWebView.
  - **Pasa / Falla:** **PASA** si ambos accesos funcionan de forma no bloqueante y sin popups. **FALLA** si lanzan error, congelan la UI o abren CMD.

- [x] **CA-08: 3 ranuras modulares "Próximamente" limpias y sin desbordamiento (RF-8, RNF-4)**
  - **Condición de prueba:** Inspeccionar visualmente (o vía métricas de bounding box JS `scrollHeight <= clientHeight`) el interior de `#settings-module` y los 3 slots (`#slot-live-console`, `#slot-voice-volume`, `#slot-voice-replay`).
  - **Comportamiento esperado:** Se visualizan exactamente 3 ranuras diferenciadas (*Consola en vivo*, *Volumen de voz*, *Repetir audio*) con badge *Próximamente*, `aria-disabled="true"`, texto legible y cero recorte o scroll interno dentro de `#settings-module`.
  - **Pasa / Falla:** **PASA** si las 3 ranuras caben con márgenes limpios y sin desbordamiento. **FALLA** si falta alguna o hay recorte.

- [x] **CA-09: Cierre automático en Standby manual y retorno limpio (RF-10)**
  - **Condición de prueba:** Abrir el panel con `⚙`, luego pulsar el botón de cierre/standby (`✕`) o disparar standby verbal, esperar a que concluya `standby_completed`, y posteriormente despertar a Akai (`--wake` / `on_wake_word_detected`).
  - **Comportamiento esperado:** El panel se cierra, `is_settings_open` vuelve a `False`, y al despertar de nuevo el Dock emerge en su altura estándar (`339 px` lógicos) con el panel replegado.
  - **Pasa / Falla:** **PASA** si al volver de Standby el panel inicia replegado y la geometría es exacta. **FALLA** si emerge con altura expandida o estado desincronizado.

- [x] **CA-10: Preservación íntegra de la Bandeja del Sistema (RF-11)**
  - **Condición de prueba:** Revisar `git diff -- src/backend/tray_manager.py` y comprobar el menú del icono de bandeja con la app corriendo.
  - **Comportamiento esperado:** 0 líneas modificadas en `tray_manager.py`; icono, menús y tema oscuro nativo idénticos.
  - **Pasa / Falla:** **PASA** si no hay cambios ni regresiones en bandeja. **FALLA** si existe cualquier alteración.

- [x] **CA-11: Cierre prioritario de `Escape` con panel abierto vs. cierre de emergencia (RF-12)**
  - **Condición de prueba:** Con `⚙` abierto en el Dock, enviar tecla `Escape` sobre la ventana del Dock y comprobar que el proceso sigue vivo y el panel se cierra; luego enviar `Escape` una segunda vez con el panel ya cerrado (o validar handler).
  - **Comportamiento esperado:** Primer `Escape` cierra el panel modular y restaura la altura estándar del Dock sin matar la app. Con el panel cerrado, `Escape` invoca `close_all()` normalmente.
  - **Pasa / Falla:** **PASA** si el primer `Escape` solo cierra el panel y el segundo ejecuta el cierre de emergencia. **FALLA** si el primer `Escape` cierra toda la aplicación.

- [x] **CA-12: Cierre limpio con `0` procesos zombi y `scratch/` vacío**
  - **Condición de prueba:** Al finalizar las pruebas en vivo, cerrar Akai limpiamente y ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.
  - **Comportamiento esperado:** `VEREDICTO: PASS` con `0` procesos `python`/`pythonw` residuales y `0` archivos temporales.
  - **Pasa / Falla:** **PASA** si todo pasa en verde. **FALLA** si quedan procesos o basura temporal.

---

## 4. Pruebas de Estrés, Casos Límite y Tolerancia a Fallos (`PF-01` a `PF-08`)

- [x] **PF-01: Pulsaciones rápidas consecutivas en `⚙` (< 300 ms) (CL-1)**
  - **Condición de prueba:** Disparar 5 clics seguidos en `#btn-settings-dock` separados por ~50–100 ms en ventana viva.
  - **Comportamiento esperado:** Al estabilizarse, `dock_container.classList.contains('settings-open')`, `is_settings_open` en Python y la altura física Win32 coinciden al 100% sin desincronización.
  - **Pasa / Falla:** **PASA** si estado JS, Python y altura Win32 quedan sincronizados. **FALLA** si queda ventana alta con panel oculto o viceversa.

- [x] **PF-02: Llegada de `#preview-module` mientras el panel `⚙` está abierto (CL-2)**
  - **Condición de prueba:** Abrir `⚙` con solo columna derecha (`242 px` lógicos), luego invocar flujo equivalente a respuesta con tarjetas (`set_dock_hit_region(True)` + `setSplitView(...)`) y después `clearSplitView` (`set_dock_hit_region(False)`).
  - **Comportamiento esperado:** El Dock pasa a `514 px` de ancho manteniendo el panel `⚙` abierto e íntegro arriba a la derecha (`delta(bottom) == 0`), y al limpiar vuelve a `242 px` manteniendo el panel abierto hasta que el usuario lo cierre.
  - **Pasa / Falla:** **PASA** si el ancho cambia conservando el panel y la altura expandida. **FALLA** si el panel se corta o la altura colapsa inesperadamente.

- [x] **PF-03: Expansión y colapso de Ventana Grande (`expanded_window`) con `⚙` abierto (CL-3)**
  - **Condición de prueba:** Con `#preview-module` visible y `⚙` abierto, pulsar `expand_to_large()` (`↖`) y luego `collapse_to_dock()` (`↘`).
  - **Comportamiento esperado:** Al expandir a Ventana Grande, el Dock pasa a `242 px` de ancho manteniendo `#settings-module` visible e íntegro encima del visualizador; al colapsar de vuelta, `#preview-module` reaparece abajo a la izquierda junto al panel `⚙` aún abierto.
  - **Pasa / Falla:** **PASA** si ambas transiciones conservan intacto `#settings-module` y `delta(bottom) == 0`. **FALLA** si se recorta o descuadra.

- [x] **PF-04: Clamping ante `rcWork` reducido y escalado multi-DPI (100%, 125%, 150%, 175%) (CL-4, RNF-3)**
  - **Condición de prueba:** Invocar `get_dock_physical_geometry` con escalas `1.0`, `1.25`, `1.5`, `1.75` y simulando `get_work_area()` acotado (ej. `top=0, bottom=500`).
  - **Comportamiento esperado:** Para todas las escalas en monitor normal, `y_phys + h_phys == bottom - margin_phys`. En `rcWork` reducido, `y_phys >= top` y `h_phys <= (bottom - margin_phys - top)`, nunca saliendo fuera del área útil superior.
  - **Pasa / Falla:** **PASA** si nunca desborda `rcWork.top` ni desplaza el borde inferior. **FALLA** si sale de límites o falla el escalado.

- [x] **PF-05: Clics sobre tarjetas "Próximamente" (CL-5)**
  - **Condición de prueba:** Hacer clic sobre `#slot-live-console`, `#slot-voice-volume` y `#slot-voice-replay` con el panel abierto.
  - **Comportamiento esperado:** Cero errores en consola JS, cero llamadas IPC disparadas, el panel permanece abierto sin alteración visual.
  - **Pasa / Falla:** **PASA** si son inertes. **FALLA** si disparan acciones o errores.

- [x] **PF-06: Tolerancia a fallos silenciosa al abrir carpetas (`open_logs_folder` / `open_config_folder`) (RNF-5)**
  - **Condición de prueba:** Simular fallo controlado de `os.startfile` / `subprocess.Popen` al invocar `open_logs_folder()` y `open_config_folder()` desde Python.
  - **Comportamiento esperado:** Retornan `False` limpiamente, registran el error en `logs/akai.log`, no lanzan excepción no capturada ni muestran popups del sistema operativo.
  - **Pasa / Falla:** **PASA** si degradan silenciosamente con log y retorno `False`. **FALLA** si propagan excepción o bloquean la app.

- [x] **PF-07: Auditoría Zero-Bloatware — Cero timers / `0% CPU` en reposo (RNF-1)**
  - **Condición de prueba:** Inspeccionar `src/frontend/app.js` y medir CPU de `core.py` con el panel replegado y en `STANDBY` / `WAITING`.
  - **Comportamiento esperado:** Cero `setInterval` añadidos en `app.js`; consumo en reposo sin incremento apreciable respecto a la línea base (~0% CPU en Standby, 0 MB VRAM).
  - **Pasa / Falla:** **PASA** si no existen timers de polling ni consumo adicional en reposo. **FALLA** si se detecta polling continuo.

- [x] **PF-08: Desacoplamiento limpio y ausencia de regresiones en arranque/cierre**
  - **Condición de prueba:** Verificar con `git status --short` que solo figuran los 4 archivos modificados (`core.py`, `index.html`, `styles.css`, `app.js`) más `specs/021-dock-modular-settings-panel/`.
  - **Comportamiento esperado:** Ningún archivo no autorizado alterado, cero archivos temporales o `.pyc` residuales.
  - **Pasa / Falla:** **PASA** si el árbol contiene únicamente los cambios de Spec 021. **FALLA** si hay contaminación o archivos extra.
