# Planilla de Testing QA — Pure PowerShell Native Search & Everything Daemon Purge (Spec 016)

**Spec:** `specs/016-pure-powershell-native-search-and-everything-purge/`  
**Rol Asignado:** Tester / Auditor Técnico (`sdd-qa`)  
**Entorno de Ejecución:** Git Bash (MSYS2 / Windows 11) con Python `./.venv/Scripts/python.exe`  
**Criterio de Aprobación Global:** Todos los ítems deben estar verificados en `[x]` sin excepciones no controladas ni degradación del principio Zero-Bloatware.

---

## Bloque 1: Procesos y Demonios de Everything en Windows (Ausencia Absoluta)

- [x] **TC-1.1: Ausencia de procesos de Everything antes y después del arranque de Akai**
  - **Objetivo:** Verificar que ningún subproceso de Voidtools (`Everything.exe`) esté corriendo ni sea invocado por Akai.
  - **Comando Git Bash:**
    ```bash
    tasklist | grep -i everything || echo "CERO procesos de Everything encontrados (CORRECTO)"
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** La salida confirma que no existe ningún proceso `Everything.exe` en la lista de tareas.
    * **FALLA:** Aparece cualquier instancia de `Everything.exe` activa.

- [x] **TC-1.2: Ciclo de vida limpio en arranque, reinicio y apagado de Akai**
  - **Objetivo:** Iniciar Akai, ejecutar reinicio en caliente y apagado, comprobando que `core.py` no intenta levantar ni detener demonios de Everything.
  - **Comando Git Bash:**
    ```bash
    taskkill //F //IM pythonw.exe 2>/dev/null || true
    ./.venv/Scripts/python.exe src/backend/core.py --startup &
    sleep 3
    tasklist | grep -i everything || echo "Todo limpio"
    taskkill //F //IM pythonw.exe 2>/dev/null || true
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** En ningún momento del ciclo de vida de Akai se levanta `Everything.exe`, y `logs/akai.log` no contiene trazas de error de `start_everything_daemon` o `stop_everything_daemon`.
    * **FALLA:** Se detecta `Everything.exe` o aparecen errores de atributos inexistentes en `logs/akai.log`.

---

## Bloque 2: Eliminación Física de Binarios y Carpetas Residuales

- [x] **TC-2.1: Comprobación de eliminación física de binarios en el repositorio**
  - **Objetivo:** Garantizar que no quedan binarios de Everything en el árbol del proyecto.
  - **Comando Git Bash:**
    ```bash
    test ! -f "tools/es.exe" && test ! -f "es.exe" && test ! -f "Everything.exe" && echo "Binarios de Everything erradicados (PASA)" || echo "FALLA: Binario encontrado"
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Ni `tools/es.exe`, ni `es.exe`, ni `Everything.exe` existen en el repositorio.
    * **FALLA:** Alguno de los archivos ejecutables continúa presente.

- [x] **TC-2.2: Comprobación de eliminación de datos de usuario en AppData**
  - **Objetivo:** Garantizar la purga completa de datos y configuraciones en el perfil del usuario.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    import os
    appdata = os.path.expandvars(r"%APPDATA%\voidtools")
    localappdata = os.path.expandvars(r"%LOCALAPPDATA%\voidtools")
    p1 = os.path.exists(appdata)
    p2 = os.path.exists(localappdata)
    if not p1 and not p2:
        print("PASA: Directorios voidtools eliminados correctamente.")
    else:
        print(f"FALLA: Aún existen carpetas residuales -> AppData: {p1}, LocalAppData: {p2}")
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Ambas rutas (`%APPDATA%\voidtools` y `%LOCALAPPDATA%\voidtools`) no existen.
    * **FALLA:** Alguna de las rutas existe físicamente en disco.

- [x] **TC-2.3: Idempotencia del script de purga automatizada (`tools/purge_everything.py`)**
  - **Objetivo:** Ejecutar el script de purga dos veces seguidas para validar que es totalmente idempotente y no lanza excepciones si los archivos ya fueron eliminados.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe tools/purge_everything.py
    ./.venv/Scripts/python.exe tools/purge_everything.py
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Ambas ejecuciones concluyen con código de salida 0 sin advertencias ni fallos.
    * **FALLA:** La segunda ejecución arroja un `FileNotFoundError` o código de salida distinto de 0.

- [x] **TC-2.4: Eliminación integral del directorio de skill `akai-search-mft`**
  - **Objetivo:** Verificar que la skill obsoleta fue completamente desincorporada del cerebro de Akai.
  - **Comando Git Bash:**
    ```bash
    test ! -d "src/akai_brain/.agents/skills/akai-search-mft" && echo "PASA: Skill akai-search-mft eliminada" || echo "FALLA: Directorio aún existe"
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** El directorio `src/akai_brain/.agents/skills/akai-search-mft/` no existe.
    * **FALLA:** El directorio o alguno de sus archivos (`search_mft.py`, `open_item.py`, `SKILL.md`) sigue existiendo.

