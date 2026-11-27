# Tareas de Implementación — Spec 013: Integración Nativa en Windows y Cierre de Versión 1.0

Este documento contiene el desglose secuencial de tareas atómicas para la implementación de la especificación `spec.md`. Cada tarea debe ejecutarse de forma independiente, verificarse manualmente y marcarse con `[x]` al concluir.

---

## Fase 1: Iconografía Oficial y Utilidad de Setup

- [x] **T1. Generador de Iconografía y Utilidad de Setup (`tools/setup_system_integration.py`).** RF-4, RF-20, RF-21
  - Crear el script `tools/setup_system_integration.py` que verifique e instale `pillow` y `pystray` en `.venv` si faltasen.
  - Implementar la función `compile_iconography()` para procesar `assets/Akai-Logo.png` (4167×4167) y compilar `assets/akai.ico` con capas multirresolución en 256×256, 128×128, 64×64, 48×48, 32×32 y 16×16 px en formato RGBA con muestreo Lanczos.
  - Hecho cuando: Ejecutar `python tools/setup_system_integration.py --only-icons` genera exitosamente `assets/akai.ico` con un peso de ~100-150 KB, conteniendo las 6 dimensiones verificables en el visor de iconos de Windows sin pérdida de nitidez.

- [x] **T2. Generador de Accesos Directos en Start Menu y Startup (`tools/setup_system_integration.py`).** RF-4, RF-5, RF-6, RF-7, RF-8, RF-9
  - Incorporar en el script la función `install_shortcuts()` usando PowerShell con `WScript.Shell` (sin ventanas, `CREATE_NO_WINDOW`).
  - Crear el acceso del Menú Inicio en `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk` apuntando a `.venv\Scripts\pythonw.exe src\backend\core.py --wake` con directorio de trabajo en la raíz del repo y el icono `assets/akai.ico`.
  - Crear el acceso de inicio automático en `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk` apuntando a `.venv\Scripts\pythonw.exe src\backend\core.py --startup`.
  - Asegurar la prohibición estricta de crear accesos directos en `%UserProfile%\Desktop`.
  - Hecho cuando: Ejecutar `python tools/setup_system_integration.py` crea ambos `.lnk` con sus argumentos e iconos correspondientes, Windows Search localiza "Akai" al presionar la tecla Windows, Akai aparece en 'Administrador de Tareas > Aplicaciones de inicio', y el escritorio permanece inmaculado.

---

## Fase 2: Control de Instancia Única y Canal IPC

- [x] **T3. Módulo de Control de Instancia Única y Servidor IPC (`src/backend/single_instance.py`).** RF-10, RF-11, RF-12
  - Crear `src/backend/single_instance.py` con la clase `SingleInstanceManager`.
  - Implementar la adquisición de Mutex Win32 (`Global\Akai_OS_Assistant_SingleInstance_Mutex` con fallback a `Local\...` en caso de restricciones de privilegios) usando `ctypes.windll.kernel32.CreateMutexW`.
  - Implementar el canal IPC mediante Named Pipe Win32 (`\\.\pipe\Akai_IPC_SingleInstance`) con fallback a socket loopback (`127.0.0.1:49888`):
    - Instancia primaria: hilo listener en segundo plano que escucha directivas `WAKE_LISTENING\n`, responde `ACK\n` y ejecuta un callback para despertar a Akai.
    - Proceso secundario: función `send_wake_signal()` que se conecta al pipe, transmite `WAKE_LISTENING\n`, recibe `ACK\n` y retorna `True` en <50 ms.
  - Implementar liberación limpia de recursos (`release()`).
  - Hecho cuando: Un script de prueba manual que instancie `SingleInstanceManager` confirma que una primera llamada retorna `is_primary = True`, y una segunda llamada concurrente detecta la instancia previa, envía la señal por el pipe y sale de inmediato con código 0.

---

## Fase 3: Integración de System Tray Nativo

- [x] **T4. Gestor de Bandeja del Sistema y Menú Contextual (`src/backend/tray_manager.py`).** RF-13, RF-14, RF-15, RF-16
  - Crear `src/backend/tray_manager.py` con la clase `TrayManager` basada en `pystray`.
  - Cargar `assets/akai.ico` y configurar el menú contextual:
    - "Despertar Akai" (marcado como acción por defecto / `default=True` para vincularse al clic izquierdo o doble clic en Windows).
    - "Reiniciar Akai" (vinculado a `on_restart_callback`).
    - "Salir de Akai" (vinculado a `on_exit_callback`).
  - Implementar `update_status(state: str)` para sincronizar el tooltip dinámico del tray icon (`icon.title`) con los estados (`STANDBY`, `LISTENING`, `THINKING`, `SPEAKING`, `MINI_MODE`).
  - Implementar `start()` mediante `icon.run_detached()` para operar en un hilo daemon desacoplado y `stop()` para retirar el icono del área de notificación limpiamente.
  - Hecho cuando: Al ejecutar el módulo, aparece el icono del icosaedro carmesí en los iconos ocultos de la bandeja; al pasar el cursor muestra el tooltip, y al interactuar dispara los callbacks definidos sin congelar el hilo principal.

---

## Fase 4: Cancelación Inmediata de Captura y Descarte de Audio

