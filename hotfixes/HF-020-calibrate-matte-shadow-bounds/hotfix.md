# Hotfix HF-020: Calibración de Sombra `--shadow-matte` dentro del Padding Perimetral (Dock y Mini)

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-08
- **Archivos Afectados:** `src/frontend/styles.css`
- **Área:** Frontend (CSS)

## 1. Síntoma o Requisito Express
La sombra `--shadow-matte` (`0 8px 24px rgba(0, 0, 0, 0.48)`) excede el padding perimetral de `16 px` del contenedor invisible del Dock y del Mini-Visualizador (`120 × 120 px`), provocando un corte abrupto visible en los bordes externos en ambos modos.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:** Un `box-shadow` con `offset-y: 8px` y `blur-radius: 24px` se proyecta hasta `32 px` hacia abajo y `24 px` lateralmente, superando los `16 px` de margen libre entre las tarjetas y el límite de ventana (`SetWindowRgn` en Dock y `120 × 120 px` en Mini).
- **Intervención:** Reducir `--shadow-matte` en `src/frontend/styles.css` a `0 3px 10px rgba(0, 0, 0, 0.45)` (extensión máxima inferior `3 + 10 = 13 px < 16 px`, lateral `10 px < 16 px`, superior `7 px < 16 px`), dejando al menos `3 px` de margen limpio antes de cualquier borde tanto en Dock normal como en Mini-Visualizador.

## 3. Tareas Atómicas
- [x] T1: Calibrar `--shadow-matte` en `src/frontend/styles.css`.
- [x] T2: Verificar renderizado sin recorte en bordes y `qa_baseline.py --all --strict-tray --strict-reqs`.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] Comprobación de que `--shadow-matte` se atenúa por completo dentro del padding de `16 px` en Dock y Mini (`rgba(0, 0, 0, 0.45) 0px 3px 10px 0px` dentro de `top/right/bottom/left = 16px`).
- [x] Cero excepciones o trazas de error nuevas en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe`).
- [x] Consumo de recursos dentro de la directiva Zero-Bloatware (0% CPU en reposo).
- [x] Verificación de comando ejecutable en Git Bash.