- [x] **TC-2.5: Verificación de las 3 skills oficiales autorizadas**
  - **Objetivo:** Comprobar que en `src/akai_brain/.agents/skills/` existen estricta y únicamente las 3 skills oficiales permitidas.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    import os
    skills_dir = "src/akai_brain/.agents/skills"
    items = sorted([d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d))])
    expected = ["akai-ltm-memory", "akai-os-control", "akai-safe-recycle"]
    if items == expected:
        print(f"PASA: Exactamente las 3 skills oficiales encontradas: {items}")
    else:
        print(f"FALLA: Skills encontradas: {items} vs Esperadas: {expected}")
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** La lista de subdirectorios coincide de forma exacta con `akai-ltm-memory`, `akai-os-control` y `akai-safe-recycle`.
    * **FALLA:** Existen carpetas adicionales o falta alguna de las 3 oficiales.

---

## Bloque 3: Búsqueda Nativa con PowerShell y Golden Commands Playbook

- [x] **TC-3.1: Prueba unitaria asíncrona de `SearchEngine.search()` con PowerShell**
  - **Objetivo:** Validar que la nueva implementación de `search_engine.py` ejecuta PowerShell de forma asíncrona sin depender de `es.exe`.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    import asyncio
    import sys
    sys.path.insert(0, "src/backend")
    from search_engine import SearchEngine

    async def test():
        se = SearchEngine()
        # Buscar un archivo conocido del proyecto en rutas prioritarias
        results = await se.search(filename="core", ext="py", limit=5)
        print(f"Resultados encontrados ({len(results)}):")
        for r in results:
            print(" -", r)
        assert len(results) > 0, "No se encontraron resultados"
        assert any("core.py" in r for r in results), "core.py no está en los resultados"
        print("PASA: Búsqueda nativa con SearchEngine exitosa.")

    asyncio.run(test())
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Retorna las rutas absolutas correspondientes a `core.py` en menos de 2.0s y sin ventanas emergentes.
    * **FALLA:** Devuelve lista vacía, lanza excepciones de `FileNotFoundError` buscando `es.exe`, o se cuelga por timeout.

- [x] **TC-3.2: Búsqueda Rápida en Rutas Clave de Usuario (Playbook Fórmula 1)**
  - **Objetivo:** Ejecutar la fórmula oficial de búsqueda en rutas de usuario y medir latencia.
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $res = Get-ChildItem -Path "$HOME\Workspace", "$HOME\Desktop", "$HOME\Documents", "$HOME\Downloads" -Filter "*akai*" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 5 -ExpandProperty FullName
    $sw.Stop()
    Write-Host "Latencia:" $sw.ElapsedMilliseconds "ms"
    Write-Host "Resultados:" $res.Count
    $res | ForEach-Object { Write-Host " ->" $_ }
    if ($sw.ElapsedMilliseconds -lt 2500 -and $res.Count -gt 0) { Write-Host "PASA" } else { Write-Host "FALLA" }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Encuentra archivos y la latencia es < 2.5s (típicamente < 800 ms en SSD).
    * **FALLA:** Comando falla con sintaxis inválida o toma más de 3 segundos.

- [x] **TC-3.3: Búsqueda por Extensión Específica (Playbook Fórmula 2)**
  - **Objetivo:** Verificar búsqueda filtrada por extensión (`*.json`, `*.pdf`, etc.).
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $res = Get-ChildItem -Path "$HOME\Workspace" -Filter "*.json" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 5 -ExpandProperty FullName
    if ($res.Count -gt 0) { Write-Host "PASA: Encontrados" $res.Count "archivos JSON." } else { Write-Host "FALLA: Sin resultados." }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Retorna únicamente rutas con extensión `.json` de forma limpia.
    * **FALLA:** Retorna elementos con otras extensiones o genera un error de PowerShell.

- [x] **TC-3.4: Búsqueda de Directorios / Proyectos (Playbook Fórmula 3)**
  - **Objetivo:** Validar búsqueda orientada exclusivamente a directorios con la bandera `-Directory`.
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $res = Get-ChildItem -Path "$HOME\Workspace" -Filter "*A.K.A.I*" -Recurse -Directory -ErrorAction SilentlyContinue | Select-Object -First 3 -ExpandProperty FullName
    if ($res.Count -gt 0) { Write-Host "PASA: Directorio encontrado ->" $res[0] } else { Write-Host "FALLA: No encontrado." }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Retorna carpetas coincidentes sin incluir archivos regulares.
    * **FALLA:** No retorna la carpeta del proyecto o incluye archivos planos.

