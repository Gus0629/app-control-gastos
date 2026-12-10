; Instalador de Windows (Inno Setup 6).
;   iscc /DVersion=1.0.0 empaquetado\windows.iss
; Toma dist\Control de Gastos\ (PyInstaller) y genera dist\ControlGastos-Windows-<versión>.exe
; Se instala solo para el usuario (sin pedir permisos de administrador).

#ifndef Version
  #define Version "1.0.0"
#endif
#define Nombre "Control de Gastos"
#define Exe "Control de Gastos.exe"

[Setup]
AppId={{6B7C3B1E-0F7E-4A55-9E0D-6E2C4C1B9A31}
AppName={#Nombre}
AppVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher=Control de Gastos
DefaultDirName={localappdata}\Programs\{#Nombre}
DefaultGroupName={#Nombre}
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ControlGastos-Windows-{#Version}
SetupIconFile=build\icono.ico
UninstallDisplayIcon={app}\{#Exe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un ícono en el escritorio"; GroupDescription: "Íconos:"

[Files]
Source: "..\dist\{#Nombre}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#Nombre}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#Nombre}"; Filename: "{app}\{#Exe}"; Tasks: escritorio

[Run]
; Registra las tareas de alertas y resumen diario, y abre la app al terminar
Filename: "{app}\{#Exe}"; Parameters: "instalar-tareas"; Flags: runhidden waituntilterminated; StatusMsg: "Programando los avisos para el iPhone..."
Filename: "{app}\{#Exe}"; Description: "Abrir {#Nombre}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#Exe}"; Parameters: "quitar-tareas"; Flags: runhidden waituntilterminated; RunOnceId: "QuitarTareas"

[Messages]
es.WelcomeLabel2=Esto instalará [name/ver] en tu computadora.%n%nTus datos se guardan en Documentos › Control de Gastos y no se borran si desinstalas la app.
