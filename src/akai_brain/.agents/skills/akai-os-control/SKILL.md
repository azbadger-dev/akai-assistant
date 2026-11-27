---
name: akai-os-control
description: Localización y ejecución desacoplada de aplicaciones oficiales y apertura de archivos, documentos o carpetas en Windows, además de consulta rápida no destructiva de estado del sistema.
---

# Skill: akai-os-control

Esta habilidad permite abrir programas instalados, abrir cualquier archivo/documento/carpeta en su aplicación predeterminada de Windows y consultar métricas de recursos locales (RAM, disco, batería).

## 1. Lanzamiento de Aplicaciones y Apertura de Archivos/Documentos
Para abrir un programa por su nombre común (ej. "Abre Steam", "Inicia Spotify", "Abre la calculadora") O para abrir cualquier archivo, documento, PDF o carpeta (ej. "Abre el reporte.pdf", "Abre la guía PAA", "Abre D:\Documents"):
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
   - En `modulo_izquierdo`: Despliega las opciones en tarjetas Glassmorphism numeradas (`[1]`, `[2]`).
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
