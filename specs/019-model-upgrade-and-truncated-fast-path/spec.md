# Spec 019 — Actualización de Modelos del Cerebro (Hydrogen High / Neon High) y Recuperación Mecánica Local ante Comandos Truncados

**Estado:** Aprobada (SDD Phase 3 Completada)  
**Área:** Deep Brain (`AntigravityDaemon`) / Fast-Path Router Local / Máquina de Estados Conversacional (`core.py`)  
**Alcance Unificado del Roadmap:** Nivel 1 — `HF-015` + `HF-016`  
**Fecha:** Noviembre 2026  
**Autor:** SDD Spec Writer (Product Manager)  

---

## 1. Contexto y Motivación

Con la consolidación de la **Spec 018 (Fast-Path Router Local Determinista y Banco de Acuses en RAM)**, Akai OS Assistant desplazó la mayoría de las órdenes mecánicas cotidianas hacia ejecución local en `< 150 ms`, reduciendo drásticamente el volumen de invocaciones al subproceso cognitivo en la nube (`agy.exe`). Al mismo tiempo, la experiencia diaria con el enrutador local dejó al descubierto dos oportunidades de mejora de Nivel 1 registradas en [docs/roadmap.md](../../docs/roadmap.md) (`HF-015` y `HF-016`), cuya cohesión y acoplamiento sobre el bucle principal justifican unificarlas bajo la **Spec 019**.

### 1.1. Bloque A (`HF-015`) — Actualización Cognitiva del Cerebro y Riesgo Crítico por Inversión de `--effort`
Al disminuir el consumo de tokens diarios gracias al Fast-Path Router, resulta viable y deseable elevar la calidad cognitiva de las consultas que sí escalan al Deep Brain:
- **Perfil Base (`LOW` / Operación Estándar):** Migrar de `gemini-3.8-flash-low` (`--effort low`) a **`gemini-4-hydrogen-high`** con **`--effort high`**.
- **Perfil Razonamiento Avanzado (`HIGH` / Deep Reasoning):** Migrar de `gemini-3.8-flash-high` (`--effort high`) a **`gemini-4-neon-high`** con **`--effort high`**.

Sin embargo, el análisis del código actual en [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) revela dos riesgos críticos ante este cambio:
1. **Inversión de estado lógico (`current_reasoning_mode`):** `_start_unlocked()` infiere actualmente `current_reasoning_mode = "HIGH" if effort.lower() == "high" else "LOW"`. Con los nuevos perfiles, tanto el modo base como el avanzado usan `--effort high`, por lo que dicha heurística confundiría ambos perfiles y rompería la máquina de estados en `AntigravityDaemon` y en [src/backend/core.py](../../src/backend/core.py), rompiendo la idempotencia, el retorno automático al modo base y la activación visual de *Deep Focus*.
2. **Holgura del Watchdog de conmutación:** El reinicio en caliente con `--continue` hacia `gemini-4-neon-high` requiere mayor margen de arranque que el modelo Flash anterior; el límite actual de `5.0s` resulta ajustado y debe ampliarse a **`8.0s`** conservando la recuperación resiliente automática hacia el perfil base.

### 1.2. Bloque B (`HF-016`) — El Viaje Innecesario a la Nube ante Comandos Mecánicos Truncados
Cuando el audio del usuario o el motor STT se corta antes de capturar el objeto de un comando mecánico —produciendo frases truncadas como *"abre"*, *"abre el"*, *"pon el modo"*, *"cambia las luces a"*, *"enciende"*, *"apaga"* o *"pon"*—, el Fast-Path Router actual no encuentra un objetivo válido y delega la locución incompleta al LLM en la nube (`agy.exe`). Esto provoca un viaje de varios segundos únicamente para que Gemini pregunte qué quería abrir, encender o activar el usuario, rompiendo la sensación de inmediatez del asistente.

### 1.3. La Solución Integral (Spec 019)
Unificar ambos bloques en una entrega limpia y sin deuda técnica:
1. **Actualización y Centralización de Perfiles Cognitivos:** Definir constantes explícitas para `gemini-4-hydrogen-high` (`LOW`) y `gemini-4-neon-high` (`HIGH`), desacoplar el modo lógico respecto al valor de `--effort`, ampliar el watchdog de conmutación a `8.0s` y preservar íntegro el ciclo de retorno automático al modo base.
2. **Recuperación Mecánica Local en `< 150 ms`:** Dotar a [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py) de detección determinista (`< 5 ms` CPU) para las 3 familias truncadas (Apps, Escenas de Luz, Encender/Apagar) más el prefijo ambiguo *"pon"*, respaldada por una máquina de estados efímera de un único reintento (`pending_fast_path_intent`) en [src/backend/core.py](../../src/backend/core.py) capaz de resolver localmente, cancelar con calidez, escalar con contexto reconstruido a `gemini-4-hydrogen-high` o aceptar cambios de tema sin bucles infinitos.

---

## 2. Usuarios e Historias de Usuario

### 2.1. Usuarios
- **Usuario Principal (Fabricio Moreno / Azbadger):** Interactúa con Akai por voz en su setup de 3 monitores. Espera mayor inteligencia en sus consultas diarias y razonamiento profundo confiable cuando lo solicita, así como respuestas reactivas locales cuando una orden mecánica queda cortada por pausa o recorte del micrófono.
- **Akai OS Assistant (Núcleo Local & Deep Brain):** Orquestador híbrido que mantiene su política *Zero-Bloatware* (`~0%` CPU en reposo, `0 MB` VRAM en RTX 2060) y respeta estrictamente el contrato JSON de 4 campos.

### 2.2. Historias de Usuario (HU)

