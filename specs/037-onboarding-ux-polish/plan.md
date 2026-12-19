# Plan Técnico — Spec 037: Revisión Integral UX, Flujo Progresivo y Usabilidad del Onboarding

> **Spec:** `specs/037-onboarding-ux-polish/spec.md`  
> **Archivos impactados (6):**
> - `src/backend/agy_auth_session.py`
> - `src/backend/onboarding_window.py`
> - `src/frontend/onboarding.html`
> - `src/frontend/onboarding.css`
> - `src/frontend/onboarding.js`
> - `tests/test_spec037_onboarding_ux_polish.py`

---

## 1. Arquitectura y Diseño de Cambios

### A. Backend — Reinstalación Segura con Respaldo y Rollback (`agy_auth_session.py` + `onboarding_window.py`)
*   Se añade `reinstall_agy_cli_windows(repo_root: Optional[str] = None) -> Dict[str, Any]` en `src/backend/agy_auth_session.py`:
    1. Localiza el binario actual con `resolve_agy_bin_live()`.
    2. Si existe, crea un respaldo temporal seguro en `tempfile.TemporaryDirectory()` copiando únicamente el archivo binario (`agy.exe` / `agy.cmd`) antes de retirarlo de su ruta actual (`os.replace` o `shutil.copy2` + `os.remove` solo si está bajo directorios estándar de instalación de `agy` como `%LOCALAPPDATA%\agy` o `%USERPROFILE%\.local\bin`, o bien respalda/reemplaza únicamente ese archivo sin borrar carpetas de usuario).
    3. Ejecuta `powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "irm https://antigravity.google/cli/install.ps1 | iex"` con `CREATE_NO_WINDOW`, `stdin=subprocess.DEVNULL` y `timeout=120.0`.
    4. Verifica la nueva instalación con `resolve_agy_bin_live()`.
    5. **Rollback automático:** si `install.ps1` falla o no deja un binario detectable, restaura inmediatamente el binario respaldado en su ruta original, registra el fallo vía `log_technical_error("AgyReinstaller", code, ...)` y devuelve tarjeta *Fail Gracefully* con `"restored_previous": True`.
*   Se expone `reinstall_agy_cli(self) -> Dict[str, Any]` en `OnboardingApi` (`src/backend/onboarding_window.py`) delegando a `reinstall_agy_cli_windows(repo_root=self.repo_root)` (conservando `install_agy_cli` intacto para compatibilidad con Spec 035).

### B. Frontend — Corrección Global de `[hidden]` y Flujo en 2 Pasos Coherentes
1. **Regla CSS global `[hidden] { display: none !important; }`** al inicio de `onboarding.css` para que ninguna regla `.ob-btn`, `.ob-install-box`, `.ob-install-status`, `.ob-interactive-panel` o `.ob-interactive-sub` anule el ocultamiento condicional.
2. **Paso 1 (`1. Requisitos`) puramente informativo y de auditoría:**
   * Se elimina por completo `#step1-install-box` de `#step-1` en `onboarding.html`.
   * Se mantiene la guía de requisitos, la auditoría en vivo (`#audit-list`), el botón `Re-auditar` y `#audit-error-slot` (con CTA/enlace contextual hacia Paso 2 si falta `agy` o sesión).
   * El footer en Paso 1 muestra **únicamente** el hint y `Continuar a Conexión →` (`#btn-next-step2`); `#btn-back-step1` y `#btn-finish-onboarding` permanecen con `hidden` efectivo.
