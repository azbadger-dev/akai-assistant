# Spec 021 — Panel de Configuración Modular en el Dock Compacto

Estado: implementada

## Contexto y objetivo
El Dock Compacto de Akai ofrece acceso directo al visualizador de voz, al módulo de estado y al previsualizador lateral, pero carece de un espacio integrado en la propia interfaz flotante para consultar el estado operativo del asistente y acceder a ajustes o utilidades rápidas sin depender exclusivamente de la bandeja del sistema.

El objetivo de esta especificación es incorporar un **panel modular extensible de configuración y utilidades rápidas** acoplado directamente **encima del módulo visualizador** del Dock Compacto, activable mediante un botón discreto de engranaje (`⚙`). Este panel se integrará de forma coherente con la estética cristalina ahumada existente, mantendrá 100% intactos el icono y el menú de la bandeja del sistema, y establecerá la estructura modular donde se alojarán controles futuros (como Consola en vivo, Volumen de voz y Repetición del último audio).

## Usuarios
- **Usuario principal de escritorio Windows:** Interactúa diariamente con Akai mediante voz y el Dock Compacto flotante en un entorno multi-monitor, buscando visibilidad rápida del estado del asistente y accesos directos sin interrumpir su flujo de trabajo ni saturar la pantalla.

## Historias de usuario
- **HU-1.** Como usuario de Akai, quiero pulsar un botón de engranaje en la esquina superior izquierda del visualizador para desplegar un panel modular justo encima del visualizador sin que el Dock se mueva de su posición sobre el reloj de Windows.
- **HU-2.** Como usuario, quiero consultar dentro de ese panel el estado operativo actual y el perfil cognitivo activo de Akai para saber al instante si está en modo base o en razonamiento avanzado y en qué fase se encuentra.
- **HU-3.** Como usuario, quiero abrir rápidamente la carpeta de registros o la carpeta de configuración en el Explorador de Windows desde el panel para inspeccionar logs o ajustes sin buscar rutas manualmente.
- **HU-4.** Como usuario, quiero visualizar ranuras sutiles de "Próximamente" para los módulos de Consola en vivo, Volumen de voz y Repetición de audio para conocer la estructura modular que crecerá en ese mismo contenedor.
- **HU-5.** Como usuario, quiero que el panel permanezca abierto mientras Akai escucha, piensa o habla, pero se cierre automáticamente al minimizar al modo compacto reducido o pasar a modo de espera, y que pulsar `Escape` con el panel abierto lo cierre primero antes de ejecutar un cierre de emergencia.

## Definiciones
- **Dock Compacto:** Interfaz flotante principal anclada en la esquina inferior derecha sobre la barra de tareas, compuesta por la columna derecha (visualizador + tarjeta de estado) y, opcionalmente, el previsualizador lateral izquierdo.
- **Panel modular superior:** Contenedor desplegable de ancho idéntico al visualizador que aparece inmediatamente encima de este al activar el botón de engranaje (`⚙`), manteniendo el mismo estilo de vidrio ahumado y separación de grilla.
- **Modo Mini:** Estado reducido del visualizador (88×88 px) con tirador de arrastre y sin botones de ventana.
- **Bandeja del sistema:** Icono residente y menú contextual en el área de notificación de Windows (debe permanecer inalterado).

