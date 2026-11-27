# Spec 009 — Instant Acoustic Acknowledgment and Deep Brain Pipeline

Estado: Borrador / En revisión

## 1. Motivación y Contexto

Durante las pruebas operativas de Akai OS Assistant se identificaron tres fricciones críticas que impactan la fluidez y confianza en la interacción humano-máquina por voz:

1. **Sensación de vacío y silencio prolongado (Latencia Perceptual):**  
   Cuando el usuario le formula una orden a Akai (especialmente peticiones complejas que requieren razonamiento, búsqueda MFT o ejecución de comandos en el sistema operativo), transcurrían entre 2 y 5 segundos de silencio absoluto mientras el modelo central (Gemini vía `agy.exe`) procesaba la consulta y generaba la respuesta estructurada de 4 campos. Aunque la interfaz visual mostraba el estado `[Pensando...]`, la falta de una confirmación acústica inmediata generaba incertidumbre sobre si el asistente había capturado la orden completa.

2. **Corte prematuro del dictado en órdenes extensas (STT Limit):**  
   El motor de captura de audio (`AudioEngine`) mantenía un parámetro `phrase_time_limit=15s`. Al dictar instrucciones detalladas, contextualizadas o con múltiples cláusulas, el reconocedor cortaba la grabación a los 15 segundos exactos, truncando la petición del usuario a la mitad y enviando una orden incompleta.

3. **Inestabilidad del motor Everything por IPC ausente (Error 8 en `es.exe`):**  
   Las búsquedas instantáneas en la Master File Table (MFT) dependen de la CLI `es.exe`, la cual exige que el servicio/proceso de interfaz de `Everything.exe` se encuentre activo en segundo plano para comunicarse vía IPC. Si el usuario cerraba Everything o la máquina reiniciaba sin que el proceso arrancara, `es.exe` arrojaba el código de error `Error 8: Everything IPC window not found`, forzando al orquestador a aplicar reintentos degradados lentos mediante scripts de PowerShell (`Get-ChildItem`).

Para solventar estas limitantes manteniendo la política innegociable de **Zero-Bloatware** (~0% de CPU en reposo, 0 GB de VRAM en la RTX 2060), esta especificación define una arquitectura de **Pipeline Paralelo de Acuse Acústico Inmediato** acoplado a un **Cerebro Profundo Central**, junto con la resiliencia en el ciclo de vida de Everything y la extensión de la ventana de dictado por voz.

---

## 2. Usuarios e Historias de Usuario

- **Usuario principal del sistema operativo (Admin / Power User):** Dicta instrucciones complejas y multitarea por voz mientras trabaja en sus monitores, esperando confirmación acústica instantánea y respuestas precisas con tarjetas visuales, sin interrupciones ni retrasos perceptuales.

### Historias de Usuario
- **HU-1 (Acuse Inmediato):** Como usuario, cuando termino de hablarle a Akai, quiero escuchar un acuse de recibo inmediato (en menos de 1 segundo) breve, natural y contextual en su propia voz, para saber de inmediato que me escuchó con claridad y qué tarea está iniciando, eliminando los silencios incómodos.
- **HU-2 (Dictado Extenso Sin Cortes):** Como usuario, quiero poder dictar peticiones detalladas y complejas de hasta 45 segundos continuos sin que el micrófono corte mis palabras a la mitad, para formular solicitudes ricas en contexto sin hablar con prisa.
- **HU-3 (Cerebro Profundo Inalterado):** Como usuario, quiero que la respuesta final a mi solicitud siga contando con toda la capacidad de razonamiento profundo, uso de herramientas de sistema, LTM y formato estructurado de Gemini, asegurando que el acuse rápido no degrade la inteligencia resolutiva de Akai.
- **HU-4 (Búsqueda MFT Resiliente desde el Segundo Cero):** Como usuario, quiero que las búsquedas locales de archivos respondan siempre a velocidad de microsegundos a través de Everything sin jamás ver fallos de IPC ni retrasos por PowerShell, incluso si el proceso no estaba abierto previamente por mí.

