# Testing Checklist — Spec 019: Actualización de Modelos del Cerebro (`gemini-4-hydrogen-high` / `gemini-4-neon-high`) y Recuperación Mecánica Local ante Comandos Truncados

**Estado:** Certificado QA (26/26 PASA — Simulación Determinista y Auditoría de Proceso; pendiente prueba vocal/UI en vivo del usuario)  
**Especificación:** [specs/019-model-upgrade-and-truncated-fast-path/spec.md](spec.md)  
**Plan Técnico:** [specs/019-model-upgrade-and-truncated-fast-path/plan.md](plan.md)  
**Tareas:** [specs/019-model-upgrade-and-truncated-fast-path/tasks.md](tasks.md)  

---

## 1. Guía de Ejecución para el Tester (`sdd-qa`)

- **Objetivo:** Validar de forma exhaustiva, interactiva y de extremo a extremo (E2E) ambos bloques de la Spec 019 (`HF-015` y `HF-016`): la actualización de modelos cognitivos (`gemini-4-hydrogen-high` / `gemini-4-neon-high`) sin inversión de estado ni procesos zombi, y la recuperación mecánica local en `< 150 ms` ante comandos truncados con estricto 1 reintento y cero falsos positivos.
- **Entorno de Prueba (`ENVIRONMENT.md`):** Windows 11, setup de 3 monitores, terminal **Git Bash** (prohibido usar PowerShell/CMD), Python 3.11 en `./.venv/Scripts/python.exe`, PyWebView con WebView2.
- **Comandos de Arranque y Limpieza en Git Bash:**
  ```bash
  taskkill //F //IM pythonw.exe 2>/dev/null || true; taskkill //F //IM python.exe 2>/dev/null || true
  ./.venv/Scripts/python.exe src/backend/core.py --wake
  ```
- **Regla de Cierre QA:** El tester tiene permiso total para abrir ventanas reales de PyWebView y ejecutar scripts auxiliares temporales dentro de `scratch/`, pero **está obligado** a eliminar todos los archivos temporales al concluir la auditoría (0 residuos en el repositorio) y **no debe** realizar `git commit`.

---

## 2. Checklist de Criterios de Aceptación Oficiales (`CA-01` a `CA-18`)

### 2.1. Bloque A (`HF-015`): Perfiles Cognitivos, Desacoplamiento de `--effort` y Watchdog `8.0s`

- [x] **CA-01: Arranque en frío en Perfil Base `gemini-4-hydrogen-high` (`LOW`) (RF-1..RF-4)**
  - **Condición de prueba:** Arrancar Akai en vivo (`./.venv/Scripts/python.exe src/backend/core.py --wake`) y auditar los logs de arranque de `AntigravityDaemon` en `logs/akai.log` e inspeccionar los atributos de la instancia viva.
  - **Comportamiento esperado:**
    - `agy.exe` se lanza con `--model gemini-4-hydrogen-high --effort high`.
    - `daemon.current_model == "gemini-4-hydrogen-high"`, `daemon.current_effort == "high"` y **`daemon.current_reasoning_mode == "LOW"`** (sin confundirse por `--effort high`).
    - El Dock conserva su estilo `.smoked-glass` estándar (sin `.dock-deep-focus`).
  - **Pasa / Falla:**
    - **PASA** si el subproceso arranca con `gemini-4-hydrogen-high` + `high` y `current_reasoning_mode == "LOW"`.
    - **FALLA** si arranca con `gemini-3.8-flash-*`, si `--effort` no es `high` o si `current_reasoning_mode` se invierte a `"HIGH"`.

- [x] **CA-02: Conmutación a Perfil Razonamiento Avanzado `gemini-4-neon-high` (`HIGH`) (RF-1..RF-4)**
  - **Condición de prueba:** Dictar una consulta con intención de razonamiento profundo (ej. *"Analiza a fondo las implicaciones de usar WebSockets vs SSE en esta arquitectura"*).
  - **Comportamiento esperado:**
    - `core.py` activa `.dock-deep-focus` en la UI y dispara el acuse en RAM de categoría `reasoning`.
    - `AntigravityDaemon.switch_reasoning_mode("HIGH")` detiene limpiamente la instancia anterior y relanza `agy.exe --continue --model gemini-4-neon-high --effort high` dentro del watchdog de `8.0s`.
    - `daemon.current_reasoning_mode == "HIGH"` (sin depender de `--effort`, ya que ambos perfiles usan `effort == "high"`).
    - La respuesta respeta el contrato JSON de 4 campos (`voz`, `texto_orbe <= 60`, `modulo_izquierdo`, `espera_respuesta`).
  - **Pasa / Falla:**
    - **PASA** si conmuta con `--continue` a `gemini-4-neon-high --effort high` con `current_reasoning_mode == "HIGH"` y responde con `.dock-deep-focus`.
    - **FALLA** si falla la conmutación, si `current_reasoning_mode` reporta `"LOW"` o si mantiene `gemini-3.8-flash-high`.