- **HU-1: Cerebro Diario Superior con `gemini-4-hydrogen-high` (`HF-015`)**  
  *Como* usuario realizando consultas cotidianas que exceden el Fast-Path,  
  *quiero* que el perfil base de Akai opere por defecto con `gemini-4-hydrogen-high` (`--effort high`),  
  *para* obtener respuestas más precisas, naturales y capaces sin intervención manual.

- **HU-2: Razonamiento Profundo con `gemini-4-neon-high` y Retorno Automático (`HF-015`)**  
  *Como* usuario enfrentando análisis complejos o arquitectura avanzada,  
  *quiero* que al activar el razonamiento avanzado Akai conmute de forma estable a `gemini-4-neon-high` (`--effort high`) con un watchdog de `8.0s`,  
  *y que* al concluir la tarea, rechazar continuar o pasar a Standby regrese automáticamente a `gemini-4-hydrogen-high`.

- **HU-3: Re-pregunta Instantánea Local ante Comandos Truncados (`HF-016`)**  
  *Como* usuario cuyo audio o dictado se corta a mitad de una orden (*"abre..."*, *"pon el modo..."*, *"enciende..."*, *"apaga..."*, *"pon..."*),  
  *quiero* que Akai detecte localmente la intención incompleta y me pregunte de forma cálida con Vivienne qué deseaba ejecutar en `< 150 ms` con el micrófono abierto,  
  *para* completar la orden de inmediato sin esperar varios segundos a la nube.

- **HU-4: Resolución Local o Encadenamiento Seguro con el Objetivo Faltante (`HF-016`)**  
  *Como* usuario respondiendo a la aclaración de Akai (ej. *"Spotify"*, *"cine"*, *"el monitor"*, *"la computadora"*),  
  *quiero* que Akai combine mi respuesta con la intención pendiente en `< 150 ms` (incluyendo la doble confirmación de apagado ante *"apaga"* + *"la computadora"*),  
  *para* ejecutar la acción con la misma velocidad que un comando completo.

- **HU-5: Escalado Inteligente con Contexto ante Objetivos No Indexados (`HF-016`)**  
  *Como* usuario respondiendo con un objetivo breve que Fast-Path no tiene indexado (ej. *"abre"* + *"Blender"* o *"pon el modo"* + *"fiesta"*),  
  *quiero* que Akai reconstruya la instrucción completa (*"abre Blender"*, *"pon el modo fiesta"*) y la envíe a `gemini-4-hydrogen-high`,  
  *para* no perder el contexto de la primera mitad de mi orden.

- **HU-6: Cancelación Explícita, Cambio de Tema y Cero Bucles Infinitos (`HF-016`)**  
  *Como* usuario que cambió de opinión o prefirió hacer otra consulta (*"nada"*, *"cancela"*, *"olvídalo"*, *"¿qué hora es?"*), o que guardó silencio,  
  *quiero* que Akai descarte la aclaración pendiente de inmediato sin insistir ni quedar atrapado en re-preguntas,  
  *para* mantener una conversación fluida y predecible.

- **HU-7: Blindaje Estricto contra Falsos Positivos (`HF-016`)**  
  *Como* usuario formulando órdenes completas o frases conversacionales que contengan verbos como *"abre"*, *"pon"*, *"enciende"* o *"apaga"*,  
  *quiero* que Akai nunca las malinterprete como comandos truncados,  
  *para* evitar interrupciones absurdas durante el flujo normal de uso.

---

## 3. Definiciones y Terminología

- **Perfil Base (`LOW` / Operación Estándar):** Estado cognitivo predeterminado del demonio Antigravity (`agy.exe`), configurado con modelo `gemini-4-hydrogen-high` y esfuerzo `high`.
- **Perfil Razonamiento Avanzado (`HIGH` / Deep Reasoning):** Estado cognitivo elevado bajo demanda para análisis profundos, configurado con modelo `gemini-4-neon-high` y esfuerzo `high`.
- **Modo Lógico (`current_reasoning_mode`):** Bandera de estado de negocio (`"LOW"` o `"HIGH"`) que gobierna el flujo de confirmación, el sesgo de retorno a la base y la estética *Deep Focus* en la UI; es independiente del string `--effort` exigido por cada familia de modelos.
- **Watchdog de Conmutación (`8.0s`):** Límite temporal máximo asignado al reinicio en caliente con `--continue` dentro de `switch_reasoning_mode`; si se excede, el sistema aborta la transición y ejecuta recuperación resiliente al Perfil Base.
- **Prefijo Mecánico Truncado:** Locución normalizada cuyo contenido completo (excluyendo vocativo `"akai"` o cortesías `"por favor"` / `"porfa"`) coincide exclusivamente con un verbo o locución introductoria de comando mecánico soportado sin un argumento objetivo válido.
- **Estado Pendiente Efímero (`pending_fast_path_intent`):** Memoria volátil de un único turno en `core.py` que retiene la categoría truncada mientras Akai espera la aclaración verbal del usuario tras emitir `espera_respuesta: true`.
- **Reintento Mecánico Único:** Garantía estricta según la cual una orden truncada solo puede desencadenar como máximo una re-pregunta de aclaración (`clarify_*`), prohibiendo encadenamientos o bucles repetitivos.
- **Escalado Contextual a Deep Brain:** Reconstrucción de la frase combinada (*prefijo pendiente + objetivo breve*) cuando el objetivo no existe en Fast-Path, despachándola hacia `gemini-4-hydrogen-high` para preservar la intención íntegra.

---

## 4. Requisitos Funcionales (EARS)

### 4.1. Bloque A — Actualización de Modelos del Cerebro de Akai (`HF-015`)

#### 4.1.1. Centralización de Perfiles y Erradicación de Referencias Obsoletas
- **RF-1 (Ubiquitous):** EL SISTEMA centralizará en [src/backend/antigravity_daemon.py](../../src/backend/antigravity_daemon.py) las definiciones oficiales de los dos perfiles cognitivos mediante constantes explícitas inmutables:
  - **Perfil Base (`LOW`):** modelo `gemini-4-hydrogen-high`, esfuerzo `high`.
  - **Perfil Razonamiento Avanzado (`HIGH`):** modelo `gemini-4-neon-high`, esfuerzo `high`.
