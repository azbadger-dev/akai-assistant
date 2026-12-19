# Lista de Tareas — Spec 037: Revisión Integral UX del Onboarding

## Fase A — Backend de Reinstalación Segura
- [x] **T-01:** Implementar `reinstall_agy_cli_windows(repo_root=None)` en `src/backend/agy_auth_session.py` con respaldo temporal seguro del binario actual (`agy.exe`/`agy.cmd`), ejecución silenciosa (`CREATE_NO_WINDOW`) de `install.ps1` y rollback automático si falla la descarga/instalación.
- [x] **T-02:** Exponer `OnboardingApi.reinstall_agy_cli()` en `src/backend/onboarding_window.py`.

## Fase B — Reestructuración HTML / CSS (*Flat Matte Dark*)
- [x] **T-03:** Corregir `[hidden] { display: none !important; }` en `src/frontend/onboarding.css` y verificar que ningún elemento oculto muestre recuadros vacíos ni botones del footer de otro paso.
- [x] **T-04:** Simplificar `#step-1` en `src/frontend/onboarding.html` eliminando el bloque de instalación duplicado (`#step1-install-box`) para dejar Paso 1 puramente informativo y de auditoría.
- [x] **T-05:** Reestructurar `#step-2` en `src/frontend/onboarding.html` y `src/frontend/onboarding.css`:
  - Quitar sub-numeración (`1., 2., 3.`) de las tarjetas.
  - Añadir estados de cascada `.is-locked` con aviso de prerrequisito en bloques dependientes.
  - Añadir barra compacta `#agy-installed-bar` + botón discreto `Reinstalar Antigravity CLI` cuando `agy` está listo, y `#reinstall-modal` de confirmación con advertencia.
  - Añadir banner permanente `#agy-connection-banner` + botón discreto de refresco `#btn-agy-verify` y ajustar jerarquía primaria/secundaria de `#btn-agy-login`.
  - Reemplazar checkbox por toggle switch compacto `#btn-no-browser-toggle` (`role="switch"`) con nota inline `#manual-mode-hint`, y añadir contenedor `#agy-browser-fallback` para el timeout de 20s.
  - Añadir chevron SVG animado (`.ob-chevron`) y resumen vivo (`#profile-summary-meta`) en `#ob-optional-profile` colapsada por defecto.

## Fase C — Lógica Reactiva y Cascada en Frontend
- [x] **T-06:** Actualizar `src/frontend/onboarding.js` para controlar la cascada estricta de 3 niveles (`agyInstalled` -> `Sesión/Conexión`; `agyInstalled && agyVerified` -> `Preset` + `Personalización rápida` + `Finalizar`).
- [x] **T-07:** Implementar en `src/frontend/onboarding.js` el flujo completo del modal de reinstalación (`openReinstallModal`, `closeReinstallModal`, tecla `Escape`, llamada a `reinstall_agy_cli` con spinner/estado y re-auditoría), banner permanente de conexión/cuota, toggle switch compacto, temporizador fallback de `20s` para cambiar a modo manual (`no_browser: true`) y actualización en vivo del resumen de módulos/apps.

## Fase D — Pruebas Unitarias y Compilación
- [x] **T-08:** Crear `tests/test_spec037_onboarding_ux_polish.py` cubriendo `reinstall_agy_cli_windows` (éxito y rollback ante fallo), `OnboardingApi.reinstall_agy_cli`, y contratos estructurales HTML/CSS/JS.
- [x] **T-09:** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all` verificando `PASS` total sin regresiones en Spec 035/036.