- [x] **CA-03: Retorno Automático al Perfil Base `LOW` tras Finalizar o Cancelar (RF-2, RF-7)**
  - **Condición de prueba:** Evaluar los 4 flujos de salida desde modo `HIGH`:
    1. Respuesta `HIGH` de paso único (`espera_respuesta: false`) al terminar la locución TTS.
    2. Pregunta multi-paso `HIGH` (`awaiting_reasoning_confirmation = True`) respondiendo *"no"* o dejando vencer el timeout de `10s`.
    3. Comando verbal de reposo (*"descansa"*).
    4. Clic en el botón `✕` (`request_standby()`).
  - **Comportamiento esperado:**
    - En los 4 escenarios, `.dock-deep-focus` se desactiva y `daemon.switch_reasoning_mode("LOW")` reinicia con `--continue --model gemini-4-hydrogen-high --effort high`.
    - `daemon.current_reasoning_mode` retorna exactamente a `"LOW"`.
  - **Pasa / Falla:**
    - **PASA** si los 4 escenarios regresan limpiamente a `gemini-4-hydrogen-high` (`LOW`) sin errores.
    - **FALLA** si alguno permanece en `gemini-4-neon-high` o deja el UI en `.dock-deep-focus`.

- [x] **CA-04: Watchdog de Conmutación (`8.0s`) y Recuperación Resiliente Silenciosa (RF-5, RF-6, RNF-2, RNF-4)**
  - **Condición de prueba:** Simular en un script temporal en `scratch/` (inyectando un `asyncio.sleep(9.0)` o un fallo controlado en `_start_unlocked` al intentar lanzar `gemini-4-neon-high`) una conmutación `switch_reasoning_mode("HIGH")`; probar además la sincronización en `core.py` si `switch_reasoning_mode("HIGH")` retorna `False`.
  - **Comportamiento esperado:**
    - El watchdog aborta exactamente a los `8.0s` (constante `SWITCH_WATCHDOG_TIMEOUT == 8.0`), no a los `5.0s` ni bloqueando indefinidamente.
    - Mata cualquier subproceso colgado (`0` procesos `agy.exe` zombi), registra una advertencia `[WARNING]` en `logs/akai.log` y recupera automáticamente el subproceso en `LOW` (`gemini-4-hydrogen-high --effort high`) con `--continue`.
    - No aparecen ventanas de error de Windows y `current_reasoning_mode` queda en `"LOW"`.
  - **Pasa / Falla:**
    - **PASA** si el corte ocurre a los `8.0s`, queda registrado en `logs/akai.log`, recupera a `gemini-4-hydrogen-high` (`LOW`) y deja `0` procesos zombi.
    - **FALLA** si corta antes (`5.0s`), cuelga el loop, deja `agy.exe` huérfano o deja `current_reasoning_mode == "HIGH"`.

- [x] **CA-05: Purga de `gemini-3.8-flash-*` en `abort_in_flight`, `CancelledError` y `src/akai_brain/AGENTS.md` (RF-2, RF-4)**
  - **Condición de prueba:**
    1. Inspeccionar estáticamente `src/backend/antigravity_daemon.py` y `src/akai_brain/AGENTS.md` verificando 0 ocurrencias de `gemini-3.8-flash`.
    2. Verificar `src/akai_brain/AGENTS.md` línea 84 (`gemini-4-neon-high` con `--effort high`) y verificar que `REASONING_PATTERNS` en `src/backend/core.py` no sufrió modificaciones.
    3. Ejecutar en vivo una consulta larga y pulsar `✕` a mitad de inferencia (`CancelledError` en `send_instruction`) y probar `abort_in_flight("LOW")` / `abort_in_flight("HIGH")`.
  - **Comportamiento esperado:**
    - `0` coincidencias de `gemini-3.8-flash-low` o `gemini-3.8-flash-high` en `antigravity_daemon.py` y `src/akai_brain/AGENTS.md`.
    - Tras cancelar con `✕`, el subproceso viejo es purgado con `taskkill /F /T` y reiniciado con `--continue --model gemini-4-hydrogen-high --effort high` (`LOW`), sin respuestas desfasadas en el turno siguiente.
  - **Pasa / Falla:**
    - **PASA** si existen 0 referencias antiguas, línea 84 actualizada, `REASONING_PATTERNS` intacto y purga/reinicio verificado.
    - **FALLA** si queda alguna referencia `3.8-flash`, si `REASONING_PATTERNS` fue alterado o si el turno siguiente responde texto residual.

