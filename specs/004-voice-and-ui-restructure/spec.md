# Spec 004: Reestructuración de Voz e Interfaz (Voice and UI Restructure)

## Motivación y Contexto
Actualmente, Akai requiere una separación clara entre el texto que se le muestra al usuario y el texto que es pronunciado mediante síntesis de voz. Adicionalmente, la experiencia de usuario debe ser más orgánica e interactiva, similar a las interfaces conversacionales modernas, y debe permitir la interrupción de las respuestas si el usuario necesita intervenir rápidamente. Esta especificación define la reestructuración de la salida del LLM y las mejoras en la interfaz de usuario e interacción de voz para satisfacer estas necesidades.

## Requerimientos Funcionales (RF)

*   **RF1: Separación de la Salida del LLM (Nueva Estructura JSON).** El sistema debe solicitar y procesar respuestas del LLM estructuradas en un formato JSON con exactamente 4 campos obligatorios:
    *   `voz`: Texto conversacional, natural y directo que será leído por el motor TTS. No debe mostrarse visualmente en la interfaz.
    *   `texto_orbe`: Texto breve (ej. una pregunta clave, o estado de la conversación) que se mostrará justo debajo del orbe visualizador en la interfaz.
    *   `modulo_izquierdo`: Contenido detallado, código o información extensa en formato Markdown que se mostrará en el panel izquierdo de la interfaz.
    *   `espera_respuesta`: Indicador booleano que determina si el sistema debe reactivar el micrófono automáticamente tras finalizar su respuesta, esperando una nueva entrada del usuario.
*   **RF2: Motor de Síntesis de Voz (TTS).** El sistema utilizará `edge-tts` para la generación de voz neuronal en la nube, procesando y reproduciendo el contenido del campo `voz`.
*   **RF3: Interrupción de Audio (Barge-in).** Si el asistente está reproduciendo audio (hablando mediante TTS) y el usuario pronuncia la Wake Word ("Oye Akai"), el sistema debe detener inmediatamente la reproducción del audio actual y ponerse en estado de escucha activa.
*   **RF4: Efecto de Escritura (Typewriter Effect).** El contenido del `modulo_izquierdo` debe renderizarse de forma progresiva en la interfaz visual, simulando el efecto de una máquina de escribir en tiempo real (apareciendo gradualmente), en lugar de cargarse de golpe.

## Requerimientos No Funcionales (RNF)

*   **RNF1: Rendimiento y "Zero-Bloatware".** La implementación del efecto de máquina de escribir en el frontend debe realizarse única y exclusivamente con JavaScript puro (Vanilla JS). Queda estrictamente prohibido el uso de librerías de animación o frameworks pesados.
*   **RNF2: Latencia de Interrupción.** La cancelación del audio tras la detección de la Wake Word debe ocurrir en tiempo real sin demoras perceptibles o bloqueos de la interfaz (manejo asíncrono en Python).
*   **RNF3: Experiencia Fluida.** El renderizado del Markdown junto con el efecto de escritura no debe bloquear el hilo principal de la interfaz ni interferir con las animaciones del orbe visualizador.

## Casos de Uso (Flujo de interacción)

### Caso de Uso 1: Respuesta Larga con Código
1. El usuario pide "Escribe un script en Python para leer archivos JSON".
2. El sistema envía el prompt y recibe el JSON del LLM.
3. El TTS comienza a leer el campo `voz` (ej. "Claro, aquí tienes el script...").
4. El campo `texto_orbe` muestra "Generando script en Python..." debajo del orbe.
5. El panel izquierdo comienza a mostrar el código Markdown (campo `modulo_izquierdo`) gradualmente usando el efecto de máquina de escribir.
6. El micrófono se apaga o se queda esperando según el campo `espera_respuesta`.

### Caso de Uso 2: Interrupción (Barge-in) por parte del usuario
1. El asistente comienza a responder con una explicación muy larga, reproduciendo el TTS.
2. A mitad de la explicación, el usuario dice la Wake Word "Oye Akai".
3. El sistema cancela la reproducción de audio inmediatamente, quedando en silencio.
4. El sistema se pone en estado de escucha activa (el orbe indica que está escuchando) esperando la nueva instrucción del usuario.