---

## 3. Definiciones de Términos

- **Instant Ack Speaker (Acuse Inmediato):** Módulo asíncrono ultraligero que utiliza una llamada de baja latencia a Groq (~300-400 ms) sin herramientas ni memoria persistente para generar una única frase de confirmación de recibo (10 a 14 palabras máximo) inmediatamente después de procesar el STT.
- **Deep Brain Pipeline (Cerebro Profundo):** Núcleo cognitivo central alojado en AntigravityDaemon (`agy.exe` con Gemini 2.5 Pro / Flash) encargado del razonamiento completo, ejecución de herramientas (`es.exe`, PowerShell), consulta de LTM y generación del contrato formal de respuesta de 4 campos (`texto_orbe`, `modulo_izquierdo`, `habla`, `espera_respuesta`).
- **Contrato de 4 Campos:** Estructura JSON canónica devuelta por el Deep Brain:
  1. `texto_orbe`: Texto ultra-resumido (≤ 60 caracteres) que se muestra en el módulo de estado del dock.
  2. `modulo_izquierdo`: Contenido en Markdown / Tarjetas Glassmorphism para el panel izquierdo o ventana grande flotante.
  3. `habla`: Locución final explicativa y rica emitida por el TTS de Akai.
  4. `espera_respuesta`: Booleano que indica si el micrófono debe reabrirse de inmediato.
- **STT Extended Window:** Ventana de captura de audio continua ampliada a 45 segundos (`phrase_time_limit=45s`) con umbral de silencio dinámico para capturar pausas naturales.
- **MFT IPC Auto-Startup:** Mecanismo silencioso al arrancar el backend (`core.py`) que comprueba y, si es necesario, ejecuta `Everything.exe -startup` en segundo plano sin ventana gráfica (`CREATE_NO_WINDOW`), garantizando disponibilidad de IPC para `es.exe` en 5 milisegundos.

---

## 4. Requisitos Funcionales (Formato EARS)

### 4.1. Pipeline Asíncrono Paralelo de Doble Vía (Dual-Track Pipeline)

- **RF-1:** CUANDO el usuario termine de pronunciar una orden tras el Wake Word y el motor STT transcriba el audio a texto, EL SISTEMA deberá disparar dos ejecuciones asíncronas en paralelo e independientes:
  1. La vía rápida de Acuse Inmediato (*Instant Ack*).
  2. La vía analítica del Cerebro Profundo (*Deep Brain Pipeline*).
