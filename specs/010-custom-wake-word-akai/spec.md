# Spec 010 — Custom Wake Word "Oye Akai / Akai" (.onnx)

Estado: borrador (propuesta formal para revisión técnica)

## Contexto y motivación
Hasta la fecha, el subsistema de audio de Akai (`AudioEngine`) ha operado utilizando la palabra clave predeterminada de OpenWakeWord (`alexa`), sirviendo como un reemplazo funcional provisional tras la depreciación de Picovoice Porcupine. Si bien esto permitió validar la reactividad del asistente y el pipeline de captura de micrófono, carece de la identidad intrínseca del asistente ("Akai" / "Oye Akai").

Para dotar a Akai de su identidad acústica definitiva sin comprometer la política estricta de **Zero-Bloatware** ni imponer fricción al usuario final, es necesario desarrollar y habilitar un modelo clasificador ONNX personalizado (`oye_akai.onnx`). Dicho modelo debe satisfacer los siguientes pilares clave:
1. **Activación Dual:** Reconocer indistintamente tanto la llamada formal ("Oye Akai") como la invocación rápida o directa ("Akai").
2. **Generación 100% Automática y Sintética:** Eliminar cualquier requerimiento de grabación manual por parte del usuario. El conjunto de entrenamiento positivo debe generarse de forma sintética empleando múltiples voces neuronales multilingües (español e inglés) con transformaciones acústicas de velocidad y afinación tonal (pitch).
3. **Dataset Negativo Oficial y Muestras Adversariales:** Blindar al detector contra falsos positivos integrando las 11 horas de audio del conjunto oficial precomputado de OpenWakeWord (`validation_set_features.npy`, ~176 MB) junto con muestras sintéticas de locuciones similares ("Akira", "Aquí", "Caí", "Kai") y otras palabras de activación ("Oye Alexa", "Oye Siri").
4. **Sensibilidad Rigurosa:** Operar con un umbral de confianza calibrado en **0.60** para garantizar que ruidos de fondo, música o conversaciones externas no despierten al asistente por error.
5. **Degradación Defensiva y Alerta en UI:** Ante la eventual ausencia o corrupción física de `models/oye_akai.onnx`, el sistema debe recurrir automáticamente al modelo de respaldo (`alexa`) para mantener la operatividad continua, mientras el dock compacto en UI refleja una señalización visual discreta en color carmesí (`#D60B0B`) advirtiendo el estado de contingencia.
6. **Higiene de Archivos y Cero Bloatware:** El proceso de inferencia en reposo debe consumir ~0% CPU y 0 MB VRAM (ejecución pura por CPU en ONNX Runtime optimizado). Todos los artefactos de audio transitorios generados durante la síntesis y extracción deben purgarse automáticamente sin dejar residuos en disco.

---

## Usuarios
- **Usuario principal del sistema operativo (Admin / Power User):** Requiere invocar a Akai por su nombre real ("Oye Akai" o "Akai") de forma inmediata y natural con manos libres, sin falsos disparos mientras consume contenido multimedia, y sin necesidad de realizar sesiones tediosas de calibración o grabación de micrófono.

---

## Historias de usuario
- **HU-1 (Invocación por Identidad Real):** Como usuario, quiero decir "Oye Akai" o simplemente "Akai" para activar el asistente de forma fluida y natural, sin estar forzado a usar nombres de asistentes de terceros.
- **HU-2 (Cero Fricción de Configuración):** Como usuario, quiero que el modelo de palabra clave se genere o descargue automáticamente de forma desatendida, sin que yo tenga que prestar mi voz ni grabar decenas de muestras repetitivas.
- **HU-3 (Inmunidad a Falsos Positivos):** Como usuario que escucha música, ve videos o conversa cerca del micrófono, quiero que el asistente no se active por error ante ruidos domésticos o palabras parecidas como "Akira", "Aquí", "Caí" o "Siri".
- **HU-4 (Respaldo Defensivo y Transparencia Visual):** Como usuario, si el archivo de la palabra clave personalizada falta o sufre daños, quiero que Akai continúe funcionando usando un modelo de contingencia y me muestre una señal sutil en la interfaz para que sepa que está en modo de recuperación, sin mostrar ventanas de error molestas del sistema operativo.