- [x] **T5. Cancelación Instantánea del Micrófono y Purgado de Buffers en `audio_engine.py`.** RF-22
  - Modificar `src/backend/audio_engine.py` incorporando un evento `self._abort_listen = threading.Event()` y reteniendo la referencia al stream de captura activo.
  - Implementar el método `abort_recording()` que activa `_abort_listen` y aborta inmediatamente el stream de PyAudio subyacente de `speech_recognition`, desbloqueando `r.listen()` de inmediato.
  - En `_record_and_transcribe()`, evaluar `if self._abort_listen.is_set(): return None` inmediatamente después de salir de la captura para descartar cualquier buffer acumulado, evitando invocar `recognize_google`, `on_processing`, `on_command` o `on_timeout`.
  - Asegurar la reanudación transparente y sin latencia del bucle de escucha pasiva de Wake Word con OpenWakeWord ONNX en estado de reposo (~0% CPU).
  - Hecho cuando: Si se llama a `abort_recording()` durante la escucha activa del micrófono, la captura se interrumpe en <10 ms, la transcripción se descarta por completo y el motor queda listo para escuchar "Oye Akai" nuevamente sin que se envíen comandos al LLM.

---

## Fase 5: Supresión de Barra de Tareas, Inyección de Icono y Orquestación Principal

- [x] **T6. Ocultación de Barra de Tareas y Supresión de Python en `core.py`.** RF-18, RF-19
  - En `on_dock_before_show()` y `on_expanded_before_show()`, configurar a nivel de WinForms `form.ShowInTaskbar = False` tanto para `dock_window` como para `expanded_window`.
  - Cargar el icono oficial `assets/akai.ico` y asignarlo a `form.Icon` en ambas ventanas.
  - Enviar mensajes Win32 `WM_SETICON` (0x0080) con el HICON correspondiente para garantizar que Alt+Tab y el Administrador de Tareas muestren el icono de Akai y se suprima definitivamente el icono genérico de Python.
  - Hecho cuando: Al abrir o desplegar el Dock y la Ventana Grande, no aparece ningún botón en la barra de tareas de Windows, y en Alt+Tab se visualiza el logotipo oficial de Akai.

- [x] **T7. Integración Completa de Ciclo de Vida, Banderas CLI y Manejadores de Tray en `core.py`.** RF-1, RF-2, RF-3, RF-10, RF-11, RF-12, RF-14, RF-15, RF-16, RF-17, RF-22
  - En el punto de entrada de `core.py`:
    - Evaluar instancia única con `SingleInstanceManager`: si es proceso secundario, invocar `send_wake_signal()` y salir con `sys.exit(0)`.
    - Evaluar banderas `--startup` / `--standby` vs `--wake`:
      - Si inicia con `--startup`, permanecer invisible en `STANDBY`.
      - Si inicia con `--wake` (o sin banderas), arrancar la instancia principal e invocar de inmediato `on_wake_from_ipc()` para atender al usuario en `LISTENING`.
  - Integrar `TrayManager` en el backend conectando las acciones de despertar, reiniciar y salir.
  - Conectar las actualizaciones de estado del asistente a `tray_manager.update_status()`.
  - Implementar `restart_akai()`: apagado ordenado de servicios, liberación del Mutex Win32, invocación de nueva instancia mediante `subprocess.Popen([sys.executable, core_py_path, "--standby"], creationflags=0x08000000)` y salida limpia del proceso actual.
  - Implementar `exit_akai()`: apagado ordenado total (audio, antigravity daemon, everything, PyWebView, Mutex) y salida con `sys.exit(0)`.
  - Conectar `request_standby()` y `standby_completed()` con `audio_engine.abort_recording()` para cancelar la captura al presionar el botón `✕`.
  - Hecho cuando: La aplicación puede iniciarse silenciosamente con `pythonw.exe`, controlarse desde la bandeja del sistema, reiniciarse en caliente, atender peticiones de despertar desde IPC y cerrarse limpiamente sin dejar procesos zombies en memoria.

---

## Fase 6: Verificación E2E de Sistema y Auditoría de Testing

- [x] **T8. Ejecución Completa de la Planilla de Testing (`testing-checklist.md`).** RF-1 al RF-22
  - Ejecutar todas las pruebas manuales y de estrés estipuladas en `specs/013-system-integration-and-v1-release/testing-checklist.md` por el subagente de QA (`sdd-qa`).
  - Auditar la ausencia total de consolas negras CMD, la indexación en el Menú Inicio, la latencia IPC (<150 ms), el System Tray nativo, la supresión de la barra de tareas y el consumo en reposo (~0.00% CPU, 0 MB VRAM, 0 FPS).
  - Corregir de inmediato cualquier desviación detectada hasta alcanzar el 100% de casos superados (PASA).
  - Hecho cuando: La totalidad de las casillas en `testing-checklist.md` se encuentren marcadas como `[x]` con veredicto favorable.

---

## Fase 7: Protocolo de Release y Cierre de Versión 1.0.0

- [x] **T9. Protocolo Git de Release v1.0.0 y Normalización de Ramas.** RF-23
  - Realizar commit final de todos los componentes y verificar el estado inmaculado del repositorio.
  - Fusionar (*merge*) la rama activa `develop-v2` en la rama principal `main`.
  - Crear el Tag oficial anotado `v1.0.0` en `main`.
  - Eliminar la rama obsoleta anterior `develop` y renombrar formalmente la rama activa `develop-v2` como la nueva `develop`.
  - Actualizar `MEMORY.md` y `docs/roadmap.md` registrando la culminación oficial de la Versión 1.0.0 de Akai.
  - Hecho cuando: `git branch` muestra únicamente `main` y `develop`, el tag `v1.0.0` está fijado y la documentación refleja el cierre formal de la v1.0.
