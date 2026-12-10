"""Claude Code en esta computadora (opcional).

Si está instalado, el sitio ofrece conciliación, recomendaciones, chat y el comentario del resumen diario.
Si no, esas funciones aparecen como "Disponible con Claude" y todo lo demás funciona igual.

En la app instalada no hay Python: el agente usa el propio ejecutable de la app a través de un pequeño
script `gastos` que se deja en la carpeta de datos, y las skills se copian ahí con ese comando.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rutas  # noqa: E402

# Comandos que usan las skills (modo desarrollador)
CMD_DATOS_DEV = "python app/agente_datos.py"
CMD_CONCILIAR_DEV = "python app/conciliar.py"
# En la app instalada
CMD_DATOS_APP = "./gastos agente-datos"
CMD_CONCILIAR_APP = "./gastos conciliar"


def ejecutable() -> str | None:
    """Ruta a `claude`. Las apps abiertas desde Finder o el menú Inicio no siempre heredan el PATH de la terminal."""
    if os.environ.get("GASTOS_SIN_CLAUDE"):  # pruebas: simular una computadora sin Claude
        return None
    encontrado = shutil.which("claude")
    if encontrado:
        return encontrado
    home = Path.home()
    if rutas.ES_WINDOWS:
        candidatas = [home / ".local" / "bin" / "claude.exe",
                      Path(os.environ.get("APPDATA", home)) / "npm" / "claude.cmd"]
    else:
        candidatas = [home / ".local" / "bin" / "claude", home / ".claude" / "local" / "claude",
                      Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")]
    return next((str(c) for c in candidatas if c.exists()), None)


def disponible() -> bool:
    return ejecutable() is not None


def comandos() -> tuple[str, str]:
    """(comando de datos, comando del conciliador) que debe usar el agente."""
    if rutas.CONGELADO:
        return CMD_DATOS_APP, CMD_CONCILIAR_APP
    return CMD_DATOS_DEV, CMD_CONCILIAR_DEV


def preparar_agente():
    """App instalada: deja en la carpeta de datos el script `gastos` y las skills con ese comando."""
    if not rutas.CONGELADO:
        return
    exe = rutas.ejecutable_consola()
    datos = rutas.DATOS
    datos.mkdir(parents=True, exist_ok=True)
    ruta_exe = str(exe).replace("\\", "/")
    script = f'#!/bin/sh\nexec "{ruta_exe}" "$@"\n'
    destino = datos / "gastos"
    if not destino.exists() or destino.read_text(encoding="utf-8") != script:
        destino.write_text(script, encoding="utf-8", newline="\n")
        if not rutas.ES_WINDOWS:
            destino.chmod(0o755)

    origen = rutas.CODIGO / ".claude" / "skills"
    if not origen.is_dir():
        return
    for skill in origen.iterdir():
        texto_ruta = skill / "SKILL.md"
        if not texto_ruta.exists():
            continue
        texto = (texto_ruta.read_text(encoding="utf-8")
                 .replace(CMD_DATOS_DEV, CMD_DATOS_APP)
                 .replace(CMD_CONCILIAR_DEV, CMD_CONCILIAR_APP)
                 .replace("`Estados de Cuenta/` (proyecto)", "`Estados de Cuenta/` (carpeta Documentos › Control de Gastos)"))
        dest = datos / ".claude" / "skills" / skill.name / "SKILL.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.read_text(encoding="utf-8") != texto:
            dest.write_text(texto, encoding="utf-8")
