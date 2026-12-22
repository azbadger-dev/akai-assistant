# Spec 027 — Pausa Inteligente por Uso Externo del Micrófono (`Mic-In-Use Lock`)

Estado: implementada

## Contexto y objetivo
Cuando el usuario mantiene una conversación de voz en otra aplicación (como Discord, Zoom, llamadas en navegador o chat de voz en un juego), pronunciar de forma casual la palabra *"Akai"* dispara el motor de escucha pasiva (`OpenWakeWord`) e interrumpe la llamada. Además, mantener abierto el stream continuo del micrófono en segundo plano puede generar contención en ciertos dispositivos de audio o diademas Bluetooth.

El objetivo de esta especificación es dotar a Akai de un mecanismo inteligente llamado **Mic-In-Use Lock**: un monitor ligero nativo de Windows (`0` dependencias nuevas, `~0%` CPU en reposo) que detecte cuando **otra aplicación externa** tiene abierto el micrófono, pause y libere limpiamente el stream pasivo de Wake Word mientras dure ese uso externo, respete los turnos activos sin cortar al usuario, permita despertar manual explícito (`--wake` / System Tray) y ofrezca un interruptor dedicado dentro del panel modular del engranaje (`⚙`) con persistencia en `config.json`.

## Usuarios
- **Usuario principal de escritorio Windows:** Conversa libremente en llamadas, reuniones o juegos sin disparos accidentales de *"Oye Akai"*, pudiendo activar o desactivar esta protección desde el panel `⚙` del Dock.

## Historias de usuario
- **HU-1.** Como usuario en llamada de Discord, navegador o juego, quiero que Akai pause automáticamente su escucha de Wake Word y libere el stream del micrófono en cuanto la otra app abra el micro, y que lo reanude sola cuando la llamada termine.
- **HU-2.** Como usuario, quiero que si ya estoy en medio de una consulta con Akai y otra app abre el micrófono, Akai no me corte a mitad del turno, sino que termine de atenderme y active el candado apenas vuelva a espera/Standby.
- **HU-3.** Como usuario, quiero poder despertar manualmente a Akai desde el System Tray o Menú Inicio (`--wake`) aunque el candado por uso externo esté activo, para hacer una consulta puntual sin cerrar mi llamada.
- **HU-4.** Como usuario, quiero un interruptor dentro del panel modular `⚙` para activar o desactivar el candado del micrófono en caliente (con persistencia en `config.json`) y ver claramente cuándo Akai está pausada por otra aplicación.

## Definiciones
- **Uso externo del micrófono:** Estado en el que al menos una aplicación distinta al propio proceso de Akai (y no incluida en la lista de exclusiones configurada) mantiene una sesión de captura de audio activa (`AudioSessionStateActive == 1`) en Windows Core Audio API (`IAudioSessionManager2` sobre endpoints `eCapture` activos).
- **Candado de micrófono (`Mic-In-Use Lock`):** Estado de pausa automática de la escucha pasiva de Wake Word con cierre temporal del stream de captura de `OpenWakeWord`.
- **Turno activo:** Cualquier interacción en curso donde Akai está capturando comando (`LISTENING` / dictado encadenado), procesando (`THINKING` / `REASONING_HIGH`) o reproduciendo locución sustantiva / replay (`SPEAKING`).
- **Despertar manual:** Activación explícita por el usuario sin usar Wake Word (clic en "Despertar Akai" del System Tray o ejecución de acceso directo `--wake`).

