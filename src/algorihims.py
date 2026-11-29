#this is the file meant to manage the algorithims etc etc 
import networkx as nx
import json 
import math


VELOCIDAD_MEDIA_KMH = 30.0
RADIO_TIERRA_KM = 6371.0

class MetroGraph:
	#this is the builder method for MetroGraph class (i think the __init__ shit and all that staf
	#is just the meta names python gives to the files when executing, not sure btw)
	#review
	def __init__(self, json_path):
		self.graph = nx.Graph()
		self.expandidos = []
		self.load_data(json_path)
	#function that actually fulfills the graph
	def load_data(self, json_path):
		with open(json_path, 'r', encoding = 'utf-8') as f: 
			data = json.load(f) #this is the json dictionary translated to python valid syntax, 
			#stored in varaible data
		for station_id, info in data["stations"].items():
			self.graph.add_node(station_id, name = info["name"], coords = tuple(info["coords"]),line = station_id.split("_")[0])
		for conn in data["connections"]:
			self.graph.add_edge(conn["from_station"], conn["to_station"], weight=conn["travel_time"],
				km = conn.get("distance_km", 0), walk_time = conn.get("walk_time"),
				sin_bajar = conn.get("sin_bajar", False))
	
	#heuristics, still to  be reviewd depending on the json_format
	def my_heuristic(self, node_a, node_b):
		# h(n): NetworkX will automatically pass two station IDs here.
		# We look up their (x, y) coordinates and calculate the straight-line distance.
		lat1, lon1 = map(math.radians, self.graph.nodes[node_a]["coords"])
		lat2, lon2 = map(math.radians, self.graph.nodes[node_b]["coords"])
		a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
		km = 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))
		return km / VELOCIDAD_MEDIA_KMH * 60

	#main algorithim
	def calculate_a_star(self, start_id, goal_id, preferences=None):
		preferences = preferences or {}
		coste = preferences.get("weight") or (lambda u,v,d: d["weight"])
		heuristic = self.my_heuristic if preferences.get("heuristic", True) else None
		self.expandidos = []

		def weight(u,v,d):
			if not self.expandidos or self.expandidos[-1] != u:
				self.expandidos.append(u)
			return coste(u, v, d)
		try:
			# NetworkX does the heavy lifting for A*
			path = nx.astar_path(
				self.graph,
				source=start_id, 
				target=goal_id, 
				heuristic=heuristic,
				weight=weight
			)
			self.expandidos.append(goal_id)
			return path
		except nx.NetworkXNoPath:

			return None # No route found 			

		