# Planilla de Testing (Checklist QA) — Spec 008

Esta planilla de pruebas exhaustiva define los casos de prueba manuales y funcionales para el Agente Tester (`sdd-qa`). Cada punto debe ser validado ejecutando la aplicación en el entorno real de Windows y marcando la casilla correspondiente (`- [x]`) únicamente si cumple el criterio exacto de "Pasa".

---

## 1. Disposición General, Capas y Comportamiento de Ventana (RF-1 a RF-4, RF-27, RF-31)

- [x] **TC-01: Estado Inicial en Standby al Iniciar Aplicación (RF-27)**
  - *Procedimiento:* Iniciar Akai ejecutando `python src/backend/core.py`.
  - *Criterio Pasa:* La aplicación arranca en segundo plano. No aparece ninguna ventana ni widget visible en pantalla. En la consola se confirma que OpenWakeWord está escuchando.

- [x] **TC-02: Comportamiento Always-On-Top No Bloqueante (RF-1, RF-2)**
  - *Procedimiento:* Despertar a Akai con "Oye Akai" (o la palabra clave configurada). Abrir o seleccionar una ventana externa de fondo (ej. Bloc de Notas, VS Code, navegador Chrome o juego en ventana). Hacer clic en diferentes zonas del escritorio fuera de los módulos de Akai.
  - *Criterio Pasa:* Los módulos de Akai permanecen siempre en el plano visual superior (por encima de las otras ventanas). El usuario puede hacer clic, seleccionar texto y cambiar de aplicaciones libremente sin que Akai capture clics fuera de sus módulos translúcidos visibles.

- [x] **TC-03: Posicionamiento Fijo sobre el Reloj de la Barra de Tareas (RF-3)**
  - *Procedimiento:* Observar la posición del dock compacto al emerger.
  - *Criterio Pasa:* El dock compacto se sitúa exactamente en la esquina inferior derecha del monitor, inmediatamente por encima del área de la bandeja del sistema y del reloj de Windows, respetando la barra de tareas sin taparla.

- [x] **TC-04: Inmovilidad Estricta del Dock Compacto (RF-4)**
  - *Procedimiento:* Intentar hacer clic y arrastrar sobre cualquier parte del dock compacto (visualizador 3D, caja de estado o previsualizador izquierdo).
  - *Criterio Pasa:* El dock compacto permanece 100% inmóvil en su coordenada base; no admite arrastre ni cambio de posición.

- [x] **TC-05: Cierre de Emergencia con Tecla Escape (RF-31)**
  - *Procedimiento:* Con Akai visible (en dock compacto o con ventana grande abierta), presionar la tecla física `Escape` en el teclado.
  - *Criterio Pasa:* Todas las ventanas de Akai se cierran de forma instantánea y los subprocesos de Python y motores en segundo plano se detienen limpiamente sin dejar procesos zombi.

---

## 2. Estructura Modular del Dock Compacto y Dimensiones (RF-5 a RF-11, RNF-2, RNF-5)

- [x] **TC-06: Modo Solo Columna Derecha ante Respuestas Cortas (RF-5, RF-6, RF-7)**
  - *Procedimiento:* Formular una pregunta breve (ej. "¿Qué hora es?" o "¿Cómo estás?").
  - *Criterio Pasa:* Al no existir `modulo_izquierdo`, se muestra únicamente la columna derecha del dock. La celda superior contiene el visualizador 3D en un encuadre cuadrado fijo de `~210×210 px` sin controles de ratón; la celda inferior muestra el estado en una caja fija de `~210×85 px` separada por `~12 px`.

- [x] **TC-07: Contrato Estricto y Truncamiento de 60 Caracteres en `texto_orbe` (RF-8, RNF-5)**
  - *Procedimiento:* Realizar una consulta compleja o forzar una respuesta con texto explicativo largo en `texto_orbe`.
  - *Criterio Pasa:* El texto dentro del módulo inferior se trunca estrictamente a un máximo de 60 caracteres (terminando en `...`), la caja mantiene inalteradas sus dimensiones de `~210×85 px`, y no se produce desbordamiento (overflow) ni deformación en la grilla.

- [x] **TC-08: Despliegue del Previsualizador Izquierdo Compacto (RF-9)**
  - *Procedimiento:* Solicitar una consulta estructurada (ej. "Lista 3 lenguajes de programación" o "Busca archivos PDF").
  - *Criterio Pasa:* Se despliega la columna izquierda del dock con dimensiones de `~260×307 px`, abarcando exactamente la altura combinada de la columna derecha (210 px + 12 px + 85 px).