3. **Paso 2 (`2. Conexión y Perfil`) con Cascada Estricta de 3 Niveles (sin sub-números `1., 2., 3.`):**
   * **Bloque A — Antigravity CLI (`agy`):**
     * Si `!state.agyInstalled`: muestra el flujo de instalación automática en 1 clic (`#agy-install-view`) con `Instalar Antigravity CLI automáticamente`, enlaces externos y comando copiables; `#install-status-2` permanece oculto hasta que inicia una instalación/reinstalación.
     * Si `state.agyInstalled`: `#agy-install-view` queda oculto y se muestra `#agy-installed-bar` (estado compacto *"Antigravity CLI instalado y detectado"* + badge `Listo` + botón discreto `Reinstalar Antigravity CLI`).
     * Pulsar `Reinstalar Antigravity CLI` abre un **modal de confirmación Flat Matte Dark** (`#reinstall-modal`) con advertencia explícita (*"Se reemplazará tu instalación actual de agy..."*), botones `Cancelar` y `Sí, reinstalar ahora`, cierre por `Esc` o clic fuera, y prevención de doble envío (`state.busy`).
   * **Bloque B — Sesión de Google y Conexión (Habilitado solo si `state.agyInstalled`):**
     * Mientras `!state.agyInstalled`, recibe `.is-locked` (opacidad `0.48`, `pointer-events: none`, `aria-disabled="true"`) y un aviso de requisito previo (`"Instala Antigravity CLI arriba para habilitar la conexión"`).
     * **Banner permanente compacto de conexión/cuota (`#agy-connection-banner`):** siempre visible dentro del bloque:
       * Estado verificado (`state.agyVerified && state.quotaInfo`): *"Conectado · 0 tokens consumidos · Cuota: X% semanal · Y% (5h)"* (omitiendo `5h` si `is_weekly_only === true`).
       * Estado conectado sin cuota consultada aún: *"Sesión detectada · Pulsa refrescar para consultar cuota (0 tokens)"*.
       * Estado sin conexión: *"Sin conexión activa · Sin datos de cuota que mostrar"*.
     * **Botón discreto de refresco/verificación (`#btn-agy-verify`):** ubicado junto al banner de estado, compacto, con icono SVG de recarga y texto `Verificar (0 tokens)`, sin competir como CTA rojo principal.
     * **Botón `Iniciar sesión con Google` (`#btn-agy-login`):** CTA primario rojo (`.ob-btn-primary`) cuando falta sesión; pasa a estilo secundario (`Re-autenticar / Cambiar cuenta`) cuando la sesión ya está verificada.
     * **Toggle Switch compacto `"Modo enlace manual"` (`#btn-no-browser-toggle`, `role="switch"`, `aria-checked`):** estilizado como `.ob-switch` (`32×18px`) inspirado en `.routine-switch` de `expanded.css`. Al activarse muestra la nota inline `#manual-mode-hint` (*"Usará enlace y código manual en lugar de esperar el regreso del navegador"*).
     * **Panel interactivo (`#agy-interactive-panel`):** oculto por defecto (`hidden`). Al iniciar login con el toggle activo abre el flujo `--no-browser` (`needs_code`). Si se inicia con el toggle desactivado (`waiting_browser`), arranca un **temporizador de fallback de 20 segundos** (`loginFallbackTimer`): si el navegador no regresa tras 20s, revela `#agy-browser-fallback` dentro del panel con el botón **"El navegador no regresó — Usar código manual"**, que reinicia limpiamente la sesión de login en modo `no_browser: true`.
   * **Bloques C y D — Preset de consumo + Personalización rápida (Habilitados solo si `state.agyInstalled && state.agyVerified`):**
     * Mientras falte instalar `agy` o verificar la sesión de Google, ambos bloques reciben `.is-locked` con nota sutil (*"Completa la conexión con Google para habilitar este bloque"*).
     * Al verificarse la sesión (vía auditoría, login interactivo o `Verificar (0 tokens)`), se desbloquean al instante.
     * **`Personalización rápida` (`#ob-optional-profile`):** colapsada por defecto, cabecera `.ob-details-summary` con **chevron SVG animado** (`.ob-chevron` rota `90deg` al abrir) + resumen dinámico en vivo (`#profile-summary-meta`, ej. *"7 módulos · 0 apps"* actualizado al instante al alternar chips o añadir apps).

---

## 2. Bloques Deterministas Obligatorios

### Bloque 1 — Contrato Exacto de Entrada / Salida de Datos
1. **`OnboardingApi.reinstall_agy_cli() -> Dict[str, Any]`** (sin parámetros de entrada):
   * **Salida exitosa:** `{"ok": True, "agy_path": str, "reinstalled": True, "restored_previous": False, "error": None}`.
   * **Salida fallida con rollback:** `{"ok": False, "agy_path": Optional[str], "reinstalled": False, "restored_previous": bool, "error": ErrorCardDict}`.
   * **Nota de contrato:** `ErrorCardDict` conserva el esquema exacto de `fail_gracefully.build_error_card` (`code`, `title`, `cause`, `steps`, `actions`).
2. **`OnboardingApi.start_agy_login_interactive(params: Optional[Dict[str, Any]] = None)`**:
   * **Entrada:** `{"no_browser": bool}`.
   * **Salida:** `{"ok": bool, "status": "idle"|"waiting_browser"|"needs_code"|"needs_verification"|"submitting_code"|"authenticated"|"error", "auth_url": Optional[str], "verify_url": Optional[str], "error": Optional[ErrorCardDict]}`.
3. **`OnboardingApi.verify_agy_connection()`**:
   * **Salida:** `{"ok": bool, "authenticated": bool, "total_tokens": int, "weekly_remaining_pct": Optional[int|float], "five_hour_remaining_pct": Optional[int|float], "is_weekly_only": bool, "error": Optional[ErrorCardDict]}`.
4. **Estado Frontend (`state` en `onboarding.js`)**:
   * `step`: `1 | 2`
   * `agyInstalled`: `boolean`
   * `agyVerified`: `boolean`
   * `manualLinkMode`: `boolean` (controlado por `#btn-no-browser-toggle`, `aria-checked`)
   * `quotaInfo`: `null | { weekly_remaining_pct, five_hour_remaining_pct, is_weekly_only }`
   * `loginFallbackTimer`: `number | null` (timeout `20000 ms` durante `waiting_browser`)
   * `reinstallModalOpen`: `boolean`

