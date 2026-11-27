# Planilla de Testing Exhaustiva (QA Checklist) — Spec 013: Integración Nativa en Windows y Release v1.0

Esta planilla constituye la guía de certificación técnica oficial para el subagente de calidad (`sdd-qa`) y el usuario. Todas las pruebas deben ejecutarse sobre el entorno real de Windows (AzDesktop: Ryzen 5 5500, RTX 2060, 3 monitores) sin mocks ciegos de interfaz gráfica. Cada ítem debe auditarse iterativamente y marcarse con `[x]` únicamente cuando satisfaga al 100% el criterio de aprobación.

---

## Bloque 1: Generación de Iconografía y Utilidad de Setup (`tools/setup_system_integration.py`)

- [x] **TC-01: Verificación e Instalación Autónoma de Dependencias (Pillow y Pystray)**
  - **Requisito Asociado:** RF-4, RNF-5
  - **Procedimiento:** Ejecutar en terminal activa `.venv\Scripts\python.exe tools\setup_system_integration.py --check-deps`.
  - **Resultado Esperado:** El script verifica que `pillow` y `pystray` estén instalados en el `.venv`. Si faltasen, los instala automáticamente mediante `pip install` sin requerir intervención manual ni fallar.
  - **Criterio de Aceptación:** Pasa si ambos paquetes quedan importables (`import PIL`, `import pystray`) sin errores dentro del entorno virtual.

- [x] **TC-02: Compilación de Icono Multirresolución `assets/akai.ico`**
  - **Requisito Asociado:** RF-20, RF-21
  - **Procedimiento:** Ejecutar `python tools\setup_system_integration.py --only-icons`. Inspeccionar el archivo generado `assets/akai.ico` utilizando PowerShell o una utilidad de análisis de recursos.
  - **Resultado Esperado:** Se genera el archivo `assets/akai.ico` a partir de `assets/Akai-Logo.png`. El archivo contiene exactamente 6 capas embebidas: 256×256, 128×128, 64×64, 48×48, 32×32 y 16×16 píxeles en formato RGBA de 32 bits con canal alfa.
  - **Criterio de Aceptación:** Pasa si el peso del archivo `.ico` está en el rango de ~100 a 160 KB y al previsualizarse en tamaños pequeños (16×16 y 32×32 px) las líneas del icosaedro carmesí se observan nítidas sobre fondos oscuros y claros de Windows.

- [x] **TC-03: Creación de Acceso Directo en Menú Inicio (`Start Menu`)**
  - **Requisito Asociado:** RF-4, RF-5, RF-6
  - **Procedimiento:** Ejecutar `python tools\setup_system_integration.py`. Inspeccionar la ruta `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`.
  - **Resultado Esperado:** El acceso directo existe con las siguientes propiedades:
    - *Target:* `<repo>\.venv\Scripts\pythonw.exe`
    - *Arguments:* `src\backend\core.py --wake`
    - *Working Directory:* `<repo>`
    - *Icon Location:* `<repo>\assets\akai.ico, 0`
    - *Description:* "Akai OS Assistant — Asistente ultraligero de sistema operativo"
  - **Criterio de Aceptación:** Pasa si las propiedades del acceso directo coinciden exactamente y al presionar la tecla `Windows` y teclear "Akai", Windows Search lo indexa de inmediato como aplicación disponible.

- [x] **TC-04: Creación de Acceso Directo en Inicio del Sistema (`Startup`)**
  - **Requisito Asociado:** RF-4, RF-7, RF-8
  - **Procedimiento:** Inspeccionar la ruta `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk` tras ejecutar el script de setup.
  - **Resultado Esperado:** El acceso directo existe apuntando a `pythonw.exe src\backend\core.py --startup` con el icono oficial `assets/akai.ico`.
  - **Criterio de Aceptación:** Pasa si el archivo `.lnk` reside en la carpeta `Startup` y al abrir el Administrador de Tareas (`Ctrl + Shift + Esc`) en la pestaña 'Aplicaciones de inicio' (Startup apps), `Akai` figura en la lista con su icono oficial y estado "Habilitado".

