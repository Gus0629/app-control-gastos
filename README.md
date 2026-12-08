# Control de Gastos

Control de gastos personal: los gastos se capturan en segundos desde un **Atajo de iPhone**, viajan por
**iCloud Drive** y una laptop con Windows los convierte en un **sitio local** con presupuesto, tarjetas,
meses sin intereses y un **agente** (Claude Code) que concilia estados de cuenta y da recomendaciones.

Todo corre en tu computadora: no hay servidor en la nube, base de datos ni API de pago.

## Qué hace
- **Atajo "Gasto" (iPhone):** tarjeta, monto, categoría, descripción (sugiere las que ya usaste) y meses.
  Al guardar te dice cuánto te queda del periodo.
- **Periodos de pago:** el presupuesto se controla del día de pago al día anterior del mes siguiente
  (p. ej. del 15 al 14). Cada tarjeta, además, de corte a corte.
- **Meses sin intereses:** registras la compra una vez y la app reparte la mensualidad en cada corte, con avance (5/12).
- **Gastos fijos** (renta, gimnasio, suscripciones…) que se cargan solos cada periodo.
- **Sitio local** (http://localhost:8765): resumen, movimientos con gráfica por categoría (por periodo,
  año o todo), tarjetas, MSI, fijos, historial y ajustes. Desde ahí se agregan, editan y borran gastos.
- **Agente con Claude Code** (usa tu plan de Claude, sin costo extra):
  - 🔍 **Conciliación:** lee los PDF de tus estados de cuenta y te dice qué no cuadra.
  - 💡 **Recomendaciones** sobre tus gastos.
  - 💬 **Chat** de solo lectura sobre tus datos.
- **Notificaciones en el iPhone:** estados de cuenta pendientes y un resumen diario con comentario de Claude.

## Requisitos
- Windows con **Python 3.10+** e **iCloud para Windows** (con iCloud Drive activado).
- iPhone con la app **Atajos**.
- Opcional, para el agente: **[Claude Code](https://claude.com/claude-code)** instalado y con sesión iniciada.

## Instalación
1. Clona o descarga este repositorio.
2. Instala las dependencias:
   ```
   pip install -r requirements.txt
   ```
3. Doble clic en **`abrir_sitio.bat`**. La primera vez crea `config.json` a partir de `config.ejemplo.json`
   y la carpeta **iCloud Drive › Gastos** con lo que necesita el Atajo.
4. Ajusta **`config.json`**: presupuesto, día de pago (`dia_inicio_periodo`), fecha de `inicio`, tarjetas
   (día de corte y días para pagar), categorías y gastos fijos. Lo más común también se edita en el sitio, en **Ajustes**.
5. Opcional: si ya tienes compras a meses, cópialas a `data/msi_iniciales.csv` con el formato de
   `data/msi_iniciales.ejemplo.csv`.
6. Arma el Atajo en el iPhone: **[ATAJO.md](ATAJO.md)**.
7. Opcional, notificaciones en el iPhone: corre `instalar_tareas.ps1` y sigue **[ALERTAS.md](ALERTAS.md)**.

`config.json`, `data/msi_iniciales.csv`, los estados de cuenta, el Excel y los resultados del agente están
en `.gitignore`: tus datos no se suben al repositorio.

## Agente
Se usa desde el sitio: el servidor corre `claude -p` en tu computadora con tu sesión de Claude Code.
- **🔍 Conciliación › ▶ Conciliar estados nuevos** (o `/conciliar-estado` en Claude Code): deja los PDF en
  `Estados de Cuenta/` o en **iCloud Drive › Gastos › Estados de cuenta**.
- **💡 Recomendaciones › ▶ Actualizar recomendaciones** (o `/recomendaciones`).
- **💬 Preguntar al agente:** usa Sonnet por defecto (variable `GASTOS_MODELO_CHAT` para cambiarlo).

Las instrucciones del agente están en `.claude/skills/`. Si quieres darle contexto propio (p. ej. "el
presupuesto incluye la renta"), agrégalo en `notas_agente` dentro de `config.json`.

## Archivos
| Archivo | Qué hace |
|---|---|
| `app/generar.py` | Calcula periodos, MSI y fijos; genera el Excel y el catálogo para el Atajo |
| `app/servidor.py` | Sitio local y API para editar gastos, fijos y ajustes; lanza el agente |
| `app/web/index.html` | Interfaz del sitio |
| `app/conciliar.py` | Compara un estado de cuenta (JSON) contra lo registrado |
| `app/agente_datos.py` | Datos y lectura de PDF para el agente |
| `app/alertas.py` | Avisos de estados de cuenta pendientes (`alertas.txt`) |
| `app/resumen_diario.py` | Resumen diario (`resumen.txt`) y estado para el Atajo (`estado.json`) |
| `config.ejemplo.json` | Plantilla de `config.json` (presupuesto, tarjetas, categorías, fijos) |
| `abrir_sitio.bat` / `actualizar.bat` | Abrir el sitio / regenerar el reporte estático y el Excel |
| `instalar_tareas.ps1` | Tareas programadas de Windows para las notificaciones |

## Licencia
MIT
