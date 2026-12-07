# Spec 025 — Repetición Instantánea del Último Audio de Akai (Botón Replay)

Estado: implementada

## Contexto y objetivo
Cuando Akai termina de emitir una locución hablada (una respuesta de Gemini, un resultado de Fast-Path o su saludo inicial), el buffer de audio se descarta al finalizar la reproducción. Si el usuario se ausentó unos segundos, hubo ruido ambiental o no alcanzó a escuchar lo que dijo el asistente, actualmente debe volver a invocar la Wake Word o repetir la petición en la nube consumiendo tokens y tiempo de síntesis.

El objetivo de esta especificación es reemplazar la tarjeta no interactiva **"Repetir audio · Próximamente"** del panel modular superior (`⚙`) por un **botón interactivo de repetición instantánea (*Replay*)** respaldado por una **ranura única sobrescribible en memoria RAM** (`last_spoken_audio`). Esto permitirá re-escuchar de inmediato la última locución sustantiva en `< 20 ms`, con `0` tokens y `0` peticiones de red, respetando o reactivando el volumen configurado, animando el orbe 3D y blindando el micrófono contra auto-disparos.

## Usuarios
- **Usuario principal de escritorio Windows:** Re-escucha bajo demanda la última respuesta hablada de Akai desde el panel modular superior del Dock Compacto sin gastar cuota de LLM ni volver a sintetizar TTS.

## Historias de usuario
- **HU-1.** Como usuario de Akai, quiero pulsar un botón **"Repetir audio"** dentro del panel del engranaje (`⚙`) para volver a escuchar de inmediato lo último que dijo Akai sin usar la Wake Word ni consumir tokens.
- **HU-2.** Como usuario, quiero que el botón solo repita locuciones útiles (respuestas de Gemini, Fast-Path y saludo de inicio/bienvenida), nunca acuses transitorios de espera (*"Déjame revisar eso..."*) ni las muestras breves del deslizador de volumen.
- **HU-3.** Como usuario, quiero que si vuelvo a pulsar el botón mientras la repetición está sonando, esta se detenga limpiamente, y que mientras Akai esté escuchando, pensando o hablando una respuesta real, el botón aparezca bloqueado para evitar colisiones.
- **HU-4.** Como usuario, quiero que la repetición reproduzca el audio animando el orbe 3D sin borrar ni reabrir el texto o panel visual que tenga abierto en ese momento.
- **HU-5.** Como usuario, quiero que si dejé la voz silenciada (`0%` / *Mute*) y pulso explícitamente **"Repetir audio"**, Akai reactive automáticamente el volumen al último nivel audible que tenía (o `20%` mínimo) para poder escuchar la repetición al instante.

## Definiciones
- **Ranura única sobrescribible (*Single-Slot Overwrite*):** Referencia única en memoria RAM que conserva exclusivamente el buffer Base64 del último audio sustantivo reproducido. Cada nueva locución sustantiva reemplaza la referencia anterior y la libera sin acumular listas, arrays ni archivos en disco.
- **Locución sustantiva:** Audio emitido como respuesta principal (`final` de Gemini o Fast-Path, alerta de contingencia/cuota), saludo de inicio (`startup`) o presentación inicial (`onboarding`).
- **Acuse transitorio / muestra de calibración:** Audios efímeros en RAM (`ack` de Track A o `playVolumePreview` de Spec 024) excluidos de la ranura de *Replay*.
- **Panel modular superior:** Contenedor desplegable de `210 × 196 px` en el Dock Compacto (`⚙`) donde reside la ranura reservada `#slot-voice-replay` (`26 px` de altura).

