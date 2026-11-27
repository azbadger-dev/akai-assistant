# Spec 008 — Reestructuración Modular de Interfaz y Visualizador Audio-Reactivo 3D

Estado: cerrada (completada y verificada)

## Contexto y objetivo
Hasta la versión actual, la interfaz gráfica de Akai opera como una capa en pantalla completa que bloquea la interacción con el resto del sistema operativo cuando está visible. Además, su visualizador es plano y no proporciona una respuesta visual tridimensional fidedigna a la voz del asistente.

El objetivo de esta especificación es reestructurar la interfaz de usuario en un sistema modular flotante **Always-On-Top** no invasivo ni bloqueante, anclado en la esquina inferior derecha del monitor (justo sobre la bandeja del sistema y el reloj de Windows). Dicho sistema permite la convivencia fluida con el trabajo del usuario, ofreciendo:
1. Un **dock compacto (grilla 2x2)** con estética de vidrio ahumado semi-transparente (*Smoked Glassmorphism*), un visualizador 3D audio-reactivo limpio (`~210×210 px`) y un contenedor de estado de dimensiones estrictas (`~210×85 px`).
2. Un **módulo previsualizador izquierdo condicional** (`~260×307 px`) con desvanecimiento gradual para contenido complementario (`modulo_izquierdo`).
3. Una **ventana grande flotante y desplazable** (`~860×520 px`), desplegable a demanda mediante botón en esquina superior izquierda (`↖`) para la lectura cómoda de información extensa (Markdown, tablas, bloques de código), dotada de memoria espacial dentro de la misma sesión activa.
4. Un **visualizador 3D reactivo exclusivamente a la voz sintetizada de Akai** (esfera icosaédrica con wireframe neón, partículas, deformación Simplex 3D y modulación cromática dinámica blanco platino / rojo carmesí), inmune a ruidos del sistema o del micrófono.
5. Un ciclo de vida dinámico con animaciones de emergencia y colapso hacia la barra de tareas al despertar y al pasar a reposo (Standby).

## Usuarios
- **Usuario principal del sistema operativo (Admin / Power User):** Trabaja con múltiples ventanas y aplicaciones abiertas en paralelo (código, navegador, juegos, terminales) y requiere interactuar por voz con Akai recibiendo retroalimentación visual inmediata sin perder el foco ni la visibilidad de su espacio de trabajo.

## Historias de usuario
- **HU-1.** Como usuario de escritorio, quiero que Akai se muestre como un widget modular flotante Always-On-Top en la esquina inferior derecha sin bloquear mis clics en otras aplicaciones, para poder consultar respuestas mientras continúo trabajando.
- **HU-2.** Como usuario, quiero que el visualizador 3D sea minimalista, modular y reactivo únicamente a la voz de Akai (con estados lumínicos blanco en reposo y rojo al escuchar/hablar), para identificar de inmediato el estado del asistente sin interferencias de la música o sonidos del sistema.
- **HU-3.** Como usuario, quiero ver una previsualización compacta de los datos emitidos por Akai y tener la opción de desplegarla a una ventana grande desplazable mediante un botón (`↖`), para leer con comodidad respuestas largas, código o listas sin saturar la pantalla pequeña, conservando su posición durante la sesión.
- **HU-4.** Como usuario, quiero ordenar a Akai verbalmente que descanse ("stand by", "descansa", "ocúltate") y ver cómo la interfaz se contrae hacia la barra de tareas, para despejar mi pantalla de forma natural y manos libres.

## Definiciones
- **Always-On-Top No Bloqueante:** Comportamiento de ventana que permanece siempre en el nivel visual superior por encima de las ventanas normales del sistema operativo, pero permitiendo que el usuario haga clic e interactúe libremente con las aplicaciones de fondo en cualquier zona fuera de los módulos visibles de Akai.
- **Dock Compacto (Esquina Inferior Derecha):** Disposición modular fija sobre el área del reloj de la barra de tareas organizada en una grilla de 2 columnas:
  - **Columna derecha (2 filas individuales fijas):** Fila superior para el Visualizador 3D (`~210×210 px`) y fila inferior para el Módulo de Estado/Texto de Orbe (`~210×85 px`), con una separación vertical de `~12 px`.
  - **Columna izquierda (1 fila que abarca la altura total de las 2 filas):** Previsualizador compacto (`~260×307 px`) que solo aparece cuando hay contenido en `modulo_izquierdo`.