## Requisitos funcionales
- **RF-1 (Detección nativa sin bloatware en Windows):** MIENTRAS la función `Mic-In-Use Lock` esté habilitada, EL SISTEMA debe consultar de forma periódica y ligera (intervalo configurable entre `1.5 s` y `2.0 s`, con `0` dependencias externas nuevas y `< 0.5%` CPU) las sesiones activas de captura de Windows Core Audio API (`IMMDeviceEnumerator -> IAudioSessionManager2 -> IAudioSessionControl2` mediante `ctypes` nativo sobre endpoints `eCapture` activos) para detectar en tiempo real si alguna aplicación externa tiene `AudioSessionStateActive == 1`.
- **RF-2 (Exclusión automática de Akai y exclusiones configurables):** AL evaluar las sesiones activas de captura, EL SISTEMA debe excluir automáticamente el propio PID de Akai (`os.getpid()`) y las sesiones de sonidos del sistema (`IsSystemSoundsSession() == S_OK`) para evitar auto-bloqueos, así como cualquier aplicación coincidente con la lista configurable `mic_in_use_lock_exclusions` de `config.json`.
- **RF-3 (Pausa, liberación de stream y reanudación automática):** CUANDO se detecte uso externo del micrófono y Akai no esté en un turno activo, EL SISTEMA debe pausar la escucha pasiva de Wake Word cerrando/deteniendo limpiamente el stream de captura de `OpenWakeWord`; CUANDO todas las aplicaciones externas liberen el micrófono (o el usuario desactive el interruptor), EL SISTEMA debe reabrir el stream y reanudar la escucha pasiva automáticamente sin reiniciar Akai.
- **RF-4 (Respeto de turno activo sin cortes):** SI otra aplicación abre el micrófono mientras Akai se encuentra ejecutando un turno activo (grabando voz, procesando o hablando), ENTONCES EL SISTEMA NO debe abortar ni cortar dicho turno; debe diferir la activación del candado hasta que el turno concluya y Akai regrese a espera o Standby.
- **RF-5 (Prioridad del despertar manual):** MIENTRAS el candado de micrófono por uso externo esté activo, SI el usuario invoca un despertar manual (`--wake` desde Menú Inicio o "Despertar Akai" desde System Tray), ENTONCES EL SISTEMA debe atender la interacción manual con normalidad y, al finalizar ese turno, volver a aplicar el candado si la aplicación externa continúa usando el micrófono.
- **RF-6 (Interruptor visual paginado y estado vivo en el panel modular `⚙`):** EL SISTEMA debe mantener el bloque inferior de `#settings-module` (`#settings-future-slots`) con un máximo de `3` filas visibles por página, incorporando el interruptor **`Auto-pausa micro`** (`26 px`, `aria-pressed`) en la **Página 2** (preservando `Consola en vivo`, `Volumen de voz` y `Repetir audio` en la **Página 1**) con diseño *Smoked-Glass* nativo:
  1. **Paginación minimalista y navegación:** Barra inferior discreta con puntitos indicadores por página (clicables) y flechas minimalistas condicionales: en la primera página solo existe la flecha avanzar (`›`), en páginas intermedias existen ambas (`‹` y `›`), y en la última página solo existe la flecha retroceder (`‹`). Además, al usar la rueda del ratón sobre esa sección (fuera del deslizador de volumen), el scroll ascendente (`deltaY < 0`) avanza de página y el scroll descendente (`deltaY > 0`) retrocede de página.
  2. **Estados visuales del control y panel:** Badge dinámico en `#btn-mic-lock-toggle` (`Activo` / `Pausado` / `Apagado`), `title` informativo con la app detectada, y reflejo coherente en `#settings-status-label` / punto de estado cuando la escucha esté pausada por uso externo.
  3. **Geometría exacta sin recortes:** El panel modular (`210 × 212 px`) y `#right-column` (`531 px`) deben crecer exclusivamente **hacia arriba** (`0 px` de desplazamiento en el ancla inferior del Dock Compacto), sin empujar ni recortar `#visualizer-module` ni `#status-module` y respetando límites multi-DPI (`rcWork`).
- **RF-7 (Persistencia y Blueprint con migración no destructiva):** EL SISTEMA debe incluir `"mic_in_use_lock_enabled": true` y `"mic_in_use_lock_exclusions": []` en `blueprints/config.blueprint.json` (compatibles con auto-bootstrap y migración sin pérdida de preferencias previas), cargando el valor guardado al arrancar y persistiendo cada cambio del interruptor en `config.json`.
- **RF-8 (Observabilidad silenciosa y preservación de `tray_manager.py`):** CUANDO el candado pause o reanude la escucha pasiva, EL SISTEMA debe registrar un evento breve en `logs/akai.log` (visible en la Consola en Vivo) indicando el nombre legible de la aplicación externa detectada, actualizar el tooltip estándar del System Tray mediante la interfaz existente sin modificar `src/backend/tray_manager.py`, y tolerar silenciosamente cualquier error transitorio de lectura del registro sin bloquear a Akai ni mostrar ventanas de error.

