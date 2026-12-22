# Spec 013 — Consolidación de Akai como Aplicación Nativa de Sistema y Cierre de la Versión 1.0

Estado: borrador inicial (propuesta para revisión y arquitectura)

---

## 1. Contexto y Motivación

A lo largo de las iteraciones 001 a 012, el asistente Akai ha alcanzado madurez funcional en sus subsistemas esenciales:
- Un motor de inferencia agéntica de alta velocidad basado en Antigravity CLI aislado en `src/akai_brain/` con Progressive Disclosure y memoria persistente (Specs 009 y 011).
- Un pipeline de audio-reacción dual asíncrono con acuse acústico en menos de 800 ms y la voz femenina multilingüe `fr-FR-VivienneMultilingualNeural` (Specs 009 y 012).
- Un modelo de red neuronal personalizado `models/oye_akai.onnx` adaptado a la acústica y voz real del usuario para la activación por wake word (*"Oye Akai"* y *"Akai"*) con 0.00% de CPU en reposo (Spec 010).
- Una interfaz gráfica desacoplada y flotante en PyWebView (Dock Compacto, Previsualizador Izquierdo de Tarjetas Glassmorphism, Ventana Grande Desplegada y Mini-Visualizador Low-Poly de 88×88 px) con transparencia *smoked-glass* real en WebGL (Specs 008 y 012).

A pesar de estos avances, el ciclo de vida de Akai continúa anclado a un entorno de desarrollo: requiere abrir una consola de comandos (PowerShell/CMD), invocar manualmente el intérprete de Python y mantener una ventana de terminal abierta en pantalla. Asimismo, la aplicación exhibe el icono genérico de Python en la barra de tareas y en el conmutador de ventanas (Alt+Tab), carece de presencia permanente en la bandeja del sistema (*System Tray* / *Hidden Icons*), no se encuentra indexada en la búsqueda oficial de Windows y no inicia automáticamente al encender la PC.

Por otra parte, el usuario ha establecido directivas innegociables para su ecosistema de escritorio:
1. **Zero-Binary Startup & Código 100% Abierto:** Cero compilación a binarios cerrados o congelados (PyInstaller, cx_Freeze, Nuitka). Todo el código fuente debe conservarse editable en caliente en el repositorio y ejecutarse silenciosamente mediante `pythonw.exe`.
2. **Escritorio Inmaculado:** Prohibición expresa de crear accesos directos en el Escritorio. La integración de acceso debe residir exclusivamente en el Menú Inicio indexable (`Start Menu`) y en el inicio del sistema (`Startup`).
3. **Instancia Única (Single-Instance):** La invocación sucesiva del asistente desde el Menú Inicio no debe duplicar procesos en memoria ni generar colisiones de hardware, sino despertar a la instancia residente ya activa.
4. **Presencia Sutil y Control Silencioso:** Ocultamiento total de la barra de tareas (`ShowInTaskbar = False`), integración en la bandeja del sistema con menú contextual rápido y erradicación definitiva de cualquier vestigio visual de Python en el sistema operativo.

La presente especificación aborda de forma integral la **Sección 8 de `docs/roadmap.md`**, consolidando a Akai como una aplicación nativa de Windows y sellando los requisitos para la **Versión Oficial 1.0.0 (v1.0)** del proyecto.

---

## 2. Usuarios

- **Usuario Principal (Fabricio / Power User):** Utiliza Windows en una estación de trabajo multimonitor (con GPU RTX 2060). Desea que Akai esté siempre disponible desde que enciende la computadora, oculta y silenciosa en la bandeja del sistema con consumo residual nulo (~0% CPU, 0 MB VRAM), invocable al instante por voz (*"Oye Akai"*), por clic en el tray o escribiendo *"Akai"* en la tecla Windows, sin ventanas de consola negra ni iconos intrusivos en la barra de tareas.
- **Desarrollador / Agente Ingeniero:** Requiere poder inspeccionar y editar cualquier archivo del asistente en caliente sin necesidad de recompilar ejecutables, manteniendo un flujo de despliegue y control de versiones limpio mediante Git (`main`, `develop` y tag `v1.0.0`).

---

## 3. Historias de Usuario