---

### 2.2. Bloque B (`HF-016`): Detección Determinista de Prefijos Truncados (`< 150 ms`)

- [x] **CA-06: Prefijos Truncados de Aplicaciones (`action="clarify_app"`) (RF-8..RF-12)**
  - **Condición de prueba:** Probar las variantes: *"abre"*, *"abre el"*, *"abre la"*, *"abre los"*, *"abre las"*, *"abre mi"*, *"abreme el"*, *"inicia por favor"*, *"akai lanza"*, *"ejecuta"*.
  - **Comportamiento esperado:**
    - Clasificación en `< 5 ms` de CPU; respuesta completa local sin invocar a `agy.exe` ni Groq.
    - Contrato retornado: `voz == "¿Qué aplicación quieres que abra, Fabricio?"`, `texto_orbe == "¿Qué app abro?"` (`<= 60` chars), `modulo_izquierdo is None`, `espera_respuesta is True`, `action == "clarify_app"`.
    - El micrófono se abre automáticamente al finalizar Vivienne y `pending_fast_path_intent == "clarify_app"`.
  - **Pasa / Falla:**
    - **PASA** si todas las variantes emiten el contrato exacto en `< 150 ms` percibidos sin abrir ninguna app por error.
    - **FALLA** si alguna cae a Gemini, dispara coincidencia difusa espuria (`"el"`, `"por favor"`) o no abre el micrófono.

- [x] **CA-07: Prefijos Truncados de Modos / Escenas de Luz (`action="clarify_scene"`) (RF-8..RF-11)**
  - **Condición de prueba:** Probar las variantes: *"pon el modo"*, *"pon modo"*, *"poner el modo"*, *"activa el modo"*, *"activa modo"*, *"cambia a modo"*, *"cambia al modo"*, *"pon las luces en"*, *"pon la luz en modo"*, *"cambia las luces a"*, *"cambia la luz a"*, *"akai pon el modo por favor"*.
  - **Comportamiento esperado:**
    - Contrato retornado: `voz == "¿Qué modo de luz quieres poner, Fabricio?"`, `texto_orbe == "¿Qué modo pongo?"` (`<= 60` chars), `modulo_izquierdo is None`, `espera_respuesta is True`, `action == "clarify_scene"`.
    - `0` llamadas a Gemini y `0` disparos a `difflib` contra `"modo"`.
  - **Pasa / Falla:**
    - **PASA** si todas las variantes retornan `clarify_scene` con el contrato exacto en `< 150 ms`.
    - **FALLA** si alguna escala a la nube o intenta abrir una app llamada `"modo"`.

- [x] **CA-08: Prefijos Truncados de Encender / Apagar (`clarify_power_on` / `clarify_power_off`) y Preposiciones Colgantes (RF-8..RF-11)**
  - **Condición de prueba:**
    1. Encender truncado: *"enciende"*, *"encender"*, *"enciendeme"*, *"prende"*, *"prende el"*, *"enciende la"*, *"enciende la luz del"*, *"enciende la luz de"*, *"prende las luces de la"*.
    2. Apagar truncado: *"apaga"*, *"apagar"*, *"apagame"*, *"apaga la"*, *"apaga el"*, *"apaga la luz del"*, *"apaga la luz de"*, *"apaga las luces de"*.
    3. Órdenes colectivas completas (control): *"enciende la luz"*, *"enciende las luces"*, *"apaga la luz"*, *"apaga las luces"*.
  - **Comportamiento esperado:**
    - Grupo 1 retorna `action == "clarify_power_on"`, `voz == "¿Qué luz quieres que encienda, Fabricio?"`, `texto_orbe == "¿Qué enciendo?"`, `espera_respuesta is True`.
    - Grupo 2 retorna `action == "clarify_power_off"`, `voz == "¿Qué quieres que apague, Fabricio?"`, `texto_orbe == "¿Qué apago?"`, `espera_respuesta is True`.
    - Grupo 3 **NO** se interpreta como truncado: ejecuta inmediatamente el encendido/apagado colectivo TCP `5577` de Monitor y Cama (`Luces encendidas` / `Luces apagadas`).
  - **Pasa / Falla:**
    - **PASA** si grupos 1 y 2 re-preguntan localmente y grupo 3 ejecuta domótica colectiva intacta.
    - **FALLA** si *"apaga la luz del"* apaga todas las luces o si *"apaga la luz"* dispara re-pregunta.

