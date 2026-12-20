"""Generador del reporte de gastos.

Lee los gastos capturados desde el Atajo de iPhone (iCloud Drive/Gastos/gastos.csv),
los MSI iniciales, los gastos fijos y la configuración; calcula periodos (15 a 14)
y ciclos de cada tarjeta (corte a corte); escribe el Excel y la página web.

Uso:  python app/generar.py
"""
from __future__ import annotations

import calendar
import csv
import json
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, asdict, field
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rutas  # noqa: E402

RAIZ = rutas.DATOS                      # datos de la persona (en modo desarrollador, el repositorio)
CONFIG = RAIZ / "config.json"
MSI_INICIALES = RAIZ / "data" / "msi_iniciales.csv"
PAGOS = RAIZ / "data" / "pagos.json"    # pagos a tarjetas y montos reales de cada estado de cuenta
SALIDA = RAIZ / "reporte"
PLANTILLA_WEB = rutas.CODIGO / "app" / "plantilla.html"
EJEMPLO_CONFIG = rutas.CODIGO / "config.ejemplo.json"

ENCABEZADO_GASTOS = "fecha|tarjeta|categoria|descripcion|monto|meses"
PERIODOS_FUTUROS = 3
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


# ---------------------------------------------------------------- fechas

def dia_seguro(anio: int, mes: int, dia: int) -> date:
    return date(anio, mes, min(dia, calendar.monthrange(anio, mes)[1]))


def sumar_meses(anio: int, mes: int, n: int) -> tuple[int, int]:
    total = anio * 12 + (mes - 1) + n
    return total // 12, total % 12 + 1


def inicio_periodo(d: date, dia_inicio: int) -> date:
    if d.day >= dia_inicio:
        return dia_seguro(d.year, d.month, dia_inicio)
    a, m = sumar_meses(d.year, d.month, -1)
    return dia_seguro(a, m, dia_inicio)


def fin_periodo(inicio: date, dia_inicio: int) -> date:
    a, m = sumar_meses(inicio.year, inicio.month, 1)
    return dia_seguro(a, m, dia_inicio) - timedelta(days=1)


def corte_del_ciclo(d: date, dia_corte: int, desfase: int = 0) -> date:
    """Fecha de corte del estado de cuenta en el que cae un cargo hecho el día d.

    desfase: días antes del corte en que un cargo ya no alcanza a aplicarse y sale en el
    estado siguiente (p. ej. con corte el 12 y desfase 1, lo del 11 y el 12 pasa al siguiente)."""
    corte = dia_seguro(d.year, d.month, dia_corte)
    if d < corte - timedelta(days=desfase) or (desfase == 0 and d == corte):
        return corte
    a, m = sumar_meses(d.year, d.month, 1)
    return dia_seguro(a, m, dia_corte)


