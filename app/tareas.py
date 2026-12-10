"""Tareas programadas de la app instalada (alertas cada 30 min y resumen diario a las 20:30).

- Windows: Programador de tareas (igual que instalar_tareas.ps1, pero apuntando al .exe).
- Mac: launchd (~/Library/LaunchAgents).

La app las instala o actualiza sola al abrirse (si cambió de lugar o de versión).
Uso:  ControlGastos instalar-tareas | quitar-tareas
"""
from __future__ import annotations

import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rutas  # noqa: E402
from version import VERSION  # noqa: E402

MARCA = rutas.DATOS / "data" / "tareas.json"
NOMBRES_WIN = {"alertas": "Control de Gastos - alertas", "resumen": "Control de Gastos - resumen diario"}
ETIQUETAS_MAC = {"alertas": "com.controlgastos.alertas", "resumen": "com.controlgastos.resumen"}
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _ps(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=SIN_VENTANA)


def _instalar_windows(exe: Path):
    e = str(exe).replace("'", "''")
    d = str(rutas.DATOS).replace("'", "''")
    script = f"""
$ErrorActionPreference = 'Stop'
function Nueva($nombre, $arg, $hora, $limite, $cada30) {{
  $accion = New-ScheduledTaskAction -Execute '{e}' -Argument $arg -WorkingDirectory '{d}'
  $disp = New-ScheduledTaskTrigger -Daily -At $hora
  if ($cada30) {{
    $rep = New-ScheduledTaskTrigger -Once -At $hora -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Hours 23 -Minutes 59)
    $disp.Repetition = $rep.Repetition
  }}
  $aj = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit $limite
  Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $disp -Settings $aj -Force | Out-Null
}}
Nueva '{NOMBRES_WIN["alertas"]}' 'alertas' '8:30' (New-TimeSpan -Minutes 5) $true
Nueva '{NOMBRES_WIN["resumen"]}' 'resumen' '20:30' (New-TimeSpan -Minutes 10) $false
"""
    r = _ps(script)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[-500:])


def _quitar_windows():
    nombres = ",".join(f"'{n}'" for n in NOMBRES_WIN.values())
    _ps(f"foreach ($n in @({nombres})) {{ Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue }}")


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=30)


def _instalar_mac(exe: Path):
    carpeta = Path.home() / "Library" / "LaunchAgents"
    carpeta.mkdir(parents=True, exist_ok=True)
    registro = rutas.DATOS / "data" / "tareas.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    trabajos = {
        "alertas": {"StartInterval": 1800, "RunAtLoad": True},
        "resumen": {"StartCalendarInterval": {"Hour": 20, "Minute": 30}},
    }
    uid = str(os.getuid())
    for clave, extra in trabajos.items():
        etiqueta = ETIQUETAS_MAC[clave]
        plist = carpeta / f"{etiqueta}.plist"
        datos = {"Label": etiqueta, "ProgramArguments": [str(exe), clave], "WorkingDirectory": str(rutas.DATOS),
                 "StandardOutPath": str(registro), "StandardErrorPath": str(registro), "ProcessType": "Background",
                 **extra}
        plist.write_bytes(plistlib.dumps(datos))
        _launchctl("bootout", f"gui/{uid}/{etiqueta}")
        r = _launchctl("bootstrap", f"gui/{uid}", str(plist))
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[-500:])


def _quitar_mac():
    uid = str(os.getuid())
    for etiqueta in ETIQUETAS_MAC.values():
        _launchctl("bootout", f"gui/{uid}/{etiqueta}")
        (Path.home() / "Library" / "LaunchAgents" / f"{etiqueta}.plist").unlink(missing_ok=True)


def instalar(forzar: bool = False) -> str:
    """Instala o actualiza las tareas si hace falta. Devuelve qué hizo."""
    if os.environ.get("GASTOS_SIN_TAREAS"):  # pruebas: no tocar las tareas reales de la computadora
        return "Tareas omitidas (GASTOS_SIN_TAREAS)."
    exe = rutas.ejecutable_app()
    if not exe:
        return "Modo desarrollador: usa instalar_tareas.ps1."
    if rutas.en_traslado_mac():
        return "La app no está en Aplicaciones; no se instalan tareas."
    marca = {"exe": str(exe), "version": VERSION}
    try:
        if not forzar and json.loads(MARCA.read_text(encoding="utf-8")) == marca:
            return "Tareas al día."
    except (OSError, ValueError):
        pass
    if rutas.ES_WINDOWS:
        _instalar_windows(exe)
    elif rutas.ES_MAC:
        _instalar_mac(exe)
    else:
        return "Sistema no soportado para tareas."
    MARCA.parent.mkdir(parents=True, exist_ok=True)
    MARCA.write_text(json.dumps(marca, ensure_ascii=False), encoding="utf-8")
    return "Tareas instaladas."


def quitar() -> str:
    if rutas.ES_WINDOWS:
        _quitar_windows()
    elif rutas.ES_MAC:
        _quitar_mac()
    MARCA.unlink(missing_ok=True)
    return "Tareas quitadas."
