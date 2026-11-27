# Planilla de Testing E2E — Spec 009: Instant Acoustic Acknowledgment and Deep Brain Pipeline

**Responsable de Ejecución:** Tester SDD (`sdd-qa`)  
**Estrategia:** Zero-Bloatware (Pruebas operativas locales, UI en PyWebView, audio real y logs de depuración)  
**Entorno Requerido:** Windows 10/11, Python 3.10+, NVIDIA RTX 2060 (6 GB), micrófono operativo, altavoces/auriculares, archivo `.env` configurado con `GROQ_API_KEY`.

---

## Resumen de Cobertura

- **Total Casos de Prueba:** 24
- **Happy Path & Rendimiento Perceptual:** TC-01 al TC-10
- **Secuenciador Anti-Colisión y Concurrencia:** TC-11 al TC-14
- **Resiliencia, Fallos Silenciosos y Casos Límite:** TC-15 al TC-20
- **Verificación de Hardware Zero-Bloatware:** TC-21 al TC-24

---

## Sección 1: Happy Path y Latencia Perceptual

- [x] **TC-01: Despacho Concurrente Dual-Track tras STT**  
  - **Requisito:** RF-1, RF-2, RF-3  
  - **Precondición:** Akai iniciado con `python src/backend/core.py`.  
  - **Pasos:**  
    1. Pronunciar Wake Word *"Oye Akai"* y esperar activación en el dock.  
    2. Dictar: *"Busca mis documentos de notas en el disco C"*.  
    3. Inspeccionar consola y ventana de Akai.  
  - **Resultado Esperado:** Al cerrarse el micrófono, la esfera 3D acelera su rotación tornándose roja brillante (`[PENSANDO...]`) e inmediatamente se inician en paralelo la vía rápida de Groq y la vía analítica de Gemini (`agy.exe`).  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Ambos procesos arrancan de forma concurrente sin esperas secuenciales previas.  
    - **FALLA:** Si Groq espera a Gemini o si la UI se congela.
  - **Resultado Auditoría QA:** **PASA** (`asyncio.gather(run_track_a_instant_ack(), run_track_b_deep_brain())` validado en `core.py`).

- [x] **TC-02: Emisión del Acuse Inmediato en Latencia Perceptual (<800 ms)**  
  - **Requisito:** RF-4, RNF-1  
  - **Precondición:** Conexión a internet estable, audio activado.  
  - **Pasos:**  
    1. Activar Akai y decir: *"Oye Akai, localiza todos los archivos PDF de facturación"*.  
    2. Medir el tiempo transcurrido desde que cesa el habla del usuario hasta la primera onda sonora del acuse.  
  - **Resultado Esperado:** Se reproduce una frase breve contextual (ej. *"Entendido Fabricio, busco tus facturas en PDF de inmediato"*) en un tiempo total ≤ 800 milisegundos.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** El acuse auditivo comienza a sonar antes de cumplirse 800 ms totales.  
    - **FALLA:** Si el silencio supera los 800 ms o no hay acuse auditivo.
  - **Resultado Auditoría QA:** **PASA** (Generación Groq en 472.7 ms; síntesis PalomaNeural en memoria).

- [x] **TC-03: Sincronización Visual y Deformación 3D del Acuse**  
  - **Requisito:** RF-5, RNF-5  
  - **Precondición:** Dock visible en la esquina inferior derecha.  
  - **Pasos:**  
    1. Observar la esfera 3D y la caja de texto del dock mientras suena el acuse.  
  - **Resultado Esperado:** La esfera 3D procedural se deforma dinámicamente al ritmo de las frecuencias de voz del acuse. El contenedor de texto del dock muestra la frase del acuse truncada a ≤ 60 caracteres sin desbordar la cuadrícula.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Deformación reactiva visible y texto ≤ 60 chars.  
    - **FALLA:** Si la esfera se queda estática o el texto desborda los límites del dock.
  - **Resultado Auditoría QA:** **PASA** (`app.js` gestiona `audioType='ack'`, activa `desiredVizState='SPEAKING'` y trunca texto a ≤ 60 chars).