def fmt_fecha(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


def etiqueta_periodo(ini: date, fin: date) -> str:
    if ini.year == fin.year:
        return f"{ini.day} {MESES[ini.month - 1]} – {fin.day} {MESES[fin.month - 1]} {fin.year}"
    return f"{fmt_fecha(ini)} – {fmt_fecha(fin)}"


# ---------------------------------------------------------------- datos

@dataclass
class Movimiento:
    fecha: date            # fecha en que cuenta (compra, mensualidad = día de corte, fijo = día programado)
    tarjeta: str
    categoria: str
    descripcion: str
    monto: float
    tipo: str              # gasto | msi | fijo
    programado: bool = False
    parcialidad: str = ""  # "3/12"
    por_confirmar: bool = False
    periodo: str = ""
    corte: str = ""        # corte del ciclo de la tarjeta (ISO) o ""
    origen: str = ""       # g:<línea de gastos.csv> | m:<fila de msi_iniciales> | f:<índice del fijo>
    aparte: bool = False   # tarjeta fuera del presupuesto (p. ej. vales): se registra pero no cuenta contra el presupuesto


@dataclass
class CompraMSI:
    tarjeta: str
    descripcion: str
    categoria: str
    monto_original: float
    mensualidad: float
    meses: int
    fecha_compra: str
    pagos: list = field(default_factory=list)  # fechas ISO de cada mensualidad
    origen: str = ""


def hoy_() -> date:
    return date.fromisoformat(os.environ["GASTOS_HOY"]) if os.environ.get("GASTOS_HOY") else date.today()


def config_inicial() -> dict:
    """Primera vez: categorías del ejemplo, sin tarjetas ni fijos; el asistente del sitio pide lo demás."""
    ejemplo = json.loads(EJEMPLO_CONFIG.read_text(encoding="utf-8"))
    dia = ejemplo.get("dia_inicio_periodo", 15)
    return {
        "configurado": False,
        "presupuesto_periodo": ejemplo.get("presupuesto_periodo", 20000),
        "inicio": inicio_periodo(hoy_(), dia).isoformat(),
        "dia_inicio_periodo": dia,
        "carpeta_icloud": "",
        "tarjetas": [],
        "categorias": ejemplo["categorias"],
        "gastos_fijos": [],
    }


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
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text("\n".join(partes) + "\n", encoding="utf-8")
    os.replace(tmp, CONFIG)


def cargar_config() -> dict:
    if not CONFIG.exists():  # primera vez (config.json es personal y no se versiona)
        guardar_config(config_inicial())
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def cargar_pagos() -> dict:
    """{"pagos": [{id, tarjeta, corte, fecha, monto, nota}], "estados": {"tarjeta|corte": {pago_no_intereses, minimo, limite}}}"""
    try:
        d = json.loads(PAGOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"pagos": list(d.get("pagos") or []), "estados": dict(d.get("estados") or {})}


def corte_nominal(fecha_real: date, dia_corte: int, tolerancia: int = 5) -> date | None:
    """El corte de la app (día fijo) que corresponde a un corte real que el banco movió por fin de semana o festivo."""
    candidatos = []
    for k in (-1, 0, 1):
        a, m = sumar_meses(fecha_real.year, fecha_real.month, k)
        candidatos.append(dia_seguro(a, m, dia_corte))
    mejor = min(candidatos, key=lambda c: abs((c - fecha_real).days))
    return mejor if abs((mejor - fecha_real).days) <= tolerancia else None


def estados_con_conciliacion(cfg: dict, pagos: dict) -> dict:
    """Montos de cada estado de cuenta: los que capturaste a mano y, donde falten, los del PDF conciliado."""
    estados = {k: dict(v) for k, v in pagos["estados"].items()}
    carpeta = RAIZ / "data" / "agente" / "conciliaciones"
    tarjetas = {t["nombre"]: t for t in cfg["tarjetas"] if t.get("tipo") == "credito" and t.get("corte")}
    for ruta in sorted(carpeta.glob("*.json")) if carpeta.exists() else []:
        try:
            c = json.loads(ruta.read_text(encoding="utf-8"))
            t = tarjetas.get(c.get("tarjeta"))
            nominal = corte_nominal(date.fromisoformat(c["corte"]), t["corte"]) if t else None
        except (ValueError, KeyError, TypeError):
            continue
        if not nominal:
            continue
        del_pdf = {"pago_no_intereses": c.get("pago_no_intereses"), "minimo": c.get("pago_minimo"),
                   "limite": (c.get("fecha_limite_pago") or "")[:10] or None}
        del_pdf = {k: v for k, v in del_pdf.items() if v not in (None, "")}
        if not del_pdf:
            continue
        clave = f"{t['nombre']}|{nominal.isoformat()}"
        manual = estados.get(clave, {})
        auto = [k for k in del_pdf if k not in manual]
        if auto:
            estados[clave] = {**{k: del_pdf[k] for k in auto}, **manual, "de_conciliacion": auto}
    return estados


def estado_pagos(cfg: dict, movs: list, pagos: dict, hoy: date) -> dict:
    """Por tarjeta de crédito: el último estado de cuenta (ya cortó), cuánto pide, cuánto ya pagaste y cuánto falta.
    El monto es el del estado de cuenta si lo capturaste; si no, lo que suma la app para ese corte."""
    inicio = date.fromisoformat(cfg["inicio"])
    salida = {}
    for t in cfg["tarjetas"]:
        if t.get("tipo") != "credito" or not t.get("corte"):
            continue
        prox = corte_del_ciclo(hoy, t["corte"])
        a, m = sumar_meses(prox.year, prox.month, -1)
        ult = dia_seguro(a, m, t["corte"])
        a, m = sumar_meses(ult.year, ult.month, -1)
        incompleto = dia_seguro(a, m, t["corte"]) < inicio
        clave = f"{t['nombre']}|{ult.isoformat()}"
        estimado = round(sum(mv.monto for mv in movs if mv.tarjeta == t["nombre"] and mv.corte == ult.isoformat()), 2)
        real = pagos["estados"].get(clave) or {}
        monto = float(real["pago_no_intereses"]) if real.get("pago_no_intereses") not in (None, "") else estimado
        minimo = float(real["minimo"]) if real.get("minimo") not in (None, "") else None
        pagado = round(sum(float(p["monto"]) for p in pagos["pagos"]
                           if p.get("tarjeta") == t["nombre"] and p.get("corte") == ult.isoformat()), 2)
        falta = round(max(monto - pagado, 0), 2)
        if monto <= 0.005 and pagado <= 0.005:
            estado = "sin_cargos"
        elif falta <= 0.005:
            estado = "pagada"
        elif pagado > 0:
            estado = "parcial"
        else:
            estado = "pendiente"
        salida[t["nombre"]] = {
            "corte": ult.isoformat(),
            "limite": real.get("limite") or (ult + timedelta(days=t.get("dias_para_pagar") or 20)).isoformat(),
            "monto": round(monto, 2), "estimado": estimado, "del_estado": real.get("pago_no_intereses") not in (None, ""),
            "minimo": minimo, "pagado": pagado, "falta": falta, "estado": estado,
            "cubre_minimo": None if minimo is None else pagado + 0.005 >= minimo,
            "incompleto": incompleto and real.get("pago_no_intereses") in (None, ""),
        }
    return salida


def cortes_pagados(cfg: dict, movs: list, pagos: dict) -> set[str]:
    """Estados de cuenta ("tarjeta|corte") que ya pagaste completos, incluso por adelantado. El monto es el del
    estado de cuenta si lo capturaste; si no, lo que suma la app para ese corte."""
    credito = {t["nombre"] for t in cfg["tarjetas"] if t.get("tipo") == "credito"}
    pagado: dict[str, float] = defaultdict(float)
    for pg in pagos["pagos"]:
        if pg.get("tarjeta") in credito and pg.get("corte"):
            pagado[f"{pg['tarjeta']}|{pg['corte']}"] += float(pg["monto"])
    salida = set()
    for clave, total in pagado.items():
        tarjeta, corte = clave.split("|", 1)
        real = pagos["estados"].get(clave) or {}
        if real.get("pago_no_intereses") not in (None, ""):
            monto = float(real["pago_no_intereses"])
        else:
            monto = sum(mv.monto for mv in movs if mv.tarjeta == tarjeta and mv.corte == corte)
        if monto > 0.005 and total + 0.005 >= monto:
            salida.add(clave)
    return salida


def aplicar_pagos(movs: list, pagadas: set[str]) -> None:
    """Lo que viene en un estado de cuenta ya pagado ya se cargó: deja de estar "programado"."""
    for mv in movs:
        if mv.programado and mv.corte and f"{mv.tarjeta}|{mv.corte}" in pagadas:
            mv.programado = False


def carpeta_icloud(cfg: dict) -> Path:
    """Carpeta compartida con el iPhone. Si no está iCloud, usa una carpeta local de prueba."""
    if os.environ.get("GASTOS_CARPETA"):  # para pruebas
        return Path(os.environ["GASTOS_CARPETA"])
    if cfg.get("carpeta_icloud"):
        return Path(os.path.expandvars(os.path.expanduser(cfg["carpeta_icloud"])))
    base = rutas.icloud_drive()
    return base / "Gastos" if base else RAIZ / "datos_locales"


def numero(texto: str) -> float:
    t = str(texto).strip().replace("$", "").replace(" ", "")
    if "," in t and "." in t:
        t = t.replace(",", "")
    elif "," in t:
        # "176,44" (coma decimal) vs "1,234" (miles)
        partes = t.split(",")
        t = t.replace(",", ".") if len(partes[-1]) in (1, 2) else t.replace(",", "")
    return float(t) if t else 0.0


def leer_fecha(texto: str) -> date:
    t = texto.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"fecha no reconocida: {texto!r}")


