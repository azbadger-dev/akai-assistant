# Plan Arquitectónico — Spec 030: Motor de Renderizado Enriquecido de Markdown Dinámico y LaTeX Offline (KaTeX)

**Estado:** Diseño listo para revisión e implementación (`/sdd-team`)  
**Spec origen:** [spec.md](spec.md)  
**Principios aplicados:** Arquitectura híbrida ligera (Python + PyWebView HTML/CSS/JS), **Zero-Bloatware** (`0` dependencias nuevas en `requirements.txt`, `0` peticiones externas para KaTeX), **Flat Matte Dark Surface Elevation**, **Regla del Rojo Puro** y **Tolerancia a Fallos Silenciosa**.

---

## 1. Arquitectura General y Módulos Afectados

Para mantener paridad funcional y visual entre el Previsualizador Compacto del Dock (`#preview-content`, `260 px` de ancho total / `232 px` útiles) y la Ventana Expandida (`#expanded-content`) sin duplicar lógica ni CSS complejo, el diseño se divide en cuatro capas desacopladas:

| Capa | Archivo(s) | Responsabilidad |
| :--- | :--- | :--- |
| **Parser Markdown Puro (Backend)** | `src/backend/markdown_parser.py` *(nuevo módulo puro)* + re-export en `src/backend/core.py` | Transformar `md_text: str` en HTML semántico seguro (`parse_markdown_to_html`), con escape XSS previo, bloques de código interactivos, tablas GFM, callouts, listas anidadas, checklists efímeros, citas agrupadas y preservación matemática. |
| **Activos Offline KaTeX** | `src/frontend/libs/katex/` *(nuevo directorio estático)* | Alojar localmente `katex.min.js`, `auto-render.min.js`, `katex.min.css` y únicamente las fuentes `fonts/*.woff2` necesarias (`0` peticiones a CDNs, sin `.woff`/`.ttf` legacy). |
| **Helper y Estilos Compartidos (Frontend)** | `src/frontend/markdown_enhancer.js` *(nuevo)* + `src/frontend/markdown_rich.css` *(nuevo)* | Encapsular en un único sitio el post-procesado DOM: delegación de clic para **Copiar** código (Win32 `pywebview.api.copy_text_to_clipboard` → `navigator.clipboard.writeText`), toggle efímero de checklists, invocación segura de KaTeX con filtro anti falso-positivo de `$`, y estilos *Flat Matte Dark* + Deep Focus. |
| **Integración en Vistas** | `src/frontend/index.html`, `app.js`, `styles.css` + `src/frontend/expanded.html`, `expanded.js`, `expanded.css` | Cargar KaTeX local + `markdown_rich.css` + `markdown_enhancer.js`; invocar `AkaiMarkdownEnhancer.enhance(el)` tras `innerHTML` en `setSplitView`, `enterContentMode` y `updateExpandedContent`; ajustar contenedores en `260 px` y `expanded_window`. |
| **Directivas LLM** | `src/akai_brain/AGENTS.md` | Levantar prohibiciones de tablas GFM y LaTeX; guiar uso enriquecido en `modulo_izquierdo` preservando intacto el contrato JSON de 4 campos. |
| **Pruebas Unitarias** | `tests/test_markdown_parser.py` *(nuevo)* | Suite `unittest` estándar (`0` deps externas) sobre la lógica pura de `parse_markdown_to_html`. |

**Archivos protegidos (sin modificaciones en Spec 030):**
- `src/backend/tray_manager.py` (`git diff` vacío).
- `requirements.txt` (`git diff` vacío).
- `tools/qa_baseline.py` (`git diff` vacío; la integración global en `qa_baseline.py` corresponde a la Sección 11 del roadmap).

---

## 2. Flujo de Datos Asíncrono y Puente PyWebView

