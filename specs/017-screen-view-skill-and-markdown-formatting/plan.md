# Plan Técnico de Arquitectura: Spec 017 — Screen View Skill & UI Formatting Guardrails

## 1. Arquitectura de la Habilidad `akai-screen-view`

```mermaid
flowchart TD
    A["Usuario: 'Revisa mi pantalla'"] --> B["Akai evalúa intención multimodal"]
    B --> C["Paso 1: Ejecución de capture_screen.py (Win32 GDI BitBlt)"]
    C --> D["Guardado en %TEMP%/akai_screen_capture.png"]
    D --> E["Paso 2: Inspección multimodal con read_file()"]
    E --> F["Paso 3: Auto-eliminación del PNG temporal (Zero Clutter)"]
    F --> G["Respuesta final estructurada (Voz + Orbe + Modulo Izquierdo)"]
```

### 1.1. Pipeline de Captura Win32 / GDI
1. **Desktop Binding:** Invocación de `OpenInputDesktop` y `SetThreadDesktop` para interactuar con la sesión interactiva real del usuario (`WinSta0\Default`) evitando capturas negras o vacías.
2. **DPI Awareness Per-Monitor V2:** Activación de `SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)` para capturar la escala física exacta de los monitores sin truncamiento.
3. **Multi-Monitor Virtual Coordinates:**
   - Orígenes: `SM_XVIRTUALSCREEN`, `SM_YVIRTUALSCREEN` (que pueden ser negativos si hay pantallas a la izquierda o arriba del monitor principal).
   - Dimensiones: `SM_CXVIRTUALSCREEN`, `SM_CYVIRTUALSCREEN`.
4. **Captura Rápida de Ventana Activa (`--active-window`):**
   - `GetForegroundWindow()` y `GetWindowRect()` para obtener el bounding box exacto de la ventana en foco.
5. **Composición de Imagen en Memoria:**
   - Copia de bits con `BitBlt` usando flags `SRCCOPY | CAPTUREBLT` para incluir ventanas transparentes y cursores.
   - Conversión de buffer BGRA a RGB usando `PIL.Image.frombuffer`.
   - Guardado optimizado en formato PNG.

---

## 2. Guardrails de Formato Markdown en `AGENTS.md`

### 2.1. Diagnóstico del Parser Existente (`parse_markdown_to_html`)
El parser en [src/backend/core.py](../../src/backend/core.py#L708-L810) utiliza expresiones regulares para:
* Encabezados (`#`, `##`, `###`) -> `<h1>`, `<h2>`, `<h3>`
* Bloques de código con cabecera de lenguaje -> `<div class="code-block">`
* Citas (`>`) -> `<blockquote class="akai-quote">`
* Elementos ordenados `[1]`, `1.` -> `<div class="card"><div class="card-index">[1]</div>...</div>`
* Listas no ordenadas `•`, `-`, `*` -> `<ul><li>...</li></ul>`

### 2.2. Reglas Directivas Inyectadas
1. **Bloqueo de Tablas:** Queda explícitamente prohibido el uso de sintaxis de tabla Markdown (`| ... |`) porque el parser no las soporta y colapsan en una sola línea corrida antiestética.
2. **Bloqueo de LaTeX:** Prohibido el uso de delimitadores matemáticos crudos (`$...$`, `\frac`, etc.) que no cuentan con un motor como KaTeX en el frontend.
3. **Estandarización de Tarjetas:** Todo desglose comparativo o lista de recomendaciones debe estructurarse mediante Tarjetas Glassmorphism `[1]`, `[2]` con título en negrita y viñetas subordinadas.
