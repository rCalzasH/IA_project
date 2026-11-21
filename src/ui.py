#this file is meant to manage the user interface
import random
import tkinter as tk
from tkinter import ttk, messagebox

import networkx as nx

# colour by line prefix of the node id (L1_..., L2_..., L3_...)
COLORS = {"L1": "#e6b800", "L2": "#2e9e44", "L3": "#d62828"}


class App(tk.Tk):
    def __init__(self, metro):
        super().__init__()
        self.title("Route finder in Monterrey")
        self.geometry("900x620")

        self.metro = metro          # MetroGraph instance
        self.G = metro.graph        # the networkx graph inside it
        self.path = []              # last computed route (list of node ids)
        self.names = sorted({d["name"] for _, d in self.G.nodes(data=True)})

        self.build_widgets()
        self.draw_map()

    # ---------- layout ----------
    def build_widgets(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=8)

        ttk.Label(bar, text="Origen:").pack(side="left")
        self.origin = ttk.Combobox(bar, values=self.names, state="readonly", width=22)
        self.origin.pack(side="left", padx=(2, 10))

        ttk.Label(bar, text="Destino:").pack(side="left")
        self.dest = ttk.Combobox(bar, values=self.names, state="readonly", width=22)
        self.dest.pack(side="left", padx=(2, 10))

        ttk.Button(bar, text="Calcular", command=self.calculate).pack(side="left", padx=2)
        ttk.Button(bar, text="Intercambiar", command=self.swap).pack(side="left", padx=2)
        ttk.Button(bar, text="Aleatoria", command=self.random_route).pack(side="left", padx=2)
        ttk.Button(bar, text="Limpiar", command=self.clear).pack(side="left", padx=2)

        self.canvas = tk.Canvas(self, bg="white")
        self.canvas.pack(fill="both", expand=True, padx=8)
        self.canvas.bind("<Configure>", lambda e: self.draw_map())  # redraw on resize

        self.result = tk.StringVar(value="Elige origen y destino.")
        ttk.Label(self, textvariable=self.result, justify="left",
                  wraplength=860).pack(fill="x", padx=8, pady=8)

    # ---------- helpers ----------
    def nodes_for(self, name):
        """All node ids with this name (transfer stations have one per line)."""
        return [n for n, d in self.G.nodes(data=True) if d["name"] == name]

    def to_canvas(self, coords, bounds, w, h, margin=40):
        """Scale JSON coordinates so the whole map fits in the canvas."""
        minx, miny, maxx, maxy = bounds
        sx = (w - 2 * margin) / max(maxx - minx, 1)
        sy = (h - 2 * margin) / max(maxy - miny, 1)
        s = min(sx, sy)
        return margin + (coords[0] - minx) * s, margin + (coords[1] - miny) * s

    # ---------- drawing ----------
    def draw_map(self):
        c = self.canvas
        c.delete("all")
        if self.G.number_of_nodes() == 0:
            return
        w, h = c.winfo_width(), c.winfo_height()

        xs = [d["coords"][0] for _, d in self.G.nodes(data=True)]
        ys = [d["coords"][1] for _, d in self.G.nodes(data=True)]
        bounds = (min(xs), min(ys), max(xs), max(ys))
        pos = {n: self.to_canvas(d["coords"], bounds, w, h)
               for n, d in self.G.nodes(data=True)}

        # edges, coloured by line
        for a, b in self.G.edges():
            if self.G.nodes[a]["name"] == self.G.nodes[b]["name"]:
                continue  # transfer link, same position
            colour = COLORS.get(a.split("_")[0], "gray")
            c.create_line(*pos[a], *pos[b], fill=colour, width=4)

        # highlighted route
        if len(self.path) > 1:
            pts = [coord for n in self.path for coord in pos[n]]
            c.create_line(*pts, fill="#1f4fd8", width=8, capstyle="round")

        # stations and labels
        for n, d in self.G.nodes(data=True):
            x, y = pos[n]
            c.create_oval(x - 6, y - 6, x + 6, y + 6, fill="white", outline="black", width=2)
            c.create_text(x, y - 14, text=d["name"], font=("Arial", 8))

    # ---------- button actions ----------
    def calculate(self):
        o, d = self.origin.get(), self.dest.get()
        if not o or not d:
            messagebox.showwarning("Falta dato", "Elige origen y destino.")
            return
        if o == d:
            self.path = []
            self.draw_map()
            self.result.set("Origen y destino son la misma estación.")
            return

        # transfer stations have several nodes: try every combination, keep the cheapest
        best = None
        for s in self.nodes_for(o):
            for g in self.nodes_for(d):
                path = self.metro.calculate_a_star(s, g)
                if path:
                    cost = nx.path_weight(self.G, path, weight="weight")
                    if best is None or cost < best[1]:
                        best = (path, cost)

        if best is None:
            self.path = []
            self.draw_map()
            self.result.set("No hay ruta entre esas estaciones.")
            return

        self.path, cost = best
        self.draw_map()

        names = [self.G.nodes[n]["name"] for n in self.path]
        transfers = sum(1 for a, b in zip(names, names[1:]) if a == b)
        shown = [n for i, n in enumerate(names) if i == 0 or n != names[i - 1]]
        self.result.set(f"Tiempo: {cost} min | Transbordos: {transfers} | "
                        f"Estaciones: {len(shown)}\n" + " → ".join(shown))

    def swap(self):
        o, d = self.origin.get(), self.dest.get()
        self.origin.set(d)
        self.dest.set(o)
#fack my life i hate this shit 
    def random_route(self):
        if len(self.names) < 2:
            return
        o, d = random.sample(self.names, 2)
        self.origin.set(o)
        self.dest.set(d)
        self.calculate()

    def clear(self):
        self.origin.set("")
        self.dest.set("")
        self.path = []
        self.draw_map()
        self.result.set("Elige origen y destino.")