# Spec 023 — Visor de Uso de Tokens en Consola ("Tokens") y Fail-Safe de Cuota en Akai

Estado: implementada

## Contexto y objetivo
Durante sesiones de desarrollo o uso diario de **Akai (`Hydrogen High` / `Neon High`)**, el usuario puede agotar la cuota de **Antigravity (`Gemini Models`)** sin advertencia previa. Cuando esto ocurre en medio de una petición, el asistente falla con `RESOURCE_EXHAUSTED` / código `429` y cae en un mensaje genérico de error de núcleo (*"Tuve una pequeña interrupción en mi núcleo; ya me restablecí..."*), sin indicar que el problema es falta de cuota ni cuándo se restablecerá el servicio.

El objetivo de esta especificación es doble:
1. Integrar una tercera pestaña **`Tokens`** dentro de la barra de la Consola en vivo (`Todos` | `Avisos` | `Tokens`) en la Ventana Grande (*Smoked-Glass*), consultando en tiempo real la fuente oficial `agy -p "/usage" --output-format json --print-timeout 15s` con **0 consumo de tokens**, mostrando gráficas nativas para las ventanas de **5 horas** y **1 semana** de `Gemini Models` con la paleta cromática oficial de Akai (Blanco/Platino, Rosado carmesí `#FF7A8A` y Rojo oscuro `#D60B0B` / `#9E0808`).
2. Implementar un **Fail-Safe conversacional de cuota agotada (`429` / `RESOURCE_EXHAUSTED`)** en el demonio de Antigravity y el orquestador principal, de modo que Akai informe con voz (Vivienne), texto en el orbe y tarjeta en `modulo_izquierdo` **exactamente hasta qué hora y qué día local** volverá a estar disponible la nube, manteniendo **100% operativos los comandos locales del Fast-Path Router** durante el enfriamiento.

## Usuarios
- **Usuario principal de escritorio Windows:** Supervisa la disponibilidad de sus ventanas de cuota (`5h` y `1 semana`) desde la Consola en vivo de Akai sin consumir tokens adicionales, y recibe información precisa (hora y día exactos) junto con continuidad local si alcanza el límite `429`.

## Historias de usuario
- **HU-1.** Como usuario de Akai, quiero abrir la pestaña **`Tokens`** en la Consola en vivo para ver de un vistazo cuánto porcentaje restante tengo en la ventana de **5 horas** y en la ventana de **1 semana** de `Gemini Models`, cuánto he consumido, cuánto falta para la renovación y a qué hora y día exactos se reinician.
- **HU-2.** Como usuario, quiero que la consulta de uso consuma **0 tokens** y no genere tráfico ni subprocesos en reposo, ejecutándose únicamente al abrir o refrescar la pestaña `Tokens`, al terminar un turno de Akai mientras esa pestaña es visible, o al producirse un error de cuota.
- **HU-3.** Como usuario, quiero ver colores inequívocos de estado en la pestaña `Tokens` (Blanco/Platino cuando hay buena disponibilidad, Rosado carmesí `#FF7A8A` en precaución y Rojo oscuro `#D60B0B` en estado crítico) y contar con un botón **`↻ Actualizar`** en la toolbar cuando esté en `Tokens` (manteniendo **`Reiniciar`** accesible).
- **HU-4.** Como usuario, si Akai alcanza el límite de cuota `429` / `RESOURCE_EXHAUSTED`, quiero que no me dé un error genérico de núcleo, sino que me diga claramente con voz, texto en el orbe y tarjeta informativa a qué hora y qué día local regresa la nube, recordándome que los comandos locales (apps, luces, hora) siguen activos.
- **HU-5.** Como usuario, mientras dure el periodo de enfriamiento (`quota_blocked_until`), quiero que si hago otra consulta que requiera la nube, Akai responda de inmediato (`< 150 ms`) sin lanzar acuse RAM ni reintentar llamadas fallidas a `agy.exe`, pero dejando pasar con normalidad cualquier comando local del Fast-Path Router.

## Definiciones
- **Fuente Oficial de Cuota (`/usage`):** Ejecución asíncrona silenciosa (`CREATE_NO_WINDOW`) del comando `agy -p "/usage" --output-format json --print-timeout 15s`, cuyo resultado reporta `"total_tokens": 0` y expone `command.data.groups` con el grupo `"Gemini Models"` y los cubos `gemini-5h` (ventana de 5 horas) y `gemini-weekly` (ventana de 1 semana).
- **Matriz Oficial de Umbrales de Akai:**
  - **Óptimo (`optimal`) — Blanco/Platino (`#FFFFFF` / `#E5E4E2`):** `>= 30%` restante en `gemini-5h` **y** `>= 20%` restante en `gemini-weekly`.
  - **Precaución (`warning`) — Rosado carmesí (`#FF7A8A`):** `15%–29.99%` restante en `gemini-5h` **o** `10%–19.99%` restante en `gemini-weekly` (sin caer en crítico).
  - **Crítico (`critical`) — Rojo oscuro (`#D60B0B` / `#9E0808`):** `< 15%` restante en `gemini-5h` **o** `< 10%` restante en `gemini-weekly`, o bloqueo `429` activo (`0%`).