- **RF-2 (Ubiquitous):** EL SISTEMA erradicará toda referencia fija a `gemini-3.8-flash-low` y `gemini-3.8-flash-high` en `__init__`, `_start_unlocked`, `switch_reasoning_mode`, `abort_in_flight` y en el bloque de recuperación tras `asyncio.CancelledError` dentro de `send_instruction`, consumiendo exclusivamente las constantes centralizadas de perfil. Asimismo, se actualizará la referencia descriptiva en [src/akai_brain/AGENTS.md](../../src/akai_brain/AGENTS.md#L84) de `gemini-3.8-flash-high` con `--effort high` a `gemini-4-neon-high` con `--effort high` (sin añadir nuevos disparadores verbales en `REASONING_PATTERNS`).

#### 4.1.2. Clasificación Explícita del Modo Lógico (Desacoplamiento de `--effort`)
- **RF-3 (Ubiquitous):** EL SISTEMA determinará y asignará el modo lógico `current_reasoning_mode` (`"LOW"` o `"HIGH"`) exclusivamente a partir del perfil o identificador de modelo solicitado (`gemini-4-hydrogen-high` $\rightarrow$ `"LOW"`, `gemini-4-neon-high` $\rightarrow$ `"HIGH"`, o parámetro explícito de modo), y **NUNCA** a partir del valor de `--effort`.
- **RF-4 (State-driven):** MIENTRAS `AntigravityDaemon` inicie en frío, reinicie en caliente, conmute de modo, aborte una instrucción en vuelo (`abort_in_flight`) o se recupere de una cancelación (`asyncio.CancelledError`), EL SISTEMA mantendrá estricta coherencia entre el par `(modelo, effort)` del subproceso `agy.exe` y el atributo `current_reasoning_mode` reportado a `core.py`.

#### 4.1.3. Watchdog de Conmutación (`8.0s`), Resiliencia y Retorno Automático
- **RF-5 (Event-driven):** CUANDO se invoque `switch_reasoning_mode(target_mode)`, EL SISTEMA ejecutará la detención limpia y el relanzamiento con `--continue` protegido por un watchdog estricto de **8.0 segundos**.
- **RF-6 (Unwanted Behaviour):** SI `switch_reasoning_mode` excede los **8.0 segundos** o falla al iniciar el perfil objetivo (incluido `gemini-4-neon-high`), ENTONCES EL SISTEMA detendrá cualquier subproceso colgado, registrará la advertencia en [logs/akai.log](../../logs/akai.log), ejecutará automáticamente la recuperación resiliente al Perfil Base (`LOW` $\rightarrow$ `gemini-4-hydrogen-high` con `--effort high`) usando `--continue`, apagará el efecto *Deep Focus* en la UI, y **Vivienne aclarará brevemente de forma verbal al responder** que el modo avanzado no respondió a tiempo y que lo resolvió con el modelo base (sin emitir diálogos de error ni bloquear la UI).
- **RF-7 (State-driven):** EL SISTEMA conservará intacto el flujo existente de retorno automático al Perfil Base (`LOW` $\rightarrow$ `gemini-4-hydrogen-high` con `--effort high`) en todos los escenarios definidos en Spec 014:
  1. Al finalizar la locución de una respuesta `HIGH` con `espera_respuesta: false`.
  2. Ante rechazo verbal, nueva orden no afirmativa o timeout de 10 segundos tras confirmación multi-paso (`awaiting_reasoning_confirmation`).
  3. Ante transición a Standby por comando verbal o botón `✕` (`request_standby()`), así como ante cancelación de tarea (`asyncio.CancelledError`) o `abort_in_flight()`.

---

### 4.2. Bloque B — Recuperación Mecánica Local ante Comandos Truncados (`HF-016`)

#### 4.2.1. Detección Determinista de Prefijos Truncados (`fast_path_router.py`)
- **RF-8 (Ubiquitous):** EL SISTEMA ejecutará la detección de comandos mecánicos truncados dentro de [src/backend/fast_path_router.py](../../src/backend/fast_path_router.py) de forma totalmente determinista en **menos de 5 milisegundos de CPU**, sin llamadas a la nube ni a Groq.
- **RF-9 (Event-driven):** CUANDO la locución normalizada (admitiendo opcionalmente el vocativo `"akai"` o fórmulas de cortesía `"por favor"` / `"porfa"` al inicio y/o al final, pero sin argumento objetivo válido) coincida íntegramente con alguna de las cuatro familias truncadas, EL SISTEMA emitirá de inmediato la re-pregunta local correspondiente con `modulo_izquierdo: null` y `espera_respuesta: true`:
  1. **Familia Apps (`action = "clarify_app"`):**
     - *Patrones:* `"abre"`, `"abrir"`, `"abreme"`, `"inicia"`, `"iniciar"`, `"lanza"`, `"lanzar"`, `"ejecuta"`, `"ejecutar"`, opcionalmente seguidos de un artículo/posesivo suelto (`"el"`, `"la"`, `"los"`, `"las"`, `"mi"`).
     - *Contrato:* `voz`: *"¿Qué aplicación quieres que abra, Fabricio?"*, `texto_orbe`: *"¿Qué app abro?"*, `espera_respuesta`: `true`.
  2. **Familia Modos / Escenas de Luz (`action = "clarify_scene"`):**
     - *Patrones:* `"pon el modo"`, `"pon modo"`, `"poner el modo"`, `"poner modo"`, `"activa el modo"`, `"activar el modo"`, `"activa modo"`, `"activar modo"`, `"cambia a modo"`, `"cambia al modo"`, `"cambiar a modo"`, `"cambiar al modo"`, `"pon las luces en"`, `"pon la luz en"`, `"cambia las luces a"`, `"cambia la luz a"` (admitiendo opcionalmente la palabra final suelta `"modo"` en los prefijos de luces).
     - *Contrato:* `voz`: *"¿Qué modo de luz quieres poner, Fabricio?"*, `texto_orbe`: *"¿Qué modo pongo?"*, `espera_respuesta`: `true`.
  3. **Familia Encender / Apagar (`action = "clarify_power_on"` / `action = "clarify_power_off"`):**
     - *Encender (`clarify_power_on`):* `"enciende"`, `"encender"`, `"enciendeme"`, `"prende"`, `"prender"`, opcionalmente seguidos de artículo suelto (`"el"`, `"la"`, `"las"`, `"los"`), **así como preposiciones colgantes de luz** (`"enciende/encender/prende/prender la luz de/del/de la/de los/de las"` o `"las luces de/del/de la"` sin indicar `"monitor"` ni `"cama"`). *(Nota: `"enciende la luz"` / `"enciende las luces"` sin preposición colgante permanecen intactos como orden colectiva completa).*
       - *Contrato:* `voz`: *"¿Qué luz quieres que encienda, Fabricio?"*, `texto_orbe`: *"¿Qué enciendo?"*, `espera_respuesta`: `true`.
     - *Apagar (`clarify_power_off`):* `"apaga"`, `"apagar"`, `"apagame"`, opcionalmente seguidos de artículo suelto (`"el"`, `"la"`, `"las"`, `"los"`), **así como preposiciones colgantes de luz** (`"apaga/apagar la luz de/del/de la/de los/de las"` o `"las luces de/del/de la"` sin indicar `"monitor"` ni `"cama"`). *(Nota: `"apaga la luz"` / `"apaga las luces"` sin preposición colgante permanecen intactos como orden colectiva completa).*
       - *Contrato:* `voz`: *"¿Qué quieres que apague, Fabricio?"*, `texto_orbe`: *"¿Qué apago?"*, `espera_respuesta`: `true`.
  4. **Prefijo Ambiguo `"pon"` (`action = "clarify_ambiguous_pon"`):**
     - *Patrones:* `"pon"`, `"poner"`, `"ponme"`, `"pon el"`, `"pon la"`, `"pon los"`, `"pon las"` (así como `"poner el/la/los/las"` y `"ponme el/la/los/las"` cuando no incluyan `"modo"` ni objetivo).
     - *Contrato:* `voz`: *"¿Qué modo o aplicación quieres que ponga, Fabricio?"*, `texto_orbe`: *"¿Qué modo o app?"*, `espera_respuesta`: `true`.
- **RF-10 (Ubiquitous):** Todas las locuciones de re-pregunta y cancelación local serán redactadas con calidez y estructura gramatical natural en español para preservar la entonación nativa de Vivienne (`xml:lang='es-ES'`) y mantendrán `texto_orbe` estrictamente en `≤ 60` caracteres.

#### 4.2.2. Blindaje Estricto contra Falsos Positivos y Precedencia
- **RF-11 (Ubiquitous):** EL SISTEMA evaluará primero todas las reglas de comandos completos del Fast-Path Router (apagado seguro, consultas rápidas, domótica/escenas completas como *"enciende las luces"* o *"pon el modo cine"*, y lanzamiento de aplicaciones con objetivo válido) antes de clasificar una locución como prefijo truncado.
- **RF-12 (Unwanted Behaviour):** EL SISTEMA **NO** evaluará artículos sueltos (`"el"`, `"la"`, `"los"`, `"las"`, `"mi"`), palabras reservadas (`"modo"`) ni muletillas aisladas (`"por favor"`, `"porfa"`, `"akai"`) como nombres de aplicación válidos en la búsqueda difusa de aplicaciones, impidiendo coincidencias espurias antes de la detección de truncamiento.
- **RF-13 (Unwanted Behaviour):** EL SISTEMA **NO** interceptará como truncados:
  1. Comandos completos (ej. *"abre Spotify"*, *"pon el modo cine"*, *"apaga la computadora"*, *"enciende las luces"*).
  2. Comandos con un objetivo explícito no indexado en Fast-Path (ej. *"abre Blender"*, *"pon el modo fiesta"*), los cuales deberán fluir normalmente al Deep Brain.
  3. Oraciones conversacionales, preguntas o explicaciones que contengan *"abre"*, *"pon"*, *"enciende"* o *"apaga"* en el cuerpo o en medio de la frase (ej. *"¿por qué no abre este archivo?"*, *"explícame cómo se apaga un servidor"*, *"cuando pongo música se traba"*).
  4. La palabra reservada `"silencio"` (manteniendo la exclusión de Spec 018 RF-13).

#### 4.2.3. Máquina de Estados Efímera `pending_fast_path_intent` en `core.py`
- **RF-14 (Event-driven):** CUANDO el Fast-Path Router retorne un resultado con `action` en `{clarify_app, clarify_scene, clarify_power_on, clarify_power_off, clarify_ambiguous_pon}`, EL SISTEMA almacenará dicho estado pendiente en `pending_fast_path_intent` dentro de [src/backend/core.py](../../src/backend/core.py) y abrirá el micrófono automáticamente al concluir la locución de re-pregunta (`espera_respuesta: true`).
- **RF-15 (State-driven):** MIENTRAS `pending_fast_path_intent` se encuentre activo y se dispare la apertura automática del micrófono (`trigger_auto_mic()`), EL SISTEMA **preservará** intacto `pending_fast_path_intent` para recibir la respuesta del usuario.
- **RF-16 (Event-driven):** CUANDO el usuario responda estando `pending_fast_path_intent` activo, EL SISTEMA aplicará estrictamente la siguiente jerarquía de decisión:
  1. **Cancelación Verbal Explícita (Prioridad sobre Standby parcial):** SI el usuario responde con una expresión explícita de cancelación (`"nada"`, `"cancela"`, `"cancelar"`, `"olvídalo"`, `"olvidalo"`, `"no importa"`, `"déjalo"`, `"dejalo"`, `"ya no"`, `"no"`, incluyendo variantes breves con cortesía como `"no importa por favor"` o `"déjalo así"`), ENTONCES EL SISTEMA limpiará `pending_fast_path_intent`, responderá localmente en `< 150 ms` con confirmación breve y cálida (ej. `voz`: *"De acuerdo, cancelado."*, `texto_orbe`: *"Cancelado"*, `espera_respuesta`: `false`) y omitirá cualquier llamada a Gemini. En particular, `"cancela"` y `"cancelar"` durante una aclaración activa se resolverán por esta rama con respuesta cálida antes que el colapso inmediato de Standby.
  2. **Comando Real de Standby:** SI el usuario pronuncia un comando inequívoco de reposo/cierre (ej. *"descansa"*, *"ciérrate"*, *"duérmete"*, *"hasta luego"*, *"standby"*), ENTONCES EL SISTEMA limpiará `pending_fast_path_intent` y ejecutará la transición estándar a `STANDBY`.
  3. **Orden Autónoma Completa o Cambio de Tema:** SI la respuesta constituye por sí misma un comando completo con su propia acción/consulta (ej. *"qué hora es"*, *"apaga las luces"*, *"abre Chrome"*) o una oración/consulta independiente (cambio de tema con verbo u oración explicativa/interrogativa, ej. *"mejor explícame qué es Docker"*), ENTONCES EL SISTEMA limpiará `pending_fast_path_intent` y procesará la nueva frase tal cual sin anteponer el prefijo anterior.
  4. **Resolución Fast-Path del Objetivo (< 150 ms):** SI la respuesta es un objetivo breve pertinente (ej. *"Spotify"*, *"cine"* / *"modo cine"*, *"el monitor"*, *"las luces"*, *"todas"*, *"la computadora"* / *"computadora"*), EL SISTEMA combinará dicho objetivo con la intención pendiente (probando escena y aplicación cuando la intención pendiente sea `clarify_ambiguous_pon`, y mapeando `"apaga"` + `"la computadora"` / `"computadora"` / `"la pc"` al flujo seguro `prompt_shutdown` con `awaiting_shutdown_confirmation = True`), limpiará `pending_fast_path_intent` y ejecutará la acción localmente en `< 150 ms`.
  5. **Escalado Inteligente a `gemini-4-hydrogen-high`:** SI la respuesta es un objetivo breve que no resuelve en Fast-Path (ej. *"abre"* + *"Blender"*, *"pon el modo"* + *"fiesta"*, *"enciende"* + *"el ventilador"*), EL SISTEMA limpiará `pending_fast_path_intent`, reconstruirá la instrucción combinada (ej. *"abre Blender"*, *"pon el modo fiesta"*, *"enciende el ventilador"*) y la despachará a Deep Brain (`gemini-4-hydrogen-high`) con el flujo estándar de acuse en RAM.
- **RF-17 (Unwanted Behaviour):** EL SISTEMA garantizará **estrictamente 1 solo reintento mecánico** por interacción: mientras se procesa una respuesta estando `pending_fast_path_intent` activo, queda prohibido emitir una segunda re-pregunta `clarify_*` (cero bucles infinitos). Si el usuario repite otro prefijo truncado o una frase ambigua no resoluble, el sistema limpiará `pending_fast_path_intent` y delegará o cerrará el turno sin re-preguntar mecánicamente.
- **RF-18 (Event-driven):** CUANDO ocurra timeout de silencio en el micrófono (`10s`), error o fallo de reconocimiento STT (`on_timeout` / excepción de captura), transición a `STANDBY` o cancelación manual desde la UI (`✕` o `Escape`), EL SISTEMA limpiará inmediatamente `pending_fast_path_intent` sin volver a preguntar.

---

## 5. Requerimientos No Funcionales (RNF)

- **RNF-1 (Latencia de Clasificación y Resolución Local):**
  - La detección de comandos truncados en `fast_path_router.py` consumirá **< 5 milisegundos de tiempo de CPU**.
  - El tiempo total percibido desde el fin de la locución truncada hasta la reproducción vocal de la re-pregunta (o desde la respuesta corta hasta la ejecución y locución final / cancelación) será **< 150 milisegundos** (sujeto únicamente a la síntesis TTS local en red cuando aplique), con **0 llamadas** a Gemini o Groq.
- **RNF-2 (Watchdog y Estabilidad Cognitiva):**
  - La conmutación de `AntigravityDaemon` hacia `gemini-4-neon-high` estará acotada por un watchdog de **8.0 segundos**, asegurando que ninguna falla del CLI deje colgado el bucle asíncrono ni genere procesos `agy.exe` zombi.
- **RNF-3 (Zero-Bloatware — CPU, RAM y VRAM):**
  - Consumo en reposo (`STANDBY`): **0.00% CPU**.
  - Huella en tarjeta gráfica NVIDIA GeForce RTX 2060: **0 MB VRAM** dedicada.
  - Incremento neto de RAM por las reglas léxicas y la máquina de estados efímera: **< 1.0 MB** y **0 dependencias externas nuevas**.
- **RNF-4 (Tolerancia a Fallos Silenciosa):**
  - Cualquier timeout de conmutación de modelo, error de socket TCP 5577, fallo STT o excepción durante la resolución de `pending_fast_path_intent` se registrará en [logs/akai.log](../../logs/akai.log) sin mostrar ventanas modales ni alertas de Windows, retornando limpiamente al estado base (`LOW` / reposo).
- **RNF-5 (Identidad Vocal y Contrato JSON):**
  - Toda respuesta local conservará el contrato estricto de 4 campos (`voz`, `texto_orbe` $\le 60$ caracteres, `modulo_izquierdo`, `espera_respuesta`) y usará la cascada vocal oficial iniciada por `fr-FR-VivienneMultilingualNeural` (`xml:lang='es-ES'`).

---

## 6. Casos de Uso y Flujos de Interacción

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant Audio as AudioEngine
    participant Core as Core ("core.py")
    participant FP as FastPathRouter
    participant Brain as AntigravityDaemon ("agy.exe")

    Note over Core,FP: Flujo B1 — Truncado con resolución local (< 150 ms)
    Usuario->>Core: "abre el"
    Core->>FP: evaluate_and_execute("abre el")
    FP-->>Core: action="clarify_app", espera_respuesta=true
    Core->>Core: pending_fast_path_intent = "clarify_app"
    Core-->>Usuario: "¿Qué aplicación quieres que abra, Fabricio?"
    Core->>Audio: trigger_auto_mic() [preserva estado pendiente]
    Usuario->>Core: "Spotify"
    Core->>Core: Limpia pending_fast_path_intent y combina "abre Spotify"
    Core->>FP: evaluate_and_execute("abre Spotify")
    FP-->>Core: Lanza Spotify.exe + "De acuerdo, abriendo Spotify..."
    Core-->>Usuario: Ejecución + voz en < 150 ms (0 llamadas nube)

    Note over Core,Brain: Flujo B2 — Truncado con escalado contextual a Hydrogen High
    Usuario->>Core: "abre"
    Core->>FP: action="clarify_app"
    Core-->>Usuario: "¿Qué aplicación quieres que abra, Fabricio?"
    Usuario->>Core: "Blender"
    Core->>FP: "abre Blender" -> None (no indexado)
    Core->>Brain: send_instruction("abre Blender") [gemini-4-hydrogen-high, effort=high]
    Brain-->>Usuario: Respuesta contextual en Hydrogen High

    Note over Core,Brain: Flujo A — Razonamiento Avanzado Neon High (Watchdog 8s)
    Usuario->>Core: "Analiza a fondo esta arquitectura con razonamiento avanzado"
    Core->>Brain: switch_reasoning_mode("HIGH") -> gemini-4-neon-high (--effort high) [watchdog 8.0s]
    Brain-->>Core: current_reasoning_mode="HIGH" + respuesta profunda
    Core->>Brain: Retorno automático a LOW -> gemini-4-hydrogen-high (--effort high)
```

### 6.1. Flujo 1: Arranque Base y Conmutación a `gemini-4-neon-high` con Retorno Automático
1. Akai arranca `AntigravityDaemon` en Perfil Base: `--model gemini-4-hydrogen-high --effort high` y establece `current_reasoning_mode = "LOW"` (sin confundirlo por `effort="high"`).
2. El usuario solicita razonamiento avanzado en una consulta compleja.
3. `core.py` activa `.dock-deep-focus` y llama a `daemon.switch_reasoning_mode("HIGH")`.
4. El demonio reinicia `agy.exe --continue --model gemini-4-neon-high --effort high` dentro del watchdog de `8.0s` y fija `current_reasoning_mode = "HIGH"`.
5. Al terminar la respuesta (`espera_respuesta: false`), `core.py` revierte automáticamente al Perfil Base (`gemini-4-hydrogen-high`, `--effort high`, `current_reasoning_mode = "LOW"`).

### 6.2. Flujo 2: Prefijo Truncado de App (`"abre el"`) + Objetivo Válido (`"Spotify"`)
1. El usuario dice *"abre el"* (corte de voz/STT).
2. `FastPathRouter` detecta `clarify_app` en `< 5 ms` y retorna *"¿Qué aplicación quieres que abra, Fabricio?"* (`texto_orbe="¿Qué app abro?"`, `espera_respuesta=True`).
3. `core.py` guarda `pending_fast_path_intent` y dispara `trigger_auto_mic()` preservando el estado pendiente.
4. El usuario dice *"Spotify"*.
5. `core.py` limpia el estado pendiente, evalúa `"abre Spotify"` en Fast-Path, abre `Spotify.exe` y Vivienne confirma en `< 150 ms`.

### 6.3. Flujo 3: Prefijo Truncado de Apagar (`"apaga"`) + Equipo (`"la computadora"`)
1. El usuario dice *"apaga"*.
2. `FastPathRouter` detecta `clarify_power_off` y Vivienne pregunta *"¿Qué quieres que apague, Fabricio?"* (`espera_respuesta=True`).
3. El usuario responde *"la computadora"*.
4. `core.py` limpia `pending_fast_path_intent`, combina `"apaga la computadora"` y lo evalúa en Fast-Path.
5. Fast-Path retorna `action="prompt_shutdown"`, activando `awaiting_shutdown_confirmation = True` (*"¿Estás seguro de que deseas apagar la computadora?"*) para proteger al usuario con la doble confirmación obligatoria.

### 6.4. Flujo 4: Prefijo Truncado de Escena (`"pon el modo"`) + Escena Desconocida (`"fiesta"`)
1. El usuario dice *"pon el modo"*.
2. Vivienne pregunta *"¿Qué modo de luz quieres poner, Fabricio?"* (`espera_respuesta=True`).
3. El usuario responde *"fiesta"* (no existe en `lighting_scenes.json`).
4. `core.py` limpia `pending_fast_path_intent` y escala `"pon el modo fiesta"` al Deep Brain (`gemini-4-hydrogen-high`) con acuse en RAM, preservando todo el contexto.

### 6.5. Flujo 5: Prefijo Ambiguo (`"pon"`) con Resolución Mixta
1. El usuario dice *"pon"*.
2. Vivienne pregunta *"¿Qué modo o aplicación quieres que ponga, Fabricio?"* (`espera_respuesta=True`).
3. Si el usuario responde *"modo cine"*, activa la escena `modo_cine`; si responde *"Spotify"*, abre Spotify; si responde *"música lo-fi"*, escala `"pon música lo-fi"` a `gemini-4-hydrogen-high`.

### 6.6. Flujo 6: Cancelación Explícita (`"cancela"` / `"nada"` / `"olvídalo"`) y Cambio de Tema
1. Ante la re-pregunta *"¿Qué aplicación quieres que abra, Fabricio?"*, el usuario responde *"cancela"* o *"nada"*.
2. `core.py` intercepta la cancelación antes de colapsar el dock, limpia `pending_fast_path_intent` y Vivienne responde localmente *"De acuerdo, cancelado."* (`espera_respuesta=False`) sin llamar a Gemini.
3. Si en cambio el usuario responde *"mejor dime qué hora es"* o *"explícame qué es un socket"*, `core.py` limpia `pending_fast_path_intent` y procesa la nueva orden intacta sin anteponer `"abre"`.

---

## 7. Casos Límite y Contingencias

1. **Inversión de `current_reasoning_mode` por `--effort`:** Si algún flujo interno omitiera el parámetro de modo lógico o intentara leer `effort == "high"`, `AntigravityDaemon` debe derivar `"HIGH"` únicamente para `gemini-4-neon-high` y `"LOW"` para `gemini-4-hydrogen-high`, impidiendo que el perfil base sea confundido con Deep Reasoning.
2. **Timeout (> 8.0s) o Error al Conmutar a `gemini-4-neon-high`:** El watchdog aborta la conmutación, mata el subproceso colgado con `taskkill /F /T`, registra en `logs/akai.log` y restaura el Perfil Base (`gemini-4-hydrogen-high`, `LOW`) con `--continue` de forma silenciosa.
3. **Colisión entre `"cancela"` / `"cancelar"` y `is_standby_command()`:** Dado que `is_standby_command()` reconoce `"cancela"` y `"cancelar"` como comandos de reposo cuando no hay aclaración activa, `core.py` debe priorizar la rama de cancelación verbal de `pending_fast_path_intent` cuando este estado esté activo, evitando que el dock desaparezca sin emitir la confirmación cálida local; comandos explícitos de reposo (`"descansa"`, `"ciérrate"`, `"duérmete"`) sí mantienen paso a Standby limpiando el estado pendiente.
4. **Doble Comando Truncado Consecutivo (Prevención de Bucles Infinitos):** Si ante *"¿Qué aplicación quieres que abra, Fabricio?"* el usuario responde nuevamente *"abre"* o *"pon"*, la guardia de **1 solo reintento mecánico** impide lanzar otra re-pregunta `clarify_*`, limpiando `pending_fast_path_intent` y resolviendo o cerrando el turno sin bucle.
5. **Artículos Sueltos y Cortesías en Fuzzy Matching de Apps:** Frases como *"abre el"*, *"abre la"*, *"abre por favor"* o *"akai abre mi"* nunca deben comparar `"el"`, `"la"`, `"mi"` o `"por favor"` contra los accesos directos del Menú Inicio en `difflib`, garantizando que entren en `clarify_app`.
6. **Respuesta de Objetivo que Parece Nombre de App Durante Otro Tipo de Aclaración:** Si `pending_fast_path_intent` es `clarify_power_off` (*"¿Qué quieres que apague?"*) o `clarify_scene` (*"¿Qué modo de luz quieres poner?"*) y el usuario responde con una palabra que casualmente existe en `HOMOPHONES_DICT` (ej. *"notas"* o *"código"*), el sistema **no** debe lanzar esa aplicación por error; la combinación debe evaluarse dentro del dominio de la intención pendiente (`apaga ...` / `pon el modo ...`), escalando a `gemini-4-hydrogen-high` si no corresponde a luces, apagado ni escenas.
7. **Preservación de Estado ante `trigger_auto_mic()` vs. Limpieza en Silencio/Error/UI:** La invocación interna de `trigger_auto_mic()` tras `espera_respuesta: true` no debe borrar `pending_fast_path_intent`, mientras que el timeout de `10s`, errores de captura/STT, comandos de Standby o los botones `✕` / `Escape` deben limpiarlo al instante.
8. **Falsos Positivos en Frases Conversacionales Largas:** Oraciones como *"Oye Akai, explícame por qué no abre mi proyecto en VS Code"* o *"¿cómo se apaga una máquina virtual?"* nunca deben coincidir con reglas de truncamiento y deben fluir hacia `gemini-4-hydrogen-high`.

---

## 8. Fuera de Alcance

- **Modificación del Contrato Estricto de 4 Campos JSON:** Se mantiene intacto `{voz, texto_orbe, modulo_izquierdo, espera_respuesta}`.
- **Cambios en la Cascada Vocal o en `lighting_scenes.json`:** No se alteran las voces oficiales ni los presets físicos de domótica existentes.
- **Diálogos Multi-Turno de Aclaración Encadenados:** No se soportarán más de 1 turno de aclaración mecánica local (ej. re-preguntar dos veces seguidas si el usuario sigue siendo ambiguo).
- **Otros Ítems del Roadmap (Niveles 2+):** Auto-bootstrap por Blueprints, panel de configuración con engranaje (`⚙`), slider de volumen, botón Replay, renderizado KaTeX/tablas GFM y Gemini Live permanecen fuera de esta especificación.
- **Modificación de Patrones de Elevación Cognitiva (`REASONING_PATTERNS`):** No se añaden nuevos disparadores verbales para `"neon"` en `core.py` (confirmado en Fase 3).

---

## 9. Criterios de Finalización y Trazabilidad (QA)

La Spec 019 se considerará lista para cierre (marcando simultáneamente `[x]` en `HF-015` y `HF-016` dentro de [docs/roadmap.md](../../docs/roadmap.md)) cuando se verifiquen los siguientes criterios de aceptación:

| ID | Bloque | Condición de Prueba | Comportamiento Esperado | RF / RNF |
|---|---|---|---|---|
| **CA-01** | Bloque A | Arranque en frío de `AntigravityDaemon` | Arranca `agy.exe` con `--model gemini-4-hydrogen-high --effort high` y `current_reasoning_mode == "LOW"` | RF-1..RF-4 |
| **CA-02** | Bloque A | Solicitar razonamiento avanzado (*"analiza a fondo..."*) | Conmuta con `--continue` a `--model gemini-4-neon-high --effort high` y `current_reasoning_mode == "HIGH"` | RF-1..RF-4 |
| **CA-03** | Bloque A | Finalizar consulta `HIGH` (`espera_respuesta: false`) o cancelar (`✕` / Standby / timeout / `"no"`) | Revierte automáticamente a `gemini-4-hydrogen-high` (`--effort high`, `LOW`) sin errores | RF-2, RF-7 |
| **CA-04** | Bloque A | Simular retraso `> 8.0s` o fallo al conmutar a `HIGH` | Watchdog de `8.0s` aborta, registra en `logs/akai.log` y recupera silenciosamente a `gemini-4-hydrogen-high` (`LOW`) | RF-5, RF-6, RNF-2, RNF-4 |
| **CA-05** | Bloque A | Verificar `abort_in_flight()`, `CancelledError` en `send_instruction()` y `src/akai_brain/AGENTS.md` | Purga subproceso y reinicia con constantes nuevas; `AGENTS.md` actualizado a `gemini-4-neon-high` (`--effort high`), 0 referencias a `gemini-3.8-flash-*` | RF-2, RF-4 |
| **CA-06** | Bloque B | Dictar truncados de Apps (*"abre"*, *"abre el"*, *"inicia por favor"*, *"akai lanza"*) | Responde localmente en `< 150 ms` con *"¿Qué aplicación quieres que abra, Fabricio?"* (`espera_respuesta: true`) | RF-8..RF-12 |
| **CA-07** | Bloque B | Dictar truncados de Escenas (*"pon el modo"*, *"activa modo"*, *"cambia las luces a"*) | Responde localmente en `< 150 ms` con *"¿Qué modo de luz quieres poner, Fabricio?"* (`espera_respuesta: true`) | RF-8..RF-11 |
| **CA-08** | Bloque B | Dictar truncados de Energía (*"enciende"*, *"prende el"*, *"enciende la luz del"*, *"apaga"*, *"apaga la"*, *"apaga la luz de"*) | Pregunta *"¿Qué luz quieres que encienda, Fabricio?"* / *"¿Qué quieres que apague, Fabricio?"* (`espera_respuesta: true`), preservando *"enciende la luz"* y *"apaga la luz"* como órdenes colectivas completas | RF-8..RF-11 |
| **CA-09** | Bloque B | Dictar prefijo ambiguo (*"pon"*, *"poner"*, *"ponme"*, *"pon el"*) | Pregunta *"¿Qué modo o aplicación quieres que ponga, Fabricio?"* (`espera_respuesta: true`) | RF-8..RF-11 |
| **CA-10** | Bloque B | Responder objetivo Fast-Path (*"Spotify"*, *"cine"*, *"el monitor"*, *"todas"*) tras aclaración | Ejecuta la acción en `< 150 ms` sin llamar a Gemini y limpia `pending_fast_path_intent` | RF-14..RF-16, RNF-1 |
| **CA-11** | Bloque B | Responder *"la computadora"* tras *"apaga"* | Limpia `pending_fast_path_intent` y dispara flujo seguro `prompt_shutdown` (`awaiting_shutdown_confirmation = True`) | RF-16 |
| **CA-12** | Bloque B | Responder objetivo no indexado (*"Blender"* tras *"abre"*; *"fiesta"* tras *"pon el modo"*) | Limpia `pending_fast_path_intent` y envía frase reconstruida (*"abre Blender"*, *"pon el modo fiesta"*) a `gemini-4-hydrogen-high` | RF-16 |
| **CA-13** | Bloque B | Responder cancelación (*"nada"*, *"cancela"*, *"olvídalo"*, *"no importa"*, *"déjalo"*, *"no"*) | Limpia estado pendiente y responde cálidamente en local (`espera_respuesta: false`) sin colapsar por `"cancela"` | RF-16 |
| **CA-14** | Bloque B | Responder cambio de tema (*"¿qué hora es?"*, *"apaga las luces"*, *"explícame qué es Docker"*) | Limpia estado pendiente y ejecuta la nueva orden sin anteponer el prefijo anterior | RF-16 |
| **CA-15** | Bloque B | Repetir orden truncada durante aclaración (*"abre"* -> *"abre"*) | No re-pregunta mecánicamente por segunda vez (estricto 1 reintento, 0 bucles) | RF-17 |
| **CA-16** | Bloque B | Silencio `10s`, error STT, *"descansa"*, o clic en `✕` / `Escape` durante aclaración | Limpia `pending_fast_path_intent` de inmediato sin re-preguntar | RF-16, RF-18 |
| **CA-17** | Bloque B | Probar comandos completos y frases largas con *"abre"*, *"pon"*, *"enciende"*, *"apaga"* | Cero falsos positivos de truncamiento; los comandos completos van por Fast-Path normal y las charlas a Gemini | RF-11, RF-13 |
| **CA-18** | General | Auditar CPU en reposo, VRAM en RTX 2060, procesos zombi y `logs/akai.log` | `0.00%` CPU en reposo, `0 MB` VRAM, `0` procesos zombi y `logs/akai.log` sin errores no manejados | RNF-3, RNF-4 |