- **HU-1 (Arranque Silencioso sin Consola Negra):** Como usuario, quiero que Akai inicie mediante `pythonw.exe` para que no se muestre ninguna ventana negra de terminal (CMD), ni siquiera durante una fracción de segundo al encender la máquina o al abrir el programa.
- **HU-2 (Indexación Nativa en Menú Inicio):** Como usuario, quiero presionar la tecla `Windows`, teclear *"Akai"* y pulsar `Enter` para abrir o activar el asistente de forma instantánea, manteniendo mi escritorio completamente limpio de accesos directos.
- **HU-3 (Inicio Automático con Windows):** Como usuario, quiero que Akai arranque automáticamente junto con Windows alojándose en el inicio de usuario (`Startup`), de modo que pueda habilitarla o deshabilitarla fácilmente desde la pestaña 'Aplicaciones de inicio' del Administrador de Tareas.
- **HU-4 (Control de Instancia Única Inteligente):** Como usuario, si presiono el acceso directo de Akai en el Menú Inicio mientras el asistente ya se encuentra en segundo plano, quiero que el nuevo proceso despierte a la instancia residente a modo `LISTENING` y finalice de inmediato sin duplicar procesos ni consumir RAM adicional.
- **HU-5 (Bandeja del Sistema con Acceso Rápido):** Como usuario, quiero tener un icono discreto de Akai en los iconos ocultos de la bandeja del sistema (*System Tray*), que con un solo clic izquierdo la despierte a escuchar (`LISTENING`), y con clic derecho me permita despertarla, reiniciarla en caliente o cerrarla limpiamente.
- **HU-6 (Limpieza de Barra de Tareas y Supresión del Icono de Python):** Como usuario, quiero que al desplegarse el Dock o la ventana grande de Akai no aparezca ningún botón en la barra de tareas de Windows, y que en Alt+Tab o el Administrador de Tareas se muestre el logo oficial de Akai en lugar de la serpiente de Python.
- **HU-7 (Iconografía Multirresolución Oficial):** Como usuario, quiero que el logotipo oficial del icosaedro carmesí esté convertido a un archivo `.ico` multirresolución nítido (de 16 a 256 px) para que el icono del sistema no se vea pixelado ni borroso en ninguna escala de Windows.
- **HU-8 (Cierre Formal de Versión 1.0.0 en Git):** Como desarrollador y usuario, quiero que la versión 1.0 quede sellada mediante un tag `v1.0.0`, integrada en la rama `main`, con la rama de desarrollo normalizada a `develop` y la documentación actualizada.

---

## 4. Definiciones

- **`pythonw.exe`:** Variante del intérprete de Python para Windows compilada como subsistema gráfico (`GUI subsystem`). Al ejecutarse, el sistema operativo no asigna ni genera una consola estándar (`stdout`/`stderr` van a `null`), eliminando el parpadeo de ventanas de terminal.
- **Single-Instance IPC (Control de Instancia Única):** Mecanismo de sincronización entre procesos compuesto por un primitivo de exclusión mutua a nivel de kernel (Mutex Win32 con nombre) y un canal de comunicación entre procesos local (Named Pipe Win32 o socket en loopback local). Garantiza que solo un proceso principal de Akai se ejecute simultáneamente.
- **System Tray (Hidden Icons / Área de Notificación):** Zona de la barra de tareas de Windows reservada para iconos de aplicaciones residentes de segundo plano.
- **`ShowInTaskbar = False`:** Propiedad nativa de formularios Win32 / WinForms que indica al shell de Windows (Explorer) que omita crear un botón en la barra de tareas para dicha ventana, otorgándole naturaleza de widget/overlay del sistema.
- **Arranque en Reposo (`STANDBY`):** Estado inicial de Akai tras el booteo de Windows en el que los motores pesados permanecen suspendidos, el visualizador 3D está en 0 FPS (sin renderizado activo), la interfaz gráfica está colapsada a 0×0 / oculta y el consumo de CPU es de ~0.00% con 0 MB de VRAM en la GPU.
- **Despertar Directo a `LISTENING`:** Transición de estado en la que Akai emerge visualmente en pantalla en su posición fija sobre el reloj (Dock Compacto), enciende la escucha activa del micrófono y pasa el orbe al estado reactivo carmesí, idéntico a haber detectado la wake word *"Oye Akai"*.

---

## 5. Requisitos Funcionales (EARS)

