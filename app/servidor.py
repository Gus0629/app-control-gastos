"""Sitio web local del control de gastos.

Sirve app/web/index.html y una pequeña API para leer y editar:
  - gastos capturados (iCloud Drive/Gastos/gastos.csv)
  - gastos fijos y presupuesto (config.json)
  - nombres y categorías de los MSI iniciales (data/msi_iniciales.csv)

Uso:  python app/servidor.py                 → abre http://localhost:8765
      python app/servidor.py --auto-apagar   → se apaga solo unos minutos después de cerrar la pestaña
Solo escucha en esta computadora (127.0.0.1).
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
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
import claude_local as CL  # noqa: E402
import rutas  # noqa: E402
from version import VERSION  # noqa: E402

PUERTO = int(os.environ.get("GASTOS_PUERTO", "8765"))
WEB = rutas.CODIGO / "app" / "web"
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


# ---------------------------------------------------------------- pagos a tarjetas (data/pagos.json)

def escribir_pagos(d: dict):
    G.PAGOS.parent.mkdir(parents=True, exist_ok=True)
    tmp = G.PAGOS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, G.PAGOS)


def pago_tarjeta_y_corte(d: dict) -> tuple[str, str]:
    tarjeta = limpiar(d.get("tarjeta"))
    t = next((x for x in G.cargar_config()["tarjetas"] if x["nombre"] == tarjeta), None)
    if not t or t.get("tipo") != "credito":
        raise ErrorUsuario(f"Tarjeta de crédito desconocida: {tarjeta!r}")
    try:
        corte = G.date.fromisoformat(limpiar(d.get("corte"))[:10]).isoformat()
    except ValueError:
        raise ErrorUsuario("Elige el estado de cuenta (fecha de corte)")
    return tarjeta, corte


def monto_opcional(valor, que: str):
    if valor in (None, ""):
        return None
    try:
        x = round(G.numero(str(valor)), 2)
    except ValueError:
        raise ErrorUsuario(f"{que}: monto no válido")
    if x < 0 or x > 10_000_000:
        raise ErrorUsuario(f"{que}: monto no válido")
    return x


def guardar_estado_y_pago(d: dict):
    """Monto real del estado de cuenta (opcional) y un pago (opcional) a ese estado."""
    tarjeta, corte = pago_tarjeta_y_corte(d)
    datos = G.cargar_pagos()
    if "pago_no_intereses" in d or "minimo" in d or "limite" in d:
        clave = f"{tarjeta}|{corte}"
        limite = limpiar(d.get("limite"))[:10] or None
        if limite:
            try:
                limite = G.date.fromisoformat(limite).isoformat()
            except ValueError:
                raise ErrorUsuario("Fecha límite de pago no válida")
        estado = {k: v for k, v in {"pago_no_intereses": monto_opcional(d.get("pago_no_intereses"), "Pago para no generar intereses"),
                                     "minimo": monto_opcional(d.get("minimo"), "Pago mínimo"), "limite": limite}.items() if v is not None}
        if estado:
            datos["estados"][clave] = estado
        else:
            datos["estados"].pop(clave, None)
    monto = monto_opcional(d.get("monto"), "Monto pagado")
    if monto:
        try:
            fecha = G.date.fromisoformat(limpiar(d.get("fecha"))[:10]).isoformat()
        except ValueError:
            raise ErrorUsuario("Fecha del pago no válida")
        datos["pagos"].append({"id": uuid.uuid4().hex[:10], "tarjeta": tarjeta, "corte": corte, "fecha": fecha,
                               "monto": monto, "nota": limpiar(d.get("nota"))[:80]})
        datos["pagos"].sort(key=lambda p: (p["fecha"], p["tarjeta"]))
    escribir_pagos(datos)


def borrar_pago(d: dict):
    datos = G.cargar_pagos()
    antes = len(datos["pagos"])
    datos["pagos"] = [p for p in datos["pagos"] if p.get("id") != d.get("id")]
    if len(datos["pagos"]) == antes:
        raise ErrorUsuario("Ese pago ya no existe. Recarga la página.", 409)
    escribir_pagos(datos)


# ---------------------------------------------------------------- config.json

guardar_config = G.guardar_config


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


def presupuesto_valido(valor) -> float:
    try:
        p = G.numero(valor)
    except ValueError:
        raise ErrorUsuario("Presupuesto no válido")
    if p <= 0:
        raise ErrorUsuario("El presupuesto debe ser mayor a 0")
    return entero_si_se_puede(p)


def dia_valido(valor, que: str) -> int:
    try:
        dia = int(G.numero(valor))
    except ValueError:
        raise ErrorUsuario(f"{que}: día no válido")
    if not 1 <= dia <= 31:
        raise ErrorUsuario(f"{que}: el día debe estar entre 1 y 31")
    return dia


def guardar_ajustes(d: dict):
    cfg = G.cargar_config()
    if "presupuesto_periodo" in d:
        cfg["presupuesto_periodo"] = presupuesto_valido(d["presupuesto_periodo"])
    if "dia_inicio_periodo" in d:
        dia = dia_valido(d["dia_inicio_periodo"], "Día de pago")
        if dia > 28:
            raise ErrorUsuario("El día de pago debe estar entre 1 y 28 (no todos los meses tienen 29, 30 o 31)")
        cfg["dia_inicio_periodo"] = dia
    if "dias_desfase_corte" in d:
        try:
            desfase = int(str(d["dias_desfase_corte"]).strip() or 0)
        except ValueError:
            raise ErrorUsuario("Días antes del corte: número no válido")
        if not 0 <= desfase <= 5:
            raise ErrorUsuario("Días antes del corte: debe estar entre 0 y 5")
        cfg["dias_desfase_corte"] = desfase
    if "inicio" in d:
        try:
            cfg["inicio"] = datetime.fromisoformat(str(d["inicio"])[:10]).date().isoformat()
        except ValueError:
            raise ErrorUsuario("Fecha de inicio no válida")
    if "carpeta_icloud" in d:
        cfg["carpeta_icloud"] = str(d["carpeta_icloud"] or "").strip()
    if "notas_agente" in d:
        cfg["notas_agente"] = str(d["notas_agente"] or "").strip()[:2000]
    guardar_config(cfg)


# ---------------------------------------------------------------- tarjetas y categorías (con renombrado)

def usos(campo: str, nombre: str) -> int:
    """Cuántos gastos, fijos y MSI usan esa tarjeta o categoría."""
    col = {"tarjeta": 1, "categoria": 2}[campo]
    n = 0
    for l in leer_lineas(ruta_gastos()):
        partes = l.split("|")
        if len(partes) > col and not l.lower().startswith("fecha|") and partes[col].strip() == nombre:
            n += 1
    n += sum(1 for fx in G.cargar_config().get("gastos_fijos", []) if fx.get(campo) == nombre)
    if G.MSI_INICIALES.exists():
        with open(G.MSI_INICIALES, encoding="utf-8-sig") as f:
            n += sum(1 for r in csv.DictReader(f) if r.get(campo) == nombre)
    return n


def renombrar_en_datos(campo: str, viejo: str, nuevo: str):
    """Cambia el nombre en gastos.csv, gastos fijos, MSI y resultados del agente."""
    col = {"tarjeta": 1, "categoria": 2}[campo]
    ruta = ruta_gastos()
    if ruta.exists():
        lineas, cambio = leer_lineas(ruta), False
        for i, l in enumerate(lineas):
            partes = l.split("|")
            if len(partes) > col and not l.lower().startswith("fecha|") and partes[col].strip() == viejo:
                partes[col] = nuevo
                lineas[i], cambio = "|".join(partes), True
        if cambio:
            escribir_lineas(ruta, lineas)
    cfg = G.cargar_config()
    for fx in cfg.get("gastos_fijos", []):
        if fx.get(campo) == viejo:
            fx[campo] = nuevo
    guardar_config(cfg)
    if G.MSI_INICIALES.exists():
        with open(G.MSI_INICIALES, encoding="utf-8-sig") as f:
            lector = csv.DictReader(f)
            campos, filas = lector.fieldnames, list(lector)
        if any(r.get(campo) == viejo for r in filas):
            for r in filas:
                if r.get(campo) == viejo:
                    r[campo] = nuevo
            escribir_msi(campos, filas)
    if campo == "tarjeta":  # conciliaciones y avisos omitidos guardan el nombre de la tarjeta
        for carpeta in (C.ESTADOS, C.CONCILIACIONES):
            for r in carpeta.glob("*.json") if carpeta.exists() else []:
                try:
                    j = json.loads(r.read_text(encoding="utf-8"))
                except ValueError:
                    continue
                if j.get("tarjeta") == viejo:
                    j["tarjeta"] = nuevo
                    r.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
        pg = G.cargar_pagos()
        if any(p.get("tarjeta") == viejo for p in pg["pagos"]) or any(k.startswith(viejo + "|") for k in pg["estados"]):
            for p in pg["pagos"]:
                if p.get("tarjeta") == viejo:
                    p["tarjeta"] = nuevo
            pg["estados"] = {(nuevo + k[len(viejo):] if k.startswith(viejo + "|") else k): v for k, v in pg["estados"].items()}
            escribir_pagos(pg)
        omit = AL.omitidos()
        if any(k.startswith(viejo + "|") for k in omit):
            AL.OMITIDOS.write_text(json.dumps(sorted(nuevo + k[len(viejo):] if k.startswith(viejo + "|") else k for k in omit),
                                              ensure_ascii=False, indent=1), encoding="utf-8")


def tarjeta_limpia(t: dict) -> dict:
    nombre = limpiar(t.get("nombre"))
    if not nombre:
        raise ErrorUsuario("Una tarjeta no tiene nombre")
    if len(nombre) > 40:
        raise ErrorUsuario(f"{nombre}: el nombre es muy largo")
    tipo = t.get("tipo")
    if tipo not in ("credito", "debito"):
        raise ErrorUsuario(f"{nombre}: elige crédito o débito")
    nueva = {"nombre": nombre, "tipo": tipo}
    if tipo == "credito":
        nueva["corte"] = dia_valido(t.get("corte"), f"{nombre}, día de corte")
        try:
            dias = int(G.numero(t.get("dias_para_pagar") or 20))
        except ValueError:
            raise ErrorUsuario(f"{nombre}: días para pagar no válidos")
        nueva["dias_para_pagar"] = max(1, min(60, dias))
    nueva["activa"] = bool(t.get("activa", True))
    nueva["fuera_presupuesto"] = bool(t.get("fuera_presupuesto", False))
    return nueva


def guardar_tarjetas(lista: list):
    """Lista completa de tarjetas. `original` = nombre anterior (para renombrar); sin `original` = nueva."""
    cfg = G.cargar_config()
    actuales = {t["nombre"]: t for t in cfg["tarjetas"]}
    nuevas, renombres = [], []
    for t in lista:
        limpia = tarjeta_limpia(t)
        orig = t.get("original")
        if orig and orig in actuales:
            # conserva campos extra que no edita el sitio
            limpia = {**{k: v for k, v in actuales[orig].items() if k not in ("corte", "dias_para_pagar")}, **limpia}
            if orig != limpia["nombre"]:
                renombres.append((orig, limpia["nombre"]))
        nuevas.append(limpia)
    nombres = [t["nombre"] for t in nuevas]
    if len(set(n.lower() for n in nombres)) != len(nombres):
        raise ErrorUsuario("Hay dos tarjetas con el mismo nombre")
    if not nuevas:
        raise ErrorUsuario("Debe haber al menos una tarjeta")
    quedan = {t.get("original") for t in lista if t.get("original")}
    for nombre in actuales:
        if nombre not in quedan and usos("tarjeta", nombre):
            raise ErrorUsuario(f"{nombre} tiene movimientos: en lugar de borrarla, desmarca \"Activa\".")
    for viejo, nuevo in renombres:
        renombrar_en_datos("tarjeta", viejo, nuevo)
    cfg = G.cargar_config()
    cfg["tarjetas"] = nuevas
    guardar_config(cfg)


def id_categoria(nombre: str, usados: set[str]) -> str:
    import unicodedata
    base = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")[:24] or "cat"
    cid, n = base, 2
    while cid in usados:
        cid, n = f"{base}_{n}", n + 1
    return cid


def guardar_categorias(lista: list):
    """Lista completa de categorías en orden. `original` = nombre anterior; sin `original` = nueva."""
    cfg = G.cargar_config()
    actuales = {c["nombre"]: c for c in cfg["categorias"]}
    usados = {c["id"] for c in cfg["categorias"]}
    nuevas, renombres = [], []
    for c in lista:
        nombre = limpiar(c.get("nombre"))
        if not nombre:
            raise ErrorUsuario("Una categoría no tiene nombre")
        if len(nombre) > 40:
            raise ErrorUsuario(f"{nombre}: el nombre es muy largo")
        orig = c.get("original")
        if orig and orig in actuales:
            nueva = {**actuales[orig], "nombre": nombre}
            if orig != nombre:
                renombres.append((orig, nombre))
        else:
            nueva = {"nombre": nombre, "id": id_categoria(nombre, usados)}
            usados.add(nueva["id"])
        nuevas.append(nueva)
    nombres = [c["nombre"] for c in nuevas]
    if len(set(n.lower() for n in nombres)) != len(nombres):
        raise ErrorUsuario("Hay dos categorías con el mismo nombre")
    if not nuevas:
        raise ErrorUsuario("Debe haber al menos una categoría")
    quedan = {c.get("original") for c in lista if c.get("original")}
    for nombre in actuales:
        if nombre not in quedan and usos("categoria", nombre):
            raise ErrorUsuario(f"{nombre} tiene movimientos: no se puede borrar (puedes cambiarle el nombre).")
    for viejo, nuevo in renombres:
        renombrar_en_datos("categoria", viejo, nuevo)
    cfg = G.cargar_config()
    cfg["categorias"] = nuevas
    guardar_config(cfg)


# ---------------------------------------------------------------- asistente de primera vez

def asistente(d: dict):
    cfg = G.cargar_config()
    presupuesto = presupuesto_valido(d.get("presupuesto_periodo"))
    dia = dia_valido(d.get("dia_inicio_periodo"), "Día de pago")
    if dia > 28:
        raise ErrorUsuario("El día de pago debe estar entre 1 y 28 (no todos los meses tienen 29, 30 o 31)")
    tarjetas = [tarjeta_limpia(t) for t in d.get("tarjetas") or []]
    if not tarjetas:
        raise ErrorUsuario("Agrega al menos una tarjeta (puede ser tu tarjeta de débito o \"Efectivo\")")
    nombres = [t["nombre"].lower() for t in tarjetas]
    if len(set(nombres)) != len(nombres):
        raise ErrorUsuario("Hay dos tarjetas con el mismo nombre")
    cfg.update({"configurado": True, "presupuesto_periodo": presupuesto, "dia_inicio_periodo": dia,
                "inicio": G.inicio_periodo(G.hoy_(), dia).isoformat(), "tarjetas": tarjetas})
    guardar_config(cfg)
    G.calcular()  # crea la carpeta Gastos en iCloud con lo que necesita el Atajo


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
    escribir_msi(campos, filas)


CAMPOS_MSI = ["tarjeta", "fecha_compra", "descripcion_banco", "nombre_sugerido", "categoria", "monto_original",
              "mensualidad", "pago_actual", "total_pagos", "saldo_pendiente", "tasa", "corte_del_pago_actual"]


def leer_msi() -> tuple[list[str], list[dict]]:
    if not G.MSI_INICIALES.exists():
        return CAMPOS_MSI, []
    with open(G.MSI_INICIALES, encoding="utf-8-sig") as f:
        lector = csv.DictReader(f)
        return lector.fieldnames or CAMPOS_MSI, list(lector)


def escribir_msi(campos: list[str], filas: list[dict]):
    salida = io.StringIO()
    w = csv.DictWriter(salida, fieldnames=campos, lineterminator="\n")
    w.writeheader()
    w.writerows(filas)
    G.MSI_INICIALES.parent.mkdir(parents=True, exist_ok=True)
    G.MSI_INICIALES.write_text(salida.getvalue(), encoding="utf-8")


def agregar_msi(d: dict):
    """Compra a meses que ya venía de antes de usar la app (no se capturó en el iPhone)."""
    cfg = G.cargar_config()
    t = next((x for x in cfg["tarjetas"] if x["nombre"] == d.get("tarjeta")), None)
    if not t:
        raise ErrorUsuario("Elige una tarjeta")
    if t.get("tipo") != "credito" or not t.get("corte"):
        raise ErrorUsuario("Las compras a meses van en una tarjeta de crédito con día de corte")
    if d.get("categoria") not in {c["nombre"] for c in cfg["categorias"]}:
        raise ErrorUsuario("Elige una categoría")
    desc = limpiar(d.get("descripcion"))
    if not desc:
        raise ErrorUsuario("Falta la descripción")
    try:
        monto = G.numero(d.get("monto"))
        meses = int(G.numero(d.get("meses")))
        pagados = int(G.numero(d.get("pagados") or 0))
        compra = datetime.fromisoformat(str(d.get("fecha_compra"))[:10]).date()
    except ValueError:
        raise ErrorUsuario("Revisa el monto, los meses y la fecha")
    if monto <= 0:
        raise ErrorUsuario("El monto debe ser mayor a 0")
    if not 2 <= meses <= 48:
        raise ErrorUsuario("Los meses deben estar entre 2 y 48")
    if not 0 <= pagados < meses:
        raise ErrorUsuario("Las mensualidades pagadas deben ser menos que el total")
    mens = round(monto / meses, 2)
    # la última mensualidad pagada cayó en el último corte que ya pasó
    hoy = G.hoy_()
    corte = G.corte_del_ciclo(hoy, t["corte"])
    if corte > hoy:
        a, m = G.sumar_meses(corte.year, corte.month, -1)
        corte = G.dia_seguro(a, m, t["corte"])
    campos, filas = leer_msi()
    filas.append({k: "" for k in campos} | {
        "tarjeta": t["nombre"], "fecha_compra": compra.isoformat(), "descripcion_banco": desc, "nombre_sugerido": desc,
        "categoria": d["categoria"], "monto_original": f"{monto:.2f}", "mensualidad": f"{mens:.2f}",
        "pago_actual": str(pagados), "total_pagos": str(meses), "saldo_pendiente": f"{monto - mens * pagados:.2f}",
        "tasa": "0", "corte_del_pago_actual": corte.isoformat()})
    escribir_msi(campos, filas)


def borrar_msi(d: dict):
    campos, filas = leer_msi()
    try:
        i = int(d.get("fila"))
    except (TypeError, ValueError):
        raise ErrorUsuario("Fila de MSI no válida")
    if not 0 <= i < len(filas):
        raise ErrorUsuario("Fila de MSI no válida")
    del filas[i]
    escribir_msi(campos, filas)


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
CMD_DATOS, CMD_CONCILIAR = CL.comandos()
HERRAMIENTAS_TAREA = [f"Bash({CMD_DATOS}:*)", f"Bash({CMD_CONCILIAR}:*)",
                      "Read", "Glob", "Grep", "Skill", "Edit(data/agente/**)", "Write(data/agente/**)"]
CHAT_SISTEMA = (
    "Eres el asistente de finanzas personales del usuario dentro de su sitio de Control de Gastos. Respondes en "
    "español de México, breve y concreto, con sus números. Para conocer sus datos corre "
    f"`{CMD_DATOS} resumen` (presupuesto, periodos de pago, categorías, gastos fijos, meses sin "
    "intereses, conciliaciones, estado de cada tarjeta con lo ya pagado y lo que falta, saldos de vales) y si "
    "hace falta lee config.json, data/msi_iniciales.csv, data/pagos.json o data/agente/*. "
    "No modificas archivos: si te pide cambiar algo, dile en qué pestaña del sitio hacerlo. Hablas de presupuesto, "
    "hábitos, deudas de tarjeta y meses sin intereses; no das asesoría de inversión. No inventes datos. "
    "Usa formato simple: párrafos cortos, listas con guiones y **negritas**; sin tablas ni encabezados."
)
MODELO_CHAT = os.environ.get("GASTOS_MODELO_CHAT", "sonnet")
HERRAMIENTAS_CHAT = [f"Bash({CMD_DATOS} resumen)", "Read", "Glob", "Grep"]
claude_exe = CL.ejecutable


def lanzar(tipo: str, args: list[str], limite_seg: int) -> str:
    exe = claude_exe()
    if not exe:
        raise ErrorUsuario("Esta función está disponible con Claude: instala Claude Code e inicia sesión.")
    CL.preparar_agente()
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


# ---------------------------------------------------------------- información de la app y apagado automático

ULTIMO_LATIDO = time.time()
SERVIDOR: ThreadingHTTPServer | None = None


def info_app() -> dict:
    icloud = rutas.icloud_drive()
    return {
        "version": VERSION,
        "instalada": rutas.CONGELADO,
        "sistema": "mac" if rutas.ES_MAC else "windows" if rutas.ES_WINDOWS else "otro",
        "claude": CL.disponible(),
        "icloud": str(icloud) if icloud else None,
        "carpeta_datos": str(rutas.DATOS),
        "mover_a_aplicaciones": rutas.en_traslado_mac(),
    }


def latido(_d: dict):
    global ULTIMO_LATIDO
    ULTIMO_LATIDO = time.time()


def apagar(_d: dict):
    if SERVIDOR:
        threading.Timer(0.5, SERVIDOR.shutdown).start()


def vigilar_apagado(minutos: float):
    """App instalada: si nadie tiene el sitio abierto (sin latidos) y el agente no trabaja, se apaga."""
    while True:
        time.sleep(30)
        ocupado = any(t["estado"] == "corriendo" for t in TRABAJOS.values())
        if not ocupado and time.time() - ULTIMO_LATIDO > minutos * 60:
            if SERVIDOR:
                SERVIDOR.shutdown()
            return


# ---------------------------------------------------------------- HTTP

RUTAS_POST = {
    "/api/latido": latido,
    "/api/apagar": apagar,
    "/api/asistente": asistente,
    "/api/tarjetas": lambda d: guardar_tarjetas(d["tarjetas"]),
    "/api/categorias": lambda d: guardar_categorias(d["categorias"]),
    "/api/msi/agregar": agregar_msi,
    "/api/msi/borrar": borrar_msi,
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
    "/api/pagos/guardar": guardar_estado_y_pago,
    "/api/pagos/borrar": borrar_pago,
}


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if "/api/" in (str(args[0]) if args else ""):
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
                    self.json(200, {**G.calcular(), "app": info_app()})
            except Exception as e:  # noqa: BLE001
                self.json(500, {"error": f"{type(e).__name__}: {e}"})
        elif ruta == "/api/hola":
            self.json(200, {"app": "control-gastos", "version": VERSION})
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
    global SERVIDOR
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    SERVIDOR = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    url = f"http://localhost:{PUERTO}"
    print(f"Control de Gastos en {url}  (cierra esta ventana para apagarlo)")
    try:
        CL.preparar_agente()
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo preparar el agente: {e}")
    if "--auto-apagar" in sys.argv:
        threading.Thread(target=vigilar_apagado, args=(3,), daemon=True).start()
    if "--sin-navegador" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        SERVIDOR.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