- **RF-2:** CUANDO se active la vía rápida de Acuse Inmediato, EL SISTEMA deberá enviar la transcripción del usuario a un modelo ultrarrápido en la nube (Groq) con un prompt de confirmación contextual mínimo sin herramientas.
- **RF-3:** MIENTRAS la llamada a Groq se encuentre en curso, EL SISTEMA deberá mantener la UI en estado `[Pensando...]` con la esfera 3D acelerando su rotación y saturando su tono rojo.
- **RF-4:** CUANDO la llamada de Acuse Inmediato devuelva la frase de acuse contextual (tiempo de respuesta objetivo ≤ 400 ms), EL SISTEMA deberá sintetizar inmediatamente el audio vía TTS y reproducirlo a través del canal de voz de Akai.
- **RF-5:** CUANDO comience la reproducción de audio del Acuse Inmediato, EL SISTEMA deberá actualizar el contenedor de texto de estado (`texto_orbe`) en la UI con la frase del acuse (respetando el límite estricto de 60 caracteres) y animar la deformación del visualizador 3D reactiva a dicho audio.
- **RF-6:** MIENTRAS el Acuse Inmediato esté reproduciéndose en audio, EL SISTEMA deberá mantener en ejecución en segundo plano el procesamiento del Cerebro Profundo (Gemini en `agy.exe`) sin interrumpir su flujo ni bloquear los hilos de red o UI.
- **RF-7:** CUANDO el Acuse Inmediato termine de hablar, SI el Cerebro Profundo aún no ha completado su procesamiento, EL SISTEMA deberá devolver suavemente la esfera 3D a su forma esférica regular en modo `[Pensando...]` (rotación acelerada y resplandor carmesí) y actualizar el texto de estado a `[Pensando...]` o al estado descriptivo de la herramienta que el Deep Brain esté invocando (ej. `[Buscando archivos...]`).
- **RF-8:** CUANDO el Cerebro Profundo complete su respuesta completa, EL SISTEMA deberá actualizar la UI con el `modulo_izquierdo` (si aplica), actualizar el `texto_orbe` con la síntesis final, y reproducir el audio del campo `habla` completo a través del TTS, deformando nuevamente la esfera 3D.
- **RF-9:** SI el Cerebro Profundo completa su respuesta antes o exactamente al mismo tiempo que la vía de Acuse Inmediato termina de generarse o reproducirse, ENTONCES EL SISTEMA deberá priorizar la entrega secuencial fluida, encolando la locución final inmediatamente después del cese del acuse rápido, evitando la superposición o corte brusco de pistas de audio.
- **RF-10:** SI la llamada a la vía de Acuse Inmediato (Groq) experimenta un fallo de red, respuesta vacía o timeout superior a 1.2 segundos, ENTONCES EL SISTEMA deberá descartar silenciosamente el acuse y continuar la espera normal del Cerebro Profundo sin mostrar mensajes ni alertas de error al usuario, registrando la anomalía únicamente en el archivo de log ligero.

### 4.2. Delimitación de Roles y Reglas de Contención de Groq

- **RF-11:** EL SISTEMA utilizará a Groq exclusivamente para la generación de la frase breve de acuse auditivo contextual.
- **RF-12:** EL SISTEMA prohibirá de forma estricta a Groq la invocación de Function Calling / herramientas, la ejecución de comandos de PowerShell, el acceso al sistema de archivos local, el acceso a la base de datos de LTM y la decisión sobre el destino de la interacción.
- **RF-13:** EL SISTEMA forzará mediante directivas de prompt que la salida de Groq para el acuse sea estrictamente una sola frase de confirmación de 10 a 14 palabras como máximo, redactada en tono cómplice, resolutivo y formal-ligero (ej. *"Entendido Fabricio, reviso tu disco secundario de inmediato"* o *"Claro, consulto el estado del sistema ahora mismo"*), sin saludos redundantes ni texto entre corchetes o comillas.
- **RF-14:** EL SISTEMA preservará a Gemini (`agy.exe`) como el único cerebro reflexivo, analítico y ejecutor del asistente, con soberanía total sobre la selección de herramientas, acceso a Everything CLI, inspección de variables de entorno y entrega del contrato de 4 campos.

### 4.3. Resiliencia del Motor de Búsqueda Everything MFT

- **RF-15:** CUANDO el backend de Akai (`core.py`) se inicialice durante el arranque de la aplicación, EL SISTEMA deberá verificar si el proceso `Everything.exe` se encuentra en ejecución en la lista de procesos de Windows.
- **RF-16:** SI `Everything.exe` no está en ejecución al inicializarse el backend, ENTONCES EL SISTEMA deberá ejecutar de forma asíncrona y transparente el comando `Everything.exe -startup` utilizando banderas de creación sin ventana (`CREATE_NO_WINDOW` / `SW_HIDE`), asegurando que no aparezcan interfaces gráficas invasivas en pantalla.
- **RF-17:** SI `Everything.exe` ya se encuentra en ejecución activa, ENTONCES EL SISTEMA omitirá cualquier acción de arranque para evitar instancias duplicadas o consumos innecesarios.
- **RF-18:** TRAS verificar o iniciar `Everything.exe`, EL SISTEMA garantizará que toda consulta posterior despachada a `es.exe` responda a través de IPC en un tiempo inferior a 10 milisegundos sin arrojar el código de error `Error 8: Everything IPC window not found`.
- **RF-19:** SI por motivos de privilegios de usuario o permisos del sistema operativo `Everything.exe` no puede iniciarse, ENTONCES EL SISTEMA deberá aplicar un fallback silencioso al subsistema de comandos de PowerShell, registrando la advertencia en el log de depuración sin emitir diálogos de error de Windows.

