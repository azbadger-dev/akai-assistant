# Spec 012 — Transparencia Real del Visualizador, Ajuste de Brillo, Modo Mini-Visualizador Low-Poly y Nueva Voz (Vivienne Multilingual)

Estado: cerrada y validada al 100% por QA y el usuario

---

## 1. Contexto y Motivación

En las iteraciones previas del proyecto (Specs 008, 009, 010 y 011), Akai consolidó su arquitectura híbrida de interfaz con PyWebView, el Dock Compacto posicionado sobre la bandeja del sistema de Windows, la integración de Antigravity CLI como cerebro conversacional aislado en `src/akai_brain/` y el sistema de doble vía de voz (acuse instantáneo vía Groq y respuesta final estructurada).

Sin embargo, a nivel visual y de experiencia de usuario cotidiana persisten fricciones estéticas y de flujo de trabajo que limitan la inmersión del asistente en el escritorio:

1. **Falso Vidrio en el Visualizador 3D (Opacidad Forzada del Canvas WebGL):**
   Actualmente, el contenedor izquierdo (`#preview-module`) y el inferior (`#status-module`) presentan un efecto *smoked glass* translúcido (`rgba(24, 10, 16, 0.78)` a `rgba(10, 4, 7, 0.88)`) que deja traslucir el fondo del escritorio e iconos de Windows. En contraste, el módulo del visualizador 3D (`#visualizer-module`, 210 × 210 px) se percibe visualmente como un bloque negro 100% opaco. Esto ocurre porque el pase de post-procesado `UnrealBloomPass` de Three.js sobrescribe el canal alfa a `1.0` en el renderizado final del `<canvas>`, y el material del núcleo esférico (`coreMaterial`) posee una opacidad elevada que bloquea la translucidez del vidrio ahumado.
2. **Saturación Excesiva de Brillo (*Bloom Burnout*) al Hablar y Pensar:**
   Durante la locución (`SPEAKING`) y procesamiento (`THINKING`), la esfera audio-reactiva intensifica su resplandor superando el umbral deseado, provocando un efecto "quemado" blanquecino en los vértices que difumina la malla geodésica y resta definición a la estética holográfica carmesí (`#D60B0B`).
3. **Falta de un Modo Compacto No Intrusivo durante Tareas Prolongadas:**
   El botón de cierre actual `✕` (`#btn-close-dock`) envía a Akai a modo *Standby* (ocultando completamente la interfaz en la barra de tareas). Si el usuario desea mantener a Akai visible mientras ejecuta procesos largos o consultas complejas sin que el Dock normal (210–514 px) obstaculice el área de trabajo inferior, no existe una alternativa para contraer el asistente a un estado flotante mínimo que continúe operando activamente.
