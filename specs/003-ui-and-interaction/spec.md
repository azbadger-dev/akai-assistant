# Especificación 003: Reestructuración de la UI y Modo de Interacción

## 1. Motivación y Contexto
Akai necesita una experiencia de usuario más refinada en la que la interfaz gráfica sea menos intrusiva en estado de reposo, proporcione retroalimentación clara de los estados del micrófono, y sea capaz de mostrar información estructurada (como listados de archivos) sin que la animación del orbe obstaculice la vista. Además, la interacción de ida y vuelta requiere comunicación precisa con el LLM (usando JSON) y ventanas de escucha dinámicas para evitar cortes abruptos durante el dictado o interacciones.

## 2. Requerimientos Funcionales (RF)

*   **RF-003.1: Ocultar DevTools:** La ventana de Microsoft Edge DevTools debe estar deshabilitada o permanecer completamente oculta al inicializar la ventana de PyWebView en modo producción/uso normal.
*   **RF-003.2: Modo Stand-By (Cierre Visual):** Al procesar comandos verbales como "cerrar", "descansar" o "stand by", Akai debe ocultar su ventana gráfica (PyWebView) manteniéndose invisible. El proceso de fondo y el motor de detección de la Wake Word deben seguir activos.
*   **RF-003.3: Feedback Visual del Micrófono (Timeouts):** Si la ventana de escucha se cierra por inactividad (timeout), el orbe debe cambiar su animación (ej. detener la "respiración") y/o cambiar de color sutilmente, y el texto en pantalla debe actualizarse a un mensaje como "Esperando llamado...".
*   **RF-003.4: Timeouts de Escucha Dinámicos:**
    *   Al activarse por Wake Word o "auto-mic", Akai debe esperar hasta 10 segundos iniciales para que el usuario empiece a hablar.
    *   Una vez que se detecta inicio de habla (VAD), el sistema esperará un máximo de 4 segundos de silencio (pausa) antes de considerar que el usuario terminó de hablar y proceder a procesar la entrada.
*   **RF-003.5: Animación Dinámica de la Interfaz (División de UI):**
    *   **Estado inicial/Conversación simple:** El orbe animado se encuentra centrado en la pantalla.
    *   **Resultados Activos:** Si la respuesta contiene listas o datos complejos, el orbe debe deslizarse fluidamente hacia el lado derecho de la pantalla, dando paso a un "Módulo Izquierdo" que muestra la información.
    *   **Persistencia:** El módulo izquierdo mantendrá su información visible en pantalla hasta que sea reemplazado por una nueva solicitud o el sistema entre en Stand-By.
*   **RF-003.6: Respuesta Estricta del LLM en JSON:** Toda respuesta procesada por el LLM debe cumplir con un formato JSON estructurado que incluya las siguientes claves mínimas (o similares adaptadas al esquema final):
    *   `"habla"`: El texto que el motor TTS debe pronunciar.
    *   `"espera_respuesta"`: (booleano) Indica si el asistente requiere información adicional del usuario.
    *   `"modulo_izquierdo"`: (opcional) Contenido HTML, Markdown o estructurado para renderizar en el panel lateral.
*   **RF-003.7: Auto-Mic (Follow-up):** Si el LLM devuelve `"espera_respuesta": true`, Akai debe reabrir automáticamente el micrófono al terminar de hablar, permitiendo al usuario continuar la interacción sin necesidad de repetir la Wake Word.
*   **RF-003.8: Listados 1-based (Módulo Izquierdo):** Para facilitar la selección por voz, cualquier lista mostrada en el módulo izquierdo (ej. archivos encontrados) se enumerará comenzando desde 1. Internamente, el backend realizará la conversión (0-based) si se requiere para manipular arreglos.

## 3. Requerimientos No Funcionales (RNF)

*   **RNF-003.1: Zero-Bloatware y Rendimiento:** La lógica de timeouts dinámicos y la lectura de respuestas JSON no deben bloquear el hilo principal (usar `asyncio`). El movimiento del orbe hacia la derecha debe aprovechar animaciones CSS por hardware (`transform: translateX()`) para mantener un bajo consumo de CPU/GPU.
*   **RNF-003.2: Estilo Visual (Glassmorphism):** El módulo izquierdo debe adherirse al diseño de Akai: bordes redondeados, fondo oscuro/glassmorphism, tipografía clara (blanca/platino), sin librerías externas de CSS.
*   **RNF-003.3: Robustez en el Parseo JSON:** El sistema debe prever que el LLM devuelva un JSON mal formado; si falla el parseo, se debe recurrir al manejo de excepciones silencioso y registrar un error interno sin romper la UI.

## 4. Casos de Uso (Flujo de Interacción)

**Caso de Uso 1: Búsqueda con Follow-up**
1. Usuario dice: "Oye Akai, busca el archivo proyecto final".
2. Akai se activa, el orbe respira. El usuario termina de hablar.
3. El LLM devuelve JSON donde `"espera_respuesta": true` y `"modulo_izquierdo"` contiene una lista de archivos.
4. El orbe se desliza a la derecha. Aparece el módulo izquierdo con la lista 1 al 5. Akai dice: "Encontré 5 archivos, ¿cuál deseas abrir?".
5. El micrófono se activa automáticamente (Auto-Mic).
6. Usuario dice: "El número 2".
7. Akai procesa y abre el archivo.

**Caso de Uso 2: Inactividad y Stand-By**
1. Akai está en auto-mic (esperando respuesta).
2. Pasan 10 segundos y el usuario no habla.
3. El micrófono hace timeout. El orbe detiene su pulsación y muestra "Esperando llamado...".
4. Usuario dice: "Oye Akai, ciérrate".
5. PyWebView oculta la ventana, regresando al escritorio despejado. El proceso sigue escuchando "Oye Akai".
