# Plan Arquitectónico: Núcleo Conversacional y Gestión Avanzada (002)

## 1. Visión General
Esta funcionalidad requiere evolucionar a Akai de un sistema de comandos de 1 solo ciclo a un sistema con estado (memoria a corto/medio plazo) y personalidad definida. Se empleará un esquema de "Enrutamiento Híbrido" apoyado por el LLM para discernir entre conversación natural y ejecución de comandos al sistema operativo.

## 2. Componentes y Módulos

### 2.1. `src/backend/memory_manager.py` (Nuevo)
Encargado de persistir el historial de la conversación.
*   **Archivo:** `chat_history.json` en texto plano estructurado.
*   **Métodos principales:**
    *   `add_message(role, content)`: Añade mensajes. Los roles permitidos son `"Usuario"`, `"Akai"`, `"Sistema/Resultados"` y `"SystemPrompt"`.
    *   `get_context()`: Retorna el arreglo de mensajes actual.
    *   `prune_memory(max_messages=20)`: Poda automática reactiva (RNF-1). Si se supera el límite de mensajes o tamaño, elimina los mensajes más antiguos (excepto el SystemPrompt) de a dos en dos para no dejar preguntas sin respuesta (bloques completos).

### 2.2. `src/backend/system_ops.py` (Nuevo)
Capa de abstracción para no engrosar `core.py` con operaciones del SO (Zero-Bloatware).
*   **Librerías:** `os`, `pathlib`, `datetime`, `send2trash`.
*   **Funciones:**
    *   `list_directory(path)`: Escanea y retorna archivos/carpetas.
    *   `get_metadata(filepath)`: Extrae fecha de creación, modificación, extensión y tamaño (KB/MB).
    *   `delete_to_trash(filepath)`: Utiliza `send2trash` para una eliminación segura (RNF-3). Captura excepciones de permisos.
    *   `search_start_menu(query, search_engine)`: Utiliza la instancia de `SearchEngine` (Everything) filtrando en directorios de Start Menu de Windows.

### 2.3. `src/backend/llm_client.py` (Modificaciones)
*   **Refactor de `parse_command`:** El prompt deberá detectar nuevas *keywords* (buscar, abrir, escanear, metadata, eliminar, listar) y extraer parámetros clave (ej. ruta objetivo). Si no detecta intención de comando, clasificará la acción como `"chat"`.
*   **Nueva función `generate_chat_response(history)`:** Recibirá el `get_context()` formateado y responderá de acuerdo al System Prompt de Akai (personalidad).

### 2.4. `src/backend/core.py` (Modo Ejecución y Conversacional)
*   Se instanciará `MemoryManager`.
*   La lógica asíncrona de `on_command_detected` se transformará en un orquestador:
    1. Llama a `parse_command`.
    2. Si es `"chat"`, añade el input del usuario a la memoria y llama a `generate_chat_response`.
    3. Si es un modo de ejecución (ej. `"metadata"`):
        * Ejecuta `system_ops.get_metadata()`.
        * El resultado (o el error silencioso, RNF-4) se guarda en la memoria bajo el rol `"Sistema/Resultados"`.
        * Acto seguido, se llama a `generate_chat_response` para que Akai lea la metadata al usuario de forma conversacional.
    4. Envía el resultado final en texto a la interfaz (PyWebView).

## 3. Manejo de Errores Silencioso (RNF-4)
Todas las operaciones en `system_ops` y la poda de `MemoryManager` deben ir envueltas en bloques `try/except`. Cualquier `Exception` no bloqueará el hilo; retornará un string de error como "Error de sistema: Archivo no encontrado", el cual será alimentado al LLM para que lo notifique con naturalidad al usuario.
