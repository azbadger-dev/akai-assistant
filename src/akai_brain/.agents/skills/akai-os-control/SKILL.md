---
name: akai-os-control
description: Localización y ejecución desacoplada de aplicaciones oficiales y apertura de archivos, documentos o carpetas en Windows, además de consulta rápida no destructiva de estado del sistema.
---

# Skill: akai-os-control

Esta habilidad permite abrir programas instalados, abrir cualquier archivo/documento/carpeta en su aplicación predeterminada de Windows y consultar métricas de recursos locales (RAM, disco, batería).

## 1. Lanzamiento de Aplicaciones y Apertura de Archivos/Documentos
Para abrir un programa por su nombre común (ej. "Abre Steam", "Inicia Spotify", "Abre la calculadora") O para abrir cualquier archivo, documento, PDF o carpeta (ej. "Abre el reporte.pdf", "Abre la guía PAA", "Abre %USERPROFILE%\Documents"):
Ejecuta:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-os-control\scripts\launch_app.py "<nombre_app_o_archivo_o_ruta>"
```

### Respuestas del Script:
1. **Éxito directo (`status: "ok"`):**
   - La aplicación, archivo o documento fue abierto exitosamente en su aplicación predeterminada de Windows (ej. Edge para PDF, visor para fotos, etc.).
   - En `voz`: Confirma brevemente (ej. "Abriendo la Guía PAA.", o usando el nombre del usuario registrado en `long_term_memory.json` si existe).
   - En `texto_orbe`: "Abriendo [nombre]".
   - En `modulo_izquierdo`: `null`.
   - En `espera_respuesta`: `false`.

2. **Ambigüedad entre varios programas (`status: "ambiguous"`):**
   - El script devuelve varios candidatos.
   - En `modulo_izquierdo`: Despliega las opciones en tarjetas numeradas (`[1]`, `[2]`).
   - En `voz`: Pregunta cuál de las opciones desea abrir.
   - En `texto_orbe`: "¿Cuál aplicación abrir?"
   - En `espera_respuesta`: `true`.

3. **No encontrada (`status: "not_found"`):**
   - En `voz`: Informa amablemente que no se encontró esa aplicación o archivo en el sistema.
   - En `texto_orbe`: "No encontrado".
   - En `modulo_izquierdo`: `null`.
   - En `espera_respuesta`: `false`.

## 2. Consulta de Estado del Sistema
Para consultar memoria RAM, espacio en discos o batería:
Ejecuta:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-os-control\scripts\system_info.py --query <memory|storage|battery|volume|all>
```
Responde con un resumen fluido en `voz`. Si el usuario solicitó detalles numéricos de todos sus discos o RAM, estructura los datos en `modulo_izquierdo`.

## 3. Control de Pantallas y Brillo
Para consultar, ajustar o apagar las pantallas del usuario ("baja el brillo al 40%", "sube el brillo del monitor principal", "pon los monitores al máximo", "apaga las pantallas"):
Ejecuta:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-os-control\scripts\display_control.py --action <list|get|set|adjust|power-off> [--monitor <all|primary|1..N>] [--value <0..100>] [--delta <-100..100>] [--delay <0.0..10.0>] [--dry-run]
```

### Parámetros Principales:
- `--action`: `list` / `get` (consulta monitores y brillo actual), `set` (fija `--value 0..100`), `adjust` (ajuste relativo con `--delta -100..100`), `power-off` (apaga pantallas de forma síncrona en proceso tras `--delay` segundos, defecto `0.5`, rango `[0.0, 10.0]`; inmune al cierre de `run_command` y soporta `--dry-run`).
- `--monitor`: `"all"` *(defecto)*, `"primary"` (monitor principal = `Monitor 1`), o índice `"1".."N"`.

### Contrato de Respuesta de Akai (4 campos JSON):
1. **Éxito total (`status: "ok"`):**
   - En `voz`: Confirma brevemente el resultado (ej. `"Listo, dejé el brillo al 60%."` o `"Listo, pantallas apagadas."`).
   - En `texto_orbe`: `"Brillo al 60%"` / `"Pantallas apagadas"`.
   - En `modulo_izquierdo`: `null` (o lista estructurada de monitores si el usuario pidió ver su estado/niveles con `get`/`list`).
   - En `espera_respuesta`: `false`.
2. **Éxito parcial (`status: "partial"`):**
   - Algunos monitores compatibles (DDC/CI o WMI) se actualizaron y otros (`Non-PnP` o sin DDC/CI) quedaron en `unsupported`.
   - En `voz`: Informa cuántos monitores se ajustaron y menciona sutilmente que el monitor secundario no compatible no soporta control de brillo por hardware.
   - En `texto_orbe`: `"Brillo ajustado (parcial)"`.
   - En `modulo_izquierdo`: `null` (o tabla breve si preguntó por los monitores).
   - En `espera_respuesta`: `false`.
3. **No compatible (`status: "unsupported"`) o error de índice (`status: "error"`):**
   - En `voz`: Explica de forma clara y breve que la pantalla no soporta control de brillo por software o que el número de monitor indicado no existe (`available_monitors`).
   - En `texto_orbe`: `"Brillo no soportado"` / `"Monitor no válido"`.
   - En `modulo_izquierdo`: `null`.
   - En `espera_respuesta`: `false`.
