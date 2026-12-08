"""Concilia un estado de cuenta (ya extraído a JSON por el agente) contra lo registrado en la plataforma.

Entrada:  data/agente/estados/<algo>.json  (formato en .claude/skills/conciliar-estado/SKILL.md)
Salida:   data/agente/conciliaciones/<mismo nombre>.json

Uso:  python app/conciliar.py data/agente/estados/Visa_Oro_2026-12-12.json
      python app/conciliar.py --todos
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar as G  # noqa: E402

AGENTE = G.RAIZ / "data" / "agente"
ESTADOS = AGENTE / "estados"
CONCILIACIONES = AGENTE / "conciliaciones"

TOLERANCIA_DIAS = 4
TIPOS_PAGO = {"pago", "abono", "bonificacion", "devolucion"}


def _f(s: str) -> date:
    return date.fromisoformat(str(s)[:10])


def movimientos_plataforma(tarjeta: str, corte: date, desde: date | None) -> list[dict]:
    cfg = G.cargar_config()
    hoy = date.fromisoformat(os.environ["GASTOS_HOY"]) if os.environ.get("GASTOS_HOY") else date.today()
    carpeta = G.carpeta_icloud(cfg)
    gastos, _ = G.leer_gastos(carpeta / "gastos.csv")
    movs, _, _, _ = G.construir(cfg, gastos, max(hoy, corte + timedelta(days=1)))
    ini = (desde or corte - timedelta(days=31)) - timedelta(days=TOLERANCIA_DIAS)
    fin = corte + timedelta(days=TOLERANCIA_DIAS)
    salida = []
    for m in movs:
        if m.tarjeta != tarjeta:
            continue
        if m.corte == corte.isoformat() or (m.tipo != "msi" and ini <= m.fecha <= fin):
            salida.append({"fecha": m.fecha.isoformat(), "descripcion": m.descripcion, "categoria": m.categoria,
                           "monto": round(m.monto, 2), "tipo": m.tipo, "parcialidad": m.parcialidad,
                           "origen": m.origen, "corte": m.corte})
    return salida


def conciliar(ruta_estado: Path) -> dict:
    est = json.loads(ruta_estado.read_text(encoding="utf-8"))
    tarjeta, corte = est["tarjeta"], _f(est["corte"])
    desde = _f(est["periodo_inicio"]) if est.get("periodo_inicio") else None
    cfg = G.cargar_config()
    inicio_registros = _f(cfg["inicio"])

    plataforma = movimientos_plataforma(tarjeta, corte, desde)
    usados: set[int] = set()
    items, pagos = [], []

    cargos = []
    for i, mv in enumerate(est.get("movimientos", [])):
        tipo = (mv.get("tipo") or "cargo").lower()
        monto = round(float(mv["monto"]), 2)
        base = {"uid": f"e{i}", "fecha": mv.get("fecha", ""), "descripcion": mv.get("descripcion", ""),
                "monto": monto, "tipo": tipo, "parcialidad": mv.get("parcialidad", "")}
        if tipo in TIPOS_PAGO or monto < 0:
            pagos.append(base)
        else:
            cargos.append(base)

    def buscar(c: dict, tolerancia_monto: float) -> int | None:
        mejor, mejor_dist = None, None
        for j, p in enumerate(plataforma):
            if j in usados:
                continue
            if abs(p["monto"] - c["monto"]) > tolerancia_monto:
                continue
            if c["tipo"] == "msi" or p["tipo"] == "msi":
                if not (c["tipo"] == "msi" and p["tipo"] == "msi" and p["corte"] == corte.isoformat()):
                    continue
                dist = abs(p["monto"] - c["monto"])
            else:
                if not c["fecha"]:
                    continue
                dist = abs((_f(p["fecha"]) - _f(c["fecha"])).days)
                if dist > TOLERANCIA_DIAS:
                    continue
            if mejor_dist is None or dist < mejor_dist:
                mejor, mejor_dist = j, dist
        return mejor

    # 1) monto exacto (MSI admiten ±1 peso por redondeo)  2) monto parecido (±2 % o $1)
    pendientes = []
    for c in cargos:
        j = buscar(c, 1.0 if c["tipo"] == "msi" else 0.01)
        if j is None:
            pendientes.append(c)
            continue
        usados.add(j)
        items.append({**c, "estado": "coincide", "plataforma": plataforma[j]})
    for c in pendientes:
        j = buscar(c, max(1.0, c["monto"] * 0.02))
        if j is None:
            fuera = c["fecha"] and _f(c["fecha"]) < inicio_registros
            items.append({**c, "estado": "antes_de_registros" if fuera else "falta_en_plataforma"})
            continue
        usados.add(j)
        items.append({**c, "estado": "diferencia", "plataforma": plataforma[j],
                      "diferencia": round(c["monto"] - plataforma[j]["monto"], 2)})

    for j, p in enumerate(plataforma):
        if j in usados or p["corte"] != corte.isoformat():
            continue
        items.append({"uid": f"p:{p['origen']}:{p['fecha']}:{p['monto']}", "fecha": p["fecha"],
                      "descripcion": p["descripcion"], "monto": p["monto"], "tipo": p["tipo"],
                      "parcialidad": p["parcialidad"], "estado": "falta_en_estado", "plataforma": p})

    # conservar lo que el usuario ya decidió (ignorar / agregado)
    salida_ruta = CONCILIACIONES / ruta_estado.name
    acciones = {}
    if salida_ruta.exists():
        acciones = json.loads(salida_ruta.read_text(encoding="utf-8")).get("acciones", {})
    for it in items:
        if it["uid"] in acciones:
            it["accion"] = acciones[it["uid"]]

    items.sort(key=lambda x: (x.get("fecha") or "", x["descripcion"]))
    total_estado = round(sum(c["monto"] for c in cargos), 2)
    total_plat = round(sum(p["monto"] for p in plataforma if p["corte"] == corte.isoformat()), 2)
    cuenta = lambda e: sum(1 for i in items if i["estado"] == e and i.get("accion") != "ignorado")  # noqa: E731
    resultado = {
        "archivo_estado": ruta_estado.name,
        "archivo_pdf": est.get("archivo", ""),
        "tarjeta": tarjeta,
        "corte": corte.isoformat(),
        "periodo_inicio": desde.isoformat() if desde else "",
        "fecha_limite_pago": est.get("fecha_limite_pago", ""),
        "pago_no_intereses": est.get("pago_para_no_generar_intereses"),
        "pago_minimo": est.get("pago_minimo"),
        "saldo_al_corte": est.get("saldo_al_corte"),
        "notas_agente": est.get("notas", ""),
        "conciliado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ciclo_parcial": bool(desde and desde < inicio_registros) or corte - timedelta(days=31) < inicio_registros,
        "resumen": {
            "cargos_estado": total_estado,
            "cargos_plataforma": total_plat,
            "diferencia": round(total_estado - total_plat, 2),
            "coinciden": cuenta("coincide"),
            "diferencias": cuenta("diferencia"),
            "faltan_en_plataforma": cuenta("falta_en_plataforma"),
            "faltan_en_estado": cuenta("falta_en_estado"),
            "antes_de_registros": cuenta("antes_de_registros"),
            "pagos": round(sum(p["monto"] for p in pagos), 2),
        },
        "items": items,
        "pagos": pagos,
        "acciones": acciones,
    }
    CONCILIACIONES.mkdir(parents=True, exist_ok=True)
    salida_ruta.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    return resultado


def marcar(archivo_estado: str, uid: str, accion: str | None) -> dict:
    ruta = CONCILIACIONES / Path(archivo_estado).name
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    acciones = datos.get("acciones", {})
    if accion:
        acciones[uid] = accion
    else:
        acciones.pop(uid, None)
    datos["acciones"] = acciones
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return conciliar(ESTADOS / ruta.name)


def todas() -> list[dict]:
    if not CONCILIACIONES.exists():
        return []
    salida = []
    for r in sorted(CONCILIACIONES.glob("*.json")):
        try:
            salida.append(json.loads(r.read_text(encoding="utf-8")))
        except ValueError:
            pass
    salida.sort(key=lambda c: (c["corte"], c["tarjeta"]), reverse=True)
    return salida


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rutas = sorted(ESTADOS.glob("*.json")) if "--todos" in sys.argv else [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
    if not rutas:
        print(__doc__)
        return
    for r in rutas:
        c = conciliar(r)
        s = c["resumen"]
        print(f"{c['tarjeta']} · corte {c['corte']}"
              f"{'  (ciclo parcial: los registros empiezan después)' if c['ciclo_parcial'] else ''}")
        print(f"  Estado ${s['cargos_estado']:,.2f} · plataforma ${s['cargos_plataforma']:,.2f} · diferencia ${s['diferencia']:,.2f}")
        print(f"  Coinciden {s['coinciden']} · con diferencia {s['diferencias']} · faltan en plataforma {s['faltan_en_plataforma']}"
              f" · faltan en estado {s['faltan_en_estado']} · anteriores a registros {s['antes_de_registros']}")
        for it in c["items"]:
            if it["estado"] != "coincide" and it.get("accion") != "ignorado":
                extra = f" (plataforma ${it['plataforma']['monto']:,.2f})" if it["estado"] == "diferencia" else ""
                print(f"   - [{it['estado']}] {it.get('fecha', '')} {it['descripcion']} ${it['monto']:,.2f}{extra}")


if __name__ == "__main__":
    main()