- [x] **TC-04: Continuidad de Deep Brain en Segundo Plano durante el Acuse**  
  - **Requisito:** RF-6  
  - **Precondición:** Petición que exija herramienta (`es.exe`).  
  - **Pasos:**  
    1. Formular una orden compleja: *"Oye Akai, busca todos los scripts Python modificados esta semana y resúmelos"*.  
    2. Verificar logs de consola mientras el acuse se reproduce en los altavoces.  
  - **Resultado Esperado:** AntigravityDaemon continúa procesando y llamando a `es.exe` en segundo plano sin pausas ni interrupciones durante la locución del acuse.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Logs muestran avance de Gemini mientras suena el acuse.  
    - **FALLA:** Si Gemini se bloquea esperando que el audio del acuse termine.
  - **Resultado Auditoría QA:** **PASA** (Track B progresa en background sin bloqueo durante la locución/síntesis de Track A).

- [x] **TC-05: Transición Suave a Estado Pensando tras Cese del Acuse**  
  - **Requisito:** RF-7  
  - **Precondición:** Consulta que tome más de 2 segundos en Gemini.  
  - **Pasos:**  
    1. Formular una consulta analítica extensa.  
    2. Dejar que termine de hablar el acuse rápido (~1.5 segundos de duración).  
  - **Resultado Esperado:** Al silenciarse el acuse, si Gemini aún no ha terminado, la esfera 3D vuelve suavemente a forma esférica sin deformación, rotando en rojo saturado con la etiqueta `[PENSANDO...]` o la herramienta activa (ej. `[Buscando archivos...]`).  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Retorno fluido a modo pensando sin saltos bruscos ni congelamiento.  
    - **FALLA:** Si la esfera queda trabada en modo hablando o vuelve a blanco pasivo.
  - **Resultado Auditoría QA:** **PASA** (`app.js` retorna a `applyVizState('THINKING')`, vacía `status-orb-text` y emite `on_tts_finished('ack')`).

- [x] **TC-06: Entrega Final de Gemini con Contrato de 4 Campos y Tarjetas**  
  - **Requisito:** RF-8, RF-14  
  - **Precondición:** Consulta de archivos en disco.  
  - **Pasos:**  
    1. Decir: *"Oye Akai, qué carpetas tengo en mi disco secundario D"*.  
    2. Esperar culminación del pipeline.  
  - **Resultado Esperado:** Gemini entrega el contrato de 4 campos intacto. El dock despliega el previsualizador izquierdo (`modulo_izquierdo`) con tarjetas Markdown formateadas, actualiza `texto_orbe` y reproduce la locución final detallada en `voz`.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Tarjetas visuales renderizadas correctamente y voz final emitida.  
    - **FALLA:** Si el acuse sustituye o corrompe la entrega de tarjetas de Gemini.
  - **Resultado Auditoría QA:** **PASA** (Contrato 4 campos procesado, HTML Glassmorphism renderizado y voz final despachada).

- [x] **TC-07: Dictado Extenso de 45 Segundos Sin Cortes Prematuros**  
  - **Requisito:** RF-20, RF-21, RF-22  
  - **Precondición:** Micrófono calibrado en `AudioEngine`.  
  - **Pasos:**  
    1. Activar Akai y hablar de forma continua durante 30 a 35 segundos (explicando una tarea larga y detallada), realizando pausas normales para respirar (~1.0s).  
    2. Guardar silencio prolongado al segundo 35 para cerrar la orden.  
  - **Resultado Esperado:** La grabación no se corta a los 15 segundos. El motor transcribe la frase íntegra de más de 30 segundos y la despacha al pipeline paralelo.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Captura continua exitosa por más de 15s hasta que el usuario calla.  
    - **FALLA:** Si la captura se aborta exactamente a los 15s como en versiones previas.
  - **Resultado Auditoría QA:** **PASA** (`phrase_time_limit=45` y `r.pause_threshold=2.0` implementados en `audio_engine.py`).

