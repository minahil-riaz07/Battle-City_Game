# constants.py — Game-wide constants

GRID_SIZE = 26
TILE_SIZE = 24
GRID_PIXEL = GRID_SIZE * TILE_SIZE  # 624
UI_WIDTH = 260
SCREEN_W = GRID_PIXEL + UI_WIDTH    # 884 → padded to 900
SCREEN_H = GRID_PIXEL + 76         # 700

FPS = 30

# Terrain types
EMPTY  = 0
BRICK  = 1
STEEL  = 2
WATER  = 3
FOREST = 4
EAGLE  = 5

# Directions
UP    = 0
RIGHT = 1
DOWN  = 2
LEFT  = 3

DIR_VEC = {
    UP:    (0, -1),
    DOWN:  (0,  1),
    LEFT:  (-1, 0),
    RIGHT: (1,  0),
}

# ── Tactical color palette ──────────────────────────────────────────
# Backgrounds
C_BG_MAIN    = (10,  12,  15)    # #0a0c0f
C_BG_PANEL   = (13,  17,  23)    # #0d1117
C_BG_DEEP    = (8,   12,  16)    # #080c10

# Borders
C_BORDER         = (26,  37,  53)   # #1a2535
C_BORDER_ACCENT  = (30,  45,  61)   # #1e2d3d

# Text
C_TEXT_PRIMARY   = (192, 212, 232)  # #c0d4e8
C_TEXT_SECONDARY = (74,  106, 138)  # #4a6a8a
C_TEXT_MUTED     = (46,  74,  106)  # #2e4a6a

# Title
C_TITLE          = (220, 232, 244)  # #dce8f4

# Tank type colors
C_TANK_BASIC = (74,  122, 170)  # #4a7aaa
C_TANK_FAST  = (170, 90,  90)   # #aa5a5a
C_TANK_ARMOR = (90,  138, 90)   # #5a8a5a
C_TANK_BOSS  = (138, 106, 170)  # #8a6aaa

# UI accents
C_PIP_ALIVE  = (90,  138, 176)  # #5a8ab0
C_FPS        = (42,  58,  74)   # #2a3a4a

# Terrain drawing (muted)
C_WATER1     = (18,  50,  100)  # muted deep water
C_WATER2     = (30,  70,  130)  # muted wave highlight
C_FOREST     = (28,  70,  38)   # muted forest green
C_EAGLE_FILL = (90,  120, 160)  # muted eagle body
C_EAGLE_EDGE = (60,  85,  115)  # muted eagle outline

# Legacy aliases (used by game logic — keep these)
C_BLACK      = C_BG_MAIN

# Eagle position (tile coords)
EAGLE_X = 12
EAGLE_Y = 24

# Player spawn
PLAYER_SPAWN_X = 4
PLAYER_SPAWN_Y = 24

# Enemy spawn points
ENEMY_SPAWNS = [(0, 0), (12, 0), (24, 0)]

# A* costs
ASTAR_COST = {
    EMPTY:  1,
    BRICK:  3,
    STEEL:  float('inf'),
    WATER:  float('inf'),
    FOREST: 1,
    EAGLE:  1,
}

# Bullet speed (tiles per tick)
BULLET_SPEED = 2

# Max simultaneous enemies on screen
MAX_ACTIVE_ENEMIES = 3

# Total enemies per level
TOTAL_ENEMIES = 20

# Player starting lives
PLAYER_LIVES = 10