- **Cooldown de Cuota (`quota_blocked_until`):** Marca temporal en memoria RAM que registra hasta cuándo la ventana afectada permanece agotada tras un error `429` / `RESOURCE_EXHAUSTED`, evitando reintentos innecesarios a la nube hasta su vencimiento o hasta que `/usage` confirme renovación.

## Requisitos funcionales
- **RF-1 (Consulta oficial con `0` tokens y parsing local de horarios):** EL SISTEMA debe implementar un monitor de cuota dedicado que ejecute de forma asíncrona y sin ventana de consola (`CREATE_NO_WINDOW`, timeout `15s`) el comando `agy -p "/usage" --output-format json --print-timeout 15s`, extrayendo del grupo `"Gemini Models"` los cubos `gemini-5h` y `gemini-weekly`: `% restante`, `% usado` (`100 - % restante`), nivel de umbral (`optimal` / `warning` / `critical`), timestamp ISO UTC de renovación (`reset_time`), cuenta regresiva restante y texto legible en español con **hora y día local exactos** (ej. *"hoy a las 10:00 PM"* o *"martes 8 de diciembre a las 5:00 PM"*).
- **RF-2 (Política Zero-Bloatware bajo demanda):** EL SISTEMA no debe ejecutar sondeos periódicos en segundo plano mientras la pestaña `Tokens` no esté visible ni mientras Akai esté en reposo/Standby/Minimizado (`0%` CPU y `0` subprocesos de `/usage` en reposo). La consulta a `/usage` solo debe dispararse:
  1. Al pulsar la pestaña **`Tokens`** en la Consola en vivo o pulsar **`↻ Actualizar`**.
  2. Al concluir un turno conversacional de Akai (`Deep Brain`), únicamente si la Ventana Grande está abierta en modo Consola con la pestaña **`Tokens`** activa en pantalla y han transcurrido al menos `3 segundos` desde la última consulta.
  3. Al interceptarse un evento de cuota agotada (`429` / `RESOURCE_EXHAUSTED`) para obtener el timestamp exacto de renovación.
- **RF-3 (Tercera pestaña `Tokens` en `#console-toolbar`):** EL SISTEMA debe añadir el botón segmentado **`Tokens`** junto a **`Todos`** y **`Avisos`** dentro del grupo de filtros de `#console-toolbar` (`Todos` | `Avisos` | `Tokens`). CUANDO el usuario seleccione **`Tokens`**, EL SISTEMA debe ocultar el listado de logs de consola y mostrar la vista nativa de uso de cuota (`#console-tokens-view`), reemplazando visualmente el botón **`Copiar`** por **`↻ Actualizar`** mientras **`Reiniciar`** permanece visible y funcional con su confirmación en 2 clics. AL regresar a **`Todos`** o **`Avisos`**, debe restaurarse el botón **`Copiar`** y la lista de logs sin perder entradas ni estado de filtro.
- **RF-4 (Gráficas nativas *Smoked-Glass* y paleta de umbrales):** MIENTRAS la pestaña **`Tokens`** esté activa, EL SISTEMA debe renderizar únicamente con HTML/CSS/SVG nativo (sin librerías externas) un panel para **`Gemini Models`** con anillos SVG duales lado a lado para la **Ventana de 5 horas** y la **Ventana de 1 semana**, mostrando en cada uno:
  - Porcentaje restante destacado y porcentaje consumido (`% usado`).
  - Arco SVG calibrado al porcentaje restante con color evaluado por cubo (`#FFFFFF` / `#E5E4E2` en óptimo, `#FF7A8A` en precaución y `#D60B0B` / `#9E0808` en crítico, nunca naranja).
  - Cuenta regresiva en tiempo real actualizada en JavaScript cada `1 segundo` (sin lanzar subprocesos) y texto explícito con **hora y día local de renovación**, más un estado global resumido del grupo y marca de última actualización.
  - Estado de carga claro durante la consulta inicial/manual y manejo visual informativo (con opción de reintentar) si `/usage` falla o agota el timeout.
