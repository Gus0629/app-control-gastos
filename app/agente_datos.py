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
        ms = [m for m in d["movimientos"] if m["periodo"] == p["id"]]
        por_tipo, por_cat = defaultdict(float), defaultdict(float)
        for m in ms:
            por_tipo[m["tipo"]] += m["monto"]
            por_cat[m["categoria"]] += m["monto"]
        total = sum(por_tipo.values())
        periodos.append({
            "periodo": p["etiqueta"], "estado": p["estado"], "total": round(total, 2),
            "vs_presupuesto": round(pres - total, 2),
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
                 "El presupuesto incluye los gastos fijos. "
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
        "avisos": d["avisos"],
    }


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
