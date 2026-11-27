# Planilla de Testing Exhaustiva (QA Checklist) — Spec 014: Modo de Razonamiento Extendido (Extended Reasoning) y Conmutación Cognitiva Dinámica

Esta planilla constituye la guía de certificación técnica oficial para el subagente de calidad (`sdd-qa`) y el desarrollador. Todas las pruebas deben ejecutarse sobre el entorno real de Windows (AzDesktop: Ryzen 5 5500, RTX 2060, 3 monitores) utilizando Git Bash y la interfaz gráfica real en PyWebView sin mocks ciegos. Cada ítem debe auditarse iterativamente y marcarse con `[x]` únicamente cuando satisfaga al 100% el criterio de aprobación.

---

## Bloque 1: Detección Híbrida de Intención y Pre-filtro Léxico (<2 ms)

- [x] **TC-01: Detección Síncrona de Frases Gatillo Estándar de Razonamiento Extendido**
  - **Requisito Asociado:** RF-1, RF-2, RNF-3
  - **Procedimiento:** Ejecutar `detect_reasoning_intent(texto)` contra el repertorio canónico de comandos:
    1. *"utiliza razonamiento avanzado para comparar FastAPI y Flask"*
    2. *"activa el razonamiento extendido y analiza el script"*
    3. *"analiza a fondo con razonamiento avanzado este error"*
    4. *"usa tu mayor nivel de inteligencia para resolver el algoritmo"*
    5. *"piensa esto muy bien antes de contestar"*
    6. *"razona esto a fondo"*
    7. *"modo razonamiento"*
  - **Resultado Esperado:** Todas las frases retornan `True` de forma unívoca y determinista.
  - **Criterio de Aceptación:** Pasa si las 7 frases activan el flag de razonamiento sin falsos negativos.

- [x] **TC-02: Normalización Léxica y Robustez ante Variaciones Tipográficas**
  - **Requisito Asociado:** RF-1, RF-2
  - **Procedimiento:** Evaluar frases con mayúsculas, tildes omitidas o combinadas, signos de exclamación o muletillas:
    1. *"¡AKAI, USA RAZONAMIENTO AVANZADO!"*
    2. *"por favor razona esto a fondo"*
    3. *"analiza a fondo porfa"*
    4. *"usa tu maximo nivel de razonamiento"* (sin tilde)
    5. *"piensa esto a fondo, gracias"*
  - **Resultado Esperado:** La normalización Unicode NFKD y depuración léxica reconoce la intención con 100% de precisión.
  - **Criterio de Aceptación:** Pasa si las variantes son detectadas como positivas sin importar tildes ni mayúsculas.

- [x] **TC-03: Inmunidad frente a Falsos Positivos en Lenguaje Casual o Coloquial**
  - **Requisito Asociado:** RF-1, RF-2
  - **Procedimiento:** Evaluar frases que contengan fragmentos de palabras o términos afines en contextos no analíticos:
    1. *"tengo una duda sobre un razonamiento que leí en un libro"*
    2. *"abrir el bloc de notas para anotar mis pensamientos"*
    3. *"el nivel de volumen está muy alto"*
    4. *"estaba pensando en salir a almorzar"*
    5. *"cuál es el significado de razonar"*
  - **Resultado Esperado:** Todas las frases retornan `False`. No se gatilla la conmutación a High.
  - **Criterio de Aceptación:** Pasa si ninguna de las frases casuales activa el modo de razonamiento extendido.

- [x] **TC-04: Medición de Latencia del Pre-filtro Léxico (<2 ms)**
  - **Requisito Asociado:** RF-2, RNF-3
  - **Procedimiento:** Ejecutar un benchmark de 1,000 iteraciones en Python midiendo el tiempo de ejecución con `time.perf_counter()`.
  - **Resultado Esperado:** El tiempo promedio de evaluación por frase se sitúa entre 0.05 ms y 0.35 ms, con un percentil 99 (p99) estrictamente menor a 2.0 milisegundos.
  - **Criterio de Aceptación:** Pasa si el tiempo p99 es < 2.0 ms y no realiza operaciones de red ni I/O bloqueante.

---

## Bloque 2: Vía Rápida Track A (Instant Ack Especializado y Amortiguamiento)

