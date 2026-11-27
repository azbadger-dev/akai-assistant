# Tareas de Implementación — Spec 008: Reestructuración Modular de Interfaz y Visualizador Audio-Reactivo 3D

- [x] **T1. Contrato de 60 caracteres y truncamiento defensivo en backend.** RF-7, RF-8, RNF-5
  - Actualizar `build_system_prompt()` en `src/backend/antigravity_daemon.py` imponiendo la restricción estricta de 60 caracteres máximos para `texto_orbe`.
  - Implementar en `src/backend/core.py` el truncamiento defensivo a 60 caracteres (con elipsis a los 57 caracteres) antes de emitir la instrucción a la interfaz gráfica.
  - Hecho cuando: ante respuestas largas emitidas por el LLM, el campo `texto_orbe` llega al frontend con un máximo estricto de 60 caracteres y elipsis final, sin generar excepciones ni deformaciones en las estructuras de datos.

- [x] **T2. Arquitectura de doble ventana PyWebView y posicionamiento Win32.** RF-1, RF-2, RF-3, RF-4, RF-27, RF-31, RNF-1, RNF-4
  - Reemplazar en `src/backend/core.py` la ventana única fullscreen por la inicialización coordinada de doble ventana: `dock_window` y `expanded_window` con `frameless=True`, `on_top=True`, `transparent=True`, `easy_drag=False`.
  - Implementar el cálculo de geometría del área de trabajo mediante la API Win32 `SystemParametersInfoW(SPI_GETWORKAREA)` para posicionar `dock_window` fijada sobre el reloj de la barra de tareas.
  - Implementar el inicio oculto en modo Standby y el manejador de cierre de emergencia inmediato al pulsar la tecla `Escape`.
  - Hecho cuando: Akai inicia con sus ventanas ocultas; al mostrarse, el dock compacto se ubica exactamente sobre el reloj de Windows en la esquina inferior derecha; el usuario puede hacer clic en cualquier parte externa del escritorio sin que Akai robe el foco o bloquee eventos, y presionar `Escape` cierra la aplicación en cascada.

- [x] **T3. Estructura HTML y tokens CSS Smoked Glassmorphism del Dock Compacto.** RF-5, RF-6, RF-7, RF-8, RF-9, RF-10, RF-11, RNF-2, RNF-5
  - Reestructurar `src/frontend/index.html` y `src/frontend/styles.css` con el layout de grilla 2x2 para el dock: celda superior derecha para visualizador (`~210×210 px`), celda inferior derecha para estado (`~210×85 px`), y panel izquierdo condicional para previsualizador (`~260×307 px`).
  - Aplicar los tokens de diseño Smoked Glassmorphism: fondo `rgba(8, 4, 6, 0.82)`, desenfoque `backdrop-filter: blur(18px)`, viñeta de contraste interno, bordes carmesí `1px solid rgba(255, 60, 60, 0.22)` y sombras profundas con resplandor.
  - Implementar en el previsualizador compacto el recorte estricto (`overflow: hidden`), el desvanecimiento gradual con `mask-image` (fade-out inferior y derecho) y el botón de expansión `↖` en la esquina superior izquierda.
  - Hecho cuando: el dock compacto se renderiza con vidrio ahumado translúcido; la columna derecha mantiene fijas sus dimensiones de 210×210 px y 210×85 px sin desbordarse ante ningún texto, y el previsualizador izquierdo muestra fade-out suave sin barras de scroll.

- [x] **T4. Integración del Visualizador 3D Three.js y WebGL en el Dock.** RF-20, RF-21, RNF-1, RNF-2
  - Crear el módulo `src/frontend/visualizer.js` integrando Three.js con lienzo transparente (`alpha: true`), esfera icosaédrica (radio 4, detalle 20), núcleo oscuro, wireframe neón, puntos en vértices, campo de 1200 partículas de polvo estelar y UnrealBloomPass.
  - Configurar cámara estática y eliminar controles de ratón OrbitControls para evitar paneo o zoom interactivo.
  - Hecho cuando: el contenedor de 210×210 px renderiza a 60 FPS estables una esfera 3D lisa y translúcida con partículas envolventes sobre el vidrio ahumado, sin controles de ratón ni distorsiones de aspecto.

- [x] **T5. Pipeline de Audio TTS en Frontend y Reactividad Exclusiva de Voz.** RF-24, RF-26, RNF-4
  - Configurar en `core.py` la variable de entorno `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--autoplay-policy=no-user-gesture-required"` para permitir la reproducción programática de audio en WebView2.
  - Modificar el flujo de TTS en `core.py`: enviar el audio sintetizado por Edge-TTS en Base64 al frontend mediante `playAkaiVoice(b64Audio)` y recibir la notificación de finalización con `api.on_tts_finished()`.
  - Conectar en `app.js` un elemento `<audio>` con Web Audio API (`AudioContext` + `AnalyserNode`) e implementar en `visualizer.js` la deformación Simplex 3D en tiempo real guiada por frecuencias `bass` y `mid`, modulando el brillo de crestas según la amplitud de la voz.
  - Implementar barge-in: si se invoca Wake Word o reposo mientras Akai habla, detener de inmediato la reproducción con `stopAkaiVoice()`.
  - Hecho cuando: al hablar Akai, la esfera se deforma armónicamente al compás de su voz y brilla en sus crestas; al terminar la locución, la esfera regresa a redondez suave; ruidos de micrófono o sonidos de Windows no provocan ninguna deformación en la esfera, y al interrumpirla la voz se corta de inmediato.