---

## Definiciones
- **OpenWakeWord:** Framework ligero de detección de palabras de activación en streaming basado en redes neuronales pequeñas y modelos clasificadores ONNX operados localmente sobre CPU.
- **Modelo Personalizado (`oye_akai.onnx`):** Clasificador binario compacto exportado a formato Open Neural Network Exchange (ONNX) que evalúa las secuencias de embeddings acústicos producidas por el modelo base de OpenWakeWord para predecir la presencia de la frase clave objetivo.
- **Activación Dual:** Capacidad del modelo de activar el estado de escucha de Akai tanto ante la locución compuesta de dos palabras ("Oye Akai") como ante el sustantivo monosilábico/bisilábico aislado ("Akai").
- **Dataset Positivo Sintético:** Conjunto de archivos de audio generados automáticamente mediante el motor de síntesis de voz neuronal (Edge-TTS) a través de una diversidad de locutores en español e inglés, combinando variaciones sistemáticas de velocidad (-15% a +15%) y afinación tonal (-10 Hz a +10 Hz).
- **Dataset Negativo Oficial (`validation_set_features.npy`):** Archivo de características acústicas (~176 MB) provisto por el repositorio oficial de OpenWakeWord en Hugging Face, que contiene 11 horas de audio real capturado de televisión, música, ruidos de cocina y habla no dirigida.
- **Muestras Adversariales Sintéticas:** Conjunto negativo de audios diseñado específicamente para enseñar al modelo a discriminar fonemas homófonos o parónimos que causan falsos positivos ("Akira", "Aquí", "Caí", "Kai", "Oye Alexa", "Oye Siri").
- **Umbral de Confianza (Threshold = 0.60):** Valor escalar de probabilidad mínima (0.00 a 1.00) que el modelo debe calcular en una ventana temporal para certificar una activación válida y despertar a la interfaz.
- **Modo Fallback Defensivo:** Mecanismo de tolerancia a fallos donde `AudioEngine` detecta la inexistencia o ilegibilidad de `models/oye_akai.onnx` y carga de forma transparente el modelo preinstalado `alexa`, evitando que el proceso falle o detenga su ejecución.
- **Alerta Visual de Recuperación:** Indicador discreto en el dock compacto (borde o texto de estado en color carmesí `#D60B0B`) que señala al usuario que el sistema está operando con el modelo de contingencia.
- **Purga de Temporales:** Acción de eliminación determinista de todos los archivos `.wav` y metadatos intermedios generados en disco una vez que las características acústicas han sido extraídas para el clasificador.

---

## Requisitos funcionales (EARS)

### 1. Detección Acústica y Activación Dual
- **RF-1 (Ubiquitous):** EL SISTEMA procesará el flujo continuo de audio del micrófono en fragmentos temporales en streaming utilizando el runtime de OpenWakeWord sobre CPU.
- **RF-2 (Event-driven):** CUANDO el usuario pronuncie la frase de activación "Oye Akai" y la probabilidad calculada por el clasificador sea igual o superior a 0.60, EL SISTEMA transicionará de forma inmediata del modo Standby al modo de escucha activa (`[Escuchando...]`), despertando la interfaz visual en el dock.
- **RF-3 (Event-driven):** CUANDO el usuario pronuncie únicamente el término directo "Akai" y la probabilidad calculada por el clasificador sea igual o superior a 0.60, EL SISTEMA transicionará de forma inmediata del modo Standby al modo de escucha activa (`[Escuchando...]`), despertando la interfaz visual en el dock.
- **RF-4 (State-driven):** MIENTRAS la probabilidad calculada para "Oye Akai" o "Akai" se mantenga por debajo del umbral de 0.60, EL SISTEMA mantendrá la aplicación en modo Standby con la interfaz gráfica oculta y el bucle visual en 0 FPS.
- **RF-5 (State-driven):** MIENTRAS el micrófono capture audio ambiental que coincida con locuciones adversariales ("Akira", "Aquí", "Caí", "Kai", "Oye Siri", "Oye Alexa"), EL SISTEMA suprimirá la activación manteniendo el score de confianza por debajo de 0.60.

