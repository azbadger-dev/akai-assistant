# Planilla de Verificación y Testing — Spec 012

**Especificación:** `specs/012-visualizer-transparency-mini-mode-and-voice/spec.md`  
**Rol Encargado:** QA Tester (`sdd-qa`)  
**Estrategia:** Manual E2E en PyWebView (sin mocks ciegos de UI, verificando ventanas nativas sobre el escritorio de Windows).

---

## 1. Verificación de Requisitos Funcionales (Happy Path)

### Transparencia Real Smoked-Glass (Pilar 1)
- [x] **TC-01: Transparencia Smoked-Glass Real del Canvas WebGL (RF-1, RF-2, RF-4)**
  - *Instrucción:* Iniciar Akai (`python src/backend/core.py`), decir *"Oye Akai"* y observar el módulo del visualizador 3D (210 × 210 px) situado sobre una ventana de explorador o fondo con iconos.
  - *Criterio Pasa:* El fondo detrás del orbe 3D muestra el mismo efecto translúcido de vidrio ahumado (`.smoked-glass`) con desenfoque de 18 px que el previsualizador y el módulo de estado. No existe ningún bloque cuadrado negro opaco ni bordes duros de framebuffer.
  - *Criterio Falla:* El canvas 3D aparece como un cuadrado negro sólido o con esquinas opacas bloqueando el escritorio.

- [x] **TC-02: Translucidez Homogénea del Núcleo Esférico (`coreMaterial`) (RF-3)**
  - *Instrucción:* Observar el centro del orbe 3D en estado `WAITING` con una ventana de texto o fondo contrastado detrás.
  - *Criterio Pasa:* El núcleo es 100% hueco e invisible (`coreMaterial.opacity = 0.0`, `coreMesh.visible = false` según ajuste de usuario en Fase 6), actuando como un orbe etéreo que expone únicamente los hilos de la malla geodésica y los puntos de los vértices sobre el fondo smoked-glass con total transparencia al escritorio.
  - *Criterio Falla:* El centro del orbe es una esfera densa e impenetrable que tapa por completo el fondo.

### Reducción de Brillo y Dinámica Carmesí (Pilar 2)
- [x] **TC-03: Control de Brillo (*Bloom*) en Reposo, Escucha y Pensamiento (RF-5, RF-7, RF-8)**
  - *Instrucción:* Observar visualmente las transiciones de estado: reposo (`WAITING`), escucha (`LISTENING`) y procesamiento (`THINKING`).
  - *Criterio Pasa:* En `WAITING` el brillo es sutil (0.55); en `LISTENING` es limpio (0.80); en `THINKING` presenta un pulso suave entre 0.55 y 0.95. En ningún estado se percibe niebla lechosa ni halos blanquecinos.
  - *Criterio Falla:* Halo de resplandor saturado que empaña la interfaz o borra las líneas.

- [x] **TC-04: Nitidez Geodésica y Carmesí Puro en Locución (`SPEAKING`) (RF-6, RF-7)**
  - *Instrucción:* Formular una pregunta a Akai (ej. *"¿Qué es un socket de red?"*) y observar el orbe mientras habla.
  - *Criterio Pasa:* El orbe vira a un rojo carmesí intenso (`#D60B0B`) vibrando con las frecuencias de la voz; las aristas triangulares y los vértices se distinguen nítidamente sin quemarse ni sobreexponerse a blanco puro en los picos de sonido.
  - *Criterio Falla:* Los vértices o la superficie de la esfera se vuelven blancos quemados (*burnout*) o se pierde la definición del wireframe geodésico.

### Nueva Voz Femenina Oficial Vivienne (Pilar 3)
- [x] **TC-05: Acuse Inmediato con Voz `fr-FR-VivienneMultilingualNeural` (RF-9, RF-10)**
  - *Instrucción:* Pronunciar *"Oye Akai, busca el archivo de notas"*.
  - *Criterio Pasa:* El acuse rápido (Track A) se reproduce en menos de 650 ms con la voz femenina `fr-FR-VivienneMultilingualNeural` (`rate="+0%"`, `pitch="+0Hz"`), con entonación natural y dicción fluida en español.
  - *Criterio Falla:* Se escucha la voz anterior (`PalomaNeural`) o se genera un silencio sin audio.

- [x] **TC-06: Respuesta Final de Gemini con Voz Vivienne (RF-9, RF-11)**
  - *Instrucción:* Escuchar la respuesta final completa generada por Gemini (Track B).
  - *Criterio Pasa:* La respuesta completa es leída de forma fluida por la misma voz femenina de Vivienne, manteniendo idéntico tono y timbre que el acuse previo.
  - *Criterio Falla:* Disparidad de voces entre el acuse y la respuesta final, o tono robótico artificial.