### 5.1. Ejecución Silenciosa y Código 100% Abierto (Zero-Binary Startup)

- **RF-1 (Ubiquitous):** EL SISTEMA se ejecutará exclusivamente interpretando el código fuente en texto plano ubicado en el repositorio (`src/backend/core.py`), mediante el intérprete `.venv\Scripts\pythonw.exe`, sin requerir compilación a ejecutables binarios cerrados ni empaquetadores como PyInstaller o Nuitka.
- **RF-2 (State-driven):** MIENTRAS el proceso principal de Akai sea lanzado mediante `pythonw.exe`, EL SISTEMA garantizará que no se cree ni despliegue ninguna ventana de consola de comandos (CMD o PowerShell), aplicando banderas de creación de proceso silencioso (`CREATE_NO_WINDOW = 0x08000000`) en todos los subprocesos derivados (`es.exe`, `agy.exe`, scripts secundarios).
- **RF-3 (State-driven):** MIENTRAS Akai inicie en modo de arranque del sistema, EL SISTEMA inicializará de forma inmediata en estado `STANDBY` (reposo pasivo con escucha de Wake Word activa y 0 FPS en WebGL), sin desplegar ventanas visuales en el escritorio hasta que ocurra un evento de activación.

### 5.2. Accesos Directos del Sistema (Menú Inicio y Startup)

- **RF-4 (Ubiquitous):** EL SISTEMA dispondrá de un script de configuración explícito (`tools/setup_system_integration.py`) que se ejecutará una única vez a discreción del usuario para generar la iconografía y crear los accesos directos oficiales, evitando comprobaciones y lecturas de disco innecesarias y redundantes en cada arranque de `core.py`:
  - Acceso en Menú Inicio: `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`
  - Acceso en Inicio Automático: `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk`
- **RF-5 (Ubiquitous):** EL SISTEMA configurará el acceso directo del Menú Inicio con los siguientes parámetros:
  - **Destino (Target):** Ruta absoluta a `.venv\Scripts\pythonw.exe`.
  - **Argumentos (Arguments):** Ruta relativa o absoluta a `src\backend\core.py`.
  - **Directorio de Trabajo (Working Directory):** Raíz del repositorio de Akai.
  - **Icono (Icon Location):** Ruta al archivo `assets/akai.ico`.
  - **Descripción (Description):** *"Akai OS Assistant — Asistente ultraligero de sistema operativo"*.
- **RF-6 (Ubiquitous):** EL SISTEMA garantizará que el acceso directo del Menú Inicio sea indexable de forma automática por la búsqueda nativa de Windows (Windows Search), permitiendo al usuario presionar la tecla `Windows`, escribir *"Akai"* y pulsar `Enter` para su invocación.
- **RF-7 (Ubiquitous):** EL SISTEMA creará el acceso directo de inicio automático en el directorio de arranque de Windows:
  `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk`
  apuntando a `pythonw.exe src\backend\core.py` con el icono oficial `assets/akai.ico`.
- **RF-8 (State-driven):** MIENTRAS el acceso directo en la carpeta `Startup` exista, EL SISTEMA se registrará visiblemente en la sección 'Aplicaciones de inicio' del Administrador de Tareas de Windows (`Task Manager > Startup apps`), permitiendo al usuario habilitar o deshabilitar el arranque automático directamente desde la UI de Windows sin requerir manipulación de claves de registro.
- **RF-9 (Ubiquitous):** EL SISTEMA **NO** creará bajo ninguna circunstancia accesos directos en el Escritorio (`%UserProfile%\Desktop` ni carpetas públicas de escritorio), respetando la directiva de escritorio limpio del usuario.

### 5.3. Control de Instancia Única y Activación Inter-Proceso (Single-Instance IPC)

- **RF-10 (Event-driven):** CUANDO se inicie una nueva instancia de Akai (mediante acceso directo del Menú Inicio, comando de terminal o ejecución de inicio), EL SISTEMA verificará la existencia de una instancia previa en ejecución mediante un identificador de exclusión mutua global del sistema (ej. Mutex Win32 `Global\Akai_OS_Assistant_SingleInstance_Mutex`).
- **RF-11 (Event-driven):** CUANDO se detecte que ya existe una instancia principal en ejecución:
  1. El proceso secundario abrirá una conexión rápida vía canal local (Named Pipe local Win32 o socket en loopback) hacia la instancia principal.
  2. El proceso secundario transmitirá la directiva de activación inmediata (`WAKE_LISTENING`).
  3. El proceso secundario se auto-terminará de inmediato con código de salida `0`, sin instanciar ventanas, sin reservar VRAM y sin inicializar motores de audio.