## Requisitos no funcionales
- **RNF-1 (Cero dependencias nuevas y consumo ~0% en reposo):** Prohibido añadir librerías externas (`pycaw`, `comtypes`, etc.) a `requirements.txt`. La inspección Core Audio COM mediante `ctypes` puro (`ole32.dll` / `kernel32.dll`) debe liberar todas las interfaces COM (`Release()`) con huella de memoria despreciable y `0 MB` VRAM adicional.
- **RNF-2 (Seguridad de concurrencia PortAudio/Win32):** La detención, cierre y reapertura del stream de `OpenWakeWord` debe ejecutarse estrictamente serializada dentro del hilo de `AudioEngine` (respetando la exclusión mutua de PortAudio para evitar errores `0xc0000005`).
- **RNF-3 (Cero ventanas CMD y coherencia UI):** Cero procesos con consola visible; controles construidos únicamente con HTML semántico y CSS nativo acorde al mosaico `.smoked-glass` (`210 px` de ancho) y prioridad intacta de `Escape`.

## Casos límite
- **CL-1 (Arranque de Akai mientras Discord/juego ya tiene abierto el micrófono):** Al iniciar Akai en `STANDBY`, si otra app ya está usando el micrófono, Akai debe detectar el uso desde el inicio y quedar pausada sin lanzar falso Wake Word ni error de stream.
- **CL-2 (Desactivar el interruptor mientras el candado está pausando a Akai):** Si el micrófono está ocupado por Discord y el usuario apaga el interruptor en `⚙`, Akai debe liberar de inmediato el candado y reabrir el stream de Wake Word aunque Discord siga usando el micrófono.
- **CL-3 (Múltiples apps usando el micrófono en simultáneo):** Si Discord y OBS tienen ambos el micrófono abierto y solo se cierra OBS, el candado debe permanecer activo hasta que Discord también lo libere.
- **CL-4 (Modo Mini y Standby):** Al minimizar a Modo Mini (`88×88 px`) o pasar a Standby (`✕`), el monitoreo continúa funcionando silenciosamente según el interruptor configurado, cerrando `#settings-module` al minimizar o entrar en Standby igual que el resto de controles.
- **CL-5 (Archivo protegido intacto):** `src/backend/tray_manager.py` y `requirements.txt` deben permanecer sin modificaciones (`git diff` vacío).

## Fuera de alcance
- Pausar o atenuar música, videos o audio multimedia del sistema (corresponde a la Sección 16.3, próxima spec).
- Modificar `src/backend/tray_manager.py` para añadir ítems nuevos al menú contextual de la bandeja.
- Comandos de voz por Fast-Path para consultar o cambiar `Mic-In-Use Lock` (si el candado está activo, el Wake Word está pausado).
- Inspección de sesiones COM/CoreAudio mediante dependencias externas.

## Criterios de finalización
- `tools/qa_baseline.py --all --strict-tray --strict-reqs` pasa al 100%.
- Al abrir el micrófono desde una app externa (ej. Discord, Grabadora de voz de Windows o navegador), Akai libera su stream pasivo en `<= 2.5 s`, ignora *"Oye Akai"* y lo reanuda automáticamente al cerrarse la app externa.
- El despertar manual (`--wake` / Tray) funciona aun con el candado activo, y un turno activo en curso no se corta si otra app abre el micrófono a mitad de frase.
- El nuevo interruptor en `#settings-module` (`⚙`) alterna el estado en caliente, expande el panel hacia arriba con `0 px` de desplazamiento en el borde inferior del Dock y persiste `"mic_in_use_lock_enabled"` tras reiniciar Akai.

## Dudas abiertas
Ninguna (pendiente de validación en Grill-Me Secundario antes de pasar a `plan.md`, `tasks.md` y `testing-checklist.md`).