### Botón de Minimizar y Modo Mini-Visualizador Low-Poly (Pilar 4)
- [x] **TC-07: Botón de Minimizar (`—`) y Contracción al Modo Mini (RF-13, RF-15, RF-16)**
  - *Instrucción:* Con el Dock normal abierto, hacer clic en el botón `—` (`#btn-minimize-dock`) situado a la izquierda de `✕`.
  - *Criterio Pasa:* El Dock normal colapsa y en su lugar aparece el Mini-Visualizador cuadrado de 88 × 88 px con borde carmesí y fondo translúcido smoked-glass. La tarea en curso no se interrumpe.
  - *Criterio Falla:* El dock no se contrae, la aplicación se cierra, o se genera una ventana negra deformada.

- [x] **TC-08: Estructura Low-Poly y Ausencia de Botones en Modo Mini (RF-17, RF-19)**
  - *Instrucción:* Observar el Mini-Visualizador en pantalla.
  - *Criterio Pasa:* El orbe 3D muestra una geometría simplificada de baja poligonización (*low-poly*, icosaedro con detalle 3) con puntos de vértices bien definidos y sin partículas flotantes dispersas. NO contiene botón de cierre `✕` ni botón `—`.
  - *Criterio Falla:* La geometría se ve apelmazada con miles de triángulos apretados o aparecen botones flotantes sobrantes.

- [x] **TC-09: Reactividad del Mini-Visualizador a Estados de Voz (RF-18)**
  - *Instrucción:* Interactuar por voz con Akai mientras está en modo mini (hablarle, hacer una pregunta).
  - *Criterio Pasa:* El orbe low-poly refleja fielmente los estados: blanco en `WAITING`, rojo en `LISTENING`, pulso en `THINKING` y vibración proporcional al audio en `SPEAKING`.
  - *Criterio Falla:* La esfera permanece estática o no responde a los estados del sistema.

### Arrastre y Restauración Determinista (Pilar 4)
- [x] **TC-10: Arrastre Suave con el Tirador (`• • •`) a ~120 Hz (RF-20, RF-21)**
  - *Instrucción:* Mantener presionado el botón primario del ratón sobre `#mini-drag-handle` (`• • •`) en la parte superior del mini-visualizador y arrastrarlo a otra zona de la pantalla.
  - *Criterio Pasa:* El widget sigue el cursor con absoluta fluidez sin parpadeos ni tirones. Al soltarlo, se asienta en la nueva posición y las coordenadas quedan memorizadas para la sesión.
  - *Criterio Falla:* El arrastre se traba, la ventana parpadea en blanco/gris, o no responde al cursor.

- [x] **TC-11: Restauración Determinista SIEMPRE a la Posición Oficial (RF-22)**
  - *Instrucción:* Habiendo arrastrado el Mini-Visualizador a la esquina superior izquierda o al centro de la pantalla, hacer un clic en el cuerpo del mini-visualizador (fuera del tirador `• • •`).
  - *Criterio Pasa:* El Mini-Visualizador se oculta y el Dock normal se despliega **exclusivamente en la esquina inferior derecha fija sobre el reloj de Windows** (Posición Oficial). El Dock NUNCA se abre en el centro ni arriba donde estaba el mini.
  - *Criterio Falla:* El Dock normal se abre en la posición donde residía el mini-orbe o fuera de la pantalla.

### Acumulación de Respuesta en Segundo Plano (Pilar 4)
- [x] **TC-12: Locución en Segundo Plano sin Expansión Forzada (RF-23, RF-24)**
  - *Instrucción:* Pedir una consulta estructurada a Akai (ej. *"Busca mis archivos .pdf recientes"*) e inmediatamente hacer clic en `—` para minimizar.
  - *Criterio Pasa:* Al terminar Gemini, Akai comienza a hablar; el Mini-Visualizador vibra en `SPEAKING` pero NO se expande ni abre ventanas por sorpresa. En segundo plano se reciben las tarjetas y el texto (mostrando un sutil borde/resplandor carmesí `.has-pending-cards`).
  - *Criterio Falla:* La llegada de la respuesta abre el Dock automáticamente interrumpiendo el espacio de trabajo del usuario.

- [x] **TC-13: Restauración con Contenido Enriquecido Acumulado (RF-25)**
  - *Instrucción:* Durante o después de la locución del TC-12, hacer clic en el mini-visualizador para restaurar el Dock normal.
  - *Criterio Pasa:* El Dock emerge sobre el reloj mostrando inmediatamente el panel izquierdo (`#preview-module`) con las tarjetas de archivos generadas y el texto de estado en `#status-module`. Si Akai estaba hablando, la voz continúa sin cortarse ni reiniciarse.
  - *Criterio Falla:* El panel izquierdo aparece vacío, la voz se corta o se reinicia desde el principio.

