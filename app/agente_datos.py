"""Herramientas para el agente (Claude Code). No usan internet ni APIs de pago.

  python app/agente_datos.py resumen          → JSON compacto de finanzas para generar recomendaciones
  python app/agente_datos.py pdf <archivo>    → texto de un PDF (estado de cuenta), página por página
  python app/agente_datos.py pendientes       → estados de cuenta (PDF) que aún no se han conciliado
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar as G  # noqa: E402

AGENTE = G.RAIZ / "data" / "agente"
PROCESADOS = AGENTE / "procesados.json"


def carpetas_pdf() -> list[Path]:
    cfg = G.cargar_config()
    return [G.RAIZ / "Estados de Cuenta", G.carpeta_icloud(cfg) / "Estados de cuenta"]


def huella(ruta: Path) -> str:
    return hashlib.sha1(ruta.read_bytes()).hexdigest()[:16]


def pendientes() -> list[dict]:
    hechos = json.loads(PROCESADOS.read_text(encoding="utf-8")) if PROCESADOS.exists() else {}
    salida = []
    for c in carpetas_pdf():
        if c.exists():
            for r in sorted(c.glob("*.pdf")):
                h = huella(r)
                if h not in hechos:
                    salida.append({"pdf": str(r), "huella": h})
    return salida


def pdf(ruta: str) -> str:
    import pdfplumber
    partes = []
    with pdfplumber.open(ruta) as doc:
        for n, pag in enumerate(doc.pages, 1):
            partes.append(f"===== página {n} =====\n{pag.extract_text() or ''}")
    return "\n".join(partes)


def resumen() -> dict:
    d = G.calcular(escribir_archivos_iphone=False)
    cfg = d["config"]
    pres = cfg["presupuesto_periodo"]
    periodos = []
    for p in d["periodos"]:
        ms = [m for m in d["movimientos"] if m["periodo"] == p["id"] and not m.get("aparte")]
        aparte = round(sum(m["monto"] for m in d["movimientos"] if m["periodo"] == p["id"] and m.get("aparte")), 2)
        por_tipo, por_cat = defaultdict(float), defaultdict(float)
        for m in ms:
            por_tipo[m["tipo"]] += m["monto"]
            por_cat[m["categoria"]] += m["monto"]
        total = sum(por_tipo.values())
        periodos.append({
            "periodo": p["etiqueta"], "estado": p["estado"], "total": round(total, 2),
            "vs_presupuesto": round(pres - total, 2),
            "fuera_del_presupuesto": aparte,
            "por_tipo": {k: round(v, 2) for k, v in por_tipo.items()},
            "por_categoria": {k: round(v, 2) for k, v in sorted(por_cat.items(), key=lambda x: -x[1])},
        })
    desc = defaultdict(lambda: {"monto": 0.0, "veces": 0})
    for m in d["movimientos"]:
        if m["tipo"] == "gasto":
            desc[m["descripcion"]]["monto"] += m["monto"]
            desc[m["descripcion"]]["veces"] += 1
    concs = []
    conc_dir = AGENTE / "conciliaciones"
    if conc_dir.exists():
        for r in sorted(conc_dir.glob("*.json")):
            c = json.loads(r.read_text(encoding="utf-8"))
            concs.append({"tarjeta": c["tarjeta"], "corte": c["corte"], "resumen": c["resumen"],
                          "pago_no_intereses": c.get("pago_no_intereses"), "saldo_al_corte": c.get("saldo_al_corte")})
    return {
        "hoy": d["hoy"],
        "presupuesto_periodo": pres,
        "nota": (f"Periodo = del día {cfg.get('dia_inicio_periodo', 15)} al día anterior del mes siguiente (día de pago). "
                 "El presupuesto incluye los gastos fijos y las mensualidades; no incluye lo pagado con tarjetas "
                 "'fuera del presupuesto' (p. ej. vales), que se reporta aparte. "
                 "Los pagos a tarjetas no son gastos: ver estado_tarjetas (lo pagado y lo que falta de cada estado de cuenta). "
                 "Los periodos 'futuro' solo tienen fijos y mensualidades programadas. "
                 + cfg.get("notas_agente", "")).strip(),
        "periodos": periodos,
        "gastos_fijos": cfg.get("gastos_fijos", []),
        "msi": {
            "mensualidad_total": round(sum(c["mensualidad"] for c in d["msi"]), 2),
            "saldo_pendiente": round(sum(c["saldo_pendiente"] for c in d["msi"]), 2),
            "compras": [{k: c[k] for k in ("tarjeta", "descripcion", "categoria", "mensualidad", "pagados", "meses",
                                            "saldo_pendiente", "ultimo_pago")} for c in d["msi"]],
        },
        "tarjetas": [{k: t.get(k) for k in ("nombre", "tipo", "corte", "dias_para_pagar", "activa")} for t in cfg["tarjetas"]],
        "top_descripciones": sorted(({"descripcion": k, **{a: round(b, 2) for a, b in v.items()}} for k, v in desc.items()),
                                    key=lambda x: -x["monto"])[:15],
        "conciliaciones": concs,
        "estado_tarjetas": estado_tarjetas(d),
        "saldos_debito": saldos_debito(d),
        "pagos_registrados": d.get("pagos", {}).get("pagos", []),
        "avisos": d["avisos"],
    }


def estado_tarjetas(d: dict) -> list[dict]:
    """Por tarjeta de crédito: último estado de cuenta (monto real si se capturó o se leyó del PDF), lo ya pagado,
    lo que falta y la fecha límite; y lo que lleva el ciclo en curso."""
    hoy = date.fromisoformat(d["hoy"])
    salida = []
    for t in d["config"]["tarjetas"]:
        if t.get("tipo") != "credito" or not t.get("corte") or not t.get("activa", True):
            continue
        pg = d.get("pagos_tarjetas", {}).get(t["nombre"])
        if not pg:
            continue
        prox = G.corte_del_ciclo(hoy, t["corte"]).isoformat()
        en_curso = [m for m in d["movimientos"] if m["tarjeta"] == t["nombre"] and m["corte"] == prox]
        adelantado = sum(float(p["monto"]) for p in d.get("pagos", {}).get("pagos", [])
                         if p.get("tarjeta") == t["nombre"] and p.get("corte") == prox)
        salida.append({
            "tarjeta": t["nombre"],
            "ultimo_estado": {
                "corte": pg["corte"], "fecha_limite": pg["limite"], "monto": pg["monto"],
                "fuente_monto": "estado de cuenta" if pg["del_estado"] else "suma de lo registrado (sin saldos previos ni intereses)",
                "pago_minimo": pg["minimo"], "pagado": pg["pagado"], "falta": pg["falta"], "situacion": pg["estado"],
                "minimo_cubierto": pg["cubre_minimo"],
            },
            "ciclo_en_curso": {
                "corta": prox,
                "ya_cargado": round(sum(m["monto"] for m in en_curso if not m["programado"]), 2),
                "programado": round(sum(m["monto"] for m in en_curso if m["programado"]), 2),
                "pagado_por_adelantado": round(adelantado, 2),
            },
        })
    return salida


def saldos_debito(d: dict) -> list[dict]:
    """Saldo de cuentas de débito o vales que tienen saldo y recarga configurados."""
    hoy = date.fromisoformat(d["hoy"])
    salida = []
    for t in d["config"]["tarjetas"]:
        sal = t.get("saldo") or {}
        if t.get("tipo") != "debito" or not sal.get("fecha"):
            continue
        desde = date.fromisoformat(sal["fecha"][:10])
        saldo = float(sal.get("monto") or 0)
        rec = t.get("recarga") or {}
        if rec.get("monto") and rec.get("dia"):
            a, m = desde.year, desde.month
            while True:
                f = G.dia_seguro(a, m, int(rec["dia"]))
                if f > hoy:
                    break
                if f > desde:
                    saldo += float(rec["monto"])
                a, m = G.sumar_meses(a, m, 1)
        saldo -= sum(m["monto"] for m in d["movimientos"] if m["tarjeta"] == t["nombre"] and not m["programado"]
                     and desde < date.fromisoformat(m["fecha"][:10]) <= hoy)
        salida.append({"tarjeta": t["nombre"], "saldo_hoy": round(saldo, 2), "recarga_mensual": rec or None,
                       "fuera_del_presupuesto": bool(t.get("fuera_presupuesto"))})
    return salida


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "resumen":
        print(json.dumps(resumen(), ensure_ascii=False, indent=1))
    elif cmd == "pdf" and len(sys.argv) > 2:
        print(pdf(sys.argv[2]))
    elif cmd == "pendientes":
        print(json.dumps(pendientes(), ensure_ascii=False, indent=1))
    elif cmd == "marcar-procesado" and len(sys.argv) > 3:
        hechos = json.loads(PROCESADOS.read_text(encoding="utf-8")) if PROCESADOS.exists() else {}
        hechos[huella(Path(sys.argv[2]))] = {"pdf": Path(sys.argv[2]).name, "estado_json": sys.argv[3]}
        AGENTE.mkdir(parents=True, exist_ok=True)
        PROCESADOS.write_text(json.dumps(hechos, ensure_ascii=False, indent=1), encoding="utf-8")
        print("ok")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
