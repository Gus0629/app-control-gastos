---
name: conciliar-estado
description: Concilia los estados de cuenta (PDF) del usuario contra lo registrado en su app de control de gastos. Úsalo cuando diga "concilia", "revisa mi estado de cuenta", "ya subí mis estados", o al iniciar el mes con PDFs nuevos.
---

# Conciliar estados de cuenta

Objetivo: por cada PDF nuevo, extraer los movimientos del estado de cuenta a JSON, correr el conciliador y
explicarle al usuario (en español, breve) qué no cuadra. Todo es local; no uses APIs ni servicios de pago.

## 1. Encontrar PDFs nuevos
```
python app/agente_datos.py pendientes
```
Busca en `Estados de Cuenta/` (proyecto) y en `iCloud Drive/Gastos/Estados de cuenta/` (el usuario puede
dejarlos ahí desde el iPhone). Si el usuario nombra un PDF concreto, usa ese aunque ya se haya procesado.
Si no hay pendientes, díselo y termina.

## 2. Leer cada PDF
```
python app/agente_datos.py pdf "<ruta del pdf>"
```
Si el texto sale vacío o ilegible (PDF escaneado), lee el PDF directamente con la herramienta Read.
Si pide contraseña, pídele al usuario que lo guarde sin contraseña; no intentes adivinarla.

Identifica:
- **tarjeta**: debe ser EXACTAMENTE uno de los nombres de `config.json` → `tarjetas[].nombre`
  (p. ej. "Visa Oro"). Si no es ninguna, pregunta.
- **corte** (fecha de corte), **periodo_inicio** (inicio del periodo del estado), **fecha_limite_pago**,
  **pago_para_no_generar_intereses**, **pago_minimo**, **saldo_al_corte**.
- **movimientos** del periodo: cargos, mensualidades de meses sin intereses, pagos/abonos, comisiones,
  intereses e IVA. No incluyas el saldo anterior ni los totales.

## 3. Escribir el JSON
Ruta: `data/agente/estados/<Tarjeta_sin_espacios>_<corte>.json` (ej. `Visa_Oro_2026-12-12.json`).
```json
{
  "archivo": "Estado de cuenta.pdf",
  "tarjeta": "Visa Oro",
  "corte": "2026-12-12",
  "periodo_inicio": "2026-11-13",
  "fecha_limite_pago": "2027-01-01",
  "pago_para_no_generar_intereses": 12345.67,
  "pago_minimo": 1234.00,
  "saldo_al_corte": 23456.78,
  "notas": "Cualquier cosa rara que veas (intereses, comisiones, cargos duplicados, promociones que vencen).",
  "movimientos": [
    {"fecha": "2026-11-20", "descripcion": "WALMART TRES LAGOS", "monto": 1234.50, "tipo": "cargo"},
    {"fecha": "2026-12-12", "descripcion": "AMAZON MSI", "monto": 173.00, "tipo": "msi", "parcialidad": "14/15"},
    {"fecha": "2026-11-25", "descripcion": "PAGO SPEI", "monto": -5000.00, "tipo": "pago"},
    {"fecha": "2026-12-12", "descripcion": "INTERESES", "monto": 85.10, "tipo": "interes"}
  ]
}
```
Reglas: montos en pesos, positivos para cargos y negativos para pagos/abonos. `tipo` ∈ cargo, msi, pago,
abono, devolucion, comision, interes, iva. Para mensualidades de MSI usa la fecha de corte y `tipo: "msi"`.
Revisa que la suma de cargos se parezca a lo que el estado reporta como cargos del periodo; si no, revisa.

## 4. Conciliar y marcar
```
python app/conciliar.py data/agente/estados/<archivo>.json
python app/agente_datos.py marcar-procesado "<ruta del pdf>" <archivo>.json
```
El conciliador busca cada cargo en la plataforma (misma tarjeta, ±4 días, mismo monto; MSI por monto en el
mismo corte) y escribe `data/agente/conciliaciones/<archivo>.json`, que el sitio muestra en la pestaña
**🔍 Conciliación**. Estados posibles: coincide, diferencia, falta_en_plataforma, falta_en_estado,
antes_de_registros (cargos anteriores al inicio de los registros, `inicio` en `config.json`: no son error).

## 5. Reportar
Resume por tarjeta: cuánto dice el banco vs. la plataforma, qué falta capturar, qué capturó y no aparece
(¿otra tarjeta? ¿aún no se cobra?), diferencias de monto, y cualquier interés o comisión. Recuérdale que en
`http://localhost:8765/#conciliacion` puede agregar con un clic lo que falta o marcarlo como ignorado.
No modifiques `gastos.csv` tú mismo salvo que el usuario lo pida.
Intereses, IVA de intereses y comisiones del banco van en la categoría **📈 Intereses** (nunca en 🏦 Deudas),
con fecha del inicio del periodo en que se pagan y descripción "Intereses + IVA <Tarjeta> (corte <d-mmm>)".
Si hay compras a meses CON intereses, su interés e IVA ya vienen dentro de la mensualidad: réstalos para no
contarlos dos veces.

Después, si hubo cambios importantes, ofrece actualizar las recomendaciones (skill `recomendaciones`).