### 4.4. Ampliación de la Ventana de Dictado (Speech-to-Text)

- **RF-20:** EL SISTEMA configurará el parámetro `phrase_time_limit` del motor `AudioEngine` en un valor de 45 segundos (el triple del límite anterior de 15 segundos).
- **RF-21:** MIENTRAS el usuario continúe hablando o realizando pausas breves inferiores al umbral de silencio (`non_speaking_duration` / silencio de corte natural de ~0.8 a 1.2 segundos), EL SISTEMA deberá mantener la grabación de audio activa sin interrumpir la captura.
- **RF-22:** CUANDO la captura alcance los 45 segundos de habla ininterrumpida o se detecte el silencio prolongado de final de frase, EL SISTEMA deberá cerrar la captura y proceder inmediatamente al despacho del pipeline paralelo (RF-1).

---

## 5. Requisitos No Funcionales (RNF)

- **RNF-1 (Latencia del Acuse Acústico Inmediato):**  
  El tiempo transcurrido desde que el usuario termina de hablar hasta que se emite la primera onda sonora del Acuse Inmediato (STT + LLM Groq + TTS) no debe superar los **800 milisegundos** en condiciones normales de red. El tiempo de respuesta de la API de Groq (*Time To First Token* / generación completa) debe mantenerse en el rango de **300 a 450 ms**.
- **RNF-2 (Zero-Bloatware y Preservación de Recursos de Hardware):**  
  - El proceso en segundo plano de Akai debe conservar un consumo de CPU cercano a **~0%** en reposo (modo Standby).
  - La VRAM de la tarjeta gráfica NVIDIA GeForce RTX 2060 (6 GB) debe mantenerse en **0 MB de uso por LLMs locales**, canalizando todas las inferencias (Groq y Gemini) a través de APIs en la nube vía HTTPS.
  - El autoarranque de `Everything.exe -startup` debe mantener su consumo en reposo nativo de Windows (típicamente < 15 MB de RAM y 0% CPU).
- **RNF-3 (Tolerancia a Fallos Silenciosa y Degradación Elegante):**  
  Cualquier fallo de red, latencia alta, timeout o respuesta malformada en la vía de Acuse Inmediato (Groq) no debe propagarse a la interfaz visual ni abortar el procesamiento de Gemini. El asistente se degradará suavemente al comportamiento estándar (espera en silencio visual con la esfera en tono carmesí).
- **RNF-4 (Exclusividad y No-Colisión de Audio):**  
  El subsistema de reproducción de audio debe contar con un mecanismo de cola o cerrojo (lock) asíncrono que impida que dos clips de voz (acuse y respuesta final) se superpongan acústicamente en los altavoces. La respuesta final esperará pacientemente la finalización de la locución del acuse si este aún se encuentra sonando.
- **RNF-5 (Sincronización Audio-Reactiva y Rigidez Visual):**  
  Tanto la locución del acuse como la locución final de Gemini deberán activar la deformación procedural Simplex 3D del visualizador de forma indistinta y fidedigna. Durante el acuse, el contenedor de texto de estado no debe exceder en ninguna circunstancia los **60 caracteres**, previniendo desbordes o saltos de línea anómalos en el dock compacto.

---

## 6. Casos de Uso (Flujos de Interacción)