- **Límite de Caracteres del Texto de Orbe:** Restricción de longitud máxima de 60 caracteres aplicada al texto de estado/orbe para evitar cualquier crecimiento, desbordamiento o alteración dimensional del contenedor.
- **Previsualizador Izquierdo Compacto:** Panel lateral del dock compacto con tipografía reducida, sin barras de scroll, con corte limpio (`overflow: hidden`), desvanecimiento progresivo inferior y lateral derecho que denota la existencia de más texto sin expandir la caja, y un botón de expansión en su esquina superior izquierda (`↖`).
- **Ventana Grande Desplegada:** Ventana flotante desacoplada de proporción apaisada (~16:10 / 16:9, tamaño base `~860×520 px`) que reemplaza al previsualizador compacto para mostrar contenido íntegro con barras de desplazamiento estilizadas, botón de colapso en esquina superior izquierda (`↘`) seguido inmediatamente por un tirador de arrastre (`• • •`), bordes redimensionables y memoria espacial durante la sesión activa.
- **Visualizador 3D Audio-Reactivo:** Elemento gráfico tridimensional basado en una esfera icosaédrica con núcleo oscuro, wireframe neón, partículas estelares circundantes, resplandor bloom y modulación cromática dinámica (blanco platino en espera pasiva; rojo carmesí en escucha, pensamiento y habla), cuya geometría se deforma en tiempo real mediante ruido procedural alimentado exclusivamente por las frecuencias de la voz sintetizada de Akai.
- **Smoked Glassmorphism (Vidrio Ahumado Semi-Transparente):** Estilo visual translúcido no opaco (`rgba(8, 4, 6, 0.78)` a `rgba(12, 5, 8, 0.84)`, `backdrop-filter: blur(18px)`) que integra los módulos armoniosamente sobre el escritorio con viñetas de legibilidad interna, sombras suaves y bordes de resplandor carmesí fino.
- **Modo Standby (Reposo):** Estado inicial y de espera donde la interfaz visual está totalmente oculta y replegada en la barra de tareas, mientras el motor de Wake Word permanece escuchando con ~0% de CPU.

## Requisitos funcionales

### Disposición General, Capas y Comportamiento de Ventana
- **RF-1:** EL SISTEMA mantendrá sus módulos visibles en estado Always-On-Top por encima de cualquier ventana activa del sistema operativo, preservando la visibilidad superior aun cuando el usuario active o haga clic en otras aplicaciones.
- **RF-2:** EL SISTEMA permitirá que el usuario haga clic, seleccione y opere con normalidad en cualquier área del escritorio o ventana externa que quede fuera de la superficie de los módulos visibles de Akai, sin capturar eventos de puntero en zonas transparentes.
- **RF-3:** EL SISTEMA anclará el dock compacto de forma fija en la esquina inferior derecha de la pantalla, posicionado inmediatamente por encima del área de bandeja del sistema y reloj de la barra de tareas.
- **RF-4:** EL SISTEMA impedirá el desplazamiento o arrastre del dock compacto de la esquina inferior derecha, manteniéndolo inmóvil en su coordenada base.

