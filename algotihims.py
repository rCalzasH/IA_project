#this is the file meant to manage the algorithims etc etc 
import networkx as nx
import jason
import math

class MetroGraph:
	#this is the builder method for MetroGraph class (i think the __init__ shit and all that staf
	#is just the meta names python gives to the files when executing, not sure btw)
	#review
	def __init__(self, json_path):
		self.graph = nx.Graph()
		self.load_data(json_path)
	#function that actually fulfills the graph
	def load_data(json_path):
		with open(self, json_path, 'r', encoding = 'utf-8') as f:
			data = json.load(f) #this is the json dictionary translated to python valid syntax, 
			#stored in varaible data
		#to do, the loop to fullfill the graph, still have to decide the structure of the json
		for stations_id, info in data["stations"].items():
			self.g.add_node(station_id, name = info["name"]) #there are things left to define yet 
		#another example loop, we need to fullfull the jason and decide wheter we are using time or not 
		for conn in data["connections"]:
			self.g.add_edge(con["from_station"], conn["to_station"], weight=conn["travel_time"])
	
	#heuristics, still to  be reviewd depending on the json_format
	def my_heuristic(self, node_a, node_b):
		# h(n): NetworkX will automatically pass two station IDs here.
		# We look up their (x, y) coordinates and calculate the straight-line distance.
		x1, y1 = self.G.nodes[node_a]["coords"]
		x2, y2 = self.G.nodes[node_b]["coords"]
		return math.hypot(x2 - x1, y2 - y1)
	#main algorithim
	def calculate_a_star(self, start_id, goal_id, preferences):
		try:
			# NetworkX does the heavy lifting for A*
			path = nx.astar_path(
				self.G, 
				source=start_id, 
				target=goal_id, 
				heuristic=self.my_heuristic, 
				weight="weight" 
			)
			return path
		except nx.NetworkXNoPath:

			return None # No route found 			