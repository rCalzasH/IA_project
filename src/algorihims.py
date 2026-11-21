#this is the file meant to manage the algorithims etc etc 
import networkx as nx
import json 
import math


#overestimate the real cost, so SCALE <= min(travel_time / pixel_distance) over all edges
SCALE = 0.01

class MetroGraph:
	#this is the builder method for MetroGraph class (i think the __init__ shit and all that staf
	#is just the meta names python gives to the files when executing, not sure btw)
	#review
	def __init__(self, json_path):
		self.graph = nx.Graph()
		self.load_data(json_path)
	#function that actually fulfills the graph
	def load_data(self, json_path):
		with open(json_path, 'r', encoding = 'utf-8') as f: 
			data = json.load(f) #this is the json dictionary translated to python valid syntax, 
			#stored in varaible data
		for station_id, info in data["stations"].items():
			self.graph.add_node(station_id, name = info["name"], coords = tuple(info["coords"]))
		for conn in data["connections"]:
			self.graph.add_edge(conn["from_station"], conn["to_station"], weight=conn["travel_time"])
	
	#heuristics, still to  be reviewd depending on the json_format
	def my_heuristic(self, node_a, node_b):
		# h(n): NetworkX will automatically pass two station IDs here.
		# We look up their (x, y) coordinates and calculate the straight-line distance.
		x1, y1 = self.graph.nodes[node_a]["coords"] 
		x2, y2 = self.graph.nodes[node_b]["coords"]
		return math.hypot(x2 - x1, y2 - y1) * SCALE
	#main algorithim
	def calculate_a_star(self, start_id, goal_id, preferences=None):
		try:
			# NetworkX does the heavy lifting for A*
			path = nx.astar_path(
				self.graph,
				source=start_id, 
				target=goal_id, 
				heuristic=self.my_heuristic, 
				weight="weight" 
			)
			return path
		except nx.NetworkXNoPath:

			return None # No route found 			

		