- [x] **TC-05: Emisión y Síntesis de Acuse de Amortiguamiento de Razonamiento (<800 ms TTFT)**
  - **Requisito Asociado:** RF-3, RF-4, RNF-2
  - **Procedimiento:** Enviar un comando de razonamiento avanzado y medir el tiempo desde la recepción del texto hasta el inicio de la síntesis de audio del acuse en Track A vía Groq API.
  - **Resultado Esperado:** Groq confirma la intención e inicia el streaming del acuse específico en menos de 500 ms; Edge-TTS sintetiza la locución en Base64 en memoria y comienza su reproducción en la UI en menos de 800 ms.
  - **Criterio de Aceptación:** Pasa si el usuario escucha una frase de confirmación inmediata orientada al pensamiento profundo (ej: *"Activando razonamiento avanzado, dame unos segundos para pensarlo a fondo y te respondo en breve"*) en <800 ms.

- [x] **TC-06: Longitud y Terminación Acotada del Acuse Rápido (≤16 palabras, ≤85 chars)**
  - **Requisito Asociado:** RF-4
  - **Procedimiento:** Ejecutar 10 solicitudes de razonamiento avanzado consecutivas y registrar el texto de los 10 acuses generados por Track A.
  - **Resultado Esperado:** Todos los acuses contienen entre 8 y 16 palabras y no superan los 85 caracteres brutos. Terminan de forma concisa (*"y te respondo en breve"*, *"y ya te digo"*). Ninguno intenta resolver o desglosar la respuesta por adelantado.
  - **Criterio de Aceptación:** Pasa si el 100% de las muestras cumple la restricción de longitud y estilo.

- [x] **TC-07: Resiliencia y Fallback Silencioso ante Timeout o Caída de Groq API**
  - **Requisito Asociado:** RF-4, RF-18, RNF-5
  - **Procedimiento:** Simular un corte de conexión a Groq (o forzar `api_key = None` / timeout de 2.5s) y formular una consulta de razonamiento avanzado.
  - **Resultado Esperado:** Track A recurre a la frase pre-calibrada en memoria (*"Activando razonamiento avanzado, lo analizo a fondo y te respondo en breve."*), sintetizándola en Edge-TTS sin demoras y registrando una advertencia limpia en [logs/akai.log](../../logs/akai.log), sin generar alertas en pantalla.
  - **Criterio de Aceptación:** Pasa si la locución de acuse se reproduce con normalidad a pesar de la indisponibilidad de Groq.

---

## Bloque 3: Conmutación Concurrente en AntigravityDaemon y Latencia Oculta (0 ms)

- [x] **TC-08: Reinicio en Caliente con Banderas Correctas (`--continue`, `--model`, `--effort`)**
  - **Requisito Asociado:** RF-5, RF-6
  - **Procedimiento:** Observar en Process Explorer o mediante inspección de línea de comandos en Windows el subproceso lanzado por [AntigravityDaemon](../../src/backend/antigravity_daemon.py) al solicitar razonamiento avanzado.
  - **Resultado Esperado:** El proceso previo finaliza limpiamente. El nuevo proceso se instancia con la línea de comandos exacta:
    `agy.exe --continue --model gemini-3.8-flash-high --effort high --input-format stream-json --output-format stream-json --dangerously-skip-permissions`.
    En ningún momento se envían comandos interactivos (`/model`, `/effort`) por el pipe `stdin`.
  - **Criterio de Aceptación:** Pasa si la línea de comandos coincide exactamente y no se genera el error *"takes no arguments"*.

- [x] **TC-09: Verificación de Latencia Percibida Cero (0 ms Masked Latency)**
  - **Requisito Asociado:** RF-7, RNF-2
  - **Procedimiento:** Registrar mediante marcas de tiempo en log la duración del reinicio de `agy.exe` frente a la duración de la locución del Instant Ack.
  - **Resultado Esperado:** El reinicio en caliente toma ~750 ms - 900 ms. La locución del acuse toma entre 2,400 ms y 3,200 ms. El nuevo subproceso en High queda listo antes de que el acuse concluya.
  - **Criterio de Aceptación:** Pasa si el usuario percibe continuidad absoluta y la respuesta profunda comienza a emitirse inmediatamente después del acuse sin silencios muertos.