### 2. Generación Sintética Autónoma del Dataset Positivo
- **RF-6 (Event-driven):** CUANDO se ejecute el pipeline de entrenamiento o provisión del modelo, EL SISTEMA generará el dataset positivo de manera 100% sintética y desatendida, sin solicitar capturas ni intervenciones de voz del usuario.
- **RF-7 (Ubiquitous):** EL SISTEMA utilizará el servicio neuronal de Edge-TTS invocando un mínimo de 12 voces neuronales diferenciadas, abarcando dialectos en idioma español (ej. es-ES, es-MX, es-AR, es-CO) y acentos en inglés (ej. en-US, en-GB).
- **RF-8 (Ubiquitous):** EL SISTEMA generará automáticamente variantes acústicas combinatorias para cada una de las frases objetivo ("Oye Akai" y "Akai"), aplicando variaciones de tasa de habla (velocidad) entre -15% y +15% (pasos de 5%) y variaciones de afinación tonal (pitch) entre -10 Hz y +10 Hz (pasos de 5 Hz).
- **RF-9 (Ubiquitous):** EL SISTEMA normalizará las muestras sintéticas generadas a un formato homogéneo de audio mono a 16 kHz y 16-bit PCM antes del cómputo de características.

### 3. Ingestión del Dataset Negativo Oficial y Muestras Adversariales
- **RF-10 (Event-driven):** CUANDO se configure el entorno de entrenamiento, EL SISTEMA descargará e integrará el archivo precomputado oficial de características negativas `validation_set_features.npy` (~176 MB) desde el repositorio de Hugging Face de OpenWakeWord, que contiene 11 horas de habla real y sonidos cotidianos.
- **RF-11 (Ubiquitous):** EL SISTEMA generará sintéticamente un conjunto negativo complementario de muestras adversariales con las frases fonéticamente conflictivas: "Oye Alexa", "Oye Siri", "Akira", "Aquí", "Caí", "Kai", "Oye", "Ay", empleando la misma variedad de locutores y parámetros de pitch/rate.
- **RF-12 (Ubiquitous):** EL SISTEMA concatenará las características del dataset oficial con las representaciones de las muestras adversariales para conformar la matriz de entrenamiento de la clase negativa.

### 4. Generación, Entrenamiento y Exportación del Modelo ONNX
- **RF-13 (Event-driven):** CUANDO se complete la extracción de características acústicas de las clases positiva y negativa, EL SISTEMA entrenará una red clasificadora binaria ligera optimizada para detección en streaming.
- **RF-14 (Ubiquitous):** EL SISTEMA exportará el clasificador entrenado directamente a un archivo de inferencia con formato estándar `.onnx`, ubicándolo en la ruta oficial del proyecto: `models/oye_akai.onnx`.
- **RF-15 (Ubiquitous):** EL SISTEMA garantizará que el archivo exportado `models/oye_akai.onnx` sea compatible de forma nativa con la clase base `openwakeword.model.Model` sin requerir bibliotecas propietarias externas.