- [x] **TC-05: Verificación de Escritorio Inmaculado (Zero-Desktop-Pollution)**
  - **Requisito Asociado:** RF-9
  - **Procedimiento:** Inspeccionar `%UserProfile%\Desktop` y `C:\Users\Public\Desktop` antes y después de ejecutar `setup_system_integration.py`.
  - **Resultado Esperado:** Ningún archivo `Akai.lnk` ni acceso temporal ha sido creado en el escritorio del usuario ni en el escritorio público.
  - **Criterio de Aceptación:** Pasa si ambos directorios de escritorio se mantienen estrictamente limpios y libres de accesos directos de Akai.

---

## Bloque 2: Ejecución Silenciosa y Supresión Visual de Python (`pythonw.exe`)

- [x] **TC-06: Invocación Silenciosa sin Consola Negra (Zero-Console Window)**
  - **Requisito Asociado:** RF-1, RF-2, RNF-5
  - **Procedimiento:** Cerrar cualquier instancia previa de Akai. Ejecutar el acceso directo del Menú Inicio o invocar `.venv\Scripts\pythonw.exe src\backend\core.py --startup`.
  - **Resultado Esperado:** El proceso arranca en segundo plano. En ningún momento (ni por una fracción de segundo) se despliega una ventana de consola negra (CMD ni PowerShell).
  - **Criterio de Aceptación:** Pasa si la pantalla del escritorio permanece inalterada sin parpadeos de terminal de Windows.

- [x] **TC-07: Arranque Inicial Silencioso en Reposo (`STANDBY`)**
  - **Requisito Asociado:** RF-3, RNF-1
  - **Procedimiento:** Iniciar Akai con la bandera `--startup` (como en el booteo de Windows).
  - **Resultado Esperado:** La aplicación se carga en memoria, el icono de la bandeja del sistema aparece en Hidden Icons, las ventanas de PyWebView (`dock_window` y `expanded_window`) permanecen 100% invisibles (`Opacity = 0.0` / colapsadas), el visualizador 3D no renderiza (0 FPS) y el micrófono escucha pasivamente la wake word.
  - **Criterio de Aceptación:** Pasa si no se dibuja ninguna ventana en pantalla y el Administrador de Tareas reporta 0.00% de CPU y 0 MB de VRAM dedicada.

- [x] **TC-08: Supresión Absoluta de Botones en la Barra de Tareas (`ShowInTaskbar = False`)**
  - **Requisito Asociado:** RF-18
  - **Procedimiento:** Con Akai en reposo, pronunciar *"Oye Akai"* para desplegar el Dock Compacto. Luego invocar una consulta que despliegue la Ventana Grande (o expandir con el botón de expansión).
  - **Resultado Esperado:** Tanto el Dock sobre el reloj como la Ventana Grande se muestran y operan normalmente sobre el escritorio, pero en la barra de tareas de Windows **no se crea ningún botón, pestaña ni indicador**.
  - **Criterio de Aceptación:** Pasa si la barra de tareas permanece 100% libre de pestañas de Akai mientras ambas ventanas están activas y visibles.

- [x] **TC-09: Erradicación del Icono de Python en Alt+Tab y Administrador de Tareas**
  - **Requisito Asociado:** RF-19
  - **Procedimiento:** Con el Dock o la Ventana Grande visibles en pantalla, presionar `Alt + Tab` para abrir el conmutador de ventanas de Windows, e inspeccionar el proceso en el Administrador de Tareas.
  - **Resultado Esperado:** En el selector `Alt + Tab` y en el árbol del Administrador de Tareas, el proceso de Akai exhibe el icono del icosaedro carmesí (`assets/akai.ico`). La serpiente genérica de Python queda completamente erradicada.
  - **Criterio de Aceptación:** Pasa si no se visualiza el icono por defecto de Python en ninguna interfaz de shell de Windows.

---

## Bloque 3: Control de Instancia Única e IPC (`single_instance.py`)

- [x] **TC-10: Detección y Adquisición de Mutex Win32 Primario**
  - **Requisito Asociado:** RF-10
  - **Procedimiento:** Iniciar una primera instancia de Akai. Verificar en Process Explorer o mediante script de diagnóstico que el Mutex `Global\Akai_OS_Assistant_SingleInstance_Mutex` (o `Local\...`) ha sido creado y está retenido por el proceso principal.
  - **Resultado Esperado:** La instancia principal retiene el Mutex durante toda su ejecución.
  - **Criterio de Aceptación:** Pasa si el identificador de exclusión mutua se mantiene asignado al PID de Akai.

