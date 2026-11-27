# Spec: 006-bug-fixes

## Motivación y Contexto
Actualmente, el sistema Akai OS Assistant presenta comportamientos anómalos o subóptimos en cuatro áreas clave de su interacción y procesamiento. Se ha detectado una desincronización entre la UI y el motor de audio, problemas de alucinación del LLM con rutas raíz, un parseo incorrecto de índices numéricos en comandos verbales, y una visualización en texto plano de las listas que dificulta la selección rápida. La resolución de estos problemas mejorará drásticamente la fluidez de uso y la fiabilidad del asistente.

## Requerimientos Funcionales (RF)
- **RF1: Sincronización de Estado UI-Motor de Audio:** La interfaz de usuario (el orbe rojo) debe reflejar con precisión el estado del motor de audio, retornando a un estado inactivo o de "escucha de wake word" una vez que una tarea como "Listando..." ha finalizado.
- **RF2: Corrección de Procesamiento de Rutas Raíz:** El LLM debe procesar y devolver correctamente los resultados obtenidos por el sistema operativo al consultar rutas raíz (ej. `D:\`), eliminando las alucinaciones de falta de acceso.
- **RF3: Parseo de Comandos por Índice:** El sistema `parse_command` debe identificar y extraer correctamente referencias ordinales o numéricas ("tercera carpeta", "archivo 10") y asignarlas a la acción correcta (`open`, `listar`, etc.) con su respectivo `target_index`, evitando caer en la categoría genérica `chat`.
- **RF4: Visualización en Tarjetas (Cards):** Los elementos listados en el panel izquierdo (archivos, directorios, memoria) deben renderizarse como tarjetas visuales (cards) individuales, no como texto Markdown plano.
- **RF5: Indicador de Índice en Tarjetas:** Cada tarjeta renderizada en el panel izquierdo debe mostrar de forma clara y destacada en una esquina su número de índice correspondiente, para permitir al usuario referenciarlo fácilmente de forma oral ("abre el 2").

## Requerimientos No Funcionales (RNF)
- **RNF1: Tecnología Frontend:** El rediseño de las tarjetas (RF4 y RF5) debe realizarse estrictamente usando HTML semántico y CSS nativo inyectado o enviado a través de la comunicación Python-PyWebView, sin añadir frameworks de JS ni librerías CSS externas.
- **RNF2: Rendimiento:** La renderización de las listas de tarjetas no debe afectar el rendimiento de la UI (bloquear el hilo de PyWebView).
- **RNF3: Tolerancia a Fallos:** Los ajustes al LLM para rutas y parseo no deben generar caídas de la aplicación en caso de respuestas inesperadas. En caso de fallo en el parseo, debe reintentar o abortar silenciosamente volviendo a reposo, sin mostrar errores de sistema.

## Casos de Uso (Flujo de interacción)

### Caso 1: Sincronización de Estado
1. El usuario dice "Oye Akai, lista los archivos en documentos".
2. Akai procesa y la UI muestra "Listando...".
3. Al terminar y presentar la lista, el motor de audio vuelve a esperar la wake word.
4. *Resultado esperado:* La UI detecta el fin de tarea y el orbe vuelve inmediatamente a su estado de reposo (escucha en segundo plano), sin quedarse congelado en "Listando...".

### Caso 2: Petición de Rutas Raíz
1. El usuario dice "Oye Akai, ¿qué hay en la unidad D?".
2. El sistema obtiene el listado del directorio `D:\`.
3. El LLM formatea la respuesta.
4. *Resultado esperado:* Akai muestra y verbaliza correctamente el contenido de la unidad, en lugar de responder "No puedo acceder a la ruta".

### Caso 3: Interacción por Índice y Tarjetas Visuales
1. El usuario pide listar un directorio.
2. Akai muestra el resultado en el panel izquierdo. *Resultado esperado:* La lista se ve como una cuadrícula/lista de tarjetas individuales bien definidas mediante HTML/CSS, y cada tarjeta tiene un número (1, 2, 3...) claramente visible en la esquina.
3. El usuario dice "Oye Akai, abre el 3" o "Abre la tercera carpeta".
4. *Resultado esperado:* El prompt `parse_command` identifica que es una acción `open` o `listar` con un `target_index` de 3, y procede a interactuar con esa tarjeta de manera precisa, en vez de responder una frase conversacional.

## Arquitectura de Software
- **Frontend / Visual:** Archivos de inyección UI (CSS/HTML) en los módulos correspondientes para el formato de tarjetas.
- **Backend / Core:** Ajustes de lógica de estados post-ejecución en el motor principal.
- **LLM Prompts:** Actualización de los system prompts relacionados con `parse_command` y el agente de chat para admitir los `target_index` y las peticiones a unidades de disco.

## Casos Límite
- Si la ruta raíz solicitada está vacía o es inaccesible por permisos del OS, Akai debe responder cordialmente que la unidad está vacía o requiere elevación, sin generar crash de aplicación.
- Si el usuario dice "Abre el 100" y solo hay 5 tarjetas, el sistema debe indicar que el índice está fuera de rango de forma natural y volver al estado de reposo de forma segura.
