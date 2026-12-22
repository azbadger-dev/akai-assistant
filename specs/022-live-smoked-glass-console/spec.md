# Spec 022 — Consola en Vivo Smoked-Glass

Estado: implementada

## Contexto y objetivo
Cuando Akai se ejecuta de manera silenciosa en segundo plano sobre Windows, el sistema operativo no muestra ninguna consola de diagnóstico. Si el asistente tarda más de lo habitual, espera una respuesta externa o encuentra un error de red/audio/herramienta, el usuario no puede ver en tiempo real qué está ocurriendo sin abrir archivos de registro manualmente o consultar externamente.

El objetivo de esta especificación es activar la ranura **Consola en vivo** dentro del panel modular del engranaje (`⚙`) para abrir una **Consola de diagnóstico en tiempo real** con la misma estética cristalina ahumada de la Ventana Grande de Akai, permitiendo ver en vivo los eventos, advertencias y errores del sistema sin crear procesos pesados adicionales, y facilitando acciones inmediatas de diagnóstico (copiar registros, filtrar avisos/errores, alternar con la vista de contenido o reiniciar Akai).

## Usuarios
- **Usuario principal de escritorio Windows:** Supervisa el funcionamiento de Akai en tiempo real cuando sospecha lentitud, bloqueos o errores, y decide al instante si dejar que la tarea termine o reiniciar el asistente.

## Historias de usuario
- **HU-1.** Como usuario de Akai, quiero pulsar **Consola en vivo** dentro del panel del engranaje (`⚙`) para abrir una ventana flotante movible y redimensionable con la actividad en vivo de Akai en estética ahumada, replegando automáticamente el panel del engranaje para despejar el Dock.
- **HU-2.** Como usuario, quiero ver el historial reciente de la sesión actual desde el arranque y los nuevos eventos llegando en tiempo real con hora y severidad diferenciada, aunque Akai haya iniciado silenciosamente sin ventana de sistema.
- **HU-3.** Como usuario, quiero que el desplazamiento automático siga las líneas nuevas pero se pause automáticamente cuando subo a leer eventos anteriores, con una forma rápida de volver al final.
- **HU-4.** Como usuario, quiero filtrar rápidamente entre todos los eventos o solo advertencias y errores, copiar los registros visibles al portapapeles y reiniciar Akai desde la propia consola con confirmación rápida en 2 clics si confirmo que algo se trabó.
- **HU-5.** Como usuario, quiero que si llega una respuesta visual nueva de Akai mientras consulto la consola, esta no me interrumpa, y poder alternar entre la vista de **Consola** y la vista de **Contenido** desde la barra superior cuando haya contenido disponible.

## Definiciones
- **Consola en vivo:** Modo de visualización de diagnóstico en tiempo real integrado dentro de la misma Ventana Grande flotante de Akai (reutilizando su ventana, arrastre y redimensionamiento sin crear una ventana independiente adicional).
- **Historial volátil en memoria:** Búfer acotado en memoria RAM que conserva los eventos más recientes de la sesión en curso (hasta 400 líneas) sin crear archivos temporales extra en disco.
- **Vista dual (Consola / Contenido):** Capacidad de la Ventana Grande para mostrar la Consola en vivo o el contenido estructurado de respuestas de Akai, permitiendo alternar entre ambas vistas cuando exista contenido disponible.

