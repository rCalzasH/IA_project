import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from algorihims import MetroGraph, VELOCIDAD_MEDIA_KMH, RADIO_TIERRA_KM

def haversine_km(lat1, lon1, lat2, lon2):
    """Distancia en línea recta (sobre la esfera terrestre) entre dos puntos, en km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))

def km_a_minutos(km):
    return km / VELOCIDAD_MEDIA_KMH * 60

@dataclass
class Arista:
    destino: str
    minutos: float
    km: float
    transbordo: bool          #une los dos nodos de una estación de transbordo
    sin_bajar: bool = False   #el tren sigue de una línea a otra
    a_pie: float = None       #solo transbordos: minutos andando (sin la espera)

    @property
    def cambio_de_tren(self):
        return self.transbordo and not self.sin_bajar

@dataclass
class Tramo:
    tipo: str                 #"espera", "viaje", "transbordo" o "continua" (mismo tren, otra línea)
    linea: str                #"L1", "L2", "L3" (en transbordo: línea de destino)
    desde: str                #nombre de la estación
    hasta: str
    paradas: int = 0
    minutos: float = 0.0
    km: float = 0.0
    direccion: str = ""       #estación terminal hacia la que va el tren
    a_pie: float = None       #transbordos con hora: minutos andando
    espera: float = None      #transbordos con hora: minutos esperando el tren

@dataclass
class Resultado:
    camino: list              #ids de nodo, en orden
    minutos: float            #coste real del trayecto (sin penalizaciones)
    coste: float              #coste con penalizaciones, el que minimiza A*
    km: float
    transbordos: int
    expandidos: int           #nodos sacados de la lista abierta (todas las búsquedas)
    accesible: bool = False   #calculada en modo movilidad reducida
    orden_expansion: list = field(default_factory=list)
    itinerario: list = field(default_factory=list)
    estaciones: list = field(default_factory=list)   #nombres, sin repetir transbordos
    salida: "Salida" = None   #hora de salida, si se indicó
    llegada_pedida: int = None  #modo "llegar a las": minuto del día pedido
    periodo: str = ""         #"punta" o "valle"
    espera_inicial: float = 0.0

    @property
    def llegada(self):
        return None if self.salida is None else self.salida.minuto + self.minutos

DIAS = {"laborable": "Lunes a viernes", "sabado": "Sábado", "domingo": "Domingo o festivo"}

@dataclass
class Salida:
    dia: str      #"laborable", "sabado" o "domingo"
    minuto: int   #minutos desde las 00:00

    @classmethod
    def de_texto(cls, dia, hhmm):
        h, m = hhmm.split(":")
        return cls(dia, int(h) * 60 + int(m))

def hhmm(minuto):
    minuto = int(round(minuto)) % (24 * 60)
    return f"{minuto // 60:02d}:{minuto % 60:02d}"

def _min(texto):
    h, m = texto.split(":")
    return int(h) * 60 + int(m)

class FueraDeServicio(ValueError):
    pass

class EstacionCerrada(ValueError):
    pass

NIVELES = {"si": "Con ascensor", "parcial": "Ascensor con limitaciones", "no": "Sin ascensor", "sin_datos": "Sin datos de accesibilidad",}

class Metro:
    def __init__(self, json_path, accesibilidad_path=None, horarios_path=None):
        json_path = Path(json_path)
        self.grafo = MetroGraph(json_path)   #el grafo de networkx y su A*
        #vistas cómodas del mismo grafo para la interfaz y el itinerario
        self.nodos = {}         #id -> {"name", "line", "coords"}
        self.ady = {}           #id -> [Arista]
        self.orden_linea = {}   #"L1" -> [ids en orden a lo largo de la línea]
        self._cargar()

        #accesibilidad (opcional): por defecto, accessibility.json junto a stations.json
        self.acc = {}
        self.fuentes_acc = {}
        self.min_por_ascensor = 2.0
        self.sin_datos_ok = False
        ruta_acc = Path(accesibilidad_path) if accesibilidad_path else json_path.with_name("accessibility.json")
        if ruta_acc.exists():
            self._cargar_accesibilidad(ruta_acc)

        #horarios (opcional): por defecto, schedules.json junto a stations.json
        self.horarios = None
        ruta_hor = Path(horarios_path) if horarios_path else json_path.with_name("schedules.json")
        if ruta_hor.exists():
            with open(ruta_hor, encoding="utf-8") as f:
                self.horarios = json.load(f)

    def _cargar(self):
        G = self.grafo.graph
        for nid, info in G.nodes(data=True):
            self.nodos[nid] = {"name": info["name"], "line": info["line"], "coords": info["coords"]}
            self.ady[nid] = []
            #networkx conserva el orden del JSON, que va en orden de recorrido
            self.orden_linea.setdefault(info["line"], []).append(nid)
        for a, b, d in G.edges(data=True):
            transbordo = self.nodos[a]["name"] == self.nodos[b]["name"]
            a_pie = d.get("walk_time")
            for x, y in ((a, b), (b, a)):
                self.ady[x].append(Arista(y, float(d["weight"]), float(d["km"]), transbordo, bool(d["sin_bajar"]), None if a_pie is None else float(a_pie)))

    def _cargar_accesibilidad(self, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        sup = data.get("_supuestos", {})
        self.min_por_ascensor = float(sup.get("minutos_por_ascensor", 2.0))
        self.sin_datos_ok = bool(sup.get("sin_datos_cuenta_como_accesible", False))
        self.fuentes_acc = data.get("_fuentes", {})
        self.acc = data["estaciones"]
        desconocidas = set(self.acc) - set(self.nombres())
        if desconocidas:
            raise ValueError(f"accessibility.json: estaciones desconocidas {desconocidas}")

    def nivel(self, nombre):
        return self.acc.get(nombre, {}).get("nivel", "sin_datos")

    def nota(self, nombre):
        return self.acc.get(nombre, {}).get("nota", "")

    def utilizable(self, nombre):
        n = self.nivel(nombre)
        return n in ("si", "parcial") or (n == "sin_datos" and self.sin_datos_ok)

    def sin_bajar(self, nombre):
        return any(e.sin_bajar for n in self.nodos_de(nombre) for e in self.ady[n])

    def extra_transbordo_accesible(self, nombre):
        if self.sin_bajar(nombre):
            return 0.0
        if not self.utilizable(nombre):
            return None
        return self.acc.get(nombre, {}).get("ascensores_transbordo", 0) * self.min_por_ascensor

    def alternativa_accesible(self, nombre):
        lat, lon = self.nodos[self.nodos_de(nombre)[0]]["coords"]
        candidatas = [(haversine_km(lat, lon, *self.nodos[self.nodos_de(n)[0]]["coords"]), n)
                      for n in self.nombres() if n != nombre and self.utilizable(n)]
        if not candidatas:
            return None
        km, n = min(candidatas)
        return n, km

    def evaluar_accesibilidad(self, res):
        origen, destino = res.estaciones[0], res.estaciones[-1]
        transbordos = [t.desde for t in res.itinerario if t.tipo == "transbordo"]
        estado = "si"
        avisos = []
        for papel, nombre in ([("Origen", origen), ("Destino", destino)] + [("Transbordo", n) for n in transbordos]):
            nivel = self.nivel(nombre)
            if nivel == "si":
                continue
            texto = f"{papel} — {nombre}: {self.nota(nombre) or NIVELES[nivel].lower()}"
            if not self.utilizable(nombre):
                estado = "no"
                alt = self.alternativa_accesible(nombre)
                if alt and papel != "Transbordo":
                    km = f"{alt[1]:.1f}".replace(".", ",")
                    texto += f". Alternativa accesible más cercana: {alt[0]} (a {km} km en línea recta)"
            elif estado == "si":
                estado = "limitado"
            avisos.append(texto)
        return estado, avisos

    def nombres(self):
        return sorted({n["name"] for n in self.nodos.values()}, key=_clave_orden)

    def nodos_de(self, nombre):
        return [nid for nid, n in self.nodos.items() if n["name"] == nombre]

    def lineas_de(self, nombre):
        return sorted(self.nodos[nid]["line"] for nid in self.nodos_de(nombre))

    def aristas(self):
        vistas = set()
        for a, lista in self.ady.items():
            for e in lista:
                clave = frozenset((a, e.destino))
                if clave not in vistas:
                    vistas.add(clave)
                    yield a, e.destino, e

    def en_servicio(self, salida):
        s = self.horarios["servicio"]
        return _min(s["apertura"]) <= salida.minuto < _min(s["cierre"])

    def periodo(self, salida):
        hp = self.horarios["hora_punta"]
        if salida.dia in hp["dias"] and any(_min(a) <= salida.minuto < _min(b) for a, b in hp["franjas"]):
            return "punta"
        return "valle"

    def intervalo(self, linea, salida):
        return float(self.horarios["intervalos_min"][linea][self.periodo(salida)])

    def espera(self, linea, salida):
        return self.intervalo(linea, salida) / 2

    def h(self, nodo, objetivos):
        return min(self.grafo.my_heuristic(nodo, o) for o in objetivos)

    def a_estrella(self, origen, destino, penalizacion_transbordo=0.0, usar_heuristica=True, accesible=False, salida=None, cerradas=(), cortes=()):
        inicios = self.nodos_de(origen)
        objetivos = self.nodos_de(destino)
        if not inicios or not objetivos:
            raise ValueError("Estación desconocida")
        cerradas = set(cerradas)
        for nombre in (origen, destino):
            if nombre in cerradas:
                raise EstacionCerrada(nombre)
        if salida is not None and self.horarios is None:
            salida = None
        if salida is not None and not self.en_servicio(salida):
            raise FueraDeServicio(hhmm(salida.minuto))
        ctx = {"pen": penalizacion_transbordo, "acc": accesible, "salida": salida, "cerradas": cerradas, "cortes": {frozenset(c) for c in cortes}}

        def peso(u, v, datos):
            c = self._coste(u, self._arista(u, v), ctx)
            return None if c is None else c[0]

        mejor = None
        orden_expansion = []
        for s in inicios:
            for t in objetivos:
                camino = self.grafo.calculate_a_star(s, t, {"weight": peso, "heuristic": usar_heuristica})
                orden_expansion += self.grafo.expandidos
                if camino is None:
                    continue
                coste = self._espera_inicial(s, salida) + sum(
                    peso(a, b, None) for a, b in zip(camino, camino[1:]))
                clave = (round(coste, 9), len(camino))
                if mejor is None or clave < mejor[0]:
                    mejor = (clave, coste, camino)

        if mejor is None:
            return None
        return self._construir_resultado(mejor[2], mejor[1], orden_expansion, ctx)

    def llegando_a(self, origen, destino, llegada, penalizacion_transbordo=0.0, **kw):
        if self.horarios is None:
            raise ValueError("Faltan los horarios (schedules.json)")
        apertura = _min(self.horarios["servicio"]["apertura"])
        cierre = _min(self.horarios["servicio"]["cierre"])
        #primera estimación: la duración saliendo justo a la hora de llegada
        s = min(max(llegada.minuto, apertura), cierre - 1)
        vistas = []
        res = None
        for _ in range(6):
            res = self.a_estrella(origen, destino, penalizacion_transbordo, salida=Salida(llegada.dia, s), **kw)
            if res is None:
                return None
            nueva = math.floor(llegada.minuto - res.minutos)
            if nueva < apertura:
                raise FueraDeServicio(hhmm(nueva))
            if nueva == s or nueva in vistas:
                s = min([nueva] + [v for v in vistas if v in (nueva, s)])
                break
            vistas.append(s)
            s = nueva
        res = self.a_estrella(origen, destino, penalizacion_transbordo, salida=Salida(llegada.dia, s), **kw)
        if res.llegada > llegada.minuto + 1e-9:
            #caso límite: un minuto antes siempre basta (la duración no crece)
            res = self.a_estrella(origen, destino, penalizacion_transbordo, salida=Salida(llegada.dia, s - 1), **kw)
        res.llegada_pedida = llegada.minuto
        return res

    def dijkstra(self, origen, destino, penalizacion_transbordo=0.0, accesible=False, **kw):
        return self.a_estrella(origen, destino, penalizacion_transbordo, usar_heuristica=False, accesible=accesible, **kw)

    def _arista(self, a, b):
        return next(e for e in self.ady[a] if e.destino == b)

    def _espera_inicial(self, nodo, salida):
        return 0.0 if salida is None else self.espera(self.nodos[nodo]["line"], salida)

    def _coste(self, a, e, ctx):
        if frozenset((a, e.destino)) in ctx["cortes"]:
            return None
        minutos = e.minutos
        if e.cambio_de_tren:
            nombre = self.nodos[a]["name"]
            if nombre in ctx["cerradas"]:
                return None
            if ctx["salida"] is not None and e.a_pie is not None:
                minutos = e.a_pie + self.espera(self.nodos[e.destino]["line"], ctx["salida"])
            if ctx["acc"]:
                extra = self.extra_transbordo_accesible(nombre)
                if extra is None:
                    return None
                minutos += extra
            return minutos + ctx["pen"], minutos
        return minutos, minutos

    def _construir_resultado(self, camino, coste, orden_expansion, ctx):
        aristas = [self._arista(a, b) for a, b in zip(camino, camino[1:])]
        salida = ctx["salida"]
        espera0 = self._espera_inicial(camino[0], salida)
        res = Resultado(
            camino=camino,
            minutos=espera0 + sum(self._coste(a, e, ctx)[1] for a, e in zip(camino, aristas)),
            coste=coste,
            km=sum(e.km for e in aristas),
            transbordos=sum(e.cambio_de_tren for e in aristas),
            expandidos=len(orden_expansion),
            orden_expansion=orden_expansion,
            accesible=ctx["acc"],
            salida=salida,
            periodo=self.periodo(salida) if salida else "",
            espera_inicial=espera0,
        )
        res.itinerario = self._itinerario(camino, ctx, espera0)
        res.estaciones = list(dict.fromkeys(self.nodos[n]["name"] for n in camino))
        return res

    def _direccion(self, linea, a, b):
        orden = self.orden_linea[linea]
        terminal = orden[-1] if orden.index(b) > orden.index(a) else orden[0]
        sigue = next((e.destino for e in self.ady[terminal] if e.sin_bajar), None)
        if sigue:
            otra = self.orden_linea[self.nodos[sigue]["line"]]
            terminal = otra[-1] if otra.index(sigue) == 0 else otra[0]
        return self.nodos[terminal]["name"]

    def _itinerario(self, camino, ctx, espera0=0.0):
        tramos = []
        actual = None
        if espera0:
            n0 = self.nodos[camino[0]]
            tramos.append(Tramo("espera", n0["line"], n0["name"], n0["name"], minutos=espera0))
        for a, b in zip(camino, camino[1:]):
            e = self._arista(a, b)
            na, nb = self.nodos[a], self.nodos[b]
            if e.transbordo:
                actual = None
                tipo = "continua" if e.sin_bajar else "transbordo"
                t = Tramo(tipo, nb["line"], na["name"], nb["name"], minutos=self._coste(a, e, ctx)[1])
                if tipo == "transbordo" and ctx["salida"] is not None and e.a_pie is not None:
                    t.a_pie = e.a_pie
                    t.espera = self.espera(nb["line"], ctx["salida"])
                tramos.append(t)
                continue
            if actual is None:
                actual = Tramo("viaje", na["line"], na["name"], nb["name"], direccion=self._direccion(na["line"], a, b))
                tramos.append(actual)
            actual.hasta = nb["name"]
            actual.paradas += 1
            actual.minutos += e.minutos
            actual.km += e.km
        return tramos

    def comprobar_heuristica(self):
        fallos = []
        for t in self.nodos:
            for u, v, e in self.aristas():
                for x, y in ((u, v), (v, u)):
                    if self.h(x, [t]) > e.minutos + self.h(y, [t]) + 1e-9:
                        fallos.append((t, x, y))
        return fallos

def _clave_orden(texto):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()