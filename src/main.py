from pathlib import Path
#help
from algorihims import MetroGraph
from ui import App


def main():
    json_path = Path(__file__).parent.parent / "stations.json"
    metro = MetroGraph(json_path)
    App(metro).mainloop()


if __name__ == "__main__":
    main()