### Ciclo de Standby y Persistencia (Pilar 4)
- [x] **TC-14: Botón de Cierre (`✕`) en Dock Normal -> Standby (RF-14)**
  - *Instrucción:* En el Dock normal, pulsar el botón `✕` (`#btn-close-dock`).
  - *Criterio Pasa:* Las ventanas colapsan a la barra de tareas y el sistema entra en Standby (0 FPS, proceso en segundo plano). Al decir *"Oye Akai"*, emerge en modo Dock normal.
  - *Criterio Falla:* La ventana queda colgada o el proceso no suspende el renderizado.

- [x] **TC-15: Comando Verbal de Standby en Modo Mini -> Persistencia de Estado (RF-15b)**
  - *Instrucción:* Con Akai en modo Mini-Visualizador, decir *"Akai, descansa"* o *"standby"*.
  - *Criterio Pasa:* El mini-visualizador se oculta y Akai pasa a reposo conservando `is_minimized = True`. Al pronunciar *"Oye Akai"*, reemerge directamente en modo Mini-Visualizador en su última posición arrastrada (no en el Dock normal).
  - *Criterio Falla:* Despierta en el Dock normal ignorando que estaba minimizada.

---

## 2. Casos Límite y Contingencias

- [x] **TC-16: Minimizar con Previsualizador Izquierdo Activo (Tarjetas visibles)**
  - *Instrucción:* Generar una respuesta con tarjetas `[1]`, `[2]`, `[3]` en `#preview-module` y presionar el botón `—`.
  - *Criterio Pasa:* El dock colapsa limpiamente al mini-orbe de 88 × 88 px. Al restaurar haciendo clic en el mini-orbe, el dock reaparece expandido con las tarjetas intactas.
  - *Criterio Falla:* Pérdida del contenido del previsualizador o error de desbordamiento en la ventana.

- [x] **TC-17: Minimizar con Ventana Grande Desplegada (`expanded_window`) Abierta**
  - *Instrucción:* Abrir la ventana grande flotante (botón `↖`), y luego hacer clic en `—` en el Dock.
  - *Criterio Pasa:* La ventana grande se oculta de inmediato de forma limpia, el dock colapsa al mini-visualizador y todo el contenido estructurado se preserva en memoria.
  - *Criterio Falla:* La ventana grande queda huérfana en pantalla o se destruye el contenido.

- [x] **TC-18: Restauración en Caliente a Mitad de Locución de Audio**
  - *Instrucción:* Mientras Akai está hablando una respuesta larga en modo mini, hacer clic para restaurar al Dock normal.
  - *Criterio Pasa:* El dock cambia a 210 px / 514 px instantáneamente sin pausas, sin chasquidos (*pops*) y sin que la locución se reinicie o detenga. El analizador de audio continúa deformando la malla normal de 20 subdivisiones sincronizadamente.
  - *Criterio Falla:* El audio se interrumpe, se desincroniza o se detiene.

- [x] **TC-19: Invocación por Wake Word estando ya en Modo Mini**
  - *Instrucción:* Con el mini-visualizador visible en una esquina, decir *"Oye Akai"*.
  - *Criterio Pasa:* El mini-orbe pasa a rojo (`LISTENING`) en su misma posición sin saltar al Dock normal, listo para escuchar la siguiente orden.
  - *Criterio Falla:* Forzado de apertura del dock grande o parpadeo de ventana.

- [x] **TC-20: Cierre de Emergencia con Tecla Escape**
  - *Instrucción:* Enfocar el mini-visualizador y presionar `Escape`.
  - *Criterio Pasa:* Todos los procesos y ventanas de Akai se cierran inmediatamente de forma limpia sin colgar hilos en segundo plano.
  - *Criterio Falla:* La aplicación no responde a la tecla Escape.

- [x] **TC-21: Arrastre hacia los Bordes y Contención Multimonitor (*Clamping 80%*)**
  - *Instrucción:* Arrastrar el mini-visualizador más allá de los extremos superior, inferior o entre monitores.
  - *Criterio Pasa:* El algoritmo restringe el desplazamiento impidiendo que el widget se pierda, garantizando que al menos un 80% del área permanezca visible y accesible.
  - *Criterio Falla:* El widget desaparece fuera del área visible de la pantalla.

- [x] **TC-22: Múltiples Conmutaciones Consecutivas en Caliente**
  - *Instrucción:* Alternar rápidamente entre modo mini y dock normal 10 veces consecutivas.
  - *Criterio Pasa:* Cero fugas de memoria, cero errores de WebGL en consola (`CONTEXT_LOST`), y el renderizado conserva 60 FPS estables.
  - *Criterio Falla:* Bloqueo de la ventana, pérdida del contexto Three.js o pantalla negra.

