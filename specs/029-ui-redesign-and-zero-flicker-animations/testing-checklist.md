# Planilla de Testing y QA — Spec 029: *Flat Matte Dark Surface Elevation*, Orbe Rojo Puro y Animaciones Cero-Parpadeo

> [!IMPORTANT]
> Todos los comandos de terminal para pruebas manuales están formateados para **Git Bash** conforme a `ENVIRONMENT.md`.
> Toda captura temporal generada durante el QA visual autónomo debe almacenarse en `scratch/` o `%TEMP%` y **eliminarse obligatoriamente al finalizar**.

---

## Paso 1 — Verificación Base Obligatoria (Harness SDD)

- [x] **QA-01 (Harness Base Estricto):**
  Ejecutar en Git Bash:
  ```bash
  taskkill //F //IM pythonw.exe 2>/dev/null || true; ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs
  ```
  - **Criterio PASA:** Código de salida `0`, todas las verificaciones de compilación, privacidad, higiene Git, presupuesto `MEMORY.md`/`AGENTS.md`, tray intacto y cero cambios en `requirements.txt` en `PASS`.
  - **Criterio FALLA:** Cualquier advertencia crítica, error de sintaxis o fallo en `--strict-tray` / `--strict-reqs`.

- [x] **QA-02 (Integridad de Archivos Protegidos):**
  Ejecutar:
  ```bash
  git diff --stat src/backend/tray_manager.py requirements.txt
  ```
  - **Criterio PASA:** Salida completamente vacía (`0` líneas modificadas).
  - **Criterio FALLA:** Cualquier cambio detectado en `tray_manager.py` o `requirements.txt`.

---

## Paso 2 — Pruebas Funcionales por Requisito (Happy Path)

- [x] **QA-03 (RF-1 — Sistema de Diseño y Regla del Rojo Puro):**
  Inspeccionar CSS y runtime en `WAITING` / `STANDBY`:
  - **Criterio PASA:**
    - Superficies mate neutras (`rgba(18,18,21,0.88)`, `rgba(27,27,32,0.90)`, `rgba(12,12,14,0.92)`) con bordes *hairline* neutros y reflejo superior sutil.
    - Cero apariciones de `rgba(24, 10, 16`, `#020102`, `#FFAAAA`, `#FF6666`, `#FF7777`, `#FF8888` en `styles.css` y `expanded.css`.
    - `#FF7A8A` aparece **únicamente** en reglas de severidad media (`warning`) de la pestaña **Tokens** en `expanded.css`.
    - En reposo (`WAITING`), todos los paneles y botones pasivos se mantienen en monocromático limpio; el rojo puro (`#D60B0B` / `#E11D2E` / `#9E0808`) aparece solo en estados activos o controles activos (slider volumen, switches activos, Replay activo, etc.).
  - **Criterio FALLA:** Persiste cualquier tinte borgoña/vino o salmón fuera de la excepción aprobada en Tokens, o acento rojo permanente en paneles en reposo.

- [x] **QA-04 (RF-2 — Deep Focus / `Neon High`):**
  Activar modo Deep Focus (`Neon High`) en Dock, Previsualizador, Mini-Widget y Ventana Expandida:
  - **Criterio PASA:** Superficie obsidiana mate (`rgba(11,11,13,0.94)`), borde *hairline* neutro, riel superior rojo puro de `2px` recortado limpiamente por el `border-radius`, píldora **`NEON`** visible en `#status-module` y topbar de `expanded_window`, cero halos `0 0 24px`.
  - **Criterio FALLA:** Aparecen halos neón difusos, fondo `#020102`, recorte defectuoso del riel superior o ausencia de paridad entre vistas.

- [x] **QA-05 (RF-3 — Orbe 3D en `visualizer.js`):**
  Alternar estados `WAITING` → `LISTENING` → `THINKING` → `SPEAKING` → `DEEP_FOCUS` y Mini-Widget:
  - **Criterio PASA:** `WAITING` renderiza blanco/platino puro (`#FFFFFF` / `#E5E4E2`); estados activos interpolan (*Lerp*) hacia rojo puro saturado sin tonos salmón/rosados; `coreMaterial` neutro; interpolación fluida y escala del Mini-Widget `88×88 px` conservadas.
  - **Criterio FALLA:** Tintes rosados/salmón en la parte superior de la esfera, centro borgoña visible o pérdida de fluidez del Mini-Widget.

- [x] **QA-06 (RF-4 — Geometría `+17 px` y `#status-module` de 3 Líneas):**
  Medir dimensiones computadas (`getBoundingClientRect()`) y enviar textos de 1, 2 y 3 líneas:
  - **Criterio PASA:** `#status-module` mide `210 × 102 px`; `#preview-module` `260 × 324 px`; `#right-column` `210 × 324 px` (`548 px` con `⚙`); alineación inferior y superior exacta (`0 px` desfase); textos largos muestran 3 líneas completas con transición vertical suave, sin corte horizontal en línea 1 ni desbordamiento.
  - **Criterio FALLA:** Desalineación entre columnas, truncamiento prematuro en línea 1/2 o texto invadiendo `#visualizer-module`.