El backend no bloquea el hilo principal de PyWebView ni de `asyncio`:
1. La respuesta estructurada del LLM entrega `modulo_izquierdo` (string Markdown o `null`) al hilo de procesamiento en `src/backend/core.py`.
2. `core.py` invoca `parse_markdown_to_html(modulo_izquierdo)` (operación pura en RAM, `< 1 ms`), almacena el resultado en `current_left_module_html` y lo despacha de forma no bloqueante vía `evaluate_js` (`json.dumps`):
   - **Dock (`dock_window`):** `window.setSplitView(html_safe)` en `src/frontend/app.js` → inyecta `previewContent.innerHTML = htmlContent`, aplica `--card-i` a `.card` y llama `window.AkaiMarkdownEnhancer.enhance(previewContent)`.
   - **Ventana Expandida (`expanded_window`):** `window.enterContentMode(html_safe, has_content_safe)` o `window.updateExpandedContent(html_safe)` en `src/frontend/expanded.js` → inyecta `expandedContent.innerHTML = htmlContent`, aplica stagger a `.card` y llama `window.AkaiMarkdownEnhancer.enhance(expandedContent)`.
3. **Copiado de código desde UI → Backend Win32:**
   - El clic en `.code-copy-btn` es capturado por un único listener delegado en `#preview-content` / `#expanded-content`.
   - Extrae `codeEl.textContent` directamente del nodo `<pre class="code-content"><code>` (texto plano decodificado sin HTML ni cabecera).
   - Ejecuta de forma asíncrona (`async/await`):
     1. `await window.pywebview.api.copy_text_to_clipboard(rawCode)` → llama a `_copy_unicode_to_win32_clipboard` en `core.py` (`CF_UNICODETEXT` UTF-16LE, sin diálogos WebView2).
     2. Si retorna `false` o no existe `pywebview.api`, ejecuta `await navigator.clipboard.writeText(rawCode)`.
   - Si alguno retorna éxito, actualiza el botón a estado `.is-copied` (`"Copiado"`) durante `1600 ms` y restaura `"Copiar"` sin re-renderizar el árbol DOM.
4. **Checklists efímeros (solo sesión DOM):**
   - El clic en `.akai-check-btn` (o sobre el `.akai-check-item` excluyendo enlaces `<a>`) alterna `data-checked="true|false"`, `aria-checked="true|false"` y la clase `.is-checked` en el elemento `<li>` actual. No realiza llamadas IPC ni escribe en disco.

---

## 3. Diseño Detallado por Componente

### 3.1. Parser Backend (`src/backend/markdown_parser.py` y `src/backend/core.py`)
`src/backend/core.py` mantiene exactamente el símbolo `parse_markdown_to_html(md_text: str) -> str` importándolo desde `markdown_parser.py` (módulo puro de librería estándar `re`, `html`, `typing`, importable en `unittest` sin inicializar Win32, COM, Mutex ni PyAudio).