- [x] **T6. Máquina de Estados Cromática y Cinemática del Visualizador 3D.** RF-21, RF-22, RF-23, RF-25, RNF-3
  - Implementar en `visualizer.js` la máquina de estados lumínicos y de rotación:
    - `WAITING`: esfera 100% lisa, rotación lenta, blanco platino (`rgb(255,255,255)` a `rgb(235,215,220)`).
    - `LISTENING`: esfera 100% lisa, rotación suave, transición fluida a rojo carmesí (`rgb(255,200,200)` a `rgb(255,0,0)`).
    - `THINKING`: rotación acelerada, pulso rítmico de bloom y saturación carmesí intensa.
    - `SPEAKING`: deformación Simplex 3D reactiva y resplandor dinámico en crestas.
    - Transición post-habla: retorno suave a redondez regular y transición cromática a blanco platino (si `espera_respuesta: false`) o permanencia en rojo (si `espera_respuesta: true`).
  - Hecho cuando: la esfera cambia fluidamente a rojo al escuchar "Oye Akai", acelera su giro durante el pensamiento, se deforma durante la voz y regresa suavemente al color blanco platino de espera pasiva tras culminar la respuesta.

- [x] **T7. Implementación de la Ventana Grande Desplegada y Renderizado Markdown.** RF-12, RF-13, RF-14, RNF-2
  - Crear `src/frontend/expanded.html`, `expanded.css` y `expanded.js` con proporción ~16:10 / 16:9 (`~860×520 px`), sin barra de título nativa.
  - Implementar en la esquina superior izquierda el botón de colapso `↘` y el tirador de arrastre `• • •`.
  - Implementar el renderizado completo de Markdown (títulos, negritas, listas de tarjetas numeradas, bloques de código con header de lenguaje y scrollbar carmesí no invasiva).
  - Coordinar con `dock_window`: al presionar `↖` en el previsualizador compacto, ocultar el previsualizador del dock y mostrar la Ventana Grande; al presionar `↘`, ocultar la Ventana Grande y restaurar el previsualizador en el dock.
  - Hecho cuando: al pulsar `↖` en el dock se abre la Ventana Grande mostrando la información completa formateada en Markdown con scrollbar estilizada y controles en la esquina superior izquierda, mientras el dock inferior derecho conserva la columna derecha activa.

- [x] **T8. Arrastre Nativo Win32, Redimensionamiento y Memoria Espacial de Sesión.** RF-15, RF-16, RF-17, RF-18, RF-19
  - Implementar en `core.py` la función API `start_drag_expanded()` que ejecuta `ReleaseCapture()` y `SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)` invocada exclusivamente al hacer clic sostenido sobre el tirador `• • •`.
  - Implementar bordes perimetrales de redimensionamiento con cursores CSS estándar y redimensionamiento nativo en los márgenes de la Ventana Grande.
  - Implementar en Python el almacenamiento en memoria de sesión de la última posición `(x, y)` y dimensiones `(width, height)` de la Ventana Grande al colapsar (`↘`), restaurándolas al expandir (`↖`) durante la misma sesión.
  - Implementar la persistencia de contenido ante nuevas consultas: si una consulta no incluye `modulo_izquierdo`, la Ventana Grande mantiene intacto el texto previo; si incluye nuevo contenido, se actualiza en caliente sin cerrarse.
  - Hecho cuando: la Ventana Grande solo puede moverse arrastrando el tirador `• • •`, puede redimensionarse desde sus bordes perimetrales, reaparece en la misma coordenada y tamaño dentro de la sesión al colapsar y volver a abrirse, y actualiza su contenido sin cerrarse ante nuevas preguntas.

- [x] **T9. Animaciones de Ciclo de Vida, Entrada/Salida de Barra de Tareas y Comandos Standby.** RF-27, RF-28, RF-29, RF-30, RNF-1, RNF-3
  - Implementar animaciones CSS de emergencia vertical ascendente desde la barra de tareas (`translateY(100%)` a `translateY(0)`) en 300 ms al despertar con "Oye Akai".
  - Asegurar la permanencia indefinida Always-On-Top tras culminar la respuesta hablada sin temporizadores de ocultamiento automático.
  - Implementar la detección de comandos verbales de reposo (`"stand by"`, `"descansa"`, `"modo de espera"`, `"ocúltate"`, `"salir"`) ejecutando la animación de colapso vertical descendente hacia la barra de tareas en todos los módulos visibles.
  - Detener por completo el bucle `requestAnimationFrame` de Three.js al entrar en modo Standby (0 FPS, ~0% de CPU).
  - Hecho cuando: el dock emerge con animación fluida desde la barra de tareas al detectar el Wake Word, permanece visible indefinidamente en espera pasiva, y al decir "Akai, descansa" la interfaz se contrae hacia la barra de tareas y el consumo gráfico cae a 0 FPS.

- [x] **T10. Integración Final E2E, Regresión y Limpieza Zero-Bloatware.** RF-1 a RF-31, RNF-1 a RNF-5
  - Ejecutar verificación integral de todos los flujos de interacción: comandos cortos, respuestas con tarjetas/código, expansión/colapso, memoria espacial de sesión, comandos de standby e interrupción por barge-in.
  - Validar que no existan fugas de memoria en Web Audio ni acumulación de procesos zombi.
  - Eliminar cualquier archivo temporal de depuración en la raíz o carpetas del proyecto, asegurando un repositorio limpio e inmaculado.
  - Hecho cuando: la aplicación supera exitosamente todos los puntos de la planilla `testing-checklist.md`, la consola de backend y de frontend operan limpias sin errores no capturados, y el repositorio cumple la directiva de limpieza absoluta.