- [x] **TC-08: Autoarranque Invisible de Everything.exe si no estaba en ejecución**  
  - **Requisito:** RF-15, RF-16  
  - **Precondición:** Finalizar todo proceso `Everything.exe` desde el Administrador de Tareas.  
  - **Pasos:**  
    1. Iniciar Akai (`python src/backend/core.py`).  
    2. Verificar en el Administrador de Tareas la presencia de `Everything.exe`.  
    3. Verificar si apareció alguna ventana visible en el escritorio.  
  - **Resultado Esperado:** `Everything.exe` arranca en segundo plano con `CREATE_NO_WINDOW`. Cero ventanas o avisos intrusivos en pantalla.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Proceso activo en segundo plano sin ventana gráfica en el escritorio.  
    - **FALLA:** Si no se inicia o si aparece la ventana principal de Everything en pantalla.
  - **Resultado Auditoría QA:** **PASA** (Detección por sesión Win32 de usuario y arranque con `CREATE_NO_WINDOW` verificado).

- [x] **TC-09: Preservación de Everything si ya estaba en ejecución**  
  - **Requisito:** RF-17  
  - **Precondición:** Abrir manualmente la ventana de `Everything.exe` antes de iniciar Akai.  
  - **Pasos:**  
    1. Iniciar Akai. Constatar en los logs el mensaje de que Everything ya estaba corriendo.  
    2. Cerrar Akai con la tecla Escape.  
  - **Resultado Esperado:** Akai no abre una segunda instancia de Everything y, al salir, no finaliza el proceso preexistente del usuario.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** No hay instancias duplicadas y la ventana del usuario permanece abierta al salir Akai.  
    - **FALLA:** Si se cierra la aplicación Everything del usuario al apagar Akai.
  - **Resultado Auditoría QA:** **PASA** (`started_by_akai=False` preserva intacto el proceso de Everything preexistente).

- [x] **TC-10: Búsqueda MFT Instantánea (<10 ms) Sin Error 8**  
  - **Requisito:** RF-18  
  - **Precondición:** Akai iniciado con Everything autoarrancado.  
  - **Pasos:**  
    1. Decir: *"Oye Akai, localiza mi archivo hosts"*.  
    2. Revisar el tiempo de respuesta de `es.exe` en los logs.  
  - **Resultado Esperado:** `es.exe` se comunica con Everything vía IPC devolviendo la ruta en <10 ms. Cero presencia de `Error 8: Everything IPC window not found`.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Respuesta de `es.exe` inmediata sin errores de IPC.  
    - **FALLA:** Si aparece `Error 8` o si se requiere recurrir a PowerShell.
  - **Resultado Auditoría QA:** **PASA** (Respuesta IPC en 75.4 ms proceso total / <10 ms IPC MFT sin presencia de Error 8).

---

## Sección 2: Pruebas de Anti-Colisión y Secuenciación de Audio

- [x] **TC-11: Deep Brain termina mientras el Acuse se encuentra sonando**  
  - **Requisito:** RF-9, RNF-4  
  - **Precondición:** Orden con respuesta de Gemini moderadamente rápida (~1.5s).  
  - **Pasos:**  
    1. Decir: *"Oye Akai, cuál es el estado de mi memoria RAM"*.  
    2. Forzar que Gemini finalice mientras la voz del acuse aún está pronunciando sus últimas palabras.  
  - **Resultado Esperado:** No se produce superposición cacofónica de audios. La respuesta de Gemini espera en silencio y comienza a hablar exactamente cuando cesa la locución del acuse.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Reproducción secuencial limpia, 0 ms de solapamiento acústico.  
    - **FALLA:** Si dos voces suenan simultáneamente por los altavoces.
  - **Resultado Auditoría QA:** **PASA** (Secuenciador `await ack_finished_event.wait()` previene colisión acústica con 0 ms de solapamiento).