## Requisitos funcionales
- **RF-1 (Activación desde el panel modular):** EL SISTEMA debe reemplazar la ranura "Próximamente" de **Consola en vivo** dentro del panel del engranaje (`⚙`) por un botón interactivo funcional. CUANDO el usuario pulse **Consola en vivo**, EL SISTEMA debe abrir la Consola en vivo en la Ventana Grande y replegar automáticamente el panel del engranaje para despejar el Dock Compacto.
- **RF-2 (Captura continua en memoria desde el arranque):** EL SISTEMA debe capturar en memoria RAM desde el inicio de la sesión todos los mensajes operativos, advertencias, errores y trazas del asistente —incluso en ejecución silenciosa sin consola de Windows— conservando hasta las últimas 400 entradas con marca de tiempo y nivel de severidad (`INFO`, `WARNING`, `ERROR`) sin alterar ni duplicar el archivo de log persistente.
- **RF-3 (Reutilización de la Ventana Grande):** CUANDO se abra la Consola en vivo, EL SISTEMA debe mostrarla reutilizando la Ventana Grande flotante existente (sin crear una tercera ventana de navegador), preservando su estética de cristal ahumado, el tirador de arrastre libre, el redimensionamiento por los 8 bordes/esquinas, su memoria de posición/tamaño en sesión y su adaptación visual en modo de concentración profunda.
- **RF-4 (Flujo en tiempo real y diferenciación visual):** MIENTRAS la Consola en vivo esté visible, EL SISTEMA debe renderizar el historial acumulado en memoria y añadir los nuevos eventos en tiempo real en tipografía monoespaciada con diferenciación visual clara por nivel (`INFO`, `WARNING`, `ERROR`), permitiendo seleccionar texto libremente.
- **RF-5 (Auto-scroll inteligente):** MIENTRAS la Consola en vivo esté posicionada al final del listado y lleguen nuevos eventos, EL SISTEMA debe desplazar automáticamente la vista hacia la entrada más reciente. CUANDO el usuario desplace el listado hacia arriba para leer entradas anteriores, EL SISTEMA debe pausar el desplazamiento automático y ofrecer un indicador/botón discreto para volver al final en vivo.
- **RF-6 (Filtro rápido por severidad):** EL SISTEMA debe ofrecer en la barra superior de la Consola en vivo un selector de filtro rápido entre **"Todos"** y **"Avisos y errores"** (`WARNING`/`ERROR`), actualizando al instante las entradas visibles sin perder los eventos ocultos por el filtro.
- **RF-7 (Copiar registros al portapapeles):** CUANDO el usuario pulse el botón **"Copiar"** en la barra superior de la Consola en vivo, EL SISTEMA debe copiar al portapapeles del sistema los registros actualmente visibles (respetando el filtro activo) en texto plano legible y mostrar una confirmación visual breve (`"Copiado"`) durante ~1.5 segundos.
- **RF-8 (Reinicio rápido con confirmación en 2 clics):** EL SISTEMA debe incluir un botón **"Reiniciar"** en la barra superior de la Consola en vivo. CUANDO el usuario lo pulse por primera vez, EL SISTEMA debe cambiar el botón a estado de confirmación (**"¿Confirmar?"**) durante 3 segundos sin reiniciar todavía; SI el usuario vuelve a pulsarlo dentro de esa ventana de 3 segundos, ENTONCES EL SISTEMA debe reiniciar en caliente el asistente; SI transcurren 3 segundos sin segunda pulsación (o se cierra/cambia de vista), el botón debe volver automáticamente a su estado normal **"Reiniciar"**.
- **RF-9 (Convivencia no intrusiva con contenido y conmutador Consola/Contenido):** MIENTRAS la Consola en vivo esté abierta y Akai genere una nueva respuesta visual para el módulo de contenido, EL SISTEMA debe mantener visible la Consola sin reemplazarla automáticamente, conservando el nuevo contenido en memoria y habilitando en la barra superior un interruptor rápido entre **"Consola"** y **"Contenido"** para que el usuario alterne cuando desee.
- **RF-10 (Cierre con botón de ventana y prioridad de `Escape`):** CUANDO el usuario pulse el botón de cierre/colapso de la Ventana Grande o presione la tecla `Escape` teniendo el foco en la Consola en vivo, EL SISTEMA debe cerrar únicamente la Consola en vivo (guardando posición y tamaño de la ventana y restaurando el previsualizador lateral en el Dock si existe contenido activo), sin ejecutar el cierre de emergencia global de Akai.
- **RF-11 (Cierre automático en Modo Mini y Standby):** CUANDO Akai entre en Modo Mini o en modo de espera (`STANDBY`), EL SISTEMA debe ocultar automáticamente la Consola en vivo y detener cualquier envío de actualizaciones hacia la interfaz, conservando intacto el historial en memoria RAM para la siguiente apertura.
- **RF-12 (Preservación íntegra de la bandeja del sistema y ranuras restantes):** EL SISTEMA debe mantener 100% intacta la bandeja del sistema y conservar las otras dos ranuras "Próximamente" (**Volumen de voz** y **Repetir audio**) en el panel del engranaje sin alteraciones funcionales.

