# Instalar Control de Gastos

Guía para instalar la app en una computadora con **Windows** o **Mac**. No necesitas saber programar.
Toma unos 15 minutos.

**Qué necesitas:**
- Un **iPhone** con la app **Atajos** (ya viene instalada).
- Una computadora con **Windows 10 u 11** o una **Mac**.
- Tu **Apple ID** (el mismo del iPhone).

---

## 1. Activa iCloud Drive

El iPhone le pasa tus gastos a la computadora a través de iCloud Drive.

**En el iPhone:** Ajustes › tu nombre › iCloud › **iCloud Drive** › activado.

**En Windows:**
1. Abre **Microsoft Store**, busca **iCloud** e instálalo.
2. Ábrelo e inicia sesión con tu Apple ID.
3. Marca **iCloud Drive** y dale **Aplicar**.

**En Mac:** Ajustes del Sistema › tu nombre › **iCloud** › **iCloud Drive** › activado (con el mismo Apple ID del iPhone).

## 2. Descarga la app

Entra a **[la página de descargas](https://github.com/Gus0629/app-control-gastos/releases/latest)** y, en la sección
**Assets**, descarga el archivo que te toca:

| Tu computadora | Archivo |
|---|---|
| Windows | `ControlGastos-Windows-….exe` |
| Mac con chip Apple (M1, M2, M3…) | `ControlGastos-Mac-AppleSilicon-….dmg` |
| Mac con procesador Intel | `ControlGastos-Mac-Intel-….dmg` |

¿No sabes cuál Mac tienes? Menú  › **Acerca de esta Mac**: si dice **Chip Apple M…** es la de chip Apple; si dice **Procesador Intel**, la de Intel.

## 3. Instálala

### En Windows
1. Abre el archivo que descargaste.
2. Windows puede mostrar **"Windows protegió tu PC"**. Es normal: la app no está firmada (eso cuesta dinero),
   pero es segura. Da clic en **Más información** y luego en **Ejecutar de todos modos**.
3. Da clic en **Siguiente** e **Instalar**. Al terminar, la app se abre sola.

La próxima vez ábrela desde el ícono **Control de Gastos** del escritorio o del menú Inicio.

### En Mac
1. Abre el archivo `.dmg` que descargaste.
2. Arrastra **Control de Gastos** a la carpeta **Aplicaciones**.
3. Abre **Aplicaciones** y da doble clic en **Control de Gastos**.
4. La Mac va a decir que **no puede verificar la app**. Es normal: la app no está firmada (eso cuesta dinero),
   pero es segura. Da clic en **Listo**.
5. Ve a **Ajustes del Sistema › Privacidad y seguridad**, baja hasta el final y da clic en
   **Abrir de todos modos** junto a "Control de Gastos". Confirma con tu contraseña.
6. Si pregunta si la app puede acceder a **Documentos** o a **iCloud Drive**, da clic en **Permitir**.

Esto solo se hace la primera vez. Después ábrela desde Aplicaciones o Launchpad como cualquier app.

## 4. Configúrala (2 minutos)

La app se abre en tu navegador y te pregunta tres cosas:
1. **Tu presupuesto:** cuánto quieres gastar entre un pago y el siguiente.
2. **Qué día te pagan.**
3. **Tus tarjetas:** nombre y, en las de crédito, el **día de corte** (viene en tu estado de cuenta).

Todo se puede cambiar después en **⚙️ Ajustes**. Ahí también puedes agregar categorías, gastos fijos
(renta, servicios) y compras a meses que ya traías.

## 5. Instala el Atajo en el iPhone

1. En el iPhone abre este enlace y toca **Añadir atajo**:
   [Atajo "Gasto"](https://www.icloud.com/shortcuts/bd857808bf5e4c759c6faf147e68a4fa).
2. En la app **Atajos**, mantén presionado el atajo **Gasto** › **Editar**. En cada acción **Obtener archivo**
   toca la carpeta y vuelve a elegir **iCloud Drive › Gastos**.
3. Mantén presionado el atajo › **Compartir** › **Añadir a pantalla de inicio**, para tenerlo a un toque.

Para registrar un gasto, toca el atajo: te pregunta tarjeta, monto, categoría y descripción, y te dice cuánto te queda.

**Opcional:** si quieres que el iPhone te avise cómo vas cada noche, sigue [ATAJO.md › Notificaciones](ATAJO.md#notificaciones-en-el-iphone).

---

## Uso diario
- **Abrir:** da doble clic en **Control de Gastos**. Se abre tu navegador con tu resumen.
- **Cerrar:** cierra la pestaña. La app se apaga sola a los pocos minutos (o usa **⚙️ Ajustes › Cerrar la app ahora**).
- **Tus datos** se guardan en **Documentos › Control de Gastos** y tus gastos del iPhone en **iCloud Drive › Gastos**.

Para aprender a usar cada pestaña (tarjetas, pagos, meses sin intereses, conciliación…), lee la
**[Guía de uso](GUIA.md)**.

## Funciones con Claude (opcional)
La conciliación de estados de cuenta, las recomendaciones y las preguntas sobre tus gastos usan **Claude**, un
asistente de inteligencia artificial. Necesitas un plan de pago de Claude y **[Claude Code](https://claude.com/claude-code)**
instalado con tu sesión iniciada. Sin Claude, esas pestañas dicen "Disponible con Claude" y todo lo demás funciona igual.

## Actualizar
Descarga la versión nueva de la [página de descargas](https://github.com/Gus0629/app-control-gastos/releases/latest)
e instálala encima (en Mac, reemplaza la app en Aplicaciones). Tus datos se conservan.

## Si algo no funciona
- **No llegan los gastos del iPhone:** revisa que iCloud Drive esté activado en el iPhone y en la computadora,
  con el mismo Apple ID, y que el Atajo apunte a **iCloud Drive › Gastos**. En Windows, abre iCloud y revisa que esté sincronizando.
- **El navegador dice que la página no carga:** abre la app otra vez.
- **En Mac aparece un aviso de mover la app a Aplicaciones:** ciérrala, arrástrala a Aplicaciones y ábrela desde ahí.

## Desinstalar
- **Windows:** Configuración › Aplicaciones › Control de Gastos › Desinstalar.
- **Mac:** arrastra Control de Gastos de Aplicaciones a la Papelera.

Tus datos se quedan en Documentos › Control de Gastos por si la vuelves a instalar.
