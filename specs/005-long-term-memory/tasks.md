# Tareas: Long-Term Memory (LTM) & Identity Pronouns

- [x] T1: Crear el archivo `src/backend/ltm_manager.py` e implementar la clase `LtmManager` con manejo robusto y seguro de `long_term_memory.json` (operaciones: crear, añadir, editar, borrar, listar).
- [x] T2: Modificar `src/backend/core.py` para instanciar `LtmManager` y actualizar el `system_prompt` base instruyendo explícitamente el uso de pronombres femeninos para Akai y masculinos para el usuario.
- [x] T3: Modificar `src/backend/llm_client.py` en `generate_chat_response` para aceptar un nuevo parámetro `ltm_context_str` y anexarlo al mensaje del System Prompt antes de hacer la petición a Groq, asegurando que el contexto esté siempre actualizado.
- [x] T4: Actualizar `parse_command` en `src/backend/llm_client.py` para incluir reglas de detección de comandos de memoria (`ltm_add`, `ltm_delete`, `ltm_edit`, `ltm_list`) y extraer los nuevos campos del JSON (`ltm_category`, `ltm_title`, `ltm_content`, `ltm_id`).
- [x] T5: Modificar `execute_action()` en `src/backend/core.py` para manejar las nuevas acciones LTM (`ltm_add`, `ltm_delete`, `ltm_edit`, `ltm_list`), llamando a las funciones de `LtmManager` y reinyectando la confirmación de estado o la lista de recuerdos en el historial conversacional (`Sistema/Resultados`).
- [x] T6: Probar manualmente (ejecutando `core.py` y usando comandos de voz o el prompt interno) el flujo de "Añadir recuerdo", "Listar memoria", y "Borrar recuerdo por ID", garantizando que la memoria persiste en `long_term_memory.json` y se muestra en la UI sin crasheos.
