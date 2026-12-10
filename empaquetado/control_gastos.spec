# Receta de PyInstaller para la app instalable (Windows y Mac).
#   pyinstaller --noconfirm empaquetado/control_gastos.spec
# Windows → dist/Control de Gastos/ (Control de Gastos.exe + gastos-cli.exe)
# Mac     → dist/Control de Gastos.app
import sys
from pathlib import Path

RAIZ = Path(SPECPATH).parent
sys.path.insert(0, str(RAIZ / "app"))
from version import VERSION  # noqa: E402

NOMBRE = "Control de Gastos"
ICONOS = RAIZ / "empaquetado" / "build"
ES_MAC = sys.platform == "darwin"
ES_WIN = sys.platform == "win32"

datas = [
    (str(RAIZ / "app" / "web" / "index.html"), "app/web"),
    (str(RAIZ / "app" / "plantilla.html"), "app"),
    (str(RAIZ / "config.ejemplo.json"), "."),
]
for skill in (RAIZ / ".claude" / "skills").iterdir():
    datas.append((str(skill / "SKILL.md"), f".claude/skills/{skill.name}"))

modulos = ["servidor", "generar", "alertas", "resumen_diario", "agente_datos", "conciliar", "tareas",
           "claude_local", "rutas", "version", "openpyxl", "pdfplumber"]

a = Analysis(
    [str(RAIZ / "app" / "principal.py")],
    pathex=[str(RAIZ / "app")],
    datas=datas,
    hiddenimports=modulos,
    excludes=["tkinter", "matplotlib", "numpy", "PIL.ImageTk"],
    noarchive=False,
)
pyz = PYZ(a.pure)

icono_win = str(ICONOS / "icono.ico") if (ICONOS / "icono.ico").exists() else None
icono_mac = str(ICONOS / "icono.icns") if (ICONOS / "icono.icns").exists() else None

app = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name=NOMBRE,
    console=False,              # sin ventana negra
    icon=icono_win if ES_WIN else icono_mac,
    argv_emulation=False,
)
ejecutables = [app]

if ES_WIN:
    # Segundo .exe, de consola, para que el agente (Claude) pueda leer lo que imprime
    cli = EXE(pyz, a.scripts, [], exclude_binaries=True, name="gastos-cli", console=True, icon=icono_win)
    ejecutables.append(cli)

coleccion = COLLECT(*ejecutables, a.binaries, a.datas, name=NOMBRE)

if ES_MAC:
    BUNDLE(
        coleccion,
        name=f"{NOMBRE}.app",
        icon=icono_mac,
        bundle_identifier="com.controlgastos.app",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": NOMBRE,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "LSUIElement": True,   # sin ícono en el Dock: la app vive en el navegador
            "NSHumanReadableCopyright": "Licencia MIT",
            "NSDocumentsFolderUsageDescription": "Control de Gastos guarda tus datos en Documentos › Control de Gastos.",
        },
    )
