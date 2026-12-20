"""Resumen diario de cómo vas, con un comentario corto de Sonnet.

  python app/resumen_diario.py            → escribe iCloud Drive/Gastos/resumen.txt (con comentario de Sonnet)
  python app/resumen_diario.py --sin-ia   → igual, sin llamar a Claude
  python app/resumen_diario.py --estado   → solo actualiza estado.json (lo usa el Atajo al registrar un gasto)

El comentario usa Claude Code con el plan del usuario (claude -p --model sonnet), no la API de pago.
Si Claude no responde, el resumen se escribe igual, sin comentario.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar as G  # noqa: E402

MODELO = os.environ.get("GASTOS_MODELO_RESUMEN", "sonnet")
AGENTE = G.RAIZ / "data" / "agente"


def pesos(x: float) -> str:
    return f"${x:,.0f}"


def calcular_estado(d: dict | None = None) -> dict:
    d = d or G.calcular(escribir_archivos_iphone=False)
    cfg, hoy = d["config"], date.fromisoformat(d["hoy"])
    pres = cfg["presupuesto_periodo"]
    actual = next(p for p in d["periodos"] if p["estado"] == "actual")
    movs = [m for m in d["movimientos"] if m["periodo"] == actual["id"] and not m.get("aparte")]
    total = sum(m["monto"] for m in movs)
    fin = date.fromisoformat(actual["fin"])
    dias = (fin - hoy).days + 1
    restante = pres - total
    return {
        "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "periodo": actual["etiqueta"],
        "presupuesto": pres,
        "comprometido": round(total, 2),
        "ya_cargado": round(sum(m["monto"] for m in movs if not m["programado"]), 2),
        "restante": round(restante, 2),
        "dias_restantes": dias,
        "por_dia": round(max(restante, 0) / dias, 2) if dias > 0 else 0,
        "gastos_capturados": len(d["gastos"]),
    }


def escribir_estado(d: dict | None = None) -> dict:
    """estado.json en iCloud: el Atajo lo lee para decir cuánto te queda al registrar un gasto."""
    est = calcular_estado(d)
    cfg = G.cargar_config()
    ruta = G.carpeta_icloud(cfg) / "estado.json"
    ruta.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return est


def datos_para_comentario(d: dict, est: dict) -> dict:
    hoy = date.fromisoformat(d["hoy"])
    periodos = d["periodos"]
    i = next(k for k, p in enumerate(periodos) if p["estado"] == "actual")
    actual, previo = periodos[i], periodos[i - 1] if i > 0 else None
    dia_del_periodo = (hoy - date.fromisoformat(actual["inicio"])).days

    def variables_por_cat(p: dict, hasta_dia: int | None) -> dict:
        ini = date.fromisoformat(p["inicio"])
        out = defaultdict(float)
        for m in d["movimientos"]:
            if m["periodo"] == p["id"] and m["tipo"] == "gasto":
                if hasta_dia is None or (date.fromisoformat(m["fecha"]) - ini).days <= hasta_dia:
                    out[m["categoria"]] += m["monto"]
        return {k: round(v, 2) for k, v in sorted(out.items(), key=lambda x: -x[1])}

    hoy_movs = [m for m in d["movimientos"] if m["fecha"] == hoy.isoformat() and not m["programado"]]
    semana = [m for m in d["movimientos"] if m["tipo"] == "gasto" and hoy - timedelta(days=6) <= date.fromisoformat(m["fecha"]) <= hoy]
    terminan = [c for c in d["msi"] if c["ultimo_pago"] <= (hoy + timedelta(days=60)).isoformat()]
    return {
        **{k: est[k] for k in ("periodo", "presupuesto", "comprometido", "ya_cargado", "restante", "dias_restantes", "por_dia")},
        "nota": ("comprometido incluye fijos y mensualidades del periodo aunque aún no se cobren. "
                 "El presupuesto incluye los gastos fijos y las mensualidades; lo pagado con vales u otras tarjetas "
                 "'fuera del presupuesto' no cuenta. Los pagos a tarjetas no son gastos. " + d["config"].get("notas_agente", "")).strip(),
        "hoy": [{"descripcion": m["descripcion"], "categoria": m["categoria"], "monto": m["monto"], "tipo": m["tipo"]} for m in hoy_movs],
        "ultimos_7_dias_total": round(sum(m["monto"] for m in semana), 2),
        "gasto_variable_periodo_por_categoria": variables_por_cat(actual, None),
        "gasto_variable_periodo_anterior_al_mismo_dia": variables_por_cat(previo, dia_del_periodo) if previo else None,
        "msi_que_terminan_en_60_dias": [{"descripcion": c["descripcion"], "mensualidad": c["mensualidad"], "ultimo_pago": c["ultimo_pago"]} for c in terminan],
        "fijos_por_confirmar": [f["nombre"] for f in d["config"].get("gastos_fijos", []) if f.get("activo", True) and f.get("por_confirmar")],
    }


def comentario_sonnet(datos: dict) -> str:
    import claude_local
    exe = claude_local.ejecutable()
    if not exe:
        return ""
    instrucciones = (
        "Eres el asesor de presupuesto personal del usuario. Con estos datos de hoy escribe UN comentario para una "
        "notificación del celular: máximo 200 caracteres, español de México, tono amable y directo, con un dato "
        "concreto de sus números y una acción para mañana. Sin saludo, sin markdown, sin emojis, sin comillas. "
        "No repitas el total ni lo que le queda (eso ya aparece arriba). No des asesoría de inversión. "
        "Responde solo con el comentario.\n\nDatos:\n" + json.dumps(datos, ensure_ascii=False)
    )
    try:
        p = subprocess.run(
            [exe, "-p", instrucciones, "--model", MODELO, "--output-format", "json",
             "--disallowedTools", "Bash", "Edit", "Write", "Read", "Glob", "Grep", "WebFetch", "WebSearch", "NotebookEdit", "Task"],
            cwd=G.RAIZ, capture_output=True, stdin=subprocess.DEVNULL, timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        salida = p.stdout.decode("utf-8", "replace").strip()
        j = json.loads(salida.splitlines()[-1]) if salida else {}
        if p.returncode != 0 or j.get("is_error"):
            return ""
        texto = " ".join(str(j.get("result") or "").split()).strip('"“” ')
        return texto[:280]
    except Exception:  # noqa: BLE001
        return ""


def escribir_resumen(con_ia: bool = True) -> dict:
    d = G.calcular(escribir_archivos_iphone=False)
    est = escribir_estado(d)
    hoy = d["hoy"]
    hoy_movs = [m for m in d["movimientos"] if m["fecha"] == hoy and not m["programado"]]
    gastos_hoy = [m for m in hoy_movs if m["tipo"] == "gasto"]
    otros_hoy = [m for m in hoy_movs if m["tipo"] != "gasto"]

    if est["restante"] >= 0:
        linea1 = (f"💰 Comprometido {pesos(est['comprometido'])} de {pesos(est['presupuesto'])} · te quedan "
                  f"{pesos(est['restante'])} (≈{pesos(est['por_dia'])}/día, {est['dias_restantes']} días)")
    else:
        linea1 = (f"💰 Comprometido {pesos(est['comprometido'])} de {pesos(est['presupuesto'])} · "
                  f"te pasaste {pesos(-est['restante'])} · faltan {est['dias_restantes']} días")
    linea2 = (f"Hoy: {pesos(sum(m['monto'] for m in gastos_hoy))} en {len(gastos_hoy)} gasto{'s' if len(gastos_hoy) != 1 else ''}"
              if gastos_hoy else "Hoy no capturaste gastos.")
    if otros_hoy:
        linea2 += f" Además se cargaron {pesos(sum(m['monto'] for m in otros_hoy))} de fijos/mensualidades."
    lineas = [linea1, linea2]

    comentario = comentario_sonnet(datos_para_comentario(d, est)) if con_ia else ""
    if comentario:
        lineas.append("💬 " + comentario)
    texto = "\n".join(lineas)

    cfg = d["config"]
    (G.carpeta_icloud(cfg) / "resumen.txt").write_text(texto, encoding="utf-8", newline="\n")
    AGENTE.mkdir(parents=True, exist_ok=True)
    (AGENTE / "resumen_diario.json").write_text(json.dumps(
        {"generado": datetime.now().strftime("%Y-%m-%d %H:%M"), "texto": texto, "comentario": comentario, "estado": est},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return {"texto": texto, "comentario": comentario}


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if "--estado" in sys.argv:
        r = escribir_estado()
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    r = escribir_resumen(con_ia="--sin-ia" not in sys.argv)
    print(r["texto"])


if __name__ == "__main__":
    main()