### Bloque 2 — Modos de Fallo y Fallbacks Cubiertos
1. **Fallo de red o script al reinstalar `agy`:** `reinstall_agy_cli_windows` respalda el ejecutable previo antes de retirarlo; si `install.ps1` devuelve error, timeout (`120s`) o no aparece binario nuevo, restaura el ejecutable previo automáticamente y devuelve error `NETWORK_OFFLINE` o `AGY_NOT_FOUND` sin dejar al usuario sin CLI.
2. **Timeout de navegador en `Iniciar sesión con Google`:** si `agy login` sin `--no-browser` permanece en `waiting_browser` más de `20s`, se muestra el botón de contingencia *"El navegador no regresó — Usar código manual"*, que cancela/reinicia `start_agy_login_interactive({ no_browser: true })` para permitir autenticación manual por URL + código.
3. **Doble clic o acciones concurrentes durante instalación/reinstalación/verificación:** `state.busy` bloquea reentradas y deshabilita botones críticos mientras la operación está en curso; al finalizar (`finally`), restaura el estado interactivo correcto según `syncAgyControls()`.
4. **Cierre abrupto (`X`) o cancelación de modal:** pulsar `Cancelar` / `Esc` / backdrop en el modal de reinstalación cierra el modal sin tocar archivos ni llamar al backend; pulsar `X` de la ventana detiene timers (`stopLoginPolling`, `stopLoginFallbackTimer`) y ejecuta `close_abrupt()` sin sellar `onboarding_completed`.
5. **Cuenta semanal sin bucket `5h` (`is_weekly_only`):** el banner compacto omite el segmento `5h` cuando `is_weekly_only === true` o `five_hour_remaining_pct == null`.

### Bloque 3 — Pruebas Deterministas Reproducibles
1. **Suite Base (`qa_baseline.py`):** `./.venv/Scripts/python.exe tools/qa_baseline.py --all` (compilación, privacidad, higiene Git, modularidad `<= 850L` y suite completa `unittest`).
2. **Pruebas Unitarias Específicas (`tests/test_spec037_onboarding_ux_polish.py`):**
   * Validación de `reinstall_agy_cli_windows()` con mocks sobre `subprocess.run` / `resolve_agy_bin_live` / sistema de archivos temporal: (a) éxito de reinstalación limpia sin dejar archivos temporales, (b) fallo/timeout de `install.ps1` con **rollback verificado** restaurando el binario previo intacto, (c) fallo cuando no existe binario previo.
   * Validación IPC de `OnboardingApi.reinstall_agy_cli()` delegando al reinstalador con `repo_root`.
   * Auditoría estática determinista de contratos UI (`onboarding.html`, `onboarding.css`, `onboarding.js`): regla `[hidden] { display: none !important; }`, ausencia de `#step1-install-box` en Paso 1, existencia de `#reinstall-modal`, `#agy-connection-banner`, `#btn-no-browser-toggle` (`role="switch"`), `.ob-chevron` en `#ob-optional-profile`, `#profile-summary-meta`, y ausencia de sub-números `1. Conexión`, `2. Preset`, `3. Personalización` en Paso 2.
3. **Verificación Visual Real en PyWebView:**
   * Abrir la ventana real de Onboarding (`open_onboarding_window` en script de prueba temporal eliminado antes de cerrar o lanzando el modo de inspección controlada), inspeccionar con WebView2/PyWebView DOM o captura visual que: Paso 1 no muestre cajas de instalación ni footer duplicado, Paso 2 muestre cascada real (con `agy` instalado -> barra compacta + modal de confirmación al pulsar Reinstalar; banner de conexión + botón discreto de refresco + toggle switch compacto; panel interactivo oculto por defecto y visible al activar login/fallback; `Personalización rápida` con chevron y resumen vivo).

---

## 3. Trazabilidad de Cambios por Archivo

| Archivo | Cambio Principal | Límite Modularidad |
| :--- | :--- | :--- |
| `src/backend/agy_auth_session.py` | Añadir `reinstall_agy_cli_windows()` con respaldo temporal y rollback seguro | `<= 850` L |
| `src/backend/onboarding_window.py` | Exponer `OnboardingApi.reinstall_agy_cli()` | `<= 850` L |
| `src/frontend/onboarding.html` | Limpiar Paso 1, reestructurar Paso 2 en cascada sin sub-números, banner permanente, toggle switch, botón fallback 20s, chevron+resumen en Personalización, modal de reinstalación | `< 300` L |
| `src/frontend/onboarding.css` | Regla global `[hidden]`, estados `.is-locked`, banner compacto, `.ob-switch` compacto, `.ob-chevron` animado, estilos del modal Flat Matte Dark | `< 650` L |
| `src/frontend/onboarding.js` | Cascada de 3 niveles, handler de modal + `reinstall_agy_cli`, banner vivo de conexión/cuota, toggle switch + hint, fallback timeout 20s, resumen vivo de módulos/apps | `< 750` L |
| `tests/test_spec037_onboarding_ux_polish.py` | Tests unitarios (`reinstall_agy_cli_windows`, `OnboardingApi`, contratos HTML/CSS/JS) | stdlib `unittest` |
