"""Punto de entrada de la app instalada (Windows .exe y Mac .app).

  Control de Gastos                 → abre el sitio (si ya está abierto, solo abre el navegador)
  Control de Gastos alertas         → tarea programada: alertas.txt y estado.json
  Control de Gastos resumen         → tarea programada: resumen.txt (con comentario de Claude si está)
  Control de Gastos agente-datos …  → lo usa el agente (igual que python app/agente_datos.py …)
  Control de Gastos conciliar …     → lo usa el agente (igual que python app/conciliar.py …)
  Control de Gastos generar         → Excel y reporte estático
  Control de Gastos instalar-tareas | quitar-tareas
"""
from __future__ import annotations

import json
import os
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rutas  # noqa: E402


def preparar_salida(nombre: str):
    """La app de ventana no tiene consola: lo que imprime va a un registro en la carpeta de datos."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    carpeta = rutas.DATOS / "data"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.log"
    try:
        if ruta.exists() and ruta.stat().st_size > 1_000_000:
            ruta.unlink()
    except OSError:
        pass
    f = open(ruta, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    sys.stdout = sys.stdout or f
    sys.stderr = sys.stderr or f


def ya_abierto(puerto: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/hola", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == "control-gastos"
    except Exception:  # noqa: BLE001
        return False


def abrir():
    preparar_salida("app")
    puerto = int(os.environ.get("GASTOS_PUERTO", "8765"))
    if ya_abierto(puerto):
        webbrowser.open(f"http://localhost:{puerto}")
        return

    def tareas_en_fondo():
        try:
            import tareas
            print(tareas.instalar())
        except Exception as e:  # noqa: BLE001
            print(f"No se pudieron instalar las tareas programadas: {e}")

    threading.Thread(target=tareas_en_fondo, daemon=True).start()
    import servidor
    sys.argv = [sys.argv[0], "--auto-apagar"]
    servidor.main()


def correr(modulo: str, args: list[str]):
    import importlib
    m = importlib.import_module(modulo)
    sys.argv = [modulo, *args]
    m.main()


def main():
    args = sys.argv[1:]
    # macOS puede pasar -psn_… al abrir desde Finder
    args = [a for a in args if not a.startswith("-psn_")]
    cmd = args[0] if args else ""
    if cmd in ("", "abrir"):
        abrir()
    elif cmd == "servidor":
        preparar_salida("app")
        correr("servidor", args[1:])
    elif cmd == "alertas":
        preparar_salida("tareas")
        correr("alertas", args[1:])
    elif cmd == "resumen":
        preparar_salida("tareas")
        correr("resumen_diario", args[1:])
    elif cmd == "agente-datos":
        correr("agente_datos", args[1:])
    elif cmd == "conciliar":
        correr("conciliar", args[1:])
    elif cmd == "generar":
        preparar_salida("app")
        correr("generar", args[1:])
    elif cmd in ("instalar-tareas", "quitar-tareas"):
        preparar_salida("tareas")
        import tareas
        print(tareas.instalar(forzar=True) if cmd == "instalar-tareas" else tareas.quitar())
    else:
        preparar_salida("app")
        print(__doc__)


if __name__ == "__main__":
    main()
