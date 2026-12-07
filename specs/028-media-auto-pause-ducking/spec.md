# Spec 028 — Auto-Pausa y Atenuación Multimedia Inteligente (`Media Auto-Pause & Ducking`)

Estado: implementada

## Contexto y objetivo
Cuando el usuario escucha música, podcasts o videos en Windows (Spotify, YouTube en Chrome/Edge/Firefox, VLC, reproductores nativos o juegos) y llama a Akai mediante *"Oye Akai"* (o despertar manual), la reproducción externa contamina la captura del micrófono durante la escucha y compite auditivamente con la voz de respuesta de Akai.

El objetivo de esta especificación es dotar a Akai de un controlador nativo híbrido en Windows (`0` dependencias externas nuevas, `~0%` CPU en reposo) que:
1. Pause automáticamente sesiones multimedia compatibles mediante **Windows GSMTC** (`GlobalSystemMediaTransportControls`) y atenúe (*Audio Ducking* al **`15%`** del volumen previo mediante Windows Core Audio `ISimpleAudioVolume` sobre `eRender`) cualquier otra fuente sonora activa no pausable por GSMTC.
2. Siga una **máquina de estados estricta de doble ciclo**: pause/atenúe al iniciar la escucha (`LISTENING`), **reanude/restaure apenas termine el Instant ACK** (`on_tts_finished("ack")`, o al entrar a pensamiento profundo si no hubo `ack`) para que el usuario siga escuchando su música mientras Deep Brain/Antigravity procesa en segundo plano, y **vuelva a pausar/atenuar cuando Akai comience la locución final** (`SPEAKING`), restaurando definitivamente al terminar si `espera_respuesta` es `false` (o manteniendo pausado si `espera_respuesta` es `true` para encadenar la siguiente respuesta). También protege locuciones de **Replay manual (`Repetir audio`)**, **saludo inicial (`startup`)** y **bienvenida (`onboarding`)**.
3. Aplique memoria estricta para reanudar o restaurar **únicamente** lo que Akai pausó o atenuó, respetando cualquier pausa previa o cambio manual del usuario, con un interruptor en caliente en la **Página 2** del panel modular `⚙`.

## Usuarios
- **Usuario principal de escritorio Windows:** Escucha música o contenido multimedia mientras trabaja y conversa con Akai sin interrupciones de micrófono ni competencia de audio cuando Akai habla, sin perder la reproducción mientras Gemini/Antigravity piensa tareas largas.

## Historias de usuario
- **HU-1.** Como usuario escuchando Spotify o YouTube, quiero que al decir *"Oye Akai"* la música se pause automáticamente mientras hablo y mientras Akai da su acuse breve de confirmación, pero que vuelva a sonar mientras Antigravity procesa tareas largas en segundo plano, volviendo a pausarse cuando Akai responda y reanudándose al terminar.
- **HU-2.** Como usuario en una conversación de ida y vuelta (`espera_respuesta = true`), quiero que tras la respuesta de Akai la música permanezca pausada mientras doy mi siguiente respuesta y el nuevo acuse breve, reanudándose de nuevo durante el pensamiento profundo y restaurándose al cerrar la charla.
- **HU-3.** Como usuario jugando o usando una aplicación web/escritorio que no soporta controles multimedia estándar (GSMTC), quiero que Akai atenúe suavemente su volumen al `15%` de forma temporal (*Audio Ducking*) y lo restaure exactamente a su nivel original con fade-in de `~300 ms` al liberar el audio.
- **HU-4.** Como usuario, quiero que al pulsar manualmente **"Repetir audio"**, al emitir el **saludo de inicio** u **onboarding**, también se pause/atenúe el audio externo temporalmente, sin tocar jamás medios que ya estaban en pausa antes de Akai; y poder activar/desactivar esta función en caliente desde el panel `⚙` del Dock.