def leer_gastos(ruta: Path) -> tuple[list[dict], list[str]]:
    gastos, errores = [], []
    if not ruta.exists():
        return gastos, errores
    with open(ruta, encoding="utf-8-sig") as f:
        for n, linea in enumerate(f, 1):
            linea = linea.strip()
            if not linea or linea.lower().startswith("fecha|"):
                continue
            partes = [p.strip() for p in linea.split("|")]
            if len(partes) < 5:
                errores.append(f"línea {n}: faltan campos → {linea}")
                continue
            try:
                meses_txt = partes[5] if len(partes) > 5 else ""
                gastos.append({
                    "linea": n,
                    "texto": linea,
                    "fecha_txt": partes[0],
                    "fecha": leer_fecha(partes[0]),
                    "tarjeta": partes[1],
                    "categoria": partes[2],
                    "descripcion": partes[3],
                    "monto": numero(partes[4]),
                    "meses": int(numero(meses_txt)) if meses_txt else 1,
                })
            except ValueError as e:
                errores.append(f"línea {n}: {e} → {linea}")
    return gastos, errores


# ---------------------------------------------------------------- cálculo

def construir(cfg: dict, gastos: list[dict], hoy: date):
    dia_ini = cfg.get("dia_inicio_periodo", 15)
    inicio = date.fromisoformat(cfg["inicio"])
    tarjetas = {t["nombre"]: t for t in cfg["tarjetas"]}
    movs: list[Movimiento] = []
    compras_msi: list[CompraMSI] = []
    avisos: list[str] = []

    per_actual = inicio_periodo(hoy, dia_ini)
    a, m = sumar_meses(per_actual.year, per_actual.month, PERIODOS_FUTUROS)
    horizonte = fin_periodo(dia_seguro(a, m, dia_ini), dia_ini)

    def corte_de(tarjeta: str, d: date, con_desfase: bool = True) -> date | None:
        """Corte en que sale un cargo; las mensualidades MSI (fechadas el día de corte) van sin desfase."""
        t = tarjetas.get(tarjeta)
        if not t or t.get("tipo") != "credito" or not t.get("corte"):
            return None
        desfase = int(t.get("dias_desfase_corte", cfg.get("dias_desfase_corte", 1))) if con_desfase else 0
        return corte_del_ciclo(d, t["corte"], desfase)

    def corte_anterior_de(tarjeta: str, d: date) -> date | None:
        """Último corte de la tarjeta en o antes de la fecha."""
        t = tarjetas.get(tarjeta)
        if not t or t.get("tipo") != "credito" or not t.get("corte"):
            return None
        c = dia_seguro(d.year, d.month, t["corte"])
        if c > d:
            a, m = sumar_meses(d.year, d.month, -1)
            c = dia_seguro(a, m, t["corte"])
        return c

    # Gastos capturados desde el iPhone
    for g in gastos:
        if g["tarjeta"] not in tarjetas:
            avisos.append(f"Tarjeta desconocida en gastos.csv: {g['tarjeta']!r}")
        if g["meses"] > 1:
            primer_corte = corte_de(g["tarjeta"], g["fecha"])
            if primer_corte is None:
                avisos.append(f"{g['descripcion']}: meses en tarjeta sin corte ({g['tarjeta']}); se toma de contado")
            else:
                mens = round(g["monto"] / g["meses"], 2)
                compra = CompraMSI(g["tarjeta"], g["descripcion"], g["categoria"], g["monto"], mens,
                                   g["meses"], g["fecha"].isoformat(), origen=f"g:{g['linea']}")
                for k in range(g["meses"]):
                    a, m = sumar_meses(primer_corte.year, primer_corte.month, k)
                    fc = dia_seguro(a, m, tarjetas[g["tarjeta"]]["corte"])
                    monto = round(g["monto"] - mens * (g["meses"] - 1), 2) if k == g["meses"] - 1 else mens
                    movs.append(Movimiento(fc, g["tarjeta"], g["categoria"], g["descripcion"], monto, "msi",
                                           programado=fc > hoy, parcialidad=f"{k + 1}/{g['meses']}",
                                           origen=f"g:{g['linea']}"))
                    compra.pagos.append(fc.isoformat())
                compras_msi.append(compra)
                continue
        movs.append(Movimiento(g["fecha"], g["tarjeta"], g["categoria"], g["descripcion"], g["monto"], "gasto",
                               origen=f"g:{g['linea']}"))

    # MSI que ya venían de los estados de cuenta
    if MSI_INICIALES.exists():
        with open(MSI_INICIALES, encoding="utf-8-sig") as f:
            for fila_msi, r in enumerate(csv.DictReader(f)):
                t = tarjetas.get(r["tarjeta"])
                if not t:
                    avisos.append(f"MSI con tarjeta desconocida: {r['tarjeta']}")
                    continue
                base = date.fromisoformat(r["corte_del_pago_actual"])
                actual, total = int(r["pago_actual"]), int(r["total_pagos"])
                mens = numero(r["mensualidad"])
                nombre = r["nombre_sugerido"] or r["descripcion_banco"]
                compra = CompraMSI(r["tarjeta"], nombre, r["categoria"], numero(r["monto_original"]), mens,
                                   total, r["fecha_compra"], origen=f"m:{fila_msi}")
                for k in range(1, total + 1):
                    a, m = sumar_meses(base.year, base.month, k - actual)
                    fc = dia_seguro(a, m, t["corte"])
                    compra.pagos.append(fc.isoformat())
                    if k >= actual:
                        movs.append(Movimiento(fc, r["tarjeta"], r["categoria"], nombre, mens, "msi",
                                               programado=fc > hoy, parcialidad=f"{k}/{total}",
                                               origen=f"m:{fila_msi}"))
                compras_msi.append(compra)

    # Gastos fijos, mes por mes, hasta el horizonte
    for i_fijo, fx in enumerate(cfg.get("gastos_fijos", [])):
        if not fx.get("activo", True):
            continue
        desde = date.fromisoformat(fx["desde"]) if fx.get("desde") else inicio
        hasta = date.fromisoformat(fx["hasta"]) if fx.get("hasta") else horizonte
        a, m = inicio.year, inicio.month
        while True:
            d = dia_seguro(a, m, fx["dia"])
            if d > horizonte:
                break
            if desde <= d <= hasta and d >= inicio:
                movs.append(Movimiento(d, fx["tarjeta"], fx["categoria"], fx["nombre"], float(fx["monto"]), "fijo",
                                       programado=d > hoy, por_confirmar=bool(fx.get("por_confirmar")),
                                       origen=f"f:{i_fijo}"))
            a, m = sumar_meses(a, m, 1)

    # Asignar periodo y ciclo; descartar lo anterior al inicio o posterior al horizonte
    cat_intereses = {c["nombre"] for c in cfg["categorias"] if c.get("id") == "intereses"}
    finales = []
    for mv in movs:
        if mv.fecha < inicio or mv.fecha > horizonte:
            continue
        mv.periodo = inicio_periodo(mv.fecha, dia_ini).isoformat()
        mv.aparte = bool(tarjetas.get(mv.tarjeta, {}).get("fuera_presupuesto"))
        if mv.categoria in cat_intereses and mv.tipo == "gasto":
            # Los intereses del banco se cobran al corte y ya vienen en ese estado de cuenta: van al corte
            # anterior (o igual) a su fecha, aunque para el presupuesto cuenten en el periodo en que se pagan.
            c = corte_anterior_de(mv.tarjeta, mv.fecha)
        else:
            c = corte_de(mv.tarjeta, mv.fecha, con_desfase=mv.tipo != "msi")
        mv.corte = c.isoformat() if c else ""
        finales.append(mv)
    finales.sort(key=lambda x: (x.fecha, x.tarjeta, x.descripcion))

    # Lista de periodos
    periodos = []
    p = inicio_periodo(inicio, dia_ini)
    while p <= horizonte:
        f = fin_periodo(p, dia_ini)
        periodos.append({
            "id": p.isoformat(), "inicio": p.isoformat(), "fin": f.isoformat(),
            "etiqueta": etiqueta_periodo(p, f),
            "estado": "actual" if p == per_actual else ("futuro" if p > per_actual else "pasado"),
        })
        a, m = sumar_meses(p.year, p.month, 1)
        p = dia_seguro(a, m, dia_ini)

    return finales, compras_msi, periodos, avisos