4. **Identidad Vocal Femenina Definitiva:**
   La voz actual (`es-US-PalomaNeural`) no termina de transmitir la personalidad sofisticada, técnica y cercana acordada para Akai. Tras las sesiones de evaluación auditiva con el usuario (Muestra #15), se seleccionó oficialmente la voz neuronal multilingüe `fr-FR-VivienneMultilingualNeural` como la identidad acústica predeterminada de Akai, requiriendo su integración tanto en el acuse instantáneo como en las respuestas del sistema.

Para resolver estas necesidades, la presente especificación implementa las secciones **7.1, 7.2, 7.3 y 7.4** de `docs/roadmap.md`, definiendo:
- Corrección de la tubería de renderizado WebGL/Three.js para garantizar **transparencia real *smoked-glass*** en el `<canvas>` del visualizador.
- Atenuación balanceada del brillo (*bloom*) preservando intacta la reactividad cromática a las frecuencias de voz hacia el rojo carmesí.
- Incorporación de un **botón de minimizar (`—`)** en el Dock normal y un **Modo Mini-Visualizador Low-Poly (88 × 88 px)** arrastrable, con acumulación de estado en segundo plano y retorno determinista a la posición oficial del Dock.
- Actualización de la **voz oficial a `fr-FR-VivienneMultilingualNeural`** con mecanismo de tolerancia a fallos silenciosa hacia `es-ES-ElviraNeural`.

---

## 2. Usuarios

- **Usuario Principal (Fabricio / Power User):** Requiere un asistente de escritorio estéticamente refinado que se integre visualmente con su entorno multimonitor sin parches opacos, que pueda ser minimizado a un pequeño orbe holográfico en cualquier rincón mientras realiza otras tareas sin cancelar ejecuciones en curso, y que hable con una voz femenina clara, fluida y natural.
- **Desarrollador del Proyecto (Developer Agent / QA):** Requiere que las modificaciones gráficas mantengan la política *Zero-Bloatware* (~0% de CPU en reposo, 0 MB VRAM dedicada), utilicen WebGL y CSS nativo sin frameworks pesados, y mantengan una separación estricta entre la UI y el backend de Python.

---

## 3. Historias de Usuario

- **HU-1 (Transparencia Smoked-Glass Homogénea):** Como usuario, quiero que el módulo del visualizador 3D tenga el mismo nivel de transparencia translúcida de vidrio ahumado que el panel de previsualización y el módulo de estado, para que el escritorio e iconos sean visibles a través de él y se elimine la apariencia de bloque negro sólido.
- **HU-2 (Control de Brillo y Nitidez Geodésica al Hablar):** Como usuario, quiero que cuando Akai hable o procese información, el brillo del orbe no queme la imagen ni sature la pantalla en blanco, conservando un color rojo carmesí profundo y la visibilidad de las aristas triangulares de la esfera.
- **HU-3 (Minimización Activa sin Interrupción):** Como usuario, quiero contar con un botón de minimizar (`—`) en el visualizador para reducir a Akai a un mini-orbe compacto cuando necesite despejar la pantalla, asegurando que sus tareas en segundo plano continúen ejecutándose sin entrar a reposo.
- **HU-4 (Mini-Visualizador Low-Poly Arrastrable):** Como usuario, quiero que el Mini-Visualizador sea un cuadrado holográfico compacto (88 × 88 px) con una malla geodésica simplificada y nítida, que pueda arrastrar libremente a cualquier zona de mi pantalla mediante un tirador dedicado, recordando su posición durante mi sesión activa.
- **HU-5 (Despliegue Determinista y Acumulación en Segundo Plano):** Como usuario, cuando Akai termine de hablar o procesar mientras esté minimizada, quiero que permanezca en su modo mini sin interrumpirme con ventanas imprevistas, y que al hacer clic en el mini-orbe se despliegue el Dock normal completo abajo a la derecha sobre el reloj con todos los textos y tarjetas acumulados.
- **HU-6 (Identidad Vocal Sofisticada y Resiliente):** Como usuario, quiero escuchar a Akai hablar con la voz femenina `fr-FR-VivienneMultilingualNeural` tanto en sus acuses rápidos como en sus respuestas completas, con la seguridad de que si falla la conexión con dicha voz, el sistema utilizará un respaldo funcional sin arrojar errores.

---

## 4. Definiciones

- **Transparencia Smoked-Glass Real:** Composición visual donde los píxeles del `<canvas>` que no forman parte de la geometría 3D o del núcleo mantienen su canal alfa en `0.0` (o atenuado según la luminancia del resplandor), permitiendo que el fondo CSS `.smoked-glass` (`rgba(24, 10, 16, 0.78)` a `rgba(10, 4, 7, 0.88)`) y el escritorio detrás de la ventana transparente de PyWebView sean percibidos con continuidad.
- **Bloom Pass Preservador de Alfa:** Configuración o shader de post-procesado que evita forzar `gl_FragColor.a = 1.0` de forma indiscriminada en la salida del `EffectComposer`, preservando la transparencia en las áreas vacías de la escena.
- **Modo Mini-Visualizador (Low-Poly):** Estado de interfaz compacto en el que el Dock normal colapsa y se muestra un contenedor cuadrado de 88 × 88 px con borde carmesí, fondo *smoked glass* y una variante del visualizador 3D basada en una geometría de icosaedro con bajo nivel de subdivisión (`detail = 3` o `4`) y recuento reducido de partículas.
- **Tirador de Arrastre (`#mini-drag-handle`):** Área de control específica dentro del Mini-Visualizador (icono de tres puntos `• • •`) que permite al usuario desplazar la ventana a cualquier coordenada del escritorio sin activar el despliegue del Dock normal.
- **Posición Oficial del Dock:** Coordenadas fijas en el monitor activo, calculadas automáticamente sobre el reloj de la barra de tareas de Windows (área de trabajo inferior derecha con margen de 16 px).
- **Acumulación en Segundo Plano:** Mecanismo en el que los eventos de respuesta (`modulo_izquierdo`, `texto_orbe`, transiciones de audio) recibidos mientras Akai está minimizada son procesados y almacenados en el estado del frontend sin provocar la auto-expansión forzada de la ventana, listos para ser presentados en cuanto el usuario decida restaurar el Dock.
- **Vivienne Multilingual Neural (`fr-FR-VivienneMultilingualNeural`):** Modelo de voz neuronal de Microsoft Edge-TTS con soporte fonético multilingüe avanzado, seleccionada para dar vida a la voz oficial en español de Akai con prosodia natural y entonación femenina.

---

## 5. Requisitos Funcionales (EARS)

### 5.1. Transparencia Real Smoked-Glass en el Visualizador (Roadmap 7.2)

- **RF-1 (Ubiquitous):** EL SISTEMA configurará el pipeline de renderizado y post-procesado de Three.js en `src/frontend/visualizer.js` de modo que el canal alfa del `<canvas>` se preserve transparente (`alpha = 0.0` en píxeles vacíos y modulado por luminancia en zonas de resplandor), evitando que `UnrealBloomPass` o el pase de pantalla final sobrescriban el fondo a negro opaco (`RGB: 0, 0, 0, Alpha: 1.0`).
- **RF-2 (Ubiquitous):** EL SISTEMA mantendrá en el elemento `#visualizer-module` los mismos atributos y clases de estilo `.smoked-glass` aplicados a `#preview-module` y `#status-module` (gradiente lineal de `rgba(24, 10, 16, 0.78)` a `rgba(10, 4, 7, 0.88)`, filtro `backdrop-filter: blur(18px)`, borde carmesí `rgba(255, 60, 60, 0.26)` y viñeta interna), asegurando que el fondo del escritorio sea visible a través del visualizador en la misma proporción que en los demás paneles.
- **RF-3 (State-driven):** MIENTRAS el visualizador se encuentre activo (en modo normal o mini), EL SISTEMA ajustará las propiedades de mezcla y opacidad del material del núcleo interno (`coreMaterial` con `MeshBasicMaterial`) para garantizar que su tono oscuro (`0x0a0305`) actúe como un tinte de vidrio ahumado translúcido y no como una barrera 100% opaca que bloquee la transparencia hacia el escritorio.
- **RF-4 (Ubiquitous):** EL SISTEMA aplicará la corrección de transparencia real tanto al contenedor del Visualizador Normal (210 × 210 px) como al contenedor del Mini-Visualizador (88 × 88 px).

### 5.2. Reducción y Balance de Brillo (*Bloom*) Manteniendo la Dinámica de Color (Roadmap 7.3)

- **RF-5 (State-driven):** MIENTRAS Akai transicione o permanezca en los estados `THINKING` y `SPEAKING`, EL SISTEMA limitará la intensidad del brillo del pase de post-procesado (`bloomPass.strength`) a valores que no sobrepasen el umbral de saturación blanquecina (manteniendo el rango máximo en valores suaves entre 0.95 y 1.25, en sustitución de los valores previos de 1.7 a 2.2).
- **RF-6 (State-driven):** MIENTRAS el visualizador reaccione a la voz en el estado `SPEAKING`, EL SISTEMA conservará de forma íntegra el cálculo de intensificación cromática hacia el rojo carmesí (`targetColorTop` y `targetColorBottom` virando a `#D60B0B` / rojo puro) y la deformación de vértices proporcional a las frecuencias audibles (`smoothedBass` y `smoothedMid`).
- **RF-7 (State-driven):** MIENTRAS se calculen las propiedades lumínicas de los vértices de la malla en cada fotograma (`renderFrame`), EL SISTEMA modulará el multiplicador dinámico de brillo (`dynamicBloom` y `brightness`) para que el realce en las crestas sonoras preserve la visibilidad nítida de las aristas del wireframe geodésico y los puntos de los vértices sin provocar el quemado visual de la superficie.
- **RF-8 (Ubiquitous):** EL SISTEMA aplicará la curva de brillo ajustada tanto en el Visualizador Normal como en el Mini-Visualizador.

### 5.3. Nueva Voz Oficial Femenina (`fr-FR-VivienneMultilingualNeural`) (Roadmap 7.4)

- **RF-9 (Ubiquitous):** EL SISTEMA establecerá como voz predeterminada del motor de síntesis de voz (Edge-TTS) la cadena `fr-FR-VivienneMultilingualNeural`, configurada con tasa de locución `rate="+0%"` y tono base `pitch="+0Hz"`.
- **RF-10 (Event-driven):** CUANDO el subsistema de acuse inmediato (`src/backend/instant_ack.py`) genere el audio en memoria para la confirmación rápida tras detectar un comando, EL SISTEMA invocará Edge-TTS utilizando la voz `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`).
- **RF-11 (Event-driven):** CUANDO el backend principal (`src/backend/core.py`) sintetice la respuesta definitiva o avisos de estado del asistente, EL SISTEMA invocará Edge-TTS utilizando la voz `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`).
- **RF-12 (Unwanted behavior):** SI ocurre una excepción de red, timeout o fallo de disponibilidad al invocar la voz `fr-FR-VivienneMultilingualNeural`, ENTONCES EL SISTEMA conmutará automáticamente y de manera silenciosa hacia la voz de respaldo `es-ES-ElviraNeural`, sin arrojar excepciones no controladas ni interrumpir la reproducción hacia el usuario.