### Estructura Modular del Dock Compacto y Dimensiones
- **RF-5:** CUANDO Akai despierte y el campo `modulo_izquierdo` esté vacío o sea nulo, EL SISTEMA mostrará únicamente la columna derecha del dock compacto (Visualizador 3D y Módulo de Estado/Texto de Orbe).
- **RF-6:** MIENTRAS la columna derecha esté activa, EL SISTEMA renderizará en la celda superior derecha exclusivamente el visualizador 3D en un encuadre cuadrado fijo con dimensiones base de `~210×210 px` (1:1), con la cámara fija sin admitir paneo ni zoom por ratón, y sin controles, botones ni textos sobreimpresos en su lienzo.
- **RF-7:** MIENTRAS la columna derecha esté activa, EL SISTEMA renderizará en la celda inferior derecha el Módulo de Estado/Texto de Orbe en una caja de dimensiones fijas de `~210×85 px`, separada verticalmente por `~12 px` del visualizador 3D, aplicando ajuste de línea automático (`word-wrap`) y tipografía reducida.
- **RF-8:** SI el texto recibido para el estado o texto de orbe supera los 60 caracteres, ENTONCES EL SISTEMA truncará el contenido al límite máximo establecido para garantizar que la caja nunca sufra desbordamiento (overflow) ni deforme la grilla.
- **RF-9:** CUANDO Akai genere una respuesta con contenido válido en `modulo_izquierdo` y la ventana grande no esté abierta, EL SISTEMA desplegará la columna izquierda del dock compacto (Previsualizador Izquierdo) con dimensiones base fijas de `~260×307 px` (abarcando exactamente la altura combinada de 210 px + 12 px + 85 px de las dos filas derechas).
- **RF-10:** MIENTRAS el previsualizador izquierdo compacto esté desplegado, EL SISTEMA aplicará recorte estricto (`overflow: hidden`) sin barras de scroll visibles, con un degradado visual de desvanecimiento (fade-out) en el borde inferior y borde derecho, indicando la continuidad del contenido.
- **RF-11:** MIENTRAS el previsualizador izquierdo compacto esté visible, EL SISTEMA expondrá en su **esquina superior izquierda** un botón de expansión con icono apuntando hacia arriba a la izquierda (`↖`) para permitir el despliegue a ventana grande.

### Modo Ventana Grande Desplegada y Memoria Espacial de Sesión
- **RF-12:** CUANDO el usuario pulse el botón de expansión (`↖`) del previsualizador izquierdo compacto, EL SISTEMA ocultará el previsualizador del dock compacto y abrirá una ventana flotante grande con dimensiones iniciales por defecto de `~860×520 px` (proporción horizontal apaisada ~16:10 / 16:9) posicionada a la izquierda de la columna derecha del dock compacto sin solaparse con ella, manteniendo los módulos de la columna derecha (Visualizador 3D y Estado) fijos y visibles en la esquina inferior derecha.
- **RF-13:** MIENTRAS la ventana grande esté desplegada, EL SISTEMA renderizará el contenido íntegro de `modulo_izquierdo` (Markdown con negritas, listas, bloques de código con tipografía monoespaciada y tarjetas numeradas), habilitando desplazamiento vertical mediante una barra de scroll estilizada no invasiva.
- **RF-14:** MIENTRAS la ventana grande esté desplegada, EL SISTEMA omitirá la barra de título nativa y los botones estándar del sistema operativo (minimizar, maximizar y cerrar de Windows), ofreciendo exclusivamente en su **esquina superior izquierda**:
  1. Un botón de colapso con icono apuntando hacia abajo a la derecha (`↘`) para retornar al modo compacto.
  2. Un tirador de arrastre central contiguo e inmediatamente a la derecha del botón de colapso, identificado por tres puntos (`• • •`).
- **RF-15:** CUANDO el usuario haga clic sostenido y mueva el tirador de tres puntos (`• • •`), EL SISTEMA desplazará la ventana grande libremente por la pantalla según la posición del cursor, manteniendo el dock compacto inferior derecho inmóvil.
- **RF-16:** MIENTRAS la ventana grande esté desplegada, EL SISTEMA permitirá que el usuario redimensione manualmente sus dimensiones arrastrando sus bordes perimetrales.
- **RF-17:** CUANDO el usuario pulse el botón de colapso (`↘`), EL SISTEMA cerrará la ventana grande, guardará en memoria de la sesión activa su última posición y tamaño, y restaurará de inmediato el previsualizador izquierdo compacto en el dock de la esquina inferior derecha.
- **RF-18:** CUANDO el usuario vuelva a presionar el botón de expansión (`↖`) durante la misma sesión activa de Akai, EL SISTEMA restaurará la ventana grande exactamente en la última posición y tamaño registrados por el usuario. Al reiniciar la aplicación desde cero, EL SISTEMA iniciará la ventana grande en sus dimensiones (`~860×520 px`) y posición predeterminadas.
- **RF-19:** CUANDO el usuario realice una nueva consulta:
  - SI la nueva respuesta incluye contenido en `modulo_izquierdo`, ENTONCES EL SISTEMA actualizará en caliente el texto renderizado (en la ventana grande o en el previsualizador compacto según cuál esté visible) sin cerrarla ni alterar su posición y tamaño actuales.
  - SI la nueva respuesta tiene `modulo_izquierdo` nulo o vacío (respuesta puramente hablada), ENTONCES EL SISTEMA mantendrá intacto el contenido visual previo (tanto en la ventana grande como en el previsualizador compacto) sin cerrarlo ni borrarlo, preservándose hasta que el usuario envíe a Akai a modo Standby.