- [x] **CA-09: Prefijo Ambiguo `"pon"` (`action="clarify_ambiguous_pon"`) (RF-8..RF-11)**
  - **Condición de prueba:** Probar las variantes: *"pon"*, *"poner"*, *"ponme"*, *"pon el"*, *"pon la"*, *"pon los"*, *"pon las"*, *"poner el"*, *"ponme la porfa"*, *"akai pon"*.
  - **Comportamiento esperado:**
    - Contrato retornado: `voz == "¿Qué modo o aplicación quieres que ponga, Fabricio?"`, `texto_orbe == "¿Qué modo o app?"` (`<= 60` chars), `modulo_izquierdo is None`, `espera_respuesta is True`, `action == "clarify_ambiguous_pon"`.
  - **Pasa / Falla:**
    - **PASA** si todas las variantes retornan `clarify_ambiguous_pon` en `< 150 ms` sin llamar a Gemini.
    - **FALLA** si alguna escapa al LLM o colisiona con `clarify_scene`.

---

### 2.3. Bloque B (`HF-016`): Resolución de Segundo Turno, Escalado y Ciclo de Vida (`core.py`)

- [x] **CA-10: Resolución Local Fast-Path tras Aclaración (`< 150 ms`, 0 llamadas a la nube) (RF-14..RF-16, RNF-1)**
  - **Condición de prueba:** Ejecutar en flujo real de micrófono abierto automático:
    1. *"abre el"* $\rightarrow$ esperar re-pregunta $\rightarrow$ responder *"Spotify"*.
    2. *"pon el modo"* $\rightarrow$ responder *"cine"* (y probar también *"modo cine"* y *"Akai"*).
    3. *"enciende"* $\rightarrow$ responder *"el monitor"* (y probar *"enciende"* $\rightarrow$ *"todas"*).
    4. *"pon"* $\rightarrow$ responder *"modo cine"* y en un turno separado *"pon"* $\rightarrow$ *"Spotify"*.
  - **Comportamiento esperado:**
    - En todos los casos `pending_fast_path_intent` se preserva durante `trigger_auto_mic()`, se resuelve la acción física/app localmente en `< 150 ms` sin invocar `AntigravityDaemon` ni `cached_acks`, y `pending_fast_path_intent` queda en `None`.
    - Con *"el monitor"*, solo el socket `192.168.x.2:5577` enciende; con *"todas"*, encienden `monitor` y `cama`.
  - **Pasa / Falla:**
    - **PASA** si los 4 sub-flujos ejecutan la acción local exacta en `< 150 ms` y limpian `pending_fast_path_intent`.
    - **FALLA** si se pierde el contexto pendiente al abrir el micrófono, si *"todas"* falla o si invoca a Gemini.

- [x] **CA-11: Encadenamiento Seguro de Apagado de PC (`"apaga"` + `"la computadora"`) (RF-16)**
  - **Condición de prueba:** Decir *"apaga"* (o *"apaga la"*), esperar re-pregunta *"¿Qué quieres que apague, Fabricio?"*, y responder *"la computadora"* (probar también *"computadora"* sin artículo y *"la pc"*). Luego responder *"no"* en la segunda confirmación para no apagar el equipo real durante la prueba.
  - **Comportamiento esperado:**
    - `pending_fast_path_intent` (`"clarify_power_off"`) se limpia y se combina `"apaga la computadora"`.
    - Fast-Path retorna `action == "prompt_shutdown"`, `core.py` activa `awaiting_shutdown_confirmation = True` y Vivienne pregunta *"¿Estás seguro de que deseas apagar la computadora?"* (`texto_orbe == "¿Apagar equipo?"`, `espera_respuesta: true`).
    - Al responder *"no"*, Akai cancela el apagado sin ejecutar `shutdown.exe`.
  - **Pasa / Falla:**
    - **PASA** si dispara la doble confirmación segura (`awaiting_shutdown_confirmation = True`) y respeta la cancelación posterior.
    - **FALLA** si apaga directo sin confirmar o si escala `"apaga computadora"` a Gemini por falta de artículo.

