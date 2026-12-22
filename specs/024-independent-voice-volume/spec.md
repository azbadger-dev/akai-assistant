# Spec 024 — Control Independiente de Volumen de Voz de Akai

Estado: implementada

## Contexto y objetivo
Actualmente la voz de Akai se reproduce a ganancia fija máxima (`100%`) sobre los canales de acuses instantáneos en RAM y de locuciones principales (Fast-Path, saludo de bienvenida y respuestas del cerebro en la nube). Si el usuario desea reducir o silenciar temporalmente la voz del asistente mientras escucha música, trabaja o conversa, solo puede hacerlo alterando el volumen maestro de Windows o el mezclador del sistema, afectando al resto de aplicaciones.

El objetivo de esta especificación es reemplazar la ranura reservada **"Volumen de voz · Próximamente"** del panel modular del engranaje (`⚙`) por un **control compacto e independiente de volumen de voz (`0%` a `100%` + silenciado rápido)** que module exclusivamente la salida vocal de Akai en vivo, mantenga la reactividad visual del orbe 3D incluso a volúmenes bajos, ofrezca una muestra breve en RAM al soltar el deslizador para validar el nivel elegido, y persista la preferencia en `config.json` (con salvaguarda de arranque audible mínimo).

## Usuarios
- **Usuario principal de escritorio Windows:** Ajusta dinámicamente el nivel de voz de Akai desde el panel modular superior del Dock Compacto sin alterar el audio de juegos, música, Discord u otras aplicaciones del sistema.

## Historias de usuario
- **HU-1.** Como usuario de Akai, quiero deslizar un control de volumen dentro del panel del engranaje para subir o bajar en tiempo real el volumen de la voz de Akai sin afectar el volumen maestro de Windows ni el de otras aplicaciones.
- **HU-2.** Como usuario, quiero hacer clic en el ícono de altavoz junto al deslizador para silenciar (*Mute*) y restaurar (*Unmute*) al instante el último nivel audible que tenía configurado.
- **HU-3.** Como usuario, quiero escuchar una muestra vocal breve e instantánea al soltar el deslizador (cuando Akai no esté hablando ni silenciada) para comprobar al momento cómo suena el volumen elegido sin consumir tokens.
- **HU-4.** Como usuario, quiero que el orbe 3D y el mini-visualizador sigan reaccionando normalmente a las frecuencias de voz aunque baje el volumen al `15%` o al `20%`, para conservar el feedback visual.
- **HU-5.** Como usuario, quiero que mi preferencia de volumen se guarde automáticamente en `config.json` entre sesiones, pero que si en la sesión anterior dejé la voz en `0%` o silenciada, al volver a iniciar Akai arranque en un nivel mínimo audible (`20%`) para no pensar que el audio falló.

## Definiciones
- **Panel modular superior:** Contenedor desplegable de `210 × 196 px` encima del visualizador en el Dock Compacto (`⚙`), donde reside la ranura reservada para el volumen de voz.
- **Control pre-fader del visualizador:** Análisis de frecuencias de audio capturado antes de la atenuación de volumen de salida, de modo que la deformación y el brillo del orbe 3D respondan a la señal vocal original independientemente del nivel de salida al altavoz.
- **Muestra de comprobación en RAM:** Audio breve pre-cargado en memoria local utilizado como prueba auditiva al soltar el deslizador sin invocar red ni consumir tokens.
- **Atenuación cruzada (*Audio Ducking*):** Transición suave de `120 ms` que atenúa un acuse en curso cuando llega la respuesta final.