- **RF-5 (Intercepción de `429` / `RESOURCE_EXHAUSTED` en `AntigravityDaemon`):** EL SISTEMA debe inspeccionar las respuestas y líneas de salida/error (`stdout` y `stderr`) de `agy.exe` en `AntigravityDaemon` para detectar errores de cuota agotada (`RESOURCE_EXHAUSTED`, `code 429`, `429`, `Individual quota reached` o `Resets in ...`). CUANDO ocurra uno de estos errores, EL SISTEMA no debe devolver el mensaje genérico de *"tuve una pequeña interrupción en mi núcleo"*, sino clasificar el fallo como error tipado de cuota agotada adjuntando la duración `Resets in ...` si aparece en el texto del error.
- **RF-6 (Fail-Safe conversacional compuesto con hora y día exactos):** CUANDO se dispare la intercepción de cuota agotada durante un turno de Akai, EL SISTEMA debe consultar `/usage` (con respaldo inmediato de cálculo local a partir de `Resets in XhYmZs` si `/usage` falla o tarda), identificar si la ventana bloqueada corresponde a **5 horas** o a **1 semana**, activar el cooldown `quota_blocked_until` y responder con:
  1. **Voz (Vivienne):** mensaje claro indicando que se quedó sin cuota de uso en la nube y **exactamente hasta qué hora y qué día local** podrá volver a utilizarla.
  2. **`texto_orbe`:** resumen conciso acorde al límite de palabras del orbe (ej. *"Cuota agotada hasta las 10:00 PM"*).
  3. **Tarjeta en `modulo_izquierdo`:** tarjeta informativa *Smoked-Glass* con la ventana afectada, hora y día exactos de renovación y una nota breve indicando que los comandos locales (abrir apps, control de iluminación, fecha/hora y telemetría) siguen operativos.
- **RF-7 (Cooldown inmediato `< 150 ms` y supervivencia 100% del Fast-Path Router):** MIENTRAS `quota_blocked_until` esté activo en el futuro, EL SISTEMA debe:
  - Mantener **100% operativo el Fast-Path Router local** para comandos locales antes de verificar el bloqueo de nube.
  - Si llega una petición que sí requiere modelo en la nube (`Deep Brain`), interceptarla **antes** de reproducir acuses RAM o invocar a `agy.exe`, respondiendo de inmediato (`< 150 ms` de despacho) con el recordatorio de cuota agotada y la hora/día exactos de renovación.
  - Limpiar automáticamente `quota_blocked_until` cuando el reloj local supere dicha marca temporal o cuando una consulta exitosa de `/usage` (por ejemplo al pulsar **`↻ Actualizar`** en `Tokens`) confirme que la cuota ya fue renovada (`remaining > 0%` en la ventana afectada o ausencia de bloqueo).
- **RF-8 (Preservación de Consola en Vivo, Deep Focus, Escape y Bandeja):** EL SISTEMA debe conservar íntegros todos los comportamientos de la Consola en vivo (streaming de logs en RAM cuando la pestaña `Tokens` está abierta sin corromper la vista, `Escape` cerrando solo la ventana, ocultamiento automático en Mini/Standby deteniendo el temporizador JS de 1s, soporte visual `.dock-deep-focus`, y preservación al 100% de `tray_manager.py` y las ranuras restantes del panel `⚙`).

## Requisitos no funcionales
- **RNF-1 (Zero-Bloatware y 0 tokens de monitoreo):** La consulta de `/usage` debe registrar `"total_tokens": 0`; con la pestaña `Tokens` cerrada, oculta o en `STANDBY`, el temporizador de cuenta regresiva en JS debe detenerse (`clearInterval`) y no deben ejecutarse subprocesos de monitoreo (`0` procesos extra, `0 MB` VRAM adicionales).
- **RNF-2 (Latencia de Fail-Safe y Cooldown):** La respuesta durante un `quota_blocked_until` activo debe despacharse localmente en `< 150 ms` sin invocar `agy.exe` ni generar bloqueos en el hilo de PyWebView.
- **RNF-3 (Integridad visual nativa *Smoked-Glass*):** Toda la pestaña `Tokens` debe implementarse con HTML/CSS/SVG nativo en armonía con `expanded.css`, usando exclusivamente la paleta aprobada (`#FFFFFF` / `#E5E4E2`, `#FF7A8A`, `#D60B0B` / `#9E0808`), sin naranja ni librerías externas de gráficas, y respetando `@media (prefers-reduced-motion: reduce)`.
- **RNF-4 (Tolerancia a fallos silenciosa):** Si `agy -p "/usage"` devuelve JSON inválido, falla por red/timeout o no contiene el grupo `"Gemini Models"`, el monitor debe absorber el fallo sin colgar la UI ni mostrar diálogos del SO, informando un estado recuperable en `Tokens` y usando el parser de respaldo `Resets in ...` en el Fail-Safe `429`.