### Caso de Uso 1: Búsqueda compleja con Acuse Inmediato y Ejecución de Cerebro Profundo
1. **Contexto:** Akai está activo en modo Standby con `Everything.exe` corriendo en segundo plano verificado al arranque.
2. **Acción del usuario:** El usuario dice: *"Oye Akai, busca todos los presupuestos de diseño en formato PDF que creamos en mayo y ordénalos por tamaño"*.
3. **Captura:** `AudioEngine` captura la frase (duración: 6 segundos). No hay corte prematuro gracias al límite de 45 segundos.
4. **Despacho paralelo:**
   - La orden se envía simultáneamente a Groq (vía rápida) y a `agy.exe` / Gemini (Deep Brain).
   - La UI entra en `[Pensando...]` con la esfera rotando rápido en carmesí brillante.
5. **Acuse Inmediato:**
   - A los 380 ms, Groq responde: *"Entendido Fabricio, busco los presupuestos PDF de mayo en tus unidades"*.
   - El TTS comienza a reproducir el audio a los ~600 ms totales.
   - El visualizador 3D se deforma dinámicamente con la voz del acuse y la caja de estado muestra: `"Buscando presupuestos PDF de mayo..."` (≤ 60 caracteres).
6. **Procesamiento Deep Brain:**
   - Mientras suena el acuse, Gemini invoca `es.exe` para consultar la MFT de Everything.
   - `es.exe` responde en 4 ms sin errores. Gemini estructura los resultados y compone el contrato de 4 campos.
7. **Respuesta Final:**
   - El acuse termina de sonar (duración: 1.8 segundos).
   - Gemini entrega su respuesta: `modulo_izquierdo` con las tarjetas de los archivos encontrados, `texto_orbe: "Encontrados 4 presupuestos PDF"` y `habla: "He localizado cuatro presupuestos de mayo; los tienes en pantalla ordenados por peso."`.
   - La interfaz despliega el previsualizador izquierdo compacto con las tarjetas y reproduce la locución final, reactivando la deformación del orbe.
8. **Resultado:** El usuario nunca experimentó silencio de incertidumbre y recibió retroalimentación instantánea seguida de la solución técnica perfecta.

---

### Caso de Uso 2: Dictado extenso de instrucciones multitarea
1. **Contexto:** El usuario necesita programar una tarea compleja y redactar una nota detallada.
2. **Acción del usuario:** El usuario invoca *"Oye Akai"* y procede a dictar una instrucción continua durante 28 segundos, explicando el contexto de un proyecto, archivos que deben moverse y un recordatorio para el día siguiente.
3. **Comportamiento del sistema:** Gracias a `phrase_time_limit=45s`, `AudioEngine` no corta la grabación a los 15 segundos. Akai escucha la frase íntegra de 28 segundos hasta que el usuario guarda silencio prolongado al concluir.
4. **Resultado:** La transcripción completa llega intacta al pipeline paralelo, generando un acuse contextual adecuado y una ejecución precisa en Gemini.

---

### Caso de Uso 3: Recuperación transparente de Everything tras reinicio del PC
1. **Contexto:** El usuario reinició su ordenador y arrancó Akai. El usuario no ha abierto manualmente la ventana de Everything.
2. **Inicialización:** `core.py` se ejecuta. El chequeo detecta que el proceso `Everything.exe` no está en la tabla de procesos de Windows.
3. **Acción del sistema:** Akai ejecuta `Everything.exe -startup` con `CREATE_NO_WINDOW`. El proceso se ancla silenciosamente en el sistema.
4. **Interacción:** El usuario pide: *"Oye Akai, localiza mi archivo hosts"*.
5. **Resultado:** `es.exe hosts` se ejecuta y devuelve la ruta en 5 ms mediante IPC activo. No ocurre `Error 8` ni hay demoras por scripts secundarios de PowerShell.

---

