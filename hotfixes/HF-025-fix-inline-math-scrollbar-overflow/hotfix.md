# Hotfix HF-025: Eliminar Scrollbars Horizontales Espurias en Fórmulas LaTeX En Línea (`.akai-inline-math`)

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-11
- **Archivos Afectados:** `src/frontend/markdown_rich.css`, `src/frontend/markdown_enhancer.js`
- **Área:** Frontend / CSS & DOM KaTeX

## 1. Síntoma o Requisito Express
En capturas reales del Previsualizador y Ventana Expandida (`Screenshot 2026-12-11 171526.png`..`172059.png`), prácticamente cualquier expresión KaTeX en línea `$...$` con subíndices o fracciones cortas (`$x_{A0}$`, `$x_{B0}$`, `$N_{Az}$`, `$N_{Bz}$`, `$-2569.80 \dot{m}_5$`, etc.) mostraba una barra horizontal gris debajo aunque cupiera con enorme holgura en el ancho disponible.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** En `src/frontend/markdown_rich.css`, `.akai-inline-math` forzaba `display: inline-block; overflow-x: auto; overflow-y: hidden; vertical-align: middle;` en todas las fórmulas `$...$` sin distinción. Dado que los glifos cursivos de KaTeX y los subíndices/fracciones sobresalen 1–2 px del avance tipográfico de su caja `inline-block` (`scrollWidth = clientWidth + 2px`, `scrollHeight > clientHeight`), WebView2/Chromium activaba permanentemente la barra horizontal de `4 px` en expresiones cortas.
- **Intervención:**
  - `src/frontend/markdown_rich.css`: `.akai-inline-math` pasa por defecto a `display: inline; vertical-align: baseline;` (`0` scrollbars espurias y alineación tipográfica natural), reservando `.akai-inline-math.is-scrollable` (`display: inline-block; max-width: 100%; overflow-x: auto; overflow-y: hidden; vertical-align: middle; padding: 3px 3px 5px 1px;`) exclusivamente para fórmulas individuales que realmente superen el ancho de su bloque contenedor.
  - `src/frontend/markdown_enhancer.js`: implementado `updateScrollableInlineMath(containerEl)` tras `renderMathSafe` (con `requestAnimationFrame` y `ResizeObserver` por contenedor), activando `.is-scrollable` únicamente cuando una fórmula fuera de `<table>` excede el ancho útil de su contenedor padre visible (`clientWidth > 0 && mathWidth > availWidth`).

## 3. Tareas Atómicas
- [x] T1: Cambiar `.akai-inline-math` por defecto a `display: inline` y acotar scroll a `.is-scrollable` en `src/frontend/markdown_rich.css`.
- [x] T2: Implementar detección reactiva de desbordamiento real en `src/frontend/markdown_enhancer.js`.
- [x] T3: Auditoría visual real en PyWebView (Dock `260 px` y Ventana Expandida).

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] En PyWebView real, expresiones cortas/medianas (`$x_{A0}$`, `$N_{Az}$`, `$-2569.80\dot{m}_5$`, fracciones) no presentan barra horizontal alguna (`!el.classList.contains('is-scrollable')`).
- [x] Fórmulas `$...$` genuinamente más anchas que el contenedor (`232 px` en Dock `260 px`) activan `.is-scrollable` con scroll horizontal encapsulado sin desbordar `#preview-content`.
- [x] Cero excepciones JS/log y `0` procesos zombi (`pythonw.exe`/`python.exe`).
- [x] Comandos de validación en Git Bash listos.