- **RF-12 (Event-driven):** CUANDO la instancia principal reciba la directiva `WAKE_LISTENING` a través del canal local (o cuando se abra Akai por primera vez desde el Menú Inicio mientras no estaba corriendo):
  1. El sistema despertará inmediatamente a Akai desplegando el Dock Compacto en su posición oficial sobre el reloj.
  2. El sistema conmutará directamente al estado `LISTENING` (activación de captura de voz y animación carmesí del orbe), idéntico a haber pronunciado *"Oye Akai"*, permitiendo atender al usuario de inmediato sin requerir wake words adicionales.

### 5.4. Integración en la Bandeja del Sistema (Hidden Icons / System Tray)

- **RF-13 (Ubiquitous):** EL SISTEMA mantendrá un icono residente en la bandeja del sistema de Windows (*System Tray* / *Hidden Icons*) utilizando una librería nativa ultraligera (`pystray`), cargando el archivo de icono multirresolución `assets/akai.ico`.
- **RF-14 (Event-driven):** CUANDO el usuario haga **clic izquierdo** sobre el icono de Akai en la bandeja del sistema:
  - EL SISTEMA despertará a Akai inmediatamente pasando a estado `LISTENING` (desplegando el Dock sobre el reloj y abriendo el micrófono para recibir instrucciones).
- **RF-15 (Event-driven):** CUANDO el usuario haga **clic derecho** sobre el icono de Akai en la bandeja del sistema, EL SISTEMA desplegará un menú contextual con las siguientes opciones mínimas:
  1. **"Despertar Akai":** Despliega el Dock Compacto y activa el modo `LISTENING`.
  2. **"Reiniciar Akai":** Ejecuta un reinicio completo y limpio del proceso en el sistema operativo (cierre ordenado de subprocesos y lanzamiento de una nueva instancia limpia de `pythonw.exe`), garantizando la purga total de estados en memoria.
  3. **"Salir de Akai":** Ejecuta el apagado ordenado y completo del sistema.
- **RF-16 (State-driven):** MIENTRAS Akai transite entre sus diferentes estados (`STANDBY`, `LISTENING`, `THINKING`, `SPEAKING`, `MINI_MODE`), EL SISTEMA actualizará dinámicamente el texto de información flotante (*tooltip*) del icono de la bandeja para reflejar el estado actual (ej. *"Akai OS Assistant — En reposo"*, *"Akai — Escuchando"*, *"Akai — Procesando"*, *"Akai — Hablando"*).
- **RF-17 (Event-driven):** CUANDO el usuario seleccione la opción **"Salir de Akai"** desde el menú contextual:
  1. El sistema detendrá el motor de captura de audio y el detector de wake word.
  2. El sistema enviará la orden de apagado ordenado al subproceso `agy.exe` (AntigravityDaemon).
  3. El sistema verificará la detención de instancias en segundo plano de Everything CLI (`es.exe`).
  4. El sistema cerrará de forma controlada las ventanas de PyWebView (`dock_window`, `expanded_window`).
  5. El sistema liberará el Mutex Win32 y finalizará el proceso principal con código `0`.

### 5.5. Limpieza de Barra de Tareas y Supresión del Icono de Python

- **RF-18 (State-driven):** MIENTRAS las ventanas de PyWebView (`dock_window` y `expanded_window`) sean creadas o desplegadas en pantalla, EL SISTEMA configurará a nivel del formulario Win32 subyacente la propiedad `form.ShowInTaskbar = False`, garantizando que **nunca** aparezca un botón o pestaña en la barra de tareas de Windows cuando Akai esté visible.
- **RF-19 (Ubiquitous):** EL SISTEMA inyectará el icono oficial `assets/akai.ico` en todas las instancias de ventanas de la aplicación (`form.Icon = Icon(akai_ico_path)`), asegurando que si el usuario abre el selector de ventanas (Alt+Tab) o el Administrador de Tareas, se muestre exclusivamente el logotipo de Akai y se erradique por completo el icono de la serpiente de Python.

