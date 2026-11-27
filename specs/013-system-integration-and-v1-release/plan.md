# Plan de Arquitectura Técnica — Spec 013: Integración Nativa en Windows y Cierre de Versión 1.0

## 1. Resumen Ejecutivo y Visión Arquitectónica

El presente plan establece el diseño técnico para transformar a Akai de un asistente anclado a una consola de desarrollo en una **aplicación nativa residente de Windows**, culminando el hito de la **Versión Oficial 1.0.0 (v1.0)**. 

El diseño se fundamenta en seis pilares innegociables:
1. **Zero-Binary Startup & Open Source:** Ejecución 100% en código abierto e interpretable mediante `.venv\Scripts\pythonw.exe`, erradicando consolas negras sin recurrir a congeladores binarios (`.exe`).
2. **Setup Explícito e Iconografía Multirresolución:** Un script autónomo (`tools/setup_system_integration.py`) que genera el archivo `assets/akai.ico` (256 a 16 px) e inyecta accesos directos exclusivamente en `Start Menu` y `Startup`, manteniendo el escritorio del usuario estrictamente limpio.
3. **Control de Instancia Única (Single-Instance IPC):** Mutex Win32 acoplado a un canal de comunicación entre procesos ultrarrápido (<50 ms) que despierta la instancia residente a modo `LISTENING` al invocar el acceso directo, finalizando el proceso secundario de inmediato.
4. **Bandeja del Sistema Residente (System Tray):** Presencia permanente y discreta en los iconos ocultos de Windows mediante `pystray`, con soporte de clic izquierdo (despertar a escuchar), clic derecho (despertar, reinicio en caliente y salida limpia) y tooltip reactivo de estado.
5. **Supresión Visual Total de Python:** Ocultación permanente de la barra de tareas (`form.ShowInTaskbar = False`) e inyección del icono oficial en Win32 y WinForms para conmutador de tareas (Alt+Tab) y Administrador de Tareas.
6. **Cancelación Inmediata de Micrófono y Descarte de Audio:** Aborto instantáneo (<10 ms) del hilo de captura y descarte de buffers de voz al entrar en `STANDBY` o presionar `✕`, evitando desperdicio de tokens y falsas activaciones.

---

## 2. Contexto y Filosofía Zero-Bloatware

Akai opera bajo la directiva de hardware del usuario: estación de trabajo con AMD Ryzen 5 5500, NVIDIA RTX 2060 (6GB) y 3 monitores. Toda integración con el sistema operativo debe respetar las siguientes métricas en reposo (`STANDBY`):
- **CPU:** ~0.00% (picos <0.5% en detección pasiva de wake word con OpenWakeWord ONNX).
- **VRAM:** Estrictamente **0 MB** en la RTX 2060.
- **FPS WebGL:** **0 FPS** (el visualizador 3D Three.js suspende su bucle `requestAnimationFrame`).
- **RAM adicional:** <5 MB para el gestor del tray y el listener IPC combinados.
- **Ventanas:** 0 consolas negras CMD/PowerShell visibles en cualquier etapa del ciclo de vida.

---

## 3. Arquitectura de Módulos y Componentes

```
A.K.A.I. Root
├── assets/
│   ├── Akai-Logo.png               # Fuente de alta resolución (4167x4167)
│   └── akai.ico                    # [NUEVO] Icono multirresolución compilado (256-16px)
├── tools/
│   └── setup_system_integration.py # [NUEVO] Script explícito de iconografía y accesos directos
├── src/
│   └── backend/
│       ├── single_instance.py      # [NUEVO] Mutex Win32 y Named Pipe / Socket IPC Server
│       ├── tray_manager.py         # [NUEVO] Bandeja del sistema con pystray y menú contextual
│       ├── audio_engine.py         # [MODIFICADO] Cancelación instantánea y abort de captura
│       └── core.py                 # [MODIFICADO] Orquestador de ciclo de vida, WinForms ShowInTaskbar
```

