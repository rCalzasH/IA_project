#this is the file meant to manage the algorithims etc etc 
import networkx as nx;
class MetroGraph:
	#this is the builder method for MetroGraph class (i think the __init__ shit and all that staf
	#is just the meta names python gives to the files when executing, not sure btw)
	#review
	def __init__(self, json_path):
		self.G = nx.Graph()
		self.load_data(json_path)
	#function that actually fulfills the graph
	def load_data(json_path):
		with open(self, json_path, 'r', encoding = 'utf-8') as f:
			data = json.load(f) #this is the json dictionary translated to python valid syntax, 
			#stored in varaible data
		#to do, the loop to fullfill the graph, still have to decide the structure of the json
		