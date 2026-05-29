# =============================================================================
#  renderer.py — Battle City (AL2002 AI Lab)
#  Handles all Pygame drawing: menu, HUD, grid, tanks, bullets, overlays.
#
#  Architecture:
#    Renderer.__init__  — load fonts, pre-render static surfaces
#    draw_menu          — main menu screen (ghost background + UI panels)
#    draw_all           — in-game frame (grid → entities → HUD → effects)
#    draw_ui            — sidebar HUD panels (lives, level, queue, minimap…)
#    draw_*             — individual effect helpers (flash, banner, floats)
#
#  Color palette lives in constants.py — all C_* names imported from there.
# =============================================================================

import os
import math
import random
import pygame
from constants import *


# ─────────────────────────────────────────────────────────────────────────────
#  Ghost Tank  (menu background animation only — not a real game entity)
# ─────────────────────────────────────────────────────────────────────────────

class _GhostTank:
    """
    Lightweight struct for the faint animated tanks drawn behind the menu.
    Each ghost wanders the grid, fires ghost bullets, and destroys brick tiles
    to simulate a live match playing in the background.
    """

    def __init__(self, grid_w, grid_h):
        self.x   = random.randint(1, grid_w - 2)
        self.y   = random.randint(1, grid_h - 2)
        self.dir = random.choice([UP, DOWN, LEFT, RIGHT])
        # Cooldown before the ghost fires its next bullet (in ghost-ticks)
        self.fire_cd = random.randint(8, 24)

    def choose_dir(self, grid):
        """Pick a random passable direction; keep current dir most of the time."""
        if random.random() < 0.85:
            dx, dy = DIR_VEC[self.dir]
            nx, ny = self.x + dx, self.y + dy
            if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                if grid[ny][nx] not in (STEEL, WATER, EAGLE):
                    return  # Keep going straight
        # Otherwise turn
        options = list(DIR_VEC.keys())
        random.shuffle(options)
        for d in options:
            dx, dy = DIR_VEC[d]
            nx, ny = self.x + dx, self.y + dy
            if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                if grid[ny][nx] not in (STEEL, WATER, EAGLE):
                    self.dir = d
                    return


# ─────────────────────────────────────────────────────────────────────────────
#  Ghost Bullet  (menu background animation only)
# ─────────────────────────────────────────────────────────────────────────────

class _GhostBullet:
    """
    Travels across the ghost grid at 2× tank speed.
    On hitting a BRICK tile it destroys it (makes it EMPTY) and disappears.
    On hitting STEEL / WATER / boundary it simply disappears.
    """

    def __init__(self, x, y, direction):
        # Sub-tile position (float so we can move at 2× speed each ghost tick)
        self.fx  = float(x)
        self.fy  = float(y)
        self.dir = direction
        self.alive = True

    def step(self, ghost_grid):
        """Advance one ghost-tick (2 sub-tiles). Returns True if it hit something."""
        dx, dy = DIR_VEC[self.dir]
        for _ in range(2):          # 2× speed
            self.fx += dx
            self.fy += dy
            gx, gy = int(self.fx), int(self.fy)

            if not (0 <= gx < GRID_SIZE and 0 <= gy < GRID_SIZE):
                self.alive = False
                return True

            cell = ghost_grid[gy][gx]
            if cell == BRICK:
                ghost_grid[gy][gx] = EMPTY   # Wall destroyed!
                self.alive = False
                return True
            if cell in (STEEL, WATER):
                self.alive = False
                return True
        return False


# =============================================================================
#  Renderer
# =============================================================================

