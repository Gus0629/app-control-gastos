# Control de Gastos

Control de gastos personal: los gastos se capturan en segundos desde un **Atajo de iPhone**, viajan por
**iCloud Drive** y una computadora (Windows o Mac) los convierte en un **sitio local** con presupuesto, tarjetas,
meses sin intereses y un **agente** (Claude Code) que concilia estados de cuenta y da recomendaciones.

Todo corre en tu computadora: no hay servidor en la nube, base de datos ni API de pago.

**¿Ya la tienes instalada? Lee la [Guía de uso](GUIA.md)**: cómo abrirla, qué hace cada pestaña y tu rutina
(capturar, conciliar estados de cuenta y registrar pagos).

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

## Instalar la app (sin programar)
Hay instaladores para **Windows** y **Mac** en [Releases](https://github.com/Gus0629/app-control-gastos/releases/latest):
no hace falta Python ni editar archivos. La guía paso a paso, pensada para cualquier persona, está en
**[INSTALAR.md](INSTALAR.md)**. La primera vez un asistente pide presupuesto, día de pago y tarjetas; todo lo demás
se edita en el sitio (⚙️ Ajustes). Los datos quedan en **Documentos › Control de Gastos**.

Requisitos: iPhone con **Atajos**, iCloud Drive activado (en Windows, **iCloud para Windows**) y, opcional para el
agente, **[Claude Code](https://claude.com/claude-code)** con sesión iniciada. Sin Claude, la conciliación, las
recomendaciones y el chat aparecen como "Disponible con Claude".

## Modo proyecto (desarrollo)
Requisitos: **Python 3.10+** en Windows o Mac, más lo anterior.
1. Clona o descarga este repositorio.
2. Instala las dependencias:
   ```
   pip install -r requirements.txt
   ```
3. Doble clic en **`abrir_sitio.bat`** (en Mac: `python3 app/servidor.py`). La primera vez el sitio abre un
   asistente (presupuesto, día de pago y tarjetas), crea `config.json` y la carpeta **iCloud Drive › Gastos** con lo
   que necesita el Atajo.
4. Lo demás se edita en el sitio: tarjetas, categorías, periodo y notas del agente en **⚙️ Ajustes**; gastos fijos en
   **🔁 Gastos fijos**. También puedes editar `config.json` a mano.
5. Opcional: compras a meses que ya traías: **📅 Meses sin intereses › ＋ Compra a meses anterior** (se guardan en
   `data/msi_iniciales.csv`, con el formato de `data/msi_iniciales.ejemplo.csv`).
6. Arma el Atajo en el iPhone: **[ATAJO.md](ATAJO.md)**.
7. Opcional, notificaciones en el iPhone: corre `instalar_tareas.ps1` y sigue **[ATAJO.md › Notificaciones](ATAJO.md#notificaciones-en-el-iphone)**.

`config.json`, `data/msi_iniciales.csv`, los estados de cuenta, el Excel y los resultados del agente están
en `.gitignore`: tus datos no se suben al repositorio.

## Publicar una versión
1. Sube el número en `app/version.py`.
2. Crea y sube la etiqueta: `git tag v1.0.1 && git push origin v1.0.1`.
3. GitHub Actions (`.github/workflows/compilar.yml`) construye el instalador de Windows (PyInstaller + Inno Setup)
   y las apps de Mac (Apple Silicon e Intel, `.dmg`) y los publica en Releases. También se puede correr a mano
   desde **Actions › Compilar app** para probar sin publicar.

Las apps no están firmadas: Windows (SmartScreen) y Mac (Gatekeeper) piden confirmar la primera vez; ver INSTALAR.md.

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
| `app/rutas.py` | Dónde viven el código y los datos (proyecto o app instalada; Windows o Mac) |
| `app/principal.py` | Punto de entrada de la app instalada (abrir, tareas, comandos del agente) |
| `app/tareas.py` | Tareas programadas de la app instalada (Programador de tareas / launchd) |
| `app/claude_local.py` | Detecta Claude Code y prepara el agente en la app instalada |
| `empaquetado/` | Receta de PyInstaller, instalador de Windows (Inno Setup) e ícono |
| `abrir_sitio.bat` / `actualizar.bat` | Abrir el sitio / regenerar el Excel del reporte |
| `instalar_tareas.ps1` | Tareas programadas de Windows para las notificaciones (modo proyecto) |

## Licencia
MIT
