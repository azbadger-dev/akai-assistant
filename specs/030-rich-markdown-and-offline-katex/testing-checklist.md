# Planilla de Verificación QA — Spec 030: Markdown Enriquecido y LaTeX Offline (KaTeX)

**Entorno:** Windows 11 · Git Bash (`ENVIRONMENT.md`)  
**Regla de Cierre:** Todos los ítems deben marcar **PASA (`[x]`)** con evidencia verificada antes de cerrar la Spec 030.  
**Veredicto Final QA:** `16/16 PASA` (`qa_baseline.py` PASS · `unittest` 15/15 OK en `0.002s` · E2E real PyWebView `edgechromium` Dock `260 px` + Ventana Expandida + Deep Focus + Portapapeles Win32 `CF_UNICODETEXT` · `0` procesos zombi)

---

## Paso 1 — Harness Base Obligatorio (Zero-Bloatware, Higiene y Gobernanza)

- [x] **QA-01 (Baseline SDD):** Ejecutar en Git Bash:
  ```bash
  ./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs
  ```
  - **PASA:** Código de salida `0`; compilación limpia, privacidad OK, presupuesto `MEMORY.md`/`AGENTS.md` OK, `tray_manager.py` y `requirements.txt` intactos.
  - **FALLA:** Cualquier advertencia crítica o código de salida distinto de `0`.

---

## Paso 2 — Pruebas Unitarias Deterministas (`unittest` estándar)

- [x] **QA-02 (Suite Parser Markdown):** Ejecutar en Git Bash:
  ```bash
  ./.venv/Scripts/python.exe -m unittest tests/test_markdown_parser.py
  ```
  - **PASA:** `100%` de tests `OK` (`0` errores, `0` skips, `< 0.5s`, sin abrir ventanas ni inicializar audio/Win32).
  - **FALLA:** Cualquier fallo, skip o importación con efectos secundarios del SO.

---

## Paso 3 — Auditoría Estática Offline y Archivos Protegidos

- [x] **QA-03 (Archivos Protegidos Intactos):** Ejecutar:
  ```bash
  git diff -- src/backend/tray_manager.py requirements.txt tools/qa_baseline.py
  ```
  - **PASA:** Salida completamente vacía (`0` líneas modificadas en los tres archivos).
  - **FALLA:** Cualquier cambio detectado en `tray_manager.py`, `requirements.txt` o `tools/qa_baseline.py`.

- [x] **QA-04 (Bundle KaTeX Mínimo y 100% Offline):** Inspeccionar `src/frontend/libs/katex/`, `src/frontend/index.html` y `src/frontend/expanded.html`:
  - **PASA:** Existen `katex.min.js`, `auto-render.min.js`, `katex.min.css` y `fonts/*.woff2`; `0` archivos `.woff`/`.ttf`/`.zip`/`.tgz` temporales; `0` URLs remotas (`cdn.jsdelivr.net`, `unpkg.com`, `cdnjs`, etc.) asociadas a KaTeX en HTML/CSS/JS; `katex.min.css` no genera 404 de fuentes en WebView2.
  - **FALLA:** Presencia de CDNs para KaTeX, fuentes legacy o archivos temporales sin limpiar.

