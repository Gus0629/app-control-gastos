"""Dónde vive cada cosa, en Windows y en Mac, desde el repositorio o desde la app instalada.

- CODIGO: archivos de la app (páginas, plantillas, skills). En la app instalada, dentro del paquete.
- DATOS:  datos de la persona (config.json, MSI, reportes, resultados del agente).
    · Desde el repositorio (modo desarrollador): la carpeta del repositorio, como siempre.
    · App instalada: Documentos/Control de Gastos.
    · La variable GASTOS_DATOS manda sobre todo (pruebas).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

CONGELADO = bool(getattr(sys, "frozen", False))   # True dentro del .exe / .app
ES_WINDOWS = sys.platform == "win32"
ES_MAC = sys.platform == "darwin"

CODIGO = Path(getattr(sys, "_MEIPASS", "")) if CONGELADO else Path(__file__).resolve().parent.parent


def documentos() -> Path:
    """Carpeta Documentos real (en Windows puede estar redirigida a OneDrive)."""
    if ES_WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                            ("Data4", ctypes.c_ubyte * 8)]

            # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
            guid = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
            ruta = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(ruta)) == 0:
                valor = ruta.value
                ctypes.windll.ole32.CoTaskMemFree(ruta)
                if valor:
                    return Path(valor)
        except Exception:  # noqa: BLE001
            pass
    return Path.home() / "Documents"


def carpeta_datos() -> Path:
    if os.environ.get("GASTOS_DATOS"):
        return Path(os.environ["GASTOS_DATOS"]).expanduser()
    if CONGELADO:
        return documentos() / "Control de Gastos"
    return CODIGO


DATOS = carpeta_datos()


def icloud_drive() -> Path | None:
    """Raíz de iCloud Drive en esta computadora, si está."""
    home = Path.home()
    candidatas = [home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"] if ES_MAC else \
                 [home / "iCloudDrive", home / "iCloud Drive"]
    return next((c for c in candidatas if c.exists()), None)


def ejecutable_app() -> Path | None:
    """El ejecutable de la app instalada (para tareas programadas y para el agente)."""
    return Path(sys.executable) if CONGELADO else None


def ejecutable_consola() -> Path | None:
    """En Windows la app tiene un segundo .exe de consola (para que el agente lea su salida)."""
    exe = ejecutable_app()
    if not exe:
        return None
    if ES_WINDOWS:
        cli = exe.with_name("gastos-cli.exe")
        return cli if cli.exists() else exe
    return exe


def en_traslado_mac() -> bool:
    """macOS corre las apps descargadas desde una copia temporal hasta que se mueven a Aplicaciones."""
    exe = ejecutable_app()
    return bool(ES_MAC and exe and "/AppTranslocation/" in str(exe))