- [x] **TC-09: Recorte y Desvanecimiento Fade-Out sin Scrollbars en Previsualizador (RF-10)**
  - *Procedimiento:* Examinar el previsualizador compacto con un texto largo de varias líneas.
  - *Criterio Pasa:* El previsualizador aplica recorte estricto (`overflow: hidden`), no muestra ninguna barra de desplazamiento y presenta un degradado visual de desvanecimiento (fade-out) en el borde inferior y borde derecho.

- [x] **TC-10: Presencia del Botón de Expansión `↖` (RF-11)**
  - *Procedimiento:* Comprobar la esquina superior izquierda del previsualizador compacto.
  - *Criterio Pasa:* Se muestra un botón minimalista con el icono `↖`, con acabado de vidrio ahumado y respuesta visual al pasar el cursor (hover carmesí).

---

## 3. Modo Ventana Grande Desplegada y Memoria Espacial (RF-12 a RF-19)

- [x] **TC-11: Transición a Ventana Grande al Pulsar Expansión (RF-12)**
  - *Procedimiento:* Hacer clic sobre el botón de expansión (`↖`) del previsualizador compacto.
  - *Criterio Pasa:* El previsualizador del dock compacto se oculta de inmediato y se abre la Ventana Grande Flotante con formato apaisado (`~860×520 px`). La columna derecha del dock (visualizador 3D y estado) permanece visible y fija en la esquina inferior derecha.

- [x] **TC-12: Renderizado Completo de Markdown y Barra de Scroll (RF-13)**
  - *Procedimiento:* Verificar en la Ventana Grande el contenido de una respuesta estructurada que incluya negritas, listas con viñetas, tarjetas numeradas (`[1]`, `[2]`) y bloques de código.
  - *Criterio Pasa:* Todos los elementos de Markdown se visualizan correctamente estructurados, los bloques de código tienen tipografía monoespaciada con etiqueta de lenguaje, y se puede desplazar verticalmente mediante una barra de scroll estilizada translúcida carmesí.

- [x] **TC-13: Controles Exclusivos en Esquina Superior Izquierda (RF-14)**
  - *Procedimiento:* Inspeccionar los bordes y cabecera de la Ventana Grande.
  - *Criterio Pasa:* La ventana carece por completo de la barra de título nativa de Windows y botones estándar de minimizar/maximizar/cerrar. En su esquina superior izquierda presenta únicamente el botón de colapso `↘` seguido inmediatamente por el tirador de arrastre de tres puntos (`• • •`).

- [x] **TC-14: Arrastre Exclusivo desde el Tirador `• • •` (RF-15)**
  - *Procedimiento:* 
    1. Intentar arrastrar la Ventana Grande haciendo clic sostenido sobre el texto, el fondo o un bloque de código.
    2. Hacer clic sostenido y mover el cursor sobre el tirador de tres puntos (`• • •`).
  - *Criterio Pasa:* Al hacer clic en el texto o fondo no se mueve la ventana (permite seleccionar texto). Al arrastrar desde `• • •`, la Ventana Grande se traslada fluidamente con el cursor por la pantalla, mientras el dock inferior derecho permanece totalmente inmóvil.

- [x] **TC-15: Redimensionamiento Manual por Bordes Perimetrales (RF-16)**
  - *Procedimiento:* Posicionar el cursor sobre los bordes y esquinas de la Ventana Grande y arrastrar hacia adentro y hacia afuera.
  - *Criterio Pasa:* El cursor del ratón cambia a los iconos de redimensionamiento (`↔`, `↕`, `⤢`) y la ventana se redimensiona suavemente adaptando el ancho y alto del contenedor.

- [x] **TC-16: Colapso y Restauración de Previsualizador Compacto (RF-17)**
  - *Procedimiento:* Hacer clic sobre el botón de colapso (`↘`) en la esquina superior izquierda de la Ventana Grande.
  - *Criterio Pasa:* La Ventana Grande se cierra y de inmediato se restaura el previsualizador compacto en el dock de la esquina inferior derecha con su contenido previo intacto.

- [x] **TC-17: Memoria Espacial de Posición y Tamaño en Sesión Activa (RF-18)**
  - *Procedimiento:* Trasladar la Ventana Grande a una posición arbitraria (ej. centro o izquierda del monitor), cambiar su tamaño arrastrando un borde, pulsar el botón de colapso (`↘`) y luego pulsar nuevamente el botón de expansión (`↖`) en el dock.
  - *Criterio Pasa:* La Ventana Grande se reabre exactamente en las mismas coordenadas y con el mismo tamaño personalizado que tenía antes de colapsar.