### Componente 1: Script de Integración de Sistema (`tools/setup_system_integration.py`)
- **Propósito:** Ejecución explícita (una sola vez) para configurar el entorno sin sobrecargar el arranque diario de `core.py`.
- **Funcionalidades:**
  1. *Verificación/Instalación de Dependencias:* Comprueba la presencia de `pillow` y `pystray` en el entorno virtual activo. Si faltan, ejecuta `pip install pillow pystray` mediante subproceso silencioso.
  2. *Compilación de Iconografía (`compile_iconography()`):* Lee `assets/Akai-Logo.png` y genera `assets/akai.ico` conteniendo capas optimizadas en 256×256, 128×128, 64×64, 48×48, 32×32 y 16×16 px en formato RGBA de 32 bits con algoritmo de remuestreo `Resampling.LANCZOS`.
  3. *Creación de Acceso Directo en Menú Inicio (`create_start_menu_shortcut()`):*
     - Ruta: `%AppData%\Microsoft\Windows\Start Menu\Programs\Akai.lnk`
     - Target: `<repo>\.venv\Scripts\pythonw.exe`
     - Arguments: `src\backend\core.py --wake`
     - Working Directory: `<repo>`
     - IconLocation: `<repo>\assets\akai.ico, 0`
     - Description: "Akai OS Assistant — Asistente ultraligero de sistema operativo"
  4. *Creación de Acceso Directo en Startup (`create_startup_shortcut()`):*
     - Ruta: `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk`
     - Target: `<repo>\.venv\Scripts\pythonw.exe`
     - Arguments: `src\backend\core.py --startup`
     - Working Directory: `<repo>`
     - IconLocation: `<repo>\assets\akai.ico, 0`
     - Description: "Akai OS Assistant — Arranque automático en segundo plano"
  5. *Mecanismo de Creación:* Invoca PowerShell sin ventana (`creationflags=0x08000000`) instanciando el objeto COM `WScript.Shell`, garantizando compatibilidad nativa en Windows 10/11 sin dependencias externas pesadas (`pywin32`).
  6. *Política de Escritorio:* Prohibición expresa de escribir en `%UserProfile%\Desktop`.

### Componente 2: Gestor de Instancia Única e IPC (`src/backend/single_instance.py`)
- **Propósito:** Prevenir instancias duplicadas en memoria y permitir que invocaciones desde el Menú Inicio despierten inmediatamente a la instancia residente.
- **Clase `SingleInstanceManager`:**
  - `acquire_mutex() -> bool`:
    - Intenta crear el Mutex Win32 con nombre `Global\Akai_OS_Assistant_SingleInstance_Mutex` mediante `ctypes.windll.kernel32.CreateMutexW`. Si falla por permisos UAC, recurre a `Local\Akai_OS_Assistant_SingleInstance_Mutex`.
    - Si `GetLastError() == ERROR_ALREADY_EXISTS (183)`, determina que ya existe un proceso activo y retorna `False`.
    - Si se obtiene el Mutex con éxito, lo retiene en memoria y retorna `True` (instancia primaria).
  - `send_wake_signal() -> bool`:
    - Ejecutado por el proceso secundario.
    - Se conecta prioritariamente al Named Pipe `\\.\pipe\Akai_IPC_SingleInstance` (o socket TCP loopback `127.0.0.1:49888` en caso de fallo de Named Pipe).
    - Envía la directiva de texto `WAKE_LISTENING\n`.
    - Espera la confirmación `ACK\n` con timeout de 500 ms.
    - Retorna `True` indicando señal entregada.
  - `start_listener(on_wake_callback)`:
    - Ejecutado exclusivamente por la instancia primaria en un hilo en segundo plano (`threading.Thread(daemon=True)`).
    - Abre el Named Pipe Server con `ctypes.windll.kernel32.CreateNamedPipeW` en bucle de escucha.
    - Al recibir `WAKE_LISTENING`, responde `ACK` y dispara `on_wake_callback()` de forma asíncrona y segura.
  - `release()`:
    - Cierra el Named Pipe / socket y llama a `CloseHandle` del Mutex al apagar Akai.