### 5.6. Compilación de Iconografía Oficial

- **RF-20 (Ubiquitous):** EL SISTEMA dispondrá de una utilidad automatizada dentro de `tools/setup_system_integration.py` que procesará el archivo vectorial/raster de alta resolución `assets/Akai-Logo.png` (4167×4167 px) para generar el archivo `assets/akai.ico` multirresolución con capas optimizadas en 256×256, 128×128, 64×64, 48×48, 32×32 y 16×16 píxeles.
- **RF-21 (State-driven):** MIENTRAS el icono se renderice en tamaños pequeños (16×16 y 32×32 px en la bandeja del sistema), EL SISTEMA garantizará contraste cromático nítido sobre temas claros y oscuros de Windows, preservando la reconocibilidad de la geometría geodésica.

### 5.7. Cancelación Inmediata de Captura de Micrófono y Descarte de Audio en Standby

- **RF-22 (Event-driven):** CUANDO el usuario presione el botón de cierre manual `✕` (`#btn-close-dock`), minimice o invoque el estado `STANDBY` mientras Akai se encuentre en modo `LISTENING`:
  1. EL SISTEMA abortará inmediatamente el hilo de captura de audio y la escucha del micrófono sin esperar a que expire el timeout de 10s ni el de 45s.
  2. EL SISTEMA descartará y purgará cualquier segmento de audio capturado hasta ese instante, evitando enviarlo a transcripción (STT) ni al motor de inferencia (Deep Brain).
  3. EL SISTEMA pasará de forma instantánea a reposo silencioso (`STANDBY`), reactivando exclusivamente la escucha pasiva de la Wake Word con consumo nulo de CPU (~0%).

### 5.8. Flujo de Release y Cierre de Versión 1.0.0

- **RF-23 (Event-driven):** CUANDO todas las tareas de la especificación hayan sido verificadas y auditadas al 100%, EL SISTEMA ejecutará el protocolo de release Git para la Versión 1.0:
  1. Integrar (*merge*) los cambios aprobados en la rama principal `main`.
  2. Crear el Tag oficial anotado `v1.0.0`.
  3. Eliminar la rama obsoleta remanente `develop` y renombrar formalmente la rama activa `develop-v2` como la nueva rama única de trabajo `develop`.
  4. Actualizar `MEMORY.md` y `docs/roadmap.md` registrando la culminación del hito v1.0.

---

## 6. Requisitos No Funcionales (RNF)

- **RNF-1 (Zero-Bloatware en Reposo):** En estado `STANDBY`, el consumo de CPU de Akai debe medirse en **~0.00%** (picos transitorios menores a 0.5% en la detección de wake word), la VRAM dedicada consumida en la NVIDIA RTX 2060 debe ser estrictamente **0 MB** y el visualizador WebGL debe operar a **0 FPS**.
- **RNF-2 (Latencia de Activación IPC < 150 ms):** El tiempo transcurrido desde que se invoca el acceso directo de Akai (proceso secundario) hasta que la instancia principal despierta a `LISTENING` debe ser inferior a 150 milisegundos.
- **RNF-3 (Huella de Memoria del System Tray):** El módulo de la bandeja del sistema (`pystray`) y el listener IPC de instancia única no deben añadir más de 5 MB de memoria RAM al proceso principal de Python.
- **RNF-4 (Tolerancia a Fallos Silenciosa):** Si el usuario invoca "Reiniciar Akai" o si un subproceso dependiente finaliza de forma imprevista, el sistema no debe emitir ventanas modales de error del sistema operativo (Win32 Message Boxes) ni alertas sonoras de fallo. Todo incidente debe quedar registrado en un archivo de log ligero en texto plano (`logs/akai.log`) y el sistema debe recuperarse silenciosamente.
- **RNF-5 (Independencia de Binarios Cerrados):** Ningún componente del pipeline de ejecución debe requerir compilación C/C++ ni congeladores `.exe`. El entorno virtual de Python (`.venv`) y los scripts `.py` constituyen la totalidad del código en ejecución.

---

## 7. Casos de Uso y Flujos de Interacción