## Requisitos no funcionales
- **RNF-1 (Cero consumo adicional con consola cerrada — Zero-Bloatware):** MIENTRAS la Consola en vivo esté cerrada o Akai esté en modo de espera, EL SISTEMA no debe enviar eventos al DOM, no debe ejecutar temporizadores activos en la interfaz y debe mantener `0 MB` adicionales de VRAM y `0` procesos de navegador nuevos; la huella del búfer acotado en RAM debe permanecer por debajo de `256 KB`.
- **RNF-2 (Latencia de apertura y refresco):** La apertura de la Consola con hasta 400 líneas acumuladas debe completarse en `≤ 250 ms` y los nuevos eventos deben reflejarse en vivo en `≤ 200 ms` sin congelar el desplazamiento ni el audio.
- **RNF-3 (Seguridad contra inyección HTML):** Todo texto capturado en registros (incluyendo símbolos `<`, `>`, `&`, comillas o rutas de sistema) debe renderizarse como texto plano escapado, nunca como HTML ejecutable.
- **RNF-4 (Coherencia estética nativa):** Toda la barra de herramientas, filtros, insignias de nivel y listado monoespaciado deben construirse en HTML semántico y CSS nativo acorde al estilo *Smoked-Glass* oscuro con acento `#D60B0B`, sin librerías externas.
- **RNF-5 (Tolerancia a fallos silenciosa):** Cualquier error durante la captura de salida, serialización, envío a la interfaz o copiado al portapapeles debe absorberse silenciosamente sin provocar recursión infinita de logs, popups del sistema operativo ni caídas del asistente.

## Casos límite
- **CL-1 (Ráfaga intensa de logs):** Si se producen 100+ líneas de log en menos de 1 segundo, el búfer debe mantenerse acotado en 400 entradas sin saturar la memoria ni bloquear el hilo de interfaz.
- **CL-2 (Consola abierta con 0 eventos que coincidan con el filtro):** Si el usuario selecciona **"Avisos y errores"** y no existen advertencias ni errores aún, la consola debe mostrar un estado vacío claro e informativo (ej. *"Sin avisos ni errores registrados en esta sesión."*).
- **CL-3 (Recursión de logs durante emisión a la UI):** Si ocurre un error al empujar una línea de log hacia la ventana de la consola, el manejador no debe re-invocar indefinidamente la emisión de logs sobre sí mismo.
- **CL-4 (Alternancia rápida Contenido ↔ Consola y apertura desde Ventana Grande):** Si la Ventana Grande ya estaba abierta mostrando contenido estructurado y el usuario pulsa **Consola en vivo** en el panel `⚙`, la misma ventana debe cambiar suavemente a Modo Consola sin parpadear ni perder el contenido previo (accesible de vuelta con el conmutador).
- **CL-5 (Caracteres especiales y rutas Unicode):** Mensajes con trazas multilínea, JSON crudo, rutas con espacios/paréntesis/apóstrofos Unicode o emojis deben renderizarse íntegros y copiarse correctamente al portapapeles.

## Fuera de alcance
- Entrada interactiva de comandos de terminal dentro de la consola (es una consola de inspección/diagnóstico en solo lectura más acciones rápidas).
- Modificación o borrado del archivo de log histórico en disco (`logs/akai.log`).
- Creación de una tercera ventana independiente de PyWebView.
- Implementación funcional de Volumen de voz (Spec 023) o Repetir último audio (Spec 024).

## Criterios de finalización
- Todas las pruebas de línea base y de la lista de comprobación de la spec pasan al 100% en la aplicación real.
- La Consola en vivo abre desde el panel `⚙` reutilizando la Ventana Grande con arrastre, redimensionamiento y estética *Smoked-Glass* (`0` procesos WebView2 nuevos) y repliega automáticamente el panel `⚙`.
- Captura en vivo eventos, advertencias y errores incluso en ejecución silenciosa, con auto-scroll inteligente, filtro por nivel, copia al portapapeles y reinicio con confirmación en 2 clics.
- Convive sin interrupciones con nuevas respuestas visuales (conmutador `Consola`/`Contenido`), se cierra con `Escape` sin matar la app, se oculta en Modo Mini/Standby y mantiene `tray_manager.py` intacto.

## Dudas abiertas
Ninguna (todas las aclaraciones fueron aprobadas en el Grill-Me Secundario).
