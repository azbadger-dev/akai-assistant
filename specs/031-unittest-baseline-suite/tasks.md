# Tasks — Spec 031 (`unittest` Baseline Suite)

- [x] **T1 — Extraer `is_standby_command()` a módulo puro `src/backend/intent_filters.py`**
  - Crear `src/backend/intent_filters.py` con `is_standby_command(texto: str) -> bool` preservando exactamente la lógica, regex, `fillers`, `exact_standby_phrases` y guards actuales de `src/backend/core.py` (`L2981–L3048`).
  - Actualizar `src/backend/core.py` para importar/re-exportar `from intent_filters import is_standby_command` en el bloque de imports (`L60–L90`) y eliminar la definición duplicada (`L2981–L3048`), verificando que `L3270` (`if is_standby_command(texto):`) siga intacto.

- [x] **T2 — Crear `tests/test_intent_and_tts.py`**
  - Probar `intent_filters.is_standby_command`: vacíos/`None`, comandos exactos (`"descansa"`, `"modo de espera"`, `"ciérrate"`, `"salir"`), muletillas (`"por favor descansa"`, `"no no ya cierrate porfa"`), prefijo/sufijo `"akai"` (`"akai descansa"`, `"duermete akai"`), y rechazo de falsos positivos (`> 7` palabras y frases casuales con `"salir"`, `"cerrar"`, `"dormir"`, `"cancelar"`).
  - Probar `instant_ack.detect_speech_language`: vacíos (`es-ES`), frases en español con/sin tildes (`es-ES`), Spanglish técnico (`"hice un pull request en el repo"` -> `es-ES`), inglés puro corto >= 2 palabras (`"good morning"`, `"already saved in memory"` -> `en-US`) e inglés predominante >= 3 palabras (`en-US`).

- [x] **T3 — Crear `tests/test_fast_path_router.py`**
  - Probar funciones puras de `src/backend/fast_path_router.py`: `normalize_text`, `number_to_spanish_words` (`0`, `1`, apócope `un`, `15`, `21`, `35`, `100`, `205`, `1999`, negativos), `build_rgb_packet` y `build_warm_white_packet` (longitud, cabecera `0x31`, flags `0xF0`/`0x0F`, checksum byte final `& 0xFF`), `is_scheduling_query` y `has_foreign_location_or_target`.
  - Probar `FastPathRouter` con `repo_root` temporal y mocks (`unittest.mock.patch` sobre `send_raw_magic_home_packet`, `StartMenuAppIndexer.launch_app`, `fetch_local_weather`): exclusión de `"silencio"`, confirmación de apagado (`prompt_shutdown`), negativa `"no apagues la pc"`, hora/fecha local vs consulta foránea/agendamiento (`None`), resolución por homófonos de app mockeada, detección de comandos truncados (`clarify_open_app`, `clarify_lighting_scene`, `clarify_lighting_power`) y flujo `resolve_clarification` / cancelación (`is_clarification_cancellation`).

- [x] **T4 — Crear `tests/test_bootstrap.py`**
  - En `tempfile.TemporaryDirectory` aislado (copiando o simulando `blueprints/` desde `_REPO_ROOT` hacia `tmp_dir`), probar `run_bootstrap(repo_root=tmp_dir)`:
    - Primer arranque (`is_first_run=True`, `onboarding_completed=False`, creación de archivos esperados desde `BLUEPRINT_MANIFEST`).
    - Segundo arranque con valores modificados por el usuario (migración no destructiva: nuevas claves inyectadas desde blueprint sin sobrescribir preferencias existentes; `is_first_run=False`).
    - Recuperación ante JSON corrupto en disco (renombrado `.corrupt.bak` y regeneración limpia en `recovered_files`).
    - `load_config`, `update_config_atomic` (merge profundo preservando otras claves) y `mark_onboarding_completed(repo_root=tmp_dir)`.

- [x] **T5 — Crear `tests/test_quota_monitor.py`**
  - Probar funciones puras de `src/backend/quota_monitor.py`: `is_quota_exhausted_text` (`429`, `RESOURCE_EXHAUSTED`, `Individual quota reached`, `Resets in 2h15m`, `allow_bare_429=False`), `evaluate_bucket_severity` (fronteras exactas `15%/30%` en `gemini-5h` y `10%/20%` en `gemini-weekly`), `format_reset_datetime_es` con `now_local` fijo (hoy, mañana, otro día futuro, `remaining_pct >= 99.9` -> `"Sin consumo activo"`, año `<= 1970` / inválido) y `parse_resets_in_duration` (`5h` vs `weekly` umbral `19800s`).
  - Probar `QuotaMonitor`: `_parse_usage_json` (JSON válido con `Gemini Models`, JSON vacío/inválido, grupo faltante), ciclo `activate_cooldown` -> `get_active_cooldown` -> `clear_cooldown_if_recovered`, y `build_quota_exhausted_payload` (estructura de 4 campos + `quota_exceeded=True`).

- [x] **T6 — Integrar `--check-unit` y ejecución en `--all` dentro de `tools/qa_baseline.py`**
  - Añadir `check_unit(timeout_s: float = 15.0)` ejecutando subproceso `sys.executable -B` con `PYTHONDONTWRITEBYTECODE=1` y descubrimiento estándar `unittest` sobre `tests/test_*.py`.
  - Añadir `--check-unit` a `argparse` e incluirlo en `run_all` (`--all` o default).
  - Validar `tests_run > 0`, timeouts/errores limpios, `slow_warning` no bloqueante > `1000 ms`, impresión legible en consola y esquema `--json`.
  - Ejecutar compilación sin residuos y verificar que `tray_manager.py` y `requirements.txt` siguen intactos (`git diff`).
