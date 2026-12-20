# Guía de uso

Esta guía explica cómo sacarle todo el provecho a Control de Gastos una vez instalada: cómo abrirla, qué hace cada
pestaña y qué hacer cada día, cada quincena y cuando llegan tus estados de cuenta.

¿Aún no la instalas? Empieza por **[INSTALAR.md](INSTALAR.md)** (app para Windows o Mac) o por el
[README](README.md#modo-proyecto-desarrollo) (modo proyecto, con Python). Para el iPhone: **[ATAJO.md](ATAJO.md)** y
**[ATAJO.md › Notificaciones](ATAJO.md#notificaciones-en-el-iphone)**.

---

## 1. Cómo funciona, en una imagen

```
iPhone (Atajo "Gasto")  ──►  iCloud Drive › Gastos › gastos.csv  ──►  tu computadora  ──►  sitio local
     capturas un gasto            el archivo viaja solo                 calcula todo        http://localhost:8765
```

- **Capturas** cada gasto en el iPhone con el Atajo (o en el sitio con **＋ Gasto**).
- La **computadora** junta esos gastos con tus **gastos fijos** y tus **compras a meses**, y calcula periodos,
  tarjetas y presupuesto.
- El **sitio** te lo muestra y te deja editar todo. Nada sale de tu computadora: no hay nube ni base de datos.
- **Claude** (opcional) concilia tus estados de cuenta, te da recomendaciones y responde preguntas.

### Dos calendarios que conviene distinguir

| | Qué es | Para qué sirve |
|---|---|---|
| **Periodo** (p. ej. del 15 al 14) | Va de tu día de pago al día anterior del mes siguiente | Controlar tu **presupuesto**: cuánto has gastado y cuánto te queda |
| **Ciclo de tarjeta** (de corte a corte) | Lo que entra en cada estado de cuenta | Saber **cuánto pagar** de cada tarjeta y antes de qué día |

Un mismo gasto cuenta en los dos: en el periodo según su **fecha** y en la tarjeta según su **corte**.

### Tres tipos de movimiento

- **Gasto** (del día a día): lo que capturas.
- **Fijo**: se registra solo cada mes (renta, gimnasio, suscripciones, colegiaturas…).
- **Mensualidad** de meses sin intereses: la app reparte cada compra a meses en los cortes que le tocan.

En las tablas, lo **rayado o en gris** es lo **programado**: fijos y mensualidades que todavía no llegan.

---

## 2. Abrir y cerrar

### App instalada (Windows o Mac)
- **Abrir:** doble clic en **Control de Gastos**. Se abre tu navegador en `http://localhost:8765`.
- **Cerrar:** cierra la pestaña; la app se apaga sola a los pocos minutos. También puedes usar
  **⚙️ Ajustes › Cerrar la app ahora**.

### Modo proyecto (con Python)
- **Abrir:** doble clic en **`abrir_sitio.bat`** (en Mac: `python3 app/servidor.py`). Se abre una ventana negra y
  el navegador. **Deja esa ventana abierta** mientras usas el sitio.
- **Cerrar:** cierra la ventana negra.
- **Después de actualizar el código** (por ejemplo, tras un `git pull` o un cambio que hizo Claude), cierra la
  ventana y vuelve a abrir `abrir_sitio.bat`: la versión que ya estaba abierta no ve los cambios.
- Si dice que **el puerto está en uso**, el sitio ya está abierto: entra a `http://localhost:8765`.
- `actualizar.bat` recalcula sin abrir el sitio y abre el Excel del reporte (`reporte/Reporte Gastos.xlsx`).

### Dentro del sitio
- **↻** (arriba a la derecha) vuelve a leer lo que llegó del iPhone. El sitio también se actualiza solo.
- **＋ Gasto** registra un gasto desde la computadora.
- El selector de **periodo** cambia el periodo que ves en Resumen.
- La franja de **Avisos** de arriba te dice si algo necesita atención (un renglón del iPhone que no se pudo leer,
  estados de cuenta por subir, etc.).

---

## 3. Capturar gastos

### Desde el iPhone (lo normal)
Abre el Atajo **Gasto**: eliges tarjeta, monto, categoría, descripción (te sugiere las que ya usaste) y si es a
meses. Al guardar te dice cuánto te queda del periodo. Arma el Atajo con [ATAJO.md](ATAJO.md).

### Desde la computadora
**＋ Gasto**: fecha y hora, monto, tarjeta, categoría, descripción y forma de pago (contado o meses).

### Editar o borrar
En **🧾 Movimientos**, con ✏️ y 🗑. Solo se editan ahí los gastos capturados; los fijos se cambian en
**🔁 Gastos fijos** y las compras a meses anteriores en **📅 Meses sin intereses**.

### Compras a meses
Captura la compra **una sola vez** con el monto total y el número de meses. La app crea una mensualidad en cada
corte (con avance 1/6, 2/6…), la cuenta en el periodo que le toca y te dice cuándo termina.

### Qué categoría usar (sugerencia)
- **📈 Intereses**: intereses, su IVA y comisiones que cobra el banco por no pagar completo o por disposiciones.
- **🧾 Comisión por Administración**: cuotas fijas de manejo o administración de una tarjeta (suelen ser mensuales:
  regístralas como gasto fijo).
- **🏦 Deudas**: mensualidades de compras a meses que ya traías.

Así sabes cuánto te cuesta financiarte, separado de lo que compras.

---

## 4. Las pestañas, una por una

### 📊 Resumen
Tu periodo de un vistazo.
- **Cuánto llevas y cuánto te queda** del presupuesto, con la dona de % usado y una barra que separa gasto del día
  a día, fijos y meses.
- **Del día a día / Gastos fijos / Meses sin intereses**: cuánto va en cada tipo.
- **Por categoría**: toca una para ver sus movimientos.
- **Pagos de tarjeta**: cuánto pagar de cada tarjeta y antes de qué día. Marca **✓ pagada**, **falta** (pago
  parcial), **pronto** (vence en 5 días o menos) o **acumulando** (ciclo que aún no corta).
- **Próximos cargos (10 días)**: fijos y mensualidades que vienen.
- **Últimos gastos capturados** y **En qué se va más** (descripciones con más gasto, sin fijos ni meses).

### 🧾 Movimientos
Todo lo registrado, con gráfica por categoría.
- Vista **Mes (15 al 14)**, **Año calendario** o **Todo**.
- Filtros por tarjeta, categoría, tipo y texto.
- ✏️ / 🗑 para corregir o borrar gastos capturados.

### 💳 Tarjetas
Una ficha por tarjeta.

**Tarjeta de crédito**
- **Por pagar (cortó el …)**: lo que pide el último estado de cuenta y la fecha límite. Si capturaste el monto real
  del estado (o se leyó del PDF al conciliar), dice **del estado de cuenta**; si no, es lo que suma la app.
- **Ya pagaste / Falta / Pago mínimo cubierto**, según los pagos que registres.
- **Ciclo en curso**: lo acumulado hasta hoy, lo programado (fijos y mensualidades) y el total estimado del
  siguiente estado.
- Toca la ficha para ver abajo **todos los movimientos de cada corte** y los **pagos** hechos a ese estado.

**Registrar un pago** (botón **💳 Registrar pago**):
1. Elige el **estado de cuenta**: el último que cortó o el **ciclo en curso** (si pagas por adelantado).
2. Pon la **fecha** y el **monto pagado** (ya viene con lo que falta) y, si quieres, una nota.
3. Opcional: captura los montos del estado de cuenta (**pago para no generar intereses**, **pago mínimo** y
   **fecha límite**). La app usará esos en lugar de su cálculo, que no incluye saldos anteriores ni intereses.
4. **Guardar.** La ficha cambia a **✓ pagada** o **pago parcial**. Si te equivocaste, borra el pago con 🗑 en el
   detalle de la tarjeta.

Los pagos **no son gastos**: solo liquidan lo que ya registraste, así que no mueven tu presupuesto.

**Tarjeta de débito o vales**
- Lo gastado con ella en el periodo.
- Si le configuras un **saldo** y una **recarga mensual** (ver [Configuraciones avanzadas](#7-configuraciones-avanzadas)),
  muestra **Disponible hoy** y **Próximo depósito**. Útil para vales de despensa.

### 📅 Meses sin intereses
- Cuánto pagas de meses **este periodo**, el **saldo pendiente** total y la **próxima compra en terminar**.
- Gráfica de **cuánto pagarás de meses en cada periodo**: así ves cuándo se libera tu presupuesto.
- Tabla de compras vigentes con avance, lo que falta y cuándo terminan.
- **＋ Compra a meses anterior**: para compras a meses que ya traías antes de usar la app (monto total, meses,
  fecha de compra y cuántas mensualidades ya te cobraron).

### 🔁 Gastos fijos
Lo que se cobra solo cada mes.
- **Nombre, monto, tarjeta, categoría y día** del mes en que se cobra.
- **Activo**: quítalo para pausarlo sin borrarlo.
- **Por confirmar**: marca un monto estimado (p. ej. una suscripción en dólares).
- **Desde / Hasta**: para fijos que empiezan o terminan en una fecha (una colegiatura con fin conocido).
- Recuerda **Guardar** después de cambiar algo.

### 📈 Historial
- Gasto por periodo, con los periodos futuros como **proyección** (solo fijos y mensualidades ya conocidos).
- Tabla de categorías por periodo, para comparar mes contra mes.

### 🔍 Conciliación (con Claude)
Compara tus estados de cuenta contra lo que registraste.
1. Guarda el **PDF** del estado de cuenta en la carpeta **Estados de Cuenta** del proyecto, o desde el iPhone en
   **iCloud Drive › Gastos › Estados de cuenta**.
2. Clic en **▶ Conciliar estados nuevos**.
3. Para cada estado verás lo que dice el banco, lo que tienes registrado, la **diferencia** y el pago para no
   generar intereses. En **Por revisar** aparece lo que no cuadra: cargos que te faltan capturar, montos distintos
   o cosas registradas que el banco no tiene. Puedes **agregar** lo que falta o **ignorarlo**.
4. Al conciliar, el **monto del estado, el mínimo y la fecha límite** se llenan solos en
   **💳 Tarjetas › Registrar pago** (lo que hayas capturado a mano tiene prioridad).

### 💡 Recomendaciones (con Claude)
- **▶ Actualizar recomendaciones**: Claude analiza tus datos y deja consejos.
- **Alertas automáticas**: se calculan al momento sin Claude (presupuesto, categorías que se dispararon, pagos que
  vencen pronto, fijos estimados, estados por conciliar).

### 💬 Preguntar al agente (con Claude)
Pregunta en español lo que quieras sobre tus gastos ("¿en qué gasté más este periodo?", "¿cuánto pago de meses
en marzo?"). Solo lee tus datos; no cambia nada. Cada respuesta tarda unos 20–60 segundos.

### ⚙️ Ajustes
- **Presupuesto por periodo** (incluye los gastos fijos), **día de pago** y **desde cuándo** cuentan tus registros.
- **Días antes del corte que ya pasan al siguiente estado** (ver [abajo](#cargos-cerca-del-corte)).
- **Tarjetas**: nombre, tipo, día de corte, días para pagar y si está **activa**. Una tarjeta inactiva deja de
  salir en el Atajo pero conserva sus movimientos. Si cambias el nombre, cambia en todos tus datos.
- **Categorías**: agrega, renombra (puedes empezar con un emoji) o borra las que no tengan movimientos.
- **Notas para el agente**: contexto para Claude ("el presupuesto incluye la renta", "estoy pagando una deuda").
- **Reporte en Excel** e **iCloud y archivos** (carpeta que comparte con el iPhone).

---

## 5. Tu rutina

### Cada día
- Captura cada gasto en el iPhone al momento. Elige bien la **tarjeta**: de eso depende en qué estado de cuenta cae.
- Si pagas con vales o débito, elige esa tarjeta para que su saldo cuadre.

### Cada semana (2 minutos)
- Abre **📊 Resumen**: revisa cuánto te queda y si alguna categoría va disparada.
- Mira **Pagos de tarjeta** y **Próximos cargos**.

### Cuando corta una tarjeta
1. Descarga el **PDF** del estado de cuenta y guárdalo en **Estados de Cuenta** (o en iCloud › Gastos › Estados de cuenta).
2. **🔍 Conciliación › ▶ Conciliar estados nuevos.** Agrega lo que faltó capturar (intereses, comisiones, cargos
   que se te pasaron).
3. Revisa en **💳 Tarjetas** que el monto por pagar coincida con tu app del banco.

### Cuando pagas una tarjeta
**💳 Tarjetas › Registrar pago.** Si no pagaste completo, la ficha te dice cuánto falta y si cubriste el mínimo.

### Cada periodo (tu día de pago)
- Revisa en **📈 Historial** cómo cerraste contra tu presupuesto.
- Actualiza **💡 Recomendaciones**.
- Ajusta fijos que cambiaron de monto (p. ej. suscripciones en dólares) en **🔁 Gastos fijos**.

---

## 6. Notificaciones en el iPhone

Con las tareas programadas y las automatizaciones de [ATAJO.md › Notificaciones](ATAJO.md#notificaciones-en-el-iphone), el iPhone te avisa:
- **📄 Estados de cuenta por subir**: una tarjeta ya cortó y aún no concilias su estado. Se quita al conciliarlo
  (o con **Omitir** en el sitio).
- **💳 Pagos por hacer**: faltan 3 días o menos para la fecha límite y no has pagado completo. Se quita al
  registrar el pago.
- **Resumen diario** con cómo vas y un comentario de Claude.
- Al capturar un gasto, el Atajo te dice **cuánto te queda** del periodo.

Las tareas corren con la computadora prendida; si estaba apagada, corren al prenderla.

---

## 7. Configuraciones avanzadas

Estas opciones se guardan en `config.json` (en la app instalada: **Documentos › Control de Gastos**). Edítalo con
cuidado o pídele a Claude Code que lo haga.

### Cargos cerca del corte
Lo que se cobra el día del corte o justo antes muchas veces el banco lo aplica después y sale en el **siguiente**
estado de cuenta. Con **Días antes del corte** = 1 (valor por omisión) y corte el 12, lo cobrado el 11 y el 12 se
cuenta en el estado siguiente. Las mensualidades de meses sin intereses no se mueven.
- Global: **⚙️ Ajustes** (`"dias_desfase_corte"` en `config.json`, de 0 a 5).
- Solo para una tarjeta: agrega `"dias_desfase_corte": 2` dentro de esa tarjeta.

### Saldo de vales o de una cuenta de débito
Agrega a la tarjeta el saldo que tenía en una fecha y, si aplica, su depósito mensual:
```json
{"nombre": "Vales Despensa", "tipo": "debito", "activa": true,
 "saldo": {"monto": 250.00, "fecha": "2026-01-10"},
 "recarga": {"monto": 3000.00, "dia": 23}}
```
La app suma el depósito cada mes en ese día y resta lo que captures con esa tarjeta después de la fecha. Si no
cuadra con tu app del banco, actualiza `saldo` con el monto y la fecha de hoy.

### Fijos con fecha de inicio o fin
En **🔁 Gastos fijos** (columnas Desde / Hasta) o en `config.json` con `"desde"` y `"hasta"` (formato `AAAA-MM-DD`).

### Corte movido por fin de semana
Si el banco corta un día antes o después porque el corte cayó en fin de semana, no hace falta cambiar nada: la app
usa el día de corte configurado y la conciliación empareja el estado aunque la fecha se haya movido hasta 5 días.

---

## 8. Dónde están tus datos

| Qué | Dónde |
|---|---|
| Gastos capturados | `iCloud Drive › Gastos › gastos.csv` (un gasto por renglón: `fecha\|tarjeta\|categoría\|descripción\|monto\|meses`) |
| Configuración (presupuesto, tarjetas, categorías, fijos) | `config.json` |
| Compras a meses anteriores | `data/msi_iniciales.csv` |
| Pagos a tarjetas y montos de estados de cuenta | `data/pagos.json` |
| Estados de cuenta conciliados y recomendaciones | `data/agente/` |
| PDF de estados de cuenta | `Estados de Cuenta/` o `iCloud Drive › Gastos › Estados de cuenta` |

En modo proyecto viven en la carpeta del repositorio; en la app instalada, en **Documentos › Control de Gastos**.
Ninguno de estos archivos se sube a GitHub.

---

## 9. Si algo no cuadra

- **No aparece un gasto del iPhone:** espera unos segundos a que iCloud sincronice y toca **↻**. Si sale en
  **Avisos** como renglón no leído, corrígelo en `gastos.csv` o captúralo de nuevo.
- **No veo un cambio reciente de la app:** cierra y vuelve a abrir el sitio (en modo proyecto, `abrir_sitio.bat`).
- **"Por pagar" no coincide con el banco:** la app no conoce saldos anteriores, intereses ni lo que no capturaste.
  Concilia el estado o captura su monto en **Registrar pago**.
- **Un cargo salió en el estado siguiente:** es normal si se cobró cerca del corte; ajusta **Días antes del corte**.
- **Una tarjeta que ya no usas sigue en el Atajo:** desmárcala como **Activa** en **⚙️ Ajustes › Tarjetas** y
  guarda.
- **Las pestañas de Claude dicen "Disponible con Claude":** instala [Claude Code](https://claude.com/claude-code)
  e inicia sesión; luego recarga la página.
