# Hotfix HF-009: Actualización General de Iconografía Oficial (akai-3-01.png)

- **Estado:** VERIFICADO
- **Fecha:** 2026-10-24
- **Archivos Afectados:** `tools/setup_system_integration.py`, `assets/akai.ico`, `assets/Akai-Logo.png`
- **Área:** Assets / Shell Integration / UI Iconography

## 1. Síntoma o Requisito Express
El usuario ha integrado una nueva versión refinada del logotipo oficial en `assets/akai-3-01.png` (resolución 4893×4893 px RGBA). Se requiere actualizar la iconografía de todo el sistema para que todas las ventanas (Dock, Ventana Grande, Alt+Tab, Task Manager), el icono residente de la bandeja de sistema (System Tray) y los accesos directos de Windows (Menú Inicio y Startup) adopten este nuevo diseño.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  La compilación previa de `assets/akai.ico` y los accesos directos de Windows utilizaban `assets/Akai-Logo.png` / `assets/akai-2.png` como fuentes originales.
- **Intervención:**
  1. Actualizar `tools/setup_system_integration.py` para priorizar `assets/akai-3-01.png` como fuente primaria de compilación de iconografía.
  2. Sincronizar `assets/Akai-Logo.png` con la imagen de `assets/akai-3-01.png`.
  3. Ejecutar la compilación multirresolución con remuestreo Lanczos (capas de 256, 128, 64, 48, 32 y 16 px) para generar el nuevo `assets/akai.ico`.
  4. Actualizar los accesos directos de Windows en Menú Inicio (`Akai.lnk`) y Startup (`shell:startup`) para forzar la actualización del caché de iconos en Windows Shell.

## 3. Tareas Atómicas
- [x] T1: Configurar `tools/setup_system_integration.py` con `assets/akai-3-01.png` como fuente prioritaria.
- [x] T2: Sincronizar `assets/Akai-Logo.png` y compilar `assets/akai.ico` multirresolución.
- [x] T3: Actualizar accesos directos de Menú Inicio y Startup.
- [x] T4: Verificar visualmente la carga del nuevo icono en Tray, ventanas PyWebView y accesos directos.
- [x] T5: Actualizar `MEMORY.md` y documentar en `hotfix.md` (sin commit hasta autorización expresa).

## 4. Harness de Auditoría (QA Checklist)
- [x] `assets/akai.ico` generado exitosamente con 6 capas (256, 128, 64, 48, 32, 16 px).
- [x] Acceso directo de Menú Inicio (`%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`) actualizado con el nuevo icono.
- [x] Acceso directo de Inicio de Windows (`%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk`) actualizado con el nuevo icono.
- [x] Carga del icono en System Tray (`pystray`) sin excepciones ni distorsión.
- [x] Cero excepciones o trazas de error en `logs/akai.log`.
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (~0% CPU en reposo).