## Requisitos funcionales
- **RF-1 (Sustitución de la ranura en una sola fila):** EL SISTEMA debe reemplazar la tarjeta no interactiva **"Volumen de voz · Próximamente"** del panel modular superior (`⚙`) por un control funcional compacto de **una sola fila**, compuesto por un botón/ícono interactivo de altavoz (silenciar/reactivar), un deslizador continuo de `0` a `100` y una etiqueta numérica de porcentaje en vivo (`0%`–`100%`), preservando intactas las dimensiones del panel (`210 × 196 px`), la ranura de **"Consola en vivo"** y la tarjeta de **"Repetir audio · Próximamente"**.
- **RF-2 (Aislamiento exclusivo a la voz de Akai):** EL SISTEMA debe aplicar el control de volumen únicamente sobre la salida de voz de Akai (acuses instantáneos en RAM, locuciones de Fast-Path, saludo de bienvenida/arranque y respuestas del cerebro), sin modificar el volumen maestro de Windows ni el nivel de audio de otras aplicaciones.
- **RF-3 (Curva perceptual y modulación en vivo sin chasquidos):** CUANDO el usuario arrastre o modifique el deslizador, EL SISTEMA debe actualizar en vivo el volumen de salida en `≤ 20 ms` percibidos mediante una curva perceptual progresiva y transiciones suaves que eviten chasquidos o cortes abruptos incluso si Akai está hablando en ese momento.
- **RF-4 (Alternancia rápida de silenciado — *Mute / Unmute*):** CUANDO el usuario pulse el botón de altavoz del control de volumen, EL SISTEMA debe alternar entre silenciar la voz (`0%`) y restaurar el último nivel audible previo dentro de la sesión (o `20%` si no existía un nivel previo mayor a `0%`), actualizando inmediatamente el estado visual del ícono, la posición del deslizador y el porcentaje mostrado.
- **RF-5 (Coexistencia con Audio Ducking):** MIENTRAS la voz tenga un volumen configurado distinto de `100%`, EL SISTEMA debe conservar íntegramente el comportamiento de atenuación cruzada (`120 ms`) entre acuses en RAM y respuestas finales sin sobrescribir ni reiniciar el volumen configurado por el usuario.
- **RF-6 (Reactividad pre-fader del orbe 3D):** MIENTRAS Akai hable a volúmenes bajos (ej. `10%`–`25%`), EL SISTEMA debe mantener la reactividad geométrica y lumínica del orbe 3D (y del mini-visualizador `88 × 88 px`) calculada antes de la atenuación de salida, y mostrar calma esférica normal cuando el audio esté en silencio (`0%` / *Mute*) o en espera.
- **RF-7 (Muestra auditiva breve al soltar el deslizador):** CUANDO el usuario suelte el deslizador tras ajustar un nivel mayor a `0%` y Akai no esté reproduciendo ninguna otra locución ni esperando transcripción de micrófono, EL SISTEMA debe reproducir una muestra breve desde memoria RAM al volumen recién seleccionado para validarlo al instante, sin consumir tokens, sin usar red, sin activar la escucha del micrófono al finalizar y devolviendo el visualizador a su estado previo al concluir. SI Akai ya está hablando al soltar el deslizador, ENTONCES EL SISTEMA debe reflejar el cambio en vivo sobre la locución en curso sin superponer la muestra de prueba.
- **RF-8 (Persistencia automática en `config.json`):** CUANDO el usuario suelte el deslizador o active/desactive el botón de silenciado, EL SISTEMA debe persistir de forma asíncrona o atómica el valor normalizado (`0.0` a `1.0`) en la clave `"voice_volume"` de `config.json` respetando la estructura del blueprint del proyecto.
- **RF-9 (Restauración al arranque con mínimo audible de seguridad):** CUANDO Akai inicie sesión y cargue `config.json`, EL SISTEMA debe aplicar inmediatamente el nivel de volumen guardado antes de emitir el saludo o primera locución. SI el valor guardado en `config.json` es `0.0` (o inferior o igual a `0.0`), ENTONCES EL SISTEMA debe inicializar la sesión en el nivel mínimo audible de seguridad (`0.20` / `20%`) y sincronizar ese valor normalizado en `config.json` para que el deslizador, el audio y la configuración queden consistentes desde el arranque, manteniendo sin bloqueo el ajuste manual a `0%` durante la sesión.
- **RF-10 (Accesibilidad e interacción por teclado/rueda):** CUANDO el deslizador o el botón de altavoz tengan el foco del teclado en el panel modular, EL SISTEMA debe permitir ajustar el volumen con flechas de dirección o activar *Mute/Unmute* sin cerrar el panel ni interferir con el comportamiento prioritario de la tecla `Escape`.