### Reactividad, Geometría y Modulación Cromática del Visualizador 3D
- **RF-20:** EL SISTEMA renderizará el visualizador 3D mediante un lienzo WebGL con canal alfa transparente (`alpha: true`) integrado sobre el contenedor de vidrio ahumado, utilizando una geometría de esfera icosaédrica con núcleo central oscuro, malla wireframe externa brillante, puntos de brillo en los vértices, un campo envolvente de partículas de polvo estelar y efecto de resplandor bloom.
- **RF-21:** MIENTRAS Akai se encuentre visible en pantalla en estado de espera pasiva del Wake Word (tras haber respondido y con `espera_respuesta: false`), EL SISTEMA mantendrá la esfera 3D 100% redonda y lisa, con rotación lenta y suave, modulando su color y partículas a un **tono pálido / prácticamente blanco platino** (polo superior `rgb(255, 255, 255)` hacia polo inferior `rgb(235, 215, 220)` con partículas blancas/platino suaves), indicando reposo en espera de la invocación.
- **RF-22:** CUANDO el sistema pase al estado de escucha activa (`Escuchando...` tras detectar el Wake Word o al reactivar automáticamente el micrófono cuando `espera_respuesta: true`), EL SISTEMA transicionará suavemente la esfera (manteniéndola 100% redonda) hacia sus **tonos rojos activos** (polo superior `rgb(255, 200, 200)` a polo inferior `rgb(255, 0, 0)`).
- **RF-23:** MIENTRAS Akai esté en estado de procesamiento o ejecución de herramientas (`[Pensando...]`, `[Consultando Everything...]`, `[Ejecutando...]`), EL SISTEMA mantendrá la forma esférica regular pero **acelerará la velocidad de rotación** e **intensificará la saturación de los tonos rojos y el pulso lumínico de resplandor (bloom)**.
- **RF-24:** MIENTRAS Akai esté reproduciendo su voz sintetizada, EL SISTEMA deformará la esfera en tiempo real mediante ruido Simplex 3D en función de las frecuencias de dicha voz e **intensificará dinámicamente la saturación de los tonos rojos y el brillo de las crestas en proporción directa a la amplitud y volumen del habla**.
- **RF-25:** CUANDO finalice la reproducción de audio de la voz de Akai, EL SISTEMA transicionará suavemente la esfera de regreso a su geometría esférica 100% regular, y:
  - SI `espera_respuesta` es `false`, transicionará el color y las partículas al tono pálido/blanco platino de espera pasiva.
  - SI `espera_respuesta` es `true`, transicionará el color y las partículas al tono rojo activo de escucha.
- **RF-26:** EL SISTEMA aislará la entrada del visualizador 3D para que responda única y exclusivamente a la voz emitida por Akai, manteniendo la esfera indiferente a la captura del micrófono y a cualquier otra fuente de sonido del sistema operativo (música, videos, juegos).

### Ciclo de Vida, Animaciones de Barra de Tareas y Comandos de Standby
- **RF-27:** CUANDO se ejecute la aplicación, EL SISTEMA se inicializará en modo Standby con toda la interfaz gráfica oculta a la vista del usuario, manteniendo activa la detección de la palabra clave de activación ("Oye Akai").
- **RF-28:** CUANDO se detecte la palabra clave de activación, EL SISTEMA ejecutará una animación fluida de emergencia en la que los módulos del dock compacto ascienden verticalmente desde la barra de tareas hasta posicionarse sobre el reloj.
- **RF-29:** TRAS completar una respuesta hablada, EL SISTEMA permanecerá visible Always-On-Top en la pantalla de forma indefinida a la espera de nuevas interacciones, sin ocultarse automáticamente por inactividad.
- **RF-30:** CUANDO el usuario emita verbalmente cualquiera de los comandos de reposo reconocidos (`"salir"`, `"stand by"`, `"modo de espera"`, `"descansa"`, `"ocúltate"`), EL SISTEMA ejecutará una animación de colapso en la que todos los módulos visibles (incluyendo la ventana grande si estuviese abierta) se contraen verticalmente hacia la barra de tareas hasta ocultarse por completo, retornando al modo Standby.
- **RF-31:** CUANDO el usuario presione la tecla física `Escape`, EL SISTEMA cerrará de forma inmediata todos los procesos y ventanas de la aplicación en cascada.