### 5. Tolerancia a Fallos, Fallback Defensivo y Señalización Visual
- **RF-16 (Unwanted behavior):** SI al iniciar `AudioEngine` el archivo `models/oye_akai.onnx` no existe en la ruta designada, está dañado o arroja una excepción durante la inicialización de ONNX Runtime, ENTONCES EL SISTEMA:
  1. No detendrá el programa ni provocará excepciones no controladas.
  2. Registrará un mensaje de advertencia silencioso en el log de la aplicación.
  3. Cargará inmediatamente el modelo de respaldo predeterminado `alexa` para permitir que el asistente continúe respondiendo por voz a dicha palabra clave.
  4. Emitirá una señal interna de estado hacia el subsistema de interfaz de usuario notificando el modo de contingencia.
  5. Emergerá el dock y emitirá un anuncio explícito por voz comunicando la contingencia y la conmutación a 'Alexa' para máxima claridad hacia el usuario.
- **RF-17 (Event-driven):** CUANDO la interfaz visual reciba la notificación de fallo en la palabra clave personalizada, EL SISTEMA desplegará un indicador sutil en el módulo de estado del dock compacto aplicando el color de acento carmesí `#D60B0B` (ej. texto explicativo o indicativo `[FALLBACK: ALEXA]` con tooltip) y reproducirá la locución verbal de contingencia para advertir al usuario sin emitir ventanas modales del sistema operativo.
- **RF-18 (Event-driven):** CUANDO el archivo `models/oye_akai.onnx` esté presente y validado correctamente, EL SISTEMA inicializará el motor exclusivamente con el modelo personalizado, sin cargar modelos de contingencia redundantes en memoria.

### 6. Purga Total de Archivos Temporales e Higiene de Disco
- **RF-19 (Event-driven):** CUANDO finalice el proceso de extracción de características o entrenamiento del modelo, EL SISTEMA purgará y eliminará automáticamente de forma segura todos los archivos `.wav` temporales, carpetas intermedias de audio y volcados de síntesis generados durante el procedimiento.
- **RF-20 (Ubiquitous):** EL SISTEMA preservará exclusivamente el archivo final `models/oye_akai.onnx` (y los archivos de configuración asociados requeridos), manteniendo el árbol del repositorio limpio y libre de restos de entrenamiento.

---

## Requisitos no funcionales

- **RNF-1 (Zero-Bloatware y Rendimiento de CPU):** El motor de escucha pasiva en segundo plano con el modelo `oye_akai.onnx` debe mantener un consumo promedio de CPU inferior al 1.0% (con picos instantáneos que no superen el 2.5%) sobre un procesador AMD Ryzen 5 5500.
- **RNF-2 (Cero Consumo de VRAM - Inferencia CPU):** El proceso de detección de la palabra clave no debe cargar ningún tensor ni asignar memoria en la GPU (0 MB VRAM consumidos en la NVIDIA GeForce RTX 2060). Toda la inferencia de OpenWakeWord y ONNX Runtime debe ejecutarse en el espacio de CPU.
- **RNF-3 (Latencia de Detección en Tiempo Real):** El tiempo transcurrido desde que el usuario finaliza la pronunciación de la palabra clave ("Oye Akai" o "Akai") hasta que el sistema emite el evento de despertar para abrir el dock no debe superar los **250 milisegundos**.
- **RNF-4 (Ligereza y Huella en Disco del Modelo):** El archivo exportado `models/oye_akai.onnx` debe tener un peso en disco inferior a **5 MB**, asegurando un inicio ultrarrápido al ser cargado por Python en menos de 500 ms.
- **RNF-5 (Tasa Ultrabaja de Falsos Positivos):** Con el umbral calibrado en **0.60**, el sistema debe registrar una tasa de falsos positivos inferior a 1 falsa activación por cada 10 horas de reproducción de audio multimedia variado (televisión, podcasts, música con voces en español e inglés).
- **RNF-6 (Manejo de Errores Silencioso):** Ninguna falla en el subsistema de audio o en la lectura del modelo ONNX debe provocar la aparición de cuadros de diálogo nativos del sistema operativo (Windows Message Box), respetando la directriz de tolerancia a fallos silenciosa de la constitución.

---

