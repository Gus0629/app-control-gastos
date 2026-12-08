"""Sitio web local del control de gastos.

Sirve app/web/index.html y una pequeña API para leer y editar:
  - gastos capturados (iCloud Drive/Gastos/gastos.csv)
  - gastos fijos y presupuesto (config.json)
  - nombres y categorías de los MSI iniciales (data/msi_iniciales.csv)

Uso:  python app/servidor.py      → abre http://localhost:8765
Solo escucha en esta computadora (127.0.0.1).
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar as G  # noqa: E402
import conciliar as C  # noqa: E402
import agente_datos as A  # noqa: E402
import alertas as AL  # noqa: E402
import resumen_diario as RD  # noqa: E402

PUERTO = int(os.environ.get("GASTOS_PUERTO", "8765"))
WEB = Path(__file__).resolve().parent / "web"
CANDADO = threading.Lock()


class ErrorUsuario(Exception):
    def __init__(self, mensaje: str, codigo: int = 400):
        super().__init__(mensaje)
        self.codigo = codigo


# ---------------------------------------------------------------- gastos.csv

def ruta_gastos() -> Path:
    return G.carpeta_icloud(G.cargar_config()) / "gastos.csv"


def leer_lineas(ruta: Path) -> list[str]:
    if not ruta.exists():
        return [G.ENCABEZADO_GASTOS]
    return ruta.read_text(encoding="utf-8-sig").splitlines()


def escribir_lineas(ruta: Path, lineas: list[str]):
    # Sin salto final: el Atajo agrega "\n<gasto>" al anexar
    contenido = "\n".join(l.rstrip("\r") for l in lineas)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(contenido, encoding="utf-8", newline="\n")
    os.replace(tmp, ruta)


def limpiar(texto) -> str:
    t = str(texto or "").replace("|", "/").replace("\r", " ").replace("\n", " ").strip()
    return t


def linea_de_gasto(d: dict) -> str:
    cfg = G.cargar_config()
    tarjetas = {t["nombre"] for t in cfg["tarjetas"]}
    categorias = {c["nombre"] for c in cfg["categorias"]}
    fecha_txt = limpiar(d.get("fecha"))
    try:
        fecha = datetime.fromisoformat(fecha_txt.replace("T", " "))
    except ValueError:
        raise ErrorUsuario(f"Fecha no válida: {fecha_txt!r}")
    tarjeta, categoria, desc = limpiar(d.get("tarjeta")), limpiar(d.get("categoria")), limpiar(d.get("descripcion"))
    if tarjeta not in tarjetas:
        raise ErrorUsuario(f"Tarjeta desconocida: {tarjeta!r}")
    if categoria not in categorias:
        raise ErrorUsuario(f"Categoría desconocida: {categoria!r}")
    if not desc:
        raise ErrorUsuario("Falta la descripción")
    try:
        monto = G.numero(d.get("monto"))
        meses = int(G.numero(d.get("meses") or 1))
    except ValueError:
        raise ErrorUsuario("Monto o meses no válidos")
    if monto <= 0:
        raise ErrorUsuario("El monto debe ser mayor a 0")
    if not 1 <= meses <= 48:
        raise ErrorUsuario("Meses debe estar entre 1 y 48")
    monto_txt = f"{monto:.2f}".rstrip("0").rstrip(".")
    return f"{fecha:%Y-%m-%d %H:%M}|{tarjeta}|{categoria}|{desc}|{monto_txt}|{meses}"


def ubicar(lineas: list[str], gid: str, texto_original: str) -> int:
    """Índice (0-based) de la línea del gasto; verifica que no haya cambiado desde que se leyó."""
    try:
        n = int(str(gid).removeprefix("g:"))
    except ValueError:
        raise ErrorUsuario("Gasto no válido")
    i = n - 1
    if 0 <= i < len(lineas) and lineas[i].strip() == texto_original.strip():
        return i
    # El archivo cambió (p. ej. llegó un gasto del iPhone): buscar por contenido
    coincidencias = [k for k, l in enumerate(lineas) if l.strip() == texto_original.strip()]
    if len(coincidencias) == 1:
        return coincidencias[0]
    raise ErrorUsuario("El gasto cambió en el archivo desde que lo abriste. Recarga la página.", 409)


def agregar_gasto(d: dict):
    ruta = ruta_gastos()
    lineas = leer_lineas(ruta)
    while lineas and not lineas[-1].strip():
        lineas.pop()
    lineas.append(linea_de_gasto(d))
    escribir_lineas(ruta, lineas)


def editar_gasto(d: dict):
    ruta = ruta_gastos()
    lineas = leer_lineas(ruta)
    i = ubicar(lineas, d.get("id"), d.get("texto", ""))
    lineas[i] = linea_de_gasto(d)
    escribir_lineas(ruta, lineas)


def borrar_gasto(d: dict):
    ruta = ruta_gastos()
    lineas = leer_lineas(ruta)
    i = ubicar(lineas, d.get("id"), d.get("texto", ""))
    del lineas[i]
    escribir_lineas(ruta, lineas)


# ---------------------------------------------------------------- config.json

def guardar_config(cfg: dict):
    """Escribe config.json legible: una tarjeta / categoría / fijo por línea."""
    partes = ["{"]
    claves = list(cfg)
    for n, k in enumerate(claves):
        v = cfg[k]
        coma = "," if n < len(claves) - 1 else ""
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            filas = [f'    {json.dumps(x, ensure_ascii=False)}' for x in v]
            partes.append(f'  {json.dumps(k)}: [\n' + ",\n".join(filas) + f"\n  ]{coma}")
        else:
            partes.append(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}{coma}")
    partes.append("}")
    tmp = G.CONFIG.with_suffix(".tmp")
    tmp.write_text("\n".join(partes) + "\n", encoding="utf-8")
    os.replace(tmp, G.CONFIG)


def entero_si_se_puede(x: float):
    x = round(x, 2)
    return int(x) if x == int(x) else x


def guardar_fijos(lista: list):
    cfg = G.cargar_config()
    tarjetas = {t["nombre"] for t in cfg["tarjetas"]}
    categorias = {c["nombre"] for c in cfg["categorias"]}
    limpios = []
    for fx in lista:
        nombre = limpiar(fx.get("nombre"))
        if not nombre:
            raise ErrorUsuario("Un gasto fijo no tiene nombre")
        if fx.get("tarjeta") not in tarjetas:
            raise ErrorUsuario(f"{nombre}: tarjeta desconocida")
        if fx.get("categoria") not in categorias:
            raise ErrorUsuario(f"{nombre}: categoría desconocida")
        dia = int(G.numero(fx.get("dia") or 0))
        if not 1 <= dia <= 31:
            raise ErrorUsuario(f"{nombre}: el día debe estar entre 1 y 31")
        monto = G.numero(fx.get("monto"))
        nuevo = {"nombre": nombre, "monto": entero_si_se_puede(monto), "tarjeta": fx["tarjeta"], "categoria": fx["categoria"],
                 "dia": dia, "activo": bool(fx.get("activo", True)), "por_confirmar": bool(fx.get("por_confirmar"))}
        for k in ("desde", "hasta"):
            if fx.get(k):
                nuevo[k] = str(fx[k])[:10]
        limpios.append(nuevo)
    cfg["gastos_fijos"] = limpios
    guardar_config(cfg)


def guardar_ajustes(d: dict):
    cfg = G.cargar_config()
    if "presupuesto_periodo" in d:
        p = G.numero(d["presupuesto_periodo"])
        if p <= 0:
            raise ErrorUsuario("El presupuesto debe ser mayor a 0")
        cfg["presupuesto_periodo"] = entero_si_se_puede(p)
    if "tarjetas" in d:
        actuales = {t["nombre"]: t for t in cfg["tarjetas"]}
        for t in d["tarjetas"]:
            if t.get("nombre") in actuales:
                orig = actuales[t["nombre"]]
                if orig.get("tipo") == "credito":
                    if t.get("corte"):
                        orig["corte"] = max(1, min(31, int(G.numero(t["corte"]))))
                    if t.get("dias_para_pagar"):
                        orig["dias_para_pagar"] = max(1, min(60, int(G.numero(t["dias_para_pagar"]))))
                orig["activa"] = bool(t.get("activa", True))
    guardar_config(cfg)


# ---------------------------------------------------------------- msi_iniciales.csv

def guardar_msi(cambios: list):
    """Solo cambia nombre_sugerido y categoria de cada fila (índice)."""
    cfg = G.cargar_config()
    categorias = {c["nombre"] for c in cfg["categorias"]}
    with open(G.MSI_INICIALES, encoding="utf-8-sig") as f:
        lector = csv.DictReader(f)
        campos = lector.fieldnames
        filas = list(lector)
    for c in cambios:
        i = int(c["fila"])
        if not 0 <= i < len(filas):
            raise ErrorUsuario("Fila de MSI no válida")
        if c.get("categoria") and c["categoria"] not in categorias:
            raise ErrorUsuario(f"Categoría desconocida: {c['categoria']}")
        if "nombre" in c:
            filas[i]["nombre_sugerido"] = limpiar(c["nombre"]) or filas[i]["descripcion_banco"]
        if c.get("categoria"):
            filas[i]["categoria"] = c["categoria"]
    salida = io.StringIO()
    w = csv.DictWriter(salida, fieldnames=campos, lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    G.MSI_INICIALES.write_text(salida.getvalue(), encoding="utf-8")


# ---------------------------------------------------------------- agente (conciliación y recomendaciones)

def datos_agente() -> dict:
    rec = A.AGENTE / "recomendaciones.json"
    try:
        recomendaciones = json.loads(rec.read_text(encoding="utf-8")) if rec.exists() else None
    except ValueError:
        recomendaciones = {"error": "recomendaciones.json no es un JSON válido"}
    try:
        pendientes = [Path(p["pdf"]).name for p in A.pendientes()]
    except Exception:  # noqa: BLE001
        pendientes = []
    try:
        faltan = AL.escribir_alertas()["faltan"]
        RD.escribir_estado()
    except Exception as e:  # noqa: BLE001
        sys.stdout.write(f"No se pudieron escribir las alertas: {e}\n")
        faltan = AL.estados_faltantes()
    return {"conciliaciones": C.todas(), "recomendaciones": recomendaciones, "pdfs_pendientes": pendientes,
            "estados_faltantes": faltan}


def omitir_estado(d: dict):
    tarjeta, corte = str(d.get("tarjeta", "")), str(d.get("corte", ""))[:10]
    if tarjeta not in {t["nombre"] for t in G.cargar_config()["tarjetas"]}:
        raise ErrorUsuario("Tarjeta desconocida")
    AL.omitir(tarjeta, corte, quitar=bool(d.get("quitar")))
    AL.escribir_alertas()


# ---------------------------------------------------------------- agente en segundo plano (Claude Code, plan actual)

TRABAJOS: dict[str, dict] = {}
CARPETA_ICLOUD_PDF = lambda: str(G.carpeta_icloud(G.cargar_config()) / "Estados de cuenta")  # noqa: E731

SIN_USUARIO = ("Corres desde el sitio web local, sin nadie a quien preguntar: si algo es ambiguo, decide lo más "
               "razonable, anótalo y continúa. Al final responde en español con un resumen corto (máximo 10 líneas, "
               "sin tablas). No le pidas recargar la página ni escribir comandos: el sitio se actualiza solo.")
TAREAS = {
    "conciliar": f"/conciliar-estado {SIN_USUARIO} Si la tarjeta de un PDF no corresponde a ninguna de config.json, sáltalo y dilo.",
    "recomendaciones": f"/recomendaciones {SIN_USUARIO}",
}
HERRAMIENTAS_TAREA = ["Bash(python app/agente_datos.py:*)", "Bash(python app/conciliar.py:*)",
                      "Read", "Glob", "Grep", "Skill", "Edit(data/agente/**)", "Write(data/agente/**)"]
CHAT_SISTEMA = (
    "Eres el asistente de finanzas personales del usuario dentro de su sitio de Control de Gastos. Respondes en "
    "español de México, breve y concreto, con sus números. Para conocer sus datos corre "
    "`python app/agente_datos.py resumen` (presupuesto, periodos del 15 al 14, categorías, gastos fijos, meses sin "
    "intereses, conciliaciones) y si hace falta lee config.json, data/msi_iniciales.csv o data/agente/*. "
    "No modificas archivos: si te pide cambiar algo, dile en qué pestaña del sitio hacerlo. Hablas de presupuesto, "
    "hábitos, deudas de tarjeta y meses sin intereses; no das asesoría de inversión. No inventes datos. "
    "Usa formato simple: párrafos cortos, listas con guiones y **negritas**; sin tablas ni encabezados."
)
MODELO_CHAT = os.environ.get("GASTOS_MODELO_CHAT", "sonnet")
HERRAMIENTAS_CHAT = ["Bash(python app/agente_datos.py resumen)", "Read", "Glob", "Grep"]


def claude_exe() -> str | None:
    return shutil.which("claude") or next((str(p) for p in [Path.home() / ".local" / "bin" / "claude.exe"] if p.exists()), None)


def lanzar(tipo: str, args: list[str], limite_seg: int) -> str:
    exe = claude_exe()
    if not exe:
        raise ErrorUsuario("No encontré Claude Code en esta computadora (comando 'claude').")
    tid = uuid.uuid4().hex[:12]
    t = {"id": tid, "tipo": tipo, "estado": "corriendo", "inicio": time.time(), "resultado": "", "error": "", "sesion": None}
    TRABAJOS[tid] = t

    def correr():
        try:
            p = subprocess.run([exe, "-p", *args, "--output-format", "json"], cwd=G.RAIZ, capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=limite_seg,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            salida = p.stdout.decode("utf-8", "replace").strip()
            try:
                j = json.loads(salida.splitlines()[-1] if salida else "{}")
            except ValueError:
                j = {}
            t["sesion"] = j.get("session_id")
            if p.returncode == 0 and not j.get("is_error"):
                t["resultado"], t["estado"] = j.get("result") or salida, "listo"
            else:
                err = j.get("result") or p.stderr.decode("utf-8", "replace").strip() or salida
                t["error"], t["estado"] = (err or f"Claude terminó con código {p.returncode}")[-1500:], "error"
        except subprocess.TimeoutExpired:
            t["error"], t["estado"] = f"El agente tardó más de {limite_seg // 60} minutos y se detuvo.", "error"
        except Exception as e:  # noqa: BLE001
            t["error"], t["estado"] = f"{type(e).__name__}: {e}", "error"
        t["fin"] = time.time()

    threading.Thread(target=correr, daemon=True).start()
    return tid


def ejecutar_tarea(d: dict) -> dict:
    tarea = d.get("tarea")
    if tarea not in TAREAS:
        raise ErrorUsuario("Tarea desconocida")
    if any(t["estado"] == "corriendo" and t["tipo"] in TAREAS for t in TRABAJOS.values()):
        raise ErrorUsuario("El agente ya está trabajando en algo; espera a que termine.", 409)
    args = [TAREAS[tarea], "--allowedTools", *HERRAMIENTAS_TAREA]
    if Path(CARPETA_ICLOUD_PDF()).is_dir():
        args += ["--add-dir", CARPETA_ICLOUD_PDF()]
    return {"trabajo": lanzar(tarea, args, 15 * 60)}


def chat(d: dict) -> dict:
    mensaje = str(d.get("mensaje") or "").strip()
    if not mensaje:
        raise ErrorUsuario("Escribe una pregunta")
    if len(mensaje) > 4000:
        raise ErrorUsuario("La pregunta es demasiado larga")
    # Sonnet: rinde igual para preguntas sobre los datos y consume mucho menos del plan que Opus
    args = [mensaje, "--model", MODELO_CHAT, "--append-system-prompt", CHAT_SISTEMA, "--allowedTools", *HERRAMIENTAS_CHAT,
            "--disallowedTools", "Edit", "Write", "NotebookEdit", "WebFetch", "WebSearch"]
    sesion = str(d.get("sesion") or "")
    if sesion:
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", sesion):
            raise ErrorUsuario("Conversación no válida")
        args += ["--resume", sesion]
    return {"trabajo": lanzar("chat", args, 5 * 60)}


def estado_trabajo(tid: str) -> dict:
    t = TRABAJOS.get(tid)
    if not t:
        raise ErrorUsuario("No encontré ese trabajo (¿se reinició el sitio?)", 404)
    return {**t, "segundos": int((t.get("fin") or time.time()) - t["inicio"])}


def archivo_conciliacion(nombre: str) -> str:
    nombre = Path(str(nombre)).name
    if not (C.CONCILIACIONES / nombre).exists() or not (C.ESTADOS / nombre).exists():
        raise ErrorUsuario("No encontré esa conciliación")
    return nombre


def accion_conciliacion(d: dict):
    accion = d.get("accion")
    if accion not in ("ignorado", None):
        raise ErrorUsuario("Acción no válida")
    C.marcar(archivo_conciliacion(d.get("archivo")), str(d.get("uid")), accion)


def agregar_desde_conciliacion(d: dict):
    nombre = archivo_conciliacion(d.get("archivo"))
    agregar_gasto(d.get("gasto") or {})
    C.marcar(nombre, str(d.get("uid")), "agregado")


# ---------------------------------------------------------------- HTTP

RUTAS_POST = {
    "/api/agente/ejecutar": ejecutar_tarea,
    "/api/agente/chat": chat,
    "/api/agente/omitir-estado": omitir_estado,
    "/api/conciliacion/accion": accion_conciliacion,
    "/api/conciliacion/agregar": agregar_desde_conciliacion,
    "/api/gasto/agregar": agregar_gasto,
    "/api/gasto/editar": editar_gasto,
    "/api/gasto/borrar": borrar_gasto,
    "/api/fijos": lambda d: guardar_fijos(d["fijos"]),
    "/api/ajustes": guardar_ajustes,
    "/api/msi": lambda d: guardar_msi(d["cambios"]),
}


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            sys.stdout.write(f"{datetime.now():%H:%M:%S} {fmt % args}\n")

    def responder(self, codigo: int, cuerpo: bytes, tipo: str):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def json(self, codigo: int, obj):
        self.responder(codigo, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta in ("/", "/index.html"):
            self.responder(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif ruta == "/api/datos":
            try:
                with CANDADO:
                    self.json(200, G.calcular())
            except Exception as e:  # noqa: BLE001
                self.json(500, {"error": f"{type(e).__name__}: {e}"})
        elif ruta.startswith("/api/agente/trabajo/"):
            try:
                self.json(200, estado_trabajo(ruta.rsplit("/", 1)[-1]))
            except ErrorUsuario as e:
                self.json(e.codigo, {"error": str(e)})
        elif ruta == "/api/agente/activo":
            activos = [estado_trabajo(t["id"]) for t in TRABAJOS.values() if t["tipo"] in TAREAS and t["estado"] == "corriendo"]
            self.json(200, {"activo": activos[0] if activos else None})
        elif ruta == "/api/agente":
            try:
                with CANDADO:
                    self.json(200, datos_agente())
            except Exception as e:  # noqa: BLE001
                self.json(500, {"error": f"{type(e).__name__}: {e}"})
        else:
            self.responder(404, b"No encontrado", "text/plain")

    def do_POST(self):
        ruta = self.path.split("?")[0]
        # Solo peticiones desde este mismo sitio
        origen = self.headers.get("Origin", "")
        if origen and origen not in (f"http://localhost:{PUERTO}", f"http://127.0.0.1:{PUERTO}"):
            return self.json(403, {"error": "Origen no permitido"})
        try:
            largo = int(self.headers.get("Content-Length") or 0)
            datos = json.loads(self.rfile.read(largo) or b"{}")
            with CANDADO:
                if ruta == "/api/excel":
                    G.main()
                    return self.json(200, {"ok": True, "ruta": str(G.SALIDA / "Reporte Gastos.xlsx")})
                accion = RUTAS_POST.get(ruta)
                if not accion:
                    return self.json(404, {"error": "Ruta desconocida"})
                res = accion(datos)
            self.json(200, res if isinstance(res, dict) else {"ok": True})
        except ErrorUsuario as e:
            self.json(e.codigo, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            self.json(500, {"error": f"{type(e).__name__}: {e}"})


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    url = f"http://localhost:{PUERTO}"
    print(f"Control de Gastos en {url}  (cierra esta ventana para apagarlo)")
    if "--sin-navegador" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
