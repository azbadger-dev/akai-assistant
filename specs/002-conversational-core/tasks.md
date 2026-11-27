# Tareas: Núcleo Conversacional (002-conversational-core)

- [x] **T1:** Crear `src/backend/memory_manager.py`. Implementar `MemoryManager` con `add_message`, `get_context` y la lógica reactiva de `prune_memory` (borrado en bloques pares guardando siempre el System Prompt).
- [x] **T2:** Crear `src/backend/system_ops.py`. Implementar función `get_metadata` (tamaño, fecha, extensión).
- [x] **T3:** En `system_ops.py`, implementar función `list_directory` con captura de excepciones por permisos o rutas no encontradas.
- [x] **T4:** En `system_ops.py`, integrar e implementar `delete_to_trash` importando la librería `send2trash`.
- [x] **T5:** Implementar `search_start_menu` (puede vivir en `system_ops.py` o como nuevo método en `SearchEngine`) usando rutas de menú de inicio y `es.exe`.
- [x] **T6:** Modificar `src/backend/llm_client.py`: Actualizar `parse_command` para detectar y extraer parámetros de las nuevas intenciones (chat, metadata, eliminar, listar, start_menu).
- [x] **T7:** Modificar `src/backend/llm_client.py`: Añadir el método `generate_chat_response` que tome el historial y procese la respuesta con la personalidad de Akai.
- [x] **T8:** Modificar `src/backend/core.py`: Integrar `MemoryManager`. Ajustar `on_command_detected` para rutear acciones al módulo correspondiente (`system_ops` o `llm`).
- [x] **T9:** Modificar `src/backend/core.py`: Implementar la "inyección de resultados", asegurando que tras ejecutar una acción del sistema, la salida pase a `Sistema/Resultados` en memoria, y se genere la respuesta final al usuario.
- [x] **T10:** Actualizar `requirements.txt` o agregar `send2trash` a las dependencias del proyecto.