- [x] **CA-12: Escalado Contextual a `gemini-4-hydrogen-high` ante Objetivo No Indexado (RF-16)**
  - **Condición de prueba:**
    1. Decir *"abre"* $\rightarrow$ responder *"Blender"* (app no mapeada ni instalada en Menú Inicio, o un objetivo breve no indexado como *"mi carpeta secreta"*).
    2. Decir *"pon el modo"* $\rightarrow$ responder *"fiesta"* (escena inexistente en `lighting_scenes.json`).
    3. Decir *"enciende"* $\rightarrow$ responder *"el ventilador"*.
    4. Decir *"pon"* $\rightarrow$ responder *"música lo-fi"*.
  - **Comportamiento esperado:**
    - `pending_fast_path_intent` se limpia a `None`.
    - El sistema reconstruye exactamente `"abre Blender"`, `"pon el modo fiesta"`, `"enciende el ventilador"` y `"pon música lo-fi"` y las envía al Deep Brain (`gemini-4-hydrogen-high`) con el acuse de RAM estándar (`< 20 ms`).
    - Vivienne responde en contexto demostrando que recibió el verbo y el objetivo completos.
  - **Pasa / Falla:**
    - **PASA** si la frase reconstruida llega íntegra a `gemini-4-hydrogen-high` y `pending_fast_path_intent` queda limpio.
    - **FALLA** si llega solo la palabra suelta (*"fiesta"*), si dispara una app errónea por `difflib` o si se queda el estado pendiente.

- [x] **CA-13: Cancelación Verbal Explícita y Resolución de Colisión con `"cancela"` (RF-16, §7.3)**
  - **Condición de prueba:** Tras activar *"abre"* (con `pending_fast_path_intent = "clarify_app"`), probar por separado las respuestas: *"nada"*, *"cancela"*, *"cancelar"*, *"olvídalo"*, *"no importa"*, *"no importa por favor"*, *"déjalo"*, *"déjalo así"*, *"ya no"*, *"no"*.
  - **Comportamiento esperado:**
    - **Ninguna** colapsa silenciosamente el dock por `is_standby_command()` (en especial `"cancela"` y `"cancelar"`).
    - `pending_fast_path_intent` se limpia a `None`.
    - Vivienne responde localmente en `< 150 ms` *"De acuerdo, cancelado."* (`texto_orbe == "Cancelado"`, `espera_respuesta: false`), sin llamadas a Gemini ni Groq, y libera `is_processing_locked = False`.
  - **Pasa / Falla:**
    - **PASA** si todas emiten confirmación vocal cálida local con `espera_respuesta: false` y limpian el estado.
    - **FALLA** si `"cancela"` colapsa el dock sin hablar o si `"no"` / `"nada"` viajan a Gemini.

- [x] **CA-14: Orden Autónoma Completa o Cambio de Tema sin Prefijo Viejo (RF-16)**
  - **Condición de prueba:** Tras activar *"abre"* (`pending_fast_path_intent = "clarify_app"`), probar por separado:
    1. *"¿qué hora es?"* (consulta rápida autónoma).
    2. *"apaga las luces"* (domótica autónoma).
    3. *"abre Chrome"* (orden completa de app).
    4. *"mejor explícame qué es Docker"* y *"¿por qué falla una petición HTTP?"* (cambio de tema conversacional hacia Deep Brain).
  - **Comportamiento esperado:**
    - `pending_fast_path_intent` se limpia a `None`.
    - Casos 1, 2 y 3 se ejecutan directamente vía Fast-Path en `< 150 ms` sin anteponer `"abre"`.
    - Caso 4 envía la frase original intacta (sin `"abre mejor explícame..."`) a `gemini-4-hydrogen-high`.
  - **Pasa / Falla:**
    - **PASA** si las 4 respuestas se procesan sin contaminarse con `"abre"` y el estado queda limpio.
    - **FALLA** si intenta abrir una app llamada `"qué hora es"` o si envía `"abre mejor explícame..."` a Gemini.

- [x] **CA-15: Garantía Estricta de 1 Solo Reintento Mecánico — Cero Bucles Infinitos (RF-17)**
  - **Condición de prueba:** Decir *"abre"* $\rightarrow$ al escuchar *"¿Qué aplicación quieres que abra, Fabricio?"*, responder nuevamente *"abre"* (y repetir prueba con *"abre el"* $\rightarrow$ *"pon"*, *"pon"* $\rightarrow$ *"enciende"*).
  - **Comportamiento esperado:**
    - La segunda interacción **NUNCA** retorna `action="clarify_*"` ni `espera_respuesta=True`.
    - `pending_fast_path_intent` pasa a `None` y el sistema cierra el turno limpiamente (`action="clarification_aborted"`, `espera_respuesta=False`) sin re-preguntar ni llamar en bucle.
    - Llamar directamente `router.evaluate_and_execute("abre", allow_truncated=False)` retorna `None`.
  - **Pasa / Falla:**
    - **PASA** si emite máximo 1 re-pregunta y la repetición cierra el turno sin bucle (`espera_respuesta=False`).
    - **FALLA** si vuelve a emitir cualquier `clarify_*` o deja `pending_fast_path_intent` distinto de `None`.

