import sys
from pathlib import Path
from rutas import Metro
from ui import App


def main():
    #evitar que la ventana se vea borrosa en pantallas con escalado.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
           pass
    elif sys.platform.startswith("linux"):
        try:
            app.attributes("-zoomed", True)   # maximizada, como "zoomed" en Windows
        except Exception:
            pass

    json_path = Path(__file__).resolve().parent.parent / "stations.json"
    metro = Metro(json_path)
    app = App(metro)
    if sys.platform == "win32":
        app.state("zoomed")
    app.mainloop()


if __name__ == "__main__":
    main()