## Requisitos no funcionales
- **RNF-1 (Zero-Bloatware y Rendimiento Gráfico):** El visualizador 3D debe mantener 60 FPS estables durante la renderización activa. Cuando la interfaz se encuentre oculta en modo Standby, el bucle de renderizado gráfico debe detenerse por completo (0 FPS), asegurando un consumo de CPU cercano al 0% en reposo.
- **RNF-2 (Estética Smoked Glassmorphism Carmesí Semi-Transparente):** Todos los módulos de la interfaz (contenedor del visualizador 3D, caja de estado, previsualizador compacto y ventana grande desplegada) adoptarán un acabado de **vidrio ahumado oscuro semi-transparente** integrado sobre el escritorio:
  - Fondo semi-transparente multicapa: `rgba(8, 4, 6, 0.78)` a `rgba(12, 5, 8, 0.84)` con desenfoque de fondo profundo (`backdrop-filter: blur(18px)` y `-webkit-backdrop-filter: blur(18px)`).
  - Viñeta u oscurecimiento perimetral interno para garantizar contraste óptimo y legibilidad del texto y la esfera sobre cualquier fondo de pantalla.
  - Bordes estructurados con sutil resplandor carmesí: `1px solid rgba(255, 60, 60, 0.22)`.
  - Sombras proyectadas profundas combinadas con resplandor carmesí tenue: `box-shadow: 0 10px 30px rgba(0, 0, 0, 0.7), 0 0 25px rgba(255, 20, 20, 0.12)`.
  - Lienzo WebGL del visualizador 3D configurado con canal alfa transparente (`alpha: true`) para fundirse orgánicamente sobre el vidrio ahumado sin bloqueos de color sólido.
  - Botones oscuros minimalistas con acentos carmesí interactivos al pasar el cursor o hacer clic.
- **RNF-3 (Fluidez de Animaciones de Transición):** Las animaciones de emergencia desde la barra de tareas, colapso a Standby, transiciones cromáticas de la esfera, y apertura/cierre de la ventana grande deben completarse en una ventana temporal de 250 ms a 400 ms mediante curvas de aceleración suaves (`cubic-bezier(0.16, 1, 0.3, 1)`).
- **RNF-4 (Asincronía y No Bloqueo del Hilo Principal):** El análisis de las frecuencias de voz y la reproducción de audio no deben bloquear la capacidad de respuesta de la interfaz de usuario ni congelar las animaciones.
- **RNF-5 (Integridad Estructural de la Grilla):** El módulo de texto y estado debe garantizar una rigidez visual absoluta en sus dimensiones `~210×85 px`; bajo ninguna circunstancia el contenido textual provocará saltos de línea excesivos o distorsiones en las dimensiones de las celdas adyacentes.

## Casos de uso (Flujos de interacción)

### Caso de Uso 1: Invocación básica para respuesta corta (Solo columna derecha)
1. Akai se encuentra en segundo plano en modo Standby (invisible).
2. El usuario dice: *"Oye Akai, ¿qué hora es?"*.
3. El dock compacto emerge desde la barra de tareas hacia la esquina inferior derecha mostrando la columna derecha (`~210×210 px` para el visualizador y `~210×85 px` para el estado `[Escuchando...]`).
4. La esfera transiciona suavemente al tono rojo activo (`rgb(255, 200, 200)` a `rgb(255, 0, 0)`) rotando de forma 100% esférica.
5. El estado cambia a `[Pensando...]`, la esfera acelera su giro e intensifica el pulso lumínico de resplandor (bloom).
6. Akai responde mediante voz: *"Son las cuatro y media de la tarde"*.
7. El visualizador se deforma orgánicamente al ritmo de la voz de Akai y satura sus tonos rojos con la intensidad del habla; el módulo inferior muestra `"Son las 4:30 PM"` (dentro del límite de 60 caracteres).
8. Al terminar de hablar, como `espera_respuesta` es `false`, la esfera regresa a su redondez lisa y su color transiciona al tono blanco platino de espera pasiva (`rgb(255, 255, 255)` a `rgb(235, 215, 220)`).
9. La interfaz permanece visible Always-On-Top sobre el reloj con estética de vidrio ahumado mientras el usuario continúa operando en otras aplicaciones.