## Definiciones
- **Retención multimedia (`Media Hold`):** Estado activo en el que Akai mantiene pausadas las sesiones GSMTC capturadas y/o atenuado el volumen Core Audio de sesiones de renderizado externas.
- **GSMTC (`GlobalSystemMediaTransportControls`):** API oficial WinRT de Windows 10/11 para inspeccionar sesiones multimedia (`PlaybackStatus == Playing (4)`) y enviar `TryPauseAsync()` / `TryPlayAsync()` sin simular teclas ciegas ni depender de SDKs individuales.
- **Audio Ducking (`ISimpleAudioVolume`):** Atenuación proporcional temporal sobre endpoints de renderizado activos (`eRender`, `AudioSessionStateActive == 1` con señal sonora real o no silenciada) mediante Windows Core Audio API (`ctypes` puro), excluyendo el árbol de procesos de Akai (`os.getpid()` y procesos hijos como `msedgewebview2.exe`), sonidos del sistema (`IsSystemSoundsSession()`), anfitriones DSP/loopback (`fxsound`, `rainmeter`, `audiodg`, `voicemeeter`), exclusiones configuradas en `media_exclusions` y apps ya pausadas por GSMTC.

## Requisitos funcionales
- **RF-1 (Controlador Híbrido Nativo GSMTC + Core Audio sin bloatware):** EL SISTEMA debe implementar un controlador multimedia en Python (`0` dependencias nuevas en `requirements.txt`, `0` ventanas CMD ni subprocesos PowerShell recurrentes) que combine:
  1. **Pausa selectiva vía Windows GSMTC:** Consultar sesiones activas en `GlobalSystemMediaTransportControlsSessionManager` (vía WinRT / `pythonnet` ya presente en `.venv`), identificar únicamente las que tengan `PlaybackStatus == Playing (4)` (sin coincidir con `media_exclusions`), guardar su identificador (`SourceAppUserModelId`) y ejecutar `TryPauseAsync()` sobre ellas.
  2. **Audio Ducking fallback vía Core Audio `eRender`:** Tras la pausa GSMTC, para sesiones de renderizado activas (`AudioSessionStateActive == 1`, no silenciadas y con actividad/pico `IAudioMeterInformation::GetPeakValue() > 0.0002`) pertenecientes a aplicaciones externas (excluyendo el PID de Akai y sus procesos hijos, `IsSystemSoundsSession() == S_OK`, hosts DSP/utilidad y apps ya pausadas con éxito por GSMTC), reducir su `ISimpleAudioVolume` proporcionalmente (`volumen_original * media_duck_volume`, por defecto `0.15`) guardando el identificador de instancia de sesión y nivel previo exacto.
- **RF-2 (Máquina de estados exacta durante el ciclo de voz):** EL SISTEMA debe ejecutar automáticamente `acquire_hold(...)` y `release_hold(...)` en estas transiciones (cuando `media_auto_pause_enabled == true`):
  1. **Inicio de escucha (`LISTENING`):** AL activarse Wake Word (`on_wake_word_detected`), despertar manual (`wake_up_to_listening` / `--wake` / Tray) o captura directa, `acquire_hold("listening")` pausa/atenúa el audio externo.
  2. **Acuse Instantáneo RAM (`TRACK A`):** AL emitir `ack` (`playAkaiVoice(..., 'ack')`), la retención activa se mantiene sin parpadeos hasta que concluya el acuse.
  3. **Entrada a pensamiento profundo (`THINKING` / `REASONING_HIGH`):** CUANDO concluya la locución del acuse (`on_tts_finished("ack")`) —o inmediatamente al iniciar `daemon.send_instruction(...)` si no se reprodujo acuse `ack` en ese turno—, EL SISTEMA debe ejecutar `release_hold("thinking")` para que música/videos se reanuden mientras Antigravity piensa en segundo plano.
  4. **Fast-Path Local / Respuesta inmediata sin espera larga:** CUANDO el turno se resuelva localmente en Fast-Path Router, Cooldown 429 o confirmación de apagado (`< 150 ms`), la retención debe mantenerse continua hasta finalizar la locución final sin micro-cortes innecesarios.
  5. **Inicio de locución final, saludo, onboarding o replay (`SPEAKING`):**
     - CUANDO Akai vaya a reproducir cualquier locución final (`_dispatch_final_ui_response`, Fast-Path, Cooldown 429, confirmación de apagado o contingencia), EL SISTEMA debe asegurar `acquire_hold("speaking_final")`.
     - CUANDO Akai inicie el saludo inicial (`startup`) o la bienvenida (`onboarding`), EL SISTEMA debe ejecutar `acquire_hold("startup")` / `acquire_hold("onboarding")`.
     - CUANDO el usuario pulse **"Repetir audio"** (`set_replay_state(True)`), EL SISTEMA debe ejecutar `acquire_hold("replay")`.
  6. **Fin de locución o Replay:**
     - EN `on_tts_finished("final")` o `on_tts_finished("onboarding")`: SI `last_espera_respuesta == true` (encadena escucha en `LISTENING` vía `trigger_auto_mic()`), mantener la retención activa durante la nueva respuesta del usuario; SI `last_espera_respuesta == false`, ejecutar `release_hold("turn_complete")`.
     - EN `on_tts_finished("startup")`: ejecutar `release_hold("startup_complete")`.
     - EN `set_replay_state(False)` (terminación natural o detención manual del Replay): ejecutar `release_hold("replay_complete")`.