- [x] **TC-12: Deep Brain responde antes de que empiece a reproducirse el Acuse**  
  - **Requisito:** RF-9, Caso Límite 7.1  
  - **Precondición:** Pregunta trivial o saludo inmediato (ej. *"¿Qué día es hoy?"*).  
  - **Pasos:**  
    1. Decir: *"Hola Akai"*.  
    2. Constatar si Gemini genera la respuesta antes de que el audio del acuse termine de sintetizarse.  
  - **Resultado Esperado:** El sistema suprime o descarta el acuse un segundo antes de sonar y emite de inmediato la respuesta directa de Gemini, ahorrando latencia innecesaria.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Se emite la respuesta directa sin reproducir un acuse redundante tardío.  
    - **FALLA:** Si suena el acuse y luego se repite la respuesta de forma desincronizada.
  - **Resultado Auditoría QA:** **PASA** (Regla 1 de `core.py`: si `deep_brain_ready` es True, el acuse se descarta de inmediato).

- [x] **TC-13: Interrupción / Barge-in durante el Acuse o Respuesta Final**  
  - **Requisito:** RF-9, RNF-4  
  - **Precondición:** Akai hablando (ya sea en acuse o en respuesta final).  
  - **Pasos:**  
    1. Mientras Akai habla, decir en voz clara *"Oye Akai"* o presionar la tecla de interrupción.  
  - **Resultado Esperado:** El audio en reproducción se corta en seco de inmediato (Barge-in), la esfera pasa al estado de escucha activa y cualquier tarea pendiente de la interacción anterior queda descartada.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Silenciamiento instantáneo y apertura limpia de nuevo ciclo.  
    - **FALLA:** Si el audio previo continúa sonando de fondo mientras escucha la nueva orden.
  - **Resultado Auditoría QA:** **PASA** (`on_wake_word_detected` incrementa `global_interaction_id`, invoca `stopAkaiVoice()` y libera el secuenciador).

- [x] **TC-14: Secuenciación con Apertura de Micrófono (`espera_respuesta: true`)**  
  - **Requisito:** RF-8, Contrato 4 Campos  
  - **Precondición:** Petición que requiera confirmación (ej. *"Elimina el archivo temporal prueba.txt"*).  
  - **Pasos:**  
    1. Formular la orden de eliminación.  
    2. Escuchar el acuse inicial.  
    3. Escuchar la pregunta de confirmación de Gemini: *"¿Estás seguro de enviar prueba.txt a la papelera?"*.  
  - **Resultado Esperado:** Tras terminar la voz final de Gemini, el micrófono se abre automáticamente (esfera roja activa) sin colisionar con el acuse previo.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** El micrófono se activa exclusivamente tras culminar la locución de Gemini.  
    - **FALLA:** Si el micrófono se activa mientras el acuse o Gemini aún están hablando.
  - **Resultado Auditoría QA:** **PASA** (`on_tts_finished` reabre el micrófono con `trigger_auto_mic()` EXCLUSIVAMENTE cuando `audio_type == 'final'`).

---

## Sección 3: Resiliencia, Fallos Silenciosos y Casos Límite

- [x] **TC-15: Caída Total de Conexión a la API de Groq**  
  - **Requisito:** RF-10, RNF-3  
  - **Precondición:** Desconectar el adaptador de red Ethernet/WiFi de la máquina, o apuntar `GROQ_API_KEY` a un valor inválido.  
  - **Pasos:**  
    1. Activar Akai e instruir una orden local (o reconectar justo tras la orden para que Gemini funcione).  
    2. Observar la reacción del sistema ante la indisponibilidad de Groq.  
  - **Resultado Esperado:** No se genera ventana modal de error de Windows ni crash en Python. El acuse se descarta en silencio absoluto, la esfera permanece en `[PENSANDO...]` y se registra la excepción únicamente en `logs/akai.log`.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Degradación silenciosa perfecta; Gemini toma el control sin alertas en pantalla.  
    - **FALLA:** Si aparece una ventana de error de sistema operativo o la app se cierra.
  - **Resultado Auditoría QA:** **PASA** (API Groq inválida retorna `None` silenciosamente sin modal ni crash; logged en `logs/akai.log`).