### 5.4. Botón de Minimizar (`—`) en el Dock Normal (Roadmap 7.1)

- **RF-13 (Ubiquitous):** EL SISTEMA incorporará en la esquina superior derecha del módulo del visualizador normal (`#visualizer-module`) un botón de minimizar (`#btn-minimize-dock`, que mostrará el glifo `—`), ubicado a la izquierda del botón de cierre existente (`#btn-close-dock`, glifo `✕`).
- **RF-14 (Event-driven):** CUANDO el usuario haga clic en el botón de cierre `✕` (`#btn-close-dock`), EL SISTEMA ejecutará el ciclo de transición hacia *Standby* (ocultamiento completo de ventanas en la barra de tareas y detención del ciclo de renderizado).
- **RF-15 (Event-driven):** CUANDO el usuario haga clic en el botón de minimizar `—` (`#btn-minimize-dock`), EL SISTEMA contraerá el Dock normal (y ocultará la Ventana Grande Desplegada `expanded_window` si se encontraba abierta, conservando su contenido acumulado) y activará el modo Mini-Visualizador sin cancelar, pausar ni interrumpir ninguna tarea, inferencia LLM, operación de archivos o síntesis de voz que se encuentre en ejecución.
- **RF-15b (State-driven):** MIENTRAS Akai se encuentre en modo Mini-Visualizador y reciba un comando verbal de paso a *Standby* (ej. *"descansa"*, *"standby"*), EL SISTEMA ocultará el Mini-Visualizador pasando a reposo pero preservará el flag de estado minimizado, de modo que al próximo llamado con la Wake Word (*"Oye Akai"* / *"Akai"*) vuelva a despertar directamente en modo Mini-Visualizador (en su última posición de sesión).