def resumen_compras_msi(compras: list[CompraMSI], hoy: date, pagadas: set[str] | None = None) -> list[dict]:
    """Compras a meses vigentes. Una mensualidad cuenta como pagada si ya pasó su corte o si viene en un estado
    de cuenta que ya pagaste completo (aunque todavía no llegue la fecha)."""
    pagadas = pagadas or set()
    salida = []
    for c in compras:
        pagados = sum(1 for p in c.pagos if p <= hoy.isoformat() or f"{c.tarjeta}|{p}" in pagadas)
        restantes = c.meses - pagados
        if restantes <= 0:
            continue
        salida.append({
            "tarjeta": c.tarjeta, "descripcion": c.descripcion, "categoria": c.categoria, "origen": c.origen,
            "fecha_compra": c.fecha_compra,
            "monto_original": c.monto_original, "mensualidad": c.mensualidad, "meses": c.meses,
            "pagados": pagados, "restantes": restantes,
            # min(): la última mensualidad absorbe el redondeo (50 / 3 → 16.67 + 16.67 + 16.66)
            "saldo_pendiente": round(min(c.mensualidad * restantes,
                                         c.monto_original - c.mensualidad * pagados)
                                     if c.monto_original > 0 else c.mensualidad * restantes, 2),
            "ultimo_pago": c.pagos[-1] if c.pagos else "",
        })
    salida.sort(key=lambda x: (x["tarjeta"], x["ultimo_pago"]))
    return salida


