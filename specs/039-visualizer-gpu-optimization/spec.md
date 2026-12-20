# Spec 039 — Optimización GPU del Visualizador 3D y Modo Ligero (Low-Detail)

- **ID:** `039-visualizer-gpu-optimization`
- **Flujo:** `/sdd-lite` (3–6 archivos / 1 subsistema)
- **Referencia Roadmap:** Sección 17 de `docs/roadmap.md`
- **Estado:** Aprobada

---

## 1. Contexto y Problema

En laptops y equipos con gráficos integrados (Intel UHD/Iris, Radeon Vega o renderizadores por software), el orbe 3D actual de A.K.A.I. consume demasiada GPU y pierde fluidez debido a tres factores combinados:

1. **Alta densidad geométrica triplicada:** La esfera en modo normal proyecta miles de caras y vértices no indexados en tres capas simultáneas (`núcleo`, `wireframe` y `vértices`) más una nube densa de partículas ambientales.
2. **Transferencias redundantes CPU→GPU:** En cada cuadro se recalculan ruido y color en CPU y se re-suben buffers de posición y color incluso en estados donde el orbe no se deforma ni cambia de tono.
3. **Post-procesado multipaso costoso:** El pipeline de resplandor offscreen (`UnrealBloomPass` + `EffectComposer`) con antialiasing y densidad de píxeles elevada satura el ancho de banda de GPUs integradas sobre un lienzo transparente.

Esto contradice la filosofía **Zero-Bloatware / Ultra Ligero** de A.K.A.I. en equipos modestos, donde el asistente debe sentirse fluido y liviano sin sacrificar su identidad visual ni degradar la experiencia en equipos con GPU dedicada.

---

## 2. Requisitos Funcionales (Formato EARS)

- **RF-01 — Modos de Calidad Gráfica:**
  El sistema **debe** soportar tres modos configurables para el visualizador 3D: `auto` (valor por defecto), `high` (*Alto*) y `low` (*Ligero*).

- **RF-02 — Detección Automática en Modo `auto`:**
  **CUANDO** el modo configurado sea `auto`, el sistema **debe** detectar si el equipo cuenta con gráficos integrados/renderizado por software o una GPU dedicada para resolver automáticamente el perfil efectivo en `low` (integradas/modestas) o `high` (dedicadas). **SI** el sistema arranca en `auto` con perfil efectivo `high` y la fluidez cae sostenidamente por debajo de **~35 FPS durante ~3 segundos** (con la ventana activa visible), **debe** degradar automáticamente a `low` durante el resto de la sesión sin sobrescribir `"auto"` en `config.json`.

- **RF-03 — Modo Ligero Fiel (`low`):**
  **CUANDO** el perfil efectivo sea `low`, el visualizador **debe** conservar los efectos visuales originales (`UnrealBloomPass` real de Three.js a **media resolución `bloomScale = 0.5`** y partículas ambientales reducidas a **`500`** vía `setDrawRange`) junto con malla afinada (`detail 12` / `10,140` vértices en normal, `detail 5` / `2,160` en Mini) y `devicePixelRatio` acotado a `1.0`. Debe intentar siempre alcanzar **60 FPS** (sin limitador artificial a 30 FPS; degradando naturalmente solo si el hardware no alcanza), preservando la *Regla del Rojo Puro* y reservando el halo CSS `.viz-no-bloom` exclusivamente como fallback si WebGL Bloom no está disponible.

- **RF-04 — Optimización Transparente del Modo Alto (`high`):**
  **CUANDO** el perfil efectivo sea `high`, el visualizador **debe** conservar exactamente el mismo aspecto visual actual (incluyendo resplandor Bloom y partículas ambientales), eliminando trabajo en CPU y re-subidas redundantes de buffers hacia la GPU en estados sin deformación o cuando las transiciones cromáticas ya hayan convergido.

- **RF-05 — Cambio en Caliente sin Reinicio:**
  **CUANDO** el usuario cambie la calidad gráfica entre `Auto`, `Alto` y `Ligero`, el sistema **debe** aplicar el nuevo perfil inmediatamente en vivo sin reiniciar A.K.A.I., sin interrumpir la reproducción de audio en curso y sin alterar el estado operativo (`WAITING`, `LISTENING`, `THINKING`, `SPEAKING`, `Mini-Widget` o `Deep Focus`).

- **RF-06 — Control en Página 4 de Configuración:**
  El sistema **debe** incluir en la **Página 4** (`data-page="3"`) de `#settings-module` —justo debajo del control de Escala UI, sin añadir una 5.ª página ni modificar el tamaño `210 × 212 px`— un selector segmentado compacto de 3 opciones (**`Auto` | `Alto` | `Ligero`**) fiel a la estética *Flat Matte Dark Surface Elevation* y la *Regla del Rojo Puro*, con tooltip dinámico que informe el perfil efectivo activo (por ejemplo, *"Auto · Ligero activo"* o *"Auto · Alto activo"*).

- **RF-07 — Persistencia y Retrocompatibilidad:**
  El sistema **debe** persistir la preferencia en `config.json` bajo `ui.visualizer_quality` mediante escritura atómica y declararla con valor inicial `"auto"` en `blueprints/config.blueprint.json`. Ante ausencia del campo o un valor inválido, el sistema **debe** normalizar silenciosamente a `"auto"`.

- **RF-08 — Coherencia con Modo Mini-Widget (`88×88 px`):**
  El visualizador **debe** respetar el perfil efectivo (`low` o `high`) tanto al contraerse al Mini-Widget (`88×88 px`) como al restaurarse al Dock normal (`210×210 px`).

- **RF-09 — Tolerancia a Fallos Silenciosa:**
  **SI** la detección de GPU (`WEBGL_debug_renderer_info`) está bloqueada o falla la lectura/escritura de configuración, el sistema **debe** aplicar un fallback silencioso seguro y registrar el evento únicamente en `logs/akai.log`, sin mostrar diálogos ni ventanas de error del sistema operativo.

---

## 3. Requisitos No Funcionales

- **RNF-01 — Cero Dependencias Nuevas:** `requirements.txt` y `src/backend/tray_manager.py` permanecen intactos (`0` paquetes externos nuevos).
- **RNF-02 — Modularidad y Ratchet:** Cumplimiento estricto de `tools/qa_baseline.py --all`, respetando los techos de *Ratchet* existentes (`src/backend/core.py <= 5020` líneas, `src/frontend/visualizer.js <= 1200` líneas).
- **RNF-03 — Eficiencia Verificable en Modo Ligero Fiel:** Reducción sustancial de píxeles en Bloom (`bloomScale: 0.5` + `dpr = 1.0`, ~60–75% menos área procesada por pasada), **-41.5%** en vértices (`10,140` vs `17,340`) y **-58.3%** en partículas (`500` vs `1,200`) manteniendo idéntica estética y objetivo continuo de `60 FPS`.
- **RNF-04 — Reposo Absoluto (`STANDBY`):** En estado `STANDBY`, el visualizador **debe** renderizar `0` cuadros por segundo en todos los perfiles (`auto`, `high` y `low`).

---

## 4. Fuera de Alcance

- Sustituir el renderizado WebGL por un orbe 2D en Canvas o CSS puro.
- Agregar accesos rápidos de calidad gráfica al menú del System Tray.
- Modificar el motor de audio/voz, la síntesis Edge-TTS o la Ventana Expandida de contenido/consola.
- Implementar `HF-030` (hardening de Windows Defender en el instalador), que se ejecutará en un flujo `/hotfix` separado antes de recompilar `Akai-Setup.exe`.
