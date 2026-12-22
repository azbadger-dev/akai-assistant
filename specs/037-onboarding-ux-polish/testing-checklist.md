# Planilla de Pruebas QA — Spec 037: Revisión Integral UX del Onboarding

> **Regla:** Todos los ítems deben quedar marcados `- [x]` tras ejecución real (sin mocks ciegos en la validación visual PyWebView) antes de cerrar la spec.  
> **Veredicto QA:** **APROBADO AL 100%** (11/11 ítems verificados; `qa_baseline.py --all` `PASS` con `144` unit tests; auditoría PyWebView real tras refinamientos UX sin alteración de `config.json` ni `agy.exe`, `0` procesos zombi y `Test-Path scratch == False`).

## 1. Baseline Técnico Obligatorio
- [x] **QA-01:** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all` y verificar `PASS` completo (compilación, privacidad, higiene Git, presupuesto de gobernanza, modularidad `<= 850L` y suite `unittest` completa incluyendo `tests/test_spec037_onboarding_ux_polish.py` y `tests/test_spec035_onboarding_presets_fail_gracefully.py`).

## 2. Pruebas Unitarias de Lógica Pura y Contratos (`unittest`)
- [x] **QA-02:** `reinstall_agy_cli_windows` respalda el binario previo y limpia temporales en reinstalación exitosa.
- [x] **QA-03:** `reinstall_agy_cli_windows` ejecuta rollback automático restaurando el binario previo si `install.ps1` falla o excede timeout.
- [x] **QA-04:** `OnboardingApi.reinstall_agy_cli` expone el contrato esperado y respeta `repo_root`.
- [x] **QA-05:** Contratos estáticos de `onboarding.html`, `onboarding.css` y `onboarding.js`: `[hidden] { display: none !important; }`, Paso 1 sin caja de instalación, Paso 2 sin sub-números, presencia de `#reinstall-modal`, `#agy-connection-banner`, `#manual-mode-wrap`, `#btn-no-browser-toggle`, `.ob-details-cta`, `.ob-input-group .ob-input`, botón contextual `Guardar`/`Finalizar y comenzar` y apertura directa/automática de `#agy-code-box`.

## 3. Auditoría Visual y Funcional Real en PyWebView
- [x] **QA-06 (Paso 1 y `[hidden]`):** Abrir ventana real del Onboarding en PyWebView y comprobar que:
  - Paso 1 muestra únicamente Requisitos y Auditoría (cero cajas de instalación, cero recuadros vacíos debajo de botones).
  - El footer de Paso 1 muestra solo `Continuar a Conexión →` (no aparece `Finalizar y comenzar` ni `← Requisitos`).
- [x] **QA-07 (Paso 2 con `agy` ya instalado + Modal Reinstalar):** Navegar a Paso 2 y comprobar que:
  - Se muestra la barra compacta `"Antigravity CLI instalado"` + botón `Reinstalar Antigravity CLI` (no el formulario de falta de CLI).
  - Pulsar `Reinstalar Antigravity CLI` abre `#reinstall-modal` con advertencia clara; `Cancelar` / `Esc` lo cierra sin modificar `agy`.
- [x] **QA-08 (Cascada Progresiva de 3 Niveles):** Verificar mediante inspección DOM / estado JS en la ventana PyWebView real que:
  - Cuando `agyInstalled === false`, los bloques de Sesión, Preset y Personalización rápida quedan atenuados/bloqueados (`.is-locked`).
  - Cuando `agyInstalled === true` y `agyVerified === false`, Sesión está habilitada mientras Preset y Personalización rápida permanecen `.is-locked`.
  - Cuando `agyInstalled === true` y `agyVerified === true`, todos los bloques están habilitados y `Finalizar y comenzar` queda activo.
- [x] **QA-09 (Banner Permanente, Botón Discreto, Toggle Inmediato y Timeout 20s):** Comprobar visualmente en Paso 2 que:
  - `#agy-connection-banner` muestra estado conectado + cuota (`0 tokens`) o estado sin conexión cuando no está verificado, con el botón discreto de refresco al lado.
  - `#manual-mode-wrap` se oculta cuando la sesión ya está verificada y vuelve a mostrarse sin sesión o en re-autenticación; activar `#btn-no-browser-toggle` despliega de inmediato `#agy-interactive-panel` + `#agy-code-box` y desactivarlo los oculta.
  - Al pulsar `Iniciar sesión con Google` en modo navegador automático y cumplirse `20s`, cambia automáticamente al modo manual desplegando `#agy-code-box` sin botón intermedio.
- [x] **QA-10 (Personalización Rápida Desplegable, Altura Input y Botón Guardar):** Comprobar que `Personalización rápida` inicia colapsada con píldora CTA (`Configurar` / `Ocultar` + chevron `180°`) y resumen dinámico (`X módulos · Y apps`), `#input-user-name` tiene altura uniforme (`34 px`) igual a `#input-custom-app-name`, y el botón inferior muestra `Guardar` en configuraciones existentes o `Finalizar y comenzar` en primer inicio.
- [x] **QA-11 (Cierre Abrupto e Higiene):** Cerrar la ventana de prueba limpiamente (`close_abrupt` sin sellar `onboarding_completed` indebidamente), verificar `0` procesos zombi y eliminar cualquier archivo temporal/screenshot de prueba (`Test-Path scratch` = `False`).