### 5.5. Estética y Configuración del Mini-Visualizador Low-Poly

- **RF-16 (Ubiquitous):** EL SISTEMA implementará el contenedor visual del Mini-Visualizador con dimensiones cuadradas compactas de 88 × 88 píxeles lógicos, aplicando la estética *smoked-glass* con borde carmesí, esquinas redondeadas y fondo translúcido uniforme con el resto de la interfaz.
- **RF-17 (Ubiquitous):** EL SISTEMA dotará al Mini-Visualizador de una configuración gráfica 3D específica en baja poligonización (*low-poly*), utilizando una geometría esférica geodésica simplificada (`IcosahedronGeometry` con nivel de detalle `detail = 3` o `4`) y una cantidad reducida de partículas ambientales (máximo 150 partículas), optimizada para que la estructura triangular sea claramente perceptible en una escala 3 veces menor que el visualizador normal sin verse apelmazada ni saturada.
- **RF-18 (State-driven):** MIENTRAS el Mini-Visualizador se encuentre activo, EL SISTEMA sincronizará su estado visual reflejando fielmente los estados del asistente (`WAITING`, `LISTENING`, `THINKING`, `SPEAKING`) y respondiendo en tiempo real a las frecuencias de audio captadas por el analizador cuando Akai hable.

### 5.6. Controles, Arrastre y Despliegue del Mini-Visualizador

