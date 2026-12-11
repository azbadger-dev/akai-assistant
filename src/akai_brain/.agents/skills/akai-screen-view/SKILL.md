---
name: akai-screen-view
description: Captura instantánea de la pantalla activa o del escritorio virtual en Windows mediante la API Win32/GDI para inspección visual y análisis multimodal, con auto-eliminación inmediata del archivo temporal (Zero Clutter).
---

# Skill: akai-screen-view

Esta habilidad permite a Akai inspeccionar visualmente lo que el usuario tiene abierto en sus pantallas (código, errores, diagramas, páginas web, PDFs, interfaces de programas) cuando solicita:
- "Mira mi pantalla..."
- "¿Qué ves en mi pantalla?"
- "Analiza lo que tengo aquí abierto"
- "Revisa este error que tengo en pantalla"
- "Revisa esta ventana activa"

## Protocolo de Ejecución en 3 Fases

### Fase 1: Captura Instantánea en Segundo Plano
Ejecuta el script de captura nativo mediante `run_command`:

1. **Captura Completa del Escritorio Virtual (Multi-monitor por defecto):**
   ```powershell
   ..\..\.venv\Scripts\python.exe .agents\skills\akai-screen-view\scripts\capture_screen.py
   ```
2. **Captura Exclusiva de la Ventana Activa en Primer Plano:**
   ```powershell
   ..\..\.venv\Scripts\python.exe .agents\skills\akai-screen-view\scripts\capture_screen.py --active-window
   ```

El script retornará un JSON determinista:
```json
{"status": "ok", "path": "C:\\Users\\<Usuario>\\AppData\\Local\\Temp\\akai_screen_capture.png", "width": 2560, "height": 3120, "mode": "virtual_screen"}
```

### Fase 2: Inspección Visual y Análisis Multimodal
Lee la imagen capturada para incorporarla a tu contexto multimodal utilizando `read_file`:
```powershell
read_file(Path="C:\Users\<Usuario>\AppData\Local\Temp\akai_screen_capture.png")
```
Analiza minuciosamente el contenido visual (código, stack traces, interfaces, botones, texto) para formular la respuesta técnica exacta para el usuario (respetando los datos y trato registrados en `long_term_memory.json` cuando existan).

### Fase 3: Auto-Limpieza Obligatoria (Zero Clutter)
Inmediatamente después de haber leído la imagen y **antes** de emitir tu respuesta final, ejecuta el comando de borrado seguro mediante `run_command`:
```powershell
Remove-Item "$env:TEMP\akai_screen_capture.png" -Force -ErrorAction SilentlyContinue
```
No dejes ningún archivo residual en disco.

---

## Formato de Respuesta
- En `voz`: Explica de forma natural, fluida y directa lo que detectaste en pantalla y la solución o respuesta técnica correspondiente.
- En `texto_orbe`: Resumen muy breve de lo detectado (máximo 60 caracteres).
- En `modulo_izquierdo`: Si el análisis requiere resaltar código, pasos verificables, comparativas, advertencias técnicas o fórmulas matemáticas, formatéalo en Markdown enriquecido siguiendo las directivas de `AGENTS.md` (tablas GFM, bloques de código ` ```lenguaje `, callouts `> [!NOTE]`/`[!WARNING]`, listas/checklists, tarjetas numeradas `[1]`/`[2]` y notación LaTeX/KaTeX). Si es una confirmación simple, usa `null`.
- En `espera_respuesta`: `false` si el diagnóstico concluye la tarea; `true` si requiere que el usuario confirme una acción sobre lo visto en pantalla.