## Requisitos funcionales
- **RF-1 (Sustitución de la ranura `#slot-voice-replay`):** EL SISTEMA debe reemplazar la tarjeta no interactiva **"Repetir audio · Próximamente"** del panel modular superior (`⚙`) por un botón interactivo de una sola fila (`26 px` de altura), estilizado de forma coherente con el botón **"Consola en vivo"** y el control de volumen, preservando exactamente las dimensiones del panel (`210 × 196 px`) y sin desplazar la geometría del Dock Compacto ni los controles vecinos.
- **RF-2 (Retención de ranura única en RAM — *Single-Slot Overwrite*):** CUANDO Akai emita una locución sustantiva con audio válido (`final`, `startup` u `onboarding`), EL SISTEMA debe sobrescribir la ranura única de memoria con dicho audio y liberar la referencia previa, garantizando un máximo de `1` audio retenido en sesión y `0` escrituras en disco.
- **RF-3 (Exclusión de acuses transitorios y pruebas de volumen):** MIENTRAS la ranura única contenga una locución sustantiva previa, EL SISTEMA NO debe sobrescribirla cuando reproduzca un acuse instantáneo en RAM (`ack`) ni cuando ejecute la muestra auditiva del deslizador de volumen (`playVolumePreview`).
- **RF-4 (Estados visuales deterministas del botón):** EL SISTEMA debe reflejar claramente cuatro estados visuales y semánticos en el botón de *Replay*:
  1. **Sin audio disponible:** Deshabilitado y atenuado visualmente al arrancar antes de la primera locución sustantiva (etiqueta/título informativo).
  2. **Disponible (reposo):** Habilitado e interactivo cuando existe audio en ranura y Akai no está en `SPEAKING`, `LISTENING`, `THINKING` ni `REASONING_HIGH`.
  3. **Reproduciendo Replay (toggle activo):** Estado activo destacado (borde/acento `#D60B0B` e indicador de parada) que permite detener la repetición si el usuario vuelve a pulsar el botón.
  4. **Ocupado (bloqueado):** Deshabilitado temporalmente mientras Akai está ejecutando una locución real (`ack`, `final`, `startup`, `onboarding`), escuchando por micrófono (`LISTENING`) o procesando (`THINKING` / `REASONING_HIGH`).
- **RF-5 (Reproducción local instantánea de baja latencia):** CUANDO el usuario pulse el botón en estado disponible, EL SISTEMA debe reproducir localmente el audio retenido en `< 20 ms` a través del pipeline Web Audio (`finalAudio -> finalGainNode -> analyser -> masterVoiceGainNode -> destination`), sin invocar a Gemini, Groq ni Edge-TTS (`0` tokens, `0` red).
- **RF-6 (Integración visual preservando contexto en pantalla):** MIENTRAS la repetición esté en curso, EL SISTEMA debe animar en vivo el orbe 3D y el mini-visualizador en estado `SPEAKING` e indicar `Hablando...` en el panel modular, pero SIN sobrescribir el texto actual de `#status-orb-text` ni reabrir, cerrar o modificar el módulo visual izquierdo (`setSplitView`).
- **RF-7 (Toggle de detención limpia):** CUANDO el usuario vuelva a pulsar el botón mientras la repetición esté activa, EL SISTEMA debe detener inmediatamente la reproducción de *Replay*, liberar el canal de audio, retirar el candado de Wake Word y restaurar el visualizador y el botón a su estado previo (`WAITING` / `FALLBACK`).
- **RF-8 (Auto-reactivación desde Mute en Replay):** SI el volumen de voz de Akai se encuentra silenciado (`0%` / *Mute*) cuando el usuario pulsa **"Repetir audio"**, ENTONCES EL SISTEMA debe restaurar automáticamente el volumen al último nivel audible registrado en sesión (o `20%` si no existía nivel previo `> 0%`), actualizar el deslizador/ícono/porcentaje y persistir `"voice_volume"` en `config.json` antes de iniciar la reproducción del *Replay*.
- **RF-9 (Candado Wake Word y micrófono cerrado al finalizar):** MIENTRAS la repetición esté sonando, EL SISTEMA debe mantener activo el candado de inmunidad de Wake Word (`is_processing_locked = True`) para evitar auto-disparos acústicos por los altavoces; AL concluir la repetición, EL SISTEMA debe liberar el candado (`is_processing_locked = False`), restaurar el estado `WAITING` (o `FALLBACK` si aplica) y NO reactivar el micrófono (`espera_respuesta` nunca forzada en *Replay*).
- **RF-10 (Coexistencia con Audio Ducking, Modo Mini y Standby):** SI el usuario pasa a Standby (botón `X` o comando) o se dispara una nueva interacción durante una repetición, EL SISTEMA debe detener la repetición en curso limpiamente y liberar el candado sin dejar el botón bloqueado ni audio colgado; SI minimiza a Modo Mini (`—`), la transición debe ser continua sin errores y devolver los controles sincronizados al restaurar el Dock.