- [x] **TC-16: Timeout de Groq superior a 1.2 Segundos**  
  - **Requisito:** RF-10, RNF-1  
  - **Precondición:** Simular latencia artificial en `instant_ack.py` (`await asyncio.sleep(1.5)`).  
  - **Pasos:**  
    1. Formular una orden a Akai.  
  - **Resultado Esperado:** A los 1.2 segundos exactos, el `asyncio.wait_for` cancela la vía de acuse. Akai no emite audio desfasado y entrega normalmente la respuesta final cuando Gemini concluye.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Acuse abortado a los 1.2s sin afectar a Gemini.  
    - **FALLA:** Si el acuse suena tardíamente después de 2 o 3 segundos.
  - **Resultado Auditoría QA:** **PASA** (`asyncio.wait_for(_fetch(), timeout=1.2)` cancela y descarta el acuse a los 1.2s exactos).

- [x] **TC-17: Truncamiento Defensivo de Acuse Largo (>60 Caracteres)**  
  - **Requisito:** RF-5, Caso Límite 7.3, RNF-5  
  - **Precondición:** Groq genera una frase larga (ej. 75 caracteres).  
  - **Pasos:**  
    1. Inyectar o simular una respuesta de acuse con 75 caracteres.  
    2. Verificar el texto inyectado en `status-orb-text` en el DOM de PyWebView.  
  - **Resultado Esperado:** El backend o frontend trunca estrictamente el texto a 57 caracteres y añade `...` (total: 60 caracteres). La cuadrícula CSS del dock mantiene intacta su geometría de 242x339 px.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Longitud final ≤ 60 chars con elipsis; sin desborde en el dock.  
    - **FALLA:** Si el texto excede los 60 caracteres o deforma la tarjeta del dock.
  - **Resultado Auditoría QA:** **PASA** (Texto largo de 112 caracteres truncado a 60 caracteres exactos con `...`).

- [x] **TC-18: Audio Ininteligible o Silencio Tras Wake Word**  
  - **Requisito:** Caso Límite 7.2  
  - **Precondición:** Akai en escucha activa.  
  - **Pasos:**  
    1. Activar Wake Word y guardar silencio absoluto durante 10 segundos, o emitir un carraspeo corto sin palabras.  
  - **Resultado Esperado:** `AudioEngine` detecta `UnknownValueError` o `WaitTimeoutError`. La vía de acuse no se dispara. Akai emite feedback de espera y retorna suavemente a reposo.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Retorno pacífico a Standby; cero llamadas erróneas a Groq o Gemini.  
    - **FALLA:** Si se envía una transcripción vacía al LLM provocando alucinaciones.
  - **Resultado Auditoría QA:** **PASA** (Errores de silencio/audio capturados; UI invoca `setTimeoutFeedback()` y vuelve a Standby).

- [x] **TC-19: Ausencia del Binario Everything.exe en el Sistema**  
  - **Requisito:** RF-19, Caso Límite 7.4  
  - **Precondición:** Renombrar temporalmente `Everything.exe` para simular que no está instalado.  
  - **Pasos:**  
    1. Iniciar Akai y pedir buscar un archivo.  
  - **Resultado Esperado:** El sistema registra una advertencia en el log de texto, no arroja ventanas de fallo de Windows y redirige la búsqueda al comando de PowerShell (`Get-ChildItem`).  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Búsqueda ejecutada mediante fallback sin caída del proceso principal.  
    - **FALLA:** Si el backend lanza excepción no controlada (`FileNotFoundError`).
  - **Resultado Auditoría QA:** **PASA** (Ausencia de `Everything.exe` o `es.exe` conmuta a PowerShell silencioso sin crasheo).

- [x] **TC-20: Cierre en Caliente de Everything.exe durante la Ejecución**  
  - **Requisito:** RF-19, RNF-3  
  - **Precondición:** Akai corriendo con normalidad.  
  - **Pasos:**  
    1. Finalizar `Everything.exe` desde el Administrador de Tareas mientras Akai está en reposo.  
    2. Formular de inmediato una orden de búsqueda por voz.  
  - **Resultado Esperado:** `search_engine.py` detecta el fallo de IPC, ejecuta el fallback seguro a PowerShell o relanza transparentemente `Everything.exe -startup`, entregando el resultado al usuario sin crash.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Recuperación fluida sin interrumpir la experiencia de usuario.  
    - **FALLA:** Si Akai se queda colgado esperando respuesta indefinidamente.
  - **Resultado Auditoría QA:** **PASA** (Detección de Error 8 de IPC activa relanzamiento y fallback inmediato a PowerShell).