---

## 3. Pruebas de Estrés y Tolerancia a Fallos Silenciosa

- [x] **TC-23: Fallo de Conexión o Timeout en Edge-TTS con Voz Vivienne (Fallback Silencioso) (RF-12, RNF-4, RNF-5)**
  - *Instrucción:* Simular desconexión temporal de red o configurar un nombre de voz inexistente para Vivienne.
  - *Criterio Pasa:* El sistema conmuta automáticamente y sin pausa a `es-ES-ElviraNeural`, reproduciendo la locución sin ventanas emergentes de error (`MessageBox`). El evento se registra en `logs/akai.log`.
  - *Criterio Falla:* Salta una ventana de error del sistema operativo o la aplicación se cuelga indefinidamente.

- [x] **TC-24: Desconexión de Red en Acuse Inmediato (Track A)**
  - *Instrucción:* Simular fallo en Groq o timeout de 1.4 s.
  - *Criterio Pasa:* El acuse rápido se descarta en silencio y Akai espera pacientemente la llegada de la respuesta de Deep Brain sin emitir mensajes de error al usuario.
  - *Criterio Falla:* Mensaje de error visible en el orbe o bloqueo del flujo.

- [x] **TC-25: Entrada Vacía o Ininteligible en Modo Mini**
  - *Instrucción:* Activar el micrófono en modo mini y guardar silencio hasta agotar el timeout.
  - *Criterio Pasa:* El mini-orbe retorna pacientemente al estado `WAITING` (blanco) sin alterar su posición ni emitir avisos ruidosos.
  - *Criterio Falla:* El mini-widget colapsa o arroja excepción no controlada.

---

## 4. Verificación de Requisitos No Funcionales (Zero-Bloatware)

- [x] **TC-26: Consumo de CPU en Reposo (~0%) (RNF-1)**
  - *Instrucción:* Abrir el Administrador de Tareas de Windows (Detalles) y monitorear el proceso `python.exe` con Akai en `WAITING` o `STANDBY`.
  - *Criterio Pasa:* Consumo de CPU promedio inferior al 1.0% en AMD Ryzen 5 5500. En Standby el uso es de 0.00% (render loop detenido a 0 FPS).
  - *Criterio Falla:* Consumo constante superior al 2.5% en reposo.

- [x] **TC-27: Consumo de CPU en Modo Mini-Visualizador Low-Poly (RNF-1)**
  - *Instrucción:* Monitorear el proceso con el Mini-Visualizador activo en reposo (`WAITING`).
  - *Criterio Pasa:* El coste de CPU del mini-visualizador low-poly es indistinguible o menor al del visualizador normal (diferencia < 0.5%).
  - *Criterio Falla:* Pico de CPU por encima del 3.0%.

- [x] **TC-28: Cero Asignación de VRAM Dedicada (RNF-2)**
  - *Instrucción:* Verificar en el Administrador de Tareas / GPU (NVIDIA GeForce RTX 2060).
  - *Criterio Pasa:* La memoria de GPU dedicada utilizada por `python.exe` es exactamente 0 MB (toda la composición WebGL reside en memoria compartida de WebView2).
  - *Criterio Falla:* Asignación de VRAM dedicada en la RTX 2060.

- [x] **TC-29: Tasa de Refresco Estable a 60 FPS (RNF-3)**
  - *Instrucción:* Inspeccionar la animación del visualizador tanto en 210 px como en 88 px en monitor principal (2K / 165Hz / HiDPI).
  - *Criterio Pasa:* Movimiento orbital y deformación a 60 FPS estables sin tirones perceptibles.
  - *Criterio Falla:* Caídas drásticas de fotogramas (< 40 FPS).

- [x] **TC-30: Memoria Espacial Volátil sin Escritura en Disco (RNF-6)**
  - *Instrucción:* Arrastrar el mini-visualizador repetidas veces por la pantalla.
  - *Criterio Pasa:* No se producen operaciones de I/O de disco para persistir coordenadas temporales (se mantienen en memoria de sesión `session_mini_state`).
  - *Criterio Falla:* Creación de archivos temporales en disco o lecturas/escrituras intensivas durante el arrastre.

- [x] **TC-31: Cero Popups Nativos del Sistema Operativo (RNF-5)**
  - *Instrucción:* Forzar interrupción de red, cancelación de audio y arrastres rápidos.
  - *Criterio Pasa:* Cero cuadros de diálogo nativos (`MessageBox`, alertas de Windows). Todo fallo se gestiona de forma silenciosa e interna.
  - *Criterio Falla:* Aparición de cualquier ventana de alerta del sistema operativo.
