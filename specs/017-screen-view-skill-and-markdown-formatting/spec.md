# Especificación Técnica: Spec 017 — Habilidad Nativa de Inspección de Pantalla y Directivas de Formato Markdown

## Resumen Ejecutivo
Esta especificación formaliza e integra en Akai dos capacidades esenciales de interacción multimodal y presentación visual:
1. **Habilidad Nativa de Inspección Visual (`akai-screen-view`):** Integración de una skill nativa oficial en `src/akai_brain/.agents/skills/akai-screen-view/` que permite a Akai capturar el escritorio virtual (soporte multi-monitor completo) o la ventana activa en primer plano mediante llamadas directas a las APIs Win32/GDI (`BitBlt`, `CAPTUREBLT`, `GetVirtualScreen`), incorporando la imagen a su contexto multimodal para análisis de errores, código y ventanas, y garantizando su auto-eliminación inmediata del disco sin dejar residuos temporales (*Zero-Clutter*).
2. **Directivas de Compatibilidad del Parser Markdown en `modulo_izquierdo`:** Reglas explícitas en `src/akai_brain/AGENTS.md` que prohíben la generación de tablas Markdown (`| col |`) y fórmulas LaTeX (`$...$`) que no son soportadas por el motor ligero regex `parse_markdown_to_html` de PyWebView, estandarizando el formato en Tarjetas Glassmorphism `[1]`, `[2]`, viñetas `•` y texto Unicode limpio.

---

## 1. Requisitos Funcionales (RF)

- **RF-1: Captura de Pantalla Completa Virtual (Multi-monitor):** La utilidad `capture_screen.py` debe capturar todo el espacio de escritorio virtual abarcando los múltiples monitores configurados en Windows (`SM_XVIRTUALSCREEN`, `SM_YVIRTUALSCREEN`, `SM_CXVIRTUALSCREEN`, `SM_CYVIRTUALSCREEN`), manejando orígenes de coordenadas negativos.
- **RF-2: Captura Específica de Ventana Activa (`--active-window`):** Soporte para el flag `--active-window` que obtiene el handle de la ventana en primer plano (`GetForegroundWindow` y `GetWindowRect`) y recorta exclusivamente dicha ventana.
- **RF-3: Integración de DPI Awareness V2:** Invocación previa de `SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)` con degradación a `SetProcessDpiAwareness(2)` para evitar distorsiones o recortes por escalado en monitores de alta densidad (2K / 4K).
- **RF-4: Protocolo de Auto-Limpieza Obligatoria (Zero Clutter):** Akai debe ejecutar la eliminación del archivo temporal (`Remove-Item "$env:TEMP\akai_screen_capture.png" -Force`) inmediatamente después de leer la imagen y antes de emitir la respuesta final. Además, `capture_screen.py` debe aplicar limpieza defensiva previa de capturas obsoletas antes de iniciar una nueva.
- **RF-5: Registro de la 4ª Skill Oficial en `AGENTS.md`:** Actualización del catálogo de habilidades de Akai en `src/akai_brain/AGENTS.md` para reconocer formalmente `akai-screen-view` junto a las 3 habilidades preexistentes.
- **RF-6: Directiva de Formato Seguro en `modulo_izquierdo`:** Inyección de directivas en `AGENTS.md` que prohíben tablas Markdown (`| ... |`) y sintaxis LaTeX, exigiendo listas con viñetas `•` o tarjetas Glassmorphism (`[1]`, `[2]`) compatibles al 100% con `parse_markdown_to_html`.

---

## 2. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware & Rendimiento):** La captura de pantalla debe completarse en menos de 200 ms sin dependencias pesadas de navegador ni software de terceros.
- **RNF-2 (Liberación Estricta de Recursos GDI):** Todos los handles de device context (`ReleaseDC`, `DeleteDC`), bitmaps (`DeleteObject`) y desktop handles (`CloseDesktop`) deben liberarse en bloques `finally`.
- **RNF-3 (Compatibilidad de Parser):** Cero excepciones en `json.loads` o `parse_markdown_to_html` en el backend de Python al procesar respuestas generadas por Akai.

---

## 3. Criterios de Aceptación
1. La ejecución de `capture_screen.py` devuelve `{"status": "ok", "path": "...", "width": ..., "height": ...}`.
2. La ejecución con `--active-window` recorta la ventana en primer plano con éxito.
3. El archivo `%TEMP%\akai_screen_capture.png` se auto-elimina y no quedan archivos zombi en disco.
4. `src/akai_brain/AGENTS.md` documenta con precisión las 4 skills y las restricciones de formato en el panel izquierdo.