- [x] **TC-11: Invocación de Proceso Secundario y Terminación Instantánea (<100 ms)**
  - **Requisito Asociado:** RF-11, RNF-2
  - **Procedimiento:** Con Akai ya corriendo en memoria, ejecutar nuevamente el acceso directo del Menú Inicio (o comando `.venv\Scripts\pythonw.exe src\backend\core.py --wake`).
  - **Resultado Esperado:** El nuevo proceso secundario detecta el Mutex ocupado, transmite la señal `WAKE_LISTENING` a través del canal IPC local, recibe confirmación `ACK` y se auto-termina de inmediato con código de salida `0`.
  - **Criterio de Aceptación:** Pasa si el proceso secundario finaliza en menos de 100 milisegundos sin instanciar ventanas ni duplicar consumo de memoria RAM.

- [x] **TC-12: Despertar Inmediato a `LISTENING` desde Acceso Directo de Menú Inicio**
  - **Requisito Asociado:** RF-12
  - **Procedimiento:** Con Akai en reposo (`STANDBY`), presionar la tecla `Windows`, escribir "Akai" y pulsar `Enter`.
  - **Resultado Esperado:** En menos de 150 ms, la instancia principal despierta: el Dock Compacto emerge suavemente en su posición oficial sobre el reloj de Windows, el orbe 3D cambia a rojo carmesí activo y el micrófono abre la captura de audio en estado `LISTENING` para atender la orden del usuario de inmediato sin requerir que pronuncie la wake word.
  - **Criterio de Aceptación:** Pasa si el usuario puede formular su orden por voz inmediatamente después de presionar `Enter` en el Menú Inicio.

- [x] **TC-13: Invocación en Frío desde Menú Inicio (Sin Instancia Previa)**
  - **Requisito Asociado:** RF-12 (Caso Límite 2)
  - **Procedimiento:** Asegurar que ningún proceso de Akai esté en ejecución. Ejecutar el acceso directo del Menú Inicio (`Akai.lnk --wake`).
  - **Resultado Esperado:** Al no detectar instancia previa, el proceso se convierte en la instancia principal, adquiere el Mutex, inicializa el System Tray y en lugar de quedarse pasivo en Standby, despierta de inmediato a `LISTENING` sobre el reloj para atender al usuario que lo acaba de abrir.
  - **Criterio de Aceptación:** Pasa si el asistente emerge en modo de escucha activa directamente tras su primer arranque manual.

---

## Bloque 4: Integración en la Bandeja del Sistema (System Tray / `tray_manager.py`)

- [x] **TC-14: Presencia Permanente del Icono Oficial en Hidden Icons**
  - **Requisito Asociado:** RF-13
  - **Procedimiento:** Iniciar Akai y hacer clic en la flecha de iconos ocultos de la barra de tareas de Windows.
  - **Resultado Esperado:** El icono del icosaedro carmesí de Akai se encuentra visible, renderizado con alta fidelidad y sin pixelado.
  - **Criterio de Aceptación:** Pasa si el icono reside de forma estable en el área de notificación.

- [x] **TC-15: Despertar Inmediato a `LISTENING` con Clic Izquierdo**
  - **Requisito Asociado:** RF-14
  - **Procedimiento:** Con Akai en reposo (`STANDBY`), realizar un único clic izquierdo sobre el icono de Akai en la bandeja del sistema.
  - **Resultado Esperado:** El Dock Compacto emerge de inmediato sobre el reloj, el orbe pasa a color carmesí y el micrófono inicia la captura de voz (`LISTENING`).
  - **Criterio de Aceptación:** Pasa si el asistente pasa a escuchar al usuario sin requerir interacción por voz previa.

- [x] **TC-16: Menú Contextual de Clic Derecho (Opciones Mínimas)**
  - **Requisito Asociado:** RF-15
  - **Procedimiento:** Hacer clic derecho sobre el icono de Akai en la bandeja del sistema.
  - **Resultado Esperado:** Se despliega un menú contextual con al menos las siguientes opciones:
    1. "Despertar Akai"
    2. "Reiniciar Akai"
    3. "Salir de Akai"
  - **Criterio de Aceptación:** Pasa si las tres opciones se visualizan claramente y responden al clic del cursor.