### Caso de Uso 1: Invocación Instantánea desde Windows Search (Menú Inicio)
1. El usuario está trabajando en su navegador y presiona la tecla `Windows`.
2. Escribe *"Akai"* y presiona la tecla `Enter`.
3. Windows ejecuta `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`.
4. El proceso detecta que la instancia principal de Akai ya está en memoria y le envía una señal `WAKE_LISTENING` vía IPC local.
5. El proceso secundario se cierra en menos de 50 ms.
6. La instancia principal despierta de `STANDBY`: el Dock Compacto emerge suavemente en la esquina inferior derecha sobre el reloj de Windows con el orbe en rojo carmesí y entra a modo `LISTENING`.
7. El usuario formula su petición verbalmente de inmediato: *"Oye Akai, busca el archivo reporte de ventas"*.
8. Akai procesa y responde sin haber mostrado ninguna ventana de consola negra.

### Caso de Uso 2: Inicio Silencioso con Windows al Encender el Equipo
1. El usuario enciende su computadora y Windows inicia sesión en el escritorio.
2. Windows ejecuta automáticamente los elementos de la carpeta `Startup`, ejecutando `Akai.lnk` con `pythonw.exe`.
3. Akai inicializa su entorno, carga la configuración de monitores y el modelo ONNX de wake word, monta el icono en la bandeja del sistema (*System Tray*) y entra a `STANDBY`.
4. En pantalla no se abre ninguna consola negra ni ventana flotante. La barra de tareas no tiene botones de Akai.
5. El usuario abre el Administrador de Tareas y en la pestaña 'Aplicaciones de inicio' observa a `Akai` con su icono oficial, con estado "Habilitado" y bajo impacto de inicio.
6. El usuario dice *"Oye Akai"* y el asistente despierta normalmente.

### Caso de Uso 3: Interacción Directa desde la Bandeja del Sistema (System Tray)
1. El usuario prefiere no usar la voz para la wake word porque hay ruido en la habitación.
2. Hace un solo clic izquierdo sobre el icono de Akai en los iconos ocultos de la bandeja del sistema.
3. El Dock de Akai se despliega inmediatamente en estado `LISTENING` con el micrófono abierto.
4. El usuario dice directamente: *"Abre Spotify"*.
5. Akai ejecuta la acción y vuelve a reposar sin requerir wake word previa.

### Caso de Uso 4: Cierre Limpio del Sistema desde el Tray
1. El usuario hace clic derecho en el icono de Akai en la bandeja del sistema.
2. Selecciona la opción **"Salir de Akai"**.
3. El sistema cancela el loop de audio, finaliza la sesión de `agy.exe`, cierra PyWebView, elimina el icono del tray y libera el proceso.
4. No queda ningún proceso huérfano de Python, PyWebView ni Antigravity en memoria.

---

## 8. Casos Límite y Contingencias

