# Tareas de Implementación — Spec 030: Markdown Enriquecido y LaTeX Offline (KaTeX)

**Plan de referencia:** [plan.md](plan.md)  
**Spec de referencia:** [spec.md](spec.md)  
**Restricción explícita:** NO modificar `tools/qa_baseline.py`, `src/backend/tray_manager.py` ni `requirements.txt`.

---

## Fase A — Activos Offline de KaTeX
- [x] **T1 (Vendorización limpia de KaTeX offline):** Descargar el release oficial mínimo de KaTeX (`0.16.x`) y extraer únicamente `katex.min.js`, `auto-render.min.js`, `katex.min.css` y `fonts/*.woff2` dentro de `src/frontend/libs/katex/`. Eliminar cualquier fuente legacy (`.woff`, `.ttf`), archivos `.map` y archivos comprimidos/temporales. Ajustar `@font-face` en `katex.min.css` si referencia formatos `.woff`/`.ttf` eliminados para evitar errores 404 en WebView2.

## Fase B — Parser Backend y Pruebas Unitarias (`unittest`)
- [x] **T2 (Módulo puro `src/backend/markdown_parser.py`):** Implementar el motor `parse_markdown_to_html(md_text: str) -> str` y sus helpers internos cohesivos (`is_valid_inline_math`, protección de bloques de código y matemáticas, escape HTML anti-XSS, validación segura de esquemas en enlaces, parser de tablas GFM con `\|` escapado y alineación, parser de callouts `[!NOTE|TIP|IMPORTANT|WARNING|CAUTION]`, citas agrupadas `.akai-quote`, tarjetas `[N]`, listas anidadas `<ul>`/`<ol>` por indentación y checklists `.akai-checklist` con `<button type="button" class="akai-check-btn">`).
- [x] **T3 (Integración en `src/backend/core.py`):** Reemplazar el cuerpo regex antiguo de `parse_markdown_to_html` en `src/backend/core.py` delegando limpiamente al módulo `markdown_parser.parse_markdown_to_html`, manteniendo exacta la firma pública y verificando que `Api.copy_text_to_clipboard` y la inyección en `dock_window` / `expanded_window` permanezcan compatibles sin efectos secundarios.
- [x] **T4 (Suite determinista `tests/test_markdown_parser.py`):** Crear pruebas unitarias usando exclusivamente `unittest` estándar de Python cubriendo: tablas GFM con alineación y `\|` escapado, no-tablas sin separador, 5 tipos de callouts (case-insensitive y multilínea con código/listas dentro), citas continuas, listas anidadas multi-nivel, checklists `- [ ]`/`- [x]`, tarjetas `[1]`/`[2]`, bloques de código con lenguaje/sin lenguaje y botón `.code-copy-btn`, preservación de `$...$`/`$$...$$`/`\[...\]`/`\(...\)` frente a `*`/`_`, anti falso-positivo de `$50`/`$env`, y sanitización XSS (`<script>`, `javascript:`).

## Fase C — Helper JS y Hoja CSS Compartida (Paridad Dock / Ventana Expandida)
- [x] **T5 (Helper JS compartido `src/frontend/markdown_enhancer.js`):** Implementar IIFE `window.AkaiMarkdownEnhancer.enhance(containerEl)` con: (1) delegación única de eventos para `.code-copy-btn` extrayendo `code.textContent`, ejecutando `window.pywebview.api.copy_text_to_clipboard` primero y `navigator.clipboard.writeText` como respaldo, mostrando `"Copiado"` durante `1600 ms` sin saltos de layout; (2) toggle efímero de `.akai-check-btn` / `.akai-check-item` en el DOM; y (3) `renderMathSafe(containerEl)` invocando `renderMathInElement` sobre `$$`/`\[`/`\(` + walker seguro para `$...$` inline con heurística anti falso-positivo y `throwOnError: false` silencioso.
- [x] **T6 (Estilos compartidos `src/frontend/markdown_rich.css`):** Diseñar los estilos bajo **Flat Matte Dark Surface Elevation**, **Regla del Rojo Puro** y soporte **Deep Focus (`Neon High`)** para: `.akai-table-wrap` / `.akai-table`, `.akai-callout` (`note`/`tip` en mate neutro; `important`/`warning`/`caution` en acentos `#D60B0B`/`#E11D2E`/`#9E0808`), `.akai-quote`, `.code-block` / `.code-header` / `.code-copy-btn` / `.code-content` (`white-space: pre`, sin `word-break: break-all`, scroll horizontal encapsulado), `.akai-checklist` / `.akai-check-item` / `.akai-check-btn`, listas anidadas, badges y `.katex` / `.katex-display` con scrollbars finos y `@media (prefers-reduced-motion: reduce)`.

## Fase D — Integración en Dock y Ventana Expandida
- [x] **T7 (Dock Compacto — `index.html`, `app.js`, `styles.css`):**
  - Enlazar `libs/katex/katex.min.css`, `markdown_rich.css`, `libs/katex/katex.min.js`, `libs/katex/auto-render.min.js` y `markdown_enhancer.js` en `src/frontend/index.html` (todo local, antes de `app.js`).
  - Llamar a `window.AkaiMarkdownEnhancer.enhance(previewContent)` dentro de `window.setSplitView` en `src/frontend/app.js`.
  - Actualizar `#preview-content` en `src/frontend/styles.css` (`overflow-y: auto; overflow-x: hidden;`, scrollbar compacto y eliminación del `mask-image` derecho para no ocultar botones **Copiar** ni columnas scrolleables; quitar `overflow: hidden` de `#preview-content .code-content`).
- [x] **T8 (Ventana Expandida — `expanded.html`, `expanded.js`, `expanded.css`):**
  - Enlazar `libs/katex/katex.min.css`, `markdown_rich.css`, `libs/katex/katex.min.js`, `libs/katex/auto-render.min.js` y `markdown_enhancer.js` en `src/frontend/expanded.html` (todo local, antes de `expanded.js`).
  - Llamar a `window.AkaiMarkdownEnhancer.enhance(expandedContent)` dentro de `window.enterContentMode` y `window.updateExpandedContent` en `src/frontend/expanded.js`.
  - Limpiar `src/frontend/expanded.css` eliminando `white-space: pre-wrap; word-break: break-all;` de `.code-content` y delegando las reglas enriquecidas a `markdown_rich.css` preservando la especificidad y estética de `#expanded-content` y Deep Focus.

## Fase E — Directivas del Cerebro y Verificación QA
- [x] **T9 (Actualización de `src/akai_brain/AGENTS.md`):** Eliminar las prohibiciones temporales de tablas Markdown y notación LaTeX; documentar de forma concisa cuándo y cómo aprovechar tablas GFM, KaTeX, callouts, checklists, listas anidadas y bloques de código con lenguaje en `modulo_izquierdo`, preservando intacto el contrato JSON de 4 campos.
- [x] **T10 (Auditoría completa y limpieza):** Ejecutar la planilla [testing-checklist.md](testing-checklist.md) al 100% (harness base, `unittest`, auditoría offline/archivos protegidos y prueba E2E real en PyWebView Dock + Expanded + Deep Focus + portapapeles Win32), verificando `0` procesos zombi y eliminando cualquier archivo temporal de prueba.