- [x] **TC-17: Acción "Despertar Akai" desde Menú Contextual**
  - **Requisito Asociado:** RF-15 (Opción 1)
  - **Procedimiento:** Clic derecho en el icono del tray > Seleccionar "Despertar Akai".
  - **Resultado Esperado:** Idéntico a TC-15: Akai emerge sobre el reloj en estado `LISTENING` y abre el micrófono.
  - **Criterio de Aceptación:** Pasa si la opción despierta al asistente de forma consistente.

- [x] **TC-18: Sincronización del Tooltip Dinámico con los Estados de Akai**
  - **Requisito Asociado:** RF-16
  - **Procedimiento:** Pasar el cursor sobre el icono del tray en cada una de las fases de interacción:
    - Akai en reposo: debe mostrar *"Akai OS Assistant — En reposo"*.
    - Akai escuchando comando: debe mostrar *"Akai — Escuchando"*.
    - Akai procesando consulta: debe mostrar *"Akai — Procesando"*.
    - Akai locutando respuesta: debe mostrar *"Akai — Hablando"*.
    - Akai en modo mini (88×88): debe mostrar *"Akai — Modo Mini"*.
  - **Resultado Esperado:** El tooltip (`icon.title`) refleja fielmente el estado interno en tiempo real.
  - **Criterio de Aceptación:** Pasa si el texto flotante cambia dinámicamente según el ciclo de vida del asistente.

- [x] **TC-19: Reinicio Completo y Limpio en Caliente ("Reiniciar Akai")**
  - **Requisito Asociado:** RF-15 (Opción 2), RNF-4
  - **Procedimiento:** Con Akai en ejecución, hacer clic derecho en el tray y pulsar "Reiniciar Akai". Monitorear el Administrador de Tareas.
  - **Resultado Esperado:** El proceso actual cierra ordenadamente sus subprocesos y ventanas, libera el Mutex Win32 y lanza una nueva instancia limpia de `pythonw.exe src\backend\core.py --startup`. En la bandeja del sistema, el icono se restablece sin duplicarse. No quedan procesos residuales de la sesión anterior.
  - **Criterio de Aceptación:** Pasa si el PID de Akai se renueva y la aplicación vuelve a operar en `STANDBY` sin mostrar alertas de error ni consolas negras.

- [x] **TC-20: Salida Ordenada y Apagado Total ("Salir de Akai")**
  - **Requisito Asociado:** RF-17
  - **Procedimiento:** Clic derecho en el tray > Seleccionar "Salir de Akai".
  - **Resultado Esperado:** 
    1. Se detiene el hilo de audio y wake word.
    2. Se envía la señal de terminación al subproceso `agy.exe` (AntigravityDaemon).
    3. Se detiene Everything CLI (`es.exe`).
    4. Se destruyen las ventanas de PyWebView.
    5. Se elimina el icono del área de notificación.
    6. Se libera el Mutex Win32 y el proceso termina con código `0`.
  - **Criterio de Aceptación:** Pasa si en el Administrador de Tareas no queda ningún proceso huérfano de `pythonw.exe`, `agy.exe`, `es.exe` ni PyWebView.

---

## Bloque 5: Cancelación Inmediata de Captura de Micrófono (`audio_engine.py`)

- [x] **TC-21: Cancelación Inmediata al Pulsar Botón '✕' durante `LISTENING` (<10 ms)**
  - **Requisito Asociado:** RF-22
  - **Procedimiento:** Pronunciar *"Oye Akai"* para abrir el micrófono en `LISTENING` (ventana de captura de hasta 45s). Antes de que expiren los 10s de espera o mientras se está en silencio, pulsar el botón de cierre manual `✕` (`#btn-close-dock`) en el visualizador.
  - **Resultado Esperado:** 
    1. El Dock inicia inmediatamente la animación de colapso hacia la barra de tareas.
    2. El backend invoca `audio_engine.abort_recording()`, cortando el stream de captura en menos de 10 milisegundos (sin esperar los 10s ni los 45s de timeout).
    3. Akai pasa a `STANDBY` en silencio total.
  - **Criterio de Aceptación:** Pasa si la ventana se oculta de inmediato y el micrófono queda cerrado sin retardo perceptible.