## Casos límite
- **CL-1 (Cambio de día o mes en `reset_time`):** Si `reset_time` en UTC (ej. `2026-12-02T03:00:59Z`) corresponde al día siguiente en UTC pero sigue siendo **"hoy"** en hora local (ej. `10:00 PM` UTC-5), el formateador debe usar la zona horaria local real del sistema para decir `"hoy"` cuando coincida con la fecha local actual, `"mañana"` si corresponde al día siguiente local, o `"<día de la semana> <número> de <mes>"` (ej. `"martes 8 de diciembre"`) para fechas posteriores.
- **CL-2 (Solo una ventana agotada vs. ambas ventanas):** Si `gemini-5h` llega a `0%` mientras `gemini-weekly` tiene `85%`, la ventana de 5 horas se colorea en rojo oscuro crítico (`#D60B0B`) y la semanal conserva su color correspondiente (`#FFFFFF`), mientras el badge global refleja el estado más severo (`critical`).
- **CL-3 (Petición en `Neon High` durante `429`):** Dado que `Hydrogen High` y `Neon High` comparten el mismo grupo `Gemini Models`, si el usuario activa razonamiento avanzado (`HIGH`) y golpea `429` (o existe cooldown activo), el sistema debe activar igualmente el Fail-Safe de cuota sin intentar un fallback infinito ni quedarse en estado `THINKING`/`REASONING_HIGH` colgado.
- **CL-4 (Logs entrantes mientras el usuario mira `Tokens`):** Mientras la pestaña `Tokens` está abierta y llegan nuevos logs por `appendConsoleEntries`, estos deben incorporarse normalmente al búfer y al listado de consola en segundo plano sin cambiar de pestaña ni robar foco a `Tokens`.
- **CL-5 (Cierre/Standby/Modo Contenido con temporizador activo):** Al cambiar de `Tokens` a `Contenido`, colapsar `expanded_window` o entrar en `Mini`/`Standby`, el intervalo JS de cuenta regresiva (`1s`) debe limpiarse inmediatamente para mantener `0%` CPU en reposo.
- **CL-6 (Formato variable de `Resets in`):** El parser de respaldo debe soportar combinaciones parciales de duración como `Resets in 3h50m12s`, `Resets in 45m10s`, `Resets in 1d2h`, o `Resets in 20s`.
- **CL-7 (Ventana al 100% sin ciclo activo / `reset_time` en 1970):** Si una ventana reporta `>= 99.9%` restante o un `reset_time` inválido/en el pasado (ej. `1970-01-01T00:00:00Z`), la vista `Tokens` debe mostrar *"Sin consumo activo"* / *"Lista para usar"* en lugar de una fecha de 1970 o una cuenta regresiva negativa.
- **CL-8 (Memoria de sub-pestaña en sesión):** Si el usuario cierra o colapsa la Consola estando en `Tokens` (o en `Avisos`) y vuelve a abrir la Consola en vivo dentro de la misma sesión de Akai, la interfaz debe recordar la última sub-pestaña activa; si esa sub-pestaña es `Tokens`, debe disparar automáticamente una lectura fresca de `/usage`.

## Fuera de alcance
- Gráficas o alertas para modelos de terceros (`Claude and GPT models`) como vista principal (la vista se enfoca exclusivamente en `Gemini Models` que alimenta a Akai).
- Historial persistente en base de datos o gráficos históricos multi-día de consumo pasado.
- Conmutación automática hacia otro proveedor LLM externo (ej. Groq) como reemplazo conversacional completo de Deep Brain cuando `Gemini Models` está en `429`.
- Implementación del control de volumen independiente (Spec 024) o botón de repetición de último audio (Spec 025).

## Criterios de finalización
- `tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies` pasa al 100%.
- La pestaña **`Tokens`** en `#console-toolbar` (`Todos` | `Avisos` | `Tokens`) consulta `agy -p "/usage" --output-format json` con `0` tokens y renderiza los anillos SVG duales de 5h y 1 semana en la paleta oficial (`#FFFFFF`, `#FF7A8A`, `#D60B0B`) con cuenta regresiva en vivo, hora/día local exactos y botón **`↻ Actualizar`** en la toolbar.
- Ante un `429` / `RESOURCE_EXHAUSTED` (real o simulado en pruebas E2E), Akai intercepta el error en `AntigravityDaemon`, informa por voz + orbe + tarjeta la hora y día local exactos de renovación, activa `quota_blocked_until` (`< 150 ms` en reintentos de nube) y mantiene 100% operativo el Fast-Path Router local.
- `testing-checklist.md` certificado al 100% sin regresiones ni archivos temporales residuales.

## Dudas abiertas
Ninguna (todas las aclaraciones fueron validadas en el Grill-Me Inicial y Secundario).