## Requisitos no funcionales
- **RNF-1 (Cero consumo de red, tokens y CPU en reposo):** La captura en ranura única y la reproducción de *Replay* deben consumir `0` tokens de Gemini/Groq, `0` peticiones de red, `0 MB` VRAM adicional y `0%` CPU adicional cuando no se reproduce.
- **RNF-2 (Memoria acotada Zero-Bloatware):** El almacenamiento en RAM queda estrictamente limitado a una única variable de referencia (`last_spoken_audio`) de ~40 KB – 250 KB típicos, sin historiales acumulativos ni archivos temporales en disco.
- **RNF-3 (Coherencia estética *Smoked-Glass* nativa):** El botón debe implementarse exclusivamente con HTML semántico y CSS nativo acorde al panel modular (`210 × 196 px`), con soporte de teclado (`Enter`/`Space` cuando tiene foco) sin interferir con la tecla prioritaria `Escape`.
- **RNF-4 (Tolerancia a fallos silenciosa):** Si el buffer Base64 retenido resultara inválido o fallara el elemento `<audio>` / Web Audio al reproducir el *Replay*, el sistema debe abortar silenciosamente la reproducción, liberar el candado de Wake Word, devolver la UI a `WAITING`/`FALLBACK` y registrar una advertencia ligera sin emitir ventanas de error ni bloquear el sistema.

## Casos límite
- **CL-1 (Arranque silencioso o fallo de saludo inicial):** Si Akai arranca sin red y el saludo inicial no genera buffer de audio válido, la ranura debe permanecer vacía (`null`) y el botón en estado deshabilitado ("Sin audio") hasta la primera locución válida.
- **CL-2 (Prueba de volumen previa al Replay o durante el silencio):** Si la ranura ya contiene una respuesta de Gemini y luego el usuario ajusta el slider de volumen (disparando `playVolumePreview`), pulsar después *Repetir audio* debe repetir la respuesta de Gemini, nunca la muestra de calibración. Asimismo, si una muestra de volumen sigue sonando cuando se pulsa *Replay*, la muestra se detiene limpiamente antes de reproducir el *Replay*.
- **CL-3 (Doble clic rápido o pulsaciones repetidas):** Múltiples clics consecutivos en `< 100 ms` sobre el botón *Replay* no deben provocar errores de promesa `play()` ni desincronizar `is_processing_locked`.
- **CL-4 (Standby y re-emergencia del Dock):** Al colapsar el Dock a Standby y reabrirlo posteriormente en la misma sesión, el último audio sustantivo retenido debe seguir disponible para *Replay*.
- **CL-5 (Bandeja del sistema intacta):** La incorporación del *Replay* no debe alterar ni modificar `tray_manager.py` (el icono de bandeja puede reflejar estados estándar existentes sin cambios de contrato en `tray_manager.py`).

## Fuera de alcance
- Historial múltiple de audios pasados (ej. últimos 5 mensajes o galería de locuciones).
- Persistencia del último audio hablado en disco entre reinicios de Akai (`config.json` o carpeta `assets/`).
- Control de velocidad de reproducción (`1.5x`) o barra de progreso (*scrubbing*) dentro del panel de `210 × 196 px`.
- Comandos de voz para activar el *Replay* por Fast-Path.

## Criterios de finalización
- `tools/qa_baseline.py --all --strict-tray` pasa al 100%.
- El panel modular superior mantiene exactamente `210 × 196 px` con `0 px` de desplazamiento del Dock y reemplaza `#slot-voice-replay` por el botón funcional de `26 px`.
- La ranura única almacena exclusivamente locuciones sustantivas (`final`, `startup`, `onboarding`) sin acumular buffers ni sobrescribirse con `ack` o pruebas de volumen.
- Al pulsar *Repetir audio*, suena la última locución en `< 20 ms` (`0` tokens, `0` red), anima el orbe 3D sin alterar `#status-orb-text` ni el módulo izquierdo, reactiva volumen automáticamente si estaba en Mute/`0%`, protege Wake Word mientras suena, permite detener en vivo con un segundo clic y no abre el micrófono al finalizar.

## Dudas abiertas
Ninguna (pendiente únicamente de validación en Grill-Me Secundario antes de pasar a Diseño e Implementación).