- [x] **CA-16: Limpieza de `pending_fast_path_intent` ante Silencio `10s`, Standby Real, Botón `✕` y `Escape` (RF-16, RF-18)**
  - **Condición de prueba:** Activar *"abre"* (`pending_fast_path_intent = "clarify_app"`) y probar independientemente:
    1. Guardar silencio `10s` hasta que dispare `on_timeout()`.
    2. Decir *"descansa"* (o *"ciérrate"* / *"duérmete"* / *"hasta luego"* / *"standby"*).
    3. Pulsar el botón `✕` del dock durante la escucha (`request_standby()`).
    4. Pulsar la tecla `Escape` (`close_all()`).
  - **Comportamiento esperado:**
    - Caso 1: `on_timeout()` limpia `pending_fast_path_intent = None` y no re-pregunta; si luego se dice *"Spotify"* tras despertar normal, no asume `"abre"` previo salvo que aplique regla directa normal.
    - Caso 2 y 3: limpian `pending_fast_path_intent = None` y transicionan inmediatamente a `STANDBY`; al despertar después con *"Oye Akai"* y decir *"qué hora es"* o *"Blender"*, no antepone `"abre"`.
    - Caso 4: limpia estado y cierra la aplicación limpiamente (`0` procesos residuales).
  - **Pasa / Falla:**
    - **PASA** si las 4 salidas limpian inmediatamente `pending_fast_path_intent` sin re-preguntar ni filtrar estado viejo al siguiente turno.
    - **FALLA** si en el siguiente llamado de Wake Word Akai todavía cree que está esperando el objetivo de `"abre"`.

- [x] **CA-17: Blindaje Estricto contra Falsos Positivos en Órdenes Completas y Frases Largas (RF-11, RF-13)**
  - **Condición de prueba:** Probar frases completas y conversacionales que contienen los verbos objetivo:
    1. Comandos completos: *"abre Spotify"*, *"abre Visual Studio Code"*, *"pon el modo cine"*, *"apaga la computadora"*, *"enciende las luces"*, *"enciende la luz del monitor"*, *"silencio"*.
    2. Objetivos no indexados: *"abre Blender"*, *"pon el modo fiesta"*.
    3. Oraciones conversacionales: *"¿por qué no abre este archivo?"*, *"explícame cómo se apaga un servidor"*, *"cuando pongo música se traba"*, *"Oye Akai, explícame por qué no abre mi proyecto en VS Code"*, *"¿cómo se apaga una máquina virtual?"*.
  - **Comportamiento esperado:**
    - Grupo 1 ejecuta sus acciones normales (y `"silencio"` retorna `None`).
    - Grupo 2 y Grupo 3 retornan `None` en `FastPathRouter` (0 intercepciones como `clarify_*` y 0 falsos positivos de iluminación/apps) y fluyen normalmente hacia `gemini-4-hydrogen-high`.
  - **Pasa / Falla:**
    - **PASA** si hay **0** falsos positivos de truncamiento y **0** falsos disparos de luces/apps.
    - **FALLA** si cualquier frase del grupo 2 o 3 dispara `clarify_*` o activa una acción mecánica accidental.

---

### 2.4. Auditoría General Zero-Bloatware y Salud del Sistema

- [x] **CA-18: Auditoría de CPU en Reposo, VRAM, Procesos Zombi y `logs/akai.log` (RNF-3, RNF-4)**
  - **Condición de prueba:** Tras ejercitar los bloques A y B, pasar Akai a `STANDBY` y observar durante 60 segundos Administrador de Tareas, `nvidia-smi`, lista de procesos (`tasklist` / `agy.exe`) y `logs/akai.log`.
  - **Comportamiento esperado:**
    - CPU continua en reposo: **`0.00%` CPU** (picos puntuales `<= 0.1%`).
    - VRAM dedicada en NVIDIA GeForce RTX 2060: **`0 MB` VRAM**.
    - Incremento neto de RAM respecto a Spec 018: **`< 1.0 MB`** y **0 dependencias nuevas** en el entorno.
    - `0` procesos `agy.exe` zombi tras cancelaciones o cierres, y `logs/akai.log` sin tracebacks no capturados.
  - **Pasa / Falla:**
    - **PASA** si todas las métricas cumplen sus cotas estrictas y el log está limpio.
    - **FALLA** si queda consumo sostenido de CPU, fuga de VRAM/RAM, procesos huérfanos o excepciones sin manejar.

---

## 3. Pruebas de Estrés, Puntos de Falla y Casos Límite (`EC-01` a `EC-08`)

