# Spec: Núcleo Conversacional y Gestión de Archivos Avanzada (002-conversational-core)

## 1. Motivación y Contexto
El objetivo principal de esta funcionalidad es dotar a Akai de una capacidad conversacional fluida y persistente, evolucionando de un simple ejecutor de comandos a un asistente inteligente con personalidad propia y memoria a corto/medio plazo. Además, se busca expandir sustancialmente sus capacidades de gestión de sistema operativo (listar, escanear, extraer metadatos y eliminar archivos) integrándolas de manera natural en la conversación mediante un sistema de palabras clave (keywords) que active el modo "ejecución" sin perder el contexto conversacional.

## 2. Requerimientos Funcionales (RF)

### 2.1. Motor Conversacional y Personalidad
*   **RF-1.1:** Akai operará por defecto en un modo LLM conversacional.
*   **RF-1.2:** Se inyectará un *System Prompt* definido para establecer una personalidad específica en todas las interacciones.
*   **RF-1.3:** Akai debe ser capaz de procesar el input del usuario de manera natural y generar respuestas de texto coherentes al contexto.

### 2.2. Memoria y Contexto (Chat History)
*   **RF-2.1:** Implementar un registro de conversaciones en un archivo local ligero (ej. `chat_history.json` o texto plano) que sirva como ventana de contexto.
*   **RF-2.2:** El registro debe identificar claramente el rol del emisor: "Usuario", "Akai" o "Sistema/Resultados" (para inyectar resultados de comandos ejecutados en el contexto).
*   **RF-2.3:** Implementar un mecanismo de poda (pruning) automática. Si el archivo de memoria supera un límite de tamaño preestablecido (para evitar latencia en las respuestas del LLM), se deben eliminar los registros más antiguos.
*   **RF-2.4:** La eliminación de registros antiguos debe hacerse por "bloques de mensaje completos" (evitar truncar texto a la mitad para mantener la coherencia del contexto).

### 2.3. Capacidades Extendidas del Sistema
*   **RF-3.1 (Listado y Escaneo):** Capacidad para listar carpetas y archivos dentro de una ruta o directorio especificado por el usuario.
*   **RF-3.2 (Extracción de Metadatos):** Capacidad para extraer y mostrar detalles específicos de un archivo (tamaño, fecha de creación, extensión) o filtrar archivos según condiciones de metadatos (ej. "creados en agosto de 2026").
*   **RF-3.3 (Eliminación Segura):** Capacidad para eliminar archivos enviándolos a la papelera de reciclaje (ej. utilizando `send2trash`), evitando eliminaciones permanentes directas.
*   **RF-3.4 (Apertura desde Start Menu):** Capacidad para buscar y ejecutar programas instalados buscando específicamente en el menú de inicio (Start Menu) de Windows.

### 2.4. Sistema de Transición de Modos (Keywords)
*   **RF-4.1:** Se definirán palabras clave específicas (ej. "buscar", "abrir", "escanear", "metadata", "eliminar", "listar").
*   **RF-4.2:** Cuando Akai detecte una de estas palabras clave en el prompt del usuario, transicionará automáticamente del "modo conversacional" al "modo ejecución".
*   **RF-4.3:** Al terminar la ejecución de la función solicitada, el resultado (y cualquier dato extraído) se integrará al historial de conversación (ver RF-2.2) y Akai formulará una respuesta retornando a su estado conversacional normal.

## 3. Requerimientos No Funcionales (RNF)
*   **RNF-1 (Zero-Bloatware):** El script de monitoreo y poda de memoria no debe correr como un proceso persistente en segundo plano que consuma CPU. La validación de tamaño debe ocurrir de forma reactiva al momento de leer o escribir en el historial de chat.
*   **RNF-2 (Rendimiento):** El archivo de memoria debe usar formato JSON o texto plano, evitando el uso de bases de datos relacionales (como SQLite) para no agregar dependencias ni latencia innecesaria.
*   **RNF-3 (Seguridad):** La eliminación de archivos *siempre* se dirigirá a la papelera de reciclaje del sistema operativo. Bajo ninguna circunstancia el script realizará un borrado permanente de los datos del usuario.
*   **RNF-4 (Tolerancia a fallos silenciosa):** Si alguna función del sistema falla (ej. ruta no encontrada al escanear, o error de permisos al borrar), el error se capturará internamente sin bloquear la interfaz visual de PyWebView. El log de fallo se reportará de vuelta al LLM para que Akai informe del problema al usuario de manera hablada y natural.

## 4. Casos de Uso (Flujo de interacción)

*   **Caso de Uso 1: Conversación Normal**
    1. Usuario dice: "Oye Akai, ¿qué opinas sobre el desarrollo de software?"
    2. Akai lee el historial, opera en su rol (modo conversacional) y genera una respuesta.
    3. El sistema guarda la consulta y la respuesta en el archivo de memoria.
*   **Caso de Uso 2: Poda Automática de Memoria**
    1. El usuario realiza una nueva petición.
    2. El sistema valida el historial y detecta que supera el tamaño máximo permitido.
    3. Se eliminan los mensajes más antiguos (manteniendo el bloque completo de usuario-respuesta) para no saturar los límites de la ventana de contexto.
    4. Se procede con el envío del nuevo contexto más ligero al LLM.
*   **Caso de Uso 3: Transición a Modo Ejecución (Metadatos)**
    1. Usuario dice: "Oye Akai, dime la metadata del archivo informe2026.pdf"
    2. Akai detecta la keyword ("metadata") y pasa al modo ejecución.
    3. Ejecuta la función del sistema operativo correspondiente: busca el archivo, extrae fecha de creación, tamaño, etc.
    4. Guarda los resultados de la operación como un bloque de "Sistema/Resultados" en el contexto.
    5. Akai vuelve a modo conversacional y responde al usuario formulando el texto basándose en la información recién obtenida ("El archivo pesa 1.5MB y fue creado el...").
*   **Caso de Uso 4: Eliminación de Archivo**
    1. Usuario dice: "Oye Akai, elimina el archivo notas_viejas.txt"
    2. Akai detecta la keyword ("elimina") y pasa a ejecución.
    3. Akai utiliza `send2trash` para mandar el archivo a la papelera.
    4. Retorna el estado de éxito al contexto y responde al usuario confirmando la eliminación segura.