**Fases internas de `parse_markdown_to_html(md_text: str) -> str`:**
1. **Normalización y guarda vacía:** Si `not md_text or not md_text.strip()`, retorna `""`. Normaliza `\r\n` y `\r` a `\n`.
2. **Extracción y protección de bloques de código cercados (` ```lang ... ``` `):**
   - Regex tolerante a espacios previos opcionales (`^[ \t]*```([a-zA-Z0-9_+#.-]*)[ \t]*\n([\s\S]*?)^[ \t]*```[ \t]*$` o cierre tolerante al final).
   - `lang_raw = (match.group(1) or "").strip()`; si está vacío usa `"código"`. Escapa `html.escape(lang_raw, quote=True)`.
   - `code_escaped = html.escape(code_body.strip("\n"), quote=False)` (preserva indentación interna y saltos de línea; no altera el contenido interno ni lo pasa por KaTeX ni por regex Markdown).
   - Genera placeholder `@@@CODE_BLOCK_{i}@@@`.
3. **Escape HTML global (Anti-XSS):**
   - Aplica `html.escape(text, quote=False)` (escapa `&`, `<`, `>`; mantiene comillas o escapa `"`/`'` de forma segura dentro de atributos en enlaces).
   - Nota: las líneas de cita `>` quedan como `&gt;`, por lo que las reglas de bloque reconocen `^(?:&gt;|>)\s*...`.
4. **Protección de código en línea y segmentos matemáticos contra formato `*`/`_`:**
   - Extrae `` `([^`\n]+)` `` a placeholders `@@@INLINE_CODE_{i}@@@` (`<code class="inline-code">...</code>`) antes de procesar negritas/cursivas y tablas/matemáticas.
   - Protege bloques matemáticos válidos (`$$...$$`, `\[...\]`, `\(...\)` y `$...$` que cumplan las reglas anti falso-positivo de §4.1) en placeholders `@@@MATH_{i}@@@` antes de aplicar `**`, `__` y `*...*`, evitando que subíndices (`x_1`, `a__b`) o multiplicaciones (`a * b * c`) dentro de LaTeX se transformen en `<i>` o `<b>`.
5. **Transformación en línea (`_format_inline`):**
   - Enlaces `[texto](url)`: valida esquema seguro (`https://`, `http://`, `file:///`, `#` o ruta relativa sin `javascript:`/`data:`/`vbscript:`); si el esquema es peligroso, renderiza solo el texto plano sin `<a>` (prevención XSS).
   - Negritas (`**...**`, `__...__`) y cursivas (`*...*`).
6. **Parser de Bloques Estructurales (máquina de estados limpia con helpers dedicados):**
   - **Callouts (`> [!NOTE|TIP|IMPORTANT|WARNING|CAUTION]`) y Citas (`> ...`):**
     - Agrupa líneas consecutivas prefijadas con `&gt;` (o `>`).
     - Si la primera línea del bloque coincide con `^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\](?:\s+(.*))?$` (case-insensitive):
       - Emite `<div class="akai-callout callout-{tipo_lower}" data-callout="{tipo_lower}">` con `<div class="callout-header"><span class="callout-badge">{ETIQUETA}</span>...</div>` (y título custom si se proveyó tras `[!TIPO]`) y `<div class="callout-body">...</div>`.
       - El cuerpo interno del callout soporta párrafos, listas, código en línea y placeholders `@@@CODE_BLOCK_N@@@` anidados.
     - Si no hay marcador `[!TIPO]`, agrupa todas las líneas continuas de cita en un único `<blockquote class="akai-quote">...</blockquote>` uniendo líneas con `<br>` entre párrafos o espacio limpio.
   - **Tablas GFM:**
     - Se activan **únicamente** cuando una línea con `|` va seguida inmediatamente por una fila separadora válida (`_is_gfm_separator_row(next_line)`): al menos una celda con `-{3,}` y marcadores opcionales `:---`, `:---:`, `---:`.
     - Split de celdas respetando barra escapada `\|` (reemplazo temporal de `\\|` antes de dividir por `|`, restaurando `|` literal dentro de la celda).
     - Alineaciones por columna mapeadas a clases CSS: `.akai-align-left`, `.akai-align-center`, `.akai-align-right`.
     - Emite `<div class="akai-table-wrap"><table class="akai-table"><thead><tr>...</tr></thead><tbody>...</tbody></table></div>`.
     - Si la fila siguiente **no** es separador GFM válido, la línea con `|` se trata como párrafo normal (cero falsos positivos).
   - **Tarjetas numeradas (`[1]`, `[2]`) vs Listas anidadas (`<ul>`, `<ol>`) y Checklists:**
     - `[N] texto` en nivel raíz (`indent == 0` y corchetes explícitos `[1]`, `[2]`): preserva exactamente `.cards-container > .card > .card-index + .card-content` (retrocompatibilidad con Spec 029 y `src/akai_brain/AGENTS.md`).
     - Listas con viñetas (`-`, `*`, `•`) y listas ordenadas estándar (`1.`) con pila de indentación (`list_stack` de tuplas `(tag, indent, is_checklist)`):
       - Permite anidación multi-nivel (`<ul>` dentro de `<ul>`/`<ol>`, `<ol>` dentro de `<ul>`/`<ol>`).
       - Ítems con marcador `[ ]` o `[x]`/`[X]` tras viñeta (`- [ ] ...`, `* [x] ...`): añaden clase `akai-checklist` al `<ul>` contenedor (o al `<li>` si mezcla ítems) y emiten `<li class="akai-check-item[ is-checked]" data-checked="true|false"><button type="button" class="akai-check-btn" role="checkbox" aria-checked="true|false" aria-label="Alternar elemento"></button><span class="akai-check-label">...</span></li>`.
   - **Encabezados (`h1`–`h6`) y Separadores (`hr.akai-hr`):** Preservados como en la implementación actual.
7. **Restauración de placeholders:** Restaura `@@@INLINE_CODE_{i}@@@`, `@@@MATH_{i}@@@` y `@@@CODE_BLOCK_{i}@@@` (en orden inverso/dependiente si un bloque de código estaba dentro de un callout o lista).

### 3.2. Activos KaTeX 100% Offline (`src/frontend/libs/katex/`)
- Se descargará el paquete oficial de KaTeX (versión estable `0.16.x`, p. ej. `0.16.11` o última `0.16.x`) durante la implementación mediante script temporal que se eliminará antes de cerrar la spec.
- Archivos finales permitidos en el repositorio bajo `src/frontend/libs/katex/`:
  - `katex.min.js`
  - `auto-render.min.js`
  - `katex.min.css`
  - `fonts/*.woff2` (exclusivamente archivos `.woff2`: `KaTeX_AMS-Regular.woff2`, `KaTeX_Caligraphic-*`, `KaTeX_Fraktur-*`, `KaTeX_Main-*`, `KaTeX_Math-*`, `KaTeX_SansSerif-*`, `KaTeX_Script-*`, `KaTeX_Size1..4-*`, `KaTeX_Typewriter-Regular.woff2`).
- Limpieza obligatoria: eliminar `.woff`, `.ttf`, `.map`, archivos `LICENSE`/`README` innecesarios o scripts/archivos comprimidos temporales; ajustar `katex.min.css` si hiciera falta para que `@font-face` apunte exclusivamente a `url(fonts/....woff2) format("woff2")` (evitando 404 silenciosos en WebView2 por fuentes `.woff`/`.ttf` ausentes).

### 3.3. Frontend Compartido (`markdown_enhancer.js` y `markdown_rich.css`)
- **`src/frontend/markdown_enhancer.js`:**
  - IIFE pura sin módulos ESM (`<script src="libs/katex/katex.min.js"></script>`, `<script src="libs/katex/contrib/auto-render.min.js"></script>` o `libs/katex/auto-render.min.js`, y `<script src="markdown_enhancer.js"></script>`).
  - `enhance(containerEl)`:
    1. Enlaza delegación de eventos una sola vez por `containerEl` (`containerEl.dataset.akaiEnhancerBound = '1'`):
       - Clic en `.code-copy-btn` → copia texto de `.code-content code` usando `copyTextWithFallback(text)`, muestra `"Copiado"` (`1600 ms`).
       - Clic en `.akai-check-btn` (o `.akai-check-item` fuera de `<a>`/<code> interactivos) → alterna `is-checked`, `data-checked` y `aria-checked`.
    2. Ejecuta `renderMathSafe(containerEl)`:
       - Paso A: si existe `window.renderMathInElement`, procesa `$$...$$`, `\[...\]` (`display: true`) y `\(...\)` (`display: false`) ignorando `['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option']` y clases `['code-block', 'code-header', 'code-content', 'inline-code', 'katex', 'akai-no-math']`, con `throwOnError: false`.
       - Paso B: recorre nodos de texto fuera de las etiquetas/clases ignoradas para detectar `$...$` inline que cumplan estrictamente la heurística anti falso-positivo (§4.1), renderizándolos mediante `window.katex.render(expr, span, { displayMode: false, throwOnError: false, strict: 'ignore', errorColor: '#E5E4E2' })` dentro de `try/catch` silencioso.
- **`src/frontend/markdown_rich.css`:**
  - Enlazado en `index.html` y `expanded.html` después de `libs/katex/katex.min.css`.
  - Paleta y tokens heredados de `:root` (`--surface-elevated`, `--surface-recessed`, `--border-subtle`, `--border-default`, `--accent-crimson`, `--accent-crimson-bright`, `--accent-crimson-deep`, `--text-platinum`, `--text-white`).
  - **Contención horizontal estricta (`260 px` Dock y Ventana Expandida):**
    - `.akai-table-wrap`: `width: 100%; max-width: 100%; overflow-x: auto; overflow-y: hidden;` con scrollbar mate de `4px`.
    - `.code-content`: `margin: 0; overflow-x: auto; white-space: pre; word-break: normal; overflow-wrap: normal;` (eliminando `overflow: hidden` en `styles.css` y `white-space: pre-wrap; word-break: break-all;` en `expanded.css`).
    - `.katex-display`: `max-width: 100%; overflow-x: auto; overflow-y: hidden; padding: 6px 2px;`.
    - En `#preview-content` (`styles.css`): cambiar `overflow: hidden` a `overflow-y: auto; overflow-x: hidden;` con scrollbar compacto de `4px` y **reemplazar** el `mask-image` doble (que desvanecía el borde derecho e invisibilizaba el botón **Copiar**) por una máscara vertical inferior sutil o degradado limpio sin recorte horizontal derecho.
  - **Estética de Callouts (*Flat Matte Dark + Regla del Rojo Puro*):**
    - `.callout-note`, `.callout-tip`: fondo `var(--surface-elevated)`, borde `1px solid var(--border-default)`, acento izquierdo `3px solid rgba(229, 228, 226, 0.55)` (`NOTE`) / `3px solid #FFFFFF` (`TIP`), icono/badge en platino/blanco.
    - `.callout-important`: tint sutil `rgba(214, 11, 11, 0.08)`, borde izquierdo `3px solid var(--accent-crimson)` (`#D60B0B`), cabecera `#FFFFFF` + badge rojo puro.
    - `.callout-warning`: tint `rgba(214, 11, 11, 0.11)`, borde izquierdo `3px solid var(--accent-crimson-bright)` (`#E11D2E`), icono/badge `#E11D2E`.
    - `.callout-caution`: tint `rgba(158, 8, 8, 0.16)`, borde `1px solid var(--accent-crimson-border)`, borde izquierdo `3px solid var(--accent-crimson-deep)` (`#9E0808`), cabecera en alto contraste rojo/blanco.
  - **Modo Deep Focus (`.dock-deep-focus`):**
    - Reglas específicas `#dock-container.dock-deep-focus #preview-content ...` y `#expanded-window.dock-deep-focus #expanded-content ...` ajustando tablas, `.code-block` y callouts sobre `var(--surface-deep-focus)` / `var(--surface-recessed)` sin alterar la identidad neutra + rojo puro.

---

## 4. Bloques Deterministas Obligatorios (`AGENTS.md` §2)

### 4.1. Bloque 1 — Contrato Exacto de Entrada/Salida de Datos

1. **Firma Python (`src/backend/markdown_parser.py` y `src/backend/core.py`):**
   ```python
   def parse_markdown_to_html(md_text: str) -> str: ...
   ```
   - **Entrada:** `md_text: str` (acepta `""`, `None` tratado de forma defensiva devolviendo `""`, saltos `\r\n`/`\r`/`\n`, UTF-8 completo, Markdown GFM, LaTeX y posible HTML crudo del LLM).
   - **Salida:** `str` con HTML semántico sanitizado contra XSS (`<script>`, tags arbitrarios escapados a `&lt;...&gt;`, enlaces `javascript:`/`data:`/`vbscript:` neutralizados a texto plano) usando exactamente estas clases/elementos estructurales:
     - **Tablas GFM:**
       `<div class="akai-table-wrap"><table class="akai-table"><thead><tr><th class="akai-align-{left|center|right}">...</th></tr></thead><tbody><tr><td class="akai-align-{left|center|right}">...</td></tr></tbody></table></div>`
     - **Bloques de código interactivos:**
       `<div class="code-block"><div class="code-header"><span class="code-lang">{lang_o_código}</span><button type="button" class="code-copy-btn" aria-label="Copiar código"><i class="bx bx-copy" aria-hidden="true"></i><span class="code-copy-label">Copiar</span></button></div><pre class="code-content"><code>{codigo_html_escaped}</code></pre></div>`
     - **Callouts:**
       `<div class="akai-callout callout-{note|tip|important|warning|caution}" data-callout="{tipo}"><div class="callout-header"><i class="bx ... callout-icon" aria-hidden="true"></i><span class="callout-title">{ETIQUETA_O_TITULO}</span></div><div class="callout-body">{html_interno}</div></div>`
     - **Citas estándar:** `<blockquote class="akai-quote">{contenido_multilínea}</blockquote>`
     - **Checklists:**
       `<ul class="akai-checklist"><li class="akai-check-item[ is-checked]" data-checked="{true|false}"><button type="button" class="akai-check-btn" role="checkbox" aria-checked="{true|false}" aria-label="Marcar tarea"></button><span class="akai-check-label">{texto}</span></li></ul>`
     - **Listas anidadas y tarjetas:**
       - Tarjetas raíz `[1]`, `[2]`: `<div class="cards-container"><div class="card"><div class="card-index">[N]</div><div class="card-content">{texto}</div></div></div>`
       - Listas estándar/anidadas: `<ul><li>...</li></ul>` y `<ol><li>...</li></ol>` con anidamiento DOM válido dentro de `<li>`.
     - **Separadores y badges/enlaces:** `<hr class="akai-hr">`, `<code class="inline-code">...</code>`, `<a href="..." target="_blank" class="akai-link">...</a>`.

2. **Contrato de Puente de Copiado (Frontend `markdown_enhancer.js` → Backend `core.py`):**
   - Texto extraído: `btn.closest('.code-block').querySelector('.code-content code').textContent` (texto plano literal, sin tags HTML, sin cabecera `.code-header`).
   - Orden obligatorio de ejecución:
     1. **Primario (Win32 nativo):** `await window.pywebview.api.copy_text_to_clipboard(plainText)` → invoca `Api.copy_text_to_clipboard(self, text: str) -> bool` → `_copy_unicode_to_win32_clipboard(text)` (`CF_UNICODETEXT`).
     2. **Respaldo (Web API):** solo si el primario no está disponible o retorna `false`/lanza excepción → `await navigator.clipboard.writeText(plainText)`.
   - Feedback UI: si cualquiera retorna éxito (`true`), agrega `.is-copied` al botón y cambia `.code-copy-label` a `"Copiado"` durante `1600 ms`, restaurando `"Copiar"` al expirar.

3. **Contrato de `renderMathSafe` / KaTeX (`src/frontend/markdown_enhancer.js`):**
   - **Delimitadores soportados:**
     - Display (`displayMode: true`): `$$...$$` y `\[...\]`.
     - Inline (`displayMode: false`): `\(...\)` y `$...$` validado.
   - **Etiquetas y clases ignoradas:**
     - `ignoredTags`: `['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option']`
     - `ignoredClasses`: `['code-block', 'code-header', 'code-content', 'inline-code', 'katex', 'akai-no-math']`
   - **Heurística determinista anti falso-positivo para `$...$` inline** (compartida en lógica equivalente entre `markdown_parser.py` para proteger formato `*`/`_` y `markdown_enhancer.js` para renderizado):
     - No debe existir salto de línea dentro de `$...$`.
     - El carácter inmediatamente posterior al `$` de apertura **no** puede ser espacio (`' '`, `'\t'`) ni otro `$`.
     - El carácter inmediatamente anterior al `$` de cierre **no** puede ser espacio (`' '`, `'\t'`) ni `\`.
     - El carácter inmediatamente posterior al `$` de cierre **no** puede ser un dígito `[0-9]` ni letra ASCII alfanumérica pegada tras precio.
     - El carácter inmediatamente anterior al `$` de apertura **no** puede ser `\` ni dígito `[0-9]` ni alfanumérico pegado.
     - **Regla anti-moneda (`$50`, `"entre $10 y $20"`):** si el `$` de apertura va seguido directamente de dígito (`^\d`), solo se considera fórmula si el interior **no** contiene palabras en prosa ni espacios separando unidades monetarias (por ej., `^\d+(?:[.,]\d+)?(?:\s+[a-zA-ZáéíóúñÁÉÍÓÚÑ]{2,}.*)$` se rechaza como falso positivo de precios tipo `"$10 y $20"`, y un `$50` aislado o `$env:PATH` sin segundo `$` válido nunca cierra par).

---

### 4.2. Bloque 2 — Modos de Fallo y Fallbacks Cubiertos

| Modo de Fallo | Causa Probable | Fallback / Comportamiento Silencioso Garantizado |
| :--- | :--- | :--- |
| **KaTeX JS/CSS ausente o no inicializado** | Archivo faltante o error de carga local en WebView2 | `typeof window.renderMathInElement !== 'function'` y `typeof window.katex === 'undefined'` abortan `renderMathSafe()` de forma silenciosa; el HTML Markdown completo se muestra intacto con las fórmulas legibles en texto plano, `0` diálogos modales. |
| **Expresión LaTeX mal formada (`$\frac{1}{$`)** | Sintaxis truncada o inválida generada por el LLM | `throwOnError: false`, `strict: 'ignore'` + `try/catch` en llamadas directas a `katex.render`: KaTeX muestra la expresión original en color neutro `#E5E4E2` sin detener el renderizado de las demás fórmulas ni del resto del documento. |
| **Fallo de `pywebview.api.copy_text_to_clipboard`** | `OpenClipboard` ocupado por otra app o ejecución fuera de PyWebView | `try/catch` captura error y activa automáticamente `navigator.clipboard.writeText(plainText)`. Si ambos fallan, el botón permanece silenciosamente en `"Copiar"` sin colgar la UI ni lanzar alertas del navegador. |
| **Fallo de `navigator.clipboard.writeText`** | Restricción de permisos o contexto no seguro en WebView2 | Al ser el primario `pywebview.api.copy_text_to_clipboard` (Win32 `CF_UNICODETEXT` con 3 reintentos de `OpenClipboard`), el copiado funciona en WebView2 sin pedir permisos al usuario ni usar el fallback Web. |
| **Inyección HTML / XSS (`<script>`, `onerror=`, `javascript:`)** | Contenido malicioso o etiquetas HTML literales en respuesta LLM | `html.escape` previo en backend neutraliza todo HTML arbitrario; esquema de enlaces en `parse_markdown_to_html` bloquea `javascript:` / `data:` / `vbscript:`. El botón Copiar obtiene `code.textContent` como texto plano inocuo. |
| **Falsos positivos de `$` (`$50`, `$env:PATH`, `entre $10 y $20`)** | Prosa financiera o variables PowerShell/Bash | Ignorado dentro de `<pre>`/`<code>` y filtrado por la heurística anti-moneda/espacios en `markdown_parser.py` + `markdown_enhancer.js`. |
| **Tabla malformada sin fila separadora GFM** | Texto con barras `|` en prosa o comando | `_is_gfm_separator_row` retorna `False`; el bloque se renderiza como párrafo estándar `<p>` sin romper la estructura DOM. |
| **Código cercado dentro de Callouts o Listas** | Respuesta técnica con `> [!TIP]` + bloque ` ``` ` | El placeholder `@@@CODE_BLOCK_N@@@` sobrevive dentro del body del callout o ítem de lista y se restaura como `.code-block` completo con botón Copiar funcional. |
| **Tabla o ecuación ancha en `260 px` (Dock)** | Múltiples columnas o fórmula `$$...$$` extensa | `.akai-table-wrap` y `.katex-display` absorben el scroll con `overflow-x: auto; max-width: 100%;`; `#preview-content` mantiene `overflow-x: hidden`, protegiendo la geometría del Dock y de `#right-column`. |

---

### 4.3. Bloque 3 — Pruebas Deterministas Reproducibles

Todos los comandos están formateados estrictamente para **Git Bash** conforme a `ENVIRONMENT.md`:

1. **Harness base de gobernanza, compilación, recursos e higiene (sin modificar `tools/qa_baseline.py`):**
   ```bash
   ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs
   ```
2. **Suite determinista `unittest` estándar sobre `parse_markdown_to_html` (`0` dependencias externas):**
   ```bash
   ./.venv/Scripts/python.exe -m unittest tests/test_markdown_parser.py
   ```
3. **Auditoría estática de operación 100% offline en KaTeX y protección de archivos intactos:**
   ```bash
   git diff -- src/backend/tray_manager.py requirements.txt tools/qa_baseline.py
   ```
   *(Debe retornar salida vacía. Además, inspeccionar `src/frontend/libs/katex/`, `index.html` y `expanded.html` confirmando `0` referencias HTTP/HTTPS para KaTeX y solo `.woff2` en `fonts/`).*
4. **Prueba E2E real en PyWebView (Dock `260 px` + Ventana Expandida + Deep Focus + Portapapeles Win32):**
   - Limpiar instancia previa e iniciar Akai en modo prueba real, inyectando un payload mixto (tabla GFM ancha de 5 columnas, 5 tipos de callout, checklist interactivo, lista anidada, bloque de código Python/PowerShell con caracteres `< > &` y saltos de línea, fórmulas `$...$`, `$$...$$`, `\(...\)`, `\[...\]`, precios `$50` / `"entre $10 y $20"`, variable `$env:PATH` y fórmula rota `$\frac{1}{$`) sobre `setSplitView` (Dock) y `expand_to_large` (`expanded_window`), probando clic real en **Copiar** y verificando `CF_UNICODETEXT` en portapapeles de Windows, toggle de checklist y modo Deep Focus (`Neon High`), finalizando con `taskkill //F //IM pythonw.exe 2>/dev/null || true` y limpieza de cualquier script temporal.

---

## 5. Impacto en `src/akai_brain/AGENTS.md`

En `src/akai_brain/AGENTS.md` (sección `### Directiva de Compatibilidad del Parser Markdown en modulo_izquierdo`, líneas 20–26):
- **Eliminar** las prohibiciones temporales #1 (tablas Markdown) y #3 (notación LaTeX).
- **Conservar intacto** el contrato JSON de 4 campos (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`) y la regla de que `voz` nunca contiene Markdown, código ni LaTeX crudo.
- **Documentar de forma concisa** la nueva guía de formato enriquecido en `modulo_izquierdo`:
  - **Tablas GFM (`| col | col |`):** comparativas, parámetros y resúmenes tabulares breves.
  - **KaTeX (`$...$` en línea, `$$...$$` en bloque):** fórmulas matemáticas, físicas y métricas científicas.
  - **Callouts (`> [!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`):** notas, recomendaciones y advertencias técnicas críticas.
  - **Checklists (`- [ ]`, `- [x]`) y listas anidadas:** pasos verificables y jerarquías.
  - **Bloques de código (` ```lenguaje `):** siempre especificar lenguaje (`python`, `powershell`, `bash`, `json`, etc.) para habilitar la cabecera y el botón de copiado rápido.
  - **Tarjetas numeradas (`[1]`, `[2]`):** conservar para listados de resultados de archivos o resúmenes numerados destacados.