- [x] **TC-18: Consulta Nueva con Ventana Grande Abierta — Con `modulo_izquierdo` (RF-19a)**
  - *Procedimiento:* Con la Ventana Grande abierta, decir "Oye Akai" y solicitar otra lista o consulta estructurada.
  - *Criterio Pasa:* La Ventana Grande permanece abierta en su posición y dimensiones actuales, y su contenido textual se actualiza en caliente con la nueva información.

- [x] **TC-19: Consulta Nueva con Ventana Grande Abierta — Sin `modulo_izquierdo` (RF-19b)**
  - *Procedimiento:* Con la Ventana Grande abierta conteniendo una lista, formular una pregunta simple de voz pura (ej. "¿Cuánto es 5 por 5?").
  - *Criterio Pasa:* Akai responde verbalmente y actualiza el texto del orbe en el dock, pero la Ventana Grande permanece abierta manteniendo visible el contenido estructurado previo, sin cerrarse ni quedar en blanco.

---

## 4. Visualizador 3D y Audio-Reactividad Exclusiva a la Voz de Akai (RF-20 a RF-26, RNF-1)

- [x] **TC-20: Apariencia Gráfica de la Esfera 3D y Transparencia WebGL (RF-20, RNF-2)**
  - *Procedimiento:* Observar el lienzo 3D en el contenedor de 210×210 px.
  - *Criterio Pasa:* Se renderiza una esfera icosaédrica con núcleo oscuro, wireframe neón, puntos de brillo en vértices, campo de partículas de polvo estelar y resplandor UnrealBloomPass sobre fondo translúcido con canal alfa transparente (`alpha: true`), sin bordes sólidos ni controles de cámara interactivos.

- [x] **TC-21: Estado Cromático `WAITING` en Espera Pasiva (RF-21)**
  - *Procedimiento:* Observar la esfera cuando Akai está visible en reposo esperando el Wake Word (tras completar una respuesta con `espera_respuesta: false`).
  - *Criterio Pasa:* La esfera permanece 100% redonda y lisa, con rotación lenta y suave, modulando sus colores a tonos blanco platino pálido (`rgb(255,255,255)` hacia `rgb(235,215,220)`) y partículas platino suaves.

- [x] **TC-22: Estado Cromático `LISTENING` en Escucha Activa (RF-22)**
  - *Procedimiento:* Decir "Oye Akai" (o activarse la escucha automática).
  - *Criterio Pasa:* El texto de estado cambia a `Escuchando...` y la esfera transiciona fluidamente (manteniéndose 100% redonda) hacia sus tonos rojos carmesí activos (`rgb(255,200,200)` a `rgb(255,0,0)`).

- [x] **TC-23: Estado `THINKING` de Procesamiento Acelerado (RF-23)**
  - *Procedimiento:* Formular una consulta que requiera procesamiento o ejecución de herramientas (ej. Everything, PowerShell).
  - *Criterio Pasa:* Mientras el estado muestra `[Pensando...]` o streaming de herramientas, la esfera permanece 100% redonda pero acelera perceptiblemente su velocidad de rotación, intensifica los tonos rojos y emite un pulso rítmico de resplandor (bloom).

- [x] **TC-24: Deformación Simplex 3D Reactiva al Habla de Akai (RF-24)**
  - *Procedimiento:* Observar la esfera mientras Akai reproduce su voz sintetizada TTS.
  - *Criterio Pasa:* La esfera se deforma armónicamente en tiempo real mediante ruido Simplex 3D al ritmo de los graves y medios de la voz, y las crestas de la malla brillan con mayor intensidad en proporción directa al volumen de la locución.

- [x] **TC-25: Retorno Suave Post-Habla y Transición según `espera_respuesta` (RF-25)**
  - *Procedimiento:* 
    1. Realizar una consulta con `espera_respuesta: false` (consulta estándar).
    2. Realizar una acción que requiera confirmación verbal con `espera_respuesta: true` (ej. borrado seguro).
  - *Criterio Pasa:* En ambos casos la esfera recupera suavemente su redondez regular. En el caso 1, transiciona al color blanco platino de espera pasiva; en el caso 2, permanece en rojo carmesí de escucha activa.

- [x] **TC-26: Aislamiento Acústico — Indiferencia al Micrófono y Audio del Sistema (RF-26)**
  - *Procedimiento:* Con Akai visible en pantalla en estado `WAITING` o `LISTENING`, reproducir música en Windows (Spotify / YouTube) y hablar por el micrófono.
  - *Criterio Pasa:* La esfera 3D permanece 100% redonda y no reacciona en absoluto ante la música de Windows ni ante la voz del usuario capturada por el micrófono. Solo se deforma cuando suena la voz de Akai.

