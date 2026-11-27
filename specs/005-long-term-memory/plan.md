# Plan Técnico: Long-Term Memory (LTM) & Identity Pronouns

## 1. Módulo `ltm_manager.py` (Nuevo)
Crear un archivo en `src/backend/ltm_manager.py` dedicado a gestionar la persistencia y manipulación del archivo `long_term_memory.json`. Utilizará exclusivamente la librería estándar `json` y `os`.

**Estructura del JSON:**
```json
{
  "next_id": 1,
  "contexto_general": [],
  "reglas": [],
  "contexto_usuario": []
}
```
Cada elemento en las listas será un objeto: `{"id": int, "title": string, "content": string}`.

**Funciones Principales:**
- `__init__(self, filepath='long_term_memory.json')`: Carga el archivo o inicializa la estructura por defecto y guarda, manejando fallos de I/O de forma silenciosa.
- `add_memory(self, category: str, title: str, content: str) -> str`: Asigna un `next_id`, lo guarda en la categoría correspondiente y retorna un mensaje de éxito.
- `delete_memory(self, memory_id: int) -> str`: Busca iterativamente en las tres categorías, elimina por ID y guarda.
- `edit_memory(self, memory_id: int, new_content: str) -> str`: Busca por ID, actualiza el contenido y guarda.
- `get_formatted_context(self) -> str`: Devuelve un string comprimido (Markdown ligero o texto plano estructurado) con todos los recuerdos para ser inyectado en el System Prompt.
- `get_display_context(self) -> str`: Devuelve un string en formato Markdown preparado para inyectarse directamente en el Módulo Izquierdo de la UI (con títulos H3 por categoría, y listas detallando ID y Título/Contenido).

## 2. Inyección Dinámica del System Prompt (Core & LLM Client)
El contexto a largo plazo no debe engordar la memoria conversacional permanente.
- **En `src/backend/core.py`:**
  - Instanciar `ltm = LtmManager()`.
  - Modificar el System Prompt base para cumplir **RF1** (Pronombres femeninos para Akai, masculinos para el usuario):
    *"Eres Akai, una asistente inteligente del sistema operativo. Usa siempre pronombres femeninos para referirte a ti misma ('yo soy tu asistente lista') y pronombres masculinos para referirte al usuario..."*
  - **Inyección dinámica:** En `generate_chat_response` (dentro de `llm_client.py`), permitir inyectar un string extra con la memoria actual obtenida de `ltm.get_formatted_context()` como parte del `SystemPrompt` justo antes de enviar a Groq, asegurando que el LLM siempre tenga el contexto LTM actualizado (RF3).

## 3. Actualización de `parse_command` en `llm_client.py`
Se agregarán nuevas reglas de inferencia y llaves en el JSON de salida para manejar los comandos explícitos de LTM (RF4, RF5, RF6):
- **Nuevas Acciones:** `"ltm_add"`, `"ltm_delete"`, `"ltm_edit"`, `"ltm_list"`.
- **Nuevos campos en el JSON del LLM:**
  - `ltm_category`: "contexto_general" | "reglas" | "contexto_usuario"
  - `ltm_title`: Título resumido para el recuerdo
  - `ltm_content`: Contenido completo a recordar o modificar
  - `ltm_id`: ID numérico del recuerdo a borrar/editar (o -1)

## 4. Manejo de Comandos en `core.py`
Dentro de la función `execute_action()`:
- `elif action == "ltm_add":` Extraer categoría, título y contenido. Llamar a `ltm.add_memory(...)`. Retornar el resultado en `result_text`.
- `elif action == "ltm_delete":` Extraer `ltm_id` (o inferirlo). Llamar a `ltm.delete_memory(...)`. Retornar en `result_text`.
- `elif action == "ltm_edit":` Extraer `ltm_id` y `ltm_content`. Llamar a `ltm.edit_memory(...)`. Retornar en `result_text`.
- `elif action == "ltm_list":` Obtener `ltm.get_display_context()`, asignarlo a `result_text` o pasarlo directamente como string al contexto para que el LLM decida renderizarlo en `modulo_izquierdo`.

El LLM generará la respuesta visual (`modulo_izquierdo`) y auditiva (`voz`) basada en la confirmación de la operación o listado de la memoria en la sección de Resultados del Sistema.

## 5. Criterios de Zero-Bloatware y Tolerancia a Fallos
- Sin librerías nuevas en `requirements.txt`.
- Uso de `try/except` en `ltm_manager.py` al hacer operaciones I/O en disco, asegurando que un fallo de permisos o de disco nunca colapse la aplicación, en cuyo caso Akai dirá verbalmente que hubo un error y continuará operando.