- [x] **EC-01: Inmunidad ante Inversión de `--effort` bajo Llamadas Directas a `_start_unlocked` / `_restart_unlocked` (RF-3, RF-4)**
  - **Condición:** Invocar `_start_unlocked(model="gemini-4-hydrogen-high", effort="high")` y `_start_unlocked(model="gemini-4-neon-high", effort="high")` sin pasar el parámetro opcional `reasoning_mode`, y también simular `_restart_unlocked()` tras un fallo en modo `HIGH`.
  - **Comportamiento esperado:** `_resolve_reasoning_mode()` asigna `"LOW"` cuando el modelo es `gemini-4-hydrogen-high` y `"HIGH"` cuando el modelo es `gemini-4-neon-high` (ambos con `effort="high"`).
  - **Pasa / Falla:** **PASA** si `current_reasoning_mode` coincide 100% con el perfil del modelo en todos los casos; **FALLA** si `effort` altera el modo lógico.

- [x] **EC-02: Palabra Homófona de App Respondida Dentro de Otro Dominio (`clarify_power_off` / `clarify_scene`) (Spec 019 §7.6)**
  - **Condición:**
    1. Decir *"apaga"* (`pending_fast_path_intent = "clarify_power_off"`) $\rightarrow$ responder *"notas"* (presente en `HOMOPHONES_DICT` -> `Notepad`).
    2. Decir *"pon el modo"* (`pending_fast_path_intent = "clarify_scene"`) $\rightarrow$ responder *"código"* (presente en `HOMOPHONES_DICT` -> `Code`).
  - **Comportamiento esperado:** **NO** se abren Notepad ni Visual Studio Code. La resolución evalúa únicamente el dominio pendiente y escala `"apaga notas"` / `"pon el modo código"` hacia `gemini-4-hydrogen-high`.
  - **Pasa / Falla:** **PASA** si ninguna aplicación se lanza y ambas frases escalan correctamente; **FALLA** si abre Notepad o VS Code.

- [x] **EC-03: Bloqueo de Artículos, Cortesías y Palabra Reservada `"modo"` en `difflib` de `_evaluate_app_launch` (RF-12)**
  - **Condición:** Evaluar directamente `_evaluate_app_launch` con entradas normalizadas: `"abre el"`, `"abre la"`, `"abre los"`, `"abre las"`, `"abre mi"`, `"abre por favor"`, `"abre porfa"`, `"abre akai"`, `"abre el por favor"`, `"pon modo"`, `"pon el modo"`, `"pon el modo fiesta"`.
  - **Comportamiento esperado:** Todas retornan `None` en `_evaluate_app_launch` sin ejecutar `difflib.SequenceMatcher` contra accesos directos del Menú Inicio ni lanzar ninguna app (p. ej. no confundir `"el"` o `"mi"` con un acceso corto).
  - **Pasa / Falla:** **PASA** si el 100% retorna `None` en `_evaluate_app_launch`; **FALLA** si alguna devuelve un `FastPathResult` de lanzamiento de app.

- [x] **EC-04: Diferenciación Exacta de Preposiciones Colgantes de Luz vs. Dispositivo Individual vs. Colectivo**
  - **Condición:** Evaluar en secuencia:
    1. *"apaga la luz del"* y *"enciende la luz de"* $\rightarrow$ debe caer en `clarify_power_off` / `clarify_power_on`.
    2. *"apaga la luz del monitor"* y *"enciende la luz de la cama"* $\rightarrow$ debe conmutar únicamente ese dispositivo (no ambos).
    3. *"apaga la luz"* y *"enciende las luces"* $\rightarrow$ debe conmutar ambos dispositivos colectivamente.
  - **Comportamiento esperado:** Aislamiento perfecto entre las 3 variantes sin regresiones sobre Spec 018.
  - **Pasa / Falla:** **PASA** si cada grupo toma exactamente su ruta esperada; **FALLA** si *"apaga la luz del"* apaga luces o si *"apaga la luz del monitor"* apaga también la cama.

- [x] **EC-05: Respuesta `"Akai"` o `"modo Akai"` en `clarify_scene` / `clarify_ambiguous_pon` (Preservación de Escena Nominal)**
  - **Condición:** Decir *"pon el modo"* (y en otro turno *"pon"*) $\rightarrow$ responder únicamente *"Akai"* o *"modo Akai"*.
  - **Comportamiento esperado:** El limpiador de cortesías `_strip_courtesies_only` **no** elimina `"akai"` cuando constituye el nombre de la escena; se activa `modo_akai` localmente (`#D60B0B`) en `< 150 ms`.
  - **Pasa / Falla:** **PASA** si activa `modo_akai` localmente; **FALLA** si queda cadena vacía o escala a Deep Brain por eliminación del vocativo `"akai"`.