### Componente 3: Gestor de Bandeja del Sistema (`src/backend/tray_manager.py`)
- **Propósito:** Proporcionar control visual discreto desde los iconos ocultos de Windows sin botones en la barra de tareas.
- **Clase `TrayManager`:**
  - Constructor recibe: `icon_path: str`, `on_wake_cb`, `on_restart_cb`, `on_exit_cb`.
  - Construcción del menú contextual mediante `pystray.Menu`:
    1. Item "Despertar Akai" (marcado como `default=True` para vincularse al clic izquierdo / doble clic nativo).
    2. Item "Reiniciar Akai" (invoca `on_restart_cb`).
    3. Item "Salir de Akai" (invoca `on_exit_cb`).
  - `start()`: Invoca `icon.run_detached()`, corriendo el mensaje de Win32 del tray en un hilo independiente no bloqueante.
  - `update_status(state: str)`: Sincroniza dinámicamente `icon.title`:
    - `"STANDBY"` -> `"Akai OS Assistant — En reposo"`
    - `"LISTENING"` -> `"Akai — Escuchando"`
    - `"THINKING"` -> `"Akai — Procesando"`
    - `"SPEAKING"` -> `"Akai — Hablando"`
    - `"MINI_MODE"` -> `"Akai — Modo Mini"`
  - `stop()`: Ejecuta `icon.stop()` para retirar el icono de la bandeja de forma limpia antes de que el proceso termine.

### Componente 4: Modificaciones en Motor de Audio (`src/backend/audio_engine.py`)
- **Propósito:** Abortar la escucha activa en menos de 10 ms al pasar a reposo y purgar audio residual.
- **Nuevos Atributos:**
  - `self._abort_listen = threading.Event()`
  - `self._active_mic_stream = None`
- **Nuevo Método `abort_recording()`:**
  - Establece `self._abort_listen.set()`.
  - Si `self._active_mic_stream` está abierto, invoca `stop_stream()` / `close()` o cierra el stream de captura para forzar el retorno inmediato de `r.listen()`.
- **Modificación en `_record_and_transcribe()`:**
  - Reinicia `self._abort_listen.clear()` al iniciar la escucha.
  - Guarda la referencia del stream de micrófono activo.
  - Evalúa `if self._abort_listen.is_set(): return None` inmediatamente después de la captura y antes de enviar el buffer a `recognize_google`.
  - Si se abortó, **descarta el buffer de audio**, no llama a `on_processing()`, no llama a `on_command()` y no dispara `on_timeout()`.
  - Retorna `None` de forma transparente.

### Componente 5: Orquestador Principal (`src/backend/core.py`)
- **Propósito:** Integrar el ciclo de vida nativo, banderas CLI, supresión de barra de tareas y manejo de estados.
- **Puntos de Integración:**
  1. *Evaluación Temprana de Instancia Única:*
     - Al inicio de `if __name__ == '__main__':`, instanciar `SingleInstanceManager`.
     - Si `not single_instance.acquire_mutex()`:
       - Enviar señal `send_wake_signal()`.
       - Terminar inmediatamente con `sys.exit(0)` en <50 ms.
  2. *Arranque Interactivo vs Standby:*
     - Evaluar argumentos de línea de comandos:
       - `--startup` o `--standby`: Inicia invisible en `STANDBY`.
       - `--wake` o sin argumentos: Inicia en segundo plano y transita de inmediato a `LISTENING` para atender al usuario que acaba de abrir Akai desde el Menú Inicio.
  3. *Supresión de Barra de Tareas e Inyección de Icono:*
     - En `on_dock_before_show()` y `on_expanded_before_show()`:
       - Establecer `dock_window.native.ShowInTaskbar = False` y `expanded_window.native.ShowInTaskbar = False`.
       - Si existe `assets/akai.ico`, cargar `System.Drawing.Icon(icon_path)` y fijarlo a `form.Icon`.
       - Vía Win32: enviar `WM_SETICON` (0x0080) a los HWNDs de ambas ventanas.
  4. *Ciclo de Vida del System Tray:*
     - Inicializar `TrayManager` pasando callbacks a `wake_listening()`, `restart_akai()`, `exit_akai()`.
     - Actualizar `tray_manager.update_status(state)` en cada transición de estado (`on_wake_word_detected`, `on_audio_processing`, `on_tts_finished`, `minimize_to_mini`, `restore_from_mini`, `standby_completed`).
  5. *Reinicio en Caliente (`restart_akai()`):*
     - Notifica en log y bandeja.
     - Detiene servicios (`daemon.stop()`, `audio.stop()`, `se.stop_everything_daemon()`, `tray_manager.stop()`).
     - Lanza nueva instancia mediante `subprocess.Popen([sys.executable, core_py_path, "--standby"], creationflags=0x08000000)`.
     - Cierra PyWebView y finaliza el proceso actual con `sys.exit(0)`.
  6. *Apagado Limpio (`exit_akai()`):*
     - Detiene de forma ordenada todos los subprocesos y loops.
     - Cierra ventanas y libera el Mutex Win32.
     - Termina con `sys.exit(0)`.
  7. *Cancelación en Cierre de Dock:*
     - En `request_standby()` y `standby_completed()`, llamar inmediatamente a `audio_engine.abort_recording()`.