- **RF-19 (Ubiquitous):** EL SISTEMA configurará el Mini-Visualizador de modo que NO contenga botón de cierre `✕` ni botón de minimizar `—`.
- **RF-20 (Ubiquitous):** EL SISTEMA dispondrá en el Mini-Visualizador de un tirador de arrastre dedicado (`#mini-drag-handle`, con icono sutil de tres puntos horizontales `• • •`), a través del cual el usuario podrá desplazar la ventana a cualquier punto de la pantalla mediante arrastre con el ratón (*drag & drop*).
- **RF-21 (State-driven):** MIENTRAS la sesión de la aplicación permanezca en ejecución, EL SISTEMA almacenará en memoria de sesión las coordenadas de la última posición a la que el usuario arrastró el Mini-Visualizador, para que en subsecuentes minimizaciones durante la misma sesión reaparezca exactamente en esa ubicación.
- **RF-22 (Event-driven):** CUANDO el usuario haga clic en cualquier zona del Mini-Visualizador fuera del tirador de arrastre (`#mini-drag-handle`), EL SISTEMA ocultará el Mini-Visualizador y desplegará el Dock Compacto normal exclusivamente en su **Posición Oficial fija** (abajo a la derecha sobre el reloj de Windows), asegurando que el Dock normal NUNCA se abra en la posición flotante donde residía el mini-orbe.

### 5.7. Comportamiento de Voz y Acumulación en Segundo Plano

- **RF-23 (State-driven):** MIENTRAS Akai complete un proceso o genere una respuesta verbal estando en modo Mini-Visualizador, EL SISTEMA NO forzará la apertura del Dock normal de forma automática ni imprevista, manteniendo al asistente en modo mini y canalizando la locución a través del orbe compacto con su debida reactividad visual.
- **RF-24 (State-driven):** MIENTRAS Akai responda estando minimizada, EL SISTEMA acumulará en segundo plano el contenido textual correspondiente al módulo de estado (`texto_orbe`) y al módulo de previsualización enriquecido (`modulo_izquierdo`, incluyendo tarjetas Glassmorphism `[1]`, `[2]` o tablas Markdown).
- **RF-25 (Event-driven):** CUANDO el usuario haga clic para restaurar el Dock normal mientras Akai está hablando o tras finalizar su respuesta minimizada, EL SISTEMA desplegará el Dock Compacto en su posición oficial mostrando inmediatamente el contenido enriquecido acumulado (`modulo_izquierdo` y `texto_orbe`) y transfiriendo la reactividad visual al visualizador normal de manera continua y sin saltos abruptos.

---

## 6. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware y Consumo de CPU en Reposo):**
  - En estado de reposo (*Standby* o *Waiting* en Mini-Visualizador), el consumo de CPU de la aplicación completa debe mantenerse en ~0% (promedio inferior al 1.0% en un procesador AMD Ryzen 5 5500).
  - La ejecución del Mini-Visualizador en baja poligonización no debe incrementar el costo de ciclo de CPU en más de 0.5% en comparación con el visualizador convencional.
- **RNF-2 (Cero Asignación de VRAM Dedicada):**
  - Toda la composición WebGL y la reproducción de audio deben utilizar la memoria gráfica compartida del sistema sin exigir asignación de VRAM dedicada en la NVIDIA GeForce RTX 2060, preservando el 100% de los 6 GB para cargas de trabajo del usuario.