- [x] **TC-22: Descarte y Purgado de Audio Parcial (Sin Falsas Activaciones ni Tokens al LLM)**
  - **Requisito Asociado:** RF-22
  - **Procedimiento:** Despertar a Akai a `LISTENING`. Comenzar a hablar una frase a medias: *"Oye Akai, quiero que busques..."* y presionar inmediatamente el botón `✕` (o invocar Standby) a mitad de la locución.
  - **Resultado Esperado:** El hilo de captura aborta de inmediato. El buffer de audio acumulado es purgado y descartado. **No se envía a Google STT**, **no se transcribe texto** y **no se envía ninguna solicitud a Gemini en Antigravity**. Akai permanece en `STANDBY`.
  - **Criterio de Aceptación:** Pasa si el log confirma el aborto limpio y el asistente no vuelve a abrirse solo segundos después con una respuesta a la frase incompleta.

- [x] **TC-23: Reactivación Inmediata de Escucha Pasiva tras Cancelación**
  - **Requisito Asociado:** RF-22
  - **Procedimiento:** Inmediatamente después de pulsar `✕` y abortar la captura (TC-21/TC-22), volver a pronunciar *"Oye Akai"* con voz normal.
  - **Resultado Esperado:** El motor de OpenWakeWord ONNX retoma la escucha de forma instantánea. Al pronunciar la wake word, Akai despierta fluidamente como en un ciclo normal.
  - **Criterio de Aceptación:** Pasa si el flujo de reactivación es 100% receptivo sin deadlocks ni colisiones de hardware de audio.

---

## Bloque 6: Pruebas de Estrés, Concurrencia y Resiliencia

- [x] **TC-24: Estrés por Spam Concurrente de Menú Inicio (`Win + Akai + Enter` Repetido)**
  - **Requisito Asociado:** RF-11, RF-12 (Caso Límite 1)
  - **Procedimiento:** Con Akai en ejecución, abrir el Menú Inicio y pulsar `Enter` 5 veces de forma muy rápida y consecutiva (o ejecutar en un bucle PowerShell 5 llamadas simultáneas a `Akai.lnk`).
  - **Resultado Esperado:** Cada proceso secundario envía el pulso de wake y termina en <100 ms. La instancia principal recibe los pulsos de forma idempotente: se mantiene en `LISTENING` sin reiniciar de golpe el visualizador, sin romper el hilo de audio y sin crashear.
  - **Criterio de Aceptación:** Pasa si no se generan ventanas duplicadas, ningún proceso secundario queda colgado y la instancia principal permanece estable atendiendo la escucha.

- [x] **TC-25: Resiliencia ante Reinicio Forzado de Explorer (`explorer.exe`)**
  - **Requisito Asociado:** RF-13 (Caso Límite 3)
  - **Procedimiento:** Con Akai en reposo, abrir el Administrador de Tareas, buscar "Explorador de Windows" y pulsar "Reiniciar tarea" (o ejecutar `taskkill /F /IM explorer.exe && start explorer.exe`).
  - **Resultado Esperado:** Al reiniciar el shell de Windows, Akai no crashea ni emite mensajes de error. El icono del System Tray se restaura en el área de notificación (o se mantiene recuperable) y Akai continúa respondiendo normalmente a la wake word *"Oye Akai"*.
  - **Criterio de Aceptación:** Pasa si el asistente sobrevive al reinicio de la barra de tareas de Windows sin excepciones no controladas.

- [x] **TC-26: Manejo de Caída de Red durante Transcripción o Inferencia**
  - **Requisito Asociado:** RNF-4
  - **Procedimiento:** Desconectar la conexión a internet (o desactivar Wi-Fi/Ethernet) mientras Akai está en estado `THINKING` procesando una consulta.
  - **Resultado Esperado:** El sistema registra el error de red en `logs/akai.log`. No se muestra ningún cuadro modal de error de Win32 en la pantalla del usuario. El Dock muestra el estado visual sutil carmesí o vuelve suavemente a Standby tras un mensaje de fallo no intrusivo.
  - **Criterio de Aceptación:** Pasa si no se bloquea la interfaz gráfica y el sistema regresa a su estado de reposo de forma silenciosa.