- [x] **TC-10: Preservación de Contexto de Sesión y LTM mediante `--continue`**
  - **Requisito Asociado:** RF-6, RF-8
  - **Procedimiento:** En modo base Low, decirle a Akai: *"Recuerda que mi proyecto activo se llama Proyecto Azur"*. Luego ordenar: *"Con razonamiento avanzado, ¿qué nombre tiene mi proyecto activo y qué sugerencias de arquitectura me das?"*.
  - **Resultado Esperado:** Gracias a la bandera `--continue`, el nuevo proceso en High conserva intacta la memoria de la sesión y responde refiriéndose al *"Proyecto Azur"*, aplicando pensamiento profundo para las sugerencias.
  - **Criterio de Aceptación:** Pasa si el modelo en High recuerda el contexto inmediato establecido en el turno previo bajo Low.

- [x] **TC-11: Idempotencia ante Invocaciones Repetidas ("Spam" de Razonamiento)**
  - **Requisito Asociado:** RF-6, RF-18
  - **Procedimiento:** Estando Akai ya operando en modo High, formular una segunda orden consecutiva diciendo: *"Utiliza razonamiento avanzado para profundizar en el punto 2"*.
  - **Resultado Esperado:** El sistema detecta que `current_reasoning_mode == "HIGH"`, omite el reinicio del demonio y despacha directamente la consulta al proceso ya activo.
  - **Criterio de Aceptación:** Pasa si el PID de `agy.exe` se mantiene idéntico y la respuesta se produce sin latencia de reinicio.

- [x] **TC-12: Watchdog de Seguridad (5.0s) y Fallback Automático ante Cuelgue de `agy.exe`**
  - **Requisito Asociado:** RF-18, RNF-5
  - **Procedimiento:** Simular un bloqueo en el arranque del subproceso (o forzar un sleep artificial >5.0s en el launcher de prueba).
  - **Resultado Esperado:** El watchdog de 5.0 segundos se dispara; se cancela la conmutación a High, se restablece el proceso en modo base Low (`gemini-3.8-flash-low`, `effort=low`), se registra el suceso en [logs/akai.log](../../logs/akai.log) y Akai entrega la respuesta sin colapsar la UI ni mostrar cuadros de error del sistema operativo.
  - **Criterio de Aceptación:** Pasa si el sistema se auto-recupera silenciosamente sirviendo la respuesta con el modelo base.

---

## Bloque 4: Flujo Conversacional, Confirmación Multi-paso y Sesgo a Base (Bias hacia Low)

- [x] **TC-13: Retorno Automático a Low en Tareas de Paso Único (`espera_respuesta: false`)**
  - **Requisito Asociado:** RF-9, HU-4, RNF-4
  - **Procedimiento:** Solicitar una consulta conceptual puntual: *"Oye Akai, con razonamiento avanzado explícame la diferencia entre concurrencia y paralelismo"*.
  - **Resultado Esperado:** Akai emite la respuesta exhaustiva en High con `espera_respuesta: false`. Al concluir la reproducción de audio (`on_tts_finished("final")`), el sistema revierte automáticamente el demonio a Low (`gemini-3.8-flash-low` con `--effort low`), retira la clase `.dock-deep-focus` y pasa a `STANDBY`.
  - **Criterio de Aceptación:** Pasa si tras terminar de hablar el demonio vuelve a Low y la siguiente orden ordinaria (ej: *"qué hora es"*) se procesa en modo Low instantáneamente.

- [x] **TC-14: Inclusión Orgánica de Pregunta de Confirmación en Tareas Multi-paso (`espera_respuesta: true`)**
  - **Requisito Asociado:** RF-10, HU-5
  - **Procedimiento:** Solicitar una tarea compleja interactiva: *"Oye Akai, con razonamiento avanzado vamos a diseñar una refactorización para la base de datos paso a paso"*.
  - **Resultado Esperado:** Akai expone el paso 1, marca `espera_respuesta: true` e incluye orgánicamente al final de su mensaje de voz: *"¿Deseas que continúe el siguiente paso con razonamiento avanzado?"* (o fórmula equivalente).
  - **Criterio de Aceptación:** Pasa si la locución vocal culmina con la pregunta explícita de confirmación cognitiva.