## Casos de uso (Flujos de interacción)

### Caso de Uso 1: Activación exitosa mediante locución formal ("Oye Akai")
1. Akai se encuentra en reposo absoluto en la bandeja del sistema (modo Standby, dock oculto, visualizador en 0 FPS).
2. El usuario dice de forma pausada o natural frente a su micrófono: *"Oye Akai, ¿qué temperatura hace hoy?"*.
3. El módulo de streaming de OpenWakeWord procesa la ventana acústica y calcula un score de confianza de 0.88 (superando holgadamente el umbral de 0.60).
4. El sistema emite inmediatamente el evento de despertar.
5. El dock compacto emerge fluidamente desde la barra de tareas en la esquina inferior derecha mostrando el visualizador 3D y el estado `[Escuchando...]`.
6. Akai captura el comando y procede a procesarlo según el flujo estándar.

### Caso de Uso 2: Activación exitosa mediante invocación directa ("Akai")
1. El usuario está navegando en el monitor principal y desea realizar una búsqueda sin decir la frase larga.
2. El usuario dice firmemente: *"Akai, busca el archivo de presupuestos"*.
3. El clasificador ONNX detecta el patrón fonético de "Akai" con una confianza de 0.74 (≥ 0.60).
4. El sistema activa el dock instantáneamente y la esfera 3D transiciona al tono rojo activo de escucha.
5. El sistema procesa la consulta de búsqueda mediante el pipeline habitual.

### Caso de Uso 3: Resistencia acústica ante fonemas adversariales y ruido ambiental
1. El usuario está mirando una película de animación donde mencionan al personaje *"Akira"* en reiteradas ocasiones, o escucha a alguien decir *"aquí cayó el vaso"*.
2. El micrófono capta la señal de audio de los altavoces de la habitación.
3. El modelo evalúa los fragmentos de audio contra las clases aprendidas con las muestras adversariales sintéticas y el dataset de 11 horas de televisión.
4. El score calculado oscila entre 0.05 y 0.38, sin alcanzar el umbral de 0.60 en ningún fotograma.
5. Akai permanece completamente en silencio e invisible en la barra de tareas, sin interrupciones visuales ni acústicas indeseadas.

### Caso de Uso 4: Provisión autónoma del modelo y purga de artefactos temporales
1. Se ejecuta el script desatendido de construcción y entrenamiento del modelo personalizado.
2. El script consulta y descarga `validation_set_features.npy` desde Hugging Face de forma silenciosa.
3. El script invoca Edge-TTS para generar en una carpeta temporal los audios sintéticos de "Oye Akai" y "Akai" a través de 14 voces neuronales con combinaciones de pitch (-10 Hz a +10 Hz) y velocidad (-15% a +15%).
4. El script genera las muestras adversariales sintéticas ("Oye Alexa", "Akira", "Aquí", etc.).
5. Se extraen los embeddings mediante el extractor acústico de OpenWakeWord y se entrena el clasificador binario.
6. El modelo final se serializa y exporta en `models/oye_akai.onnx`.
7. El sistema ejecuta una rutina de limpieza integral eliminando todos los archivos `.wav` generados y los datos temporales del disco, dejando únicamente el archivo ONNX en `models/`.

### Caso de Uso 5: Degradación defensiva ante ausencia o corrupción del modelo con alerta visual en UI
1. Por una eliminación accidental o error en el archivo, `models/oye_akai.onnx` no se encuentra en el directorio o su contenido está truncado.
2. El usuario inicia Akai.
3. `AudioEngine` detecta la imposibilidad de instanciar el clasificador personalizado.
4. El motor atrapa la excepción de forma silenciosa, escribe una advertencia en el archivo de registro local y activa de inmediato el modelo base `alexa`.
5. La UI de PyWebView recibe el aviso del estado degradado.
6. Al activarse mediante "Alexa", el dock compacto emerge sobre la bandeja del reloj y el módulo inferior de estado exhibe un texto en tono carmesí `#D60B0B` comunicando el modo de contingencia (ej. `"Alerta: Usando Alexa (oye_akai.onnx ausente)"`).
7. El usuario continúa utilizando todas las funciones del asistente mientras queda informado de la necesidad de reponer el modelo personalizado.

