"""Avisos de estados de cuenta que ya deberían estar y aún no se concilian, y de pagos de tarjeta próximos.

Escribe iCloud Drive/Gastos/alertas.txt (lo lee una automatización del iPhone y manda una notificación).
Si no hay nada pendiente, borra el archivo.

Uso:  python app/alertas.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar as G  # noqa: E402

AGENTE = G.RAIZ / "data" / "agente"
OMITIDOS = AGENTE / "estados_omitidos.json"
DIAS_ESPERA = 1      # el estado suele estar disponible al día siguiente del corte
TOLERANCIA = 5       # el banco puede mover el corte a día hábil


def hoy() -> date:
    return date.fromisoformat(os.environ["GASTOS_HOY"]) if os.environ.get("GASTOS_HOY") else date.today()


def omitidos() -> set[str]:
    try:
        return set(json.loads(OMITIDOS.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def omitir(tarjeta: str, corte: str, quitar: bool = False):
    s = omitidos()
    clave = f"{tarjeta}|{corte}"
    s.discard(clave) if quitar else s.add(clave)
    AGENTE.mkdir(parents=True, exist_ok=True)
    OMITIDOS.write_text(json.dumps(sorted(s), ensure_ascii=False, indent=1), encoding="utf-8")


def cortes_conciliados() -> list[tuple[str, date]]:
    salida = []
    carpeta = AGENTE / "conciliaciones"
    if carpeta.exists():
        for r in carpeta.glob("*.json"):
            try:
                c = json.loads(r.read_text(encoding="utf-8"))
                salida.append((c["tarjeta"], date.fromisoformat(c["corte"])))
            except (ValueError, KeyError):
                pass
    return salida


def estados_faltantes(cfg: dict | None = None, dia: date | None = None) -> list[dict]:
    cfg = cfg or G.cargar_config()
    dia = dia or hoy()
    inicio = date.fromisoformat(cfg["inicio"])
    hechos, saltar = cortes_conciliados(), omitidos()
    faltan = []
    for t in cfg["tarjetas"]:
        if t.get("tipo") != "credito" or not t.get("corte") or not t.get("activa", True):
            continue
        a, m = inicio.year, inicio.month
        while True:
            corte = G.dia_seguro(a, m, t["corte"])
            if corte + timedelta(days=DIAS_ESPERA) > dia:
                break
            if corte >= inicio:
                ya = any(n == t["nombre"] and abs((c - corte).days) <= TOLERANCIA for n, c in hechos)
                if not ya and f"{t['nombre']}|{corte.isoformat()}" not in saltar:
                    limite = corte + timedelta(days=t.get("dias_para_pagar") or 20)
                    faltan.append({"tarjeta": t["nombre"], "corte": corte.isoformat(), "limite_pago": limite.isoformat(),
                                   "dias_desde_corte": (dia - corte).days})
            a, m = G.sumar_meses(a, m, 1)
    faltan.sort(key=lambda x: x["corte"])
    return faltan


DIAS_AVISO_PAGO = 3  # recordar el pago de una tarjeta cuando faltan estos días o menos


def pagos_por_hacer(pagos_tarjetas: dict, dia: date | None = None) -> list[dict]:
    """Tarjetas con estado de cuenta sin pagar completo cuya fecha límite está cerca (o es hoy)."""
    dia = dia or hoy()
    salida = []
    for nombre, p in pagos_tarjetas.items():
        dias = (date.fromisoformat(p["limite"]) - dia).days
        if p["estado"] in ("pendiente", "parcial") and 0 <= dias <= DIAS_AVISO_PAGO:
            salida.append({"tarjeta": nombre, **p})
    return sorted(salida, key=lambda x: x["limite"])


def texto_alertas(faltan: list[dict], pdfs_pendientes: int, por_pagar: list[dict] | None = None,
                  pagadas: set[str] | None = None) -> str:
    f = lambda iso: f"{date.fromisoformat(iso).day} {G.MESES[date.fromisoformat(iso).month - 1]}"  # noqa: E731
    pagadas = pagadas or set()
    # Cortas: el banner del iPhone muestra pocas líneas
    lineas = [f"💳 {x['tarjeta']}: pagar ${x['falta']:,.2f} antes del {f(x['limite'])}" for x in por_pagar or []]
    estados = [f"📄 {x['tarjeta']}: cortó {f(x['corte'])}" + ("" if f"{x['tarjeta']}|{x['corte']}" in pagadas
               else f", pagar antes del {f(x['limite_pago'])}") for x in faltan]
    if estados:
        lineas += ["Estados de cuenta por subir:"] + estados
    if pdfs_pendientes:
        lineas.append(f"🔍 {pdfs_pendientes} PDF sin conciliar")
    return "\n".join(lineas)


def escribir_alertas() -> dict:
    cfg = G.cargar_config()
    import claude_local
    # sin Claude no hay conciliación: avisar de estados de cuenta pendientes solo estorba
    faltan = estados_faltantes(cfg) if claude_local.disponible() else []
    try:
        import agente_datos as A
        pendientes = len(A.pendientes())
    except Exception:  # noqa: BLE001
        pendientes = 0
    try:
        pt = G.calcular(escribir_archivos_iphone=False)["pagos_tarjetas"]
    except Exception:  # noqa: BLE001
        pt = {}
    pagadas = {f"{n}|{p['corte']}" for n, p in pt.items() if p["estado"] == "pagada"}
    por_pagar = pagos_por_hacer(pt)
    texto = texto_alertas(faltan, pendientes, por_pagar, pagadas)
    ruta = G.carpeta_icloud(cfg) / "alertas.txt"
    if texto:
        if not ruta.exists() or ruta.read_text(encoding="utf-8") != texto:
            ruta.write_text(texto, encoding="utf-8", newline="\n")
    elif ruta.exists():
        ruta.unlink()
    return {"faltan": faltan, "pdfs_pendientes": pendientes, "por_pagar": por_pagar, "texto": texto}


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    r = escribir_alertas()
    try:  # de paso, mantiene al día estado.json (lo usa el Atajo para decir cuánto te queda)
        import resumen_diario
        resumen_diario.escribir_estado()
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo actualizar estado.json: {e}")
    print(r["texto"] or "Sin estados de cuenta pendientes.")


if __name__ == "__main__":
    main()