- **RNF-3 (Rendimiento y Tasa de Cuadros en Pantallas HiDPI):**
  - La tasa de refresco del renderizado 3D (tanto en el visualizador normal de 210 px como en el mini de 88 px) debe sostener **60 FPS estables** sin tirones (*frame drops*) en monitores con escalado HiDPI (175% / 4K).
- **RNF-4 (Latencia de la Nueva Voz Multilingüe):**
  - El tiempo de generación del flujo de audio con `fr-FR-VivienneMultilingualNeural` para el acuse instantáneo debe completarse en menos de 650 ms bajo condiciones normales de red.
  - En caso de timeout (> 1.4 s), el fallback a `es-ES-ElviraNeural` debe activarse sin congelar la interfaz visual ni bloquear el hilo de audio.
- **RNF-5 (Tolerancia a Fallos Silenciosa y Sin Cuadros Nativos):**
  - Ninguna excepción en el pipeline de shaders de Three.js, fallo en el cálculo de coordenadas de arrastre ni error de síntesis en Edge-TTS debe generar ventanas de diálogo nativas del sistema operativo (`MessageBox`). Toda anomalía debe registrarse silenciosamente en `logs/akai.log`.
- **RNF-6 (Memoria Espacial de Sesión):**
  - El registro de la posición arrastrada del Mini-Visualizador se mantendrá en memoria volátil de la sesión sin generar operaciones de escritura excesivas en disco en cada movimiento de ratón.

---

## 7. Casos de Uso (Flujos de Interacción)

### Caso de Uso 1: Transparencia Real y Verificación del Fondo del Escritorio
1. El usuario invoca a Akai diciendo *"Oye Akai"*.
2. El Dock Compacto emerge desde la barra de tareas en su posición oficial inferior derecha.
3. El usuario observa el módulo central del visualizador 3D (210 × 210 px).
4. En lugar de un cuadrado negro opaco, el fondo detrás del orbe muestra el mismo matiz de vidrio ahumado translúcido (*smoked-glass*) con desenfoque suave, dejando ver las siluetas de las ventanas e iconos situados en el escritorio de Windows detrás de la ventana.
5. El contorno carmesí y los destellos sutiles de las partículas flotantes se integran orgánicamente con el panel izquierdo y el módulo de estado.

### Caso de Uso 2: Habla con Resplandor Equilibrado y Rojo Carmesí
1. El usuario solicita una consulta técnica: *"Akai, explícame la diferencia entre un proceso y un hilo"*.
2. Akai emite su acuse de recibo y comienza a estructurar la respuesta pasando a estado `SPEAKING`.
3. El orbe intensifica su tono hacia un rojo carmesí puro (`#D60B0B`) vibrando con las frecuencias de la voz.
4. Las aristas triangulares de la malla geodésica permanecen perfectamente visibles y nítidas; no se presenta sobreexposición blanquecina ni deslumbramiento en los vértices más cercanos a la cámara.
5. Al concluir la frase, el brillo desciende con una transición suave hacia el estado de espera.

### Caso de Uso 3: Minimización durante una Búsqueda Extensa
1. El usuario le pide a Akai: *"Busca todos los archivos con extensión .log en todas mis unidades de disco y clasifícalos"*.
2. Mientras Akai comienza la búsqueda (estado `THINKING`), el usuario requiere despejar la esquina inferior derecha para leer un documento.
3. El usuario hace clic en el nuevo botón `—` (`#btn-minimize-dock`) ubicado en la esquina superior derecha del visualizador.
4. El Dock normal se contrae con una animación fluida y en su lugar aparece el Mini-Visualizador (88 × 88 px) mostrando un orbe de baja poligonización que palpita suavemente en estado `THINKING`.
5. La tarea de búsqueda en segundo plano continúa ejecutándose a máxima velocidad sin ser abortada.