---

## 4. Diagrama de Arquitectura y Flujo de Interacción

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant WinSearch as Windows Search / Start Menu
    participant ProcSec as Akai (Proceso Secundario)
    participant Mutex as Win32 Mutex
    participant IPC as Named Pipe IPC
    participant ProcPrin as Akai (Instancia Principal)
    participant Tray as System Tray (pystray)
    participant Dock as Dock PyWebView (ShowInTaskbar=False)
    participant Audio as AudioEngine (Micrófono)

    Note over ProcPrin,Dock: Instancia Principal activa en Standby (~0% CPU, 0 MB VRAM)
    
    Usuario->>WinSearch: Presiona Win + Escribe "Akai" + Enter
    WinSearch->>ProcSec: Ejecuta pythonw.exe core.py --wake
    ProcSec->>Mutex: Intenta adquirir Mutex
    Mutex-->>ProcSec: Mutex ocupado (ERROR_ALREADY_EXISTS)
    ProcSec->>IPC: Conecta a \\.\pipe\Akai_IPC_SingleInstance
    ProcSec->>IPC: Envía 'WAKE_LISTENING\n'
    IPC-->>ProcPrin: Evento de activación recibido
    IPC-->>ProcSec: Retorna 'ACK\n'
    ProcSec-->>Usuario: Finaliza proceso secundario (<50 ms)
    
    ProcPrin->>Tray: update_status("LISTENING")
    ProcPrin->>Dock: emergeFromTaskbar() sobre el reloj
    ProcPrin->>Audio: trigger_auto_mic() / inicia escucha
    Usuario->>Audio: Habla comando: "Busca mi reporte de ventas"
    
    opt Usuario presiona botón '✕' durante la escucha
        Usuario->>Dock: Clic en botón de cierre ✕
        Dock->>ProcPrin: request_standby()
        ProcPrin->>Audio: abort_recording() inmediato (<10 ms)
        Audio->>Audio: Pone _abort_listen = True, corta stream y purga buffer
        ProcPrin->>Dock: collapseToTaskbar()
        ProcPrin->>Tray: update_status("STANDBY")
        ProcPrin-->>Audio: Reactiva escucha pasiva Wake Word (~0% CPU)
    end