---

## Bloque 7: Verificación de Reglas Constitucionales y Métricas Zero-Bloatware

- [x] **TC-27: Consumo Nulo en Reposo (CPU ~0.00% y VRAM 0 MB)**
  - **Requisito Asociado:** RNF-1
  - **Procedimiento:** Dejar a Akai en estado `STANDBY` durante 3 minutos. Monitorear mediante Administrador de Tareas / HWMonitor / NVIDIA-SMI el consumo de CPU y la memoria de la GPU RTX 2060.
  - **Resultado Esperado:**
    - Consumo de CPU promedio: **~0.00%** (con picos esporádicos <0.5% en la inferencia del modelo ONNX de wake word).
    - VRAM Dedicada consumida en la GPU: estrictamente **0 MB**.
    - Visualizador WebGL Three.js: **0 FPS** (el ciclo de renderizado permanece congelado/suspendido).
  - **Criterio de Aceptación:** Pasa si se cumplen estrictamente las tres métricas constitucionales de bajo consumo.

- [x] **TC-28: Huella de Memoria RAM Residual del Proceso Principal**
  - **Requisito Asociado:** RNF-3
  - **Procedimiento:** Medir la memoria privada comprometida (*Private Working Set*) de `pythonw.exe` en el Administrador de Tareas con el System Tray y el IPC activos.
  - **Resultado Esperado:** La incorporación de `pystray` y el servidor IPC no añaden más de 5 MB de RAM. El proceso completo de Akai en reposo se mantiene por debajo de 120 MB de memoria RAM.
  - **Criterio de Aceptación:** Pasa si el consumo total de RAM no sobrepasa el límite establecido.

- [x] **TC-29: Tolerancia a Fallos Silenciosa (Zero-OS Error Dialogs)**
  - **Requisito Asociado:** RNF-4
  - **Procedimiento:** Provocar intencionalmente fallos de contingencia (ej. llamar a reiniciar cuando un subproceso está bloqueado, simular entrada vacía en STT).
  - **Resultado Esperado:** En ningún caso Windows emite alertas acústicas del sistema (*critical stop beep*) ni ventanas modales de Win32 (`MessageBox`). Todo evento se anota limpiamente en el log de texto plano y el sistema continúa operando.
  - **Criterio de Aceptación:** Pasa si se cumple al 100% la directiva de tolerancia a fallos silenciosa.

---

## Bloque 8: Certificación de Release y Protocolo Git v1.0.0

- [ ] **TC-30: Integración de Ramas en Git y Creación de Tag `v1.0.0`**
  - **Requisito Asociado:** RF-23
  - **Procedimiento:** Ejecutar las instrucciones del protocolo de release de la especificación:
    1. Confirmar que el directorio de trabajo esté limpio sin archivos temporales remanentes.
    2. Fusionar los cambios aprobados de `develop-v2` en `main`.
    3. Crear el tag anotado `v1.0.0` en `main`.
    4. Eliminar la rama obsoleta remanente `develop` y renombrar formalmente la rama activa `develop-v2` como la nueva `develop`.
  - **Resultado Esperado:** El historial de Git refleja la versión 1.0.0 consolidada en `main`, con el tag oficial `v1.0.0` accesible y las ramas locales normalizadas a `main` y `develop`.
  - **Criterio de Aceptación:** Pasa si `git tag -l "v1.0.0"` y `git branch` muestran el estado saneado y alineado con las directivas del proyecto.

- [ ] **TC-31: Actualización de Memoria Continua (`MEMORY.md`) y `docs/roadmap.md`**
  - **Requisito Asociado:** RF-23
  - **Procedimiento:** Verificar que `MEMORY.md` y `docs/roadmap.md` hayan sido actualizados registrando el cierre formal de la Spec 013 y el hito de la Versión 1.0.0 de Akai OS Assistant.
  - **Resultado Esperado:** La documentación refleja fielmente la culminación de la versión 1.0, las características nativas implementadas y la hoja de ruta para versiones futuras.
  - **Criterio de Aceptación:** Pasa si ambos documentos contienen los registros correspondientes sin sobrescribir el contexto base preexistente.