### Caso de Uso 4: Arrastre Libre del Mini-Visualizador
1. Con el Mini-Visualizador visible, el usuario nota que tapa un botón de su aplicación de trabajo.
2. El usuario coloca el cursor sobre el tirador de arrastre `• • •` (`#mini-drag-handle`) situado en el mini-widget, mantiene presionado el botón primario del ratón y lo desplaza hacia la esquina superior derecha de su monitor principal.
3. El Mini-Visualizador sigue suavemente la trayectoria del cursor y se deposita en la nueva posición al soltar el ratón.
4. El sistema guarda temporalmente en memoria las coordenadas (ej. `x: 1800, y: 50`).

### Caso de Uso 5: Acumulación de Respuesta en Segundo Plano y Restauración
1. Mientras Akai permanece en la esquina superior en modo mini, finaliza la búsqueda de archivos del Caso 3.
2. Akai comienza a hablar utilizando la nueva voz `fr-FR-VivienneMultilingualNeural`: *"Encontré doce archivos de registro en tus unidades. Te los agrupé en el panel lateral."*
3. El Mini-Visualizador NO se agranda solo ni se mueve de su lugar; vibra al ritmo de la voz reflejando el estado `SPEAKING` en miniatura.
4. En segundo plano, el sistema carga las tarjetas de archivos `[1]`, `[2]`, `[3]` en `modulo_izquierdo` y el resumen en `texto_orbe`.
5. A mitad de la narración de Akai, el usuario hace un clic en el centro del Mini-Visualizador (fuera del tirador de arrastre).
6. El Mini-Visualizador se oculta y el Dock Compacto normal se abre de inmediato en su **Posición Oficial** (abajo a la derecha sobre el reloj de Windows, no arriba a la derecha donde estaba el mini).
7. El Dock normal aparece completamente expandido con el panel lateral izquierdo mostrando las tarjetas `[1]`, `[2]`, `[3]` y el texto del orbe actualizado, mientras el visualizador normal continúa la locución sincronizada sin reiniciarse ni cortarse.

### Caso de Uso 6: Reproducción de Voz y Fallback Silencioso
1. El usuario formula un saludo o comando.
2. El acuse inmediato invoca la síntesis de voz con `fr-FR-VivienneMultilingualNeural`.
3. La voz responde con un timbre femenino dulce, natural y excelente modulación en español.
4. En una prueba con red intermitente donde la voz multilingüe agota el tiempo de espera, el sistema conmuta instantáneamente a `es-ES-ElviraNeural` completando la frase sin mostrar mensajes de error ni suspender el audio.

---

## 8. Casos Límite y Contingencias

1. **Arrastre Fuera de los Límites de la Pantalla:** Si el usuario arrastra el Mini-Visualizador cerca de los bordes o fuera de la pantalla visible en un setup multimonitor, el sistema restringirá las coordenadas para que al menos un 80% del área del mini-widget permanezca accesible y visible.
2. **Minimización con Previsualizador Izquierdo Abierto:** Si el usuario presiona `—` cuando el previsualizador izquierdo (`#preview-module`) contiene tarjetas visibles, el Dock completo se contraerá al modo mini preservando el HTML del previsualizador en memoria, de modo que al volver al modo normal el panel izquierdo reemerja intacto.
3. **Invocación por Wake Word estando Minimizado:** Si el usuario pronuncia *"Oye Akai"* mientras el Mini-Visualizador está activo, el mini-orbe pasará de inmediato a estado `LISTENING` (rojo activo) en su misma posición arrastrada sin forzar la apertura del Dock normal hasta que el usuario decida restaurarlo o una acción explícita lo requiera.
4. **Cierre de Emergencia con Escape:** Si el usuario presiona la tecla `Escape` mientras el Mini-Visualizador tiene el foco, la aplicación interpretará la orden de cierre global y enviará el sistema a reposo de forma segura.
5. **Diferencias de DPI al Mover el Mini-Visualizador entre Monitores:** Si el usuario arrastra el Mini-Visualizador de un monitor 4K (175%) a un monitor 1080p (100%), el motor de escalado de PyWebView ajustará el tamaño físico para mantener los 88 × 88 px lógicos sin deformar el `<canvas>`.

---

## 9. Fuera de Alcance

