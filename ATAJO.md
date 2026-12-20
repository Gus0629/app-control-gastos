# iPhone: Atajos y notificaciones

La primera parte explica el Atajo **"Gasto"** para capturar gastos; la segunda, las [notificaciones](#notificaciones-en-el-iphone)
(alertas de estados de cuenta, resumen diario y "te quedan…").

El Atajo lee las opciones de la carpeta **iCloud Drive › Gastos** y agrega una línea
al archivo `gastos.csv` de esa misma carpeta. La laptop crea esos archivos la primera vez que corre
`actualizar.bat`.

## Instalar listo
Abre el enlace en el iPhone y toca **Añadir atajo**:
- **Gasto** (captura de gastos): https://www.icloud.com/shortcuts/bd857808bf5e4c759c6faf147e68a4fa
- **Resumen gastos** (para la automatización de las 20:45, ver [más abajo](#notificaciones-en-el-iphone)):
  https://www.icloud.com/shortcuts/6a8ce641194540cc86b94ecf893f6a5a
- **Alertas gastos** (para la automatización de las 9:00):
  https://www.icloud.com/shortcuts/b6a1532e672b45bf892958070561bb1e

Después de añadirlos, **abre cada atajo y en cada acción "Obtener archivo" vuelve a elegir tu carpeta
iCloud Drive › Gastos**: la del enlace apunta a la carpeta de quien lo compartió. Antes, abre una vez la app
(o `abrir_sitio.bat` en modo proyecto) para que existan `catalogo.json` y `gastos.csv`.

Si prefieres armarlo a mano, sigue los pasos de abajo.

En el texto, `[Variable]` significa que insertas una variable: tocas el campo y la eliges de la barra
de variables. No se escribe a mano.

---

## Armado paso a paso

Abre **Atajos** → **＋** → nómbralo **Gasto**. Agrega estas acciones en orden (búscalas por nombre):

### 1. Leer el catálogo
1. **Obtener archivo**
   - Toca la carpeta y elige **iCloud Drive › Gastos**
   - Ruta: `catalogo.json`
   - Desactiva "Mostrar selector de documentos".
2. **Obtener diccionario de** `[Archivo]`
3. **Definir variable** → nombre `Catalogo`, valor `[Diccionario]`

### 2. Tarjeta
4. **Obtener valor del diccionario**: valor de `tarjetas` en `[Catalogo]`
5. **Elegir de la lista**: `[Valor del diccionario]` · Pregunta: `¿Con qué tarjeta?`
6. **Definir variable** → `Tarjeta` = `[Elemento elegido]`

### 3. Monto
7. **Solicitar entrada** · Tipo: **Número** · Pregunta: `¿Cuánto?` · Activa "Permitir decimales".
8. **Definir variable** → `Monto` = `[Entrada proporcionada]`

### 4. Categoría
9. **Obtener valor del diccionario**: valor de `lista_categorias` en `[Catalogo]`
10. **Elegir de la lista** · Pregunta: `¿Categoría?`
11. **Definir variable** → `Categoria` = `[Elemento elegido]`
12. **Obtener valor del diccionario**: valor de `categorias` en `[Catalogo]`
13. **Obtener valor del diccionario**: valor de `[Categoria]` en `[Valor del diccionario]` (el del paso 12)
14. **Definir variable** → `CatID` = `[Valor del diccionario]`

### 5. Descripción (sugiere las que ya usaste en esa categoría)
15. **Obtener archivo**
    - Carpeta **Gastos**, ruta `desc/[CatID].txt`
    - Desactiva "Mostrar selector de documentos" y "Error si no se encuentra".
16. **Texto**: inserta `[Archivo]` (el del paso 15) y, en la línea de abajo, escribe `➕ Nueva`
    (así "Nueva" queda al final de la lista).
17. **Dividir texto** `[Texto]` por **Saltos de línea**
18. **Elegir de la lista** · Pregunta: `¿Qué fue?`
19. **Si** `[Elemento elegido]` **es** `➕ Nueva`
    - **Solicitar entrada** · Tipo: Texto · Pregunta: `Descripción`
    - **Definir variable** → `Descripcion` = `[Entrada proporcionada]`
    - **Añadir al archivo de texto**: agrega `[Descripcion]` a la carpeta **Gastos**,
      ruta `desc/[CatID].txt` · Activa "Crear nueva línea".
    - **De lo contrario**
    - **Definir variable** → `Descripcion` = `[Elemento elegido]`
    - **Terminar si**

### 6. Meses
20. **Texto** con una opción por línea:
    ```
    1
    3
    6
    9
    12
    15
    18
    24
    ```
21. **Dividir texto** por saltos de línea → **Elegir de la lista** · Pregunta: `¿A meses? (1 = contado)`
22. **Definir variable** → `Meses` = `[Elemento elegido]`

### 7. Guardar
23. **Fecha actual** → **Formatear fecha**: Formato **Personalizado** `yyyy-MM-dd HH:mm`
24. **Texto** (todo en una línea, separado con barras verticales `|`):
    ```
    [Fecha formateada]|[Tarjeta]|[Categoria]|[Descripcion]|[Monto]|[Meses]
    ```
25. **Añadir al archivo de texto**: agrega `[Texto]` a la carpeta **Gastos**,
    ruta `gastos.csv` · Activa "Crear nueva línea".
26. **Mostrar notificación**: `✅ $[Monto] · [Descripcion] · [Tarjeta]`
    (para que además diga cuánto te queda del periodo, ver ["Te quedan…" al registrar un gasto](#3-te-quedan-al-registrar-un-gasto-atajo-gasto)).

---

## Tips
- Para tenerlo a un toque, agrégalo a la pantalla de inicio (**Compartir › Añadir a inicio**), al botón
  de Acción o a "Oye Siri, gasto".
- Un error en una línea no se pierde. La laptop la marca en **Avisos** del sitio, y puedes corregirla
  abriendo `gastos.csv` en la app Archivos.
- No uses `|` en las descripciones; es el separador.
- Las tarjetas y categorías se cambian en la laptop (`config.json`). Al correr `actualizar.bat`, el
  Atajo ya las ve.

---

## Notificaciones en el iPhone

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

### 1. Automatización de alertas (9:00)
1. **Atajos** → **Automatización** → **＋** → **Hora del día** → **9:00**, **Diariamente**.
2. **Ejecutar inmediatamente** y desactiva **Notificar al ejecutarse** → **Siguiente** → **Nuevo atajo vacío**.
3. Acciones:
   1. **Obtener archivo** · carpeta **Gastos**, ruta `alertas.txt` · desactiva "Mostrar selector de documentos"
      y "Error si no se encuentra".
   2. **Si** `[Archivo]` **tiene algún valor**
      - **Mostrar notificación**: `[Archivo]` · Título: `Control de Gastos`
   3. **Terminar si**.

### 2. Automatización del resumen diario (20:45)
Igual que la anterior, con **Hora del día 20:45** y estas acciones:
1. **Obtener archivo** · carpeta **Gastos**, ruta `resumen.txt` · desactiva "Mostrar selector de documentos"
   y "Error si no se encuentra".
2. **Si** `[Archivo]` **tiene algún valor**
   - **Mostrar notificación**: `[Archivo]` · Título: `¿Cómo voy?`
3. **Terminar si**.

### 3. "Te quedan…" al registrar un gasto (Atajo "Gasto")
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

### Cómo se quita un aviso de estado de cuenta
- Concilia el estado: deja el PDF en **Estados de Cuenta** (o en **iCloud Drive › Gastos › Estados de cuenta**)
  y en el sitio usa **🔍 Conciliación › ▶ Conciliar estados nuevos**.
- O en el sitio toca **Omitir** junto al aviso (p. ej. si esa tarjeta no tuvo movimientos ese mes).
