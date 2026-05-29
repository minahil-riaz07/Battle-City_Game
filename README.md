<div align="center">

```
██████╗  █████╗ ████████╗████████╗██╗     ███████╗     ██████╗██╗████████╗██╗   ██╗
██╔══██╗██╔══██╗╚══██╔══╝╚══██╔══╝██║     ██╔════╝    ██╔════╝██║╚══██╔══╝╚██╗ ██╔╝
██████╔╝███████║   ██║      ██║   ██║     █████╗      ██║     ██║   ██║    ╚████╔╝ 
██╔══██╗██╔══██║   ██║      ██║   ██║     ██╔══╝      ██║     ██║   ██║     ╚██╔╝  
██████╔╝██║  ██║   ██║      ██║   ███████╗███████╗    ╚██████╗██║   ██║      ██║   
╚═════╝ ╚═╝  ╚═╝   ╚═╝      ╚═╝   ╚══════╝╚══════╝     ╚═════╝╚═╝   ╚═╝      ╚═╝   
```

# BATTLE CITY — Tank 1990

**AL2002 Artificial Intelligence Lab · Spring 2026 · FAST NUCES CFD**

*A full reimplementation of the classic arcade game — rebuilt as a living showcase of core AI algorithms*

---

![Python](https://img.shields.io/badge/Python-3.8%2B-3d7ab5?style=flat-square&logo=python&logoColor=white)
![Pygame](https://img.shields.io/badge/Pygame-2.x-3d7a5a?style=flat-square)
![Course](https://img.shields.io/badge/AL2002-AI%20Lab-5a3d7a?style=flat-square)
![Sections](https://img.shields.io/badge/Sections-6A%20%26%206B-7a5a3d?style=flat-square)
![Status](https://img.shields.io/badge/Status-Complete-3d6a5a?style=flat-square)

</div>

---

## Overview

This is not a simple game clone. Every enemy tank in Battle City is powered by a distinct AI algorithm pulled directly from the AL2002 syllabus — and the behavioral differences are **visible in real gameplay**. Watch a Basic Tank patiently navigate the shortest open path while a Fast Tank drills straight through walls. Watch an Armor Tank retreat behind steel cover when damaged. Fight a Boss that thinks four moves ahead using Minimax.

The game implements three AI modules across three escalating levels, each designed to make a specific algorithm's strengths and weaknesses impossible to miss.

---

## Quickstart

```bash
# Clone or unzip the project
cd battle_city

# Install the one dependency
pip install pygame

# Run
python main.py
```

> **Python 3.8+ required.** No other dependencies.

---

## Controls

| Input | Action |
|---|---|
| `W A S D` or `Arrow Keys` | Move tank |
| `SPACE` or `J` | Fire |
| `ESC` | Pause / Resume |
| `ENTER` | Start game / Advance level |

---

## Levels

Three levels. Each one introduces a new AI module and a harder set of enemies.

### Level 1 — Brick Maze
> *Module A (CSP) + Module B (BFS & Greedy)*

Dense brick corridors. Walls get destroyed mid-game — paths that were blocked open up. BFS agents must re-plan. Greedy agents drill straight lines through anything in their way.

- **Enemies:** 7× Basic Tank (BFS) → then 5× Fast Tank (Greedy)
- **Key mechanic:** Dynamic map changes force BFS re-planning every 5 seconds
- **CSP constraint:** Eagle must have ≥2 layers of brick protection at level start

---

### Level 2 — Steel Fortress
> *Module A (CSP) + Module B (A\* & Greedy)*

Steel walls form absolute barriers — no bullet can break them. A\* tanks navigate around them or shoot through thin brick walls instead of walking a long detour. Armor tanks survive 4 hits and change behavior when damaged.

- **Enemies:** 4× Fast (Greedy) · 3× Armor (A\*) · 2× Power (Utility-Based)
- **Key mechanic:** A\* discovers cost(shoot 1 brick wall) = 3 < cost(6-tile detour) = 6
- **Armor behavior:** On 3rd hit, abandons path and retreats to nearest steel cover

---

### Level 3 — Tank Commander *(Boss Battle)*
> *Module C (Minimax + Alpha-Beta)*

A closed 12×12 arena. One Boss. It reads your moves and plans its own responses up to 4 turns ahead. The HUD shows live node counts so you can watch Alpha-Beta pruning work in real time.

- **Boss HP:** 10 hits — behavior changes at every phase threshold
- **Search depth:** Phase 1 = 2 · Phase 2 = 3 · Phase 3 = 4
- **Pruning speedup:** ~625 nodes (no pruning) → ~25 nodes (Alpha-Beta) = **25× faster**

---

## AI Modules

### Module A — CSP Map Generator
`modules/csp_map.py`

Every level loads a freshly generated map. The generator must always produce a map that is valid and playable, regardless of random choices.

| Element | Detail |
|---|---|
| **Variables** | Each of the 676 tiles X_{i,j} in the 26×26 grid |
| **Domain** | `{Empty, Brick, Steel, Water, Forest, Eagle}` |
| **Constraint 1** | Eagle surrounded by ≥1 ring of Brick or Steel |
| **Constraint 2** | Valid BFS path from every spawn point to Eagle |
| **Constraint 3** | No spawn within 10 Manhattan tiles of player start |
| **Constraint 4** | ≤40% of tiles may be wall types |
| **Constraint 5** | Water tiles must not block the only path to Eagle |

Implementation uses backtracking search with forward checking — illegal states are pruned before full assignment.

---

### Module B — Search Algorithms
`modules/search.py`

Three algorithms. Three tank types. Three visibly different behaviors.

#### BFS — Basic Tank (Simple Reflex Agent)
- Finds the shortest-hop path to the Eagle (all passable tiles cost = 1)
- Re-plans at spawn, on map change, and every 5 seconds
- Predictable, steady movement — takes the most direct open route
- Does **not** choose to shoot walls; only uses open paths

#### Greedy Best-First — Fast Tank (Goal-Based Agent)
- Single-step decision each tick: move to the neighbor with lowest Manhattan distance to Eagle
- No full path computed — pure heuristic, no cost awareness
- Rushes aggressively; shoots brick walls rather than detouring
- **Intentionally** gets stuck in local minima — demonstrates Greedy's core weakness

#### A\* — Armor Tank (Model-Based Reflex Agent)
- Cost-aware pathfinding: `Empty=1 · Forest=1 · Brick=3 · Steel=∞ · Water=∞`
- Discovers it is cheaper to shoot through a thin brick wall (cost 3) than walk a 6-tile detour (cost 6+)
- Maintains `hitCount` state variable — retreats to cover on 3rd hit, re-plans after
- Re-plans at spawn, after retreat, and whenever a wall in its current path is destroyed

**The key demonstration:** place a 1-tile brick wall across the direct path with a 6+ tile open detour. BFS takes the long way around. A\* shoots the wall. Greedy may get confused entirely.

---

### Module C — Adversarial Search
`modules/minimax.py`

#### Minimax + Alpha-Beta Pruning — Boss Tank (Adversarial Agent)

The Boss Tank simulates the player's best possible responses before committing to any action.

```
MAX node  →  Boss's turn   (maximises evaluation heuristic)
MIN node  →  Player's turn (minimises Boss's heuristic)
```

**Alpha-Beta Pruning** cuts branches where `alpha ≥ beta`, reducing search from O(b^d) to O(b^(d/2)). At depth 4 with branching factor ~5:

```
Without pruning : O(5⁴) = 625 nodes
With Alpha-Beta : O(5²) ≈  25 nodes
Speedup ratio   :           25×
```

The in-game Boss panel shows these live counts every tick.

#### Boss Evaluation Heuristic

| Factor | Score | Reasoning |
|---|---|---|
| Player within 3 tiles | `+60` | High probability of a hit |
| Player in line-of-sight | `+50` | Can shoot immediately |
| Boss adjacent to steel | `+30` | Protected from player fire |
| Player HP missing (per point) | `+20` | Player is weakened |
| Boss HP missing (per point) | `−40` | Boss is losing — de-prioritise aggression |
| Player in forest tile | `−20` | Player hidden — uncertain targeting |

#### Boss Phase System

| Phase | HP Remaining | Behavior | Search Depth |
|---|---|---|---|
| Phase 1 | 10 – 7 | Aggressive push toward player | 2 |
| Phase 2 | 6 – 3 | Balanced attack + seek steel cover | 3 |
| Phase 3 | 2 – 1 | Desperate, maximum-aggression rush | 4 |

---

## Tank Reference

| Tank | HP | Speed | Agent Model | Algorithm | Fires Every |
|---|---|---|---|---|---|
| Basic | 1 | 1 tile / 4 ticks | Simple Reflex | BFS | 3 s |
| Fast | 1 | 1 tile / 2 ticks | Goal-Based | Greedy Best-First | 1.5 s |
| Armor | 4 | 1 tile / 3 ticks | Model-Based Reflex | A\* | 2 s |
| Boss | 10 | Phase-dependent | Adversarial | Minimax + Alpha-Beta | Phase-dependent |

---

## Terrain Reference

| Tile | Value | Tank Passable | Bullet Passable | A\* Cost | Notes |
|---|---|---|---|---|---|
| Empty | `0` | ✓ | ✓ | 1 | Default traversal |
| Brick | `1` | ✗ | Destroys it | 3 | Permanently removed on hit |
| Steel | `2` | ✗ | ✗ | ∞ | Absolute barrier |
| Water | `3` | ✗ | ✓ | ∞ | Bullets pass through |
| Forest | `4` | ✓ | ✓ | 1 | Hides tanks inside |
| Eagle | `5` | — | Game over | — | Primary enemy target |

---

## Project Structure

```
battle_city/
│
├── main.py              # Entry point — pygame init, clock, game.run()
├── game.py              # Game loop · level manager · collision system
├── tanks.py             # Tank classes (Basic / Fast / Armor / Boss) + Bullet
├── renderer.py          # All Pygame drawing — grid, tanks, HUD, effects
├── constants.py         # Grid size, tile types, colors, speeds, A* costs
├── requirements.txt
├── README.md
│
├── modules/
│   ├── __init__.py
│   ├── csp_map.py       # Module A — CSP map generator (backtracking + FC)
│   ├── search.py        # Module B — BFS · Greedy Best-First · A*
│   └── minimax.py       # Module C — Minimax + Alpha-Beta pruning
│
└── assets/
    ├── fonts/
    │   ├── Orbitron-Bold.ttf
    │   └── ShareTechMono-Regular.ttf
    └── modules/
```

---

## Win / Lose Conditions

| Condition | Result |
|---|---|
| All 20 enemies destroyed | **Win** — advance to next level |
| Player lives reach 0 | **Lose** |
| Any bullet hits the Eagle | **Lose** — immediate game over |

> The player can lose by hitting their own Eagle with their own bullet. Guard it.

---

## Report Notes

Key metrics to include in your algorithm analysis section:

**BFS vs A\* test:** Place a 1-tile brick wall across the direct path to Eagle with a 6+ tile open detour. Record which path each algorithm takes and why.

**Alpha-Beta measurement:** The Boss panel displays live node counts each tick. Record:
- Nodes evaluated without pruning
- Nodes evaluated with Alpha-Beta
- The actual speedup ratio observed vs the theoretical O(b^(d/2)) estimate

**Greedy failure case:** Find a map configuration where the Fast Tank gets stuck in a local minimum. Screenshot the stuck state and explain why Greedy fails there while A\* would not.

<div align="center">

---

**AL2002 Artificial Intelligence Lab · Spring 2026**

</div>