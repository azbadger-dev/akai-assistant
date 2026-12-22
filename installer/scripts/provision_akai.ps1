# A.K.A.I. OS Assistant - Script de provisión silenciosa (Spec 038)
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("check-dir", "stop-processes", "rollback-fresh", "step1", "step2", "step3", "step4")]
    [string]$Step,

    [Parameter(Mandatory = $true)]
    [string]$AppDir,

    [string]$CacheDir = "",
    [string]$HelperDir = "",
    [string]$StatusFile = "",
    [string]$LogFile = "",
    [string]$CancelFile = "",
    [switch]$LinkGit,
    [switch]$ElevatedOnly,
    [string]$SessionId = ""
)

$ErrorActionPreference = "Stop"
$UTF8NoBom = New-Object System.Text.UTF8Encoding($false)
$GitRepoUrl = "https://github.com/azbadger-dev/akai-assistant.git"
$WebView2Guid = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
$RequiredPackages = "pystray,PIL,psutil,openwakeword,webview,edge_tts,requests"

function Write-Log {
    param([string]$Message)
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $line = "[$stamp] $Message"
    if ($LogFile) {
        try {
            $logParent = Split-Path -Parent $LogFile
            if ($logParent -and !(Test-Path -LiteralPath $logParent)) {
                New-Item -ItemType Directory -Path $logParent -Force | Out-Null
            }
            [System.IO.File]::AppendAllText($LogFile, "$line`r`n", $UTF8NoBom)
        } catch { }
    }
}

function Write-Status {
    param(
        [int]$StepNum,
        [string]$StepName,
        [string]$Substep,
        [int]$Percent,
        [string]$State,
        [string]$Message,
        [string]$ErrorCode = "",
        [string]$ErrorDetail = "",
        [string]$LogTail = ""
    )
    if (-not $StatusFile) { return }
    $payload = [ordered]@{
        schema_version = 1
        session_id     = $SessionId
        step           = $StepNum
        step_name      = $StepName
        substep        = $Substep
        percent        = $Percent
        state          = $State
        message        = $Message
        error_code     = $ErrorCode
        error_detail   = $ErrorDetail
        log_tail       = $LogTail
        timestamp      = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    }
    $json = $payload | ConvertTo-Json -Depth 4
    $parent = Split-Path -Parent $StatusFile
    if ($parent -and !(Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $tmp = "$StatusFile.tmp"
    [System.IO.File]::WriteAllText($tmp, "$json`n", $UTF8NoBom)
    for ($i = 0; $i -lt 5; $i++) {
        try {
            Move-Item -LiteralPath $tmp -Destination $StatusFile -Force
            return
        } catch {
            Start-Sleep -Milliseconds 60
        }
    }
}

function Test-Cancelled {
    if ($CancelFile -and (Test-Path -LiteralPath $CancelFile)) {
        Write-Log "Cancelación solicitada por el usuario (cancel.flag)."
        Write-Status 0 "Cancelado" "cancelled" 0 "cancelled" "Instalación cancelada por el usuario." "USER_CANCELLED" ""
        exit 130
    }
}

function Stop-ProcessTree {
    param([int]$RootPid)
    if ($RootPid -le 0 -or $RootPid -eq $PID) { return }
    $all = Get-CimInstance -ClassName Win32_Process -ErrorAction SilentlyContinue
    $toStop = New-Object System.Collections.Generic.HashSet[int]
    [void]$toStop.Add($RootPid)
    if ($all) {
        $added = $true
        while ($added) {
            $added = $false
            foreach ($p in $all) {
                $pidInt = [int]$p.ProcessId
                if ($pidInt -eq $PID) { continue }
                if ($toStop.Contains([int]$p.ParentProcessId) -and (-not $toStop.Contains($pidInt))) {
                    [void]$toStop.Add($pidInt)
                    $added = $true
                }
            }
        }
    }
    foreach ($id in $toStop) {
        try { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue } catch { }
    }
}

function Invoke-HiddenProcess {
    param(
        [string]$FilePath,
        [string]$Arguments = "",
        [string]$WorkingDirectory = "",
        [int]$TimeoutSeconds = 0,
        [string]$StepName = "",
        [int]$StepNum = 0,
        [string]$Substep = "",
        [int]$Percent = 0,
        [string]$ProgressMessage = ""
    )
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $FilePath
    $psi.Arguments = $Arguments
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
    if ($WorkingDirectory -and (Test-Path -LiteralPath $WorkingDirectory)) {
        $psi.WorkingDirectory = $WorkingDirectory
    }

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $timedOut = $false
    $exitVal = 1
    $outText = ""
    $errText = ""
    $lastHeartbeat = Get-Date

    try {
        [void]$proc.Start()
        # Anti-deadlock: drenar ambos pipes antes de esperar al proceso hijo
        $stdoutTask = $proc.StandardOutput.ReadToEndAsync()
        $stderrTask = $proc.StandardError.ReadToEndAsync()
        $deadline = if ($TimeoutSeconds -gt 0) { (Get-Date).AddSeconds($TimeoutSeconds) } else { $null }

        while (-not $proc.HasExited) {
            if ($CancelFile -and (Test-Path -LiteralPath $CancelFile)) {
                Stop-ProcessTree -RootPid $proc.Id
                [void]$proc.WaitForExit(1000)
                Write-Log "Subproceso y árbol cancelados (PID $($proc.Id)): $FilePath"
                Write-Status $StepNum $StepName $Substep $Percent "cancelled" "Instalación cancelada por el usuario." "USER_CANCELLED" ""
                exit 130
            }
            if ($null -ne $deadline -and (Get-Date) -gt $deadline) {
                Stop-ProcessTree -RootPid $proc.Id
                [void]$proc.WaitForExit(1000)
                $timedOut = $true
                Write-Log "Timeout ($TimeoutSeconds s) en: $FilePath $Arguments"
                break
            }
            if ($ProgressMessage -and (((Get-Date) - $lastHeartbeat).TotalSeconds -ge 2)) {
                $lastHeartbeat = Get-Date
                Write-Status $StepNum $StepName $Substep $Percent "running" $ProgressMessage "" "" ""
            }
            Start-Sleep -Milliseconds 150
        }

        if (-not $timedOut) {
            $proc.WaitForExit()
            $exitVal = [int]$proc.ExitCode
        } else {
            $exitVal = 124
        }

        $outText = [string]$stdoutTask.GetAwaiter().GetResult()
        $errText = [string]$stderrTask.GetAwaiter().GetResult()
    } finally {
        $proc.Dispose()
    }

    return [pscustomobject]@{
        ExitCode = $exitVal
        StdOut   = $outText
        StdErr   = $errText
    }
}

function Clear-ReadOnlyTree {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root)) { return }
    $roFlag = [System.IO.FileAttributes]::ReadOnly
    try {
        $rootItem = Get-Item -LiteralPath $Root -Force -ErrorAction SilentlyContinue
        if ($rootItem -and ($rootItem.Attributes -band $roFlag)) {
            $rootItem.Attributes = $rootItem.Attributes -band (-bnot $roFlag)
        }
    } catch { }
    Get-ChildItem -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
        try {
            if ($_.Attributes -band $roFlag) {
                $_.Attributes = $_.Attributes -band (-bnot $roFlag)
            }
        } catch { }
    }
}