- [x] **TC-27: Consumo de CPU Zero-Bloatware y Rendimiento 60 FPS (RNF-1)**
  - *Procedimiento:* Abrir el Administrador de Tareas de Windows / Monitor de Recursos. Medir FPS y uso de CPU en modo visible activo y en modo Standby.
  - *Criterio Pasa:* Durante la visualización activa mantiene ~60 FPS estables. Al pasar a modo Standby (oculta), el bucle `requestAnimationFrame` se cancela por completo (0 FPS) y el consumo de CPU de la GPU/CPU se sitúa en ~0%.

---

## 5. Ciclo de Vida, Animaciones y Comandos de Standby (RF-28 a RF-30, RNF-3)

- [x] **TC-28: Animación de Emergencia desde la Barra de Tareas (RF-28, RNF-3)**
  - *Procedimiento:* Con Akai en modo Standby, pronunciar la palabra de activación "Oye Akai".
  - *Criterio Pasa:* Los módulos del dock compacto ascienden verticalmente desde la barra de tareas con una animación fluida en un tiempo de 250 ms a 400 ms con aceleración suave.

- [x] **TC-29: Permanencia Indefinida Always-On-Top tras Responder (RF-29)**
  - *Procedimiento:* Realizar una consulta y esperar sin hablar durante 30 segundos o más.
  - *Criterio Pasa:* Akai no se oculta por inactividad. Permanece visible Always-On-Top en la esquina inferior derecha en estado de espera pasiva blanco platino.

- [x] **TC-30: Comandos Verbales de Reposo y Animación de Colapso (RF-30, RNF-3)**
  - *Procedimiento:* Decir verbalmente "Akai, descansa" (o "stand by", "modo de espera", "ocúltate", "salir").
  - *Criterio Pasa:* Todos los módulos visibles (incluyendo la Ventana Grande si estuviese desplegada) se contraen verticalmente hacia la barra de tareas en una animación descendente de 250 ms a 400 ms hasta desvanecerse por completo, retornando al modo Standby.

- [x] **TC-31: Interrupción por Voz (Barge-In) mientras Akai Habla**
  - *Procedimiento:* Mientras Akai está reproduciendo una respuesta hablada larga, decir en voz alta "Oye Akai" o "Stand by".
  - *Criterio Pasa:* La reproducción de voz de Akai se interrumpe de inmediato, la esfera detiene su deformación acústica al instante y el sistema pasa al nuevo estado solicitado sin traslape de audios.

---

## 6. Pruebas de Estrés, Concurrencia y Resiliencia a Fallos

- [x] **TC-32: Desconexión de Red / Falla del Servicio LLM o TTS**
  - *Procedimiento:* Desconectar el adaptador de red Wi-Fi/Ethernet y realizar una consulta.
  - *Criterio Pasa:* Akai no congela la pantalla ni emite ventanas de error del sistema operativo. Registra el incidente en `logs/akai.log` y muestra un estado sutil `#D60B0B` o retorna a reposo pasivo sin bloquear el puntero.

- [x] **TC-33: Timeout de Micrófono tras Despertar**
  - *Procedimiento:* Decir "Oye Akai" y guardar silencio total durante más de 10 segundos.
  - *Criterio Pasa:* Se activa el feedback de timeout sutil sin desbordar los contenedores y el asistente vuelve a estado de reposo pasivo sin excepciones.

- [x] **TC-34: Colapso a Standby mientras se Arrastra o Redimensiona la Ventana Grande**
  - *Procedimiento:* Mantener presionado el botón del ratón sobre el tirador `• • •` o un borde perimetral de la Ventana Grande y emitir verbalmente "descansa".
  - *Criterio Pasa:* La operación de arrastre/redimensionamiento se cancela limpiamente y la interfaz ejecuta la animación de colapso hacia la barra de tareas sin colgarse ni dejar artefactos gráficos en pantalla.

- [x] **TC-35: Consulta Rápida Consecutiva mientras se Sintetiza Audio Previo**
  - *Procedimiento:* Decir una orden y rápidamente emitir una segunda orden antes de que concluya el audio de la primera.
  - *Criterio Pasa:* El backend invalida la interacción previa mediante `global_interaction_id`, corta el audio previo y atiende la orden más reciente sin superposición de voces ni bloqueos de hilos.

- [x] **TC-36: Limpieza Total del Workspace (Zero-Bloatware)**
  - *Procedimiento:* Inspeccionar el directorio de trabajo tras la ejecución y pruebas de la spec.
  - *Criterio Pasa:* No existen scripts temporales de parche, archivos de prueba sueltos en la raíz ni volcados de audio huérfanos. El repositorio permanece completamente inmaculado.