- **RF-3 (Liberación garantizada en cortes, errores y Standby):** CUANDO ocurra timeout de micrófono (`on_timeout`), Standby manual o verbal (`request_standby`, `standby_completed`, `is_standby_command`), aborto de dictado, excepción durante síntesis/inferencia, barge-in invalidado o cierre/reinicio ordenado de Akai (`restart_akai` / shutdown), EL SISTEMA debe liberar de forma idempotente cualquier retención activa (`release_hold(...)`) para nunca dejar música pausada o volumen atenuado por un fallo.
- **RF-4 (Memoria estricta y respeto al control manual del usuario):**
  1. EL SISTEMA solo debe enviar `TryPlayAsync()` a sesiones GSMTC que Akai haya pausado en el ciclo vigente y cuyo estado actual siga siendo `Paused (5)` (si el usuario ya las reanudó o cerró la app, no re-enviar comando; si ya estaban en pausa antes de Akai, no tocarlas).
  2. Al restaurar *Audio Ducking*, EL SISTEMA debe ejecutar un *fade-in* suave en `~300 ms` (ej. `6` pasos de `50 ms` en hilo daemon ligero) hasta el volumen exacto previo únicamente si la sesión sigue atenuada cerca del nivel aplicado por Akai (si el usuario movió el mezclador manualmente a otro valor distinto, respetar la decisión manual del usuario).
  3. Los métodos `acquire_hold` y `release_hold` deben ser idempotentes y estar protegidos por `threading.RLock()` contra condiciones de carrera si dos hilos transicionan rápidamente. Si `acquire_hold` se invoca con una retención ya activa (por ejemplo `SPEAKING -> LISTENING` cuando `espera_respuesta == true`), no debe sobreescribir el inventario original ya capturado ni perder el volumen base real.
- **RF-5 (Control unificado `Auto-pausa` en el Panel Modular `⚙` y estado vivo):** EL SISTEMA debe unificar los controles de auto-pausa de micrófono (Spec 027) y multimedia (Spec 028) en **una única fila compacta (`26 px`)** en la **Página 2** de `#settings-future-slots` (`#auto-pause-control`), manteniendo intacta la geometría `210 × 212 px` (`0 px` de expansión adicional en `#settings-module` ni `#right-column`):
  1. **Disposición:** A la izquierda, el icono de pausa (`⏸`, `.icon-auto-pause`) + etiqueta **`Auto-pausa`** (`#auto-pause-title`) alineados exactamente igual que las filas de la Página 1 (`Consola en vivo` / `Repetir audio`), y a la derecha los dos interruptores cuadrados (`19 × 19 px`) —**micrófono** (`#btn-mic-lock-toggle`) y **altavoz** (`#btn-media-lock-toggle`), ambos con `aria-pressed` y `title` descriptivo.
  2. **Estado visual compuesto:** Cuando **al menos uno** de los dos switches esté activado, toda la fila `#auto-pause-control` se muestra encendida (y brilla en carmesí `.is-holding` si alguno está reteniendo audio/micro en ese instante); al apagar un switch individual solo ese botón cuadrado se atenúa (`.is-disabled`), y únicamente cuando **ambos** switches estén apagados la fila completa se atenúa como desactivada (`.is-all-disabled`).
  3. **Conmutación en caliente:** Al apagar `#btn-media-lock-toggle` mientras hay una retención multimedia activa, el controlador debe liberar/restaurar de inmediato el audio del sistema y empujar la actualización de estado a la UI.
- **RF-6 (Configuración, Blueprint y migración no destructiva):** EL SISTEMA debe incorporar en `blueprints/config.blueprint.json`:
  - `"media_auto_pause_enabled": true`
  - `"media_duck_volume": 0.15`
  - `"media_exclusions": []`
  Manteniendo compatibilidad automática de migración mediante `bootstrap.py` sin sobrescribir claves existentes en `config.json`.