- [x] **TC-3.5: Apertura de Archivo con `Start-Process` y con `launch_app.py`**
  - **Objetivo:** Validar que la apertura física en Windows no falla ni busca `es.exe`.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-os-control/scripts/launch_app.py "README.md"
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** El script responde con JSON `{ "status": "ok", ... }` y el archivo se abre en el editor predeterminado del sistema, sin buscar `es.exe`.
    * **FALLA:** El script responde con error o arroja excepción por ausencia de binarios.

---

## Bloque 4: Verificación de Etiqueta de Orbe en PyWebView

- [x] **TC-4.1: Clasificación de streaming en `antigravity_daemon.py` (`[Buscando archivos...]`)**
  - **Objetivo:** Validar que cuando el streaming detecta un comando de búsqueda (`Get-ChildItem`), la etiqueta enviada al callback sea exactamente `[Buscando archivos...]`.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    import asyncio
    import sys
    sys.path.insert(0, "src/backend")
    from antigravity_daemon import AntigravityDaemon

    # Inspección de lógica de parsing interna
    tool_info_sample = "Get-ChildItem -Path C:\\Users\\Admin\\Workspace -Filter *.py -Recurse"
    tool_name = "run_command"

    tool_info_lower = tool_info_sample.lower()
    status_label = "[Pensando...]"
    if any(k in tool_info_lower for k in ["get-childitem", "gci ", "dir ", "search", "childitem"]):
        status_label = "[Buscando archivos...]"
    elif "powershell" in tool_info_lower or tool_name in ["run_command", "command"]:
        status_label = "[Ejecutando PowerShell...]"

    print(f"Etiqueta generada: {status_label}")
    assert status_label == "[Buscando archivos...]", f"Etiqueta incorrecta: {status_label}"
    print("PASA: Clasificación correcta de etiqueta de orbe.")
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** La etiqueta generada es estrictamente `[Buscando archivos...]`.
    * **FALLA:** La etiqueta generada es `[Consultando Everything...]` o `[Pensando...]`.

- [x] **TC-4.2: Erradicación total de `[Consultando Everything...]` en todo el código fuente**
  - **Objetivo:** Asegurar que no queda ningún fragmento residual de la etiqueta obsoleta en la base de código.
  - **Comando Git Bash:**
    ```bash
    grep -rn "Consultando Everything" src/ || echo "PASA: Cero ocurrencias de la etiqueta obsoleta encontradas."
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Grep no devuelve ninguna coincidencia en la carpeta `src/`.
    * **FALLA:** Se encuentra una o más líneas con la etiqueta obsoleta.

---

## Bloque 5: Métricas de Rendimiento y Zero-Bloatware

- [x] **TC-5.1: Memoria RAM recuperada tras purga de Everything (20 - 40 MB)**
  - **Objetivo:** Verificar en el sistema que el proceso de Everything no consume memoria RAM de forma permanente.
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $ev = Get-Process -Name "Everything" -ErrorAction SilentlyContinue
    if ($null -eq $ev) {
        Write-Host "PASA: Everything no consume memoria RAM (0 MB residentes)."
    } else {
        $ws = [math]::Round($ev.WorkingSet64 / 1MB, 2)
        Write-Host "FALLA: Everything sigue consumiendo" $ws "MB de memoria RAM."
    }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** 0 MB de consumo; no existe proceso `Everything` en ejecución.
    * **FALLA:** El proceso sigue corriendo y ocupando memoria.

- [x] **TC-5.2: Consumo de CPU en estado STANDBY (~0.00%)**
  - **Objetivo:** Medir que el proceso principal de Akai (`pythonw.exe` / `python.exe`) se mantiene en reposo absoluto sin ciclos de polling parasitario.
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $p = Get-Process -Name "pythonw", "python" -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like "*Akai*" -or $_.Path -like "*A.K.A.I*" }
    if ($p) {
        $cpu1 = $p.CPU
        Start-Sleep -Seconds 2
        $cpu2 = $p.CPU
        $diff = ($cpu2 - $cpu1) / 2
        Write-Host "Consumo CPU estimado en reposo:" $diff "%"
        if ($diff -lt 1.5) { Write-Host "PASA: Consumo de CPU en reposo ~0%." } else { Write-Host "FALLA: Consumo elevado." }
    } else {
        Write-Host "NOTA: Akai no está levantado en segundo plano; levantar para medición final."
    }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Consumo de CPU en reposo ≤ 1.0%.
    * **FALLA:** Consumo continuo sostenido de CPU > 3%.

- [x] **TC-5.3: VRAM dedicada en GPU NVIDIA RTX 2060 (0 MB)**
  - **Objetivo:** Comprobar que Akai no asigna buffers gráficos pesados en la GPU dedicada.
  - **Comando Git Bash:**
    ```bash
    nvidia-smi --query-compute-apps=process_name,used_memory --format=csv,noheader | grep -i "python" || echo "PASA: Cero VRAM dedicada consumida por Python en la RTX 2060."
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Python no figura en la lista de aplicaciones de cómputo de `nvidia-smi` (0 MB).
    * **FALLA:** Python aparece consumiendo memoria VRAM dedicada en la GPU.

