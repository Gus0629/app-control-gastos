---
name: recomendaciones
description: Genera recomendaciones personalizadas sobre el control de gastos del usuario y las publica en la pestaña "Recomendaciones" de su sitio local. Úsalo cuando pida consejos, recomendaciones, un análisis de sus gastos o "¿cómo voy?".
---

# Recomendaciones de control de gastos

Todo es local y gratuito: lees los datos con un script y escribes un JSON. No uses APIs ni servicios de pago.

## 1. Leer los datos
```
python app/agente_datos.py resumen
```
Trae presupuesto, cada periodo (15 al 14) con totales por tipo y categoría, gastos fijos, meses sin
intereses (mensualidad, saldo, cuándo terminan), descripciones con más gasto y resultados de conciliación.
También trae lo más reciente sobre tarjetas, que manda sobre cualquier cálculo tuyo:
- `estado_tarjetas`: por tarjeta, el último estado de cuenta (monto real si viene del estado, lo **ya pagado**,
  lo que **falta**, el mínimo y la fecha límite real) y lo que lleva el ciclo en curso. Una tarjeta con
  `situacion` "pagada" o "sin_cargos" no necesita pago: no recomiendes pagarla. Si es "parcial", habla de lo
  que falta, no del monto total.
- `pagos_registrados`: los pagos que el usuario ya hizo a sus tarjetas (no son gastos).
- `saldos_debito`: saldo de vales o cuentas de débito con su recarga mensual.
- Cada periodo trae `fuera_del_presupuesto`: lo gastado con tarjetas que no cuentan contra el presupuesto
  (p. ej. vales de despensa). No lo sumes al presupuesto ni lo trates como ingreso.
- `nota` incluye las notas del usuario (su contexto y su plan); respétalas.
Si existe `data/agente/recomendaciones.json`, léelo para no repetir lo mismo y para ver si siguió consejos previos.

## 2. Analizar
Piensa como un asesor de presupuesto personal, concreto y con números del usuario:
- ¿Va dentro del presupuesto? ¿Cuánto le queda por día? ¿Qué periodo futuro se ve apretado?
- Qué parte del presupuesto ya está comprometida antes de gastar (fijos + mensualidades) y cuándo se libera
  (qué compras a meses terminan y cuánto liberan).
- Categorías que crecen o se salen de lo normal; gastos hormiga (muchas compras chicas repetidas).
- Riesgo de meses sin intereses: cuántas compras activas, si conviene no abrir nuevas hasta que bajen.
- Tarjetas: usa `estado_tarjetas` para fechas límite y montos (no los recalcules con el día de corte);
  lo que falta pagar para no generar intereses, intereses o comisiones detectados en la conciliación, cargos
  que faltan por capturar.
- Gastos fijos "por confirmar" (estimados) que conviene confirmar; suscripciones que podría revisar.

Límites: habla de presupuesto, hábitos de gasto, deudas de tarjeta y orden. No des asesoría de inversión
(qué comprar, acciones, cripto, fondos); si el tema surge, sugiere consultar a un asesor certificado.
No inventes datos: si algo no está en el resumen, no lo afirmes.

## 3. Escribir `data/agente/recomendaciones.json`
```json
{
  "generado": "2026-12-06 22:00",
  "titular": "Una frase sobre cómo va el periodo.",
  "resumen": "2–4 frases con el panorama general.",
  "recomendaciones": [
    {
      "titulo": "Corto y accionable",
      "detalle": "Qué hacer y por qué, con sus números.",
      "prioridad": "alta | media | baja",
      "categoria": "Presupuesto | Meses sin intereses | Tarjetas | Gastos fijos | Hábitos | Conciliación",
      "ahorro_estimado": 0
    }
  ],
  "metas": ["Meta concreta y medible para el siguiente periodo"]
}
```
Entre 4 y 8 recomendaciones, ordenadas por prioridad. `ahorro_estimado` en pesos por periodo, o `null` si
no aplica. El sitio lo muestra en `http://localhost:8765/#recomendaciones` (recarga la página).

## 4. Responder
En el chat da solo el titular y las 2–3 recomendaciones más importantes, y dile que el resto está en la
pestaña Recomendaciones.
