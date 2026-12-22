# Planilla de Testing y Verificación — Spec 036: Escala Proporcional Global de Interfaz

**Normas de ejecución:** Todos los comandos de consola deben ejecutarse desde **Git Bash** usando `./.venv/Scripts/python.exe` (consultar `ENVIRONMENT.md`). Cero ventanas CMD visibles (`CREATE_NO_WINDOW`), cero procesos zombi al finalizar.

---

## Paso 1 Obligatorio — QA Baseline & Modularidad

- [x] **QA-01 — Harness Determinista Completo:**
  Ejecutar en Git Bash:
  ```bash
  taskkill //F //IM pythonw.exe 2>/dev/null || true
  ./.venv/Scripts/python.exe tools/qa_baseline.py --all
  ```
  - **PASA:** El comando finaliza con código `0` y `VEREDICTO: PASS`, aprobando compilación (`py_compile`), privacidad, higiene Git, presupuesto de gobernanza, modularidad (`src/backend/core.py <= 5020` líneas y `src/backend/ui_scaling.py <= 850` líneas) y el `100%` de la suite `unittest` (incluyendo `tests/test_ui_scaling.py`).
  - **FALLA:** Cualquier error de sintaxis, violación de techo *Ratchet*, fallo en `test_ui_scaling.py` o advertencia crítica de modularidad.

---

## Paso 2 — Pruebas Funcionales en PyWebView Real (Happy Path por RF)

*Arranque recomendado para pruebas en vivo:*
```bash
taskkill //F //IM pythonw.exe 2>/dev/null || true
./.venv/Scripts/python.exe src/backend/core.py --wake
```

- [x] **PV-01 — Página 4 en `#settings-module` y Estética *Flat Matte Dark* (`RF-14`, `RNF-02`):**
  Abrir `#settings-module` (`⚙`) y navegar hasta la Página 4 (4 puntos en el paginador, `Página 4 de 4`).
  - **PASA:** Se visualiza la fila estándar de `26 px` con icono de escala a la izquierda, slider discreto al centro y badge (`100%` o `<n>% · máx`) a la derecha, sin desbordes ni saltos de línea dentro de `210 px`. En reposo es 100% monocromático (grafito/platino/blanco, cero tintes borgoña/vino o halos); durante arrastre o foco el rojo puro `#D60B0B`/`#E11D2E` marca el progreso/thumb.
  - **FALLA:** El paginador sigue mostrando 3 páginas, la fila supera `26 px`, el badge se corta o aparecen tintes borgoña/halos difusos.

- [x] **PV-02 — Salvaguarda Anti-Salto al Arrastrar vs. Confirmación (`RF-15`):**
  En Página 4, mantener pulsado el puntero sobre el slider y arrastrar de `100%` -> `125%` -> `150%` -> `175%` sin soltar. Luego soltar en `125%` (o `150%`). Probar también movimiento discreto con flechas de teclado (`ArrowRight` / `ArrowLeft`).
  - **PASA:** Mientras el puntero permanece pulsado, solo cambia el número de previsualización en el badge y el thumb sin redimensionar el Dock ni mover el control bajo el cursor. Al soltar (y en cada paso discreto de teclado), se aplica de forma atómica el escalado completo y `config.json` persiste `"scale": <valor>`.
  - **FALLA:** La ventana cambia de tamaño durante el arrastre o no confirma al soltar / usar teclado.

- [x] **PV-03 — Cobertura Global y `ZoomFactor` en Todas las Ventanas (`RF-04`, `RF-09`, `RF-11`, `RF-13`):**
  Con el Dock desplegado y la Ventana Expandida abierta (probar vista Contenido con Markdown/KaTeX/bloques de código, Consola en vivo y pestaña Tokens), cambiar la escala entre `75%`, `100%`, `125%` y `150%`.
  - **PASA:** Dock, Previsualizador, `#settings-module` y Ventana Expandida se actualizan en vivo sin reiniciar, con texto y KaTeX nítidos (sin desenfoque por reescalado bitmap), respetando proporciones y sin parpadeos blancos.
  - **FALLA:** Alguna ventana abierta queda desfasada sin escalar, aparece texto borroso o destella un cuadro blanco.

- [x] **PV-04 — Escala Mínima `50%` y Regiones *Click-Through* `SetWindowRgn` (`RF-01`, `RF-05`, `CL-03`):**
  Seleccionar `50%` (`0.50`), `75%` (`0.75`), `125%` (`1.25`) y `175%` (`1.75` si el monitor lo admite), alternando `#preview-module` abierto/cerrado y `#settings-module` abierto/cerrado.
  - **PASA:** Todos los bordes, esquinas y botones (`⚙`, `—`, `✕`, `↖`, paginador) son completamente visibles y clicables sin recortes de 1–2 px, y hacer clic en el espacio vacío transparente alrededor del Dock llega al escritorio/ventana subyacente (*click-through* intacto).
  - **FALLA:** Un borde o botón queda recortado por `SetWindowRgn`, o el área transparente bloquea clics hacia el escritorio.

- [x] **PV-05 — Mini-Widget y *Snap* Magnético Proporcional (`RF-10`):**
  Minimizar a Mini-Widget (`—`) bajo escalas `50%`, `100%` y `150%`, arrastrarlo cerca de las 4 esquinas de la pantalla y liberarlo.
  - **PASA:** El Mini-Widget (`120×120` base / `88×88` visual) escala proporcionalmente con el orbe centrado y sin recorte de sombra; el imán magnético engancha y suelta de forma suave en las 4 esquinas manteniéndose íntegramente dentro de `rcWork`.
  - **FALLA:** El orbe se recorta dentro del lienzo, el imán falla o el widget queda parcialmente fuera de la pantalla.