```

---

## 5. Análisis de Consumo y Rendimiento (Zero-Bloatware)

| Métrica | Estado Reposo (`STANDBY`) | Estado Escucha (`LISTENING`) | Estado Inferencia (`THINKING`) | Límite Constitucional |
| :--- | :---: | :---: | :---: | :---: |
| **CPU (Ryzen 5 5500)** | **~0.00%** (picos <0.5%) | 1.5% - 3.0% | 0.8% - 2.0% | < 1.0% en reposo |
| **VRAM Dedicada (RTX 2060)** | **0 MB** | 0 MB (DWM Shared) | 0 MB (DWM Shared) | 0 MB en reposo |
| **FPS Visualizador 3D** | **0 FPS** (suspendido) | 60 FPS | 60 FPS | 0 FPS en reposo |
| **RAM Proceso Principal** | ~95 - 110 MB | ~110 - 125 MB | ~115 - 130 MB | < 150 MB total |
| **Latencia Despertar IPC** | < 50 ms | N/A | N/A | < 150 ms |
| **Latencia Abort Micrófono** | < 10 ms | N/A | N/A | Inmediato (< 50 ms) |
| **Botones en Barra de Tareas** | **0** | **0** | **0** | 0 siempre |

---

## 6. Decisiones Técnicas y Alternativas Descartadas

### Decisión 1: `pythonw.exe` vs Binario Congelado (PyInstaller / cx_Freeze / Nuitka)
- **Seleccionada:** `pythonw.exe` ejecutando el código fuente en texto plano desde `.venv`.
- **Justificación:** Cumple estrictamente la directiva del usuario de mantener el código 100% abierto y editable en caliente sin recompilación. `pythonw.exe` suprime nativamente la consola de Win32 sin ningún overhead ni descompresión en carpetas temporales `%TEMP%`.
- **Descartada:** Empaquetadores ejecutables. Añaden lentitud al inicio, ocultan el código y complican la depuración.

### Decisión 2: Script Explícito de Setup vs Comprobación en cada Arranque de `core.py`
- **Seleccionada:** Script explícito `tools/setup_system_integration.py`.
- **Justificación:** Seguir la directiva constitucional de cero lecturas de disco innecesarias. Comprobar en cada inicio si existen los accesos directos o si el `.ico` está generado añade latencia de I/O en el booteo de Windows. El script se corre una única vez o cuando el usuario lo decida.
- **Descartada:** Auto-instalación de accesos directos al importar `core.py`.

### Decisión 3: Named Pipe Win32 vs Socket TCP vs Archivo Lock
- **Seleccionada:** Named Pipe Win32 (`\\.\pipe\Akai_IPC_SingleInstance`) con fallback a socket loopback (`127.0.0.1:49888`).
- **Justificación:** Los Named Pipes son nativos del kernel de Windows, no ocupan puertos de red TCP (inmunes a conflictos con firewalls o puertos ocupados) y tienen latencias inferiores a 5 ms.
- **Descartada:** Archivo lock en disco. Provoca retrasos por I/O, propensión a bloqueos si el proceso crashea y no permite paso bidireccional rápido de mensajes.

### Decisión 4: `pystray` para Bandeja del Sistema vs WinForms NotifyIcon manual
- **Seleccionada:** `pystray`.
- **Justificación:** Es la librería estándar en Python para system tray, ultraligera (<2 MB en RAM), no invasiva y se ejecuta limpiamente desacoplada del loop de PyWebView mediante `run_detached()`.
- **Descartada:** Implementar `NotifyIcon` en WinForms manual. Requiere un mensaje loop adicional de WinForms que compite con el hilo STA de PyWebView y puede congelarse durante transiciones de ventana.

### Decisión 5: Cancelación de Micrófono por Cierre de Stream vs Espera de Timeout
- **Seleccionada:** Interrupción forzada de stream y flag `_abort_listen`.
- **Justificación:** `r.listen()` de `speech_recognition` queda bloqueado esperando silencio o timeout (hasta 45s). Si el usuario pulsa `✕`, esperar a que termine la frase o el timeout rompe la inmediatez y procesa comandos indeseados. Abortar el stream y chequear el flag corta la captura en <10 ms y purga el buffer.
- **Descartada:** Dejar que `r.listen` termine y descartar después de 45 segundos. Inaceptable para UX y consumo.

---

## 7. Estrategia de Manejo de Excepciones y Tolerancia a Fallos Silenciosa

1. **Reinicio o Cada de Explorer (`TaskbarCreated`):** Si el explorador de Windows se reinicia, el System Tray de Windows purga los iconos. Se capturará el evento o se mantendrá un monitor silencioso que recupere el icono de Akai sin emitir errores.
2. **Error de Conexión en IPC Secundario:** Si el proceso secundario no logra conectarse al Named Pipe en 500 ms (ej. instancia primaria colgada o cerrándose), se limitará a escribir en `logs/akai.log` y terminará silenciosamente sin mostrar diálogos de fallo de Windows.
3. **Fallo de Pillow o Carga de Icono:** Si `assets/akai.ico` no existiese al iniciar `core.py`, el sistema empleará un fallback silencioso con un icono monocromático generado en memoria por Pillow o conservará el comportamiento predeterminado sin crashear.
4. **Reinicio en Caliente Seguro:** `restart_akai()` garantiza que la nueva instancia solo se lance una vez que el Mutex de la instancia anterior se haya liberado satisfactoriamente, evitando que el nuevo proceso se confunda a sí mismo con una instancia secundaria.

---

## 8. Mapeo de Requisitos Funcionales a Componentes

| Requisito Funcional | Componente Técnico Responsable | Mecanismo de Implementación |
| :--- | :--- | :--- |
| **RF-1** (Código abierto y `pythonw.exe`) | `tools/setup_system_integration.py` / `.venv` | Acceso directo configurado hacia `.venv\Scripts\pythonw.exe`. |
| **RF-2** (Cero consolas negras) | `core.py`, subprocesos (`agy.exe`, `es.exe`) | `pythonw.exe` + `creationflags=0x08000000` en todos los `Popen`. |
| **RF-3** (Arranque en `STANDBY`) | `core.py` (`--startup` flag) | Inicialización en reposo con opacidad 0.0 y 0 FPS. |
| **RF-4** (Script explícito) | `tools/setup_system_integration.py` | Script autónomo de setup sin comprobaciones redundantes en `core.py`. |
| **RF-5** (Parámetros de acceso Start Menu) | `tools/setup_system_integration.py` | Target, arguments, icon, cwd y description vía PowerShell COM. |
| **RF-6** (Indexación en Windows Search) | Sistema Operativo / Start Menu folder | Alojamiento en `%AppData%\Microsoft\Windows\Start Menu\Programs\`. |
| **RF-7** (Acceso directo en Startup) | `tools/setup_system_integration.py` | Alojamiento en `%AppData%\Microsoft\Windows\Start Menu\Programs\Startup\`. |
| **RF-8** (Visibilidad en Task Manager Startup) | Windows Explorer / Startup registry | Registro automático derivado de la carpeta `Startup\`. |
| **RF-9** (No tocar Escritorio) | `tools/setup_system_integration.py` | Validación estricta que excluye `%UserProfile%\Desktop`. |
| **RF-10** (Verificación Mutex Win32) | `src/backend/single_instance.py` | `CreateMutexW` con `Global\Akai_OS_Assistant_SingleInstance_Mutex`. |
| **RF-11** (Envío de señal IPC y salida) | `src/backend/single_instance.py` | Named Pipe `\\.\pipe\Akai_IPC_SingleInstance`, `WAKE_LISTENING\n`. |
| **RF-12** (Despertar directo a `LISTENING`) | `core.py` (`on_wake_from_ipc`) | Despliega dock sobre reloj y activa `trigger_auto_mic()`. |
| **RF-13** (Icono en System Tray) | `src/backend/tray_manager.py` | `pystray.Icon` con `assets/akai.ico`. |
| **RF-14** (Clic izquierdo despierta a escuchar) | `src/backend/tray_manager.py` | `default_action` en menú de `pystray` vinculada a `on_wake()`. |
| **RF-15** (Menú contextual de clic derecho) | `src/backend/tray_manager.py` | Opciones "Despertar Akai", "Reiniciar Akai", "Salir de Akai". |
| **RF-16** (Tooltip dinámico de estado) | `src/backend/tray_manager.py` | `update_status()` sincronizado con eventos del ciclo de vida. |
| **RF-17** (Salir de Akai ordenado) | `core.py` (`exit_akai()`) | Detención de audio, Antigravity, Everything, PyWebView y Mutex. |
| **RF-18** (Ocultación en barra de tareas) | `core.py` (`on_dock_before_show`) | `form.ShowInTaskbar = False` en WinForms nativos. |
| **RF-19** (Supresión de icono de Python) | `core.py` (`on_dock_before_show`) | `form.Icon = Icon(akai.ico)` y `WM_SETICON` en Win32 HWND. |
| **RF-20** (Generación de `akai.ico`) | `tools/setup_system_integration.py` | Conversión Pillow de `Akai-Logo.png` a `.ico` multirresolución. |
| **RF-21** (Contraste cromático nítido) | `assets/akai.ico` | Capas 16px y 32px optimizadas para temas claro/oscuro de Windows. |
| **RF-22** (Cancelación instantánea micrófono) | `src/backend/audio_engine.py` | `abort_recording()` con corte de stream y descarte de buffers. |
| **RF-23** (Protocolo Git de Release v1.0) | Repositorio Git (`main`, `develop`, tags) | Tag `v1.0.0`, merge a `main`, saneamiento de ramas y actualización de memoria. |