# ---------------------------------------------------------------- catálogo para el iPhone

def escribir_catalogo(cfg: dict, carpeta: Path, gastos: list[dict], movs: list[Movimiento]):
    """catalogo.json + desc/<categoria>.txt que lee el Atajo para mostrar opciones."""
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "desc").mkdir(exist_ok=True)
    activas = [t["nombre"] for t in cfg["tarjetas"] if t.get("activa", True)]
    cats = {c["nombre"]: c["id"] for c in cfg["categorias"]}
    with open(carpeta / "catalogo.json", "w", encoding="utf-8") as f:
        json.dump({"tarjetas": activas, "lista_categorias": list(cats), "categorias": cats},
                  f, ensure_ascii=False, indent=1)

    por_cat: dict[str, set[str]] = defaultdict(set)
    for g in gastos:
        por_cat[g["categoria"]].add(g["descripcion"])
    for mv in movs:
        if mv.tipo != "msi":
            por_cat[mv.categoria].add(mv.descripcion)
    for nombre, cid in cats.items():
        ruta = carpeta / "desc" / f"{cid}.txt"
        existentes = set()
        if ruta.exists():
            existentes = {l.strip() for l in ruta.read_text(encoding="utf-8-sig").splitlines() if l.strip()}
        todas = sorted((existentes | por_cat.get(nombre, set())) - {""}, key=str.lower)
        # Sin salto final ni \r: el Atajo pone "+Nueva" en la línea siguiente y no debe quedar una opción vacía
        contenido = "\n".join(todas)
        if not ruta.exists() or ruta.read_bytes() != contenido.encode("utf-8"):
            ruta.write_text(contenido, encoding="utf-8", newline="\n")

    gastos_csv = carpeta / "gastos.csv"
    if not gastos_csv.exists():
        gastos_csv.write_text(ENCABEZADO_GASTOS + "\n", encoding="utf-8")