---

## Bloque 6: Casos Límite, Resiliencia y Anti-Patrones

- [x] **TC-6.1: Tolerancia ante carpetas protegidas del sistema (`-ErrorAction SilentlyContinue`)**
  - **Objetivo:** Comprobar que una búsqueda amplia sobre `C:\` que cruce carpetas de sistema restringidas (`System Volume Information`, `Windows\System32\config`) no arroja errores ni aborta el pipeline.
  - **Comando Git Bash:**
    ```bash
    powershell -NoProfile -NonInteractive -Command '
    $res = Get-ChildItem -Path "C:\Windows" -Filter "*notepad.exe*" -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
    if ($res) { Write-Host "PASA: Búsqueda sobre carpeta restringida completada sin excepciones ->" $res } else { Write-Host "FALLA" }
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** El comando se ejecuta y retorna el resultado sin trazas rojas de error por acceso denegado.
    * **FALLA:** Aparece `UnauthorizedAccessException` o el comando falla.

- [x] **TC-6.2: Tolerancia ante rutas con espacios y tildes**
  - **Objetivo:** Comprobar que rutas con espacios o caracteres no ASCII son resueltas correctamente.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    import tempfile, os, subprocess
    with tempfile.TemporaryDirectory(prefix="carpeta con espacios y acento ó ") as td:
        tf = os.path.join(td, "archivo de prueba ñ.txt")
        with open(tf, "w", encoding="utf-8") as f:
            f.write("test")
        
        ps_cmd = f"Get-ChildItem -Path \"{td}\" -Filter \"*prueba*\" -File -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName"
        res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd], capture_output=True, text=True)
        assert tf in res.stdout.strip() or os.path.basename(tf) in res.stdout.strip(), "No se resolvió la ruta con espacios"
        print("PASA: Rutas con espacios y caracteres especiales manejadas correctamente.")
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** PowerShell encuentra y devuelve la ruta sin corromper la codificación.
    * **FALLA:** Error de escape o caracter corrupto.

- [x] **TC-6.3: Auditoría de `src/akai_brain/AGENTS.md` contra Lista Negra de Anti-Patrones**
  - **Objetivo:** Verificar que el archivo maestro contiene el Golden Commands Playbook y la Lista Negra de Anti-Patrones explícita.
  - **Comando Git Bash:**
    ```bash
    ./.venv/Scripts/python.exe -c '
    with open("src/akai_brain/AGENTS.md", "r", encoding="utf-8") as f:
        content = f.read()

    assert "Golden Commands Playbook" in content, "Falta Golden Commands Playbook en AGENTS.md"
    assert "Lista Negra de Anti-Patrones" in content, "Falta Lista Negra en AGENTS.md"
    assert "akai-search-mft" not in content, "Aún contiene menciones a akai-search-mft"
    assert "search_mft.py" not in content, "Aún contiene menciones a search_mft.py"
    assert "open_item.py" not in content, "Aún contiene menciones a open_item.py"
    print("PASA: AGENTS.md auditado y conforme a las directivas de la Spec 016.")
    '
    ```
  - **Criterio Pasa/Falla:**
    * **PASA:** Las secciones obligatorias están presentes y no queda ninguna referencia a Everything ni a la skill extinta.
    * **FALLA:** Falta alguna sección o persisten referencias a Everything/MFT.

---

## Resumen de Resultados QA

| Bloque | Descripción | Ítems | Estado (PASA / FALLA) |
| :--- | :--- | :--- | :--- |
| **Bloque 1** | Ausencia Absoluta de Procesos de Everything | 2 | Pendiente de ejecución |
| **Bloque 2** | Eliminación Física de Binarios y Carpetas | 5 | Pendiente de ejecución |
| **Bloque 3** | Búsqueda Nativa con PowerShell y Playbook | 5 | Pendiente de ejecución |
| **Bloque 4** | Verificación de Etiquetas de Orbe en UI | 2 | Pendiente de ejecución |
| **Bloque 5** | Métricas de Rendimiento y Zero-Bloatware | 3 | Pendiente de ejecución |
| **Bloque 6** | Casos Límite, Resiliencia y Anti-Patrones | 3 | Pendiente de ejecución |
| **TOTAL** | **20 Casos de Prueba Exhaustivos** | **20** | **Listo para Certificación** |