class Renderer:
    """
    Central rendering class.  One instance lives for the whole program.
    Call update() once per game tick, then draw_menu() or draw_all().
    """

    def __init__(self, screen):
        self.screen = screen
        self.tick   = 0            # Master frame counter

        # ── Font loading ──────────────────────────────────────────────────
        self._load_fonts()

        # ── Static pre-rendered surfaces ──────────────────────────────────
        self._build_sidebar_gradient()
        self._build_scanline_overlay()
        self._build_tile_surfaces()

        # ── Ghost-game state (menu background) ────────────────────────────
        self._init_ghost_world()

    # =========================================================================
    #  Initialisation helpers
    # =========================================================================

    def _load_fonts(self):
        """
        Try to load Orbitron (display) and Share Tech Mono (body) from
        assets/fonts/.  Fall back to the system monospace font if the TTF
        files are missing — the game still runs, just looks slightly different.
        """
        def _find(candidates):
            for p in candidates:
                if os.path.exists(p):
                    return p
            return None

        orb_path  = _find(["assets/fonts/Orbitron-Bold.ttf",
                            "assets\\fonts\\Orbitron-Bold.ttf"])
        stm_path  = _find(["assets/fonts/ShareTechMono-Regular.ttf",
                            "assets\\fonts\\ShareTechMono-Regular.ttf"])

        # Orbitron — titles and numeric readouts
        if orb_path:
            try:
                self.font_title = pygame.font.Font(orb_path, 48)
                self.font_lg    = pygame.font.Font(orb_path, 24)
                self.font_num   = pygame.font.Font(orb_path, 16)
            except Exception:
                orb_path = None
        if not orb_path:
            self.font_title = pygame.font.SysFont("monospace", 48, bold=True)
            self.font_lg    = pygame.font.SysFont("monospace", 24, bold=True)
            self.font_num   = pygame.font.SysFont("monospace", 16, bold=True)

        # Share Tech Mono — body / HUD labels
        if stm_path:
            try:
                self.font_sm = pygame.font.Font(stm_path, 13)
                self.font_md = pygame.font.Font(stm_path, 16)
            except Exception:
                stm_path = None
        if not stm_path:
            self.font_sm = pygame.font.SysFont("monospace", 13)
            self.font_md = pygame.font.SysFont("monospace", 16)

    def _build_sidebar_gradient(self):
        """
        Vertical gradient for the HUD sidebar background.
        Rendered once at startup and blitted every frame — zero runtime cost.
        """
        self.sidebar_gradient = pygame.Surface((280, SCREEN_H))
        for y in range(SCREEN_H):
            t = y / float(SCREEN_H)
            r = int(13 * (1 - t) + 8  * t)
            g = int(17 * (1 - t) + 12 * t)
            b = int(23 * (1 - t) + 16 * t)
            pygame.draw.line(self.sidebar_gradient, (r, g, b), (0, y), (280, y))

    def _build_scanline_overlay(self):
        """
        Horizontal scanlines drawn every 4 px at very low alpha.
        Gives the screen a CRT / tactical-monitor feel.
        """
        self.scanlines = pygame.Surface((900, 700), pygame.SRCALPHA)
        for y in range(0, 700, 4):
            pygame.draw.line(self.scanlines, (0, 0, 0, 18), (0, y), (900, y))

    def _build_tile_surfaces(self):
        """
        Pre-render one Surface per terrain type (plus water animation frames).
        Blitting a pre-rendered Surface is far cheaper than redrawing geometry
        every frame, so this pays off immediately on the 26×26 grid.
        """
        T = TILE_SIZE
        self.tiles = {}

        # Empty ───────────────────────────────────────────────────────────────
        s = pygame.Surface((T, T))
        s.fill(C_BG_MAIN)
        self.tiles[EMPTY] = s

        # Brick ───────────────────────────────────────────────────────────────
        s = pygame.Surface((T, T))
        s.fill((60, 35, 20))
        for row in range(3):
            for col in range(3):
                px = col * (T // 3)
                py = row * (T // 3)
                pygame.draw.rect(s, (75, 45, 28),
                                 (px + 1, py + 1, T // 3 - 2, T // 3 - 2))
        self.tiles[BRICK] = s

        # Steel ───────────────────────────────────────────────────────────────
        s = pygame.Surface((T, T))
        s.fill((50, 55, 65))
        pygame.draw.rect(s, (70, 75, 85), (2, 2, T - 4, T - 4))
        pygame.draw.line(s, (85, 90, 100), (2,     2),     (T - 4, 2    ), 2)
        pygame.draw.line(s, (85, 90, 100), (2,     2),     (2,     T - 4), 2)
        pygame.draw.line(s, (35, 40,  50), (T - 4, 2),     (T - 4, T - 4), 2)
        pygame.draw.line(s, (35, 40,  50), (2,     T - 4), (T - 4, T - 4), 2)
        self.tiles[STEEL] = s

        # Water — two animation frames ─────────────────────────────────────
        self.water_frames = []
        for frame in range(2):
            s = pygame.Surface((T, T))
            s.fill(C_WATER1)
            for i in range(0, T, 6):
                offset = (i + frame * 3) % T
                pygame.draw.line(s, C_WATER2,
                                 (offset, 0), (offset + T // 4, T), 2)
            self.water_frames.append(s)
        self.tiles[WATER] = self.water_frames[0]

        # Forest (transparent so the empty tile shows underneath) ──────────
        s = pygame.Surface((T, T), pygame.SRCALPHA)
        s.fill((0, 0, 0, 0))
        centres = [(T // 4, T // 4), (3 * T // 4, T // 4), (T // 2, T // 2),
                   (T // 4, 3 * T // 4), (3 * T // 4, 3 * T // 4)]
        for cx, cy in centres:
            pygame.draw.circle(s, C_FOREST, (cx, cy), T // 4)
        self.tiles[FOREST] = s

        # Eagle ───────────────────────────────────────────────────────────────
        s = pygame.Surface((T, T))
        s.fill(C_BG_MAIN)
        pts = [(T // 2, 2), (T - 4, T - 4), (T // 2, T - 8), (4, T - 4)]
        pygame.draw.polygon(s, C_EAGLE_FILL, pts)
        pygame.draw.polygon(s, C_EAGLE_EDGE, pts, 2)
        self.tiles[EAGLE] = s

        # Destroyed eagle ─────────────────────────────────────────────────
        s = pygame.Surface((T, T))
        s.fill(C_BG_MAIN)
        pygame.draw.polygon(s, (35, 40, 45), pts)
        self.tiles['DEAD_EAGLE'] = s

    # ─────────────────────────────────────────────────────────────────────────
    #  Ghost-world initialisation
    # ─────────────────────────────────────────────────────────────────────────

    def _init_ghost_world(self):
        """
        Set up everything needed for the animated ghost-game background that
        plays behind the main menu.

          ghost_grid    — independent 26×26 copy of a simple map (brick maze)
          ghost_tanks   — 5 wandering ghost tanks
          ghost_bullets — list of in-flight ghost bullets (filled at runtime)
          ghost_tick    — slow sub-tick counter (tanks update every 8 frames)

        The ghost grid is generated with a simple random brick-fill so we never
        need a real CSP map here — it just has to look plausible.
        """
        random.seed(42)      # Fixed seed → deterministic maze, no jitter on restart

        self.ghost_grid = [[EMPTY] * GRID_SIZE for _ in range(GRID_SIZE)]

        # Scatter brick and a few steel tiles
        for gy in range(GRID_SIZE):
            for gx in range(GRID_SIZE):
                r = random.random()
                if r < 0.35:
                    self.ghost_grid[gy][gx] = BRICK
                elif r < 0.42:
                    self.ghost_grid[gy][gx] = STEEL
                elif r < 0.47:
                    self.ghost_grid[gy][gx] = WATER

        # Keep spawn rows clear so tanks have room to move
        for gx in range(GRID_SIZE):
            self.ghost_grid[0][gx]  = EMPTY
            self.ghost_grid[25][gx] = EMPTY
        for gy in range(GRID_SIZE):
            self.ghost_grid[gy][0]  = EMPTY
            self.ghost_grid[gy][25] = EMPTY

        # Eagle tile (do not destroy it)
        self.ghost_grid[EAGLE_Y][EAGLE_X] = EAGLE

        # Spawn ghost tanks
        self.ghost_tanks   = [_GhostTank(GRID_SIZE, GRID_SIZE) for _ in range(5)]
        self.ghost_bullets = []
        self.ghost_tick    = 0          # Incremented every real frame

        # Pre-render the vignette surface (dark radial fade from edges inward)
        self._build_vignette()

        # Pre-render the ghost tile grid surface (only redrawn when a brick
        # is destroyed — updated via _redraw_ghost_tile)
        self._build_ghost_grid_surface()

    def _build_vignette(self):
        """
        Radial vignette: pure black at the four corners/edges, fully
        transparent at the center.  Drawn above the ghost layer to give
        depth and focus the eye toward the center of the screen.
        """
        W, H = 900, 700
        self.vignette = pygame.Surface((W, H), pygame.SRCALPHA)
        cx, cy = W // 2, H // 2
        max_d  = math.sqrt(cx ** 2 + cy ** 2)

        # Iterate at 4-pixel steps for speed (it's just a startup cost anyway)
        for vy in range(0, H, 4):
            for vx in range(0, W, 4):
                d = math.sqrt((vx - cx) ** 2 + (vy - cy) ** 2)
                # Alpha ramps from 0 (center) to 200 (corners)
                alpha = int(200 * (d / max_d) ** 1.6)
                alpha = min(alpha, 200)
                pygame.draw.rect(self.vignette, (0, 0, 0, alpha), (vx, vy, 4, 4))

    def _build_ghost_grid_surface(self):
        """
        Render the entire ghost grid to a single Surface once.
        Tiles use extremely dark colors so they are barely visible behind
        the menu UI — the effect is "frosted glass" rather than a full game.
        """
        W = GRID_SIZE * TILE_SIZE
        self.ghost_surf = pygame.Surface((W, SCREEN_H))
        self.ghost_surf.fill(C_BG_MAIN)

        # Muted tile colors for the ghost layer
        self._ghost_colors = {
            EMPTY:  C_BG_MAIN,          # #0a0c0f — invisible
            BRICK:  (26, 18,  8),        # barely-visible brown
            STEEL:  (14, 20,  24),       # barely-visible steel
            WATER:  ( 8, 14,  20),       # barely-visible blue
            FOREST: (10, 18,  10),       # barely-visible green
            EAGLE:  C_BG_MAIN,           # hide eagle in ghost layer
        }

        T = TILE_SIZE
        for gy in range(GRID_SIZE):
            for gx in range(GRID_SIZE):
                col = self._ghost_colors.get(self.ghost_grid[gy][gx], C_BG_MAIN)
                pygame.draw.rect(self.ghost_surf, col, (gx * T, gy * T, T - 1, T - 1))

    def _redraw_ghost_tile(self, gx, gy):
        """
        Patch a single tile on the cached ghost surface after it changes
        (e.g. a brick was destroyed by a ghost bullet).
        Much cheaper than rebuilding the whole surface.
        """
        T   = TILE_SIZE
        col = self._ghost_colors.get(self.ghost_grid[gy][gx], C_BG_MAIN)
        pygame.draw.rect(self.ghost_surf, col, (gx * T, gy * T, T - 1, T - 1))

    # =========================================================================
    #  Per-frame update
    # =========================================================================

    def update(self):
        """Call once per game loop iteration before any draw_* call."""
        self.tick += 1
        self._update_ghost_world()

    # ─────────────────────────────────────────────────────────────────────────
    #  Ghost-world tick logic
    # ─────────────────────────────────────────────────────────────────────────

    def _update_ghost_world(self):
        """
        Runs the ghost-game simulation at a slower cadence than the real game.
        Tanks move every 8 frames; bullets move every frame (they are faster).
        This keeps the background lively without being distracting.
        """
        T = TILE_SIZE

        # ── Bullet step (every real frame) ───────────────────────────────
        surviving = []
        for b in self.ghost_bullets:
            hit = b.step(self.ghost_grid)
            if hit:
                # If it destroyed a brick, patch the cached surface
                gx, gy = int(b.fx), int(b.fy)
                if 0 <= gx < GRID_SIZE and 0 <= gy < GRID_SIZE:
                    self._redraw_ghost_tile(gx, gy)
            if b.alive:
                surviving.append(b)
        self.ghost_bullets = surviving

        # ── Tank step (every 8 frames = slower wander) ───────────────────
        self.ghost_tick += 1
        if self.ghost_tick % 8 != 0:
            return

        for tank in self.ghost_tanks:
            tank.choose_dir(self.ghost_grid)
            dx, dy = DIR_VEC[tank.dir]
            nx, ny = tank.x + dx, tank.y + dy

            if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                cell = self.ghost_grid[ny][nx]
                if cell == EMPTY or cell == FOREST:
                    tank.x, tank.y = nx, ny
                elif cell == BRICK:
                    # Shoot it instead of walking through
                    self.ghost_bullets.append(_GhostBullet(tank.x, tank.y, tank.dir))
                    tank.fire_cd = 20
                # STEEL / WATER / EAGLE → blocked, pick new dir next tick

            # Periodic random shots (not triggered by walls)
            tank.fire_cd -= 1
            if tank.fire_cd <= 0:
                self.ghost_bullets.append(_GhostBullet(tank.x, tank.y, tank.dir))
                tank.fire_cd = random.randint(16, 40)

    # =========================================================================
    #  Main menu
    # =========================================================================

    def draw_menu(self, state):
        """
        Render the title screen:
          1. Ghost-game background (animated, very faint)
          2. Vignette + scanline overlays
          3. Menu UI panels (title, tank cards, level list, controls, blink)
        """
        W, H = 900, 700
        cx   = W // 2

        # ── Layer 0: ghost tile grid ──────────────────────────────────────
        self.screen.blit(self.ghost_surf, (0, 0))

        # ── Layer 1: ghost tanks ──────────────────────────────────────────
        T = TILE_SIZE
        for tank in self.ghost_tanks:
            self._draw_ghost_tank(tank, T)

        # ── Layer 2: ghost bullets ────────────────────────────────────────
        for b in self.ghost_bullets:
            bx = int(b.fx * T + T // 2)
            by = int(b.fy * T + T // 2)
            # 2×6 px rectangle oriented to direction of travel
            dx, dy = DIR_VEC[b.dir]
            if dx != 0:
                rect = (bx - 3, by - 1, 6, 2)
            else:
                rect = (bx - 1, by - 3, 2, 6)
            pygame.draw.rect(self.screen, (255, 255, 255, 25), rect)

        # ── Layer 3: vignette + scanlines ────────────────────────────────
        self.screen.blit(self.vignette,  (0, 0))
        self.screen.blit(self.scanlines, (0, 0))

        # ── Layer 4: corner bracket decorations ──────────────────────────
        arm = 18
        col = C_TEXT_MUTED
        for (start, end) in [
            # Top-left
            ((12, 12), (12 + arm, 12)),  ((12, 12), (12, 12 + arm)),
            # Top-right
            ((W-12, 12), (W-12-arm, 12)), ((W-12, 12), (W-12, 12+arm)),
            # Bottom-left
            ((12, H-12), (12+arm, H-12)), ((12, H-12), (12, H-12-arm)),
            # Bottom-right
            ((W-12, H-12), (W-12-arm, H-12)), ((W-12, H-12), (W-12, H-12-arm)),
        ]:
            pygame.draw.line(self.screen, col, start, end, 2)

        # ── Title ─────────────────────────────────────────────────────────
        title = self.font_title.render("BATTLE CITY", True, C_TITLE)
        self.screen.blit(title, (cx - title.get_width() // 2, 70))

        sub = self.font_md.render("AL2002 Artificial Intelligence Lab", True, C_TEXT_SECONDARY)
        self.screen.blit(sub, (cx - sub.get_width() // 2, 130))

        # thin separator
        pygame.draw.line(self.screen, C_BORDER,
                         (cx - 220, 158), (cx + 220, 158), 1)

        # ── Tank type cards — 2×2 grid ────────────────────────────────────
        cards = [
            ("Basic Tank",  "Simple Reflex + BFS",      C_TANK_BASIC),
            ("Fast Tank",   "Goal-Based + Greedy BFS",  C_TANK_FAST),
            ("Armor Tank",  "Model-Based + A* Search",  C_TANK_ARMOR),
            ("Boss Tank",   "Adversarial + Minimax+AB", C_TANK_BOSS),
        ]
        card_w, card_h = 310, 52
        gap_x, gap_y   = 24, 10
        grid_left = cx - (card_w * 2 + gap_x) // 2
        grid_top  = 172

        for i, (name, ai_type, dot_col) in enumerate(cards):
            row   = i // 2
            col_i = i  % 2
            x = grid_left + col_i * (card_w + gap_x)
            y = grid_top  + row   * (card_h + gap_y)

            # Card background + border
            pygame.draw.rect(self.screen, C_BG_PANEL, (x, y, card_w, card_h), border_radius=4)
            pygame.draw.rect(self.screen, C_BORDER,   (x, y, card_w, card_h), 1, border_radius=4)

            # Colored identity dot
            pygame.draw.circle(self.screen, dot_col, (x + 18, y + card_h // 2), 6)

            # Name + algorithm lines
            self.screen.blit(self.font_md.render(name,    True, C_TEXT_PRIMARY),
                             (x + 34, y + 7))
            self.screen.blit(self.font_sm.render(ai_type, True, C_TEXT_SECONDARY),
                             (x + 34, y + 29))

        # ── Level list ────────────────────────────────────────────────────
        levels_top = grid_top + 2 * (card_h + gap_y) + 24
        lvl_info = [
            ("01", "Brick Maze",     "BFS tanks"),
            ("02", "Steel Fortress", "A* tanks"),
            ("03", "Tank Commander", "Boss / Minimax"),
        ]
        for i, (num, name, desc) in enumerate(lvl_info):
            y = levels_top + i * 26
            self.screen.blit(self.font_num.render(num,  True, C_TEXT_MUTED),
                             (cx - 200, y))
            self.screen.blit(self.font_sm.render("—",   True, C_BORDER_ACCENT),
                             (cx - 178, y + 2))
            self.screen.blit(self.font_sm.render(f"{name}  ({desc})", True, C_TEXT_PRIMARY),
                             (cx - 162, y + 2))

        # ── Controls reminder ─────────────────────────────────────────────
        ctrl_y = levels_top + 3 * 26 + 16
        ctrl   = self.font_sm.render(
            "WASD / Arrows: Move   SPACE: Shoot   ESC: Pause",
            True, C_TEXT_MUTED
        )
        self.screen.blit(ctrl, (cx - ctrl.get_width() // 2, ctrl_y))

        # ── Blinking "PRESS ENTER" (500 ms period) ────────────────────────
        if (pygame.time.get_ticks() // 500) % 2 == 0:
            enter = self.font_lg.render("[ PRESS ENTER TO START ]", True, C_TEXT_PRIMARY)
            self.screen.blit(enter, (cx - enter.get_width() // 2, ctrl_y + 46))

        pygame.display.flip()

    # ─────────────────────────────────────────────────────────────────────────
    #  Ghost tank rendering (menu only)
    # ─────────────────────────────────────────────────────────────────────────

    def _draw_ghost_tank(self, tank, T):
        """
        Draw a single ghost tank at extremely low opacity.
        Uses a temporary SRCALPHA surface so we can set per-surface alpha
        without affecting the rest of the screen.
        """
        size = T - 4
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        # Ghost body — white silhouette, barely visible
        pygame.draw.rect(surf, (255, 255, 255, 16), (0, 0, size, size), border_radius=2)
        # Direction indicator nub
        dx, dy = DIR_VEC[tank.dir]
        nub_cx = size // 2 + dx * (size // 4)
        nub_cy = size // 2 + dy * (size // 4)
        pygame.draw.rect(surf, (255, 255, 255, 22),
                         (nub_cx - 2, nub_cy - 2, 4, 4))

        px = tank.x * T + 2
        py = tank.y * T + 2
        self.screen.blit(surf, (px, py))

    # =========================================================================
    #  In-game main draw entry-point
    # =========================================================================

    def draw_all(self, state):
        """
        Full in-game frame render.  Call order matters — later draws appear
        on top of earlier ones:

          Background fill → grid → bullets → enemies → player
          → floating texts → damage flash → level banner → HUD sidebar
        """
        self.screen.fill(C_BG_MAIN)
        self.draw_grid(state['grid'], state.get('eagle_alive', True))
        self.draw_bullets(state.get('bullets', []))
        self.draw_enemies(state.get('enemies', []))
        self.draw_player(state.get('player'))

        self.draw_floating_texts(state)
        self.draw_damage_flash(state)
        self.draw_level_banner(state)

        self.draw_ui(state)
        pygame.display.flip()

    # =========================================================================
    #  Grid / map
    # =========================================================================

    def draw_grid(self, grid, eagle_alive=True):
        """
        Blit every tile from the pre-rendered tile surfaces.
        Water alternates between two animation frames every 15 ticks.
        Forest tiles are layered on top of the empty tile (they are transparent).
        """
        T           = TILE_SIZE
        water_surf  = self.water_frames[(self.tick // 15) % 2]

        for gy in range(GRID_SIZE):
            for gx in range(GRID_SIZE):
                px, py = gx * T, gy * T
                cell   = grid[gy][gx]

                if cell == WATER:
                    self.screen.blit(water_surf, (px, py))
                elif cell == FOREST:
                    # Empty base first, then transparent forest on top
                    self.screen.blit(self.tiles[EMPTY],  (px, py))
                    self.screen.blit(self.tiles[FOREST], (px, py))
                elif cell == EAGLE:
                    key = EAGLE if eagle_alive else 'DEAD_EAGLE'
                    self.screen.blit(self.tiles[key], (px, py))
                elif cell in self.tiles:
                    self.screen.blit(self.tiles[cell], (px, py))

        # Border around the play area
        pygame.draw.rect(self.screen, C_BORDER,
                         (0, 0, GRID_SIZE * T, GRID_SIZE * T), 2)

    # =========================================================================
    #  Tank drawing helpers
    # =========================================================================

    def _draw_tank(self, cx, cy, T, direction, color, border=None):
        """
        Shared tank renderer used by both player and enemy draw methods.
        Draws:  border box → body box → turret barrel → center dot
        """
        if border is None:
            border = tuple(min(c + 30, 255) for c in color)
        half = T // 2 - 2

        # Outer border rect
        pygame.draw.rect(self.screen, border,
                         (cx - half - 1, cy - half - 1,
                          half * 2 + 2,  half * 2 + 2))
        # Inner body rect
        pygame.draw.rect(self.screen, color,
                         (cx - half, cy - half, half * 2, half * 2))

        # Turret barrel — points in the tank's current facing direction
        blen     = T // 2
        dx, dy   = DIR_VEC[direction]
        ex, ey   = cx + dx * blen, cy + dy * blen
        pygame.draw.line(self.screen, border,         (cx, cy), (ex, ey), 5)
        pygame.draw.line(self.screen, (110, 125, 140),(cx, cy), (ex, ey), 3)

        # Center pivot dot
        pygame.draw.circle(self.screen, C_TEXT_PRIMARY, (cx, cy), 3)

    def draw_player(self, player):
        """
        Render the player tank.
        Skips every other 4-tick window when the invincibility timer is active
        to produce the classic "flashing" effect.
        """
        if player is None or not player.alive:
            return

        if player.invincible > 0 and (self.tick // 4) % 2 == 0:
            return   # Flashing frame — skip draw

        T  = TILE_SIZE
        px = player.x * T + T // 2
        py = player.y * T + T // 2
        self._draw_tank(px, py, T, player.dir,
                        color=C_TANK_BASIC, border=(90, 145, 195))

    def draw_enemies(self, enemies):
        """
        Render all active enemy tanks.

        Armor tanks change color across four damage stages to show HP loss.
        Armor tanks also render small HP pips below their body.
        Boss tanks render a HP bar above their body.
        """
        T = TILE_SIZE

        # Base colors per tank type
        COLORS = {
            'basic': (C_TANK_BASIC, (90,  145, 195)),
            'fast':  (C_TANK_FAST,  (195, 110, 110)),
            'armor': (C_TANK_ARMOR, (110, 165, 110)),
            'boss':  (C_TANK_BOSS,  (160, 130, 195)),
        }

        # Armor damage stages — color shifts from green → yellow-ish → red-ish
        ARMOR_STAGES = [
            (C_TANK_ARMOR,   (110, 165, 110)),
            ((80, 120, 110), (100, 145, 135)),
            ((100, 110, 80), (125, 135, 100)),
            ((130, 90,  80), (155, 110, 100)),
        ]

        for e in enemies:
            if not e.alive:
                continue

            px = e.x * T + T // 2
            py = e.y * T + T // 2
            col, border = COLORS.get(e.tank_type, (C_TANK_BASIC, (90, 145, 195)))

            # Armor — override color based on hit count
            if e.tank_type == 'armor':
                hits      = getattr(e, 'hit_count', 0)
                col, border = ARMOR_STAGES[min(hits, 3)]

            self._draw_tank(px, py, T, e.dir, col, border)

            # HP pips (small squares under armor tanks)
            if e.tank_type == 'armor' and e.hp > 1:
                for i in range(e.hp):
                    pygame.draw.rect(self.screen, C_PIP_ALIVE,
                                     (e.x * T + 2 + i * 5, e.y * T + T - 5, 4, 4))

            # HP bar above boss
            if e.tank_type == 'boss':
                bar_x = e.x * T
                bar_y = e.y * T - 6
                bar_w = T
                ratio = e.hp / e.max_hp
                pygame.draw.rect(self.screen, C_TANK_FAST,  (bar_x, bar_y, bar_w, 4))
                pygame.draw.rect(self.screen, C_TANK_ARMOR, (bar_x, bar_y, int(bar_w * ratio), 4))

    # =========================================================================
    #  Bullets
    # =========================================================================

    def draw_bullets(self, bullets):
        """
        Render all in-flight bullets as a circle (outer) + white core (inner).
        Color depends on who fired:  player=blue-ish | enemy=red | boss=purple.
        """
        T = TILE_SIZE
        for b in bullets:
            if not b.alive:
                continue
            bx = int(b.x * T + T // 2)
            by = int(b.y * T + T // 2)

            if b.owner == 'player':
                outer = C_PIP_ALIVE
            elif b.owner == 'boss':
                outer = C_TANK_BOSS
            else:
                outer = C_TANK_FAST

            pygame.draw.circle(self.screen, outer,         (bx, by), 4)
            pygame.draw.circle(self.screen, C_TEXT_PRIMARY,(bx, by), 2)

    # =========================================================================
    #  HUD sidebar
    # =========================================================================

    def draw_ui(self, state):
        """
        Render the right-hand HUD sidebar.

        Layout (top → bottom):
          Title block → LIVES panel → LEVEL panel → KILLS panel →
          QUEUE panel → active-enemy icons → minimap →
          controls → AI module info → boss stats (level 3 only) →
          status bar → FPS counter
        """
        T         = TILE_SIZE
        sidebar_x = GRID_SIZE * T
        sidebar_w = 900 - sidebar_x
        ux        = sidebar_x + 14
        uy        = 12
        panel_w   = sidebar_w - 28
        player    = state.get('player')

        # ── Sidebar background gradient ───────────────────────────────────
        self.screen.blit(self.sidebar_gradient, (sidebar_x, 0))
        pygame.draw.line(self.screen, C_BORDER,
                         (sidebar_x, 0), (sidebar_x, SCREEN_H), 2)

        # ── Panel drawing helper ──────────────────────────────────────────
        def draw_panel(label, y, h, content_func):
            """
            Bordered stat panel with a muted label at the top-left.
            content_func(cx, cy) is called to draw the panel's body.
            """
            pygame.draw.rect(self.screen, C_BG_PANEL, (ux, y, panel_w, h))
            pygame.draw.rect(self.screen, C_BORDER,   (ux, y, panel_w, h), 1)
            lbl = self.font_sm.render(label, True, C_TEXT_SECONDARY)
            self.screen.blit(lbl, (ux + 8, y + 6))
            content_func(ux + 8, y + 6 + lbl.get_height() + 4)

        # ── Title block ───────────────────────────────────────────────────
        self.screen.blit(
            self.font_md.render("BATTLE CITY", True, C_TEXT_PRIMARY),
            (ux + 4, uy)
        )
        self.screen.blit(
            self.font_sm.render("AL2002 AI Lab", True, C_TEXT_MUTED),
            (ux + 4, uy + 20)
        )
        uy += 44
        pygame.draw.line(self.screen, C_BORDER, (ux, uy), (ux + panel_w, uy))
        uy += 8

        # ── LIVES panel ───────────────────────────────────────────────────
        def draw_lives(cx, cy):
            lives = player.lives if player else 0
            for idx in range(10):
                col = C_PIP_ALIVE if idx < lives else C_BORDER
                pygame.draw.rect(self.screen, col, (cx + idx * 14, cy, 10, 10))
            if lives > 10:
                self.screen.blit(
                    self.font_sm.render(f"+{lives - 10}", True, C_TEXT_PRIMARY),
                    (cx + 10 * 14 + 4, cy - 2)
                )

        draw_panel("LIVES", uy, 50, draw_lives)
        uy += 56

        # ── LEVEL panel ───────────────────────────────────────────────────
        def draw_level(cx, cy):
            lvl       = state.get('level', 1)
            lvl_names = {1: "Brick Maze", 2: "Steel Fortress", 3: "Boss Battle"}
            val  = self.font_md.render(f"{lvl:02d}", True, C_TEXT_PRIMARY)
            name = self.font_sm.render(lvl_names.get(lvl, "?"), True, C_TEXT_SECONDARY)
            self.screen.blit(val,  (cx, cy - 2))
            self.screen.blit(name, (cx + val.get_width() + 8, cy))

        draw_panel("LEVEL", uy, 46, draw_level)
        uy += 52

        # ── KILLS panel ───────────────────────────────────────────────────
        def draw_kills(cx, cy):
            self.screen.blit(
                self.font_md.render(str(state.get('kills', 0)), True, C_TEXT_PRIMARY),
                (cx, cy - 2)
            )

        draw_panel("KILLS", uy, 42, draw_kills)
        uy += 48

        # ── QUEUE panel — colored dots per remaining enemy type ────────────
        def draw_queue(cx, cy):
            pool      = state.get('enemy_pool_list', [])
            idx       = state.get('spawn_queue_idx', 0)
            remaining = pool[idx:]
            DOT, GAP  = 10, 4
            cols_per_row = (panel_w - 16) // (DOT + GAP)
            for i, ttype in enumerate(remaining):
                col = {
                    'basic': C_TANK_BASIC, 'fast':  C_TANK_FAST,
                    'armor': C_TANK_ARMOR, 'boss':  C_TANK_BOSS,
                }.get(ttype, C_TANK_BASIC)
                pygame.draw.rect(
                    self.screen, col,
                    (cx + (i % cols_per_row) * (DOT + GAP),
                     cy + (i // cols_per_row) * (DOT + GAP),
                     DOT, DOT)
                )

        n_remaining  = len(state.get('enemy_pool_list', [])) - state.get('spawn_queue_idx', 0)
        queue_rows   = max(1, (n_remaining + 15) // 16)
        queue_h      = 26 + queue_rows * 14
        draw_panel("QUEUE", uy, queue_h, draw_queue)
        uy += queue_h + 6

        pygame.draw.line(self.screen, C_BORDER, (ux, uy), (ux + panel_w, uy))
        uy += 6

        # ── Active enemy icons ────────────────────────────────────────────
        self.screen.blit(
            self.font_sm.render("ACTIVE ENEMIES", True, C_TEXT_SECONDARY),
            (ux + 4, uy)
        )
        uy += 18
        active = state.get('enemies', [])
        if not active:
            self.screen.blit(
                self.font_sm.render("None", True, C_TEXT_MUTED), (ux + 4, uy)
            )
            uy += 18
        else:
            LABELS = {'basic': 'B', 'fast': 'F', 'armor': 'A', 'boss': '!'}
            COLS   = {'basic': C_TANK_BASIC, 'fast': C_TANK_FAST,
                      'armor': C_TANK_ARMOR, 'boss': C_TANK_BOSS}
            for i, e in enumerate(active):
                col  = COLS.get(e.tank_type, C_TANK_BASIC)
                ix   = ux + 4 + (i % 8) * 28
                iy   = uy + (i // 8) * 20
                pygame.draw.rect(self.screen, col, (ix, iy, 16, 16), border_radius=3)
                lbl  = self.font_sm.render(LABELS.get(e.tank_type, '?'), True, C_BG_MAIN)
                self.screen.blit(lbl, (ix + (16 - lbl.get_width())  // 2,
                                       iy + (16 - lbl.get_height()) // 2))
            uy += ((len(active) - 1) // 8 + 1) * 20 + 8

        pygame.draw.line(self.screen, C_BORDER, (ux, uy), (ux + panel_w, uy))
        uy += 6

        # ── Minimap — 8×8 downsampled view of the real grid ──────────────
        MINI_COLORS = {
            EMPTY: C_BG_DEEP,    BRICK:  (55, 35, 22),
            STEEL: (55, 60, 70), WATER:  (20, 45, 80),
            FOREST:(25, 55, 30), EAGLE:  C_EAGLE_FILL,
        }

        def draw_minimap(cx, cy):
            grid = state.get('grid')
            if not grid:
                return
            tw   = (panel_w - 16) // 8
            step = max(1, GRID_SIZE // 8)

            for my in range(8):
                for mx in range(8):
                    gx = min(mx * step, GRID_SIZE - 1)
                    gy = min(my * step, GRID_SIZE - 1)
                    col = MINI_COLORS.get(grid[gy][gx], C_BG_DEEP)
                    pygame.draw.rect(self.screen, col,
                                     (cx + mx * tw, cy + my * tw, tw - 1, tw - 1))

            # Player pip
            if player and player.alive:
                pmx = max(0, min(int(player.x / GRID_SIZE * 8), 7))
                pmy = max(0, min(int(player.y / GRID_SIZE * 8), 7))
                pygame.draw.rect(self.screen, C_PIP_ALIVE,
                                 (cx + pmx * tw + 2, cy + pmy * tw + 2, tw - 5, tw - 5))

            # Enemy pips
            for e in state.get('enemies', []):
                if not e.alive:
                    continue
                emx = max(0, min(int(e.x / GRID_SIZE * 8), 7))
                emy = max(0, min(int(e.y / GRID_SIZE * 8), 7))
                ecol = {'basic': C_TANK_BASIC, 'fast': C_TANK_FAST,
                        'armor': C_TANK_ARMOR, 'boss': C_TANK_BOSS}.get(e.tank_type, C_TANK_BASIC)
                pygame.draw.rect(self.screen, ecol,
                                 (cx + emx * tw + 3, cy + emy * tw + 3, tw - 7, tw - 7))

        mm_tw   = (panel_w - 16) // 8
        mm_h    = 26 + 8 * mm_tw
        draw_panel("MINIMAP", uy, mm_h, draw_minimap)
        uy += mm_h + 6

        pygame.draw.line(self.screen, C_BORDER, (ux, uy), (ux + panel_w, uy))
        uy += 6

        # ── Controls ──────────────────────────────────────────────────────
        self.screen.blit(
            self.font_sm.render("CONTROLS", True, C_TEXT_SECONDARY),
            (ux + 4, uy)
        )
        uy += 18

        def draw_key(text, x, y, w=None):
            """Keyboard-key styled rectangle with rounded corners."""
            surf = self.font_sm.render(text, True, C_TEXT_PRIMARY)
            kw   = w if w else surf.get_width() + 12
            kh   = surf.get_height() + 8
            pygame.draw.rect(self.screen, C_BG_PANEL,      (x, y, kw, kh), border_radius=3)
            pygame.draw.rect(self.screen, C_BORDER_ACCENT, (x, y, kw, kh), 1, border_radius=3)
            self.screen.blit(surf, (x + (kw - surf.get_width())  // 2,
                                    y + (kh - surf.get_height()) // 2))
            return kw, kh

        kw, kh = draw_key("W", ux + 4, uy)
        self.screen.blit(self.font_sm.render("Move",  True, C_TEXT_MUTED),
                         (ux + 4 + kw + 6, uy + 2))
        uy += kh + 4

        kw_a, _ = draw_key("A", ux + 4, uy)
        kw_s, _ = draw_key("S", ux + 4 + kw_a + 4, uy)
        draw_key("D", ux + 4 + kw_a + 4 + kw_s + 4, uy)
        uy += kh + 6

        kw, kh = draw_key("SPACE", ux + 4, uy)
        self.screen.blit(self.font_sm.render("Shoot", True, C_TEXT_MUTED),
                         (ux + 4 + kw + 6, uy + 2))
        uy += kh + 4

        kw, kh = draw_key("ESC", ux + 4, uy)
        self.screen.blit(self.font_sm.render("Pause", True, C_TEXT_MUTED),
                         (ux + 4 + kw + 6, uy + 2))
        uy += kh + 6

        pygame.draw.line(self.screen, C_BORDER, (ux, uy), (ux + panel_w, uy))
        uy += 6

        # ── AI module labels ──────────────────────────────────────────────
        level      = state.get('level', 1)
        level_names= {1: "Brick Maze", 2: "Steel Fortress", 3: "Boss Battle"}
        self.screen.blit(
            self.font_sm.render(f"MAP: {level_names.get(level, '?')}", True, C_TEXT_SECONDARY),
            (ux + 4, uy)
        )
        uy += 16
        self.screen.blit(
            self.font_sm.render("AI MODULES:", True, C_TEXT_SECONDARY),
            (ux + 4, uy)
        )
        uy += 15

        ai_lines = [
            ("A: CSP Map Gen",   C_TEXT_MUTED),
            ("B: BFS/Greedy/A*", C_TEXT_MUTED),
        ]
        if level == 3:
            ai_lines.append(("C: Minimax+AB", C_TANK_BOSS))
        for txt, col in ai_lines:
            self.screen.blit(self.font_sm.render(txt, True, col), (ux + 4, uy))
            uy += 14

        # ── Boss phase stats (level 3 only) ───────────────────────────────
        boss_list = [e for e in state.get('enemies', []) if e.tank_type == 'boss']
        if boss_list:
            boss = boss_list[0]
            uy  += 4
            pygame.draw.line(self.screen, C_TANK_BOSS, (ux, uy), (ux + panel_w, uy))
            uy  += 6
            self.screen.blit(
                self.font_sm.render("BOSS STATS", True, C_TANK_BOSS),
                (ux + 4, uy)
            )
            uy += 16
            stats = [
                (f"HP:    {boss.hp}/{boss.max_hp}", C_TEXT_PRIMARY),
                (f"Phase: {boss.phase}",            C_TEXT_PRIMARY),
                (f"Depth: {boss.depth}",            C_TEXT_PRIMARY),
                ("Nodes (no prune):",               C_TEXT_SECONDARY),
                (f"  {boss.last_nodes_without}",    C_TANK_FAST),
                ("Nodes (AB prune):",               C_TEXT_SECONDARY),
                (f"  {boss.last_nodes_with}",       C_TANK_ARMOR),
                (f"Speedup: {boss.speedup_ratio:.1f}x", C_PIP_ALIVE),
            ]
            for txt, col in stats:
                self.screen.blit(self.font_sm.render(txt, True, col), (ux + 4, uy))
                uy += 14

        # ── Bottom status message (paused, etc.) ─────────────────────────
        status = state.get('status_msg', '')
        if status:
            pygame.draw.rect(self.screen, C_BG_DEEP,
                             (0, GRID_PIXEL + 2, GRID_PIXEL, 40))
            surf = self.font_md.render(status, True, C_TEXT_PRIMARY)
            self.screen.blit(surf, (GRID_PIXEL // 2 - surf.get_width() // 2,
                                    GRID_PIXEL + 10))

        # ── FPS counter ───────────────────────────────────────────────────
        fps_surf = self.font_sm.render(f"FPS: {state.get('fps', 0)}", True, C_FPS)
        self.screen.blit(fps_surf, (900 - fps_surf.get_width()  - 12,
                                    SCREEN_H - fps_surf.get_height() - 8))

    # =========================================================================
    #  In-game effects
    # =========================================================================

    def draw_damage_flash(self, state):
        """
        Red vignette on the play-area edges when the player is hit.
        Alpha scales linearly with the remaining hit_flash_timer so it
        fades out smoothly rather than cutting off.
        """
        hit_timer = state.get('hit_flash_timer', 0)
        if hit_timer <= 0:
            return

        max_alpha = int(100 * (hit_timer / 9.0))
        vignette  = pygame.Surface((GRID_PIXEL, GRID_PIXEL), pygame.SRCALPHA)
        for i in range(15):
            alpha = int(max_alpha * (1 - i / 15.0))
            if alpha > 0:
                pygame.draw.rect(vignette, (140, 50, 50, alpha),
                                 (i, i, GRID_PIXEL - 2 * i, GRID_PIXEL - 2 * i), 1)
        self.screen.blit(vignette, (0, 0))

    def draw_level_banner(self, state):
        """
        Level-start banner that slides in from the top, holds center-screen,
        then slides back out.  Timer phases:  105-75 = slide in │ 75-30 = hold
        │ 30-0 = slide out.
        """
        banner_timer = state.get('level_banner_timer', 0)
        if banner_timer <= 0:
            return

        level      = state.get('level', 1)
        names      = {1: "BRICK MAZE", 2: "STEEL FORTRESS", 3: "BOSS BATTLE"}
        text       = f"LEVEL {level} — {names.get(level, 'UNKNOWN')}"
        target_y   = GRID_PIXEL // 2 - 40
        off_screen = -90

        if banner_timer >= 75:
            t = (105 - banner_timer) / 30.0
            y = off_screen + t * (target_y - off_screen)
        elif banner_timer >= 30:
            y = target_y
        else:
            t = (30 - banner_timer) / 30.0
            y = target_y - t * (target_y - off_screen)

        surf = pygame.Surface((GRID_PIXEL, 80), pygame.SRCALPHA)
        surf.fill((10, 14, 20, 220))
        pygame.draw.line(surf, C_BORDER_ACCENT, (0,          0),  (GRID_PIXEL, 0),  3)
        pygame.draw.line(surf, C_BORDER_ACCENT, (0,         77),  (GRID_PIXEL, 77), 3)

        txt = self.font_md.render(text, True, C_TEXT_PRIMARY)
        surf.blit(txt, (GRID_PIXEL // 2 - txt.get_width() // 2,
                        40 - txt.get_height() // 2))
        self.screen.blit(surf, (0, int(y)))

    def draw_floating_texts(self, state):
        """
        "+1" kill-notification text that rises and fades at the destroy location.
        Each floating_text dict needs: x, y, timer, max_timer.
        """
        T = TILE_SIZE
        for ft in state.get('floating_texts', []):
            t     = (ft['max_timer'] - ft['timer']) / float(ft['max_timer'])
            rise  = t * 25.0
            alpha = int(255 * (ft['timer'] / float(ft['max_timer'])))

            text  = self.font_md.render("+1", True, C_PIP_ALIVE)
            temp  = pygame.Surface(text.get_size(), pygame.SRCALPHA)
            temp.blit(text, (0, 0))
            temp.set_alpha(alpha)

            px = int(ft['x'] * T + T // 2)
            py = int(ft['y'] * T + T // 2)
            self.screen.blit(temp, (px - temp.get_width()  // 2,
                                    py - int(rise) - temp.get_height() // 2))

    # =========================================================================
    #  Full-screen overlay (win / lose / pause)
    # =========================================================================

    def draw_overlay(self, title, subtitle='', color=C_TEXT_PRIMARY):
        """
        Translucent dark overlay covering the play area only.
        Used for WIN, GAME OVER, and PAUSE screens.
        """
        overlay = pygame.Surface((GRID_PIXEL, GRID_PIXEL), pygame.SRCALPHA)
        overlay.fill((8, 10, 14, 180))
        self.screen.blit(overlay, (0, 0))

        cy   = GRID_PIXEL // 2 - 40
        surf = self.font_title.render(title, True, color)
        self.screen.blit(surf, (GRID_PIXEL // 2 - surf.get_width() // 2, cy))

        if subtitle:
            sub = self.font_md.render(subtitle, True, C_TEXT_SECONDARY)
            self.screen.blit(sub, (GRID_PIXEL // 2 - sub.get_width() // 2, cy + 60))

        pygame.display.flip()