---

## Casos límite y contingencias

- **Corte de conexión a internet durante la descarga del dataset negativo o la síntesis TTS:** Si la red falla durante la descarga de `validation_set_features.npy` desde Hugging Face o en la síntesis de Edge-TTS, el generador debe abortar con un código de error controlado, reintentar con backoff exponencial o solicitar verificación de red, sin dejar archivos parcialmente escritos en `models/oye_akai.onnx`.
- **Incompatibilidad de runtime ONNX:** Si la versión local instalada de `onnxruntime` presenta discrepancias con los operadores del grafo exportado, el sistema debe caer limpiamente al Modo Fallback cargando `alexa` y notificando el fallo en la UI.
- **Entornos con ruido blanco o de ventilación elevado:** El pre-procesamiento de audio y el extractor de características deben mantener la estabilidad matemática sin saturar los embeddings ni disparar falsas detecciones prolongadas.
- **Interrupción prematura del proceso de entrenamiento (Ctrl+C o cierre de terminal):** El proceso debe atrapar señales de interrupción (`SIGINT`, `SIGTERM`) y garantizar la ejecución del bloque de limpieza para no dejar gigabytes de archivos de audio temporales en disco.

---

## Fuera de alcance
- **Grabación manual de voz por parte del usuario:** Queda explícitamente descartada cualquier interfaz gráfica, prompt de consola o asistente que solicite al usuario grabar muestras de su propia voz para entrenar el modelo.
- **Uso de aceleración por GPU (CUDA/DirectML) para la inferencia de la palabra clave:** La detección en streaming debe operar única y exclusivamente en CPU para mantener un uso de 0 MB de VRAM y no interferir con cargas gráficas (videojuegos, renderizado).
- **Personalización dinámica de palabras clave arbitrarias en tiempo de ejecución:** El sistema no soportará el cambio al vuelo a nombres distintos de "Oye Akai" y "Akai" sin un proceso previo de entrenamiento y exportación ONNX.
- **Identificación biométrica del locutor (Voiceprint):** El modelo detectará la presencia de la frase clave independientemente de quién la pronuncie, sin discriminar la identidad del hablante.

---

## Criterios de aceptación y finalización

1. **Existencia y validez del modelo:** El archivo `models/oye_akai.onnx` está generado, exportado y ubicado en su ruta oficial, con un peso menor a 5 MB y cargable por `openwakeword.model.Model`.
2. **Activación Dual comprobada:**
   - Al pronunciar "Oye Akai" con dicción normal, el sistema despierta y abre el dock en < 250 ms.
   - Al pronunciar "Akai" de forma aislada, el sistema despierta y abre el dock en < 250 ms.
3. **Resistencia a fonemas adversariales:** Locuciones como "Akira", "Aquí", "Caí", "Kai", "Oye Siri" u "Oye Alexa" no despiertan a Akai con el umbral fijado en 0.60.
4. **Verificación de Tolerancia a Fallos y Fallback:** Al renombrar temporalmente `models/oye_akai.onnx`, el sistema inicia sin crashear, responde a la palabra clave "alexa" y muestra la alerta sutil en rojo `#D60B0B` en el módulo de estado del dock de PyWebView.
5. **Zero-Bloatware:** El proceso de escucha de la palabra clave consume < 1.0% de CPU en reposo y 0 MB de VRAM en la GPU NVIDIA RTX 2060.
6. **Higiene de almacenamiento:** Tras la generación del dataset sintético y el entrenamiento, no queda ningún archivo `.wav` ni carpetas temporales de audio en el espacio de trabajo del proyecto.