1. **Invocación Múltiple Acelerada (Spam de Win + Akai + Enter):** Si el usuario presiona repetidamente el acceso directo, múltiples procesos secundarios nacerán simultáneamente. Cada uno intentará conectarse al canal IPC, enviará el pulso de wake y morirá. El canal de la instancia principal debe ser idempotente: si ya está en `LISTENING` o `SPEAKING`, no debe reiniciar el estado bruscamente ni corromper el pipeline de audio.
2. **Acceso Directo Ejecutado Cuando Akai NO está Corriendo:** Si el usuario no tiene habilitado el autoarranque y abre Akai por primera vez desde el Menú Inicio, el Mutex Win32 detectará que no hay instancia previa; el proceso se convertirá en la instancia principal, creará el tray icon, montará el listener IPC y pasará inmediatamente a `LISTENING` para atender de inmediato al usuario que la acaba de invocar.
3. **Fallo en Creación de Icono en Bandeja (Explorer Restart):** Si el explorador de Windows (`explorer.exe`) se reinicia o crashea mientras Akai está corriendo, la API de Win32 pierde los iconos del tray. El módulo del tray debe capturar el mensaje `TaskbarCreated` de Win32 para re-inyectar el icono de Akai automáticamente sin requerir reiniciar la aplicación.
4. **Permisos de Escritura en Carpetas de Menú Inicio:** La carpeta `%AppData%\Microsoft\Windows\Start Menu\Programs\` pertenece al perfil del usuario actual, por lo que la creación del acceso directo no requiere elevación administrativa (UAC), evitando cuadros de confirmación molestos.
5. **Colisión de Puertos o Fallo en Canal IPC:** Si se utiliza socket local en lugar de Named Pipe y el puerto predeterminado estuviera ocupado, el sistema debe contemplar fallback a un puerto alternativo o empleo prioritario de Named Pipes Win32 (`\\.\pipe\Akai_IPC_SingleInstance`), que son inmunes a ocupación de puertos TCP.

---

## 9. Fuera de Alcance

- **Compilación a `.exe` Cerrado (PyInstaller / Nuitka):** Excluido categóricamente por la directiva de código abierto y edición en caliente.
- **Acceso Directo en el Escritorio:** Excluido por decisión de diseño del usuario (escritorio limpio).
- **Instalador Tradicional MSI / InnoSetup:** No se utilizarán instaladores convencionales pesados; la integración con el sistema se realiza mediante un script de setup/instalación ligero en Python puro dentro del mismo repositorio.
- **Ecosistema MCP Propio de Akai (Roadmap Secciones 6.4 y 6.5):** Domótica con Home Assistant, GitHub MCP y portabilidad a Claude quedan reservadas para fases post-v1.0.
- **Entrada de Texto en la UI:** La filosofía de diseño audio-reactiva se mantiene; no se incorporarán cuadros de texto en el Dock ni en las ventanas flotantes.

---

## 10. Criterios de Aceptación y Finalización

1. **Ejecución Silenciosa Verificada (Zero-Binary Startup):**
   - Akai inicia ejecutando `.venv\Scripts\pythonw.exe src\backend\core.py`.
   - Cero aparición de consolas de comandos negras (CMD/PowerShell) al inicio o durante el uso.
2. **Integración en Menú Inicio y Startup:**
   - Existe el acceso directo `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`.
   - Windows Search localiza a Akai al teclear "Akai" y presionar Enter.
   - Existe el acceso directo `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk`.
   - Akai aparece en 'Administrador de Tareas > Aplicaciones de inicio'.
   - El escritorio del usuario no contiene ningún acceso directo de Akai.
3. **Single-Instance IPC Operativo:**
   - Si Akai ya está en segundo plano y se invoca `Akai.lnk`, el nuevo proceso finaliza de inmediato (<150 ms) y la instancia principal se despierta en estado `LISTENING` sobre el reloj.
4. **Bandeja del Sistema (System Tray) Funcional:**
   - Icono oficial visible en los Hidden Icons de Windows.
   - Clic izquierdo despierta a Akai a `LISTENING`.
   - Clic derecho despliega menú con "Despertar Akai", "Reiniciar Akai" y "Salir de Akai".
   - "Salir de Akai" finaliza todos los hilos y subprocesos limpiamente sin dejar residuos.
   - Tooltip dinámico refleja los cambios de estado del asistente.
5. **Barra de Tareas Limpia e Icono Oficial:**
   - `ShowInTaskbar = False` verificado: ningún botón en la barra de tareas al desplegarse el Dock o la ventana grande.
   - Alt+Tab y Administrador de Tareas muestran el icono oficial de Akai (`assets/akai.ico`) y no la serpiente de Python.
6. **Iconografía Multirresolución Generada:**
   - Existe `assets/akai.ico` generado desde `assets/Akai-Logo.png` con capas de 16, 32, 48, 64, 128 y 256 px.
7. **Cancelación Inmediata de Micrófono y Descarte de Audio en Standby:**
   - Al pulsar el botón `✕` (o invocar Standby) durante el estado `LISTENING`, el micrófono se corta de inmediato (cero espera por timeouts de 10s o 45s).
   - Cualquier audio parcial capturado se descarta y no se envía a transcripción ni al LLM.
   - Akai entra a `STANDBY` en silencio total con escucha pasiva reactivada.
8. **Flujo Git de Release v1.0 Ejecutado:**
   - Merge completado a `main`.
   - Tag oficial `v1.0.0` creado.
   - Rama `develop` saneada y activa.
   - `MEMORY.md` y `docs/roadmap.md` actualizados.
9. **Verificación de Reglas Constitucionales y RNF:**
   - Consumo de CPU en `STANDBY` en ~0.00%.
   - VRAM dedicada en 0 MB en la RTX 2060.
   - Tolerancia a fallos silenciosa: cero ventanas modales de error de Windows.