## Requisitos funcionales
- **RF-1 (Botón disparador en el visualizador):** EL SISTEMA debe mostrar un botón de engranaje (`⚙`) en la esquina superior izquierda del módulo visualizador del Dock Compacto, con las mismas proporciones visuales y tratamiento de interacción que los botones de minimizar (`—`) y reposo (`✕`) de la esquina superior derecha.
- **RF-2 (Ocultamiento en Modo Mini):** MIENTRAS Akai se encuentre en Modo Mini, EL SISTEMA debe ocultar el botón de engranaje (`⚙`) y mantener el panel modular cerrado.
- **RF-3 (Despliegue y repliegue por alternancia):** CUANDO el usuario pulse el botón de engranaje (`⚙`) en el Dock Compacto, EL SISTEMA debe alternar entre desplegar y replegar el panel modular superior inmediatamente encima del visualizador, reflejando visualmente el estado activo del botón mientras el panel esté abierto.
- **RF-4 (Expansión vertical hacia arriba sin desplazamiento):** CUANDO el panel modular superior se despliegue o se repliegue, EL SISTEMA debe expandir o contraer el área de la ventana exclusivamente hacia arriba, manteniendo la posición inferior del visualizador, del módulo de estado y del previsualizador lateral anclados en las mismas coordenadas exactas sobre la barra de tareas (0 píxeles de desplazamiento vertical del borde inferior).
- **RF-5 (Convivencia con el previsualizador lateral izquierdo):** MIENTRAS el previsualizador lateral izquierdo esté visible y el panel modular superior se despliegue, EL SISTEMA debe mantener el previsualizador lateral con su altura fija habitual alineado en la parte inferior y mostrar el panel modular únicamente sobre la columna del visualizador.
- **RF-6 (Indicador compacto de estado y perfil activo):** MIENTRAS el panel modular superior esté abierto, EL SISTEMA debe mostrar un indicador compacto y actualizado en tiempo real con el perfil cognitivo activo (modo base vs. razonamiento avanzado) y el estado operativo vigente del asistente (en espera, escuchando, procesando, hablando o modo contingencia).
- **RF-7 (Accesos rápidos a registros y configuración):** EL SISTEMA debe ofrecer dentro del panel modular dos botones compactos lado a lado en la misma fila: **"Logs"** (para abrir la carpeta de registros en el Explorador de Windows) y **"Config"** (para abrir en el Explorador de Windows la carpeta donde reside la configuración, seleccionando el archivo de configuración si existe). SI una carpeta objetivo no existe o falla la apertura, ENTONCES EL SISTEMA debe crear la carpeta faltante si procede o registrar el error silenciosamente sin emitir ventanas de error del sistema ni interrumpir al asistente.
- **RF-8 (Ranuras modulares "Próximamente"):** EL SISTEMA debe estructurar el interior del panel mediante ranuras modulares diferenciadas, mostrando exactamente 3 tarjetas sutiles no interactivas etiquetadas como "Próximamente" para los módulos planificados (**Consola en vivo**, **Volumen de voz** y **Repetir audio**), preparadas para ser reemplazadas en futuras especificaciones sin rediseñar el contenedor.
- **RF-9 (Persistencia durante interacción activa):** MIENTRAS el panel modular esté abierto y Akai transicione entre los estados de espera, escucha, procesamiento, habla o razonamiento avanzado, EL SISTEMA debe mantener el panel abierto, actualizar su indicador de estado/perfil en vivo y adaptar su apariencia si se activa el modo de máxima concentración cognitiva.
- **RF-10 (Cierre automático al cambiar de modo de ventana):** CUANDO el usuario minimice Akai a Modo Mini o pase Akai a modo de espera (por botón `✕`, comando de voz o reposo automático), EL SISTEMA debe cerrar automáticamente el panel modular y restaurar la altura estándar del Dock Compacto antes o al concluir la transición, de modo que al regresar posteriormente al Dock Compacto el panel inicie replegado.
- **RF-11 (Preservación íntegra de la bandeja del sistema):** EL SISTEMA debe conservar sin ningún cambio estético ni funcional el icono, los textos, las acciones y el tema oscuro del menú de la bandeja del sistema.
- **RF-12 (Cierre prioritario con tecla `Escape`):** CUANDO el usuario presione la tecla `Escape` mientras el panel modular superior esté abierto, EL SISTEMA debe cerrar primero el panel modular y restaurar la altura estándar del Dock Compacto sin finalizar la aplicación. MIENTRAS el panel modular esté cerrado, EL SISTEMA debe conservar el comportamiento de cierre de emergencia actual de la tecla `Escape`.