### Caso de Uso 4: Degradación elegante ante interrupción de red en Groq
1. **Contexto:** La conexión a internet del usuario experimenta micro-cortes o la API de Groq sufre un pico de latencia (> 1.2 segundos) o retorna un error HTTP 503.
2. **Comportamiento del sistema:**
   - La vía de Acuse Inmediato agota su temporizador límite (timeout de 1.2s) o captura la excepción HTTP.
   - El módulo descarta la locución de acuse en silencio sin emitir ruidos ni alterar la UI de forma anómala.
   - El visualizador 3D se mantiene en estado `[Pensando...]` girando en tono carmesí.
   - Gemini (Deep Brain) completa su análisis y emite normalmente la respuesta final completa.
3. **Resultado:** El usuario recibe su respuesta final con una degradación imperceptible, sin ventanas de alerta ni congelamiento de la aplicación.

---

## 7. Casos Límite y Reglas de Contingencia

1. **Orden extremadamente simple o inmediata (Respuesta ultrarrápida del Deep Brain):**  
   Si el usuario pregunta algo trivial (ej. *"¿Qué día es hoy?"*) y Gemini responde en 500 ms antes de que el acuse termine de sintetizarse, el sistema cancelará la reproducción del acuse en curso o secuenciará de inmediato la locución de Gemini sin interrupciones audibles.
2. **Frase ininteligible o ruido de fondo corto:**  
   Si el STT genera una transcripción vacía o con una sola palabra sin sentido ("eh...", "ah..."), la vía de acuse no se disparará y el sistema retornará al estado de reposo de forma segura.
3. **Superación del límite de 60 caracteres en el acuse:**  
   Si por alguna anomalía Groq genera un acuse con más de 60 caracteres, el formateador de UI aplicará un truncamiento estricto con elipsis (`...`) antes de inyectarlo en `texto_orbe`, salvaguardando la integridad geométrica de la grilla 2x2 del dock.
4. **Everything no instalado en el sistema:**  
   Si el binario `Everything.exe` no existe en la ruta prevista, el sistema registrará una advertencia en el log y redirigirá las búsquedas a los comandos de PowerShell preexistentes, sin colapsar el backend.

---

## 8. Fuera de Alcance

- Utilización de Groq para tomar decisiones de ejecución, ejecutar scripts de PowerShell o buscar archivos en disco.
- Incorporación de modelos locales de lenguaje (ej. Ollama, Llama.cpp, Whisper local en GPU) que consuman VRAM de la RTX 2060.
- Creación de interfaces gráficas nativas de Everything (el autoarranque debe ser 100% invisible para el usuario).
- Modificación de la arquitectura de comunicación por eventos de PyWebView.

---

## 9. Criterios de Aceptación y Verificación

1. **Acuse Contextual Rápido:** Al finalizar cualquier comando de voz, se escucha una confirmación auditiva contextual en menos de 800 ms totales con una duración breve (10 a 14 palabras), mientras la UI refleja el texto correspondiente y deforma la esfera 3D.
2. **Profundidad de Gemini Preservada:** Todas las respuestas finales conservan la riqueza del contrato de 4 campos, tarjetas Glassmorphism en `modulo_izquierdo`, memoria a largo plazo y ejecución confiable de herramientas.
3. **Dictado de 45 segundos:** El usuario puede hablar sin interrupción durante 30 a 40 segundos sin que el audio se corte prematuramente.
4. **Cero Error 8 de Everything:** Al arrancar Akai sin Everything abierto previamente, las peticiones de búsqueda de archivos responden de forma instantánea mediante `es.exe` sin fallos de IPC ni necesidad de reintentos por PowerShell.
5. **Aislamiento de Audio:** No existe superposición de voces entre el acuse rápido y la respuesta final de Gemini bajo ninguna circunstancia.
6. **Consumo Zero-Bloatware:** El consumo de CPU permanece en ~0% en reposo y 0 MB de VRAM en la GPU.