- [x] **QA-07 (RF-5 — Las 6 Transiciones GPU Cero-Parpadeo a 60–165 Hz):**
  Ejercitar en PyWebView real cada transición varias veces seguidas:
  1. **Wake / Standby:** entrada/salida *spring* táctil desde borde inferior (`~340–360 ms`).
  2. **`#preview-module` abrir/cerrar:** emerge/repliega desde detrás de `#right-column` con **0 parpadeo** y **0 px** de movimiento en `#visualizer-module` y `#status-module`; los clics sobre la zona vacía izquierda cuando `#preview-module` está cerrado pasan a la ventana subyacente.
  3. **Expandir / Colapsar (`expanded_window`):** apertura modal suave (`scale 0.96 -> 1.0`, `opacity 0 -> 1`) y cierre con fade-out previo sin flash del Dock.
  4. **Panel `#settings-module` (`⚙`):** emerge/retrae desde el borde superior de `#visualizer-module` con **0 parpadeo** y **0 salto** hacia la barra de tareas; clics en zona vacía superior izquierda pasan al escritorio.
  5. **Minimizar / Maximizar (`Dock` ↔ `Mini-Widget 88×88 px`):** coreografía estricta en 2 tiempos sin teletransporte ni parpadeo de *swap-chain*; arrastre y *snap* magnético fluidos.
  6. **Micro-interacciones:** hover/active (`140–200 ms`), switches, paginación `⚙` (Pág. 1 ↔ 2), transición texto estado y entrada escalonada de tarjetas.
  - **Criterio PASA:** Cero parpadeos DXGI, cero saltos de `#visualizer-module`, *click-through* funcional en cuadrantes vacíos y fluidez percibida a alta tasa de refresco.
  - **Criterio FALLA:** Cualquier flash negro/blanco, parpadeo de WebView2, desplazamiento de `#visualizer-module`, o bloqueo de clics sobre el escritorio en zonas transparentes.

- [x] **QA-08 (No-Regresión Funcional `⚙`, Consola, Tokens y Controles Specs 027/028):**
  Probar en vivo:
  - Paginación `⚙` (Pág. 1: Consola en vivo, slider volumen + mute + wheel, Repetir audio; Pág. 2: switches Auto-pausa mic y multimedia).
  - Ventana Expandida: pestaña **Contenido**, **Consola** (`Todos`, `Avisos`, `Copiar`, `Reiniciar`), y **Tokens** (anillos SVG + cuenta regresiva).
  - **Criterio PASA:** Todas las llamadas IPC `pywebview.api` responden sin errores en `logs/akai.log` y mantienen comportamiento idéntico previo.
  - **Criterio FALLA:** Cualquier botón sin respuesta, timer bloqueado o error en `logs/akai.log`.

---

## Paso 3 — Pruebas de Estrés, Casos Límite y Tolerancia a Fallos

- [x] **QA-09 (CL-1 — Texto Extremo en `#status-module`):**
  Inyectar cadena larga sin espacios (ej. ruta Windows de 140 caracteres) y texto multipalabra de 120 caracteres.
  - **Criterio PASA:** Ajuste limpio a 3 líneas con elipsis (`overflow-wrap: anywhere` + `-webkit-line-clamp: 3`) sin deformar los `102 px` de altura.
  - **Criterio FALLA:** Desbordamiento horizontal o aumento de altura de `#status-module`.

- [x] **QA-10 (CL-2 — Stress Test Anti-Race / Cancelación Rápida):**
  Ejecutar ráfagas rápidas (< 120 ms entre acciones):
  - Pulsar `⚙` y pulsar inmediatamente Minimizar (`—`).
  - Abrir `#preview-module` y colapsar/expandir rápidamente o invocar `request_standby` / `wake` consecutivos.
  - **Criterio PASA:** El `_transition_epoch` cancela limpiamente la animación anterior; ninguna ventana queda atascada en `opacity: 0`, invisible o con dimensiones desfasadas; `0` excepciones en `logs/akai.log`.
  - **Criterio FALLA:** Ventana invisible con proceso vivo, botones congelados o mismatch entre estado UI y geometría Win32.

