# Hotfix HF-024: Aislar Emparejamiento de Delimitadores `$...$` por Celda en Tablas GFM (`markdown_parser.py`)

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-11
- **Archivos Afectados:** `src/backend/markdown_parser.py`, `tests/test_markdown_parser.py`
- **Área:** Backend / Markdown Parser

## 1. Síntoma o Requisito Express
En pruebas reales tras la Spec 030 (Idea #12 en `docs/akai_ideas.md` y captura `Screenshot 2026-12-11 172059.png`), cuando una fila de tabla GFM contiene un `$` aislado o inválido en una celda (ej. `$USD`, `$50` o `\text` convertido en TAB `\t` por escape JSON) y otra fórmula `$...$` en una columna posterior, `_extract_inline_code_and_math` en `src/backend/markdown_parser.py` emparejaba ambos `$` cruzando el separador de columna `|`. Al quedar el `|` encapsulado dentro de `\x00MATH:idx\x00`, `len(headers) != len(alignments)` fallaba y toda la tabla colapsaba en un párrafo plano ilegible.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** `_extract_inline_code_and_math()` buscaba pares `$...$` a lo largo de toda la línea completa antes de identificar y segmentar las filas pertenecientes a tablas GFM, permitiendo que un candidato `$...$` consumiera barras `|` separadoras entre columnas distintas.
- **Intervención:**
  - En `src/backend/markdown_parser.py`:
    * Añadido `_detect_gfm_table_line_indices(lines)` para detectar filas de cabecera, delimitador y cuerpo pertenecientes a tablas GFM válidas tras extraer `` `...` ``.
    * Refactorizada la extracción matemática en `_extract_math_in_segment()` / `_extract_inline_dollar_math()` de modo que las filas de tabla GFM se procesan **celda por celda** separando por `|` no escapado (protegiendo `\|` como `\x00PIPE\x00` y restaurándolo incluso dentro de `math_segments`), mientras los bloques fuera de tablas conservan soporte completo para `$$...$$`/`\[...\]` multilínea y `$|x|$` en prosa.
  - En `tests/test_markdown_parser.py`:
    * Añadidas pruebas unitarias para `| Total ($USD) | Flujo ($\Delta H$) |`, `| Precio $50 | ($x^2$) |`, tabla termodinámica mixta con `\text` corrupto (`\t`) y preservación de `$a \| b$` en celdas y `$|x|$` en prosa.

## 3. Tareas Atómicas
- [x] T1: Aislar extracción de fórmulas `$...$` por celda en filas de tablas GFM dentro de `src/backend/markdown_parser.py`.
- [x] T2: Añadir cobertura determinista `unittest` en `tests/test_markdown_parser.py`.
- [x] T3: Auditoría técnica y verificación E2E en PyWebView.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] `python -m unittest tests/test_markdown_parser.py` = `OK`.
- [x] Verificación real en PyWebView confirmando renderizado de tabla GFM mixta sin colapso.
- [x] Cero excepciones en `logs/akai.log` y `0` procesos zombi (`pythonw.exe`/`python.exe`).
- [x] Comandos de validación en Git Bash listos.
