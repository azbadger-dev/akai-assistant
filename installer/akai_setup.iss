; ============================================================================
; A.K.A.I. OS Assistant — Setup Wizard Nativo Inno Setup 6 (Spec 038)
; ============================================================================
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#ifndef RepoRoot
  #define RepoRoot ".."
#endif
#ifndef StagingDir
  #define StagingDir "build\staging"
#endif
#ifndef CacheDir
  #define CacheDir "cache"
#endif
#ifndef HelpersDir
  #define HelpersDir "scripts"
#endif
#ifndef OutputDir
  #define OutputDir "dist"
#endif
#ifndef OutputBaseName
  #define OutputBaseName "Akai-Setup"
#endif

[Setup]
AppId={{A7C9E210-4D3B-4F8A-9C1E-6F2B8E5D0A38}
AppName=A.K.A.I. OS Assistant
AppVersion={#MyAppVersion}
AppPublisher=azbadger-dev
AppPublisherURL=https://github.com/azbadger-dev/akai-assistant
AppSupportURL=https://github.com/azbadger-dev/akai-assistant/issues
AppUpdatesURL=https://github.com/azbadger-dev/akai-assistant/releases
DefaultDirName={localappdata}\Akai
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBaseName}
SetupIconFile={#RepoRoot}\assets\akai_setup.ico
UninstallDisplayIcon={app}\assets\akai.ico
UninstallDisplayName=A.K.A.I. OS Assistant
UninstallFilesDir={app}\uninstall
Compression=zip
SolidCompression=no
WizardStyle=modern
CloseApplications=no
RestartApplications=no
UsePreviousAppDir=yes
VersionInfoCompany=azbadger-dev
VersionInfoProductName=A.K.A.I. OS Assistant
VersionInfoDescription=Instalador oficial de A.K.A.I. OS Assistant
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductVersion={#MyAppVersion}.0
VersionInfoTextVersion={#MyAppVersion}
VersionInfoCopyright=Copyright (c) 2026 azbadger-dev
VersionInfoOriginalFileName=Akai-Setup.exe

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
; Payload limpio y editable (sin secretos, datos personales ni .venv)
Source: "{#StagingDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Runtimes embebidos (extraídos solo si el Paso 2 detecta que faltan)
Source: "{#CacheDir}\python-3.11.9-amd64.exe"; Flags: dontcopy
Source: "{#CacheDir}\vc_redist.x64.exe"; Flags: dontcopy
Source: "{#CacheDir}\MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

; Helpers temporales (no contaminan {app})
Source: "{#HelpersDir}\provision_akai.ps1"; Flags: dontcopy
Source: "{#HelpersDir}\provision_helper.py"; Flags: dontcopy

; Helper de desinstalación persistente en {app}\uninstall\
Source: "{#HelpersDir}\uninstall_akai.ps1"; DestDir: "{app}\uninstall"; Flags: ignoreversion

[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\src\backend\core.py"""; WorkingDir: "{app}"; Description: "Iniciar A.K.A.I. al finalizar"; Flags: nowait postinstall skipifsilent runhidden; Check: WasProvisionSucceeded

[Code]
const
  CREATE_NO_WINDOW = $08000000;
  STARTF_USESHOWWINDOW = $00000001;
  WAIT_TIMEOUT = $00000102;
  ERROR_CANCELLED = 1223;
  SEE_MASK_NOCLOSEPROCESS = $00000040;
  PM_REMOVE = 1;
  WEBVIEW2_ALREADY_NEWER = -2147219198; { 0x80040902 }

type
  TStartupInfo = record
    cb: Cardinal;
    lpReserved: Cardinal;
    lpDesktop: Cardinal;
    lpTitle: Cardinal;
    dwX: Cardinal;
    dwY: Cardinal;
    dwXSize: Cardinal;
    dwYSize: Cardinal;
    dwXCountChars: Cardinal;
    dwYCountChars: Cardinal;
    dwFillAttribute: Cardinal;
    dwFlags: Cardinal;
    wShowWindow: Word;
    cbReserved2: Word;
    lpReserved2: Cardinal;
    hStdInput: Cardinal;
    hStdOutput: Cardinal;
    hStdError: Cardinal;
  end;

  TProcessInformation = record
    hProcess: Cardinal;
    hThread: Cardinal;
    dwProcessId: Cardinal;
    dwThreadId: Cardinal;
  end;

  TShellExecuteInfoW = record
    cbSize: Cardinal;
    fMask: Cardinal;
    hwnd: Cardinal;
    lpVerb: String;
    lpFile: String;
    lpParameters: String;
    lpDirectory: String;
    nShow: Integer;
    hInstApp: Cardinal;
    lpIDList: Cardinal;
    lpClass: Cardinal;
    hkeyClass: Cardinal;
    dwHotKey: Cardinal;
    hIcon: Cardinal;
    hProcess: Cardinal;
  end;

  TMsg = record
    hwnd: Cardinal;
    message: Cardinal;
    wParam: Cardinal;
    lParam: Cardinal;
    time: Cardinal;
    ptX: LongInt;
    ptY: LongInt;
  end;

function CreateProcessW(
  lpApplicationName: Cardinal;
  lpCommandLine: String;
  lpProcessAttributes: Cardinal;
  lpThreadAttributes: Cardinal;
  bInheritHandles: Boolean;
  dwCreationFlags: Cardinal;
  lpEnvironment: Cardinal;
  lpCurrentDirectory: String;
  var lpStartupInfo: TStartupInfo;
  var lpProcessInformation: TProcessInformation
): Boolean;
external 'CreateProcessW@kernel32.dll stdcall';

function WaitForSingleObject(hHandle: Cardinal; dwMilliseconds: Cardinal): Cardinal;
external 'WaitForSingleObject@kernel32.dll stdcall';

function GetExitCodeProcess(hProcess: Cardinal; var lpExitCode: Cardinal): Boolean;
external 'GetExitCodeProcess@kernel32.dll stdcall';

function TerminateProcess(hProcess: Cardinal; uExitCode: Cardinal): Boolean;
external 'TerminateProcess@kernel32.dll stdcall';

function CloseHandle(hObject: Cardinal): Boolean;
external 'CloseHandle@kernel32.dll stdcall';

function ShellExecuteExW(var pExecInfo: TShellExecuteInfoW): Boolean;
external 'ShellExecuteExW@shell32.dll stdcall';

function PeekMessageW(var lpMsg: TMsg; hWnd: Cardinal; wMsgFilterMin, wMsgFilterMax, wRemoveMsg: Cardinal): Boolean;
external 'PeekMessageW@user32.dll stdcall';

function TranslateMessage(const lpMsg: TMsg): Boolean;
external 'TranslateMessage@user32.dll stdcall';

function DispatchMessageW(const lpMsg: TMsg): LongInt;
external 'DispatchMessageW@user32.dll stdcall';

var
  GitOptionsPage: TWizardPage;
  GitCheckBox: TNewCheckBox;
  GitStatusLabel: TNewStaticText;

  ProvisionPage: TWizardPage;
  StepLabels: array[1..4] of TNewStaticText;
  ProgressBar: TNewProgressBar;
  StatusLabel: TNewStaticText;
  DetailMemo: TNewMemo;
  RetryButton: TNewButton;
  OpenLogButton: TNewButton;

  SessionDir: String;
  SessionId: String;
  HelperDir: String;
  PrereqCacheDir: String;
  StatusFilePath: String;
  LogFilePath: String;
  CancelFilePath: String;
  LastErrorDetail: String;

  CurrentStepNum: Integer;
  IsProvisioning: Boolean;
  ProvisionSucceeded: Boolean;
  ProvisionFailed: Boolean;
  CancelRequested: Boolean;
  IsFreshInstall: Boolean;
  AllowSilentClose: Boolean;
  HelpersExtracted: Boolean;
  PrereqsExtracted: Boolean;

  UninstallMode: String;
  UninstallTempScript: String;
  UninstallLogPath: String;

procedure PumpMessages;
var
  Msg: TMsg;
begin
  while PeekMessageW(Msg, 0, 0, 0, PM_REMOVE) do
  begin
    TranslateMessage(Msg);
    DispatchMessageW(Msg);
  end;
end;

function StripTrailingSlash(S: String): String;
begin
  Result := S;
  while (Length(Result) > 3) and (Copy(Result, Length(Result), 1) = '\') do
    Delete(Result, Length(Result), 1);
end;

function PowerShellExePath: String;
begin
  Result := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  if not FileExists(Result) then
    Result := 'powershell.exe';
end;

function HasGitInstalled: Boolean;
var
  Found: String;
begin
  Found := FileSearch('git.exe', GetEnv('PATH'));
  Result := (Found <> '') or
    FileExists(ExpandConstant('{pf}\Git\cmd\git.exe')) or
    FileExists(ExpandConstant('{pf32}\Git\cmd\git.exe')) or
    FileExists(ExpandConstant('{localappdata}\Programs\Git\cmd\git.exe'));
end;

function ExtractJsonString(JsonText, KeyName: String): String;
var
  Token, Rest: String;
  P, I, HexCode: Integer;
  Ch: Char;
  Escaped: Boolean;
begin
  Result := '';
  Token := '"' + KeyName + '"';
  P := Pos(Token, JsonText);
  if P = 0 then Exit;
  Rest := Copy(JsonText, P + Length(Token), Length(JsonText));
  P := Pos(':', Rest);
  if P = 0 then Exit;
  Rest := Trim(Copy(Rest, P + 1, Length(Rest)));
  if (Length(Rest) = 0) or (Rest[1] <> '"') then Exit;
  Escaped := False;
  I := 2;
  while I <= Length(Rest) do
  begin
    Ch := Rest[I];
    if Escaped then
    begin
      if Ch = 'n' then Result := Result + #13#10
      else if Ch = 't' then Result := Result + #9
      else if Ch = 'r' then Result := Result + #13
      else if Ch = 'u' then
      begin
        if I + 4 <= Length(Rest) then
        begin
          HexCode := StrToIntDef('$' + Copy(Rest, I + 1, 4), -1);
          if HexCode >= 0 then
          begin
            Result := Result + Chr(HexCode);
            I := I + 4;
          end;
        end;
      end
      else Result := Result + Ch;
      Escaped := False;
    end
    else if Ch = '\' then
      Escaped := True
    else if Ch = '"' then
      Exit
    else
      Result := Result + Ch;
    I := I + 1;
  end;
end;

function ExtractJsonInt(JsonText, KeyName: String; DefaultVal: Integer): Integer;
var
  Token, Rest, NumStr: String;
  P, I: Integer;
  Ch: Char;
begin
  Result := DefaultVal;
  Token := '"' + KeyName + '"';
  P := Pos(Token, JsonText);
  if P = 0 then Exit;
  Rest := Copy(JsonText, P + Length(Token), Length(JsonText));
  P := Pos(':', Rest);
  if P = 0 then Exit;
  Rest := Trim(Copy(Rest, P + 1, Length(Rest)));
  NumStr := '';
  for I := 1 to Length(Rest) do
  begin
    Ch := Rest[I];
    if ((Ch >= '0') and (Ch <= '9')) or ((I = 1) and (Ch = '-')) then
      NumStr := NumStr + Ch
    else
      Break;
  end;
  if NumStr <> '' then
    Result := StrToIntDef(NumStr, DefaultVal);
end;

procedure UpdateStepUI(StepNum: Integer; StateStr, MsgStr: String);
var
  I: Integer;
  Prefix: String;
  BaseName: array[1..4] of String;
begin
  BaseName[1] := 'Paso 1: Preparación de archivos base y marcador de aislamiento';
  BaseName[2] := 'Paso 2: Prerrequisitos nativos (VC++ x64, WebView2, Python 3.11.9)';
  BaseName[3] := 'Paso 3: Entorno virtual (.venv), dependencias y modelos de voz';
  BaseName[4] := 'Paso 4: Integración con Windows y vinculación Git opcional';

  for I := 1 to 4 do
  begin
    if I < StepNum then
      Prefix := '[OK] '
    else if I = StepNum then
    begin
      if StateStr = 'succeeded' then Prefix := '[OK] '
      else if StateStr = 'warning' then Prefix := '[!] '
      else if StateStr = 'failed' then Prefix := '[X] '
      else Prefix := '[>] ';
    end
    else
      Prefix := '[ ] ';
    StepLabels[I].Caption := Prefix + BaseName[I];
  end;
  if MsgStr <> '' then
    StatusLabel.Caption := MsgStr;
end;

function ReadLogTail(FileName: String; MaxLines: Integer): String;
var
  Lines: TArrayOfString;
  StartIdx, I, Count: Integer;
  Raw: AnsiString;
  TextUtf8: String;
  NonEmpty: TArrayOfString;
begin
  Result := '';
  if (FileName = '') or (not FileExists(FileName)) then Exit;
  if not LoadStringFromFile(FileName, Raw) then Exit;
  TextUtf8 := UTF8Decode(Raw);
  StringChangeEx(TextUtf8, #13#10, #10, True);
  StringChangeEx(TextUtf8, #13, #10, True);
  Count := 0;
  SetArrayLength(Lines, 0);
  while Length(TextUtf8) > 0 do
  begin
    I := Pos(#10, TextUtf8);
    SetArrayLength(Lines, Count + 1);
    if I = 0 then
    begin
      Lines[Count] := Trim(TextUtf8);
      TextUtf8 := '';
    end
    else
    begin
      Lines[Count] := Trim(Copy(TextUtf8, 1, I - 1));
      TextUtf8 := Copy(TextUtf8, I + 1, Length(TextUtf8));
    end;
    Count := Count + 1;
  end;
  SetArrayLength(NonEmpty, 0);
  Count := 0;
  for I := 0 to GetArrayLength(Lines) - 1 do
  begin
    if Lines[I] <> '' then
    begin
      SetArrayLength(NonEmpty, Count + 1);
      NonEmpty[Count] := Lines[I];
      Count := Count + 1;
    end;
  end;
  if Count = 0 then Exit;
  StartIdx := Count - MaxLines;
  if StartIdx < 0 then StartIdx := 0;
  for I := StartIdx to Count - 1 do
  begin
    if Result <> '' then Result := Result + #13#10;
    Result := Result + NonEmpty[I];
  end;
end;

procedure OpenLogButtonClick(Sender: TObject);
var
  ErrCode: Integer;
begin
  if (LogFilePath <> '') and FileExists(LogFilePath) then
    ShellExec('open', 'notepad.exe', '"' + LogFilePath + '"', '', SW_SHOWNORMAL, ewNoWait, ErrCode)
  else
    MsgBox('El archivo de registro aún no existe:' + #13#10 + LogFilePath, mbInformation, MB_OK);
end;

procedure PollProgressFile(FallbackStep: Integer);
var
  Raw: AnsiString;
  TextUtf8, StateStr, MsgStr, TailStr, ErrStr, LogTail: String;
  Pct, StepRead: Integer;
begin
  if (StatusFilePath = '') or (not FileExists(StatusFilePath)) then Exit;
  if not LoadStringFromFile(StatusFilePath, Raw) then Exit;
  TextUtf8 := UTF8Decode(Raw);
  StepRead := ExtractJsonInt(TextUtf8, 'step', FallbackStep);
  if (StepRead < 1) or (StepRead > 4) then StepRead := FallbackStep;
  Pct := ExtractJsonInt(TextUtf8, 'percent', ProgressBar.Position);
  if (Pct >= 0) and (Pct <= 100) then
    ProgressBar.Position := Pct;
  StateStr := ExtractJsonString(TextUtf8, 'state');
  MsgStr := ExtractJsonString(TextUtf8, 'message');
  TailStr := ExtractJsonString(TextUtf8, 'log_tail');
  ErrStr := ExtractJsonString(TextUtf8, 'error_detail');
  if ErrStr <> '' then LastErrorDetail := ErrStr;
  UpdateStepUI(StepRead, StateStr, MsgStr);
  LogTail := ReadLogTail(LogFilePath, 10);
  if LogTail <> '' then
    DetailMemo.Text := LogTail
  else if (ErrStr <> '') and (StateStr = 'failed') then
    DetailMemo.Text := ErrStr
  else if TailStr <> '' then
    DetailMemo.Text := TailStr;
end;

function RunHiddenProcess(CmdLine, WorkDir: String; PollProgress: Boolean; StepNum: Integer; var ExitCode: Cardinal): Boolean;
var
  SI: TStartupInfo;
  PI: TProcessInformation;
  WaitRes: Cardinal;
  CancelWaitTicks: Integer;
begin
  Result := False;
  ExitCode := 1;
  SI.cb := SizeOf(SI);
  SI.dwFlags := STARTF_USESHOWWINDOW;
  SI.wShowWindow := SW_HIDE;
  if WorkDir = '' then WorkDir := ExpandConstant('{tmp}');

  if not CreateProcessW(0, CmdLine, 0, 0, False, CREATE_NO_WINDOW, 0, WorkDir, SI, PI) then
    Exit;

  CancelWaitTicks := 0;
  try
    repeat
      WaitRes := WaitForSingleObject(PI.hProcess, 100);
      if PollProgress then
        PollProgressFile(StepNum);
      PumpMessages;
      if CancelRequested then
      begin
        CancelWaitTicks := CancelWaitTicks + 1;
        if CancelWaitTicks >= 30 then
        begin
          TerminateProcess(PI.hProcess, 130);
          Break;
        end;
      end;
    until WaitRes <> WAIT_TIMEOUT;

    GetExitCodeProcess(PI.hProcess, ExitCode);
    Result := True;
  finally
    CloseHandle(PI.hThread);
    CloseHandle(PI.hProcess);
  end;
end;

function RelaunchElevated(TargetDir: String): Boolean;
var
  SEI: TShellExecuteInfoW;
  LastErr: Cardinal;
begin
  Result := False;
  SEI.cbSize := SizeOf(SEI);
  SEI.fMask := SEE_MASK_NOCLOSEPROCESS;
  SEI.hwnd := WizardForm.Handle;
  SEI.lpVerb := 'runas';
  SEI.lpFile := ExpandConstant('{srcexe}');
  SEI.lpParameters := '/DIR="' + StripTrailingSlash(TargetDir) + '"';
  SEI.lpDirectory := ExpandConstant('{tmp}');
  SEI.nShow := SW_SHOWNORMAL;

  if ShellExecuteExW(SEI) then
  begin
    if SEI.hProcess <> 0 then CloseHandle(SEI.hProcess);
    Result := True;
  end
  else
  begin
    LastErr := DLLGetLastError;
    if LastErr = ERROR_CANCELLED then
      MsgBox('Se canceló la solicitud de permisos de administrador. Puedes elegir una carpeta escribible como ' + ExpandConstant('{localappdata}\Akai') + '.', mbInformation, MB_OK)
    else
      MsgBox('No se pudo relanzar el instalador con permisos elevados (código ' + IntToStr(LastErr) + ').', mbError, MB_OK);
  end;
end;

function CheckDirWritable(TargetDir: String): Boolean;
var
  ProbeDir, ProbeFile: String;
begin
  Result := False;
  ProbeDir := StripTrailingSlash(TargetDir);
  while (ProbeDir <> '') and (not DirExists(ProbeDir)) do
  begin
    if Length(ProbeDir) <= 3 then Break;
    ProbeDir := ExtractFileDir(ProbeDir);
  end;
  if not DirExists(ProbeDir) then Exit;
  ProbeFile := AddBackslash(ProbeDir) + '.akai_perm_test.tmp';
  if SaveStringToFile(ProbeFile, 'ok', False) then
  begin
    DeleteFile(ProbeFile);
    Result := True;
  end;
end;

procedure EnsureHelpersExtracted;
var
  TmpPs, TmpPy: String;
begin
  if HelpersExtracted then Exit;
  HelperDir := ExpandConstant('{tmp}\akai_helpers');
  ForceDirectories(HelperDir);
  ExtractTemporaryFile('provision_akai.ps1');
  ExtractTemporaryFile('provision_helper.py');
  TmpPs := ExpandConstant('{tmp}\provision_akai.ps1');
  TmpPy := ExpandConstant('{tmp}\provision_helper.py');
  CopyFile(TmpPs, HelperDir + '\provision_akai.ps1', False);
  CopyFile(TmpPy, HelperDir + '\provision_helper.py', False);
  HelpersExtracted := True;
end;

procedure EnsurePrereqsExtracted;
begin
  if PrereqsExtracted then Exit;
  PrereqCacheDir := ExpandConstant('{tmp}\akai_prereqs');
  ForceDirectories(PrereqCacheDir);
  ExtractTemporaryFile('python-3.11.9-amd64.exe');
  ExtractTemporaryFile('vc_redist.x64.exe');
  ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
  CopyFile(ExpandConstant('{tmp}\python-3.11.9-amd64.exe'), PrereqCacheDir + '\python-3.11.9-amd64.exe', False);
  CopyFile(ExpandConstant('{tmp}\vc_redist.x64.exe'), PrereqCacheDir + '\vc_redist.x64.exe', False);
  CopyFile(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), PrereqCacheDir + '\MicrosoftEdgeWebview2Setup.exe', False);
  PrereqsExtracted := True;
end;

function BuildStepCmd(StepName: String): String;
var
  AppClean, GitFlag: String;
begin
  AppClean := StripTrailingSlash(ExpandConstant('{app}'));
  GitFlag := '';
  if (StepName = 'step4') and GitCheckBox.Checked then
    GitFlag := ' -LinkGit';
  Result :=
    '"' + PowerShellExePath + '" -NoProfile -NonInteractive -ExecutionPolicy Bypass' +
    ' -File "' + HelperDir + '\provision_akai.ps1"' +
    ' -Step ' + StepName +
    ' -AppDir "' + AppClean + '"' +
    ' -CacheDir "' + PrereqCacheDir + '"' +
    ' -HelperDir "' + HelperDir + '"' +
    ' -StatusFile "' + StatusFilePath + '"' +
    ' -LogFile "' + LogFilePath + '"' +
    ' -CancelFile "' + CancelFilePath + '"' +
    ' -SessionId "' + SessionId + '"' +
    GitFlag;
end;

function FriendlyStepError(StepNum: Integer; ExitCode: Cardinal): String;
begin
  if ExitCode = 20 then
    Result := 'Se canceló la autorización de administrador requerida para los componentes del sistema.'
  else if ExitCode = 21 then
    Result := 'Falló la instalación de Visual C++ Redistributable x64.'
  else if ExitCode = 22 then
    Result := 'No se pudo instalar WebView2 Runtime (si no tienes internet, conéctate y pulsa Reintentar paso; código 0x80040902 / ' + IntToStr(WEBVIEW2_ALREADY_NEWER) + ' se tolera automáticamente).'
  else if ExitCode = 23 then
    Result := 'No se pudo instalar o validar Python 3.11.9 real.'
  else if ExitCode = 30 then
    Result := 'No se pudo crear el entorno virtual (.venv).'
  else if ExitCode = 31 then
    Result := 'No se pudieron instalar las dependencias de Python. Verifica tu conexión a internet y pulsa Reintentar paso.'
  else if ExitCode = 32 then
    Result := 'No se pudieron descargar los modelos base de OpenWakeWord. Verifica tu conexión a internet y pulsa Reintentar paso.'
  else if ExitCode = 33 then
    Result := 'Faltan paquetes críticos tras instalar las dependencias.'
  else if ExitCode = 40 then
    Result := 'No se pudo registrar la integración en Menú Inicio / Startup.'
  else if ExitCode = 41 then
    Result := 'No se pudo vincular el repositorio Git remoto (HTTPS, rama main).'
  else
    Result := 'El paso ' + IntToStr(StepNum) + ' falló con código ' + IntToStr(ExitCode) + '.';
end;

procedure PerformCancelCleanup;
var
  RollbackCmd: String;
  RbExit: Cardinal;
begin
  if IsFreshInstall then
  begin
    StatusLabel.Caption := 'Revirtiendo instalación parcial limpia...';
    PumpMessages;
    RollbackCmd := BuildStepCmd('rollback-fresh');
    RunHiddenProcess(RollbackCmd, ExpandConstant('{tmp}'), False, 0, RbExit);
  end
  else
  begin
    StatusLabel.Caption := 'Cancelado. Tus datos personales previos se conservan intactos.';
    PumpMessages;
  end;
end;

procedure RunProvisionFrom(StartStep: Integer);
var
  I: Integer;
  ExitCode: Cardinal;
  StepName, Cmd, FriendlyMsg, LogTail, Summary: String;
  ShouldClose: Boolean;
begin
  if IsProvisioning then Exit;
  IsProvisioning := True;
  ProvisionFailed := False;
  ShouldClose := False;
  LastErrorDetail := '';
  RetryButton.Visible := False;
  RetryButton.Enabled := False;
  OpenLogButton.Visible := False;
  OpenLogButton.Enabled := False;
  WizardForm.NextButton.Enabled := False;
  WizardForm.BackButton.Enabled := False;
  DetailMemo.Visible := True;
  DetailMemo.Text := '';

  try
    EnsureHelpersExtracted;
    for I := StartStep to 4 do
    begin
      if CancelRequested then Break;
      CurrentStepNum := I;
      LastErrorDetail := '';
      StepName := 'step' + IntToStr(I);
      if I = 2 then EnsurePrereqsExtracted;
      UpdateStepUI(I, 'running', 'Ejecutando ' + StepName + '...');
      Cmd := BuildStepCmd(StepName);
      if not RunHiddenProcess(Cmd, ExpandConstant('{tmp}'), True, I, ExitCode) then
      begin
        ProvisionFailed := True;
        UpdateStepUI(I, 'failed', 'No se pudo lanzar el proceso de provisión.');
        DetailMemo.Text := 'No se pudo lanzar el proceso de provisión.' + #13#10 + 'Log completo: ' + LogFilePath;
        RetryButton.Visible := True;
        RetryButton.Enabled := True;
        OpenLogButton.Visible := True;
        OpenLogButton.Enabled := True;
        Exit;
      end;
      PollProgressFile(I);
      if (ExitCode = 130) or CancelRequested then
      begin
        ProvisionFailed := True;
        PerformCancelCleanup;
        ShouldClose := True;
        Exit;
      end;
      if ExitCode <> 0 then
      begin
        ProvisionFailed := True;
        FriendlyMsg := FriendlyStepError(I, ExitCode);
        UpdateStepUI(I, 'failed', FriendlyMsg);
        Summary := FriendlyMsg;
        if (LastErrorDetail <> '') and (LastErrorDetail <> FriendlyMsg) then
          Summary := Summary + #13#10 + LastErrorDetail;
        LogTail := ReadLogTail(LogFilePath, 12);
        if LogTail <> '' then
          Summary := Summary + #13#10#13#10 + '--- Registro reciente ---' + #13#10 + LogTail;
        Summary := Summary + #13#10#13#10 + 'Log completo: ' + LogFilePath;
        DetailMemo.Text := Summary;
        RetryButton.Visible := True;
        RetryButton.Enabled := True;
        OpenLogButton.Visible := True;
        OpenLogButton.Enabled := True;
        Exit;
      end;
    end;

    if CancelRequested then
    begin
      ProvisionFailed := True;
      PerformCancelCleanup;
      ShouldClose := True;
    end
    else
    begin
      ProvisionSucceeded := True;
      ProgressBar.Position := 100;
      WizardForm.NextButton.Enabled := True;
      WizardForm.NextButton.Caption := 'Siguiente >';
      StatusLabel.Caption := 'Configuración completada. Pulsa Siguiente para finalizar.';
    end;
  finally
    IsProvisioning := False;
  end;

  if ShouldClose then
  begin
    AllowSilentClose := True;
    WizardForm.Close;
  end;
end;

procedure RetryButtonClick(Sender: TObject);
begin
  RunProvisionFrom(CurrentStepNum);
end;

function WasProvisionSucceeded: Boolean;
begin
  Result := ProvisionSucceeded;
end;

procedure InitializeWizard;
var
  YPos, I, BtnHeight, BtnTop, MemoTop, MemoHeight: Integer;
begin
  SessionId := GetDateTimeString('yyyymmdd_hhnnss', '-', ':');
  SessionDir := ExpandConstant('{tmp}\akai_setup_') + SessionId;
  ForceDirectories(SessionDir);
  StatusFilePath := SessionDir + '\progress.json';
  LogFilePath := SessionDir + '\install.log';
  CancelFilePath := SessionDir + '\cancel.flag';
  LastErrorDetail := '';
  PrereqCacheDir := ExpandConstant('{tmp}\akai_prereqs');
  CurrentStepNum := 1;
  IsProvisioning := False;
  ProvisionSucceeded := False;
  ProvisionFailed := False;
  CancelRequested := False;
  IsFreshInstall := True;
  AllowSilentClose := False;
  HelpersExtracted := False;
  PrereqsExtracted := False;

  { Página de opciones Git }
  GitOptionsPage := CreateCustomPage(
    wpSelectDir,
    'Opciones de actualización',
    'Configura si deseas vincular el repositorio Git remoto para futuras actualizaciones.'
  );
  GitCheckBox := TNewCheckBox.Create(GitOptionsPage);
  GitCheckBox.Parent := GitOptionsPage.Surface;
  GitCheckBox.Left := 0;
  GitCheckBox.Top := ScaleY(12);
  GitCheckBox.Width := GitOptionsPage.SurfaceWidth;
  GitCheckBox.Height := ScaleY(24);
  GitCheckBox.Caption := 'Inicializar y vincular repositorio Git remoto (HTTPS, rama main)';
  GitCheckBox.Checked := HasGitInstalled;

  GitStatusLabel := TNewStaticText.Create(GitOptionsPage);
  GitStatusLabel.Parent := GitOptionsPage.Surface;
  GitStatusLabel.Left := 0;
  GitStatusLabel.Top := ScaleY(46);
  GitStatusLabel.Width := GitOptionsPage.SurfaceWidth;
  GitStatusLabel.Height := ScaleY(72);
  GitStatusLabel.WordWrap := True;
  if HasGitInstalled then
    GitStatusLabel.Caption := 'Git detectado en el sistema. Podrás actualizar A.K.A.I. con "git pull" y un reinicio sin afectar tus claves .env, configuración ni memorias.'
  else
    GitStatusLabel.Caption := 'Aviso: Git no está instalado en este equipo. Si dejas esta opción marcada, la instalación continuará normalmente con un aviso sin fallar ni descargar Git.';

  { Página de progreso real en 4 pasos (coordenadas 100% escaladas por DPI) }
  ProvisionPage := CreateCustomPage(
    wpInstalling,
    'Configurando A.K.A.I. OS Assistant',
    'Preparando entorno Python, dependencias, modelos de voz e integración con Windows.'
  );
  YPos := ScaleY(2);
  for I := 1 to 4 do
  begin
    StepLabels[I] := TNewStaticText.Create(ProvisionPage);
    StepLabels[I].Parent := ProvisionPage.Surface;
    StepLabels[I].Left := 0;
    StepLabels[I].Top := YPos;
    StepLabels[I].Width := ProvisionPage.SurfaceWidth;
    StepLabels[I].Height := ScaleY(22);
    YPos := YPos + ScaleY(26);
  end;
  UpdateStepUI(1, 'pending', '');

  ProgressBar := TNewProgressBar.Create(ProvisionPage);
  ProgressBar.Parent := ProvisionPage.Surface;
  ProgressBar.Left := 0;
  ProgressBar.Top := YPos + ScaleY(6);
  ProgressBar.Width := ProvisionPage.SurfaceWidth;
  ProgressBar.Height := ScaleY(18);
  ProgressBar.Min := 0;
  ProgressBar.Max := 100;
  ProgressBar.Position := 0;

  StatusLabel := TNewStaticText.Create(ProvisionPage);
  StatusLabel.Parent := ProvisionPage.Surface;
  StatusLabel.Left := 0;
  StatusLabel.Top := ProgressBar.Top + ProgressBar.Height + ScaleY(10);
  StatusLabel.Width := ProvisionPage.SurfaceWidth;
  StatusLabel.Height := ScaleY(34);
  StatusLabel.WordWrap := True;
  StatusLabel.Caption := 'Esperando inicio de configuración...';

  BtnHeight := ScaleY(28);
  BtnTop := ProvisionPage.SurfaceHeight - BtnHeight - ScaleY(2);
  MemoTop := StatusLabel.Top + StatusLabel.Height + ScaleY(6);
  MemoHeight := BtnTop - MemoTop - ScaleY(8);
  if MemoHeight < ScaleY(68) then MemoHeight := ScaleY(68);

  DetailMemo := TNewMemo.Create(ProvisionPage);
  DetailMemo.Parent := ProvisionPage.Surface;
  DetailMemo.Left := 0;
  DetailMemo.Top := MemoTop;
  DetailMemo.Width := ProvisionPage.SurfaceWidth;
  DetailMemo.Height := MemoHeight;
  DetailMemo.ReadOnly := True;
  DetailMemo.WordWrap := True;
  DetailMemo.ScrollBars := ssVertical;
  DetailMemo.Visible := True;

  RetryButton := TNewButton.Create(ProvisionPage);
  RetryButton.Parent := ProvisionPage.Surface;
  RetryButton.Left := 0;
  RetryButton.Top := BtnTop;
  RetryButton.Width := ScaleX(150);
  RetryButton.Height := BtnHeight;
  RetryButton.Caption := 'Reintentar paso';
  RetryButton.Visible := False;
  RetryButton.Enabled := False;
  RetryButton.OnClick := @RetryButtonClick;

  OpenLogButton := TNewButton.Create(ProvisionPage);
  OpenLogButton.Parent := ProvisionPage.Surface;
  OpenLogButton.Left := RetryButton.Width + ScaleX(10);
  OpenLogButton.Top := BtnTop;
  OpenLogButton.Width := ScaleX(145);
  OpenLogButton.Height := BtnHeight;
  OpenLogButton.Caption := 'Abrir log completo';
  OpenLogButton.Visible := False;
  OpenLogButton.Enabled := False;
  OpenLogButton.OnClick := @OpenLogButtonClick;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  DirChoice: String;
  Answer: Integer;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    DirChoice := WizardDirValue;
    if not CheckDirWritable(DirChoice) then
    begin
      Answer := MsgBox(
        'No tienes permisos de escritura en la carpeta seleccionada:' + #13#10 +
        DirChoice + #13#10#13#10 +
        '¿Deseas relanzar el instalador como Administrador para usar esta ubicación?' + #13#10 +
        '(Pulsa "No" para elegir otra carpeta escribible como ' + ExpandConstant('{localappdata}\Akai') + '.)',
        mbConfirmation,
        MB_YESNO
      );
      if Answer = IDYES then
      begin
        if RelaunchElevated(DirChoice) then
          Abort;
      end;
      Result := False;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExitCode: Cardinal;
  Cmd, AppDirVal: String;
begin
  Result := '';
  NeedsRestart := False;
  AppDirVal := StripTrailingSlash(ExpandConstant('{app}'));
  IsFreshInstall := not (
    FileExists(AppDirVal + '\.env') or
    FileExists(AppDirVal + '\config.json') or
    FileExists(AppDirVal + '\src\akai_brain\long_term_memory.json') or
    FileExists(AppDirVal + '\src\backend\core.py') or
    FileExists(AppDirVal + '\uninstall\unins000.exe')
  );
  try
    EnsureHelpersExtracted;
    Cmd := BuildStepCmd('stop-processes');
    RunHiddenProcess(Cmd, ExpandConstant('{tmp}'), False, 1, ExitCode);
  except
    { Continuar si no había instancias previas }
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = ProvisionPage.ID then
  begin
    if (not ProvisionSucceeded) and (not IsProvisioning) and (not ProvisionFailed) then
      RunProvisionFrom(1);
  end;
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if AllowSilentClose then
  begin
    Confirm := False;
    Cancel := True;
    Exit;
  end;
  if IsProvisioning then
  begin
    Confirm := False;
    Cancel := False;
    if CancelRequested then Exit;
    if MsgBox('¿Deseas cancelar la instalación en curso?', mbConfirmation, MB_YESNO) = IDYES then
    begin
      CancelRequested := True;
      SaveStringToFile(CancelFilePath, 'cancel', False);
      WizardForm.CancelButton.Enabled := False;
      RetryButton.Enabled := False;
      StatusLabel.Caption := 'Cancelando instalación y deteniendo procesos...';
    end;
  end;
end;

function PromptUninstallMode: String;
var
  Form: TSetupForm;
  Lbl: TNewStaticText;
  BtnKeep, BtnPurge, BtnCancel: TNewButton;
  Res: Integer;
begin
  Result := '';
  Form := CreateCustomForm(ScaleX(460), ScaleY(182), False, False);
  try
    Form.Caption := 'Desinstalar A.K.A.I. OS Assistant';
    Form.Position := poScreenCenter;

    Lbl := TNewStaticText.Create(Form);
    Lbl.Parent := Form;
    Lbl.Left := ScaleX(18);
    Lbl.Top := ScaleY(16);
    Lbl.Width := ScaleX(424);
    Lbl.Height := ScaleY(92);
    Lbl.WordWrap := True;
    Lbl.Caption :=
      'Selecciona cómo deseas desinstalar A.K.A.I. OS Assistant:' + #13#10#13#10 +
      '• Conservar datos personales: elimina código, .venv y accesos directos, preservando .env, config.json y tus memorias.' + #13#10 +
      '• Borrado 100% completo: elimina toda la carpeta instalada sin dejar residuos.';

    BtnKeep := TNewButton.Create(Form);
    BtnKeep.Parent := Form;
    BtnKeep.Left := ScaleX(18);
    BtnKeep.Top := ScaleY(134);
    BtnKeep.Width := ScaleX(175);
    BtnKeep.Height := ScaleY(30);
    BtnKeep.Caption := 'Conservar datos personales';
    BtnKeep.ModalResult := 101;
    BtnKeep.Default := True;

    BtnPurge := TNewButton.Create(Form);
    BtnPurge.Parent := Form;
    BtnPurge.Left := ScaleX(201);
    BtnPurge.Top := ScaleY(134);
    BtnPurge.Width := ScaleX(155);
    BtnPurge.Height := ScaleY(30);
    BtnPurge.Caption := 'Borrado 100% completo';
    BtnPurge.ModalResult := 102;

    BtnCancel := TNewButton.Create(Form);
    BtnCancel.Parent := Form;
    BtnCancel.Left := ScaleX(364);
    BtnCancel.Top := ScaleY(134);
    BtnCancel.Width := ScaleX(78);
    BtnCancel.Height := ScaleY(30);
    BtnCancel.Caption := 'Cancelar';
    BtnCancel.ModalResult := mrCancel;
    BtnCancel.Cancel := True;

    Res := Form.ShowModal;
    if Res = 101 then Result := 'keep'
    else if Res = 102 then Result := 'purge'
    else Result := '';
  finally
    Form.Free;
  end;
end;

function InitializeUninstall: Boolean;
var
  InstalledScript, Cmd: String;
  ExitCode: Cardinal;
begin
  Result := False;
  if UninstallSilent then
    UninstallMode := 'keep'
  else
    UninstallMode := PromptUninstallMode;
  if UninstallMode = '' then Exit;

  InstalledScript := ExpandConstant('{app}\uninstall\uninstall_akai.ps1');
  UninstallTempScript := ExpandConstant('{tmp}\akai_uninstall_helper.ps1');
  UninstallLogPath := ExpandConstant('{tmp}\akai_uninstall.log');
  if FileExists(InstalledScript) then
  begin
    CopyFile(InstalledScript, UninstallTempScript, False);
    Cmd :=
      '"' + PowerShellExePath + '" -NoProfile -NonInteractive -ExecutionPolicy Bypass' +
      ' -File "' + UninstallTempScript + '"' +
      ' -AppDir "' + StripTrailingSlash(ExpandConstant('{app}')) + '"' +
      ' -Mode stop-only' +
      ' -LogFile "' + UninstallLogPath + '"';
    if (not RunHiddenProcess(Cmd, ExpandConstant('{tmp}'), False, 0, ExitCode)) or (ExitCode <> 0) then
    begin
      if not UninstallSilent then
        MsgBox('No se pudieron cerrar automáticamente todos los procesos activos de A.K.A.I. (código ' + IntToStr(ExitCode) + '). Ciérralo manualmente si algún archivo permanece bloqueado.' + #13#10 + 'Log: ' + UninstallLogPath, mbInformation, MB_OK);
    end;
  end;
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Cmd: String;
  ExitCode: Cardinal;
begin
  if (CurUninstallStep = usPostUninstall) and (UninstallMode <> '') then
  begin
    if FileExists(UninstallTempScript) then
    begin
      Cmd :=
        '"' + PowerShellExePath + '" -NoProfile -NonInteractive -ExecutionPolicy Bypass' +
        ' -File "' + UninstallTempScript + '"' +
        ' -AppDir "' + StripTrailingSlash(ExpandConstant('{app}')) + '"' +
        ' -Mode ' + UninstallMode +
        ' -LogFile "' + UninstallLogPath + '"';
      if (not RunHiddenProcess(Cmd, ExpandConstant('{tmp}'), False, 0, ExitCode)) or (ExitCode <> 0) then
      begin
        if not UninstallSilent then
          MsgBox('La desinstalación completó con avisos o archivos residuales (código ' + IntToStr(ExitCode) + '). Revisa el registro:' + #13#10 + UninstallLogPath, mbError, MB_OK);
      end;
      DeleteFile(UninstallTempScript);
    end;
  end;
end;
