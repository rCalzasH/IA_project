"""Interfaz gráfica (tkinter) del planificador de rutas del Metrorrey."""

import math
import time
import sys
import tkinter as tk
from datetime import datetime, timedelta, timezone
from tkinter import ttk, font as tkfont

from rutas import (NIVELES, DIAS, Salida, hhmm, FueraDeServicio,
                        EstacionCerrada)

# Monterrey está en UTC-6 todo el año (México quitó el horario de verano en 2022)
HORA_MONTERREY = timezone(timedelta(hours=-6))
COLOR_INCIDENCIA = "#D62839"

# ----------------------------------------------------------------- estilo
AZUL = "#1B3A6B"            # azul corporativo de Metrorrey
AZUL_HOVER = "#27508F"
FONDO_PANEL = "#FFFFFF"
FONDO_MAPA = "#F5F2EA"
TEXTO = "#222222"
TEXTO_SUAVE = "#6B6B6B"
GRIS_LINEA = "#D9D4C7"

COLORES = {"L1": "#F2A900", "L2": "#3BA935", "L3": "#E4572E"}
COLORES_SUAVES = {"L1": "#F6DA94", "L2": "#B4DDB0", "L3": "#F3BBA9"}
NOMBRE_LINEA = {"L1": "Línea 1", "L2": "Línea 2", "L3": "Línea 3"}
COLOR_ORIGEN = "#2E9E5B"
COLOR_DESTINO = "#D62839"

KM_POR_GRADO = 111.32
# Tipografías para los desplegables, por orden de preferencia (se usa la primera instalada)
FUENTE_DESPLEGABLES = ["Ubuntu Sans", "Ubuntu", "DejaVu Sans"]

COLORES_ACC = {"si": "#2E9E5B", "parcial": "#E0A100", "no": "#D62839", "sin_datos": "#A0A0A0"}
ESTADO_TRAYECTO = {
    "si": ("♿  Trayecto accesible", "#2E9E5B"),
    "limitado": ("♿  Accesible con limitaciones", "#C98F00"),
    "no": ("♿  Trayecto no accesible", "#D62839"),
}

# Posición de la etiqueta de cada estación respecto a su punto:
# (dx, dy, anchor, ángulo). Por defecto se elige según la orientación de la
# línea; aquí se corrigen las que se solapan con otras.
POS_ETIQUETA = {
    # tramo horizontal de la L1: texto vertical, como en el plano oficial
    "Edison": (0, 10, "e", 90),
    "Central": (0, 10, "e", 90),
    "Del Golfo": (0, -10, "w", 90),
    "Parque Fundidora": (0, 10, "e", 90),
    "Y Griega": (0, 10, "e", 90),
    "Eloy Cavazos": (0, 10, "e", 90),
    "Lerdo de Tejada": (0, 10, "e", 90),
    "Exposición": (0, 10, "e", 90),
    # estaciones de transbordo y extremos
    "Cuauhtémoc": (-14, -13, "se", 0),
    "Félix U. Gómez": (12, -9, "sw", 0),
    "General I. Zaragoza": (0, 16, "n", 0),
    "Padre Mier": (-10, 6, "ne", 0),
    "Santa Lucía": (10, 6, "nw", 0),
    "Hospital Metropolitano": (10, -6, "sw", 0),
    "Talleres": (10, -2, "w", 0),
    "Sendero": (10, 0, "w", 0),
}


def fmt(x, dec=1):
    """Número con coma decimal."""
    return f"{x:.{dec}f}".replace(".", ",")


def elegir_fuente(raiz, preferidas):
    disponibles = set(tkfont.families(raiz))
    return next((f for f in preferidas if f in disponibles), "TkDefaultFont")

def puntos_pildora(x1, y1, x2, y2):
    """Puntos de un rectángulo con extremos semicirculares (se dibuja con smooth=True)."""
    r = (y2 - y1) / 2
    return [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
            x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
            x1, y1 + r, x1, y1]

class BotonRedondo(tk.Canvas):
    """Botón con forma de píldora, dibujado sobre un Canvas."""

    def __init__(self, padre, texto, comando, fuente, k=1.0, bg=AZUL, fg="white",
                 hover=AZUL_HOVER, fondo=FONDO_PANEL, padx=18, pady=9, ancho_min=0):
        px = lambda n: int(round(n * k))
        ancho = max(fuente.measure(texto) + 2 * px(padx), ancho_min)
        alto = fuente.metrics("linespace") + 2 * px(pady)
        super().__init__(padre, width=ancho, height=alto, bg=fondo,
                         highlightthickness=0, cursor="hand2")
        self.ancho, self.alto = ancho, alto
        self.texto, self.fuente, self.comando = texto, fuente, comando
        self.bg, self.fg, self.hover = bg, fg, hover
        self._encima = False
        self._dibujar()
        self.bind("<Enter>", lambda e: self._set_encima(True))
        self.bind("<Leave>", lambda e: self._set_encima(False))
        self.bind("<ButtonRelease-1>", self._soltar)

    def _dibujar(self):
        self.delete("all")
        x1, y1, x2, y2 = 1, 1, self.ancho - 1, self.alto - 1
        r = (y2 - y1) / 2                      # radio = media altura -> extremos semicirculares
        pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2,
               x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r,
               x1, y1 + r, x1, y1]
        color = self.hover if self._encima else self.bg
        self.create_polygon(pts, smooth=True, fill=color, outline=color)
        self.create_text(self.ancho / 2, self.alto / 2, text=self.texto,
                         font=self.fuente, fill=self.fg)

    def _set_encima(self, valor):
        self._encima = valor
        self._dibujar()

    def _soltar(self, ev):
        # solo cuenta como clic si sueltas el ratón todavía encima del botón
        if 0 <= ev.x <= self.ancho and 0 <= ev.y <= self.alto:
            self.comando()

    def colorear(self, bg, hover, fg):
        """Cambia los colores (lo usa el botón de movilidad reducida al activarse)."""
        self.bg, self.hover, self.fg = bg, hover, fg
        self._dibujar()

class ScrollRedondo(tk.Canvas):
    """Barra de desplazamiento fina: carril y control con extremos redondeados."""

    def __init__(self, padre, comando, ancho=14, fondo="white",
                 color="#C9C4B8", color_hover=AZUL):
        super().__init__(padre, width=ancho, bg=fondo, highlightthickness=0)
        self.comando, self.ancho = comando, ancho
        self.color, self.color_hover = color, color_hover
        self.lo, self.hi = 0.0, 1.0       # parte visible de la lista (0 a 1)
        self._encima = False
        self._offset = None               # dónde agarraste el control al arrastrar
        self.bind("<Configure>", lambda e: self._dibujar())
        self.bind("<Enter>", lambda e: self._set_encima(True))
        self.bind("<Leave>", lambda e: self._set_encima(False))
        self.bind("<ButtonPress-1>", self._pulsar)
        self.bind("<B1-Motion>", self._mover)

    def set(self, lo, hi):
        """La llama el Listbox cada vez que se desplaza (yscrollcommand)."""
        self.lo, self.hi = float(lo), float(hi)
        self._dibujar()

    def _medidas(self):
        margen = 3
        util = max(1, self.winfo_height() - 2 * margen)    # alto del carril
        visible = self.hi - self.lo
        largo = max(24, visible * util)                    # largo del control (mínimo 24 px)
        y1 = margen + (self.lo / (1 - visible)) * (util - largo) if visible < 1 else margen
        return margen, util, visible, largo, y1

    def _dibujar(self):
        self.delete("all")
        margen, util, visible, largo, y1 = self._medidas()
        x, g = self.ancho / 2, self.ancho - 6              # g = grosor de la barra
        r = g / 2
        # carril: línea gruesa con puntas redondas = píldora
        self.create_line(x, margen + r, x, margen + util - r, width=g,
                         capstyle="round", fill="#EFEDE6")
        if visible < 1:
            self.create_line(x, y1 + r, x, y1 + largo - r, width=g, capstyle="round",
                             fill=self.color_hover if self._encima else self.color)

    def _set_encima(self, valor):
        self._encima = valor
        self._dibujar()

    def _pulsar(self, ev):
        margen, util, visible, largo, y1 = self._medidas()
        if y1 <= ev.y <= y1 + largo:
            self._offset = ev.y - y1                       # agarras el control
        else:
            self._offset = largo / 2                       # clic en el carril: salta ahí
            self._mover(ev)

    def _mover(self, ev):
        margen, util, visible, largo, y1 = self._medidas()
        if self._offset is None or visible >= 1:
            return
        nuevo = min(max(ev.y - self._offset, margen), margen + util - largo)
        self.comando("moveto", (nuevo - margen) / (util - largo) * (1 - visible))
