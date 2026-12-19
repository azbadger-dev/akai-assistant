# A.K.A.I. OS Assistant - Helper de desinstalación segura (Spec 038)
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$AppDir,

    [Parameter(Mandatory = $true)]
    [ValidateSet("stop-only", "keep", "purge")]
    [string]$Mode,

    [string]$LogFile = ""
)

$ErrorActionPreference = "Stop"
$UTF8NoBom = New-Object System.Text.UTF8Encoding($false)

# Sincronizado exactamente con installer/payload_manifest.py -> PERSONAL_DATA_PATTERNS
$PERSONAL_DATA_PATTERNS = @(
    ".env",
    "config.json",
    "USER.md",
    "src/akai_brain/long_term_memory.json",
    "src/akai_brain/long_term_memory.json.bak",
    "src/akai_brain/last_session_context.json",
    "src/akai_brain/fast_path_config.json",
    "src/akai_brain/fast_path_config.json.bak",
    "src/akai_brain/lighting_*.json",
    "src/akai_brain/tuya_devices.json",
    "src/akai_brain/tuya_devices.json.bak",
    "src/akai_brain/tinytuya.json",
    "src/akai_brain/devices.json",
    "src/akai_brain/mcp_config.json"
)

function Write-Log {
    param([string]$Message)
    if (-not $LogFile) { return }
    try {
        $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        $parent = Split-Path -Parent $LogFile
        if ($parent -and -not (Test-Path -LiteralPath $parent)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
        [System.IO.File]::AppendAllText($LogFile, "[$stamp] $Message`r`n", $UTF8NoBom)
    } catch { }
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
        Write-Log "No hay procesos activos vinculados a '$TargetDir'."
        return $true
    }
    Write-Log "Cerrando procesos de A.K.A.I.: $($pids -join ', ')"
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

function Invoke-ShellNotify {
    try {
        if (-not ("AkaiShellHelper" -as [type])) {
            Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class AkaiShellHelper {
    [DllImport("shell32.dll")]
    public static extern void SHChangeNotify(int wEventId, int uFlags, IntPtr dwItem1, IntPtr dwItem2);
}
"@ -ErrorAction SilentlyContinue
        }
        [AkaiShellHelper]::SHChangeNotify(0x08000000, 0x0000, [IntPtr]::Zero, [IntPtr]::Zero)
    } catch { }
}

function Remove-Shortcuts {
    $targets = @(
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Akai.lnk"),
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup\Akai.lnk")
    )
    foreach ($lnk in $targets) {
        if (Test-Path -LiteralPath $lnk) {
            try {
                Remove-Item -LiteralPath $lnk -Force -ErrorAction Stop
                Write-Log "Acceso directo eliminado: $lnk"
            } catch {
                Write-Log "Aviso eliminando '$lnk': $($_.Exception.Message)"
            }
        }
    }
    Invoke-ShellNotify
}

function Clear-ReadOnlyAttr {
    param([string]$Path)
    try {
        $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
        if ($item) {
            $ro = [System.IO.FileAttributes]::ReadOnly
            if ($item.Attributes -band $ro) {
                $item.Attributes = $item.Attributes -band (-bnot $ro)
            }
        }
    } catch { }
}

function Test-IsPersonalData {
    param([string]$RelPosix)
    foreach ($pattern in $PERSONAL_DATA_PATTERNS) {
        if ($RelPosix -like $pattern) { return $true }
    }
    return $false
}

function Remove-EmptyDirsBottomUp {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root)) { return }
    $dirs = Get-ChildItem -LiteralPath $Root -Directory -Recurse -Force -ErrorAction SilentlyContinue |
        Sort-Object { $_.FullName.Length } -Descending
    foreach ($d in $dirs) {
        try {
            $hasItems = Get-ChildItem -LiteralPath $d.FullName -Force -ErrorAction SilentlyContinue | Select-Object -First 1
            if (-not $hasItems) {
                Clear-ReadOnlyAttr -Path $d.FullName
                Remove-Item -LiteralPath $d.FullName -Force -ErrorAction Stop
            }
        } catch { }
    }
    try {
        $rootHas = Get-ChildItem -LiteralPath $Root -Force -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $rootHas) {
            Clear-ReadOnlyAttr -Path $Root
            Remove-Item -LiteralPath $Root -Force -ErrorAction Stop
        }
    } catch { }
}

function Invoke-KeepUninstall {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root)) { return $true }
    $fullRoot = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    $hadError = $false
    $files = Get-ChildItem -LiteralPath $fullRoot -File -Recurse -Force -ErrorAction SilentlyContinue
    foreach ($f in $files) {
        $rel = $f.FullName.Substring($fullRoot.Length).TrimStart('\').Replace('\', '/')
        if (Test-IsPersonalData -RelPosix $rel) {
            Write-Log "Conservando dato personal: $rel"
            continue
        }
        try {
            Clear-ReadOnlyAttr -Path $f.FullName
            Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop
        } catch {
            Write-Log "ERROR eliminando '$($f.FullName)': $($_.Exception.Message)"
            $hadError = $true
        }
    }
    Remove-EmptyDirsBottomUp -Root $fullRoot
    return (-not $hadError)
}

function Invoke-PurgeUninstall {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root)) { return $true }
    Get-ChildItem -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
        Clear-ReadOnlyAttr -Path $_.FullName
    }
    Clear-ReadOnlyAttr -Path $Root
    try {
        Remove-Item -LiteralPath $Root -Recurse -Force -ErrorAction Stop
        return $true
    } catch {
        Write-Log "ERROR borrando '$Root': $($_.Exception.Message)"
        return $false
    }
}

$resolvedApp = [System.IO.Path]::GetFullPath($AppDir)
if (-not (Stop-AkaiProcesses -TargetDir $resolvedApp)) {
    exit 11
}

if ($Mode -eq "stop-only") {
    exit 0
}

Remove-Shortcuts

if ($Mode -eq "keep") {
    $ok = Invoke-KeepUninstall -Root $resolvedApp
} else {
    $ok = Invoke-PurgeUninstall -Root $resolvedApp
}

if (-not $ok) { exit 12 }
exit 0