- **Modo Pantalla Completa Bloqueante:** Queda expresamente descartada la implementación de vistas maximizadas o que tomen control de la pantalla completa del sistema.
- **Redimensionamiento Manual Libre de Bordes (*Resize Grip*) en el Mini-Visualizador:** El Mini-Visualizador mantendrá dimensiones fijas de 88 × 88 px para garantizar la nitidez de la geometría low-poly, sin manijas de redimensionamiento manual por bordes.
- **Entrada de Texto por Teclado:** No se agregarán cuadros de texto ni inputs de escritura en el Mini-Visualizador ni en el Dock normal.
- **Persistencia en Disco entre Reinicios de la Posición Arrastrada:** La posición arrastrada del Mini-Visualizador se mantendrá en memoria de sesión activa; tras un reinicio completo de la aplicación, el Mini-Visualizador se posicionará inicialmente cerca de la esquina inferior derecha.

---

## 10. Criterios de Aceptación y Finalización

1. **Transparencia Real Smoked-Glass Verificada:**
   - [ ] El contenedor `#visualizer-module` y su `<canvas>` dejan ver con claridad el fondo del escritorio de Windows y las aplicaciones traseras con el mismo tono y desenfoque que `#preview-module` y `#status-module`.
   - [ ] No existen fondos negros opacos forzados por el pase de post-procesado (`UnrealBloomPass`) de Three.js.
   - [ ] El material `coreMaterial` es translúcido y homogéneo con la estética *smoked-glass*.
2. **Brillo Equilibrado y Dinámica de Color Confirmada:**
   - [ ] En los estados `THINKING` y `SPEAKING`, el visualizador intensifica sus tonos hacia el rojo carmesí (`#D60B0B`) sin presentar saturación blanquecina ni artefactos de "quemado" visual.
   - [ ] Las aristas triangulares de la malla geodésica se distinguen con nitidez durante picos de locución.
3. **Nueva Voz Femenina Oficial Operativa:**
   - [ ] El acuse inmediato (`instant_ack.py`) y la respuesta final (`core.py`) utilizan la voz `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`).
   - [ ] Ante fallos de conexión simulados, el sistema conmuta a `es-ES-ElviraNeural` sin ventanas de error.
4. **Botón de Minimizar y Funcionamiento del Modo Mini:**
   - [ ] El botón `—` (`#btn-minimize-dock`) está posicionado a la izquierda de `✕` en `#visualizer-module`.
   - [ ] Al pulsar `—`, el Dock colapsa y se despliega el Mini-Visualizador (88 × 88 px) sin interrumpir tareas en curso.
   - [ ] Al pulsar `✕`, el sistema transiciona a *Standby* (oculto en barra de tareas).
   - [ ] El Mini-Visualizador utiliza una malla geodésica low-poly (`IcosahedronGeometry` con detalle simplificado) y refleja en tiempo real los estados `WAITING`, `LISTENING`, `THINKING` y `SPEAKING`.
5. **Arrastre y Restauración a Posición Oficial:**
   - [ ] El Mini-Visualizador cuenta con el tirador `• • •` (`#mini-drag-handle`) que permite moverlo a cualquier lugar de la pantalla.
   - [ ] La posición arrastrada se recuerda en memoria durante la sesión activa.
   - [ ] Al hacer clic en cualquier área del Mini-Visualizador (excepto el tirador de arrastre), el Mini-Visualizador se oculta y el Dock normal se despliega exclusivamente en su **Posición Oficial** sobre el reloj de Windows.
6. **Acumulación de Estado en Segundo Plano:**
   - [ ] Cuando Akai responde minimizada, no abre el Dock por sorpresa; se mantiene minimizada reaccionando a la voz.
   - [ ] Al expandir el Dock durante o después de la locución, el panel izquierdo y el texto del orbe muestran de inmediato la información acumulada sin interrupciones acústicas ni visuales.
7. **Cumplimiento de Principios Constitucionales:**
   - [ ] Consumo de CPU en reposo de ~0%.
   - [ ] 0 MB de VRAM dedicada consumida en la NVIDIA GeForce RTX 2060.
   - [ ] Cero ventanas de error emergentes del sistema operativo.