- [x] **PV-06 — Ventana de Onboarding Escalada y Centrada (`RF-12`, `RF-13`):**
  Abrir Asistente Inicial desde Página 2 (`Asistente inicial -> Abrir`) o mediante `--onboarding` con escala configurada en `125%` / `75%` (y probar cambio en vivo desde Tray `"Restablecer escala (100%)"`).
  - **PASA:** La ventana (`760×620` base) abre escalada y centrada dentro de `rcWork` de su monitor con margen superior `>= 24 px`, controles legibles sin recorte, y se reescala en vivo al restablecer desde el Tray.
  - **FALLA:** El Onboarding choca contra el borde superior/barra de tareas o ignora `ZoomFactor`.

- [x] **PV-07 — Rescate Rápido Dual a `100%` (`RF-16`):**
  Con escala en `50%` (y luego en `150%`):
  1. Hacer clic en el icono de escala a la izquierda del slider en Página 4.
  2. Hacer clic derecho en el icono de Akai en el System Tray y pulsar `"Restablecer escala (100%)"`.
  - **PASA:** Ambos caminos restablecen todas las ventanas abiertas a `100%`, actualizan `ui.scale = 1.0` en `config.json` y sincronizan slider + badge a `100%`. El menú contextual del Tray conserva intactos `"Desplegar Akai"`, `"Abrir consola"`, `"Reiniciar Akai"`, separador y `"Salir de Akai"`.
  - **FALLA:** Alguno de los dos rescates no actualiza la UI/config o altera las opciones previas del Tray.

---

## Paso 3 — Estrés, Casos Límite y Tolerancia a Fallos Silenciosa

- [x] **STR-01 — Auto-Ajuste `rcWork`, Margen Superior `>= 24 px` y Preserva `ui.scale` (`RF-06`, `RF-07`, `RF-08`, `CU-02`, `CU-03`):**
  En un monitor/resolución compacta o DPI de Windows alto (ej. `125%`–`150%`) donde `175%` (o `150%`) exceda el alto útil menos `24 px`, seleccionar `175%`. Verificar también caso asimétrico entre dos monitores si hay multi-monitor disponible.
  - **PASA:** El Dock nunca pega ni se recorta contra el techo con `#settings-module` abierto (`>= 24 px` libres arriba), el badge muestra `<n>% · máx` (ej. `125% · máx`) y `config.json` conserva `"scale": 1.75` sin degradarlo. La Ventana Expandida en un monitor más pequeño respeta su propio `rcWork` sin desbordarse (`CL-04`).
  - **FALLA:** El panel `#settings-module` toca o rebasa `rcWork.top`, no aparece `· máx`, o `config.json` sobrescribe `1.75` con el valor acotado.

- [x] **STR-02 — Memoria Espacial sin Deformación Acumulativa (`CL-07`):**
  Redimensionar manualmente la Ventana Expandida a un tamaño personalizado, luego alternar `100% -> 150% -> 75% -> 100%` y reabrirla.
  - **PASA:** Al volver a `100%`, las dimensiones en píxeles y los valores `width` / `height` en `config.json` (`ui.spatial_memory.expanded_window`) coinciden con la geometría lógica base sin crecimiento ni encogimiento acumulativo.
  - **FALLA:** La ventana se agranda o encoge progresivamente tras los cambios de escala.

- [x] **STR-03 — Arrastre Interrumpido (`CL-05`) y Rescate Tray en `STANDBY` / Clics Rápidos (`CL-06`):**
  1. Iniciar arrastre en el slider de Página 4 hacia `175%` y, sin soltar sobre el slider, pulsar `Escape` (cierre de `#settings-module`) o soltar fuera de la ventana. Reabrir `⚙`.
  2. Pasar Akai a `STANDBY` (`✕`) y hacer 3–4 clics rápidos seguidos en `"Restablecer escala (100%)"` del Tray.
  - **PASA:** El slider y badge revierten limpiamente a la escala real vigente sin quedar pegados en modo arrastre; los clics rápidos en `STANDBY` son idempotentes, no lanzan cuadros de error COM/.NET y dejan `ui.scale = 1.0` al desplegar de nuevo.
  - **FALLA:** La UI queda desincronizada o aparece un diálogo de error / excepción en `logs/akai.log`.

- [x] **STR-04 — Valores Corruptos en `config.json` (`CL-01`):**
  Editar `config.json` con `"scale": "invalido"` (y luego probar `NaN` / `5.0` / clave omitida), arrancar Akai y revisar `logs/akai.log`.
  - **PASA:** Akai arranca silenciosamente sin ventanas de error del SO, normaliza `ui.scale` (`"invalido"` -> `1.0`, `5.0` -> `1.75`) y auto-repara `config.json`.
  - **FALLA:** Crash al iniciar o diálogo de excepción visible.

---

## Paso 4 — Limpieza Final Obligatoria

- [x] **CLN-01 — Higiene de Workspace:**
  Verificar con `git status` que no queden scripts temporales, archivos en `scratch/`, parches ni procesos `pythonw.exe` / `python.exe` colgados de Akai tras cerrar las pruebas.
  - **PASA:** Repositorio limpio únicamente con los archivos declarados en `plan.md`, carpeta `scratch/` inexistente y `0` procesos zombi.
  - **FALLA:** Archivos temporales olvidados o procesos de prueba activos en memoria.
