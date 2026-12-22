# Hotfix HF-030: Endurecimiento Anti-Falsos Positivos de Windows Defender en el Instalador (`Akai-Setup.exe`)

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-20
- **Archivos Afectados:** `installer/akai_setup.iss`, `tests/test_spec038_setup_wizard.py`
- **Área:** Win32 / Installer

## 1. Síntoma o Requisito Express
En computadoras limpias sin reputación previa del binario, Microsoft Defender Antivirus bloquea `Akai-Setup.exe` como amenaza heurística/ML, obligando al usuario a añadir el ejecutable manualmente en *Seguridad de Windows → Protección contra virus y amenazas → Exclusiones*. Se requiere endurecer el instalador Inno Setup 6 y recompilar `installer/dist/Akai-Setup.exe` incluyendo también los cambios de **Spec 039 (Modo Ligero Fiel)**.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `Compression=lzma2/normal` combinado con `SolidCompression=yes` empaqueta múltiples `.exe` y scripts `.ps1` en un único bloque sólido de alta entropía, dificultando la inspección estática y disparando falsos positivos heurísticos/ML en Windows Defender.
  2. Metadatos PE incompletos en `[Setup]` (faltan `VersionInfoCompany`, `VersionInfoProductName`, `VersionInfoProductVersion`, `VersionInfoTextVersion`, `VersionInfoCopyright`, `VersionInfoOriginalFileName` y URLs oficiales `AppPublisherURL` / `AppSupportURL` / `AppUpdatesURL`).
  3. Ausencia de firma digital Authenticode y de historial de reputación en la nube de Microsoft para binarios recién compilados.
- **Intervención:**
  1. En `installer/akai_setup.iss` (preservando BOM UTF-8 y CRLF): cambiar a `Compression=zip` y `SolidCompression=no` para que cada archivo sea inspeccionable individualmente, y completar toda la metadata PE oficial y URLs de GitHub (`azbadger-dev/akai-assistant`).
  2. En `tests/test_spec038_setup_wizard.py`: añadir aserciones estáticas para impedir regresiones de compresión sólida o metadatos PE en `akai_setup.iss`.
  3. Recompilar `installer/dist/Akai-Setup.exe` (empaquetando `HF-030` + Spec 039), verificar metadatos PE embebidos y escanear localmente con Windows Defender (`MpCmdRun.exe`).

## 3. Tareas Atómicas
- [x] T1: Endurecer `[Setup]` en `installer/akai_setup.iss` (`Compression=zip`, `SolidCompression=no`, metadatos PE y URLs oficiales) preservando BOM UTF-8.
- [x] T2: Actualizar contratos estáticos en `tests/test_spec038_setup_wizard.py`.
- [x] T3: Recompilar `installer/dist/Akai-Setup.exe` (incluyendo Spec 039), verificar metadatos PE y ejecutar escaneo local con Microsoft Defender.

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS` (`171` tests OK, `MEMORY.md` `9482/10240 B`).
- [x] `installer/akai_setup.iss` conserva BOM UTF-8 (`\xEF\xBB\xBF` = `True`).
- [x] `installer/dist/Akai-Setup.exe` compilado (`226` archivos, `60.98 MB`, SHA-256 `b5acda7410ae898a507b01459dc24e63f3c9537e6d691acd2370eeee2ac7cda3`) y metadatos PE completos verificados (`CompanyName: azbadger-dev`, `ProductName: A.K.A.I. OS Assistant`, `FileDescription: Instalador oficial de A.K.A.I. OS Assistant`, `FileVersion: 1.0.0`, `ProductVersion: 1.0.0.0`, `LegalCopyright: Copyright (c) 2026 azbadger-dev`, `OriginalFilename: Akai-Setup.exe`).
- [x] Escaneo local Microsoft Defender (`MpCmdRun.exe -Scan -ScanType 3`) = `0` amenazas detectadas (`found no threats.`).
- [x] Cero excepciones o trazas nuevas en `logs/akai.log`.
- [x] Cero procesos zombi (`pythonw.exe`) y `installer/build` / `scratch/` eliminados (`BUILD_EXISTS=False`, `SCRATCH_EXISTS=False`).
- [x] Verificación de comando ejecutable en Git Bash y nota oficial de envío `https://www.microsoft.com/en-us/wdsi/filesubmission` documentada para falsos positivos de reputación en equipos externos.

## 5. Nota Operativa de Distribución
Si en una laptop limpia sin reputación previa Windows Defender vuelve a bloquear el binario recién compilado (sin firma Authenticode), enviar exactamente el archivo `installer/dist/Akai-Setup.exe` de cada release oficial al portal **Microsoft Security Intelligence** (`https://www.microsoft.com/en-us/wdsi/filesubmission` → *Software developer* → *Incorrectly detected as malware*).