- [x] **TC-15: Confirmación Afirmativa Simple ("Sí", "Continúa") Manteniendo High**
  - **Requisito Asociado:** RF-11, HU-5
  - **Procedimiento:** Continuando el caso TC-14, cuando Akai abra el micrófono (`LISTENING`), responder: *"Sí, continúa"* (o *"dale"* / *"adelante"*).
  - **Resultado Esperado:** El sistema valida la afirmación con `is_affirmative_confirmation()`, mantiene `current_reasoning_mode = "HIGH"` y procesa el siguiente turno en el modelo High.
  - **Criterio de Aceptación:** Pasa si el demonio se mantiene en `gemini-3.8-flash-high` para la siguiente fase sin revertir a Low.

- [x] **TC-16: Confirmación Afirmativa con Orden Compuesta en un Solo Turno**
  - **Requisito Asociado:** RF-11
  - **Procedimiento:** Ante la pregunta de confirmación, responder: *"Sí, ahora analiza la estructura de las tablas de usuarios y pedidos"*.
  - **Resultado Esperado:** El sistema detecta la afirmación y extrae la orden secundaria, despachándola de inmediato en modo High dentro de esa misma interacción sin requerir un turno extra de confirmación.
  - **Criterio de Aceptación:** Pasa si la orden de las tablas se procesa directamente en High con una sola interacción del usuario.

- [x] **TC-17: Desistimiento Explícito ("No", "Déjalo ahí") con Reversión Inmediata a Low**
  - **Requisito Asociado:** RF-12, HU-6
  - **Procedimiento:** Ante la pregunta de confirmación, responder: *"No, déjalo ahí por ahora"*.
  - **Resultado Esperado:** El sistema detecta la no-afirmación, revierte de inmediato el demonio a `gemini-3.8-flash-low`, retira `.dock-deep-focus` retornando al vidrio ahumado y Akai confirma brevemente en modo Low o pasa a reposo.
  - **Criterio de Aceptación:** Pasa si el modo High se desactiva inmediatamente tras la respuesta negativa.

- [x] **TC-18: Orden Alternativa no Afirmativa con Despacho Inmediato en Modo Base**
  - **Requisito Asociado:** RF-12
  - **Procedimiento:** Ante la pregunta de confirmación, responder con una orden común no relacionada: *"Abre la calculadora"*.
  - **Resultado Esperado:** El sistema detecta que no es una afirmación de continuidad, revierte el demonio a Low y despacha la orden de abrir la calculadora a través de la skill `akai-os-control` en modo base.
  - **Criterio de Aceptación:** Pasa si la calculadora se abre en Windows y el modo High queda completamente desactivado.

- [x] **TC-19: Reversión Inmediata ante Timeout de Silencio (10 Segundos)**
  - **Requisito Asociado:** RF-10, RF-12, HU-6
  - **Procedimiento:** Tras la pregunta de confirmación, permanecer en absoluto silencio durante 10 segundos mientras el micrófono está en `LISTENING`.
  - **Resultado Esperado:** Al cumplirse el timeout de 10s, `on_timeout()` se dispara; el sistema descarta el modo High, revierte el demonio a Low, retira `.dock-deep-focus` y pasa a estado de espera o reposo.
  - **Criterio de Aceptación:** Pasa si transcurridos los 10 segundos el sistema regresa al modo base Low sin intervención manual.

- [x] **TC-20: Reversión Inmediata ante Comando de Reposo Verbal ("Ciérrate", "Descansa") o Clic en `✕`**
  - **Requisito Asociado:** RF-12, RF-19, HU-8
  - **Procedimiento:** Mientras Akai está pensando o hablando en modo High, pronunciar *"Akai, ciérrate"* o hacer clic en el botón `✕` (`request_standby()`).
  - **Resultado Esperado:** La inferencia en curso se cancela inmediatamente (`global_interaction_id += 1`), la locución de audio se corta, el micrófono se aborta en 0.032 ms, el demonio revierte a Low en segundo plano y el Dock se contrae a la barra de tareas en <50 ms.
  - **Criterio de Aceptación:** Pasa si Akai queda en reposo total y el demonio queda fijado en Low para la siguiente sesión.

