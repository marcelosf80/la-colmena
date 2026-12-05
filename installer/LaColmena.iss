#define AppName "La Colmena"
#define AppVersion "0.1.0"
#define AppPublisher "La Colmena"
#define AppExeName "Iniciar-Coordinador.bat"

[Setup]
AppId={{E0D0B18D-BA52-4D9B-8B25-1A7F0A2B0C11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\La Colmena
DefaultGroupName=La Colmena
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=LaColmena-Setup-Windows-x64
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
PrivilegesRequired=admin
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\Coordinador\LaColmena-Coordinador.exe

[Files]
Source: "..\dist\LaColmena\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs
Source: "LEEME-Windows.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "Iniciar-Coordinador.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "Iniciar-Nodo.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\La Colmena\Iniciar coordinador"; Filename: "{app}\Iniciar-Coordinador.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\La Colmena\Iniciar nodo"; Filename: "{app}\Iniciar-Nodo.bat"; WorkingDir: "{app}"
Name: "{autoprograms}\La Colmena\Guia de uso"; Filename: "{app}\LEEME-Windows.txt"
Name: "{autodesktop}\La Colmena - Coordinador"; Filename: "{app}\Iniciar-Coordinador.bat"; WorkingDir: "{app}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo al coordinador en el escritorio"; GroupDescription: "Accesos directos:"

[Run]
Filename: "{app}\LEEME-Windows.txt"; Description: "Abrir la guia de uso"; Flags: postinstall shellexec skipifsilent
