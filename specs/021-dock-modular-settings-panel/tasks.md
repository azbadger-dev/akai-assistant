# Tareas — Spec 021: Panel de Configuración Modular en el Dock Compacto

**Plan Técnico:** [plan.md](plan.md)  
**Especificación:** [spec.md](spec.md)

- [x] **T1. Geometría vertical hacia arriba con clamping `rcWork` y bloqueo de concurrencia en `src/backend/core.py`.** RF-4, RF-5, RNF-3, CL-1, CL-2, CL-3, CL-4
  - Hecho cuando: `get_dock_physical_geometry(..., settings_open=...)` calcula la altura extendida (`339 + 208` lógicos escalados) manteniendo invariante `y_phys + h_phys == bottom - margin_phys` con límite contra `rcWork.top`, y `set_dock_geometry_mode()` serializa redimensionamientos con `_dock_geometry_lock` preservando `settings_open` ante cambios de `has_left_module`.

- [x] **T2. Exposición IPC en `AkaiApi` y estado operativo/perfil en `src/backend/core.py`.** RF-3, RF-6, RF-7, RF-9, RNF-5
  - Hecho cuando: `AkaiApi` expone `toggle_settings_panel()`, `set_settings_panel_open(open_state)`, `get_settings_panel_state()`, `open_logs_folder()` y `open_config_folder()` (con `CREATE_NO_WINDOW = 0x08000000`, creación defensiva de `logs/` y tolerancia silenciosa ante errores), y `current_engine_status` refleja las transiciones del asistente.

- [x] **T3. Cierre automático del panel modular en Modo Mini, Standby y despertar en `src/backend/core.py`.** RF-2, RF-10, RNF-1
  - Hecho cuando: `minimize_to_mini()`, `request_standby()`, `standby_completed()`, el standby verbal de `on_command_detected()`, el standby al declinar razonamiento y el despertar desde standby en `on_wake_word_detected()` restablecen `is_settings_open = False` y sincronizan el frontend sin dejar la ventana expandida.

- [x] **T4. Maquetado y diseño *Smoked-Glass* de `#btn-settings-dock` (`⚙`) y `#settings-module` en `src/frontend/index.html` y `src/frontend/styles.css`.** RF-1, RF-2, RF-5, RF-8, RF-9, RNF-2, RNF-4
  - Hecho cuando: `#btn-settings-dock` aparece en la esquina superior izquierda de `#visualizer-module` (oculto en `mini-mode`), `html, body` anclan el Dock al borde inferior (`align-items: flex-end`), y `#settings-module.smoked-glass` (`210×196 px`) renderiza limpiamente sobre `#visualizer-module` el bloque de estado/perfil, la fila dual `Logs`/`Config`, las 3 ranuras `Próximamente` (`Consola en vivo`, `Volumen de voz`, `Repetir audio`) y el estilo `.dock-deep-focus` sin librerías externas.

- [x] **T5. Lógica de interacción, sincronización por eventos y prioridad de `Escape` en `src/frontend/app.js`.** RF-3, RF-6, RF-7, RF-9, RF-10, RF-12, RNF-1, RNF-2, CL-1, CL-5
  - Hecho cuando: pulsar `⚙` alterna el panel en orden anti-parpadeo (redimensionamiento Win32 antes de mostrar), el indicador de estado/perfil se actualiza en vivo sin `setInterval`, `Logs` y `Config` invocan `pywebview.api`, `collapseToTaskbar`/`enterMiniMode` cierran el panel y `Escape` cierra primero el panel cuando está abierto (manteniendo `close_all()` si está cerrado).

- [x] **T6. Verificación de línea base y prueba en vivo en PyWebView.** RF-11, RNF-1..RNF-5
  - Hecho cuando: `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs` pasa con veredicto `PASS` (incluyendo `tray_manager.py` y `requirements.txt` intactos) y la prueba manual en ventana PyWebView confirma despliegue hacia arriba sin desplazamiento inferior, botones `Logs`/`Config`, estado vivo y cierre en Modo Mini/Standby.