class ComboRedondo(tk.Canvas):
    """Desplegable con forma de píldora. Imita a ttk.Combobox: get(), set() y el
    evento <<ComboboxSelected>>, para no tener que tocar el resto del código."""
    
    def __init__(self, padre, valores, fuente, k=1.0, placeholder="", fondo=FONDO_PANEL,
                 ancho=0, padx=18, pady=9, filas=8):
        px = lambda n: int(round(n * k))
        alto = fuente.metrics("linespace") + 2 * px(pady)
        ancho = ancho or px(120)
        super().__init__(padre, width=ancho, height=alto, bg=fondo,
                         highlightthickness=0, cursor="hand2")
        self.ancho, self.alto = ancho, alto
        self.valores, self.fuente, self.placeholder = list(valores), fuente, placeholder
        self.padx, self.filas = px(padx), filas
        self.k = k
        self.valor = ""
        self._encima = False
        self._lista = None          # la ventanita con las opciones, si está abierta
        self._id_cierre = None
        self._t_cierre = 0.0
        self._dibujar()
        self.bind("<Configure>", self._redimensionar)
        self.bind("<Enter>", lambda e: self._set_encima(True))
        self.bind("<Leave>", lambda e: self._set_encima(False))
        self.bind("<ButtonRelease-1>", self._abrir)

    # --- API compatible con ttk.Combobox
    def get(self):
        return self.valor

    def set(self, valor):
        self.valor = valor
        self._dibujar()

    # --- dibujo
    def _redimensionar(self, ev):
        self.ancho = ev.width           # el grid lo estira: nos adaptamos al ancho real
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        w, h = self.ancho, self.alto
        color = "#D4D0C6" if self._encima else "#E4E1DA"
        self.create_polygon(puntos_pildora(1, 1, w - 1, h - 1), smooth=True,
                            fill=color, outline=color)
        texto = self.valor or self.placeholder
        self.create_text(self.padx, h / 2, text=texto, anchor="w", font=self.fuente,
                         fill=TEXTO if self.valor else TEXTO_SUAVE)
        self.create_text(w - self.padx, h / 2, text="▾", anchor="e", font=self.fuente, fill=AZUL)

    def _set_encima(self, valor):
        self._encima = valor
        self._dibujar()

    # --- lista de opciones
    def _abrir(self, ev):
        if not (0 <= ev.x <= self.ancho and 0 <= ev.y <= self.alto):
            return
        # si acabamos de cerrarla con este mismo clic, no la reabrimos
        if self._lista is not None or time.monotonic() - self._t_cierre < 0.3:
            return
        top = tk.Toplevel(self)
        top.overrideredirect(True)      # ventana sin barra de título
        marco = tk.Frame(top, bg=AZUL, padx=1, pady=1)   # borde azul de 1 px
        marco.pack(fill="both", expand=True)
        lb = tk.Listbox(marco, font=self.fuente, height=min(len(self.valores), self.filas),
                        activestyle="none", bg="white", fg=TEXTO, borderwidth=0,
                        highlightthickness=0, selectbackground=AZUL,
                        selectforeground="white", exportselection=False)
        for v in self.valores:
            lb.insert("end", v)
        lb.pack(side="left", fill="both", expand=True)
        if len(self.valores) > self.filas:
            sb = ScrollRedondo(marco, lb.yview, ancho=int(round(14 * self.k)))
            lb.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
        if self.valor in self.valores:
            i = self.valores.index(self.valor)
            lb.selection_set(i)
        else:
            # valor que no está en la lista (p. ej. "11:51" tras pulsar Ahora): primera opción posterior
            i = next((j for j, v in enumerate(self.valores) if v >= self.valor), 0)
        lb.yview(max(0, i - 3))     # deja la opción a la vista, con tres de margen por encima
        # resaltar la opción bajo el ratón y elegir al soltar el clic
        lb.bind("<Motion>", lambda e: (lb.selection_clear(0, "end"),
                                       lb.selection_set(lb.nearest(e.y))))
        lb.bind("<ButtonRelease-1>", lambda e: self._elegir(lb.nearest(e.y)))
        top.bind("<Escape>", lambda e: self._cerrar())
        top.update_idletasks()
        x, y = self.winfo_rootx(), self.winfo_rooty() + self.alto + 2
        top.geometry(f"{self.ancho}x{top.winfo_reqheight()}+{x}+{y}")
        self._lista = top
        # un clic en cualquier otro sitio de la ventana principal cierra la lista
        self._id_cierre = self.winfo_toplevel().bind("<ButtonPress-1>",
                                                     lambda e: self._cerrar(), add="+")

    def _elegir(self, indice):
        if 0 <= indice < len(self.valores):
            self.set(self.valores[indice])
            self._cerrar()
            self.event_generate("<<ComboboxSelected>>")

    def _cerrar(self):
        if self._lista is not None:
            self._lista.destroy()
            self._lista = None
            self._t_cierre = time.monotonic()
            if self._id_cierre:
                self.winfo_toplevel().unbind("<ButtonPress-1>", self._id_cierre)
                self._id_cierre = None