### Caso de Uso 2: Consulta informativa con contenido estructurado (Aparición de columna izquierda)
1. Akai se encuentra activo en pantalla en la esquina inferior derecha en tono blanco platino de espera.
2. El usuario dice: *"Oye Akai, lista los archivos PDF del proyecto"*.
3. La esfera transiciona a rojo activo y el módulo de estado cambia a `[Consultando Everything...]`.
4. Akai genera una respuesta con voz corta (*"He encontrado tres archivos PDF"*) y un listado estructurado en tarjetas dentro de `modulo_izquierdo`.
5. Se despliega la columna izquierda del dock compacto (`~260×307 px`) con tipografía compacta, corte limpio inferior y fade-out degradado.
6. La voz de Akai deforma la esfera mientras habla; el usuario puede leer los primeros elementos de la lista en el previsualizador sin que se generen barras de scroll ni se desborde la interfaz.

### Caso de Uso 3: Expansión a Ventana Grande, lectura, arrastre y memoria de sesión
1. El usuario desea examinar con detenimiento la lista o el bloque de código mostrado en el previsualizador izquierdo compacto.
2. El usuario hace clic en el botón de expansión (`↖`) situado en la esquina superior izquierda del previsualizador.
3. El previsualizador del dock compacto se oculta y se abre la Ventana Grande en formato ~16:10 / 16:9 (`~860×520 px` o su última posición/tamaño recordado en la sesión).
4. Los módulos de la columna derecha (Visualizador 3D y Estado) permanecen anclados sobre el reloj.
5. La ventana grande presenta todo el texto en Markdown, tarjetas y código con una barra de scroll estilizada.
6. El usuario hace clic sostenido en el tirador de tres puntos (`• • •`) situado inmediatamente a la derecha del botón de colapso en la esquina superior izquierda, y traslada la ventana grande hacia el centro de su pantalla.
7. El usuario arrastra los bordes de la ventana grande para ampliar sus dimensiones.
8. Una vez terminada la consulta, el usuario presiona el botón de colapso (`↘`) en la esquina superior izquierda; el sistema memoriza las coordenadas y tamaño actuales para la sesión activa, cierra la ventana grande y restaura el previsualizador compacto en la esquina inferior derecha.
9. Si el usuario vuelve a presionar (`↖`) más tarde en la misma sesión, la ventana grande se reabre exactamente en la posición y dimensiones guardadas.

### Caso de Uso 4: Consulta consecutiva con Ventana Grande abierta
1. La Ventana Grande se encuentra desplegada en pantalla.
2. El usuario dice: *"Oye Akai, busca ahora las imágenes PNG"*.
3. La esfera 3D del dock inferior derecho pasa a rojo y reacciona al habla de Akai deformándose con el sonido.
4. Como la respuesta incluye un nuevo `modulo_izquierdo`, el contenido de la ventana grande se refresca en caliente manteniendo su posición y tamaño actuales.
5. Inmediatamente después, el usuario pregunta: *"¿Cuánto es dos más dos?"*.
6. Akai responde verbalmente: *"Dos más dos son cuatro"*, enviando `modulo_izquierdo: null`.
7. La Ventana Grande permanece abierta conservando visible la lista previa de imágenes PNG, sin cerrarse ni quedar en blanco.

### Caso de Uso 5: Envío a modo Standby (Reposo)
1. El usuario ha concluido sus tareas y desea despejar el monitor.
2. El usuario dice: *"Akai, descansa"* (o *"modo de espera"*, *"stand by"*, *"salir"*, *"ocúltate"*).
3. Toda la interfaz gráfica visible (incluyendo el dock compacto y la ventana grande si estuviera desplegada) ejecuta una animación coordinada de colapso descendente hacia la barra de tareas hasta desvanecerse.
4. El sistema queda en modo Standby con 0% de uso de CPU gráfico, listo para ser despertado nuevamente con la palabra clave.

### Caso de Uso 6: Cierre de emergencia / Salida del programa
1. El usuario presiona la tecla `Escape` en su teclado físico.
2. La aplicación intercepta el comando y finaliza inmediatamente todos los subprocesos de Python y ventanas de interfaz de manera limpia.

