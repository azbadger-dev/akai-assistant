---
name: akai-ltm-memory
description: Operaciones estructuradas de lectura, incorporación, actualización y eliminación de recuerdos a largo plazo del usuario en su archivo local.
---

# Skill: akai-ltm-memory

Esta habilidad gestiona los recuerdos persistentes a largo plazo del usuario (LTM) de forma estructurada, garantizando que el archivo `long_term_memory.json` nunca se corrompa.

## Acciones Disponibles vía Script Determinista
Invoca el script según la acción requerida:

### 1. Añadir un nuevo recuerdo (`add`)
Cuando el usuario te pida recordar un hecho, gusto, preferencia o regla:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-ltm-memory\scripts\manage_ltm.py --action add --category contexto_usuario --title "<titulo_corto>" --content "<detalle_del_recuerdo>"
```
*Categorías válidas:* `contexto_usuario`, `reglas`, `contexto_general`.

### 2. Consultar o listar recuerdos (`get`)
Para consultar los recuerdos almacenados:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-ltm-memory\scripts\manage_ltm.py --action get
```
O filtrar por ID o categoría:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-ltm-memory\scripts\manage_ltm.py --action get --category contexto_usuario
```

### 3. Actualizar un recuerdo existente (`update`)
Para modificar el contenido de un recuerdo por su ID:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-ltm-memory\scripts\manage_ltm.py --action update --id <id> --content "<nuevo_contenido>"
```

### 4. Eliminar un recuerdo (`delete`)
Cuando el usuario pida olvidar o borrar un recuerdo específico:
```powershell
..\..\.venv\Scripts\python.exe .agents\skills\akai-ltm-memory\scripts\manage_ltm.py --action delete --id <id>
```

## Formato de Respuesta
- Al añadir, actualizar o eliminar un recuerdo: Confirma la acción de forma concisa y cercana en `voz` (ej. "Anotado en mi memoria. Lo recordaré."), pon un resumen en `texto_orbe` (ej. "Recuerdo guardado"), `modulo_izquierdo: null` y `espera_respuesta: false`.
- Al listar recuerdos: Si el usuario pidió ver su lista de recuerdos, puedes estructurarlos en `modulo_izquierdo` usando formato Markdown con IDs visibles.
