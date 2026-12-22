# Spec 033 — Control Nativo de Brillo y Apagado de Pantallas (`akai-os-control`)

- **Estado:** Borrador para validación (Grill-Me Secundario)
- **Flujo SDD:** `/sdd-lite` (4 archivos en 1 subsistema: `akai-os-control` + suite `unittest`)
- **Origen en Roadmap:** Sección 21 (Bloque acotado de Hardware/SO: brillo de pantallas y apagado de monitores; Wi-Fi y Bluetooth excluidos explícitamente por alcance)

---

## 1. Propósito y Alcance
Dotar a **A.K.A.I.** de capacidades deterministas, rápidas y libres de bloatware para consultar/regular el brillo de los monitores y apagar las pantallas del equipo mediante la skill nativa **`akai-os-control`** (`src/akai_brain/.agents/skills/akai-os-control/`), respetando configuraciones multi-monitor heterogéneas (como el setup de 3 pantallas de AzDesktop donde algunas pantallas soportan control de brillo por hardware y otras no) y sin introducir dependencias externas ni bloqueos en el núcleo de PyWebView.

Quedan **fuera de alcance** de esta especificación: controles de Wi-Fi, Bluetooth, volumen maestro, reloj/alarmas, calendario y Spotify.

---

## 2. Requisitos Funcionales (Formato EARS)

* **RF-01 (Listado y Consulta de Estado de Brillo):**
  * *Cuando* el usuario solicite consultar los monitores conectados o su nivel de brillo actual (`list` / `get`), el sistema **debe** enumerar todos los monitores activos, indicando cuál es el principal, su nombre/descripción, su compatibilidad con el control de brillo y su porcentaje actual (`0–100`) si está disponible.

* **RF-02 (Ajuste Absoluto de Brillo):**
  * *Cuando* el usuario especifique un valor numérico de brillo (`0` a `100`), el sistema **debe** aplicar ese nivel a **todos los monitores compatibles por defecto**, o únicamente al monitor principal o al índice específico solicitado (`1..N`), acotando automáticamente cualquier valor recibido fuera de `[0, 100]` a los límites permitidos sin arrojar error.

* **RF-03 (Ajuste Relativo de Brillo):**
  * *Cuando* el usuario solicite subir o bajar el brillo de forma relativa (`+/- delta`), el sistema **debe** leer el brillo actual de cada monitor objetivo compatible, calcular el nuevo porcentaje acotado al rango `[0, 100]` y aplicarlo de manera consistente sin fallar si alcanza los topes `0%` o `100%`.

* **RF-04 (Éxito Parcial en Entornos Heterogéneos y Respaldo para Portátiles):**
  * *Si* el setup tiene varios monitores y al menos uno carece de soporte de control por hardware (por ejemplo, pantallas sin DDC/CI), *entonces* el sistema **debe** aplicar el brillo al resto de monitores compatibles e informar explícitamente en su respuesta estructurada cuáles monitores se actualizaron y cuáles no son compatibles (`status: "partial"`), en lugar de abortar el comando completo.
  * *Si* ningún monitor responde al control directo de monitores externos (escenario habitual en pantallas integradas de laptop), *entonces* el sistema **debe** intentar el respaldo nativo correspondiente del sistema operativo y, si tampoco existe soporte, devolver un resultado limpio `unsupported` sin errores técnicos crudos.

* **RF-05 (Apagado Directo de Pantallas con Retardo Breve Síncrono):**
  * *Cuando* el usuario ordene apagar las pantallas / monitores (`power-off`), el sistema **debe** ejecutar la acción de forma directa (sin pedir confirmación verbal previa) y de manera síncrona dentro del propio proceso tras un retardo breve (`0.5 s` por defecto, configurable entre `0.0` y `10.0 s`) para evitar que el entorno de ejecución mate hijos pendientes al cerrar y que el soltado de teclado reactive la pantalla, soportando modo simulación (`dry-run`) para pruebas seguras.

* **RF-06 (Integración en Skill y Cerebro de Akai):**
  * *Cuando* se complete el módulo operativo, la skill `akai-os-control` (`SKILL.md`) y el índice de capacidades de `src/akai_brain/AGENTS.md` **deben** documentar los comandos, parámetros y mapeo de respuestas al contrato JSON de 4 campos de Akai (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`) para que el agente los utilice sin invocar scripts arbitrarios.

---

## 3. Requisitos No Funcionales y Restricciones de Diseño

* **RNF-01 (Cero Bloatware y Cero Ventanas CMD):** `0` dependencias nuevas en `requirements.txt` (solo librería estándar de Python + APIs nativas de Windows); prohibido mostrar ventanas emergentes de consola (`CREATE_NO_WINDOW`).
* **RNF-02 (Tolerancia a Fallos Silenciosa):** Cualquier fallo de permisos, índice de monitor inexistente o hardware incompatible debe devolverse como JSON limpio en `stdout` con mensaje comprensible para el usuario final (sin tracebacks ni bloqueos de ventana).
* **RNF-03 (Modularidad y Preservación del Núcleo):** La implementación debe vivir autocontenida dentro de `src/akai_brain/.agents/skills/akai-os-control/` (`<= 450` líneas y cada función `<= 80` líneas para mantener `0` advertencias en `tools/qa_baseline.py --check-modularity`). `src/backend/core.py`, `src/backend/tray_manager.py` y `requirements.txt` permanecen intactos.
* **RNF-04 (Cobertura Determinista `unittest`):** Toda la lógica pura (normalización/clamping, escalado, ordenamiento/selección de monitores, manejo de éxitos parciales/fallbacks y validación CLI) debe quedar respaldada por pruebas unitarias en `tests/test_display_control.py` usando únicamente `unittest` de la librería estándar.