## Requisitos no funcionales
- **RNF-1 (Cero impacto en reposo — Zero-Bloatware):** MIENTRAS el panel modular esté replegado o Akai se encuentre en modo de espera, EL SISTEMA no debe ejecutar temporizadores activos, animaciones continuas ni consumo adicional medible de CPU (0% extra) o VRAM (0 MB extra).
- **RNF-2 (Responsividad de despliegue):** El despliegue y repliegue del panel modular debe completarse en ≤ 250 ms percibidos sin parpadeos ni saltos de maquetación.
- **RNF-3 (Respeto de límites de pantalla y escalado DPI):** Al expandirse hacia arriba, el panel modular debe respetar los límites superiores del área útil del monitor activo y escalar proporcionalmente ante diferentes factores DPI de Windows (100%, 125%, 150%).
- **RNF-4 (Coherencia estética nativa):** El panel debe construirse íntegramente con estética de cristal ahumado oscuro, grises platino, tipografía limpia y acento carmesí `#D60B0B`, sin librerías gráficas ni frameworks externos y manteniendo contraste legible en todo texto e icono.
- **RNF-5 (Tolerancia a fallos silenciosa):** Cualquier error al consultar el estado o abrir carpetas del sistema debe capturarse y registrarse en el archivo de log sin bloquear ni cerrar la interfaz.

## Casos límite
- **CL-1 (Pulsaciones rápidas consecutivas en `⚙`):** Si el usuario pulsa repetidamente el botón de engranaje en menos de 300 ms, el estado visual del panel y la geometría de la ventana deben quedar siempre sincronizados (sin ventana alta con panel oculto ni panel recortado en ventana baja).
- **CL-2 (Llegada de previsualizador lateral con el panel abierto):** Si el panel modular ya está abierto cuando Akai recibe una respuesta que despliega el previsualizador lateral izquierdo (o viceversa: se cierra la ventana grande y vuelve el previsualizador lateral), el Dock debe conservar el ancho combinado y la altura expandida hacia arriba sin recortar ningún módulo.
- **CL-3 (Expansión a Ventana Grande con panel abierto):** Si el usuario expande el previsualizador a Ventana Grande mientras el panel modular está abierto, el Dock debe pasar a solo columna derecha manteniendo el panel modular visible e íntegro encima del visualizador.
- **CL-4 (Resolución o área útil vertical reducida):** Si el monitor activo tuviera poca altura disponible, la expansión hacia arriba debe acotarse contra el borde superior del área útil sin sacar el panel fuera de la pantalla.
- **CL-5 (Clic en tarjeta "Próximamente"):** Pulsar sobre cualquier tarjeta marcada como "Próximamente" no debe producir errores, cierres accidentales del panel ni invocaciones inesperadas.

## Fuera de alcance
- Implementación funcional de la Consola en Vivo en ventana grande (corresponde a Spec 022).
- Implementación funcional del slider de volumen de voz (corresponde a Spec 023).
- Implementación funcional de la repetición del último audio (corresponde a Spec 024).
- Modificación de opciones, diseño o comportamiento de la bandeja del sistema.
- Botones de Reiniciar Akai o Salir de Akai dentro del panel modular (se mantienen en la bandeja del sistema).
- Persistencia del estado abierto/cerrado del panel entre reinicios de sesión.

## Criterios de finalización
- Todas las pruebas de verificación base y de la lista de comprobación de la spec pasan al 100% en la aplicación real.
- El panel modular se despliega y repliega hacia arriba con 0 px de desplazamiento del borde inferior del visualizador tanto con previsualizador izquierdo oculto como visible.
- El indicador de estado/perfil refleja en vivo cambios de estado y modo de razonamiento (base vs. avanzado).
- Los botones `Logs` y `Config` abren sus ubicaciones respectivas en el Explorador de Windows sin bloquear la interfaz.
- Las 3 tarjetas sutiles de "Próximamente" se muestran limpiamente y sin errores al interactuar.
- El panel se cierra automáticamente al pasar a Modo Mini o Standby, `Escape` cierra primero el panel cuando está abierto, y la bandeja del sistema permanece 100% intacta.

## Dudas abiertas
Ninguna (todas las aclaraciones fueron aprobadas en el Grill-Me Secundario).
