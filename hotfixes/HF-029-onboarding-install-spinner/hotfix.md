# HF-029: Indicador de Carga Rojo Minimalista en Instalación/Reinstalación de Antigravity CLI

## Diagnóstico
Durante la instalación automática (`Instalar Antigravity CLI automáticamente`, ~15–30 s) y la reinstalación (`Reinstalar Antigravity CLI`) en el menú de Onboarding, `#install-status-2` mostraba únicamente texto estático sin feedback visual de progreso.

## Causa Raíz
El contenedor `#install-status-2` reutilizaba la clase base `.ob-install-status` sin un estado visual activo (`.is-loading`) ni indicador animado (`ob-spin`).

## Tareas
- [x] Añadir `.ob-install-status.is-loading` y `::before` giratorio en rojo puro (`var(--ob-red-bright)`) reutilizando `@keyframes ob-spin` y respetando `prefers-reduced-motion` en `src/frontend/onboarding.css`.
- [x] Añadir helper `setInstallStatusLoading(statusBox, loading)` y activarlo/desactivarlo en `runAgyCliAction()` (éxito tras `runAudit()`, error y `finally`) con `aria-busy="true"` en `src/frontend/onboarding.js`.
- [x] Verificar `tools/qa_baseline.py --all` y DOM real en PyWebView.

## Harness de Auditoría QA
- [x] `./.venv/Scripts/python.exe tools/qa_baseline.py --all` retorna `VEREDICTO: PASS` (modularidad `<= 850`L y `144` unit tests).
- [x] Verificación en DOM vivo PyWebView: al activar `.is-loading` en `#install-status-2`, `flexDirection === 'row'` y `::before` reporta `14px × 14px`, `borderTopColor === 'rgb(225, 29, 46)'` y `animationName === 'ob-spin'`.
- [x] Verificación en DOM vivo PyWebView: al quitar `.is-loading`, `::before` desaparece (`content === 'none'`).
