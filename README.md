# Metrorrey route finder

Desktop app (Python + tkinter) that finds the fastest route between two
stations of the Monterrey metro (lines 1, 2 and 3) using the **A\*** search
algorithm.

## Project structure

```
metrorrey/
├── src/
│   ├── main.py            # entry point: loads the data and opens the window
│   ├── algorihims.py      # MetroGraph class: networkx graph, heuristic, A* (nx.astar_path)
│   ├── rutas.py           # timetable, accessibility, incidents and itinerary around A*
│   └── ui.py              # tkinter interface (App class): panel and map
├── stations.json          # stations, coordinates, connections, transfers
├── accessibility.json     # accessibility of each station (elevators), with sources
├── schedules.json          # service hours, peak hours and train frequency per line
├── requirements.txt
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

```bash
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
pip install -r requirements.txt    # or: pip install networkx
```

### 4. Leave the venv when you are done

```bash
deactivate
```

## Running the app

From the project folder, with the venv active:

```bash
python src/main.py          # Windows (or: py src/main.py)
python3 src/main.py         # Linux / macOS
```

How it works:

1. `main.py` creates a `Metro` (in `rutas.py`), which loads `stations.json`
   into a `MetroGraph` (in `algorihims.py`), plus `accessibility.json` and
   `schedules.json`.
2. `MetroGraph` builds a networkx graph: one node per station and line, one
   edge per connection, with `travel_time` as the edge weight (`g` in A\*).
3. `App` (in `ui.py`) opens the window and draws the map with the real
   geographic layout of the network.
4. Choosing origin and destination calls `Metro.a_estrella`, which builds a
   weight function from the user's options and calls `calculate_a_star`
   (`nx.astar_path` with `my_heuristic`).
5. The route is drawn on the map and the panel shows the total time, km,
   stops, transfers, departure and arrival time, the itinerary by line (with
   the train direction) and how many nodes A\* expands compared with Dijkstra.

Using the app:

- Choose **origin** and **destination** in the dropdowns or by **clicking on
  the map**: the first click sets the origin (A) and the second one the
  destination (B). The route is calculated straight away.
- **⇅** swaps origin and destination; **✕** clears them.
- **Transfer penalty** (0–15 min): adds minutes to every change of line, for
  people who prefer fewer transfers even if the trip takes a bit longer.
- **♿ Reduced mobility**: only allows transfers at stations with an elevator
  and adds the elevator time. It colours every station by accessibility, rates
  the trip (accessible, with limitations or not accessible) and, if the origin
  or the destination has no elevator, suggests the nearest accessible station.
- **When (Monterrey time)**: day (weekday, Saturday, Sunday or holiday) and
  time; **Ahora** sets the current time in Monterrey (UTC−6).
  - **Salir a las** (leave at): calculates the arrival time.
  - **Llegar a las** (arrive by): calculates the latest departure time that
    still arrives on time (the latest departure S with S + duration(S) ≤
    arrival; as the duration depends on whether S is peak or off-peak, it
    iterates).

  Outside service hours (05:00–24:00) there is no route. Peak or off-peak
  hours change the frequency of each line, and with it the waiting time at the
  start of the trip and at every transfer.
- **Incidents** (right click on the map): close a station (the train goes
  through without stopping: you cannot get on, off or transfer there) or cut
  the track between two stations. A\* looks for another route, or says there
  is none.
- **Zoom**: mouse wheel (centred on the pointer), **+ − ⤢** buttons, and drag
  to move the map.

The interface adapts to Windows display scaling (125 %, 150 %…): every size in
pixels is multiplied by the scaling factor (`px()` in `ui.py`).

## Model and cost functions

- **Nodes**: one per station and line. Transfer stations (Cuauhtémoc,
  General I. Zaragoza, Félix U. Gómez) have one node per line, linked by a
  transfer edge.
- **g(n)**: minutes from the origin.
  - Between stations: `track distance (km) / 30 km/h × 60`.
  - Transfer: `walking time + interval / 2` (average wait):
    Cuauhtémoc 3.6 min · Félix U. Gómez 5.1 min.
  - **General I. Zaragoza is not a transfer**: L2 trains go on along L3
    (Sendero ↔ Hospital Metropolitano), according to the CEDHNL report. That
    connection costs 0 min, does not count as a transfer and is not penalised
    (`"sin_bajar": true` in `stations.json`).
  - Plus the transfer penalty chosen by the user.
  - **With a departure time** (`schedules.json`): the trip starts with a wait
    of half the interval of the origin line, and every transfer costs
    `walking time + interval of the new line / 2`. Intervals (CEDHNL): L1
    5.5 min at peak hours and 8 min off-peak; L2 and L3 7.5 min. Peak hours:
    Monday to Saturday, 06:30–09:30 and 17:00–20:00 (when the metro rules
    forbid bikes because they are "rush hours").
  - **Incidents**: a closed station does not allow transfers; a cut segment
    is removed from the graph.
- **h(n)**: `straight-line distance (haversine) to the goal / 30 km/h × 60`
  (`MetroGraph.my_heuristic`).

### How the code is split

The search is the one in `algorihims.py`: `MetroGraph` stores the network in
an `nx.Graph` and `calculate_a_star` calls `nx.astar_path` with
`my_heuristic`. `calculate_a_star` accepts in `preferences` a weight function
`(u, v, data) -> minutes` that returns `None` when the edge cannot be used.
That is how `rutas.py` adds the penalty, waiting times, accessibility and
incidents without touching the algorithm. Without preferences the weight is
`travel_time`, as in the original version.

For transfer stations (two nodes), `rutas.py` calls `calculate_a_star` with
each combination of origin and destination platform and keeps the cheapest
one. Expanded nodes are counted inside the weight function, because networkx
calls it once for every neighbour of the node it is expanding.

**h is admissible and consistent.** The track is never shorter than the
straight line and g uses the same average speed, so h never exceeds the real
cost. By the triangle inequality, `h(u) ≤ c(u,v) + h(v)` on every edge. The
penalty, waiting times, closed stations and cut segments only increase g or
remove edges, so they do not break this property.

The times in the JSON are rounded **up** (to the hundredth). With normal
rounding, some segments ended up a few hundredths below h and the heuristic
was no longer admissible.

## Example routes

Over all 1,406 pairs of stations, A\* expands 33 % fewer nodes than Dijkstra.

Without a departure time:

| Origin | Destination | Time | Transfers |
|---|---|---|---|
| Talleres | Exposición | 37.41 min | 0 |
| Talleres | Sendero | 45.61 min | 1 (Cuauhtémoc) |
| Sendero | Hospital Metropolitano | 39.10 min | 0 (the train goes on at Zaragoza) |
| Cuauhtémoc | Los Ángeles | 15.49 min | 1 (Félix U. Gómez) |
| Same with a 15 min penalty | | 17.46 min | 0 (L2, then on along L3 at Zaragoza) |
| Central | Santa Lucía | 13.41 min | 1 (Cuauhtémoc) |
| Exposición | Padre Mier | 22.35 min | 1 (Cuauhtémoc) |

## The JSON format

```json
{
  "stations": {
    "L1_cuauhtemoc": {"name": "Cuauhtémoc", "coords": [25.686133, -100.316904]}
  },
  "connections": [
    {"from_station": "L1_cuauhtemoc", "to_station": "L1_del_golfo", "distance_km": 1.043, "travel_time": 2.09},
    {"from_station": "L1_cuauhtemoc", "to_station": "L2_cuauhtemoc", "distance_km": 0, "travel_time": 3.6, "walk_time": 1.5},
    {"from_station": "L2_general_i_zaragoza", "to_station": "L3_general_i_zaragoza", "distance_km": 0, "travel_time": 0, "sin_bajar": true}
  ]
}
```

- **Station id** (`L1_cuauhtemoc`): unique key. The prefix (`L1_`, `L2_`,
  `L3_`) is the line and decides its colour on the map.
- **name**: what the user sees in the dropdowns.
- **coords**: real `[latitude, longitude]`, used to draw the map and for the
  heuristic.
- **connections**: edges between neighbouring stations, listed in the order
  of each line. `distance_km` is the track length and `travel_time` the
  minutes (`distance_km / 30 km/h`, rounded up).
- **Transfer stations** have one node per line with the same `name`, linked
  by a connection whose `travel_time` is the walking time plus the average
  wait, and whose `walk_time` is only the walking time (used when a departure
  time is given).
- **`sin_bajar`**: the train goes on to the other line without the passenger
  getting off (General I. Zaragoza). It is not counted as a transfer.

## Data sources

- Station coordinates: © OpenStreetMap contributors (ODbL), Overpass query of
  25/11/2026. "Arena Monterrey" in OSM is Parque Fundidora (renamed on
  26/03/2026); the app uses the name in the assignment.
- Track distance between stations: our own trace on Google Earth (KML), with
  its ends snapped to the station coordinates.
- Average speed (30 km/h) and intervals (L1 4:12, L2 and L3 4:00):
  metromonterrey.com (unofficial information site).
- Walking time of transfers: estimated from videos of the route and, at
  Félix U. Gómez, from Posta's report on its accessibility.
- Service hours (05:00–24:00) and frequencies: CEDHNL report (par. 65-67) and
  Telediario. Peak hours: Metrorrey rules on bikes (Milenio, 2026). Sources in
  `schedules.json`.
- Station accessibility (elevators, Super-trac): CEDHNL report on lines 1, 2
  and 3 (February 2025).

## Notes and common problems

- `ModuleNotFoundError: networkx`: the venv is not active, or you forgot
  `pip install -r requirements.txt`.
- `ModuleNotFoundError: rutas` / `ui`: run it from the project folder as
  `python src/main.py`.
- `No module named '_tkinter'`: install `python3-tk` (or `tk` on Arch) and
  recreate the venv.
- `no display name and no $DISPLAY`: you are on SSH/WSL without a graphical
  session.
- `externally-managed-environment` on pip: you are not inside the venv.
- If a station label overlaps another one on the map, its position can be
  adjusted in `POS_ETIQUETA` in `ui.py`.