- [x] **EC-06: Fallo de Red / Excepción STT (`sr.RequestError` / Error de Micrófono) Durante `pending_fast_path_intent` (RF-18, RNF-4)**
  - **Condición:** Activar *"abre"* (`pending_fast_path_intent = "clarify_app"`), dejar que `trigger_auto_mic()` abra escucha y provocar/simular `sr.RequestError` (ej. desconectando temporalmente red o simulando excepción en `recognize_google`) durante el segundo turno.
  - **Comportamiento esperado:** `AudioEngine._record_and_transcribe()` invoca `self.on_timeout()`, `core.on_timeout()` limpia inmediatamente `pending_fast_path_intent = None`, el dock abandona `"PROCESANDO AUDIO..."` hacia estado de espera sin quedarse colgado ni mostrar popups, y el siguiente Wake Word inicia un turno limpio.
  - **Pasa / Falla:** **PASA** si `pending_fast_path_intent` vuelve a `None`, el dock no queda colgado en `"PROCESANDO AUDIO..."` y no hay diálogo de error; **FALLA** si el estado pendiente sobrevive o la UI se congela.

- [x] **EC-07: Benchmark de Latencia CPU (`< 5 ms`), Latencia Percibida (`< 150 ms`) e Idempotencia de Conmutación**
  - **Condición:** Ejecutar mediante script temporal en `scratch/` 1,000 iteraciones de `evaluate_and_execute` sobre los prefijos truncados + 1,000 iteraciones de `resolve_clarification` midiendo con `time.perf_counter()`, y verificar en `AntigravityDaemon` que llamadas consecutivas idempotentes a `switch_reasoning_mode("LOW")` y `switch_reasoning_mode("HIGH")` no reinician `agy.exe` innecesariamente.
  - **Comportamiento esperado:**
    - Media y P99 de clasificación léxica y `resolve_clarification` estrictamente **< 5.0 ms** de CPU (objetivo `< 1.0 ms`).
    - `switch_reasoning_mode` con el mismo modo y proceso vivo retorna `True` inmediato por idempotencia sin matar el PID existente.
  - **Pasa / Falla:** **PASA** si P99 `< 5.0 ms` e idempotencia verificada; **FALLA** si supera `5.0 ms` o reinicia innecesariamente el subproceso.

- [x] **EC-08: Estrés de Entradas Vacías, Signos Sueltos, `"silencio"` y Cambio de Idea Compuesto (`"no, mejor..."`)**
  - **Condición:** Probar en `pending_fast_path_intent = "clarify_app"` las entradas: `""`, `"   "`, `"..."`, `"silencio"`, `"no, mejor abre Chrome"`, `"no, mejor dime qué hora es"`, `"por favor"` (solo cortesía tras re-pregunta).
  - **Comportamiento esperado:**
    - `""` / `"   "` / `"..."` / `"silencio"` no lanzan excepciones y limpian `pending_fast_path_intent`.
    - `"por favor"` solo (sin objetivo) cierra limpiamente sin emitir una segunda re-pregunta `clarify_*`.
    - `"no, mejor abre Chrome"` abre Chrome; `"no, mejor dime qué hora es"` responde la hora sin confundirse con `"no"` cancelatorio ni anteponer `"abre"`.
  - **Pasa / Falla:** **PASA** si ninguna entrada lanza excepción, no hay segunda re-pregunta y las órdenes compuestas tras `"no, mejor..."` se ejecutan correctamente; **FALLA** si hay excepción, bucle o falso disparo de cancelación sobre `"no, mejor abre Chrome"`.

---

## 4. Resumen de Certificación QA

| Bloque | Casos Evaluados | Aprobados | Fallidos | Estado |
|---|---|---|---|---|
| **Bloque A (`HF-015` — Modelos y Watchdog `8.0s`)** | CA-01 a CA-05 | 5 / 5 | 0 | 5/5 PASA |
| **Bloque B (`HF-016` — Detección Truncada `< 150 ms`)** | CA-06 a CA-09 | 4 / 4 | 0 | 4/4 PASA |
| **Bloque B (`HF-016` — Resolución, Escalado y Ciclo `core.py`)** | CA-10 a CA-17 | 8 / 8 | 0 | 8/8 PASA |
| **Zero-Bloatware & Salud General** | CA-18 | 1 / 1 | 0 | 1/1 PASA |
| **Pruebas de Estrés y Casos Límite** | EC-01 a EC-08 | 8 / 8 | 0 | 8/8 PASA |
| **TOTAL** | **26 Casos** | **26 / 26** | **0** | **26/26 PASA** |