class App(tk.Tk):
    def __init__(self, metro):
        super().__init__()
        # Factor de escala de la pantalla: 1 a 96 ppp, 1,25 o 1,5 con el escalado
        # de Windows al 125 % o 150 %. Las letras ya crecen solas (van en puntos),
        # así que todas las medidas en píxeles se multiplican por él con px().
        self.k = max(1.0, self.winfo_fpixels("1i") / 96)
        self.metro = metro
        self.resultado = None
        self.dijkstra = None
        self.hover = None              # nombre de la estación bajo el ratón
        self.pos = {}                  # nombre -> (x, y) en el lienzo
        self.escala = 1.0              # píxeles por km
        self.cerradas = set()          # nombres de estaciones cerradas
        self.cortes = {}               # frozenset(ids) -> "A – B" (tramos cortados)
        self.zoom = 1.0
        self.pan = (0.0, 0.0)
        self._arrastre = None          # estado del arrastre con el ratón

        self.title("Metrorrey · Ruta óptima con A*")
        # tamaño inicial proporcional a la escala, sin pasarse de la pantalla
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{min(self.px(1280), sw - 40)}x{min(self.px(800), sh - 90)}")
        self.minsize(min(self.px(1000), sw - 40), min(self.px(600), sh - 90))
        self.configure(bg=FONDO_PANEL)

        familia = elegir_fuente(self, ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"])
        self.f_titulo = tkfont.Font(family=familia, size=24, weight="bold")
        self.f_sub = tkfont.Font(family=familia, size=12)
        self.f_normal = tkfont.Font(family=familia, size=13)
        self.f_negrita = tkfont.Font(family=familia, size=13, weight="bold")
        self.f_boton = tkfont.Font(family=familia, size=13, weight="bold")
        self.f_grande = tkfont.Font(family=familia, size=32, weight="bold")
        self.f_peq = tkfont.Font(family=familia, size=11)
        self.f_insignia = tkfont.Font(family=familia, size=11, weight="bold")   # NUEVA (panel)
        familia_combo = elegir_fuente(self, FUENTE_DESPLEGABLES)
        self.f_combo = tkfont.Font(family=familia_combo, size=13)               # NUEVA

        #fuentes del mapa
        self.f_mapa = tkfont.Font(family=familia, size=8)
        self.f_mapa_neg = tkfont.Font(family=familia, size=9, weight="bold")
        self.f_badge = tkfont.Font(family=familia, size=9, weight="bold")

        self._estilos()
        self._construir_panel()
        self._construir_mapa()
        self._mostrar_vacio()
        self._ahora()
        self._actualizar_incidencias()

    def px(self, n):
        """Píxeles a 96 ppp -> píxeles en esta pantalla."""
        return int(round(n * self.k))

    # ================================================================ estilos
    def _estilos(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=FONDO_PANEL, foreground=TEXTO, font=self.f_normal)
        s.configure("TLabel", background=FONDO_PANEL)
        s.configure("Suave.TLabel", foreground=TEXTO_SUAVE)
        s.configure("Pequeña.TLabel", foreground=TEXTO_SUAVE, font=self.f_peq)
        s.configure("Seccion.TLabel", foreground=TEXTO_SUAVE, font=self.f_negrita)
        s.configure("Error.TLabel", foreground=COLOR_DESTINO)
        s.configure("TCheckbutton", background=FONDO_PANEL)
        s.configure("TRadiobutton", background=FONDO_PANEL)
        s.configure("TCombobox", padding=self.px(10), arrowsize=self.px(20))
        s.configure("TSpinbox", padding=self.px(8), arrowsize=self.px(18))
        s.map("TCombobox", fieldbackground=[("readonly", "white")],
              selectbackground=[("readonly", "white")],
              selectforeground=[("readonly", TEXTO)])
        s.configure("Primario.TButton", background=AZUL, foreground="white",
                    font=self.f_negrita, padding=(12, 8), borderwidth=0)
        s.map("Primario.TButton", background=[("active", AZUL_HOVER)])
        s.configure("Secundario.TButton", padding=(12, 8))
        s.configure("Icono.TButton", padding=(6, 4), font=self.f_negrita)
        s.configure("Peq.TButton", padding=(8, 3), font=self.f_peq)
        s.configure("TSpinbox", padding=5, arrowsize=12)
        s.configure("Horizontal.TScale", background=FONDO_PANEL, troughcolor="#E4E1DA")

    # ================================================================== panel
    def _construir_panel(self):
        panel = ttk.Frame(self, padding=(self.px(22), self.px(16)), width=self.px(480))
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)
        self.panel = panel

        cab = tk.Frame(panel, bg=FONDO_PANEL)
        cab.pack(fill="x")
        tk.Frame(cab, bg=AZUL, width=self.px(6), height=self.px(46)).pack(side="left", padx=(0, 10))
        textos = tk.Frame(cab, bg=FONDO_PANEL)
        textos.pack(side="left")
        tk.Label(textos, text="Metrorrey", font=self.f_titulo, fg=AZUL,
                 bg=FONDO_PANEL).pack(anchor="w")
        tk.Label(textos, text="Planificador de rutas con A*", font=self.f_sub,
                 fg=TEXTO_SUAVE, bg=FONDO_PANEL).pack(anchor="w")

        ttk.Separator(panel).pack(fill="x", pady=6)

        # --- origen / destino
        nombres = self.metro.nombres()
        sel = ttk.Frame(panel)
        sel.pack(fill="x")
        sel.columnconfigure(0, weight=1)

        ttk.Label(sel, text="ORIGEN", style="Seccion.TLabel").grid(row=0, column=0, sticky="w")
        self.cb_origen = ComboRedondo(sel, nombres, self.f_combo, k=self.k, placeholder="Elegir estación")
        self.cb_origen.grid(row=1, column=0, sticky="ew", pady=(2, 8))

        ttk.Label(sel, text="DESTINO", style="Seccion.TLabel").grid(row=2, column=0, sticky="w")
        self.cb_destino = ComboRedondo(sel, nombres, self.f_combo, k=self.k, placeholder="Elegir estación")
        self.cb_destino.grid(row=3, column=0, sticky="ew", pady=(2, 0))

        BotonRedondo(sel, "⇅", self.intercambiar, self.f_boton, k=self.k,ancho_min=self.px(100)).grid(row=1, column=1, padx=(10, 0), pady=(2, 8))
        BotonRedondo(sel, "Limpiar", self.limpiar, self.f_boton, k=self.k, bg="#E4E1DA", hover="#D4D0C6", fg=TEXTO, 
                    ancho_min=self.px(100)).grid(row=3, column=1, padx=(10, 0), pady=(2, 0))

        for cb in (self.cb_origen, self.cb_destino):
            cb.bind("<<ComboboxSelected>>", lambda e: self._seleccion_cambiada())

        # --- salida (día y hora)
        ttk.Label(panel, text="CUÁNDO (HORA DE MONTERREY)", style="Seccion.TLabel").pack(
            anchor="w", pady=(6, 0))
        fm = ttk.Frame(panel)
        fm.pack(fill="x", pady=(0, 2))
        self.modo_hora = tk.StringVar(value="salida")
        ttk.Radiobutton(fm, text="Salir a las", value="salida", variable=self.modo_hora,
                        command=self._hora_cambiada).pack(side="left")
        ttk.Radiobutton(fm, text="Llegar a las", value="llegada", variable=self.modo_hora,
                        command=self._hora_cambiada).pack(side="left", padx=(16, 0))
        fs = ttk.Frame(panel)
        fs.pack(fill="x")
        self.cb_dia = ComboRedondo(fs, list(DIAS.values()), self.f_combo, k=self.k,
                                   ancho=self.px(190), pady=7)
        self.cb_dia.pack(side="left")
        self.cb_dia.bind("<<ComboboxSelected>>", lambda e: self._hora_cambiada())
        self.sp_hora = ComboRedondo(fs, [hhmm(m) for m in range(0, 24 * 60, 15)], self.f_combo,
                                    k=self.k, ancho=self.px(110), pady=7)
        self.sp_hora.pack(side="left", padx=8)
        self.sp_hora.bind("<<ComboboxSelected>>", lambda e: self._hora_cambiada())
        BotonRedondo(fs, "Ahora", self._ahora, self.f_normal, k=self.k, padx=14, pady=6).pack(side="left")
        self.lbl_periodo = ttk.Label(panel, text="", style="Pequeña.TLabel",
                                     wraplength=self.px(310), justify="left")
        self.lbl_periodo.pack(anchor="w", pady=(2, 0))

        casillas = ttk.Frame(panel)
        casillas.pack(fill="x", pady=(8, 0))
        self.modo_acc = tk.BooleanVar(value=False)
        self.btn_acc = BotonRedondo(casillas, "♿  Movilidad reducida", self._alternar_acc,
                            self.f_boton, k=self.k, bg="#E4E1DA", hover="#D4D0C6",
                            fg=TEXTO, padx=22, pady=8)
        self.btn_acc.pack(anchor="w")

        # --- incidencias
        fi = ttk.Frame(panel)
        fi.pack(fill="x", pady=(6, 0))
        self.btn_inc = ttk.Button(fi, text="Quitar", style="Peq.TButton",
                                  command=self.quitar_incidencias)
        self.lbl_inc = ttk.Label(fi, text="", style="Pequeña.TLabel", wraplength=self.px(260),
                                 justify="left")
        self.lbl_inc.pack(side="left", anchor="w")

        self.lbl_error = ttk.Label(panel, text="", style="Error.TLabel", wraplength=self.px(310))
        self.lbl_error.pack(anchor="w", pady=(2, 0))

        ttk.Separator(panel).pack(fill="x", pady=(2, 4))

        # --- resultados (con barra de desplazamiento si no caben)
        cont = ttk.Frame(panel)
        cont.pack(fill="both", expand=True)
        self.res_canvas = tk.Canvas(cont, bg=FONDO_PANEL, highlightthickness=0)
        self.res_sb = ttk.Scrollbar(cont, orient="vertical", command=self.res_canvas.yview)
        self.res_canvas.configure(yscrollcommand=self.res_sb.set)
        cont.columnconfigure(0, weight=1)
        cont.rowconfigure(0, weight=1)
        self.res_canvas.grid(row=0, column=0, sticky="nsew")
        self.resultados = ttk.Frame(self.res_canvas)
        self._res_win = self.res_canvas.create_window(0, 0, window=self.resultados, anchor="nw")
        self.resultados.bind("<Configure>", lambda e: self._ajustar_scroll())
        self.res_canvas.bind("<Configure>", lambda e: (
            self.res_canvas.itemconfigure(self._res_win, width=e.width), self._ajustar_scroll()))
        self.res_canvas.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._rueda))
        self.res_canvas.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def _ajustar_scroll(self):
        c = self.res_canvas
        c.configure(scrollregion=c.bbox("all"))
        visible = bool(self.res_sb.winfo_manager())
        if self.resultados.winfo_reqheight() > c.winfo_height() > 1:
            if not visible:
                self.res_sb.grid(row=0, column=1, sticky="ns")
        elif visible:
            self.res_sb.grid_remove()
            c.yview_moveto(0)

    def _rueda(self, ev):
        if self.res_sb.winfo_manager():
            self.res_canvas.yview_scroll(int(-ev.delta / 120) or (-1 if ev.delta > 0 else 1), "units")

    def _modo_acc_cambiado(self):
        if self.resultado:
            self.calcular()
        else:
            self.dibujar_mapa()

    def _alternar_acc(self):
        self.modo_acc.set(not self.modo_acc.get())
        activo = self.modo_acc.get()
        self.btn_acc.colorear(AZUL if activo else "#E4E1DA",
                              AZUL_HOVER if activo else "#D4D0C6",
                              "white" if activo else TEXTO)
        self._modo_acc_cambiado()

    # ------------------------------------------------------------ hora
    def _ahora(self):
        ahora = datetime.now(HORA_MONTERREY)
        dia = "laborable" if ahora.weekday() < 5 else "sabado" if ahora.weekday() == 5 else "domingo"
        self.cb_dia.set(DIAS[dia])
        self.sp_hora.set(f"{ahora.hour:02d}:{ahora.minute:02d}")
        self._hora_cambiada()

    def _salida(self):
        """Salida elegida, o None si la hora no es válida."""
        dia = next(k for k, v in DIAS.items() if v == self.cb_dia.get())
        try:
            h, m = (int(x) for x in self.sp_hora.get().strip().split(":"))
            if not (0 <= h < 24 and 0 <= m < 60):
                raise ValueError
        except ValueError:
            return None
        return Salida(dia, h * 60 + m)

    def _hora_cambiada(self):
        sal = self._salida()
        if sal is None:
            self.lbl_periodo.configure(text="Escribe la hora como HH:MM (por ejemplo 08:30).")
            return
        hor = self.metro.horarios
        if self.modo_hora.get() == "llegada":
            texto = "Se calcula a qué hora salir como muy tarde para llegar a tiempo."
        elif not self.metro.en_servicio(sal):
            serv = hor["servicio"]
            texto = f"Fuera del horario de servicio ({serv['apertura']}–{serv['cierre']})."
        else:
            per = self.metro.periodo(sal)
            l1 = fmt(self.metro.intervalo("L1", sal))
            l2 = fmt(self.metro.intervalo("L2", sal))
            texto = (f"{'Hora punta' if per == 'punta' else 'Hora valle'}: L1 cada {l1} min, "
                     f"L2 y L3 cada {l2} min.")
        self.lbl_periodo.configure(text=texto)
        if self.cb_origen.get() and self.cb_destino.get():
            self.calcular()

    # ------------------------------------------------------ incidencias
    def _actualizar_incidencias(self):
        partes = []
        if self.cerradas:
            partes.append("Cerradas: " + ", ".join(sorted(self.cerradas)))
        if self.cortes:
            partes.append("Tramos cortados: " + "; ".join(sorted(self.cortes.values())))
        if partes:
            self.lbl_inc.configure(text="⚠ " + " · ".join(partes), foreground=COLOR_INCIDENCIA)
            self.btn_inc.pack(side="right", anchor="n")
        else:
            self.lbl_inc.configure(text="Sin incidencias · clic derecho en el mapa para "
                                   "añadirlas", foreground=TEXTO_SUAVE)
            self.btn_inc.pack_forget()

    def _incidencias_cambiadas(self):
        self._actualizar_incidencias()
        if self.cb_origen.get() and self.cb_destino.get():
            self.calcular()
        else:
            self.dibujar_mapa()

    def alternar_estacion(self, nombre):
        self.cerradas.symmetric_difference_update({nombre})
        self._incidencias_cambiadas()

    def alternar_tramo(self, clave, texto):
        if clave in self.cortes:
            del self.cortes[clave]
        else:
            self.cortes[clave] = texto
        self._incidencias_cambiadas()

    def quitar_incidencias(self):
        self.cerradas.clear()
        self.cortes.clear()
        self._incidencias_cambiadas()

    # ============================================================ resultados
    def _limpiar_resultados(self):
        for w in self.resultados.winfo_children():
            w.destroy()

    def _mostrar_vacio(self, con_ayuda=True):
        self._limpiar_resultados()
        if not con_ayuda:
            return
        ttk.Label(self.resultados, text="Elige origen y destino en los desplegables "
                  "o haz clic sobre dos estaciones del mapa. Rueda del ratón: zoom; "
                  "arrastrar: mover el mapa.",
                  style="Suave.TLabel", wraplength=self.px(310), justify="left").pack(anchor="w")

    def _mostrar_resultado(self):
        self._limpiar_resultados()
        r, dj = self.resultado, self.dijkstra
        f = self.resultados

        fila = ttk.Frame(f)
        fila.pack(anchor="w", fill="x")
        tk.Label(fila, text=fmt(r.minutos), font=self.f_grande, fg=AZUL,
                 bg=FONDO_PANEL).pack(side="left")
        tk.Label(fila, text=" min", font=self.f_sub, fg=TEXTO_SUAVE,
                 bg=FONDO_PANEL).pack(side="left", anchor="s", pady=(0, 7))
        paradas = len(r.estaciones) - 1
        tk.Label(fila, text=f"{fmt(r.km, 2)} km\n{paradas} paradas  ·  "
                 f"{r.transbordos} transbordo{'s' if r.transbordos != 1 else ''}",
                 font=self.f_peq, fg=TEXTO_SUAVE, bg=FONDO_PANEL,
                 justify="left").pack(side="left", padx=(18, 0), anchor="s", pady=(0, 7))
        if r.salida is not None and r.llegada_pedida is not None:
            tk.Label(f, text=f"Sal como muy tarde a las {hhmm(r.salida.minuto)}",
                     font=self.f_negrita, fg=AZUL, bg=FONDO_PANEL).pack(anchor="w")
            ttk.Label(f, text=f"Llegada {hhmm(r.llegada)} (querías llegar a las "
                      f"{hhmm(r.llegada_pedida)})  ·  hora {r.periodo}", style="Suave.TLabel",
                      wraplength=self.px(300), justify="left").pack(anchor="w")
        elif r.salida is not None:
            ttk.Label(f, text=f"Salida {hhmm(r.salida.minuto)}  ·  llegada {hhmm(r.llegada)}"
                      f"  ·  hora {r.periodo}", style="Suave.TLabel", wraplength=self.px(300),
                      justify="left").pack(anchor="w")
            cierre = int(self.metro.horarios["servicio"]["cierre"].split(":")[0]) * 60
            if r.llegada > cierre:
                ttk.Label(f, text="⚠ Llegarías después del cierre: puede que no haya tren "
                          "para todo el trayecto.", style="Error.TLabel",
                          wraplength=self.px(300)).pack(anchor="w")

        ahorro = 100 * (1 - r.expandidos / dj.expandidos) if dj.expandidos else 0
        ttk.Label(f, text=f"Nodos expandidos: A* {r.expandidos} · Dijkstra {dj.expandidos}"
                  f" (−{fmt(ahorro, 0)} %)", style="Pequeña.TLabel").pack(anchor="w", pady=(2, 6))

        if self.modo_acc.get():
            estado, avisos = self.metro.evaluar_accesibilidad(r)
            texto, color = ESTADO_TRAYECTO[estado]
            tk.Label(f, text=texto, font=self.f_negrita, fg="white", bg=color,
                     padx=8, pady=3).pack(anchor="w", pady=(0, 4))
            for a in avisos:
                tk.Label(f, text="• " + a, font=self.f_peq, fg=TEXTO_SUAVE, bg=FONDO_PANEL,
                         justify="left", anchor="w", wraplength=self.px(280)).pack(anchor="w", fill="x")
            tk.Frame(f, height=8, bg=FONDO_PANEL).pack()

        ttk.Label(f, text="ITINERARIO", style="Seccion.TLabel").pack(anchor="w", pady=(0, 2))
        for t in r.itinerario:
            self._fila_itinerario(f, t)
        self.after_idle(self._ajustar_scroll)

    def _fila_itinerario(self, padre, t):
        fila = tk.Frame(padre, bg=FONDO_PANEL)
        fila.pack(fill="x", pady=1)
        if t.tipo == "viaje":
            tk.Label(fila, text=t.linea, font=self.f_badge, fg="white",
                     bg=COLORES[t.linea], width=3, pady=2).pack(side="left", anchor="n")
            txt = tk.Frame(fila, bg=FONDO_PANEL)
            txt.pack(side="left", padx=8, fill="x")
            tk.Label(txt, text=f"{t.desde}  →  {t.hasta}", font=self.f_negrita,
                     bg=FONDO_PANEL, fg=TEXTO, anchor="w", justify="left",
                     wraplength=self.px(245)).pack(anchor="w")
            tk.Label(txt, text=f"Dir. {t.direccion}  ·  {t.paradas} "
                     f"parada{'s' if t.paradas != 1 else ''}  ·  {fmt(t.minutos)} min",
                     font=self.f_peq, bg=FONDO_PANEL, fg=TEXTO_SUAVE, anchor="w",
                     justify="left", wraplength=self.px(250)).pack(anchor="w")
        elif t.tipo == "espera":
            tk.Label(fila, text="⏱", font=self.f_badge, fg=TEXTO_SUAVE,
                     bg="#EEEEEE", width=3, pady=2).pack(side="left", anchor="n")
            cada = fmt(self.metro.intervalo(t.linea, self.resultado.salida))
            tk.Label(fila, text=f"Espera en {t.desde}  ·  {fmt(t.minutos)} min "
                     f"(la {NOMBRE_LINEA[t.linea]} pasa cada {cada} min)", font=self.f_peq,
                     bg=FONDO_PANEL, fg=TEXTO_SUAVE, anchor="w", justify="left",
                     wraplength=self.px(245)).pack(side="left", padx=8)
        elif t.tipo == "continua":
            tk.Label(fila, text="↓", font=self.f_badge, fg=TEXTO_SUAVE,
                     bg="#EEEEEE", width=3, pady=2).pack(side="left", anchor="n")
            tk.Label(fila, text=f"En {t.desde} el tren sigue como {NOMBRE_LINEA[t.linea]}"
                     "  ·  no hace falta bajar", font=self.f_peq,
                     bg=FONDO_PANEL, fg=TEXTO_SUAVE, anchor="w", justify="left",
                     wraplength=self.px(245)).pack(side="left", padx=8)
        else:
            tk.Label(fila, text="⇄", font=self.f_badge, fg=TEXTO_SUAVE,
                     bg="#EEEEEE", width=3, pady=2).pack(side="left", anchor="n")
            asc = self.metro.acc.get(t.desde, {}).get("ascensores_transbordo", 0)
            extra = ""
            if t.a_pie is not None:
                extra = f" ({fmt(t.a_pie)} a pie + {fmt(t.espera)} de espera"
                extra += f", con {asc} ascensor{'es' if asc > 1 else ''})" if (
                    self.resultado.accesible and asc) else ")"
            elif self.resultado.accesible and asc:
                extra = f" (con {asc} ascensor{'es' if asc > 1 else ''})"
            tk.Label(fila, text=f"Transbordo a la {NOMBRE_LINEA[t.linea]}"
                     f"  ·  {fmt(t.minutos)} min{extra}", font=self.f_peq,
                     bg=FONDO_PANEL, fg=TEXTO_SUAVE, anchor="w", justify="left",
                     wraplength=self.px(245)).pack(side="left", padx=8)

    # ================================================================ acciones
    def _seleccion_cambiada(self):
        self.lbl_error.configure(text="")
        if self.cb_origen.get() and self.cb_destino.get():
            self.calcular()
        else:
            self.resultado = None
            self._mostrar_vacio()
            self.dibujar_mapa()

    def calcular(self):
        o, d = self.cb_origen.get(), self.cb_destino.get()
        self.lbl_error.configure(text="")
        if not o or not d:
            self.lbl_error.configure(text="Elige una estación de origen y otra de destino.")
            return
        if o == d:
            self.resultado = None
            self.lbl_error.configure(text="El origen y el destino son la misma estación.")
            self._mostrar_vacio()
            self.dibujar_mapa()
            return
        pen = 0
        opciones = {"accesible": self.modo_acc.get(), "salida": self._salida(),
                    "cerradas": self.cerradas, "cortes": list(self.cortes)}
        error = None
        llegar = self.modo_hora.get() == "llegada" and opciones["salida"] is not None
        try:
            if llegar:
                hora = opciones.pop("salida")
                self.resultado = self.metro.llegando_a(o, d, hora, pen, **opciones)
                opciones["salida"] = self.resultado.salida if self.resultado else None
            else:
                self.resultado = self.metro.a_estrella(o, d, pen, **opciones)
            if self.resultado is None:
                error = "No hay ninguna ruta posible con las incidencias marcadas."
            else:
                self.dijkstra = self.metro.dijkstra(o, d, pen, **opciones)
        except FueraDeServicio as ex:
            serv = self.metro.horarios["servicio"]
            if llegar:
                error = (f"Para llegar a esa hora habría que salir a las {ex}, antes de que "
                         f"abra el metro ({serv['apertura']}).")
            else:
                error = (f"A esa hora no hay servicio: el metro funciona de "
                         f"{serv['apertura']} a {serv['cierre']}.")
        except EstacionCerrada as ex:
            error = f"La estación {ex} está cerrada: elige otra o quita la incidencia."
        if error:
            self.resultado = None
            self.lbl_error.configure(text=error)
            self._mostrar_vacio(con_ayuda=False)
        else:
            self._mostrar_resultado()
        self.dibujar_mapa()

    def intercambiar(self):
        o, d = self.cb_origen.get(), self.cb_destino.get()
        self.cb_origen.set(d)
        self.cb_destino.set(o)
        self._seleccion_cambiada()

    def limpiar(self):
        self.cb_origen.set("")
        self.cb_destino.set("")
        self.resultado = None
        self.lbl_error.configure(text="")
        self._mostrar_vacio()
        self.dibujar_mapa()

    # ==================================================================== mapa
    def _construir_mapa(self):
        self.canvas = tk.Canvas(self, bg=FONDO_MAPA, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.dibujar_mapa())
        self.canvas.bind("<Motion>", self._raton_movido)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        # clic = elegir estación; arrastrar = mover el mapa
        self.canvas.bind("<ButtonPress-1>", self._pulsar)
        self.canvas.bind("<B1-Motion>", self._arrastrar)
        self.canvas.bind("<ButtonRelease-1>", self._soltar)
        # rueda = zoom (Windows/macOS: MouseWheel; Linux: botones 4 y 5)
        self.canvas.bind("<MouseWheel>", lambda e: self._zoom_en(1.2 if e.delta > 0 else 1 / 1.2, e.x, e.y))
        self.canvas.bind("<Button-4>", lambda e: self._zoom_en(1.2, e.x, e.y))
        self.canvas.bind("<Button-5>", lambda e: self._zoom_en(1 / 1.2, e.x, e.y))
        # clic derecho = menú de incidencias (en macOS el derecho es Button-2)
        botones_derechos = ["<Button-3>"]
        if sys.platform == "darwin":
            botones_derechos += ["<Button-2>", "<Control-Button-1>"]
        for b in botones_derechos:
            self.canvas.bind(b, self._menu_contextual)
        # botones de zoom dibujados en el lienzo
        self.canvas.tag_bind("zoom_mas", "<Button-1>", lambda e: self._zoom_en(1.4))
        self.canvas.tag_bind("zoom_menos", "<Button-1>", lambda e: self._zoom_en(1 / 1.4))
        self.canvas.tag_bind("zoom_reset", "<Button-1>", lambda e: self._zoom_reset())

    def _proyectar(self, w, h):
        """Coordenadas (lat, lon) -> píxeles. Proyección equirectangular:
        x = lon·cos(lat media), y = -lat, escalada para llenar el lienzo
        manteniendo las proporciones."""
        nodos = self.metro.nodos.values()
        lat0 = math.radians(sum(n["coords"][0] for n in nodos) / len(nodos))
        pts = {n["name"]: (n["coords"][1] * math.cos(lat0), -n["coords"][0]) for n in nodos}
        xs = [p[0] for p in pts.values()]
        ys = [p[1] for p in pts.values()]
        m_izq, m_der, m_arr, m_aba = (m * self.k for m in (90, 150, 50, 70))
        s = min((w - m_izq - m_der) / (max(xs) - min(xs)),
                (h - m_arr - m_aba) / (max(ys) - min(ys)))
        # centrar el dibujo en el espacio disponible
        ox = m_izq + ((w - m_izq - m_der) - s * (max(xs) - min(xs))) / 2
        oy = m_arr + ((h - m_arr - m_aba) - s * (max(ys) - min(ys))) / 2
        # zoom y desplazamiento alrededor del centro del lienzo
        cx, cy = w / 2, h / 2
        z, (px, py) = self.zoom, self.pan
        self.escala = s / KM_POR_GRADO * z
        self.pos = {}
        for nombre, (x, y) in pts.items():
            bx, by = ox + (x - min(xs)) * s, oy + (y - min(ys)) * s
            self.pos[nombre] = (cx + (bx - cx) * z + px, cy + (by - cy) * z + py)

    def dibujar_mapa(self):
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        c.delete("all")
        k = self.k
        self._proyectar(w, h)
        nodos = self.metro.nodos
        r = self.resultado
        hay_ruta = r is not None

        # --- líneas
        for a, b, e in self.metro.aristas():
            if e.transbordo:
                continue
            linea = nodos[a]["line"]
            pa, pb = self.pos[nodos[a]["name"]], self.pos[nodos[b]["name"]]
            color = COLORES_SUAVES[linea] if hay_ruta else COLORES[linea]
            c.create_line(*pa, *pb, fill=color, width=7 * k, capstyle="round")

        if hay_ruta:
            for a, b in zip(r.camino, r.camino[1:]):
                if nodos[a]["name"] == nodos[b]["name"]:
                    continue
                pa, pb = self.pos[nodos[a]["name"]], self.pos[nodos[b]["name"]]
                c.create_line(*pa, *pb, fill="white", width=15 * k, capstyle="round")
            for a, b in zip(r.camino, r.camino[1:]):
                if nodos[a]["name"] == nodos[b]["name"]:
                    continue
                pa, pb = self.pos[nodos[a]["name"]], self.pos[nodos[b]["name"]]
                c.create_line(*pa, *pb, fill=COLORES[nodos[a]["line"]], width=10 * k,
                              capstyle="round")

        # --- tramos cortados
        for clave in self.cortes:
            a, b = tuple(clave)
            pa, pb = self.pos[nodos[a]["name"]], self.pos[nodos[b]["name"]]
            c.create_line(*pa, *pb, fill=COLOR_INCIDENCIA, width=4 * k, dash=(6, 4))
            mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
            c.create_oval(mx - 9 * k, my - 9 * k, mx + 9 * k, my + 9 * k, fill="white",
                          outline=COLOR_INCIDENCIA, width=2 * k)
            c.create_text(mx, my, text="✕", fill=COLOR_INCIDENCIA, font=self.f_badge)

        # --- estaciones
        nombres_ruta = set(r.estaciones) if hay_ruta else set()
        for nombre in self.metro.nombres():
            x, y = self.pos[nombre]
            lineas = self.metro.lineas_de(nombre)
            transbordo = len(lineas) > 1
            rad = (8 if transbordo else 5) * k
            if nombre == self.hover:
                rad += 2 * k
            borde = "#333333" if transbordo else (
                COLORES[lineas[0]] if not hay_ruta or nombre in nombres_ruta else "#BBBBBB")
            relleno = "white"
            if self.modo_acc.get():
                relleno = COLORES_ACC[self.metro.nivel(nombre)]
                if not transbordo:
                    rad += k
            if nombre in self.cerradas:
                relleno, borde = "#C8C8C8", COLOR_INCIDENCIA
            c.create_oval(x - rad, y - rad, x + rad, y + rad, fill=relleno,
                          outline=borde, width=(3 if transbordo else 2.5) * k)
            if nombre in self.cerradas:
                a = rad + 3 * k
                c.create_line(x - a, y - a, x + a, y + a, fill=COLOR_INCIDENCIA, width=2.5 * k)
                c.create_line(x - a, y + a, x + a, y - a, fill=COLOR_INCIDENCIA, width=2.5 * k)
            self._etiqueta(nombre, x, y, hay_ruta and nombre not in nombres_ruta,
                           nombre in nombres_ruta or nombre == self.hover)

        # --- origen y destino
        for nombre, color, letra in ((self.cb_origen.get(), COLOR_ORIGEN, "A"),
                                     (self.cb_destino.get(), COLOR_DESTINO, "B")):
            if nombre in self.pos:
                x, y = self.pos[nombre]
                c.create_oval(x - 12 * k, y - 12 * k, x + 12 * k, y + 12 * k, fill=color,
                              outline="white", width=3 * k)
                c.create_text(x, y, text=letra, fill="white", font=self.f_badge)

        self._leyenda(w, h)
        self._escala_y_norte(w, h)
        if self.hover:
            self._tooltip(self.hover)

    def _etiqueta(self, nombre, x, y, atenuada, resaltada):
        dx, dy, anchor, ang = POS_ETIQUETA.get(nombre) or self._pos_por_defecto(nombre)
        dx, dy = dx * self.k, dy * self.k
        if nombre in (self.cb_origen.get(), self.cb_destino.get()):
            # deja sitio al marcador A/B, que es más grande que la estación
            m = 6 * self.k
            dx += m if dx > 0 else -m if dx < 0 else 0
            dy += m if dy > 0 else -m if dy < 0 else 0
        color = "#B5B0A5" if atenuada else TEXTO
        fuente = self.f_mapa_neg if resaltada else self.f_mapa
        self.canvas.create_text(x + dx, y + dy, text=nombre, anchor=anchor,
                                angle=ang, fill=color, font=fuente)

    def _pos_por_defecto(self, nombre):
        """Coloca la etiqueta según la orientación de la línea en esa estación:
        en tramos horizontales, inclinada por encima; en tramos verticales, a un
        lado (izquierda para L1 y L2, derecha para L3)."""
        nid = self.metro.nodos_de(nombre)[0]
        linea = self.metro.nodos[nid]["line"]
        vecinos = [e.destino for e in self.metro.ady[nid] if not e.transbordo]
        x, y = self.pos[nombre]
        dx = sum(abs(self.pos[self.metro.nodos[v]["name"]][0] - x) for v in vecinos)
        dy = sum(abs(self.pos[self.metro.nodos[v]["name"]][1] - y) for v in vecinos)
        if dx > 1.3 * dy:
            return (6, -8, "sw", 45)
        if linea == "L3" or (linea == "L1" and self.metro.nodos[nid]["coords"][0] > 25.725):
            return (10, 0, "w", 0)
        return (-10, 0, "e", 0)

    def _leyenda(self, w, h):
        c, k = self.canvas, self.k
        filas = [("linea", "L1"), ("linea", "L2"), ("linea", "L3"),
                 ("transbordo", "Estación de transbordo"),
                 ("origen", "Origen"), ("destino", "Destino")]
        if self.cerradas or self.cortes:
            filas.append(("incidencia", "Cerrado / cortado"))
        alto = max(22 * k, self.f_mapa.metrics("linespace") + 8 * k)
        textos = [NOMBRE_LINEA.get(t, t) for _, t in filas]
        ancho = 52 * k + max(self.f_mapa.measure(t) for t in textos)
        x0, y0 = 20 * k, h - 20 * k - alto * len(filas) - 16 * k
        c.create_rectangle(x0, y0, x0 + ancho, h - 20 * k, fill="white", outline=GRIS_LINEA)
        y = y0 + 8 * k + alto / 2
        for (tipo, txt), texto in zip(filas, textos):
            xi = x0 + 22 * k
            if tipo == "linea":
                c.create_line(xi - 10 * k, y, xi + 10 * k, y, fill=COLORES[txt], width=7 * k,
                              capstyle="round")
            elif tipo == "transbordo":
                c.create_oval(xi - 7 * k, y - 7 * k, xi + 7 * k, y + 7 * k, fill="white",
                              outline="#333333", width=3 * k)
            elif tipo in ("origen", "destino"):
                col = COLOR_ORIGEN if tipo == "origen" else COLOR_DESTINO
                c.create_oval(xi - 8 * k, y - 8 * k, xi + 8 * k, y + 8 * k, fill=col,
                              outline="white", width=2 * k)
                c.create_text(xi, y, text="A" if tipo == "origen" else "B", fill="white",
                              font=self.f_mapa_neg)
            else:
                c.create_line(xi - 10 * k, y, xi + 10 * k, y, fill=COLOR_INCIDENCIA,
                              width=4 * k, dash=(6, 4))
            c.create_text(xi + 20 * k, y, text=texto, anchor="w", font=self.f_mapa, fill=TEXTO)
            y += alto

        if self.modo_acc.get():
            self._leyenda_accesibilidad()

    def _leyenda_accesibilidad(self):
        """Franja superior con los niveles de accesibilidad."""
        c, k = self.canvas, self.k
        x, y = 34 * k, 30 * k
        ids = [c.create_text(x - 14 * k, y, text="♿", font=self.f_negrita, fill=AZUL, anchor="w")]
        x += 10 * k
        usados = {self.metro.nivel(n) for n in self.metro.nombres()}
        for nivel in [n for n in ("si", "parcial", "no", "sin_datos") if n in usados]:
            ids.append(c.create_oval(x, y - 6 * k, x + 12 * k, y + 6 * k, fill=COLORES_ACC[nivel],
                                     outline="#555555", width=1.5 * k))
            t = c.create_text(x + 18 * k, y, text=NIVELES[nivel], anchor="w",
                              font=self.f_mapa, fill=TEXTO)
            ids.append(t)
            x = c.bbox(t)[2] + 16 * k
        x0, y0, x1, y1 = c.bbox(*ids)
        fondo = c.create_rectangle(x0 - 8 * k, y0 - 6 * k, x1 + 4 * k, y1 + 6 * k, fill="white",
                                   outline=GRIS_LINEA)
        c.tag_lower(fondo, ids[0])

    def _escala_y_norte(self, w, h):
        c, k = self.canvas, self.k
        largo = 2 * self.escala                     # barra de 2 km
        x1, y1 = w - 30 * k, h - 30 * k
        c.create_line(x1 - largo, y1, x1, y1, width=3 * k, fill=TEXTO)
        for xx in (x1 - largo, x1 - largo / 2, x1):
            c.create_line(xx, y1 - 5 * k, xx, y1 + k, width=2 * k, fill=TEXTO)
        c.create_text(x1 - largo / 2, y1 - 6 * k, text="2 km", anchor="s", font=self.f_mapa,
                      fill=TEXTO)
        # flecha del norte
        nx, ny = w - 40 * k, 40 * k
        c.create_polygon(nx, ny - 18 * k, nx - 8 * k, ny + 6 * k, nx, ny, nx + 8 * k, ny + 6 * k,
                         fill=AZUL, outline=AZUL)
        c.create_text(nx, ny + 10 * k, text="N", anchor="n", font=self.f_mapa_neg, fill=AZUL)
        # botones de zoom
        lado = max(28 * k, self.f_negrita.metrics("linespace") + 8 * k)
        y0 = ny + 10 * k + self.f_mapa_neg.metrics("linespace") + 12 * k
        for tag, txt in (("zoom_mas", "+"), ("zoom_menos", "−"), ("zoom_reset", "⤢")):
            c.create_rectangle(nx - lado / 2, y0, nx + lado / 2, y0 + lado, fill="white",
                               outline=GRIS_LINEA, tags=(tag, "boton"))
            c.create_text(nx, y0 + lado / 2, text=txt, font=self.f_negrita, fill=AZUL,
                          tags=(tag, "boton"))
            y0 += lado + 4 * k
        if self.zoom > 1:
            c.create_text(nx, y0 + 4 * k, text=f"×{fmt(self.zoom)}", anchor="n",
                          font=self.f_mapa, fill=TEXTO_SUAVE)

    def _tooltip(self, nombre):
        c = self.canvas
        x, y = self.pos[nombre]
        lineas = ", ".join(NOMBRE_LINEA[l] for l in self.metro.lineas_de(nombre))
        accion = "origen" if (not self.cb_origen.get() or self.cb_destino.get()) else "destino"
        nota = self.metro.nota(nombre).split(". ")[0]
        acc = nota[:1].upper() + nota[1:] if nota else NIVELES[self.metro.nivel(nombre)]
        estado = "\n⚠ Cerrada: el tren pasa sin parar" if nombre in self.cerradas else ""
        texto = (f"{nombre}\n{lineas}{estado}\n♿ {acc}\nClic: elegir como {accion}"
                 "\nClic derecho: cerrar o reabrir")
        k = self.k
        t = c.create_text(x + 18 * k, y + 18 * k, text=texto, anchor="nw", font=self.f_mapa,
                          fill="white", width=260 * k)
        bx = c.bbox(t)
        # que no se salga del lienzo por la derecha ni por abajo
        dx = min(0, c.winfo_width() - 10 * k - bx[2])
        dy = min(0, c.winfo_height() - 10 * k - bx[3])
        if dx or dy:
            c.move(t, dx if dx == 0 else -(bx[2] - bx[0]) - 36 * k, dy)
            bx = c.bbox(t)
        fondo = c.create_rectangle(bx[0] - 8 * k, bx[1] - 6 * k, bx[2] + 8 * k, bx[3] + 6 * k,
                                   fill=AZUL, outline="")
        c.tag_lower(fondo, t)

    # ================================================================== ratón
    def _estacion_en(self, x, y, radio=14):
        mejor, dist = None, radio * self.k
        for nombre, (px, py) in self.pos.items():
            d = math.hypot(px - x, py - y)
            if d <= dist:
                mejor, dist = nombre, d
        return mejor

    def _set_hover(self, nombre):
        if nombre != self.hover:
            self.hover = nombre
            self.canvas.configure(cursor="hand2" if nombre else "")
            self.dibujar_mapa()

    def _raton_movido(self, ev):
        self._set_hover(self._estacion_en(ev.x, ev.y))

    def _tramo_en(self, x, y, umbral=7):
        """Tramo (no transbordo) más cercano al punto: (clave, "A – B") o None."""
        mejor, dist = None, umbral * self.k
        for a, b, e in self.metro.aristas():
            if e.transbordo:
                continue
            na, nb = self.metro.nodos[a]["name"], self.metro.nodos[b]["name"]
            (x1, y1), (x2, y2) = self.pos[na], self.pos[nb]
            dx, dy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy or 1)))
            d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
            if d <= dist:
                mejor, dist = (frozenset((a, b)), f"{na} – {nb}"), d
        return mejor

    def _menu_contextual(self, ev):
        menu = tk.Menu(self, tearoff=0)
        nombre = self._estacion_en(ev.x, ev.y)
        if nombre:
            if nombre in self.cerradas:
                menu.add_command(label=f"Reabrir {nombre}",
                                 command=lambda: self.alternar_estacion(nombre))
            else:
                menu.add_command(label=f"Cerrar {nombre} (el tren pasa sin parar)",
                                 command=lambda: self.alternar_estacion(nombre))
            menu.add_separator()
            menu.add_command(label="Salir desde aquí", command=lambda: self._elegir(nombre, "origen"))
            menu.add_command(label="Ir hasta aquí", command=lambda: self._elegir(nombre, "destino"))
        else:
            tramo = self._tramo_en(ev.x, ev.y)
            if tramo:
                clave, texto = tramo
                verbo = "Restablecer" if clave in self.cortes else "Cortar"
                menu.add_command(label=f"{verbo} el tramo {texto}",
                                 command=lambda: self.alternar_tramo(clave, texto))
        if self.cerradas or self.cortes:
            if menu.index("end") is not None:
                menu.add_separator()
            menu.add_command(label="Quitar todas las incidencias", command=self.quitar_incidencias)
        if menu.index("end") is None:
            return
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            menu.grab_release()

    def _elegir(self, nombre, papel):
        (self.cb_origen if papel == "origen" else self.cb_destino).set(nombre)
        self._seleccion_cambiada()

    # ----------------------------------------------------------- zoom y arrastre
    def _zoom_en(self, factor, mx=None, my=None):
        """Amplía o reduce manteniendo fijo el punto (mx, my) del lienzo."""
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        cx, cy = w / 2, h / 2
        if mx is None:
            mx, my = cx, cy
        nuevo = max(1.0, min(8.0, self.zoom * factor))
        f = nuevo / self.zoom
        if abs(f - 1) < 1e-9:
            return
        px, py = self.pan
        self.pan = (mx - cx - f * (mx - cx - px), my - cy - f * (my - cy - py))
        self.zoom = nuevo
        if nuevo == 1.0:
            self.pan = (0.0, 0.0)
        self.dibujar_mapa()

    def _zoom_reset(self):
        self.zoom, self.pan = 1.0, (0.0, 0.0)
        self.dibujar_mapa()

    def _pulsar(self, ev):
        if "boton" in self.canvas.gettags("current"):
            self._arrastre = None             # lo gestiona el botón de zoom
            return
        self._arrastre = {"x": ev.x, "y": ev.y, "pan": self.pan, "movido": False}

    def _arrastrar(self, ev):
        a = self._arrastre
        if a is None:
            return
        dx, dy = ev.x - a["x"], ev.y - a["y"]
        if not a["movido"] and math.hypot(dx, dy) < 5 * self.k:
            return                            # aún es un clic, no un arrastre
        a["movido"] = True
        self.hover = None
        self.canvas.configure(cursor="fleur")
        self.pan = (a["pan"][0] + dx, a["pan"][1] + dy)
        self.dibujar_mapa()

    def _soltar(self, ev):
        a, self._arrastre = self._arrastre, None
        if a is None:
            return
        if a["movido"]:
            self.canvas.configure(cursor="")
        else:
            self._clic(ev)

    def _clic(self, ev):
        nombre = self._estacion_en(ev.x, ev.y)
        if not nombre:
            return
        # primer clic: origen; segundo: destino; un tercero empieza de nuevo
        if not self.cb_origen.get() or self.cb_destino.get():
            self.cb_origen.set(nombre)
            self.cb_destino.set("")
        else:
            self.cb_destino.set(nombre)
        self._seleccion_cambiada()
