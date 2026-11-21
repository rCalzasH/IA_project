# Metrorrey route finder

Desktop app (Python + tkinter) that finds the best route between two stations
of the Monterrey metro (lines 1, 2 and 3) using the **A\*** search algorithm.

## Project structure

```
metrorrey/
├── main.py          # entry point: loads the data and opens the window
├── ui.py            # tkinter interface (App class): dropdowns, buttons, map
├── algorithms.py    # MetroGraph class: builds the graph, runs A*
├── stations.json    # stations, coordinates, connections, transfers
└── README.md
```

## Requirements

- Python 3.9+
- tkinter (the GUI library, installed from the system, not with pip)
- networkx (installed with pip, inside the venv)

## Setup

### 1. Install tkinter

| System | Command |
|---|---|
| Debian / Ubuntu | `sudo apt install python3-tk python3-venv` |
| Arch | `sudo pacman -S tk` |
| Windows / macOS (python.org installer) | already included |

Check it works: `python3 -m tkinter` should open a small test window.

### 2. Create and activate the virtual environment

A **venv** is a private folder with its own Python and its own packages for
this project, so nothing is installed system-wide and teammates get the same
setup.

```bash
cd metrorrey
python3 -m venv .venv          # create it (only once)
source .venv/bin/activate      # activate it (every new terminal)
```

Windows:

```powershell
py -m venv .venv
.venv\Scripts\activate
```

When it is active the prompt starts with `(.venv)`.

### 3. Install the dependencies

```bash
pip install networkx
```

To share the exact versions with the group:

```bash
pip freeze > requirements.txt      # one person creates it
pip install -r requirements.txt    # everyone else installs from it
```

Add `.venv/` to `.gitignore` so the environment is not committed.

### 4. Leave the venv when you are done

```bash
deactivate
```

## Running the app

Always run it from inside the project folder, with the venv active:

```bash
python3 main.py
```

How it works:

1. `main.py` creates a `MetroGraph` from `stations.json`.
2. `MetroGraph` builds a networkx graph: one node per station, one edge per
   connection, with `travel_time` as the edge weight (`g` in A\*).
3. `App` (in `ui.py`) opens the window and draws the map.
4. Pressing **Calcular** calls `calculate_a_star`, which uses the straight-line
   distance between stations (scaled to minutes) as the heuristic `h`.
5. The route is drawn in blue, with total time, transfers and station list.

Buttons:

- **Calcular**: compute the route between the selected stations.
- **Intercambiar**: swap origin and destination.
- **Aleatoria**: pick two random stations and calculate (quick testing).
- **Limpiar**: reset selection and route.

## Testing

### Test 1: algorithm only (no GUI)

```bash
python3 algorithms.py
```

Expected output:

```
['L1_talleres', 'L1_aztlan', 'L1_alfonso_reyes', 'L1_edison', 'L1_central', 'L1_cuauhtemoc', 'L2_cuauhtemoc', 'L2_general_anaya', 'L2_universidad', 'L2_sendero']
cost: 26
```

### Test 2: full app

Run `python3 main.py` and try these routes with the example `stations.json`:

| Origin | Destination | Time | Transfers |
|---|---|---|---|
| Talleres | Exposición | 24 min | 0 |
| Talleres | Sendero | 26 min | 1 |
| General Ignacio Zaragoza | Cuauhtémoc | 6 min | 0 |
| Sendero | Hospital Metropolitano | 27 min | 2 |

The last one shows A\* choosing 2 transfers (27 min) over 1 transfer (28 min)
because only time is counted for now.

Also check:

- Same origin and destination shows a message instead of crashing.
- Resizing the window redraws the map correctly.
- **Aleatoria** pressed many times never raises an error.

## The JSON format

```json
{
  "stations": {
    "L1_cuauhtemoc": {"name": "Cuauhtémoc", "coords": [560, 290]}
  },
  "connections": [
    {"from_station": "L1_cuauhtemoc", "to_station": "L1_del_golfo", "travel_time": 3}
  ]
}
```

- **Station id** (`L1_cuauhtemoc`): unique key. The prefix (`L1_`, `L2_`, `L3_`)
  decides the line colour on the map.
- **name**: what the user sees in the dropdowns.
- **coords**: `[x, y]` position, used for drawing and for the heuristic. Any
  units work, the map is scaled to fit the window.
- **connections**: edges between neighbouring stations, `travel_time` in minutes.
- **Transfer stations** (Cuauhtémoc, General Ignacio Zaragoza, Félix U. Gómez)
  have **one node per line** with the same `name` and `coords`, linked by a
  connection with a higher `travel_time`. The UI counts a transfer every time
  two consecutive nodes of the route share the same name.

## Notes and common problems

- The example data is **placeholder data**: coordinates and times are made up,
  and the two `Parada L3-x` stations are not real names. Replace them with the
  real data from the map of the assignment.
- `SCALE` in `algorithms.py` must keep the heuristic from overestimating. If
  you change times or coordinates, check
  `SCALE <= min(travel_time / pixel_distance)` over all line connections.
- `ModuleNotFoundError: networkx`: the venv is not active, or you forgot
  `pip install networkx`.
- `ModuleNotFoundError: algorithms` / `ui`: run from the project folder.
- `No module named '_tkinter'`: install `python3-tk` (or `tk` on Arch) and
  recreate the venv.
- `no display name and no $DISPLAY`: you are on SSH/WSL without a graphical
  session.
- `externally-managed-environment` on pip: you are not inside the venv.

## Ideas for extending it

- Extra costs: weather, time of day, stairs, accessibility (modifiers on the
  edge weights before running A\*).
- A map image as canvas background, with the real pixel coordinates.
- Clicking stations on the map to choose origin and destination.
- Writing your own A\* with `heapq` instead of `nx.astar_path`, if the
  course requires it.