# ---------------------------------------------------------------- Excel

def escribir_excel(cfg, movs: list[Movimiento], msi: list[dict], periodos: list[dict], ruta: Path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    negrita = Font(bold=True)
    relleno = PatternFill("solid", fgColor="E8EEF7")
    moneda = '"$"#,##0.00'

    def encabezar(ws, columnas, fila=1):
        for i, c in enumerate(columnas, 1):
            celda = ws.cell(fila, i, c)
            celda.font = negrita
            celda.fill = relleno

    def anchos(ws, valores):
        for i, w in enumerate(valores, 1):
            ws.column_dimensions[get_column_letter(i)].width = w

    # Resumen por periodo
    ws = wb.active
    ws.title = "Resumen"
    presupuesto = cfg["presupuesto_periodo"]
    cats = [c["nombre"] for c in cfg["categorias"]]
    tarjetas = [t["nombre"] for t in cfg["tarjetas"]]
    fila = 1
    for p in periodos:
        if p["estado"] == "futuro" and p != next((x for x in periodos if x["estado"] == "futuro"), None):
            continue
        dentro = [m for m in movs if m.periodo == p["id"] and not m.aparte]
        total = sum(m.monto for m in dentro)
        ws.cell(fila, 1, f"Periodo {p['etiqueta']}" + ("  (en curso)" if p["estado"] == "actual" else
                                                       "  (proyección)" if p["estado"] == "futuro" else "")).font = Font(bold=True, size=13)
        fila += 1
        for etiqueta, valor in (("Gastado", total), ("Presupuesto", presupuesto), ("Restante", presupuesto - total)):
            ws.cell(fila, 1, etiqueta).font = negrita
            ws.cell(fila, 2, valor).number_format = moneda
            fila += 1
        fila += 1
        encabezar(ws, ["Categoría", "Monto", "%"], fila)
        fila += 1
        por_cat = defaultdict(float)
        for m in dentro:
            por_cat[m.categoria] += m.monto
        for c, v in sorted(por_cat.items(), key=lambda x: -x[1]):
            ws.cell(fila, 1, c)
            ws.cell(fila, 2, v).number_format = moneda
            ws.cell(fila, 3, v / total if total else 0).number_format = "0.0%"
            fila += 1
        fila += 1
        encabezar(ws, ["Tarjeta", "Monto"], fila)
        fila += 1
        por_t = defaultdict(float)
        for m in dentro:
            por_t[m.tarjeta] += m.monto
        for t in tarjetas:
            if por_t.get(t):
                ws.cell(fila, 1, t)
                ws.cell(fila, 2, por_t[t]).number_format = moneda
                fila += 1
        fila += 2
    anchos(ws, [32, 16, 10])

    # Movimientos
    ws = wb.create_sheet("Movimientos")
    encabezar(ws, ["Fecha", "Periodo", "Tarjeta", "Corte", "Categoría", "Descripción", "Parcialidad", "Tipo", "Monto", "Estado"])
    etiquetas = {p["id"]: p["etiqueta"] for p in periodos}
    for i, m in enumerate(movs, 2):
        ws.cell(i, 1, m.fecha).number_format = "dd/mm/yyyy"
        ws.cell(i, 2, etiquetas.get(m.periodo, m.periodo))
        ws.cell(i, 3, m.tarjeta)
        if m.corte:
            ws.cell(i, 4, date.fromisoformat(m.corte)).number_format = "dd/mm/yyyy"
        ws.cell(i, 5, m.categoria)
        ws.cell(i, 6, m.descripcion)
        ws.cell(i, 7, m.parcialidad)
        ws.cell(i, 8, {"gasto": "Gasto", "msi": "Meses", "fijo": "Fijo"}[m.tipo])
        ws.cell(i, 9, m.monto).number_format = moneda
        ws.cell(i, 10, "Programado" if m.programado else ("Por confirmar" if m.por_confirmar else ""))
    ws.auto_filter.ref = f"A1:J{max(len(movs) + 1, 2)}"
    ws.freeze_panes = "A2"
    anchos(ws, [12, 22, 16, 12, 22, 32, 11, 9, 13, 14])

    # MSI
    ws = wb.create_sheet("Meses sin intereses")
    encabezar(ws, ["Tarjeta", "Descripción", "Categoría", "Monto original", "Mensualidad", "Pagados", "Meses", "Restantes", "Saldo pendiente", "Último pago"])
    for i, c in enumerate(msi, 2):
        valores = [c["tarjeta"], c["descripcion"], c["categoria"], c["monto_original"], c["mensualidad"],
                   c["pagados"], c["meses"], c["restantes"], c["saldo_pendiente"], date.fromisoformat(c["ultimo_pago"])]
        for j, v in enumerate(valores, 1):
            celda = ws.cell(i, j, v)
            if j in (4, 5, 9):
                celda.number_format = moneda
            if j == 10:
                celda.number_format = "dd/mm/yyyy"
    n = len(msi) + 2
    ws.cell(n, 1, "Total").font = negrita
    ws.cell(n, 5, f"=SUM(E2:E{n - 1})").number_format = moneda
    ws.cell(n, 9, f"=SUM(I2:I{n - 1})").number_format = moneda
    ws.freeze_panes = "A2"
    anchos(ws, [16, 28, 18, 15, 13, 9, 8, 10, 15, 12])

    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(ruta)
    except PermissionError:
        alterna = ruta.with_name(ruta.stem + " (nuevo).xlsx")
        wb.save(alterna)
        print(f"  ! El Excel estaba abierto; se guardó como {alterna.name}")


# ---------------------------------------------------------------- web

def escribir_web(cfg, movs, msi, periodos, avisos, hoy: date, ruta: Path):
    datos = {
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "hoy": hoy.isoformat(),
        "presupuesto": cfg["presupuesto_periodo"],
        "tarjetas": [{k: t.get(k) for k in ("nombre", "tipo", "corte", "dias_para_pagar")} for t in cfg["tarjetas"] if t.get("activa", True)],
        "categorias": [c["nombre"] for c in cfg["categorias"]],
        "periodos": periodos,
        "movimientos": [{**asdict(m), "fecha": m.fecha.isoformat()} for m in movs],
        "msi": msi,
        "avisos": avisos,
    }
    html = PLANTILLA_WEB.read_text(encoding="utf-8")
    json_txt = json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("/*__DATOS__*/null", json_txt)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(html, encoding="utf-8")


# ---------------------------------------------------------------- para el sitio web (servidor.py)

def calcular(escribir_archivos_iphone: bool = True) -> dict:
    """Todo lo que necesita el sitio: config, gastos crudos (editables) y lo calculado."""
    cfg = cargar_config()
    hoy = hoy_()
    carpeta = carpeta_icloud(cfg)
    gastos, errores = leer_gastos(carpeta / "gastos.csv")
    movs, compras, periodos, avisos = construir(cfg, gastos, hoy)
    if escribir_archivos_iphone:
        escribir_catalogo(cfg, carpeta, gastos, movs)
    msi_iniciales = []
    if MSI_INICIALES.exists():
        with open(MSI_INICIALES, encoding="utf-8-sig") as f:
            msi_iniciales = list(csv.DictReader(f))
    pagos = cargar_pagos()
    pagos["estados"] = estados_con_conciliacion(cfg, pagos)
    pagadas = cortes_pagados(cfg, movs, pagos)
    aplicar_pagos(movs, pagadas)
    descripciones: dict[str, list[str]] = {}
    for c in cfg["categorias"]:
        ruta = carpeta / "desc" / f"{c['id']}.txt"
        if ruta.exists():
            descripciones[c["nombre"]] = [l.strip() for l in ruta.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    return {
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "hoy": hoy.isoformat(),
        "carpeta": str(carpeta),
        "config": cfg,
        "gastos": [{**{k: v for k, v in g.items() if k != "fecha"}, "fecha": g["fecha"].isoformat(),
                    "id": f"g:{g['linea']}"} for g in gastos],
        "movimientos": [{**asdict(m), "fecha": m.fecha.isoformat()} for m in movs],
        "msi": resumen_compras_msi(compras, hoy, pagadas),
        "msi_iniciales": msi_iniciales,
        "periodos": periodos,
        "avisos": errores + avisos,
        "descripciones": descripciones,
        "pagos": pagos,
        "pagos_tarjetas": estado_pagos(cfg, movs, pagos, hoy),
    }


# ---------------------------------------------------------------- main

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = cargar_config()
    hoy = hoy_()
    carpeta = carpeta_icloud(cfg)
    gastos, errores = leer_gastos(carpeta / "gastos.csv")
    movs, compras, periodos, avisos = construir(cfg, gastos, hoy)
    avisos = errores + avisos
    pagos = cargar_pagos()
    pagos["estados"] = estados_con_conciliacion(cfg, pagos)
    pagadas = cortes_pagados(cfg, movs, pagos)
    aplicar_pagos(movs, pagadas)
    msi = resumen_compras_msi(compras, hoy, pagadas)

    escribir_catalogo(cfg, carpeta, gastos, movs)
    escribir_excel(cfg, movs, msi, periodos, SALIDA / "Reporte Gastos.xlsx")
    escribir_web(cfg, movs, msi, periodos, avisos, hoy, SALIDA / "index.html")

    actual = next(p for p in periodos if p["estado"] == "actual")
    total = sum(m.monto for m in movs if m.periodo == actual["id"] and not m.aparte)
    print(f"Carpeta del iPhone: {carpeta}")
    print(f"Gastos capturados: {len(gastos)} · movimientos calculados: {len(movs)}")
    print(f"Periodo actual {actual['etiqueta']}: ${total:,.2f} de ${cfg['presupuesto_periodo']:,.2f}")
    for a in avisos:
        print("  ! " + a)
    print(f"Listo → {SALIDA / 'index.html'}")
    try:
        import alertas
        texto = alertas.escribir_alertas()["texto"]
        if texto:
            print("Alertas para el iPhone:\n  " + texto.replace("\n", "\n  "))
    except Exception as e:  # noqa: BLE001
        print(f"  ! No se pudieron escribir las alertas: {e}")


if __name__ == "__main__":
    main()
