# Notificaciones en el iPhone

La laptop deja tres archivos en **iCloud Drive › Gastos**, y el iPhone los lee:

| Archivo | Qué es | Cuándo se actualiza |
|---|---|---|
| `alertas.txt` | Tarjetas que ya cortaron sin estado de cuenta conciliado (si no hay, el archivo no existe) | Tarea **"Control de Gastos - alertas"**: desde las 8:30, cada 30 min |
| `estado.json` | Cuánto te queda del periodo y días restantes (lo usa el Atajo "Gasto") | La misma tarea, cada 30 min, y cada vez que se abre el sitio |
| `resumen.txt` | Cómo vas + comentario de Sonnet | Tarea **"Control de Gastos - resumen diario"**: 20:30 |

Las tareas corren con la laptop prendida; si estaba apagada, corren en cuanto se prende. El comentario usa
Claude Code con tu plan (Sonnet), sin costo extra; si Claude no responde, el resumen llega sin comentario.
Para quitar una tarea: Programador de tareas → la tarea → Eliminar.

Con la **app instalada** (Windows o Mac, ver [INSTALAR.md](INSTALAR.md)) las tareas se crean solas al instalarla o
abrirla; en Mac usan launchd. En modo proyecto se crean con `instalar_tareas.ps1`.

---

## 1. Automatización de alertas (9:00)
1. **Atajos** → **Automatización** → **＋** → **Hora del día** → **9:00**, **Diariamente**.
2. **Ejecutar inmediatamente** y desactiva **Notificar al ejecutarse** → **Siguiente** → **Nuevo atajo vacío**.
3. Acciones:
   1. **Obtener archivo** · carpeta **Gastos**, ruta `alertas.txt` · desactiva "Mostrar selector de documentos"
      y "Error si no se encuentra".
   2. **Si** `[Archivo]` **tiene algún valor**
      - **Mostrar notificación**: `[Archivo]` · Título: `Control de Gastos`
   3. **Terminar si**.

## 2. Automatización del resumen diario (20:45)
Igual que la anterior, con **Hora del día 20:45** y estas acciones:
1. **Obtener archivo** · carpeta **Gastos**, ruta `resumen.txt` · desactiva "Mostrar selector de documentos"
   y "Error si no se encuentra".
2. **Si** `[Archivo]` **tiene algún valor**
   - **Mostrar notificación**: `[Archivo]` · Título: `¿Cómo voy?`
3. **Terminar si**.

## 3. "Te quedan…" al registrar un gasto (Atajo "Gasto")
Abre el Atajo **Gasto**. Entre **Añadir al archivo de texto** (el de `gastos.csv`) y **Mostrar notificación**, agrega:

1. **Obtener archivo** · carpeta **Gastos**, ruta `estado.json` · desactiva "Mostrar selector de documentos"
   y "Error si no se encuentra".
2. **Obtener diccionario de** `[Archivo]`
3. **Obtener valor del diccionario**: valor de `restante` en `[Diccionario]`
   → **Definir variable** `Restante`
4. **Obtener valor del diccionario**: valor de `dias_restantes` en `[Diccionario]`
   → **Definir variable** `Dias`
5. **Calcular**: `[Monto]` **÷** `[Meses]` → **Definir variable** `CargoMes`
   (de contado, Meses = 1; a meses, solo cuenta la mensualidad)
6. **Calcular**: `[Restante]` **−** `[CargoMes]` → **Definir variable** `Queda`
7. **Calcular**: `[Queda]` **÷** `[Dias]` → **Definir variable** `PorDia`
8. **Formatear número** `[Queda]` con **0** decimales → **Definir variable** `QuedaTxt`
9. **Formatear número** `[PorDia]` con **0** decimales → **Definir variable** `PorDiaTxt`

Cambia el texto de **Mostrar notificación** por:
```
✅ $[Monto] · [Descripcion] · [Tarjeta]
Disponible del periodo: $[QuedaTxt] (≈$[PorDiaTxt]/día)
```
Si el número sale negativo, quiere decir que ya te pasaste del presupuesto por esa cantidad.
Es aproximado: los gastos de los últimos ~30 minutos que aún no procesa la laptop no se restan.

---

## Cómo se quita un aviso de estado de cuenta
- Concilia el estado: deja el PDF en **Estados de Cuenta** (o en **iCloud Drive › Gastos › Estados de cuenta**)
  y en el sitio usa **🔍 Conciliación › ▶ Conciliar estados nuevos**.
- O en el sitio toca **Omitir** junto al aviso (p. ej. si esa tarjeta no tuvo movimientos ese mes).