- [x] **TC-21: Manejo Defensivo de Respuestas Ambiguas o Ruido (Sesgo Estricto a Low)**
  - **Requisito Asociado:** RF-12
  - **Procedimiento:** Ante la pregunta de confirmación, pronunciar una frase ambigua o carraspear: *"tal vez"*, *"no sé qué decir"*, *"ehhh bueno"*.
  - **Resultado Esperado:** Por política de Sesgo a Base, cualquier respuesta no catalogada fehacientemente como afirmativa se interpreta como no afirmativa; el sistema revierte inmediatamente a Low.
  - **Criterio de Aceptación:** Pasa si el sistema no permanece en High ante frases ambiguas.

- [x] **TC-22: Omisión Defensiva de la Pregunta por parte del LLM**
  - **Requisito Asociado:** RF-10 (Caso Límite 3)
  - **Procedimiento:** Simular un escenario estocástico donde el LLM en High emite `espera_respuesta: true` pero olvida la pregunta de confirmación al final de su locución.
  - **Resultado Esperado:** El backend detecta la ausencia del patrón de confirmación y desactiva defensivamente el modo High en el turno subsiguiente salvo que el usuario vuelva a solicitar High de forma explícita.
  - **Criterio de Aceptación:** Pasa si se previene la permanencia indefinida en High ante fallos de seguimiento de directivas por parte del LLM.

---

## Bloque 5: Identidad Visual Carmesí y Modo Deep Focus (PyWebView / Three.js / Tray)

- [x] **TC-23: Activación Sincronizada de `.dock-deep-focus` en Negro Opaco Absoluto y Rojo Láser**
  - **Requisito Asociado:** RF-13, RF-14, HU-7
  - **Procedimiento:** Solicitar razonamiento avanzado e inspeccionar visualmente el contenedor del Dock.
  - **Resultado Esperado:** El Dock abandona la translucidez `.smoked-glass` y adopta la clase `.dock-deep-focus`:
    - Fondo negro opaco profundo (`#000000` / `#050505`).
    - Borde perimetral carmesí láser nítido (`rgba(255, 30, 30, 0.65)`).
    - Sombra de resplandor profundo (`0 0 24px rgba(220, 15, 15, 0.28)`).
    - Cero presencia de colores ajenos (morados, violetas o azules).
  - **Criterio de Aceptación:** Pasa si el contenedor del Dock luce el aspecto de alta concentración en negro obsidiana y rojo carmesí puro.

- [x] **TC-24: Sincronización Visual con Previsualizador Izquierdo (`#preview-module`) y Ventana Grande**
  - **Requisito Asociado:** RF-14
  - **Procedimiento:** Con el modo High activo, desplegar una respuesta con tarjetas en el módulo izquierdo y luego expandir a la Ventana Grande (`expanded_window`).
  - **Resultado Esperado:** Tanto el panel de tarjetas `#preview-module` como `#expanded-window` adoptan de forma sincronizada el fondo negro opaco y el borde carmesí láser sin desfases visuales ni inconsistencias de estilo.
  - **Criterio de Aceptación:** Pasa si todos los módulos visibles comparten simultáneamente la estética `.dock-deep-focus`.

- [x] **TC-25: Transformación del Visualizador 3D Three.js a Rojo Neón Láser y Concentrated Bloom**
  - **Requisito Asociado:** RF-14
  - **Procedimiento:** Inspeccionar el orbe 3D durante el modo High en reposo de habla y durante la locución.
  - **Resultado Esperado:** La esfera icosaédrica adopta los gradientes `colorTop = #FF2020` y `colorBottom = #DD0F0E`, y el pase de `UnrealBloomPass` produce un brillo nítido y concentrado (`targetBloom = 0.92`) sin quemar la escena ni blanquear la malla.
  - **Criterio de Aceptación:** Pasa si la esfera 3D brilla en rojo neón láser saturado respetando la transparencia del canvas.

- [x] **TC-26: Renderizado y Truncamiento de Etiqueta en Orbe (`[Razonamiento Avanzado]`)**
  - **Requisito Asociado:** RF-14, RF-16
  - **Procedimiento:** Verificar el texto mostrado en el módulo de estado del orbe durante el acuse y la inferencia profunda.
  - **Resultado Esperado:** El texto renderiza `[Razonamiento Avanzado]`, con truncamiento defensivo a ≤ 60 caracteres y elipsis si correspondiese.
  - **Criterio de Aceptación:** Pasa si la etiqueta aparece limpia, centrada y sin desbordes de texto.