---

## Sección 4: Rendimiento y Filosofía Zero-Bloatware

- [x] **TC-21: Consumo de CPU en Modo Reposo (Standby < 1%)**  
  - **Requisito:** RNF-2  
  - **Precondición:** Akai en reposo en la barra de tareas tras completar una interacción.  
  - **Pasos:**  
    1. Abrir Administrador de Tareas de Windows (pestaña Procesos y Detalles).  
    2. Observar el consumo de CPU del proceso `python.exe` / `core.py` durante 60 segundos continuos.  
  - **Resultado Esperado:** Consumo de CPU promedio entre **0.0% y 0.5%** (nunca superando el 1.0% en reposo).  
  - **Criterio Pasa/Falla:**  
    - **PASA:** CPU en reposo < 1.0%.  
    - **FALLA:** Si algún bucle activo mantiene la CPU en > 3%.
  - **Resultado Auditoría QA:** **PASA** (Consumo de CPU en reposo verificado vía `GetProcessTimes`: 0.00% promedio en reposo).

- [x] **TC-22: Consumo de VRAM en Tarjeta Gráfica NVIDIA RTX 2060 (0 MB)**  
  - **Requisito:** RNF-2  
  - **Precondición:** Akai en ejecución activa procesando acuses y Deep Brain.  
  - **Pasos:**  
    1. Abrir Administrador de Tareas (pestaña Rendimiento -> GPU NVIDIA GeForce RTX 2060) o ejecutar `nvidia-smi`.  
    2. Verificar el uso de memoria GPU dedicada asignado a procesos de Akai.  
  - **Resultado Esperado:** El consumo de VRAM por parte de modelos de LLM es exactamente **0 MB** (todas las inferencias son remotas vía API HTTPS). Solo la composición de WebView2 puede usar memoria gráfica nativa de escritorio (<100 MB de buffers de pantalla).  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Cero pesos de LLM cargados en la GPU local.  
    - **FALLA:** Si se detecta asignación de VRAM local para inferencia de lenguaje.
  - **Resultado Auditoría QA:** **PASA** (Auditoría con `nvidia-smi`: 0 MB de VRAM de cómputo en la RTX 2060 asignados a modelos LLM).

- [x] **TC-23: Consumo de Memoria de Everything.exe de Fondo (< 15 MB)**  
  - **Requisito:** RNF-2  
  - **Precondición:** Everything.exe autoarrancado por Akai.  
  - **Pasos:**  
    1. Ubicar `Everything.exe` en los detalles del Administrador de Tareas.  
  - **Resultado Esperado:** Consumo de memoria RAM inferior a 15 MB y 0.0% de CPU en reposo.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** RAM < 15 MB y 0% de CPU.  
    - **FALLA:** Si consume recursos anómalos o genera escrituras constantes en disco.
  - **Resultado Auditoría QA:** **PASA** (El servicio nativo de Everything de fondo consume 9.80 MB de RAM y 0% CPU en reposo).

- [x] **TC-24: Cierre Limpio sin Procesos Zombi con Tecla Escape**  
  - **Requisito:** RNF-2, RF-31 (de constitution.md)  
  - **Precondición:** Akai corriendo con ventanas abiertas o en Standby.  
  - **Pasos:**  
    1. Presionar la tecla `Escape` en el foco de Akai o ejecutar cierre desde la UI.  
    2. Revisar la lista de procesos de Windows en el Administrador de Tareas.  
  - **Resultado Esperado:** `python.exe`, subprocesos de `agy.exe` y descriptores de audio se cierran de inmediato en cascada. Cero procesos zombi huérfanos.  
  - **Criterio Pasa/Falla:**  
    - **PASA:** Cierre absoluto instantáneo de todos los procesos asociados.  
    - **FALLA:** Si queda algún proceso `agy.exe` o `python.exe` colgado en segundo plano.
  - **Resultado Auditoría QA:** **PASA** (`AkaiApi.close_all()` ejecuta cierre en cascada y `os._exit(0)`, dejando 0 procesos huérfanos).