- **RF-7 (Observabilidad silenciosa):** Cada pausa, atenuación o restauración relevante debe registrarse de forma concisa en `logs/akai.log` (visible en la Consola en Vivo). Cualquier excepción COM/WinRT debe capturarse silenciosamente sin bloquear el turno de voz ni mostrar ventanas de error.

## Requisitos no funcionales
- **RNF-1 (Cero dependencias nuevas y ~0% CPU en reposo):** Prohibido añadir librerías a `requirements.txt`. La integración GSMTC usará `pythonnet` (`System.Runtime.WindowsRuntime` ya presente en `.venv` por PyWebView) y Core Audio `eRender` usará `ctypes` puro con `Release()` explícito. **No** habrá polling continuo en reposo: el controlador solo actúa por eventos del ciclo de vida de Akai (`~0%` CPU en espera).
- **RNF-2 (Baja latencia sin bloquear la voz):** La pausa/ducking en Wake Word y locución final debe ejecutarse de forma asíncrona/no bloqueante respecto al hilo UI de PyWebView y con baja latencia (`< 120 ms` en ruta caliente tras inicialización única de WinRT).
- **RNF-3 (Integridad UI y archivos protegidos):** `src/backend/tray_manager.py` y `requirements.txt` permanecen sin cambios (`git diff` vacío). HTML/CSS/JS nativos respetando la estética *Smoked-Glass* y prioridad de `Escape`.

## Casos límite
- **CL-1 (Sin reproducción activa):** Si no hay música ni audio externo reproduciéndose cuando llaman a Akai, `acquire_hold` registra 0 sesiones capturadas y `release_hold` no altera nada.
- **CL-2 (Música ya pausada por el usuario antes de llamar a Akai):** Spotify está abierto pero en estado `Paused` antes de `"Oye Akai"`; al terminar el turno, Spotify debe permanecer `Paused`.
- **CL-3 (Pensamiento largo con Instant ACK vs sin Instant ACK):** Si `cached_acks_manager` no emite `ack` en un turno, al entrar en `daemon.send_instruction()` la música igualmente debe reanudarse (`release_hold("thinking")`) y luego volver a pausarse al empezar la respuesta final (`acquire_hold("speaking_final")`).
- **CL-4 (Ciclo encadenado con `espera_respuesta = true`):** Akai responde preguntando algo (`espera_respuesta = true`) -> retención sigue activa sin micro-cortes -> usuario responde -> tras `ack` (o entrada a Deep Brain), música reanuda mientras Antigravity procesa -> vuelve a pausarse cuando Akai da la segunda respuesta (`espera_respuesta = false`) -> se reanuda al finalizar.
- **CL-5 (Cambio manual del usuario mientras Akai tiene retención activa):** Si el usuario reanuda manualmente Spotify o cambia el volumen de una app en el mezclador de Windows durante la interacción, Akai respeta esa decisión y no la sobrescribe al liberar.
- **CL-6 (Cancelación/Standby o apagar toggle a mitad de turno):** Si el usuario pulsa `✕`, dice *"vete a dormir"*, o apaga **`Auto-pausa media`** en `⚙` mientras había retención activa, se restaura de inmediato.

## Fuera de alcance
- Modificar `src/backend/tray_manager.py` para añadir comandos en el menú de bandeja.
- Comandos de voz en Fast-Path para controlar reproducción ajena (ej. *"pon la siguiente canción"*).
- Control de sesiones de micrófono de entrada (`eCapture`), ya cubierto por Spec 027 (`Mic-In-Use Lock`).

## Criterios de finalización
- `tools/qa_baseline.py --all --strict-tray --strict-reqs` pasa al 100%.
- Con reproducción activa vía GSMTC (ej. Spotify/Chrome/Edge o Media Player) y con fuente no-GSMTC vía Core Audio `eRender`, el ciclo completo `Wake Word -> Listening -> Ack -> Release en Thinking -> Pause en Speaking Final -> Release al terminar` (incluyendo `espera_respuesta = true`, `Replay`, `startup` y `Standby`) se verifica en runtime real.
- La geometría del panel modular `⚙` (`210 × 212 px`) y la Página 2 con `#btn-media-lock-toggle` se validan visualmente en PyWebView sin recortes ni saltos verticales, y `"media_auto_pause_enabled"` persiste entre reinicios.

## Dudas abiertas
Ninguna.