- [x] **QA-05 (Directivas del Cerebro en `src/akai_brain/AGENTS.md`):** Revisar `src/akai_brain/AGENTS.md`:
  - **PASA:** Se eliminaron las prohibiciones contra tablas Markdown y LaTeX; existe guía concisa para tablas GFM, KaTeX, callouts, checklists, listas anidadas y bloques de código con lenguaje; se conserva intacto el contrato JSON de 4 campos (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
  - **FALLA:** Permanecen prohibiciones obsoletas o se alteró el contrato de 4 campos JSON.

---

## Paso 4 — Verificación E2E Real en PyWebView (Dock `260 px` + Ventana Expandida + Deep Focus)

> Previamente limpiar procesos previos en Git Bash: `taskkill //F //IM pythonw.exe 2>/dev/null || true`. Lanzar instancia real de PyWebView e inyectar payload mixto completo en `modulo_izquierdo` (verificando tanto `#preview-content` en Dock como `#expanded-content` en Ventana Expandida y modo Deep Focus `Neon High`).

- [x] **QA-06 (RF-1: Tablas GFM y Contención Horizontal en `260 px` y Expandida):**
  - **PASA:** Tabla de 5 columnas con alineaciones (`:---`, `:---:`, `---:`), formato en línea (`**bold**`, `` `code` ``, `$x^2$`) y pipe escapado `\|` se renderiza como `<table>` alineada; únicamente `.akai-table-wrap` desplaza horizontalmente; `#preview-module` (`260 px`) y `#right-column` no se deforman ni aparece scroll horizontal global.
  - **FALLA:** Columnas colapsadas en texto, `\|` partido en columnas falsas o desbordamiento del ancho de `260 px`.

- [x] **QA-07 (RF-2: Bloques de Código Interactivos y Copiado Real Win32):**
  - **PASA:** En `#preview-content` y `#expanded-content`, cada bloque muestra `.code-lang` (o `"código"` si no tiene lenguaje) y botón **Copiar** visible (no desvanecido por máscaras CSS en Dock); al pulsar **Copiar** en un snippet con `<script>`, `&`, comillas y saltos de línea multilínea, el botón cambia a `"Copiado"` (`~1.6s`) sin saltos de diseño y el portapapeles de Windows (`CF_UNICODETEXT`) recibe el texto plano exacto sin escapar y sin cabecera; líneas largas usan `white-space: pre` + scroll horizontal encapsulado (sin `word-break: break-all`).
  - **FALLA:** Botón oculto/inoperante en Dock o Expandida, texto copiado con `&lt;`/`&amp;` o con la cabecera del lenguaje, o palabras partidas por `break-all`.

- [x] **QA-08 (RF-3: Callouts *Flat Matte Dark* + Regla del Rojo Puro y Citas):**
  - **PASA:** `[!NOTE]` y `[!TIP]` usan superficie mate neutra grafito/platino (`0` azul/verde/morado); `[!IMPORTANT]`, `[!WARNING]` y `[!CAUTION]` usan exclusivamente acentos rojo puro/carmesí (`#D60B0B`/`#E11D2E`/`#9E0808`, `0` amarillo/naranja); citas estándar `>` multilínea aparecen agrupadas en `.akai-quote` diferenciadas de callouts.
  - **FALLA:** Colores arcoíris fuera de la constitución o colapso de callouts multilínea.

- [x] **QA-09 (RF-4: Listas Anidadas, Checklists Efímeros, Tarjetas y `<hr>`):**
  - **PASA:** Listas anidadas de 2–3 niveles mantienen sangría legible en `260 px` y Expandida; tarjetas `[1]`/`[2]` y `<hr class="akai-hr">` mantienen fidelidad visual; hacer clic en casillas de checklist alterna el estado visual marcado/desmarcado en ambas vistas durante la sesión activa sin crear `<input>` de texto ni escribir archivos en disco.
  - **FALLA:** Pérdida de jerarquía anidada, checklist no interactivo o regresión en tarjetas `[1]`/`[2]`.

- [x] **QA-10 (RF-5: Renderizado KaTeX Offline en Dock y Expandida):**
  - **PASA:** Se renderizan nítidamente `$a^2 + b^2 = c^2$`, `\(E = mc^2\)`, `$$\sum_{i=1}^{n} i^2 = \frac{n(n+1)(2n+1)}{6}$$` y `\[ \int_0^\infty e^{-x^2}\,dx \]`; fórmulas display largas tienen scroll horizontal encapsulado propio sin recortar signos ni ensanchar `260 px`.
  - **FALLA:** Delimitadores crudos sin renderizar, fuentes faltantes (cajas/símbolos rotos) o desbordamiento del Dock.

- [x] **QA-11 (Paridad Visual en Modo Deep Focus `Neon High`):**
  - **PASA:** Activando `.dock-deep-focus`, tablas, callouts, bloques de código, checklists y KaTeX mantienen contraste nítido sobre obsidiana mate `94%`, borde neutro y riel rojo `2px`, tanto en Dock como en Ventana Expandida.
  - **FALLA:** Elementos ilegibles, fondos desalineados o halos cromáticos prohibidos.

---

## Paso 5 — Estrés, Casos Límite y Tolerancia a Fallos Silenciosa

- [x] **QA-12 (Protección de `$` y Bloques de Código contra Falsos Positivos):**
  - **PASA:** `"El SSD cuesta $89 y entre $10 y $20 sube a $50; revisa $env:USERPROFILE"` permanece literal sin cursivas matemáticas; código dentro de `` `...` `` o ` ``` ` con `$x = 10` o `$$\frac{a}{b}$$` no se transforma por KaTeX y se copia literal.
  - **FALLA:** `"89 y entre "` convertido en ecuación o `$` dentro de `<pre>`/`<code>` alterado.

- [x] **QA-13 (Degradación Elegante ante LaTeX Inválido y KaTeX Ausente):**
  - **PASA:** Inyectar `$\frac{1}{$` junto con Markdown válido muestra la fórmula rota legible en tono neutro sin lanzar excepciones no capturadas, sin bloquear el resto del contenido y sin ventanas de error; simular `window.renderMathInElement = undefined` renderiza todo el Markdown intacto de forma silenciosa.
  - **FALLA:** Excepción JS que rompe `setSplitView`/`enterContentMode` o deja vacío el panel.

- [x] **QA-14 (Seguridad XSS y Tablas Malformadas):**
  - **PASA:** Inyectar `<script>alert(1)</script>`, `<img src=x onerror=alert(1)>`, `[x](javascript:alert(1))` y una línea `a | b | c` sin fila separadora `---`: no se ejecuta JS, los tags se muestran literales escapados, el enlace peligroso queda neutralizado y `a | b | c` se renderiza como párrafo normal.
  - **FALLA:** Ejecución de script, atributo `href="javascript:..."` en el DOM o falsa tabla.

- [x] **QA-15 (Resiliencia del Puente de Copiado):**
  - **PASA:** Si `pywebview.api.copy_text_to_clipboard` falla o retorna `false` en prueba controlada, activa automáticamente `navigator.clipboard.writeText`; si ambos fallan, no lanza error modal ni congela la UI.
  - **FALLA:** Excepción no capturada o fallo silencioso cuando el fallback Web estaba disponible.

- [x] **QA-16 (Cierre Limpio e Higiene Post-QA):**
  - **PASA:** `0` procesos `python.exe`/`pythonw.exe` zombi tras cerrar prueba (`Get-Process` limpio); `0` scripts, capturas o archivos temporales residuales en la raíz o `specs/030-rich-markdown-and-offline-katex/`.
  - **FALLA:** Procesos huérfanos o archivos temporales dejados en el repositorio.