function Test-DirWritable {
    param([string]$TargetDir)
    try {
        $candidate = [System.IO.Path]::GetFullPath($TargetDir)
        while ($candidate -and -not (Test-Path -LiteralPath $candidate)) {
            $parent = Split-Path -Parent $candidate
            if (-not $parent -or $parent -eq $candidate) { break }
            $candidate = $parent
        }
        if (-not $candidate -or -not (Test-Path -LiteralPath $candidate)) { return $false }
        $probe = Join-Path $candidate (".akai_write_probe_" + [guid]::NewGuid().ToString("N"))
        [System.IO.File]::WriteAllText($probe, "ok", $UTF8NoBom)
        Remove-Item -LiteralPath $probe -Force -ErrorAction Stop
        return $true
    } catch {
        return $false
    }
}

function Get-ScopedAppProcesses {
    param([string]$TargetDir)
    $prefix = [System.IO.Path]::GetFullPath($TargetDir).TrimEnd('\') + '\'
    $all = Get-CimInstance -ClassName Win32_Process -ErrorAction SilentlyContinue
    if (-not $all) { return @() }
    $matched = New-Object System.Collections.Generic.HashSet[int]
    foreach ($p in $all) {
        if ($p.ProcessId -eq $PID) { continue }
        $exe = [string]$p.ExecutablePath
        $cmd = [string]$p.CommandLine
        $name = [string]$p.Name
        if ($exe -and $exe.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            [void]$matched.Add([int]$p.ProcessId)
        } elseif ($name -match '^python(w)?\.exe$' -and $cmd -and ($cmd.IndexOf($prefix, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) -and ($cmd -match 'core\.py')) {
            [void]$matched.Add([int]$p.ProcessId)
        }
    }
    $added = $true
    while ($added) {
        $added = $false
        foreach ($p in $all) {
            if ($p.ProcessId -eq $PID) { continue }
            if ($matched.Contains([int]$p.ParentProcessId) -and (-not $matched.Contains([int]$p.ProcessId))) {
                [void]$matched.Add([int]$p.ProcessId)
                $added = $true
            }
        }
    }
    return @($matched)
}

function Stop-AkaiProcesses {
    param([string]$TargetDir)
    $pids = Get-ScopedAppProcesses -TargetDir $TargetDir
    if (-not $pids -or $pids.Count -eq 0) {
        Write-Log "No hay instancias activas de A.K.A.I. en '$TargetDir'."
        return $true
    }
    Write-Log "Cerrando ordenadamente procesos vinculados a '$TargetDir': $($pids -join ', ')"
    foreach ($procId in $pids) {
        try {
            $gp = Get-Process -Id $procId -ErrorAction SilentlyContinue
            if ($gp -and $gp.MainWindowHandle -ne [IntPtr]::Zero) {
                [void]$gp.CloseMainWindow()
            }
        } catch { }
    }
    $deadline = (Get-Date).AddSeconds(5)
    while ((Get-Date) -lt $deadline) {
        $alive = Get-ScopedAppProcesses -TargetDir $TargetDir
        if (-not $alive -or $alive.Count -eq 0) { return $true }
        Start-Sleep -Milliseconds 250
    }
    $remaining = Get-ScopedAppProcesses -TargetDir $TargetDir
    foreach ($procId in $remaining) {
        try { Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue } catch { }
    }
    Start-Sleep -Milliseconds 300
    $finalCheck = Get-ScopedAppProcesses -TargetDir $TargetDir
    if ($finalCheck -and $finalCheck.Count -gt 0) {
        Write-Log "ERROR: Persistieron procesos activos: $($finalCheck -join ', ')"
        return $false
    }
    return $true
}

function Test-VcRedistX64 {
    $sys32 = Join-Path $env:SystemRoot "System32"
    $dlls = @("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")
    foreach ($dll in $dlls) {
        $p = Join-Path $sys32 $dll
        if (-not (Test-Path -LiteralPath $p)) { return $false }
        try {
            $ver = (Get-Item -LiteralPath $p).VersionInfo
            if ($dll -eq "msvcp140.dll" -and $ver.FileMajorPart -lt 14) { return $false }
        } catch {
            return $false
        }
    }
    $regKeys = @(
        "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\X64",
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\X64"
    )
    foreach ($key in $regKeys) {
        try {
            $val = Get-ItemProperty -LiteralPath $key -Name Installed -ErrorAction SilentlyContinue
            if ($val -and $val.Installed -eq 1) { return $true }
        } catch { }
    }
    return $false
}

function Test-WebView2 {
    $regPaths = @(
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$WebView2Guid",
        "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$WebView2Guid",
        "HKCU:\Software\Microsoft\EdgeUpdate\Clients\$WebView2Guid"
    )
    $regOk = $false
    foreach ($rp in $regPaths) {
        try {
            $pv = (Get-ItemProperty -LiteralPath $rp -Name pv -ErrorAction SilentlyContinue).pv
            if ($pv -and $pv.Trim() -ne "" -and $pv.Trim() -ne "0.0.0.0") {
                $regOk = $true
                break
            }
        } catch { }
    }
    if (-not $regOk) { return $false }
    $roots = @(
        "${env:ProgramFiles(x86)}\Microsoft\EdgeWebView\Application",
        "${env:ProgramFiles}\Microsoft\EdgeWebView\Application",
        "$env:LOCALAPPDATA\Microsoft\EdgeWebView\Application"
    )
    foreach ($r in $roots) {
        if ($r -and (Test-Path -LiteralPath $r)) {
            $exe = Get-ChildItem -LiteralPath $r -Filter "msedgewebview2.exe" -Recurse -Depth 2 -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($exe) { return $true }
        }
    }
    return $false
}

function Test-Python311Candidate {
    param([string]$Candidate)
    if (-not $Candidate) { return $null }
    $clean = $Candidate.Trim().Trim('"')
    $norm = $clean.Replace('/', '\').ToLowerInvariant()
    if ($norm -like "*\microsoft\windowsapps\*") { return $null }
    if (-not (Test-Path -LiteralPath $clean -PathType Leaf)) { return $null }
    try {
        $item = Get-Item -LiteralPath $clean -Force -ErrorAction Stop
        if ($item.Length -eq 0) { return $null }
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { return $null }
    } catch { return $null }

    $probe = "import sys,struct,venv; b=struct.calcsize('P')*8; v=sys.version_info; print(f'{v[0]}.{v[1]}.{v[2]}|{b}|{sys.executable}')"
    try {
        $res = Invoke-HiddenProcess -FilePath $clean -Arguments "-c `"$probe`"" -TimeoutSeconds 30
        if ($res.ExitCode -ne 0) {
            Write-Log "Candidato Python descartado ($clean): exit=$($res.ExitCode) err=$($res.StdErr.Trim())"
            return $null
        }
        $line = ($res.StdOut.Trim() -split "`r?`n")[-1].Trim()
        if ($line -match '^3\.11\.\d+\|64\|(.+)$') {
            $realExe = $Matches[1].Trim()
            if ($realExe.Replace('/', '\').ToLowerInvariant() -notlike "*\microsoft\windowsapps\*") {
                return $realExe
            }
        }
        Write-Log "Candidato Python no cumple 3.11 x64 ($clean): '$line'"
    } catch {
        Write-Log "Error probando candidato Python ($clean): $($_.Exception.Message)"
    }
    return $null
}

function Find-ValidPython311 {
    $candidates = New-Object System.Collections.Generic.List[string]
    $regRoots = @(
        "HKCU:\SOFTWARE\Python\PythonCore\3.11\InstallPath",
        "HKLM:\SOFTWARE\Python\PythonCore\3.11\InstallPath",
        "HKLM:\SOFTWARE\WOW6432Node\Python\PythonCore\3.11\InstallPath"
    )
    foreach ($rk in $regRoots) {
        try {
            $props = Get-ItemProperty -LiteralPath $rk -ErrorAction SilentlyContinue
            if ($props) {
                if ($props.ExecutablePath) { $candidates.Add([string]$props.ExecutablePath) }
                if ($props.'(default)') { $candidates.Add((Join-Path ([string]$props.'(default)') "python.exe")) }
            }
        } catch { }
    }
    $candidates.Add((Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"))
    $candidates.Add("C:\Program Files\Python311\python.exe")
    $candidates.Add("C:\Python311\python.exe")
    foreach ($cmdName in @("python3.11", "python")) {
        $cmds = Get-Command $cmdName -All -ErrorAction SilentlyContinue
        foreach ($c in $cmds) {
            if ($c.Source) { $candidates.Add([string]$c.Source) }
        }
    }
    $seen = New-Object System.Collections.Generic.HashSet[string]([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($cand in $candidates) {
        if (-not $cand -or -not $seen.Add($cand)) { continue }
        $valid = Test-Python311Candidate -Candidate $cand
        if ($valid) { return $valid }
    }
    return $null
}

function Invoke-ElevatedPrereqs {
    $needVc = -not (Test-VcRedistX64)
    $needWv2 = -not (Test-WebView2)
    Write-Log "ElevatedOnly: needVc=$needVc needWv2=$needWv2"
    if ($needVc) {
        $vcExe = Join-Path $CacheDir "vc_redist.x64.exe"
        if (-not (Test-Path -LiteralPath $vcExe)) {
            Write-Log "ERROR: Falta $vcExe"
            exit 21
        }
        $res = Invoke-HiddenProcess -FilePath $vcExe -Arguments "/install /quiet /norestart" -TimeoutSeconds 0
        Write-Log "vc_redist.x64.exe exit=$($res.ExitCode)"
        if ($res.ExitCode -notin @(0, 3010, 1638)) { exit 21 }
    }
    if ($needWv2) {
        $wvExe = Join-Path $CacheDir "MicrosoftEdgeWebview2Setup.exe"
        if (-not (Test-Path -LiteralPath $wvExe)) {
            Write-Log "ERROR: Falta $wvExe"
            exit 22
        }
        $res = Invoke-HiddenProcess -FilePath $wvExe -Arguments "/silent /install" -TimeoutSeconds 0
        Write-Log "MicrosoftEdgeWebview2Setup.exe exit=$($res.ExitCode)"
        # 0x80040902 == -2147219198 (versión igual o superior ya instalada)
        if ($res.ExitCode -notin @(0, 3010, -2147219198)) { exit 22 }
    }
    exit 0
}

function Get-SavedPythonPath {
    if ($StatusFile) {
        $stateFile = Join-Path (Split-Path -Parent $StatusFile) "python311.path"
        if (Test-Path -LiteralPath $stateFile) {
            $p = (Get-Content -LiteralPath $stateFile -Raw -Encoding UTF8).Trim()
            if ($p -and (Test-Python311Candidate -Candidate $p)) { return $p }
        }
    }
    return (Find-ValidPython311)
}

function Invoke-Step1 {
    Test-Cancelled
    Write-Status 1 "Preparación de archivos" "stop_processes" 10 "running" "Cerrando instancias activas en la carpeta destino..."
    if (-not (Stop-AkaiProcesses -TargetDir $AppDir)) {
        Write-Status 1 "Preparación de archivos" "stop_processes" 10 "failed" "No se pudieron cerrar los procesos activos de A.K.A.I." "PROCESS_STOP_FAILED"
        exit 11
    }
    Write-Status 1 "Preparación de archivos" "marker_and_perms" 18 "running" "Ajustando permisos de edición y marcador de aislamiento..."
    $brainDir = Join-Path $AppDir "src\akai_brain"
    if (-not (Test-Path -LiteralPath $brainDir)) {
        New-Item -ItemType Directory -Path $brainDir -Force | Out-Null
    }
    $marker = Join-Path $brainDir ".git"
    if (Test-Path -LiteralPath $marker -PathType Container) {
        Remove-Item -LiteralPath $marker -Recurse -Force -ErrorAction SilentlyContinue
    }
    [System.IO.File]::WriteAllBytes($marker, [byte[]]@())
    foreach ($sub in @("src", "models", "blueprints", "tools", "assets")) {
        $target = Join-Path $AppDir $sub
        if (Test-Path -LiteralPath $target) { Clear-ReadOnlyTree -Root $target }
    }
    Write-Log "Paso 1 completado: payload editable y src/akai_brain/.git (0 B) verificado."
    Write-Status 1 "Preparación de archivos" "done" 25 "succeeded" "Archivos base listos."
    exit 0
}

function Invoke-Step2 {
    if ($ElevatedOnly) { Invoke-ElevatedPrereqs }
    Test-Cancelled
    $needVc = -not (Test-VcRedistX64)
    $needWv2 = -not (Test-WebView2)
    Write-Log "Paso 2 chequeo: needVc=$needVc needWv2=$needWv2"

    if ($needVc -or $needWv2) {
        Write-Status 2 "Prerrequisitos del sistema" "uac_prereqs" 32 "running" "Instalando componentes nativos (VC++ x64 / WebView2)..."
        $argList = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Step step2 -AppDir `"$AppDir`" -CacheDir `"$CacheDir`" -LogFile `"$LogFile`" -ElevatedOnly"
        try {
            $elev = Start-Process -FilePath "powershell.exe" -ArgumentList $argList -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ErrorAction Stop
        } catch {
            Write-Log "UAC cancelado o rechazado: $($_.Exception.Message)"
            Write-Status 2 "Prerrequisitos del sistema" "uac_prereqs" 32 "failed" "Se canceló la autorización de administrador requerida para los componentes del sistema." "UAC_CANCELLED" $_.Exception.Message
            exit 20
        }
        if ($elev.ExitCode -ne 0) {
            $code = [int]$elev.ExitCode
            $errKey = if ($code -eq 22) { "WEBVIEW2_NETWORK_ERROR" } else { "VCREDIST_FAILED" }
            $msg = if ($code -eq 22) { "No se pudo instalar WebView2 Runtime. Verifica tu conexión a internet e inténtalo de nuevo." } else { "Falló la instalación de Visual C++ Redistributable x64 (código $code)." }
            Write-Status 2 "Prerrequisitos del sistema" "uac_prereqs" 35 "failed" $msg $errKey "ExitCode=$code"
            exit $code
        }
    }

    Test-Cancelled
    Write-Status 2 "Prerrequisitos del sistema" "python_detect" 40 "running" "Verificando Python 3.11 (64-bit)..."
    $pyExe = Find-ValidPython311
    if (-not $pyExe) {
        Write-Status 2 "Prerrequisitos del sistema" "python_install" 43 "running" "Instalando Python 3.11.9 en el instalador oficial (el asistente continuará automáticamente al finalizar)..."
        $pyInstaller = Join-Path $CacheDir "python-3.11.9-amd64.exe"
        if (-not (Test-Path -LiteralPath $pyInstaller)) {
            Write-Status 2 "Prerrequisitos del sistema" "python_install" 43 "failed" "No se encontró el instalador embebido de Python 3.11.9." "PYTHON_INSTALL_FAILED" "Archivo esperado no encontrado: $pyInstaller"
            exit 23
        }
        $targetDir = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311"
        $pyArgList = @("/passive", "InstallAllUsers=0", "PrependPath=1", "Include_test=0", "Include_doc=0")
        Write-Log "Lanzando instalador oficial visible de Python 3.11.9: $pyInstaller $($pyArgList -join ' ')"
        $pyProc = $null
        $pyExit = 1
        try {
            $pyProc = Start-Process -FilePath $pyInstaller -ArgumentList $pyArgList -PassThru -ErrorAction Stop
            $null = $pyProc.Handle
            while (-not $pyProc.HasExited) {
                if ($CancelFile -and (Test-Path -LiteralPath $CancelFile)) {
                    Write-Log "Cancelación detectada durante instalador de Python (PID=$($pyProc.Id))"
                    Stop-ProcessTree -RootPid $pyProc.Id
                    Write-Status 2 "Prerrequisitos del sistema" "python_install" 45 "failed" "Instalación cancelada por el usuario." "USER_CANCELLED"
                    exit 130
                }
                Start-Sleep -Milliseconds 250
            }
            $pyProc.WaitForExit()
            $pyExit = [int]$pyProc.ExitCode
        } catch {
            Write-Log "Excepción lanzando instalador de Python: $($_.Exception.Message)"
            Write-Status 2 "Prerrequisitos del sistema" "python_install" 45 "failed" "No se pudo abrir el instalador oficial de Python 3.11.9." "PYTHON_INSTALL_FAILED" $_.Exception.Message
            exit 23
        } finally {
            if ($pyProc) { $pyProc.Dispose() }
        }
        Write-Log "Python 3.11.9 installer exit=$pyExit"
        if ($pyExit -notin @(0, 3010)) {
            $pyMsg = "El instalador oficial de Python 3.11.9 finalizó con código $pyExit. Si se cerró antes de terminar, pulsa Reintentar paso."
            Write-Status 2 "Prerrequisitos del sistema" "python_install" 45 "failed" $pyMsg "PYTHON_INSTALL_FAILED" $pyMsg
            exit 23
        }
        $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
        $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
        $env:Path = "$machinePath;$userPath"
        $pyExe = Test-Python311Candidate -Candidate (Join-Path $targetDir "python.exe")
        if (-not $pyExe) { $pyExe = Find-ValidPython311 }
        if (-not $pyExe) {
            $diagMsg = "Python 3.11.9 terminó (código $pyExit), pero no se encontró un ejecutable 3.11 x64 válido en '$targetDir' ni en el Registro/PATH. Revisa el registro de instalación."
            Write-Log "ERROR: $diagMsg"
            Write-Status 2 "Prerrequisitos del sistema" "python_install" 45 "failed" $diagMsg "PYTHON_INSTALL_FAILED" $diagMsg
            exit 23
        }
    }

    if ($StatusFile) {
        $stateFile = Join-Path (Split-Path -Parent $StatusFile) "python311.path"
        [System.IO.File]::WriteAllText($stateFile, $pyExe, $UTF8NoBom)
    }
    Write-Log "Paso 2 completado: Python válido=$pyExe"
    Write-Status 2 "Prerrequisitos del sistema" "done" 50 "succeeded" "Prerrequisitos listos."
    exit 0
}

function Invoke-Step3 {
    Test-Cancelled
    $env:PYTHONUTF8 = "1"
    $env:PYTHONIOENCODING = "utf-8"
    $pyBase = Get-SavedPythonPath
    if (-not $pyBase) {
        Write-Status 3 "Entorno virtual y dependencias" "venv" 52 "failed" "No se encontró Python 3.11 (64-bit) válido." "VENV_CREATE_FAILED"
        exit 30
    }

    $venvDir = Join-Path $AppDir ".venv"
    $venvPy = Join-Path $venvDir "Scripts\python.exe"
    $reuseVenv = $false
    if (Test-Path -LiteralPath $venvPy) {
        $chk = Invoke-HiddenProcess -FilePath $venvPy -Arguments "-c `"import sys,struct,pip; assert sys.version_info[:2]==(3,11) and struct.calcsize('P')*8==64`"" -TimeoutSeconds 30
        if ($chk.ExitCode -eq 0) { $reuseVenv = $true }
    }

    if ($reuseVenv) {
        Write-Log "Reutilizando .venv existente válido en $venvDir"
        Write-Status 3 "Entorno virtual y dependencias" "venv" 55 "running" "Reutilizando entorno virtual existente..."
    } else {
        Write-Status 3 "Entorno virtual y dependencias" "venv" 55 "running" "Creando entorno virtual (.venv)..."
        if (Test-Path -LiteralPath $venvDir) {
            Clear-ReadOnlyTree -Root $venvDir
            Remove-Item -LiteralPath $venvDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        $mk = Invoke-HiddenProcess -FilePath $pyBase -Arguments "-m venv `"$venvDir`"" -WorkingDirectory $AppDir -TimeoutSeconds 0
        if ($mk.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $venvPy)) {
            Write-Log "ERROR creando .venv: $($mk.StdErr)"
            Write-Status 3 "Entorno virtual y dependencias" "venv" 55 "failed" "No se pudo crear el entorno virtual (.venv)." "VENV_CREATE_FAILED" $mk.StdErr
            exit 30
        }
    }

    Test-Cancelled
    Write-Status 3 "Entorno virtual y dependencias" "pip_install" 62 "running" "Instalando dependencias de Python..."
    $reqPath = Join-Path $AppDir "requirements.txt"
    $pipArgs = "-m pip install --disable-pip-version-check --no-input --timeout 60 --retries 2 -r `"$reqPath`""
    $pipRes = Invoke-HiddenProcess -FilePath $venvPy -Arguments $pipArgs -WorkingDirectory $AppDir -TimeoutSeconds 0 -StepName "Entorno virtual y dependencias" -StepNum 3 -Substep "pip_install" -Percent 65 -ProgressMessage "Instalando dependencias de Python..."
    Write-Log "pip install exit=$($pipRes.ExitCode)"
    if ($pipRes.ExitCode -ne 0) {
        $detail = ($pipRes.StdErr + "`n" + $pipRes.StdOut).Trim()
        Write-Log "ERROR pip: $detail"
        Write-Status 3 "Entorno virtual y dependencias" "pip_install" 65 "failed" "No se pudieron instalar las dependencias. Verifica tu conexión a internet e inténtalo de nuevo." "PIP_INSTALL_FAILED" $detail
        exit 31
    }

    Test-Cancelled
    $helperPy = Join-Path $HelperDir "provision_helper.py"
    Write-Status 3 "Entorno virtual y dependencias" "oww_models" 72 "running" "Descargando modelos base de voz (OpenWakeWord)..."
    $owwArgs = "`"$helperPy`" download-oww --status-file `"$StatusFile`" --cancel-file `"$CancelFile`" --timeout 60"
    $owwRes = Invoke-HiddenProcess -FilePath $venvPy -Arguments $owwArgs -WorkingDirectory $AppDir -TimeoutSeconds 0
    Write-Log "download-oww exit=$($owwRes.ExitCode) out=$($owwRes.StdOut.Trim())"
    if ($owwRes.ExitCode -eq 130) { exit 130 }
    if ($owwRes.ExitCode -ne 0) {
        Write-Status 3 "Entorno virtual y dependencias" "oww_models" 75 "failed" "No se pudieron descargar los modelos base de OpenWakeWord. Verifica tu conexión a internet e inténtalo de nuevo." "OWW_DOWNLOAD_FAILED" $owwRes.StdErr
        exit 32
    }

    Write-Status 3 "Entorno virtual y dependencias" "verify_deps" 78 "running" "Verificando paquetes críticos..."
    $verRes = Invoke-HiddenProcess -FilePath $venvPy -Arguments "`"$helperPy`" verify-deps --packages $RequiredPackages" -WorkingDirectory $AppDir -TimeoutSeconds 120
    Write-Log "verify-deps exit=$($verRes.ExitCode) out=$($verRes.StdOut.Trim())"
    if ($verRes.ExitCode -ne 0) {
        Write-Status 3 "Entorno virtual y dependencias" "verify_deps" 78 "failed" "Faltan paquetes críticos después de la instalación." "DEPS_VERIFY_FAILED" $verRes.StdOut
        exit 33
    }

    Write-Status 3 "Entorno virtual y dependencias" "done" 80 "succeeded" "Entorno virtual y dependencias listos."
    exit 0
}

function Invoke-Step4 {
    Test-Cancelled
    $env:PYTHONUTF8 = "1"
    $env:PYTHONIOENCODING = "utf-8"
    $venvPy = Join-Path $AppDir ".venv\Scripts\python.exe"
    $setupScript = Join-Path $AppDir "tools\setup_system_integration.py"
    Write-Status 4 "Integración con Windows" "shortcuts" 86 "running" "Registrando Menú Inicio, Startup e iconografía..."
    $intRes = Invoke-HiddenProcess -FilePath $venvPy -Arguments "`"$setupScript`"" -WorkingDirectory $AppDir -TimeoutSeconds 0
    Write-Log "setup_system_integration.py exit=$($intRes.ExitCode)"
    if ($intRes.ExitCode -ne 0) {
        Write-Log "ERROR integración: $($intRes.StdErr)"
        Write-Status 4 "Integración con Windows" "shortcuts" 86 "failed" "Falló la creación de accesos directos e iconografía." "INTEGRATION_FAILED" $intRes.StdErr
        exit 40
    }
    $startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Akai.lnk"
    $startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk"
    if (-not (Test-Path -LiteralPath $startMenu) -or -not (Test-Path -LiteralPath $startup)) {
        Write-Status 4 "Integración con Windows" "shortcuts" 88 "failed" "No se crearon los accesos directos esperados en Menú Inicio / Startup." "INTEGRATION_FAILED"
        exit 40
    }

    if ($LinkGit) {
        Test-Cancelled
        Write-Status 4 "Integración con Windows" "git_link" 94 "running" "Vinculando repositorio Git remoto (HTTPS, main)..."
        $gitCmd = Get-Command git -ErrorAction SilentlyContinue
        if (-not $gitCmd) {
            Write-Log "Git no está instalado; se omite vinculación sin bloquear."
            Write-Status 4 "Integración con Windows" "git_link" 100 "warning" "Instalación completada. Git no está instalado en este equipo; podrás vincularlo más adelante si deseas usar git pull." "GIT_NOT_INSTALLED"
            exit 0
        }
        $gitExe = $gitCmd.Source
        $gitDir = Join-Path $AppDir ".git"
        if (-not (Test-Path -LiteralPath $gitDir)) {
            $initRes = Invoke-HiddenProcess -FilePath $gitExe -Arguments "-C `"$AppDir`" init -b main" -WorkingDirectory $AppDir -TimeoutSeconds 60
            Write-Log "git init -b main -> exit=$($initRes.ExitCode)"
            if ($initRes.ExitCode -ne 0) {
                $fb1 = Invoke-HiddenProcess -FilePath $gitExe -Arguments "-C `"$AppDir`" init" -TimeoutSeconds 60
                $fb2 = Invoke-HiddenProcess -FilePath $gitExe -Arguments "-C `"$AppDir`" checkout -B main" -TimeoutSeconds 60
                if ($fb1.ExitCode -ne 0 -or $fb2.ExitCode -ne 0) {
                    Write-Status 4 "Integración con Windows" "git_link" 94 "failed" "No se pudo inicializar el repositorio Git local." "GIT_LINK_FAILED" $initRes.StdErr
                    exit 41
                }
            }
        }
        $cfgRes = Invoke-HiddenProcess -FilePath $gitExe -Arguments "-C `"$AppDir`" config --local core.longpaths true" -WorkingDirectory $AppDir -TimeoutSeconds 60
        Write-Log "git config core.longpaths -> exit=$($cfgRes.ExitCode)"
        $hasOrigin = Invoke-HiddenProcess -FilePath $gitExe -Arguments "-C `"$AppDir`" remote get-url origin" -WorkingDirectory $AppDir -TimeoutSeconds 60
        $remoteArg = if ($hasOrigin.ExitCode -eq 0) {
            "-C `"$AppDir`" remote set-url origin $GitRepoUrl"
        } else {
            "-C `"$AppDir`" remote add origin $GitRepoUrl"
        }
        $cmds = @(
            $remoteArg,
            "-C `"$AppDir`" fetch --depth 1 origin main",
            "-C `"$AppDir`" reset --mixed origin/main",
            "-C `"$AppDir`" branch -M main",
            "-C `"$AppDir`" branch --set-upstream-to=origin/main main",
            "-C `"$AppDir`" check-ignore -q src/akai_brain/.git"
        )
        foreach ($ga in $cmds) {
            $gr = Invoke-HiddenProcess -FilePath $gitExe -Arguments $ga -WorkingDirectory $AppDir -TimeoutSeconds 0
            Write-Log "git $ga -> exit=$($gr.ExitCode)"
            if ($gr.ExitCode -ne 0) {
                Write-Status 4 "Integración con Windows" "git_link" 94 "failed" "No se pudo vincular el repositorio Git remoto." "GIT_LINK_FAILED" $gr.StdErr
                exit 41
            }
        }
    }

    Write-Log "Paso 4 completado con éxito."
    Write-Status 4 "Integración con Windows" "done" 100 "succeeded" "A.K.A.I. OS Assistant está listo para iniciar."
    exit 0
}

function Invoke-RollbackFresh {
    Write-Log "Rollback de instalación limpia cancelada en '$AppDir'."
    [void](Stop-AkaiProcesses -TargetDir $AppDir)
    $shortcuts = @(
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Akai.lnk"),
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk")
    )
    foreach ($lnk in $shortcuts) {
        if (Test-Path -LiteralPath $lnk) {
            Remove-Item -LiteralPath $lnk -Force -ErrorAction SilentlyContinue
        }
    }
    $uninstKeys = @(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{A7C9E210-4D3B-4F8A-9C1E-6F2B8E5D0A38}_is1",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{A7C9E210-4D3B-4F8A-9C1E-6F2B8E5D0A38}_is1",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\{A7C9E210-4D3B-4F8A-9C1E-6F2B8E5D0A38}_is1"
    )
    foreach ($rk in $uninstKeys) {
        if (Test-Path -LiteralPath $rk) {
            Remove-Item -LiteralPath $rk -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    if (Test-Path -LiteralPath $AppDir) {
        Clear-ReadOnlyTree -Root $AppDir
        Remove-Item -LiteralPath $AppDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    exit 0
}

switch ($Step) {
    "check-dir" {
        if (Test-DirWritable -TargetDir $AppDir) { exit 0 } else { exit 10 }
    }
    "stop-processes" {
        if (Stop-AkaiProcesses -TargetDir $AppDir) { exit 0 } else { exit 11 }
    }
    "rollback-fresh" { Invoke-RollbackFresh }
    "step1" { Invoke-Step1 }
    "step2" { Invoke-Step2 }
    "step3" { Invoke-Step3 }
    "step4" { Invoke-Step4 }
}
