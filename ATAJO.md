# Atajo de iPhone: "Gasto"

El Atajo lee las opciones de la carpeta **iCloud Drive › Gastos** y agrega una línea
al archivo `gastos.csv` de esa misma carpeta. La laptop crea esos archivos la primera vez que corre
`actualizar.bat`.

## Instalar listo
Abre el enlace en el iPhone y toca **Añadir atajo**:
- **Gasto** (captura de gastos): https://www.icloud.com/shortcuts/bd857808bf5e4c759c6faf147e68a4fa
- **Resumen gastos** (para la automatización de las 20:45, ver [ALERTAS.md](ALERTAS.md)):
  https://www.icloud.com/shortcuts/6a8ce641194540cc86b94ecf893f6a5a
- **Alertas gastos** (automatización de las 9:00): duplica "Resumen gastos" y cambia la ruta a `alertas.txt`
  y el título a `Control de Gastos`.

Después de añadirlos, **abre cada atajo y en cada acción "Obtener archivo" vuelve a elegir tu carpeta
iCloud Drive › Gastos**: la del enlace apunta a la carpeta de quien lo compartió. Antes, corre una vez
`abrir_sitio.bat` en la laptop para que existan `catalogo.json` y `gastos.csv`.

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
    (para que además diga cuánto te queda del periodo, ver [ALERTAS.md](ALERTAS.md), sección 3).

---

## Tips
- Para tenerlo a un toque, agrégalo a la pantalla de inicio (**Compartir › Añadir a inicio**), al botón
  de Acción o a "Oye Siri, gasto".
- Un error en una línea no se pierde. La laptop la marca en **Avisos** del reporte, y puedes corregirla
  abriendo `gastos.csv` en la app Archivos.
- No uses `|` en las descripciones; es el separador.
- Las tarjetas y categorías se cambian en la laptop (`config.json`). Al correr `actualizar.bat`, el
  Atajo ya las ve.