- [x] **TC-27: Transición CSS Suave (400ms Fade) al Revertir a Vidrio Ahumado (`.smoked-glass`)**
  - **Requisito Asociado:** RF-15
  - **Procedimiento:** Finalizar una consulta de un solo paso en High y observar la transición del Dock al silenciarse la voz.
  - **Resultado Esperado:** La clase `.dock-deep-focus` se retira aplicando una transición fluida de 400ms (`cubic-bezier(0.16, 1, 0.3, 1)`), desvaneciendo suavemente el negro opaco hacia el vidrio ahumado translúcido original sin saltos bruscos (*pop-in*).
  - **Criterio de Aceptación:** Pasa si la reversión visual se percibe continua y agradable a la vista.

- [x] **TC-28: Proyección en Modo Mini-Visualizador Low-Poly (88×88 px)**
  - **Requisito Asociado:** RF-16
  - **Procedimiento:** Minimizar Akai al Mini-Visualizador con el botón `—` y solicitar razonamiento avanzado por voz.
  - **Resultado Esperado:** La malla geodésica low-poly (detail 3) pulsa con los tonos rojo neón láser saturados (`#FF2020`) y el borde del mini widget adquiere el acento carmesí reforzado.
  - **Criterio de Aceptación:** Pasa si el Mini-Visualizador refleja con claridad el estado de alta concentración cognitiva.

- [x] **TC-29: Actualización Dinámica del Tooltip en System Tray**
  - **Requisito Asociado:** RF-17
  - **Procedimiento:** Pasar el cursor sobre el icono de Akai en los iconos ocultos de Windows mientras se encuentra en modo razonamiento avanzado.
  - **Resultado Esperado:** El tooltip (`icon.title`) muestra el texto exacto:
    *"Akai — Razonamiento Avanzado (Pensando a fondo)"*.
    Al volver al modo base, el tooltip se restaura a *"Akai OS Assistant — En reposo"* o *"Akai — Escuchando"*.
  - **Criterio de Aceptación:** Pasa si el tooltip de la bandeja del sistema refleja con precisión el estado cognitivo activo.

---

## Bloque 6: Métricas No Funcionales, Estabilidad y Zero-Bloatware

- [x] **TC-30: Cero Impacto en Reposo (~0.00% CPU y 0 MB VRAM Dedicada)**
  - **Requisito Asociado:** RNF-1
  - **Procedimiento:** Tras haber ejecutado consultas en High y permitir que Akai vuelva a reposo (`STANDBY`), monitorear durante 60 segundos con el Administrador de Tareas y el panel de control de NVIDIA.
  - **Resultado Esperado:** El uso de CPU se mantiene en **~0.00%** (picos <0.5% en VAD pasivo), la VRAM dedicada en la NVIDIA RTX 2060 es estrictamente **0 MB** y el bucle WebGL suspende su renderizado (**0 FPS**).
  - **Criterio de Aceptación:** Pasa si el asistente no consume recursos de GPU ni CPU en reposo tras haber usado razonamiento avanzado.

- [x] **TC-31: Huella de Memoria RAM durante la Conmutación (< 8 MB de Incremento)**
  - **Requisito Asociado:** RNF-1
  - **Procedimiento:** Medir la memoria privada del proceso `pythonw.exe` antes, durante y después del reinicio en caliente con `--continue`.
  - **Resultado Esperado:** La fluctuación de RAM no supera los 8 MB adicionales sobre la línea base. No hay fugas de descriptores de proceso ni handles en Windows.
  - **Criterio de Aceptación:** Pasa si la huella de memoria permanece controlada y estable.

- [x] **TC-32: Auditoría de Procesos Zombi y Trazas Limpias en `logs/akai.log`**
  - **Requisito Asociado:** RF-18, RNF-5
  - **Procedimiento:** Ejecutar 5 conmutaciones sucesivas (Low -> High -> Low). Abrir PowerShell y ejecutar `Get-Process agy*`. Inspeccionar [logs/akai.log](../../logs/akai.log).
  - **Resultado Esperado:** En todo momento existe estrictamente **un único subproceso activo** de `agy.exe`. Los procesos previos son terminados en cascada con `taskkill /F /T`. El archivo de log registra limpiamente los cambios de modo sin trazas de error no controladas ni ventanas del SO.
  - **Criterio de Aceptación:** Pasa si se constata 0 procesos zombi en Windows y un log inmaculado.
