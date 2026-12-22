---
name: akai-fastpath-manager
description: Registro determinista y seguro de aplicaciones personalizadas, rutinas declarativas multi-paso (0 tokens) y conmutación de módulos en `fast_path_config.json` con pre-síntesis MP3 automática.
---

# Skill: akai-fastpath-manager

Utiliza esta skill oficial siempre que el usuario te pida **registrar una aplicación nueva en Fast-Path**, **crear/eliminar una rutina multi-paso de 0 tokens**, o **activar/desactivar dominios del Fast-Path** (`apps`, `datetime`, `weather`, `telemetry`, `lighting`, `display`, `routines`) por voz.

## Reglas de Seguridad Innegociables
1. **Nunca escribas ni modifiques código Python** para añadir aplicaciones o rutinas. Toda mutación se realiza exclusivamente vía `manage_fastpath.py` sobre `fast_path_config.json`.
2. **Lista blanca cerrada de pasos en rutinas:** únicamente `app`, `file`, `url` (`http://` o `https://`), `scene` (escena de `lighting_scenes.json`), `wait` (`100` a `3000` ms) y `display` (`set`, `adjust`, `power-off`). Máximo **8 pasos** por rutina.
3. **Disparadores específicos:** todo `trigger` o `alias` debe tener **mínimo 4 caracteres** y no ser una palabra genérica (`"abre"`, `"trabajo"`, `"ver"`, `"modo"`, `"akai"`, artículos, etc.).
4. **Anti-colisión por defecto:** si `manage_fastpath.py` reporta `code: "collision"`, informa al usuario del conflicto antes de reintentar con `--force` solo si el usuario confirma reemplazarlo.

## Comandos Oficiales (`src/akai_brain/`)

### 1. Registrar aplicación personalizada (`add_app`)
Auto-descubre el ejecutable o AppID UWP automáticamente si omites `--target`:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action add_app --name "Notion" --aliases "notion,mis apuntes" --voice "Listo, abriendo Notion para ti."
```

### 2. Crear rutina multi-paso (`add_routine`)
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action add_routine --id "modo_estudio" --name "Modo Estudio" --triggers "modo estudio,hora de estudiar" --steps '[{"type":"app","target":"Code"},{"type":"url","target":"https://docs.python.org"},{"type":"scene","target":"modo_calido"}]' --voice "Listo, preparando tu entorno de estudio."
```

**Pasos de pantalla (`type: "display"`) soportados:**
- `set` (brillo absoluto `0..100`, `monitor` opcional `"all"` o `"1".."N"`): `{"type":"display","action":"set","value":30,"monitor":"all"}`
- `adjust` (delta `-100..100` distinto de `0`): `{"type":"display","action":"adjust","delta":-20,"monitor":"1"}`
- `power-off` (apagar pantallas con `delay` opcional `0.0..10.0`, defecto `1.5`): `{"type":"display","action":"power-off","delay":1.5}`

```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action add_routine --id "modo_cine" --name "Modo Cine" --triggers "modo cine,hora de pelicula" --steps '[{"type":"display","action":"set","value":25,"monitor":"all"},{"type":"scene","target":"modo_calido"}]' --voice "Listo, preparando el modo cine."
```

### 3. Eliminar aplicación personalizada o rutina (`remove_entry`)
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action remove_entry --kind routine --key "modo_estudio"
```

### 4. Conmutar módulo Fast-Path (`toggle_module`)
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action toggle_module --module lighting --enabled false
```

### 5. Listar y validar (`list_entries` / `validate`)
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action list_entries --kind all
..\..\.venv\Scripts\python.exe .agents\skills\akai-fastpath-manager\scripts\manage_fastpath.py --action validate
```
