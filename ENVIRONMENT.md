# Akai OS Assistant — Environment & Developer Preferences (ENVIRONMENT.md)

Este documento registra de forma **permanente e inmutable frente a pérdidas de contexto** el perfil técnico del desarrollador, sus preferencias de herramientas, las peculiaridades de compatibilidad del sistema y las soluciones a errores recurrentes.

> [!IMPORTANT]
> **Directiva de Consulta Obligatoria para Antigravity y Subagentes:**
> Antes de sugerir o ejecutar comandos de consola para que el usuario los pruebe, se DEBE consultar este documento. Queda estrictamente prohibido asumir PowerShell o CMD cuando se soliciten pruebas al usuario.

---

## 1. Perfil y Preferencias del Entorno de Desarrollo

* **Dualidad de Shells (Agent Execution vs User Handoff):**
  * **Shell interno del Agente (`run_command`):** Windows PowerShell 5.1 (para ejecución interna automatizada, inspección con `Get-Process`, etc.; no usar `&&` ni `tasklist`).
  * **Terminal / Shell del Desarrollador (Handoff):** **Git Bash** (entorno MSYS2 / MinGW64 sobre Windows 11) y **Warp Terminal** (consola preferida para programación y ejecución interactiva vía `Warp`).
  * ❌ **Prohibido:** Proporcionar comandos en formato PowerShell (`Stop-Process`, `$env:...`, `;`) o CMD (`dir`, `set`) para las pruebas del usuario, salvo petición expresa.
  * ✅ **Obligatorio:** Todo comando entregado al usuario debe estar formateado para **Git Bash** con sintaxis POSIX. Comandos vocales como *"abre la terminal"* o *"abre la consola"* mapean prioritariamente a **Warp**.
* **Intérprete de Python en Git Bash:**
  * Usar la ruta relativa del entorno virtual: `./.venv/Scripts/python.exe`.
  * Evitar llamar a `python` a secas para impedir colisiones con el intérprete global del sistema operativo o alias de Windows Store.

---

## 2. Reglas de Compatibilidad y Sintaxis en Git Bash (Windows MSYS2)