- [x] **QA-11 (CL-3 — Multi-Monitor / Distintos DPI y Posición Mini-Widget):**
  Arrastrar Mini-Widget `88×88 px` a cada uno de los monitores disponibles (incluyendo sobre barra de tareas en monitor primario), soltar para verificar *snap* y restaurar al Dock oficial; volver a minimizar.
  - **Criterio PASA:** El Mini-Widget recuerda su monitor y posición (`HF-007`), ejecuta la coreografía 2 tiempos sin teletransportes hacia coordenadas erróneas y restaura el Dock limpiamente sobre el reloj.
  - **Criterio FALLA:** Salto de monitor inesperado, clipping fuera de pantalla o pérdida del *snap* magnético.

- [x] **QA-12 (CL-4 — Tolerancia a Fallos Silenciosa en Win32 / Accesibilidad `prefers-reduced-motion`):**
  1. Verificar que un fallo simulado o transitorio en `SetWindowRgn` / `SetWindowPos` registra advertencia en `logs/akai.log` sin ventanas de error y mantiene la ventana visible/interactuable.
  2. Activar simulación `prefers-reduced-motion: reduce` (o ajuste de Windows *Mostrar animaciones en Windows* desactivado) y recorrer toggles.
  - **Criterio PASA:** Sin diálogos de error del SO; con movimiento reducido activo se suprimen traslaciones/escalados manteniendo opacidad limpia.
  - **Criterio FALLA:** Popup de excepción .NET/Win32 o UI bloqueada tras fallo/reduced-motion.

---

## Paso 4 — Matriz de QA Visual Autónomo por Capturas Temporales (PyWebView Real)

> [!NOTE]
> Capturar mediante script temporal en `scratch/` sobre ventanas PyWebView activas en escritorio real (sobre fondo claro y fondo oscuro para validar CL-5). Inspeccionar cada PNG manualmente/visualmente con `read_file` antes de aprobar y **eliminar todos los PNGs y scripts al concluir**.

| ID | Vista / Estado Capturado | Criterio Visual PASA | Estado |
| :--- | :--- | :--- | :---: |
| **V-01** | Dock Compacto `WAITING` (reposo, fondo oscuro y claro) | Superficie mate neutra, bordes *hairline* limpios, Orbe blanco/platino puro, 0 rojo y 0 tinte borgoña/salmón, texto legible sobre ambos fondos (CL-5). | [x] |
| **V-02** | Dock Compacto estados activos (`LISTENING`, `THINKING`, `SPEAKING`) | Orbe en espectro rojo puro saturado (0 salmón), título/estado en rojo puro coherente, bordes nítidos. | [x] |
| **V-03** | Dock Compacto en Deep Focus (`Neon High`) | Superficie obsidiana mate `94%`, riel superior rojo puro `2px` limpio sin desbordar esquinas, píldora `NEON` visible en `#status-module`, 0 halos `0 0 24px`. | [x] |
| **V-04** | `#status-module` con 1 línea y con 3 líneas completas | Altura `102 px` alineada con `#preview-module`, 3 líneas completas legibles sin corte horizontal en línea 1 ni recorte vertical inferior. | [x] |
| **V-05** | `#preview-module` desplegado con tarjetas y Markdown/código | Alineación exacta superior/inferior (`324 px`) respecto a `#right-column`, tarjetas neutras elevadas, bloques de código hundidos sin `#FFAAAA`. | [x] |
| **V-06** | `#settings-module` (`⚙`) Página 1 y Página 2 | Panel superior alineado (`548 px` totales), separación uniforme `12 px` sobre `#visualizer-module`, slider en rojo puro, switches Página 2 nítidos. | [x] |
| **V-07** | Mini-Widget (`88×88 px`) estándar y Deep Focus | Orbe nítido en `88×88 px`, superficie mate neutra en estándar, riel superior `2px` + obsidiana `94%` en Deep Focus, sin clipping de bordes. | [x] |
| **V-08** | `expanded_window` Contenido, Consola, Tokens y Deep Focus | Cohesión total de tokens mate neutros; Consola legible; Tokens con anillos SVG nítidos (`#FF7A8A` solo en warning); Deep Focus con riel `2px` + píldora `NEON`. | [x] |

---

## Paso 5 — Alineación Documental y Cierre Limpio

- [x] **QA-13 (Documentación y Limpieza de Temporales):**
  1. Verificar que `docs/constitution.md` (§4) y `.agents/skills/web-ui-bridge/SKILL.md` reflejan *Flat Matte Dark Surface Elevation*, Regla del Rojo Puro, `Neon High` y animaciones GPU cero-parpadeo.
  2. Verificar que no queda ningún archivo temporal ni captura PNG en `scratch/`, raíz del repo o `%TEMP%` creado por la spec, y que no quedan procesos `python.exe`/`pythonw.exe` zombi activos.
  - **Criterio PASA:** `git status` muestra exclusivamente los archivos previstos de la Spec 029; `Get-Process` sin procesos Akai residuales.
  - **Criterio FALLA:** Capturas temporales olvidadas en disco, documentación desactualizada o procesos zombi activos.