## Requisitos no funcionales
- **RNF-1 (Cero latencia de red y cero consumo de tokens):** Ni el ajuste de volumen, ni la muestra auditiva al soltar el deslizador, ni la persistencia deben realizar peticiones de red, generar procesos externos ni consumir tokens de cuota.
- **RNF-2 (Zero-Bloatware en reposo):** Con el panel cerrado o en modo de espera (`STANDBY`), el módulo de control de volumen debe consumir `0%` CPU adicional, `0 MB` VRAM adicional y no ejecutar temporizadores continuos.
- **RNF-3 (Coherencia estética *Smoked-Glass* nativa):** El control debe construirse íntegramente con HTML semántico y CSS nativo acorde al panel modular (`210 × 196 px`), fondo translúcido oscuro, acento carmesí `#D60B0B` en el relleno activo de la pista y texto en gris platino legible.
- **RNF-4 (Tolerancia a fallos silenciosa):** Si `config.json` es ilegible o contiene valores fuera de rango/corruptos para `"voice_volume"`, el sistema debe acotar o usar el valor seguro por defecto (`1.0` o `0.20` si `<= 0.0`) y registrar una advertencia en log sin mostrar ventanas de error ni bloquear la interfaz.

## Casos límite
- **CL-1 (Arrastre rápido o múltiples cambios seguidos):** Movimientos rápidos repetidos sobre el deslizador deben actualizar la ganancia en vivo sin saturar escrituras a disco ni emitir múltiples muestras superpuestas al soltar.
- **CL-2 (Soltar el deslizador en `0%` o pulsar Mute durante la muestra):** Si el usuario lleva el deslizador a `0%` o pulsa *Mute* mientras suena la muestra de prueba, el audio debe silenciarse o detenerse de inmediato sin esperar a que termine la frase de prueba.
- **CL-3 (Akai en estado `LISTENING` o transición a Modo Mini/Standby):** Si el panel se cierra al minimizar a Modo Mini o pasar a Standby, el nivel de volumen configurado debe conservarse vigente para futuras locuciones; si Akai está escuchando por micrófono, soltar el deslizador no debe disparar audio de prueba sobre la captura.
- **CL-4 (Valor corrupto en `config.json`):** Si `"voice_volume"` en `config.json` contiene texto inválido, `null`, valores negativos o superiores a `1.0`, el backend debe sanear el valor al rango `[0.0, 1.0]` (aplicando la regla de mínimo audible `0.20` al arranque si resulta `<= 0.0`).
- **CL-5 (Bandeja del sistema intacta):** La incorporación del control de volumen no debe modificar el icono, textos ni comportamiento de `tray_manager.py`.

## Fuera de alcance
- Comandos de voz por Fast-Path para ajustar volumen (ej. *"Akai, baja tu volumen al 40%"*), reservados como extensión futura opcional.
- Implementación funcional del botón **"Repetir audio"** (corresponde a Spec 025).
- Ecualizador multibanda o control de volumen por aplicación de Windows.

## Criterios de finalización
- `tools/qa_baseline.py --all` pasa al 100% y la bandeja del sistema permanece intacta.
- El panel modular superior mantiene exactamente `210 × 196 px` sin desplazamientos del Dock y muestra en una sola fila el ícono de altavoz/mute, el slider `0%–100%` y el porcentaje vivo.
- El slider y el botón Mute modulan en vivo exclusivamente la voz de Akai sin afectar otras apps ni romper el Audio Ducking de `120 ms`.
- Al soltar el slider en un valor `> 0%` (en reposo activo / sin hablar ni escuchar), suena la muestra breve en RAM (`0` tokens) y el visualizador regresa limpiamente a su estado previo.
- Al cerrar y reiniciar Akai, se restaura el valor guardado en `config.json`, y si se había dejado en `0%`/Mute, arranca automáticamente en `20%` (`0.20`).
- El orbe 3D mantiene reactividad visual legible incluso a volúmenes bajos (`15%`–`20%`).

## Dudas abiertas
Ninguna (aprobada en Grill-Me Inicial, Grill-Me Secundario, Grill-Me de Intención y certificada 15/15 por QA).