### A. Escape de Modificadores en Comandos Nativos de Windows
MSYS2 interpreta automáticamente las barras simples (`/`) como rutas de unidad (por ejemplo, `/F` se convierte en `F:\`, causando errores como `ERROR: Invalid argument/option - 'F:/'`).
* **Regla:** En herramientas nativas de Windows (`taskkill`, `sc`, etc.), utilizar **doble barra invertida o doble barra slash** (`//`):
  ```bash
  taskkill //F //IM pythonw.exe 2>/dev/null || true
  ```
* **Encadenamiento y Supresión de Errores:**
  * Usar `;` o `&&` para encadenar instrucciones.
  * Añadir `2>/dev/null || true` para que los scripts no fallen si el proceso no estaba en ejecución.

### B. Comandos Frecuentes Adaptados a Git Bash

| Acción | Comando Git Bash |
| :--- | :--- |
| **Matar instancia previa de Akai** | `taskkill //F //IM pythonw.exe 2>/dev/null || true` |
| **Probar saludo de arranque (logs en vivo)** | `taskkill //F //IM pythonw.exe 2>/dev/null || true; ./.venv/Scripts/python.exe src/backend/core.py --test-greeting` |
| **Arrancar Akai silencioso (segundo plano)** | `./.venv/Scripts/pythonw.exe src/backend/core.py --startup` |
| **Despertar Akai de inmediato** | `./.venv/Scripts/python.exe src/backend/core.py --wake` |
| **Recompilar iconografía e instalación** | `./.venv/Scripts/python.exe tools/setup_system_integration.py` |
| **Configurar / probar credenciales Tuya** | `./.venv/Scripts/python.exe tools/extract_tuya_keys.py` |
| **Habilitar regla Firewall UDP Tuya (Admin)** | `powershell -ExecutionPolicy Bypass -File tools/setup_firewall_rules.ps1` |
| **Probar servidor MCP Tuya manualmente** | `cd src/akai_brain && ./.venv_mcp/Scripts/python.exe -m tuya_local_mcp.server` |
| **Consultar cuota real de Antigravity (0 tokens)** | `agy -p "/usage" --output-format json --print-timeout 15s` |

---

## 3. Particularidades del Entorno de Ejecución (Windows 11 / AzDesktop)

* **Fin de Línea (CRLF):**
  * Los archivos de código en este repositorio utilizan saltos de línea Windows (`\r\n`).
  * Al realizar ediciones automatizadas o scripts de reemplazo de texto (`edit_file` o Python), contemplar la normalización CRLF para evitar fallos de coincidencia de cadenas multilínea.
* **Control de Instancia Única (Mutex Win32):**
  * `src/backend/core.py` adquiere un Mutex Win32 en la primera línea. Si una instancia de Akai ya está en ejecución, cualquier intento de abrir una segunda instancia saldrá de inmediato (`sys.exit(0)`).
  * **Regla:** Para probar una nueva versión o cambios en caliente desde consola, siempre se debe finalizar el proceso anterior primero con `taskkill //F //IM pythonw.exe 2>/dev/null || true`.
* **Cero Ventanas de Consola (`CREATE_NO_WINDOW`):**
  * Toda llamada a subprocesos desde Python (`subprocess.Popen`, `subprocess.run`) debe incluir `creationflags=0x08000000` (`CREATE_NO_WINDOW`) para no desplegar ventanas negras CMD en pantalla.
* **Cierre Limpio de WebView2 / WinForms (Error COM RCW Disconnection):**
  * Al cerrar la aplicación desde el Tray Icon en Windows Forms con PyWebView (`Application.Exit()`), WinForms intenta limpiar de forma asíncrona los Runtime Callable Wrappers (RCW) de WebView2 mientras COM todavía tiene punteros pendientes, desatando la ventana de error transitoria: `COM object that has been separated from its underlying RCW cannot be used`.
  * **Solución aplicada:** Se configura `Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException)` y en el callback de salida se invocan los `destroy()` de las ventanas PyWebView seguidos de `os._exit(0)` directo, previniendo el diálogo de error nativo de .NET.
* **Exclusión Mutua en Streams de PyAudio / PortAudio (Error 0xc0000005):**
  * En Windows, la biblioteca C de PortAudio (`_portaudio.cp311-win_amd64.pyd`) no soporta que dos hilos distintos abran o lean simultáneamente streams de captura del micrófono. Si `trigger_auto_mic()` abre un stream de `speech_recognition` mientras `_listen_loop()` mantiene abierto el stream de `openwakeword`, Windows arroja un fallo crítico de violación de acceso (`0xc0000005`) y el proceso muere en seco a los 1-2 segundos.
  * **Solución aplicada:** Todo acceso al micrófono se centraliza y secuencia exclusivamente a través del hilo principal de `AudioEngine` mediante señalización de eventos (`_trigger_mic_event`), garantizando que jamás coexistan dos streams de PyAudio activos.
* **Tiempos de Red en Arranque (Cold Boot):**
  * Antigravity CLI (`agy.exe`) con Gemini Flash tarda ~40s en su primera consulta en frío tras el booteo de Windows. El timeout asignado debe ser ≥ 55s.
  * Edge-TTS puede tardar 5 a 8s en establecer la conexión WebSocket segura con Microsoft durante el inicio de sesión. El timeout de síntesis debe ser ≥ 25s.
  * **Regla Anti-Glitch:** Si no hay audio sintetizado disponible, el Dock **nunca** debe emerger a la pantalla en blanco; debe permanecer invisible en `STANDBY`.
* **Prohibición de `tasklist` en Comandos Automatizados de Agentes (Cuelgue Indefinido en Windows):**
  * El binario nativo `tasklist` (ej. `tasklist | findstr ...`) se cuelga indefinidamente esperando WMI/RPC al ejecutarse desde entornos aislados en Windows.
  * **Regla:** Los agentes y subagentes tienen **prohibido** usar `tasklist` en sus diagnósticos internos; deben utilizar `Get-Process` (PowerShell) para inspeccionar procesos (`python`, `pythonw`, `agy`), manteniendo siempre la sintaxis Git Bash POSIX para los comandos entregados al usuario.
* **Bloqueos de `logs/akai.log`, WinRT/COM y Pruebas E2E en Vivo (`sdd-qa` / `sdd-developer`):**
  * Si un script automatizado obtiene `PermissionError` al abrir `logs/akai.log` dentro del entorno restringido, o requiere red real (Edge-TTS, Open-Meteo), `nvidia-smi` o ventanas reales de PyWebView en escritorio, debe ejecutarse fuera del sandbox (`BypassSandbox: true`) con timeouts explícitos cortos para cerrar `core.py` limpiamente y garantizar `0` procesos zombi.
  * Las consultas directas de **WinRT GSMTC (`GlobalSystemMediaTransportControlsSessionManager.RequestAsync`)**, **Core Audio COM `eRender`** y **`agy -p "/usage"`** fallan dentro del sandbox con `UnauthorizedAccessException` / `Access is denied`; para verificaciones E2E o chequeos CLI reales deben lanzarse **directamente con `BypassSandbox: true`** sin quemar un intento previo dentro del sandbox.
* **Cortacircuitos Anti-Cuelgue y Presupuesto de Reintentos (Agentes y Subagentes):**
  * Queda **prohibido** iterar indefinidamente cuando un comando falla por el mismo error técnico, de permisos o de entorno: el máximo permitido son **2 intentos** antes de detenerse y reportar causa raíz al Orquestador.
  * Todo comando que lance ventanas PyWebView (`core.py`) o subprocesos de prueba debe ejecutarse con `NotificationTimeoutSeconds` (`30`–`60s`) y cierre `try/finally` para evitar bloqueos que quemen cuota en bucle.

---

## 4. Protocolo de Aprendizaje y Persistencia Continua

1. **Actualización Inmediata:** Si el usuario corrige una preferencia de herramientas, indica que un comando falló en su terminal o define una nueva convención de desarrollo, el agente DEBE actualizar este archivo `ENVIRONMENT.md` en esa misma respuesta.
2. **Preservación:** No se debe borrar el historial de compatibilidades ya resueltas. Las nuevas soluciones se anexan a este documento.
3. **Sincronización:** `AGENTS.md` y `MEMORY.md` mantendrán la directiva de consultar `ENVIRONMENT.md` para garantizar que todos los agentes del equipo SDD respeten estas normas en todo momento.


---

## 5. Política Innegociable de Commits en Git y Guardrails Deterministas

* ❌ **Prohibición Absoluta de Commits Autónomos:** El agente y todos los subagentes tienen TERMINANTEMENTE PROHIBIDO crear commits (`git commit`) por iniciativa propia o asumir que una tarea está cerrada antes de que el usuario la certifique.
* ✅ **Autorización Explícita Obligatoria:** Los commits están reservados EXCLUSIVAMENTE para cuando el desarrollador haya probado la funcionalidad en su entorno real y emita una orden clara de guardado (ej. "haz el commit", "guarda esto en un commit"). Ningún hotfix, spec o parche se commitea de forma anticipada.
* 🛡️ **Hard Enforcement (`.agents/hooks.json`):** El hook `PreToolUse` (`.agents/hooks/guardrail.py`) intercepta mecánicamente llamadas `run_command` para exigir confirmación explícita (`force_ask`) en `git commit`/`git push` y bloquear (`deny`) llamadas prohibidas a `tasklist`.
* ⚡ **Escritura Git fuera del Sandbox (`.git/index.lock` / Red):** En Windows, el sandbox bloquea `.git/index.lock` (`Permission denied`) y la salida de red. Tras autorización explícita del usuario (o al ejecutar `/commit`), lanzar `git add`, `git commit` y `git push` **directamente con `BypassSandbox: true`** sin quemar un intento previo fallido en sandbox, siguiendo `.agents/skills/commit/SKILL.md`.

---

## 6. Protocolo Obligatorio de Verificación de Tokens / Cuota (Pre-Flight Gate)

Para evitar interrupciones a mitad de una especificación (errores `RESOURCE_EXHAUSTED 429`) y proteger la operatividad diaria de **Akai en `Hydrogen High`**:

1. **Chequeo Oficial con 0 Consumo de Tokens (`BypassSandbox: true` directo):**
   Antes de iniciar una spec y antes de entrar en cada fase pesada de `/sdd-lite` o `/sdd-team` (especialmente antes de invocar `sdd-architect`, `sdd-developer` o `sdd-qa`), el Orquestador DEBE ejecutar **directamente con `BypassSandbox: true`** (nunca en modo sandbox, porque `agy.exe` necesita leer `C:\Users\Admin\.gemini\antigravity-cli\installation_id`, configuración local y red):
   ```bash
   agy -p "/usage" --output-format json --print-timeout 15s
   ```
   *(Validado con `"total_tokens": 0`: no consume cuota del plan. En `run_command` usa directamente `BypassSandbox: true` y `toolSummary: "Pre-flight quota check"` a la primera. Desde subprocesos Python en Windows es obligatorio pasar `stdin=subprocess.DEVNULL`; de lo contrario `agy.exe` queda esperando EOF en `stdin` hasta agotar el `--print-timeout 15s` o colgar pipes heredados, mientras que con `DEVNULL` responde en `~2.4s`).*

2. **Evaluación de `Gemini Models` (`gemini-5h` y `gemini-weekly`) y Umbrales Oficiales:**
   Se lee `command.data.groups` → `"Gemini Models"`, se convierte `reset_time` (UTC) a hora/día local y se aplica la matriz de colores/estado del setup de Akai:
   * **Óptimo — Blanco (`#FFFFFF` / `#E5E4E2`):** `>= 30%` restante en ventana de 5 horas **y** `>= 20%` restante en ventana semanal → continuar con normalidad.
   * **Precaución — Rosado carmesí (`#FF7A8A`):** `15%–29%` restante en 5 horas **o** `10%–19%` restante en ventana semanal → informar porcentajes exactos + hora y día local de renovación al usuario y solicitar confirmación explícita antes de lanzar subagentes.
   * **Crítico — Rojo oscuro (`#D60B0B` / `#9E0808`):** `< 15%` restante en 5 horas **o** `< 10%` restante en ventana semanal (o cooldown `429` activo) → **parada automática obligatoria**. No iniciar ni avanzar fases con subagentes; dejar documentado el punto exacto en `tasks.md` / `MEMORY.md` hasta el reset para no dejar la spec incompleta ni dejar a Akai sin cuota.

3. **Estrategia de Ahorro de Cuota en Sesiones SDD:**
   * Abrir un **chat nuevo por cada spec**.
   * En `/sdd-lite`, preferir **`Hydrogen (Medium/High)`** y `Model: "inherit"` en `sdd-developer` en lugar de forzar `Neon High` (`pro`), reservando `Neon High` para `/sdd-team` o decisiones arquitectónicas complejas.
   * **Usar `/model` directo en lugar de `Orchestrator`:** En sesiones con subagentes SDD, usar un modelo de un solo nivel (**`Neon High`** en `/sdd-team`, **`Hydrogen High`** en `/sdd-lite`) en vez de `Orchestrator`, ya que los subagentes SDD aplican su propio *Model Tiering* (`flash`/`inherit`) sin añadir una doble capa de delegación.