## Casos límite
- **Texto de estado de alta longitud emitido por el modelo:** Si una respuesta intenta enviar más de 60 caracteres en `texto_orbe`, el sistema aplicará un truncamiento forzado en el límite establecido con elipsis final (`...`), garantizando que la celda mantenga exactamente sus dimensiones de `~210×85 px`.
- **Intento de arrastre fuera del tirador:** Si el usuario intenta hacer clic y arrastrar sobre el área de lectura, texto Markdown o código de la ventana grande, el sistema interpretará la acción como selección de texto estándar y no moverá la ventana; el arrastre de ventana responde estrictamente al tirador (`• • •`).
- **Pérdida de foco del sistema operativo:** Cuando el usuario interactúe con juegos a pantalla completa o navegadores de terceros, los módulos de Akai deben conservar su propiedad Always-On-Top sin ocultarse detrás de las aplicaciones de fondo.
- **Presencia de audio multimedia simultáneo:** Si el usuario está reproduciendo música o un video en segundo plano mientras Akai habla, el visualizador 3D solo procesará el flujo de audio de la voz sintetizada de Akai, sin deformarse ante la música externa.
- **Acción de colapso mientras la ventana grande está en movimiento o redimensionamiento:** Si se emite un comando de standby mientras el usuario mantiene presionado el tirador o los bordes, el sistema cancelará la operación de arrastre y ejecutará la animación de colapso limpiamente.

## Fuera de alcance
- Geometrías tridimensionales seleccionables o configurables por el usuario (la esfera icosaédrica descrita es el modelo exclusivo).
- Soporte para gestos táctiles multipunto avanzados (diseñado para ratón y teclado).
- Modificación o remapeo de teclas de cierre de emergencia distintas de `Escape`.
- Persistencia entre reinicios completos del sistema de las coordenadas personalizadas a las que el usuario haya arrastrado la ventana grande (la ventana grande iniciará siempre en su posición y dimensión por defecto de `~860×520 px` al arrancar el programa, aunque recordará su posición y tamaño en caliente durante la misma sesión de ejecución).
- Reemplazo de las tecnologías base del proyecto (se preserva la arquitectura Python + PyWebView nativo).

## Criterios de finalización
- El dock compacto aparece y desaparece en la esquina inferior derecha mediante animaciones fluidas desde/hacia la barra de tareas al invocar el Wake Word y al pronunciar comandos de standby.
- El usuario puede interactuar con cualquier otra ventana de Windows (hacer clic, escribir, cambiar de ventana) sin que Akai pierda su estado Always-On-Top ni bloquee el cursor fuera de sus módulos translúcidos con acabado Smoked Glassmorphism.
- Las dimensiones base en píxeles se respetan con rigidez: Visualizador 3D (`~210×210 px`), Módulo de Estado (`~210×85 px`), Previsualizador Izquierdo (`~260×307 px`) y Ventana Grande inicial (`~860×520 px`).
- El visualizador 3D modula sus colores según el estado: blanco platino en espera pasiva de Wake Word, rojo carmesí en escucha activa, rotación acelerada con pulso de resplandor en pensamiento, deformación Simplex 3D reactiva exclusivamente a la voz de Akai con brillo proporcional a la amplitud, y retorno al color correspondiente según `espera_respuesta`.
- El contenedor de estado nunca desborda ni deforma la grilla 2x2, respetando el límite de 60 caracteres.
- El previsualizador izquierdo compacto presenta corte estricto, degradado de desvanecimiento y botón de expansión en su esquina superior izquierda (`↖`).
- La ventana grande cuenta en su esquina superior izquierda con el botón de colapso (`↘`) y el tirador de arrastre (`• • •`), se redimensiona por sus bordes, actualiza su contenido en caliente o conserva el anterior ante respuestas habladas, y recuerda su posición y tamaño dentro de la sesión activa al colapsar y volver a abrirse.
- El consumo de CPU del visualizador cae a ~0% al encontrarse en modo Standby (0 FPS).
- La pulsación de `Escape` finaliza la ejecución de todos los procesos en cascada.

## Dudas abiertas
*No existen dudas abiertas pendientes. Todas las decisiones arquitectónicas y de diseño fueron validadas y consensuadas en el Grill-Me Secundario con el usuario.*
