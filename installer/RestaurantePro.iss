; Instalador de Restaurante Pro (Inno Setup 6).
;
; Lo compila el CI (.github/workflows/build.yml) a partir de la carpeta que
; genera PyInstaller (dist\RestaurantePro). Corre como ADMINISTRADOR para
; poder crear las reglas del Firewall de Windows sin preguntar después.
;
; Las reglas son EXACTAMENTE las de app/core/network/firewall.py
; (netsh_add_args / netsh_delete_args); tests/test_firewall.py comprueba que
; coinciden. Nunca se desactiva el firewall.
;
; Programa portable: los datos (data\, backups\) viven junto al .exe, por
; eso se instala en C:\RestaurantePro (escribible) y no en Archivos de
; programa. Desinstalar NO borra data\ ni backups\.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{6F3B2C1E-8A4D-4F5B-9C7E-2D1A0B9E7F35}
AppName=Restaurante Pro
AppVersion={#MyAppVersion}
AppPublisher=Restaurante Pro
DefaultDirName={sd}\RestaurantePro
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\dist\installer
OutputBaseFilename=RestaurantePro-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\RestaurantePro.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: firewall; Description: "Permitir que los teléfonos se conecten a esta PC"
Name: desktopicon; Description: "Crear acceso directo en el escritorio"

[Dirs]
Name: "{app}"; Permissions: users-modify

[Files]
Source: "..\dist\RestaurantePro\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Restaurante Pro"; Filename: "{app}\RestaurantePro.exe"
Name: "{autodesktop}\Restaurante Pro"; Filename: "{app}\RestaurantePro.exe"; Tasks: desktopicon

[Run]
; primero se borran las reglas con el mismo nombre (reinstalar no duplica)
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro"""; Flags: runhidden; Tasks: firewall; StatusMsg: "Configurando el firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro TCP"""; Flags: runhidden; Tasks: firewall; StatusMsg: "Configurando el firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro mDNS"""; Flags: runhidden; Tasks: firewall; StatusMsg: "Configurando el firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro broadcast"""; Flags: runhidden; Tasks: firewall; StatusMsg: "Configurando el firewall..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Restaurant Pro"" program=""{app}\RestaurantePro.exe"" dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"; Flags: runhidden; Tasks: firewall; StatusMsg: "Permitiendo que los teléfonos se conecten..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Restaurant Pro TCP"" protocol=TCP localport=5510-5515 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"; Flags: runhidden; Tasks: firewall; StatusMsg: "Permitiendo que los teléfonos se conecten..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Restaurant Pro mDNS"" protocol=UDP localport=5353 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"; Flags: runhidden; Tasks: firewall; StatusMsg: "Permitiendo que los teléfonos se conecten..."
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""Restaurant Pro broadcast"" protocol=UDP localport=5510 dir=in action=allow enable=yes profile=private,public remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"; Flags: runhidden; Tasks: firewall; StatusMsg: "Permitiendo que los teléfonos se conecten..."
Filename: "{app}\RestaurantePro.exe"; Description: "Abrir Restaurante Pro"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro"""; Flags: runhidden; RunOnceId: "fw0"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro TCP"""; Flags: runhidden; RunOnceId: "fw1"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro mDNS"""; Flags: runhidden; RunOnceId: "fw2"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Restaurant Pro broadcast"""; Flags: runhidden; RunOnceId: "fw3"
