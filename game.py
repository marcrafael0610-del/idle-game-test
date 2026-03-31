"""
==============================================================================
  WUXIA IDLE GAME - Cultivation Path to Immortality
==============================================================================
  A Pygame-based idle game inspired by Wuxia/Cultivation novels.
  Single-file structure divided into:
    - ENGINE   : Core logic, data, math, save/load
    - UI       : Rendering, widgets, effects
    - MAIN LOOP: Event handling, game state machine, entry point
==============================================================================
  PyInstaller command (single .exe, with icon placeholder):
    pyinstaller --onefile --windowed --name "CultivationPath" game.py
==============================================================================
"""

import pygame
import json
import os
import sys
import math
import random
import time

# ---------------------------------------------------------------------------
# ENGINE - Core Logic, Data & Math
# ---------------------------------------------------------------------------

# ---- Cultivation Stage Definitions ----------------------------------------
# Each stage: (rank_threshold, stage_name, color_hint)
CULTIVATION_STAGES = [
    (0,   "Mortal",              (180, 180, 180)),
    (5,   "Qi Condensation",     ( 80, 200, 120)),
    (15,  "Foundation Est.",     ( 60, 140, 220)),
    (30,  "Core Formation",      (200, 180,  60)),
    (50,  "Nascent Soul",        (220, 100, 220)),
    (75,  "Soul Transformation", (240, 120,  60)),
    (100, "Void Refinement",     (100, 220, 240)),
    (130, "Body Integration",    (220,  60,  80)),
    (165, "Mahayana",            (255, 215,   0)),
    (200, "Half-Immortal",       (255, 255, 180)),
    (250, "True Immortal",       (220, 240, 255)),
]

# ---- Spirit Root Types & Qi Multipliers ------------------------------------
SPIRIT_ROOTS = {
    "Fire":    {"color": (255,  90,  30), "multiplier": 1.10, "desc": "Aggressive growth"},
    "Water":   {"color": ( 30, 160, 255), "multiplier": 1.05, "desc": "Steady cultivation"},
    "Earth":   {"color": (140, 100,  50), "multiplier": 1.08, "desc": "Sturdy foundation"},
    "Metal":   {"color": (200, 200, 210), "multiplier": 1.12, "desc": "Sharp mind"},
    "Wood":    {"color": ( 60, 180,  60), "multiplier": 1.07, "desc": "Natural harmony"},
    "Lightning":{"color":(255, 240,  50), "multiplier": 1.15, "desc": "Volatile power"},
    "Divine":  {"color": (255, 215, 100), "multiplier": 1.25, "desc": "Heaven's chosen"},
}

# ---- Cost Formula ----------------------------------------------------------
BASE_COST = 10.0
COST_GROWTH = 1.15


def level_up_cost(current_level: int) -> float:
    """Cost = BASE_COST * (COST_GROWTH ^ current_level)"""
    return BASE_COST * (COST_GROWTH ** current_level)


def stage_name_for_rank(rank: int) -> tuple:
    """Return (stage_name, stage_color) for the given rank."""
    result = CULTIVATION_STAGES[0]
    for threshold, name, color in CULTIVATION_STAGES:
        if rank >= threshold:
            result = (name, color)
    return result


def sprite_tier_for_rank(rank: int) -> str:
    """Return 'early', 'mid', or 'late' sprite tier based on rank."""
    if rank < 50:
        return "early"
    elif rank < 150:
        return "mid"
    else:
        return "late"


# ---- Cultivator (Core Game Object) ----------------------------------------
class Cultivator:
    """
    Represents the player's cultivator character.

    Attributes
    ----------
    gender            : 'Male' or 'Female'
    spirit_root       : Key into SPIRIT_ROOTS dict
    qi                : Current Qi (spendable currency)
    total_qi_earned   : Lifetime Qi for ascension calculation
    cultivation_rank  : Current numeric rank (used to compute stage)
    heavenly_essence  : Permanent ascension multiplier count
    array_level       : Spirit Gathering Array upgrade level
    array_qi_per_sec  : Passive Qi/s from the array (recomputed on upgrade)
    """

    def __init__(self, gender: str, spirit_root: str):
        self.gender = gender
        self.spirit_root = spirit_root
        self.qi = 0.0
        self.total_qi_earned = 0.0
        self.cultivation_rank = 0
        self.heavenly_essence = 0
        self.array_level = 0
        self.array_qi_per_sec = 0.0
        self._last_tick = time.time()

    # ---- Derived Properties ------------------------------------------------
    @property
    def qi_multiplier(self) -> float:
        root_mult = SPIRIT_ROOTS[self.spirit_root]["multiplier"]
        essence_mult = 1.0 + self.heavenly_essence * 0.25
        return root_mult * essence_mult

    @property
    def stage_name(self) -> str:
        return stage_name_for_rank(self.cultivation_rank)[0]

    @property
    def stage_color(self):
        return stage_name_for_rank(self.cultivation_rank)[1]

    @property
    def next_rank_cost(self) -> float:
        return level_up_cost(self.cultivation_rank)

    # ---- Actions -----------------------------------------------------------
    def meditate(self) -> float:
        """Manual Qi gain.  Returns amount gained."""
        base_gain = 1.0 + self.cultivation_rank * 0.5
        gained = base_gain * self.qi_multiplier
        self._add_qi(gained)
        return gained

    def _add_qi(self, amount: float):
        self.qi += amount
        self.total_qi_earned += amount

    def try_rank_up(self) -> dict:
        """
        Attempt to spend Qi and increase rank.

        Returns a result dict:
          {"success": bool, "tribulation": bool, "tribulation_result": bool,
           "old_rank": int, "new_rank": int, "cost": float}
        """
        cost = self.next_rank_cost
        result = {
            "success": False,
            "tribulation": False,
            "tribulation_result": False,
            "old_rank": self.cultivation_rank,
            "new_rank": self.cultivation_rank,
            "cost": cost,
        }
        if self.qi < cost:
            return result

        self.qi -= cost

        # 10% chance of Lightning Tribulation
        tribulation = random.random() < 0.10
        result["tribulation"] = tribulation
        if tribulation:
            passed = self._tribulation_check()
            result["tribulation_result"] = passed
            if not passed:
                # Fail: refund 50% Qi, rank does not increase
                self.qi += cost * 0.5
                result["success"] = False
                return result

        # Rank up succeeds
        self.cultivation_rank += 1
        result["success"] = True
        result["new_rank"] = self.cultivation_rank
        return result

    def _tribulation_check(self) -> bool:
        """
        Stat-based tribulation check.
        Chance to pass = (spirit root multiplier * 0.6) + (heavenly_essence * 0.1)
        Capped at 90%.
        """
        base = SPIRIT_ROOTS[self.spirit_root]["multiplier"] - 1.0  # 0.05 – 0.25
        pass_chance = min(0.90, 0.55 + base * 2.0 + self.heavenly_essence * 0.05)
        return random.random() < pass_chance

    def upgrade_array(self) -> dict:
        """Upgrade the Spirit Gathering Array."""
        cost = self._array_upgrade_cost()
        if self.qi < cost:
            return {"success": False, "cost": cost}
        self.qi -= cost
        self.array_level += 1
        self.array_qi_per_sec = self._compute_array_output()
        return {"success": True, "cost": cost, "new_level": self.array_level}

    def _array_upgrade_cost(self) -> float:
        return 50.0 * (2.0 ** self.array_level)

    def _compute_array_output(self) -> float:
        if self.array_level == 0:
            return 0.0
        base = self.array_level * 0.5
        return base * self.qi_multiplier

    def tick(self) -> float:
        """
        Called each frame.  Produces passive Qi from the array.
        Returns Qi gained this tick.
        """
        now = time.time()
        dt = now - self._last_tick
        self._last_tick = now
        if self.array_qi_per_sec > 0:
            gained = self.array_qi_per_sec * dt
            self._add_qi(gained)
            return gained
        return 0.0

    def ascend(self) -> int:
        """
        Prestige reset.  Grants Heavenly Essence based on total Qi earned.
        Returns essence gained this ascension.
        """
        gained_essence = max(1, int(math.log10(max(10, self.total_qi_earned))))
        self.heavenly_essence += gained_essence
        self.qi = 0.0
        self.total_qi_earned = 0.0
        self.cultivation_rank = 0
        self.array_level = 0
        self.array_qi_per_sec = 0.0
        self._last_tick = time.time()
        return gained_essence

    def can_ascend(self) -> bool:
        return self.cultivation_rank >= 5

    # ---- Serialisation -----------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "gender": self.gender,
            "spirit_root": self.spirit_root,
            "qi": self.qi,
            "total_qi_earned": self.total_qi_earned,
            "cultivation_rank": self.cultivation_rank,
            "heavenly_essence": self.heavenly_essence,
            "array_level": self.array_level,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Cultivator":
        c = cls(data["gender"], data["spirit_root"])
        c.qi = data.get("qi", 0.0)
        c.total_qi_earned = data.get("total_qi_earned", 0.0)
        c.cultivation_rank = data.get("cultivation_rank", 0)
        c.heavenly_essence = data.get("heavenly_essence", 0)
        c.array_level = data.get("array_level", 0)
        c.array_qi_per_sec = c._compute_array_output()
        return c


# ---- Save / Load -----------------------------------------------------------
SAVE_FILE = "save_game.json"


def save_game(cultivator: Cultivator):
    """Persist game state to JSON."""
    data = cultivator.to_dict()
    with open(SAVE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_game() -> "Cultivator | None":
    """Load game state from JSON.  Returns None if no save exists."""
    if not os.path.exists(SAVE_FILE):
        return None
    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return Cultivator.from_dict(data)
    except (json.JSONDecodeError, KeyError):
        return None


# ---------------------------------------------------------------------------
# UI - Rendering, Widgets & Effects
# ---------------------------------------------------------------------------

# ---- Colour Palette --------------------------------------------------------
BLACK      = (  0,   0,   0)
WHITE      = (255, 255, 255)
DARK_BG    = ( 18,  12,  30)
PANEL_BG   = ( 30,  20,  50)
PANEL_BORDER=(80,  60, 110)
GOLD       = (255, 200,  50)
SOFT_RED   = (220,  60,  60)
SOFT_GREEN = ( 60, 200,  90)
SOFT_BLUE  = ( 60, 140, 220)
GREY       = (120, 120, 120)

# ---- Floating Text Effect --------------------------------------------------
class FloatingText:
    """Animated text that rises and fades after a Qi gain event."""

    def __init__(self, text: str, x: int, y: int, color=GOLD):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.alpha = 255
        self.lifetime = 1.8   # seconds
        self.elapsed = 0.0
        self._speed_y = 45.0  # pixels per second upward

    def update(self, dt: float):
        self.elapsed += dt
        self.y -= self._speed_y * dt
        progress = self.elapsed / self.lifetime
        self.alpha = max(0, int(255 * (1.0 - progress)))

    @property
    def is_dead(self) -> bool:
        return self.elapsed >= self.lifetime

    def draw(self, surface: pygame.Surface, font: pygame.font.Font):
        if self.alpha <= 0:
            return
        rendered = font.render(self.text, True, self.color)
        rendered.set_alpha(self.alpha)
        surface.blit(rendered, (int(self.x), int(self.y)))


# ---- Sprite Builder (placeholder surfaces) ---------------------------------
def build_sprites() -> dict:
    """
    Create placeholder pygame.Surface objects for all
    gender × tier × sprite combinations.  No external files needed.
    """
    sprites = {}

    def _make_character_surf(gender: str, tier: str) -> pygame.Surface:
        surf = pygame.Surface((100, 160), pygame.SRCALPHA)
        # Body colour varies by tier
        body_colors = {
            "early": (160, 100, 70),
            "mid":   ( 80, 120, 200),
            "late":  (200, 160, 50),
        }
        body_c = body_colors.get(tier, (120, 120, 120))

        # Robe (body)
        pygame.draw.rect(surf, body_c, (20, 55, 60, 90), border_radius=6)
        # Head
        pygame.draw.circle(surf, (230, 190, 140), (50, 38), 26)
        # Hair / hat by gender
        if gender == "Male":
            pygame.draw.rect(surf, (60, 40, 20), (24, 10, 52, 16), border_radius=4)
        else:
            pygame.draw.polygon(surf, (80, 30, 90), [(20, 30), (80, 30), (70, 10), (30, 10)])
        # Aura ring (tier dependent)
        aura_colors = {"early": (120, 200, 120), "mid": (100, 160, 255), "late": (255, 215, 0)}
        pygame.draw.circle(surf, aura_colors.get(tier, WHITE), (50, 80), 52, 3)
        # Label
        small_font = pygame.font.SysFont("arial", 9)
        label = small_font.render(f"{gender[0]}-{tier}", True, WHITE)
        surf.blit(label, (0, 145))
        return surf

    for gender in ("Male", "Female"):
        for tier in ("early", "mid", "late"):
            sprites[(gender, tier)] = _make_character_surf(gender, tier)

    return sprites


# ---- Button Widget ---------------------------------------------------------
class Button:
    def __init__(self, rect: pygame.Rect, text: str, color=PANEL_BG,
                 text_color=WHITE, border_color=PANEL_BORDER,
                 font: pygame.font.Font = None):
        self.rect = rect
        self.text = text
        self.color = color
        self.hover_color = tuple(min(255, c + 30) for c in color)
        self.text_color = text_color
        self.border_color = border_color
        self.font = font
        self._hovered = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True if the button was clicked."""
        if event.type == pygame.MOUSEMOTION:
            self._hovered = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.rect.collidepoint(event.pos)
        return False

    def draw(self, surface: pygame.Surface):
        color = self.hover_color if self._hovered else self.color
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, self.border_color, self.rect, 2, border_radius=8)
        if self.font:
            text_surf = self.font.render(self.text, True, self.text_color)
            text_rect = text_surf.get_rect(center=self.rect.center)
            surface.blit(text_surf, text_rect)


# ---- Panel helper ----------------------------------------------------------
def draw_panel(surface: pygame.Surface, rect: pygame.Rect, title: str = "",
               font: pygame.font.Font = None):
    pygame.draw.rect(surface, PANEL_BG, rect, border_radius=10)
    pygame.draw.rect(surface, PANEL_BORDER, rect, 2, border_radius=10)
    if title and font:
        t = font.render(title, True, GOLD)
        surface.blit(t, (rect.x + 10, rect.y + 8))


# ---- Tribulation Overlay ---------------------------------------------------
class TribulationOverlay:
    """
    A full-screen overlay that displays when a Lightning Tribulation fires.
    The player must click the correct dodge zone before the timer expires.
    """

    DURATION = 3.0  # seconds to react
    NUM_STRIKES = 5

    def __init__(self, screen_w: int, screen_h: int):
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.active = False
        self.elapsed = 0.0
        self.result = None   # True = passed, False = failed, None = pending
        self._safe_rect = None
        self._bolt_targets = []
        self._generate_board()

    def _generate_board(self):
        # Safe zone (where player must click)
        sw, sh = self.screen_w, self.screen_h
        sx = random.randint(sw // 4, sw * 3 // 4 - 80)
        sy = random.randint(sh // 4, sh * 3 // 4 - 80)
        self._safe_rect = pygame.Rect(sx, sy, 80, 80)

        # Bolt target positions (aesthetic)
        self._bolt_targets = [
            (random.randint(40, sw - 40), random.randint(40, sh - 40))
            for _ in range(self.NUM_STRIKES)
        ]

    def start(self):
        self.active = True
        self.elapsed = 0.0
        self.result = None
        self._generate_board()

    def update(self, dt: float):
        if not self.active:
            return
        self.elapsed += dt
        if self.elapsed >= self.DURATION and self.result is None:
            self.result = False  # Timed out → failed

    def handle_event(self, event: pygame.event.Event):
        if not self.active:
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._safe_rect and self._safe_rect.collidepoint(event.pos):
                self.result = True
            else:
                self.result = False

    def draw(self, surface: pygame.Surface, font_big: pygame.font.Font,
             font_med: pygame.font.Font):
        if not self.active:
            return
        overlay = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
        overlay.fill((10, 5, 30, 210))
        surface.blit(overlay, (0, 0))

        # Title
        title = font_big.render("⚡  HEAVENLY TRIBULATION  ⚡", True, (255, 240, 50))
        surface.blit(title, title.get_rect(centerx=self.screen_w // 2, y=40))

        sub = font_med.render("Click the SAFE ZONE before time runs out!", True, WHITE)
        surface.blit(sub, sub.get_rect(centerx=self.screen_w // 2, y=90))

        # Timer bar
        frac = max(0.0, 1.0 - self.elapsed / self.DURATION)
        bar_w = 400
        bar_rect = pygame.Rect(self.screen_w // 2 - bar_w // 2, 125, bar_w, 18)
        pygame.draw.rect(surface, (60, 60, 60), bar_rect, border_radius=4)
        fill_rect = pygame.Rect(bar_rect.x, bar_rect.y, int(bar_w * frac), 18)
        bar_color = (int(255 * (1 - frac)), int(220 * frac), 40)
        pygame.draw.rect(surface, bar_color, fill_rect, border_radius=4)
        pygame.draw.rect(surface, WHITE, bar_rect, 1, border_radius=4)

        # Bolt decoration
        t = self.elapsed
        for bx, by in self._bolt_targets:
            flicker = int(abs(math.sin(t * 8 + bx)) * 200 + 55)
            pygame.draw.line(surface, (flicker, flicker, 50),
                             (bx, 0), (bx + random.randint(-20, 20), by), 2)

        # Safe zone
        pulse = int(abs(math.sin(t * 4)) * 40 + 60)
        safe_color = (40, pulse + 120, 40)
        pygame.draw.rect(surface, safe_color, self._safe_rect, border_radius=8)
        pygame.draw.rect(surface, (100, 255, 100), self._safe_rect, 3, border_radius=8)
        safe_label = font_med.render("SAFE", True, WHITE)
        surface.blit(safe_label, safe_label.get_rect(center=self._safe_rect.center))

        # Result overlay
        if self.result is not None:
            msg = "✓ TRIBULATION PASSED!" if self.result else "✗ TRIBULATION FAILED!"
            color = SOFT_GREEN if self.result else SOFT_RED
            res_surf = font_big.render(msg, True, color)
            surface.blit(res_surf, res_surf.get_rect(
                centerx=self.screen_w // 2, centery=self.screen_h // 2))


# ---------------------------------------------------------------------------
# MAIN LOOP - Game States, Events & Entry Point
# ---------------------------------------------------------------------------

WINDOW_W, WINDOW_H = 900, 650
FPS = 60

# ---- Game States -----------------------------------------------------------
STATE_SELECT   = "select"    # Gender / Spirit Root selection
STATE_PLAYING  = "playing"   # Main game
STATE_TRIBULATION = "tribulation"  # Tribulation mini-game
STATE_ASCEND_MENU = "ascend_menu"  # Ascension confirmation


class Game:
    """Top-level game controller."""

    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Cultivation Path to Immortality")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()

        # Fonts
        self.font_big  = pygame.font.SysFont("arial", 28, bold=True)
        self.font_med  = pygame.font.SysFont("arial", 18)
        self.font_sm   = pygame.font.SysFont("arial", 14)
        self.font_tiny = pygame.font.SysFont("arial", 11)

        # Sprites
        self.sprites = build_sprites()

        # Floating texts
        self.float_texts: list[FloatingText] = []

        # Tribulation overlay
        self.tribulation = TribulationOverlay(WINDOW_W, WINDOW_H)
        self._pending_rank_result = None  # Stored rank-up result awaiting tribulation

        # Game state
        self.state = STATE_SELECT
        self.cultivator: Cultivator | None = None

        # Selection screen state
        self._sel_gender = "Male"
        self._sel_root = "Fire"

        # Build selection screen buttons
        self._build_select_ui()

        # Build playing screen buttons
        self._build_play_ui()

        # Ascend menu overlay buttons
        self._ascend_confirm_btn = Button(
            pygame.Rect(WINDOW_W // 2 - 90, WINDOW_H // 2 + 30, 180, 44),
            "Confirm Ascend", (160, 80, 20), GOLD,
            font=self.font_med
        )
        self._ascend_cancel_btn = Button(
            pygame.Rect(WINDOW_W // 2 - 90, WINDOW_H // 2 + 85, 180, 44),
            "Cancel", PANEL_BG,
            font=self.font_med
        )

        # Auto-save timer
        self._save_timer = 0.0
        self._save_interval = 30.0  # seconds

        # Notification messages (short lived)
        self._notifications: list[dict] = []

        # Try loading saved game
        saved = load_game()
        if saved:
            self.cultivator = saved
            self.state = STATE_PLAYING

    # ---- UI Construction ---------------------------------------------------
    def _build_select_ui(self):
        cx = WINDOW_W // 2
        self._btn_male   = Button(pygame.Rect(cx - 200, 220, 160, 48), "Male",
                                  (50, 80, 140), font=self.font_med)
        self._btn_female = Button(pygame.Rect(cx + 40,  220, 160, 48), "Female",
                                  (130, 50, 100), font=self.font_med)
        self._root_buttons = {}
        roots = list(SPIRIT_ROOTS.keys())
        for i, root in enumerate(roots):
            col = i % 4
            row = i // 4
            rx = cx - 320 + col * 165
            ry = 320 + row * 60
            color = SPIRIT_ROOTS[root]["color"]
            dark = tuple(max(0, c - 80) for c in color)
            self._root_buttons[root] = Button(
                pygame.Rect(rx, ry, 150, 46), root, dark,
                text_color=WHITE, font=self.font_med
            )
        self._btn_start = Button(pygame.Rect(cx - 100, 480, 200, 52),
                                 "Begin Cultivation", (40, 120, 60),
                                 GOLD, font=self.font_med)

    def _build_play_ui(self):
        # Right side panel buttons
        self._btn_meditate    = Button(pygame.Rect(640, 140, 220, 48), "✦ Meditate",
                                       (40, 100, 60), SOFT_GREEN, font=self.font_med)
        self._btn_rankup      = Button(pygame.Rect(640, 200, 220, 48), "↑ Rank Up",
                                       (60, 60, 120), SOFT_BLUE, font=self.font_med)
        self._btn_upgrade_arr = Button(pygame.Rect(640, 260, 220, 48), "⚙ Upgrade Array",
                                       (80, 60, 30), GOLD, font=self.font_med)
        self._btn_ascend      = Button(pygame.Rect(640, 330, 220, 48), "★ Ascend",
                                       (100, 40, 10), (255, 180, 50), font=self.font_med)
        self._btn_save        = Button(pygame.Rect(640, 395, 105, 36), "💾 Save",
                                       (30, 80, 80), font=self.font_sm)
        self._btn_quit        = Button(pygame.Rect(755, 395, 105, 36), "✕ Quit",
                                       (80, 30, 30), SOFT_RED, font=self.font_sm)

    # ---- Notification helper -----------------------------------------------
    def _push_notification(self, msg: str, color=WHITE, duration: float = 2.5):
        self._notifications.append({
            "msg": msg, "color": color,
            "until": time.time() + duration
        })

    # ---- Spawn floating text -----------------------------------------------
    def _spawn_float(self, amount: float, x: int, y: int):
        text = f"+{amount:.1f} Qi"
        self.float_texts.append(FloatingText(text, x, y, GOLD))

    # ---- Event Handling ----------------------------------------------------
    def handle_events(self, dt: float):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self.cultivator:
                    save_game(self.cultivator)
                pygame.quit()
                sys.exit()

            if self.state == STATE_SELECT:
                self._handle_select_event(event)
            elif self.state == STATE_TRIBULATION:
                self.tribulation.handle_event(event)
            elif self.state == STATE_PLAYING:
                self._handle_play_event(event)
            elif self.state == STATE_ASCEND_MENU:
                self._handle_ascend_menu_event(event)

    def _handle_select_event(self, event):
        if self._btn_male.handle_event(event):
            self._sel_gender = "Male"
        if self._btn_female.handle_event(event):
            self._sel_gender = "Female"
        for root, btn in self._root_buttons.items():
            if btn.handle_event(event):
                self._sel_root = root
        if self._btn_start.handle_event(event):
            self.cultivator = Cultivator(self._sel_gender, self._sel_root)
            self.state = STATE_PLAYING

    def _handle_play_event(self, event):
        c = self.cultivator

        if self._btn_meditate.handle_event(event):
            gained = c.meditate()
            mx, my = pygame.mouse.get_pos()
            self._spawn_float(gained, mx - 20, my - 20)

        if self._btn_rankup.handle_event(event):
            result = c.try_rank_up()
            if result["tribulation"]:
                self._pending_rank_result = result
                self.tribulation.start()
                self.state = STATE_TRIBULATION
            else:
                self._apply_rank_result(result)

        if self._btn_upgrade_arr.handle_event(event):
            res = c.upgrade_array()
            if res["success"]:
                self._push_notification(
                    f"Array upgraded to Lv.{res['new_level']}! "
                    f"({c.array_qi_per_sec:.2f} Qi/s)",
                    GOLD
                )
            else:
                cost = res["cost"]
                self._push_notification(
                    f"Need {cost:.0f} Qi to upgrade Array", SOFT_RED, 1.5
                )

        if self._btn_ascend.handle_event(event):
            if c.can_ascend():
                self.state = STATE_ASCEND_MENU
            else:
                self._push_notification(
                    "Reach Rank 5 (Qi Condensation) to Ascend", SOFT_RED, 2.0
                )

        if self._btn_save.handle_event(event):
            save_game(c)
            self._push_notification("Game saved!", SOFT_GREEN, 1.5)

        if self._btn_quit.handle_event(event):
            save_game(c)
            pygame.quit()
            sys.exit()

        # Scroll / other controls can be added here

    def _apply_rank_result(self, result: dict):
        if result["success"]:
            self._push_notification(
                f"Broke through to Rank {result['new_rank']}! "
                f"Stage: {self.cultivator.stage_name}",
                SOFT_GREEN, 3.0
            )
        else:
            self._push_notification(
                f"Not enough Qi! Need {result['cost']:.0f} Qi",
                SOFT_RED, 2.0
            )

    def _handle_ascend_menu_event(self, event):
        if self._ascend_confirm_btn.handle_event(event):
            gained = self.cultivator.ascend()
            self._push_notification(
                f"Ascension! Gained {gained} Heavenly Essence. "
                f"Total: {self.cultivator.heavenly_essence}",
                GOLD, 4.0
            )
            self.state = STATE_PLAYING
        if self._ascend_cancel_btn.handle_event(event):
            self.state = STATE_PLAYING

    # ---- Update ------------------------------------------------------------
    def update(self, dt: float):
        if self.state in (STATE_PLAYING, STATE_ASCEND_MENU):
            if self.cultivator:
                gained = self.cultivator.tick()
                if gained > 0.05:  # Only show notable passive gains
                    cx = random.randint(60, 560)
                    cy = random.randint(300, 500)
                    self.float_texts.append(FloatingText(
                        f"+{gained:.2f}", cx, cy,
                        color=SPIRIT_ROOTS[self.cultivator.spirit_root]["color"]
                    ))

            # Auto-save
            self._save_timer += dt
            if self._save_timer >= self._save_interval:
                if self.cultivator:
                    save_game(self.cultivator)
                self._save_timer = 0.0

        if self.state == STATE_TRIBULATION:
            self.tribulation.update(dt)
            # Wait for result + brief display pause
            if self.tribulation.result is not None:
                if self.tribulation.elapsed >= self.tribulation.DURATION or \
                        self.tribulation.result is not None:
                    # Give player 1 second to see result, then resolve
                    if not hasattr(self, "_trib_resolve_timer"):
                        self._trib_resolve_timer = 0.0
                    self._trib_resolve_timer += dt
                    if self._trib_resolve_timer >= 1.0:
                        del self._trib_resolve_timer
                        self._resolve_tribulation()

        # Update floating texts
        for ft in self.float_texts:
            ft.update(dt)
        self.float_texts = [ft for ft in self.float_texts if not ft.is_dead]

        # Expire notifications
        now = time.time()
        self._notifications = [n for n in self._notifications if n["until"] > now]

    def _resolve_tribulation(self):
        passed = self.tribulation.result
        pending = self._pending_rank_result
        self._pending_rank_result = None
        self.tribulation.active = False
        self.state = STATE_PLAYING

        if passed:
            # Complete the rank-up
            self.cultivator.cultivation_rank += 1
            pending["success"] = True
            pending["new_rank"] = self.cultivator.cultivation_rank
            self._push_notification(
                f"⚡ Tribulation survived!  Rank → {self.cultivator.cultivation_rank}",
                GOLD, 3.0
            )
        else:
            self._push_notification(
                "⚡ Tribulation failed! 50% Qi refunded.", SOFT_RED, 3.0
            )

    # ---- Drawing -----------------------------------------------------------
    def draw(self):
        self.screen.fill(DARK_BG)

        if self.state == STATE_SELECT:
            self._draw_select()
        elif self.state in (STATE_PLAYING, STATE_ASCEND_MENU):
            self._draw_playing()
            if self.state == STATE_ASCEND_MENU:
                self._draw_ascend_menu()
        elif self.state == STATE_TRIBULATION:
            self._draw_playing()
            self.tribulation.draw(self.screen, self.font_big, self.font_med)

        # Floating texts (always on top)
        for ft in self.float_texts:
            ft.draw(self.screen, self.font_med)

        pygame.display.flip()

    # ---- Selection Screen --------------------------------------------------
    def _draw_select(self):
        cx = WINDOW_W // 2
        # Title
        title = self.font_big.render("⚔  Cultivation Path to Immortality  ⚔", True, GOLD)
        self.screen.blit(title, title.get_rect(centerx=cx, y=60))

        sub = self.font_med.render("Choose your Path", True, (180, 160, 220))
        self.screen.blit(sub, sub.get_rect(centerx=cx, y=100))

        # Gender section
        lbl = self.font_med.render("Select Gender:", True, WHITE)
        self.screen.blit(lbl, (cx - 200, 185))
        self._btn_male.border_color   = GOLD if self._sel_gender == "Male"   else PANEL_BORDER
        self._btn_female.border_color = GOLD if self._sel_gender == "Female" else PANEL_BORDER
        self._btn_male.draw(self.screen)
        self._btn_female.draw(self.screen)

        # Spirit root section
        lbl2 = self.font_med.render("Select Spirit Root:", True, WHITE)
        self.screen.blit(lbl2, (cx - 320, 290))
        for root, btn in self._root_buttons.items():
            btn.border_color = GOLD if root == self._sel_root else PANEL_BORDER
            btn.draw(self.screen)
            # Desc
            info = SPIRIT_ROOTS[root]
            desc_surf = self.font_tiny.render(f"×{info['multiplier']}", True, info["color"])
            self.screen.blit(desc_surf, (btn.rect.x + 5, btn.rect.bottom + 1))

        self._btn_start.draw(self.screen)

        # Preview sprite
        tier = "early"
        sprite = self.sprites.get((self._sel_gender, tier))
        if sprite:
            self.screen.blit(sprite, sprite.get_rect(centerx=cx, y=395))

    # ---- Main Playing Screen -----------------------------------------------
    def _draw_playing(self):
        c = self.cultivator
        if not c:
            return

        # --- Left: Character Panel ---
        char_panel = pygame.Rect(10, 10, 300, 420)
        draw_panel(self.screen, char_panel, "Cultivator", self.font_med)

        # Sprite
        tier = sprite_tier_for_rank(c.cultivation_rank)
        sprite = self.sprites.get((c.gender, tier))
        if sprite:
            self.screen.blit(sprite, (100, 50))

        # Stats
        y = 230
        stage_name, stage_col = stage_name_for_rank(c.cultivation_rank)
        items = [
            (f"Stage: {stage_name}", stage_col),
            (f"Rank:  {c.cultivation_rank}", WHITE),
            (f"Spirit Root: {c.spirit_root}", SPIRIT_ROOTS[c.spirit_root]["color"]),
            (f"Qi Mult: ×{c.qi_multiplier:.2f}", GOLD),
            (f"Heavenly Essence: {c.heavenly_essence}", (255, 210, 100)),
        ]
        for text, color in items:
            surf = self.font_sm.render(text, True, color)
            self.screen.blit(surf, (20, y))
            y += 22

        # --- Center: Qi Panel ---
        qi_panel = pygame.Rect(10, 440, 620, 195)
        draw_panel(self.screen, qi_panel, "Qi Energy", self.font_med)

        qi_text = self.font_big.render(f"Qi: {c.qi:,.1f}", True, GOLD)
        self.screen.blit(qi_text, (25, 460))

        total_text = self.font_sm.render(
            f"Total Earned: {c.total_qi_earned:,.0f}", True, GREY)
        self.screen.blit(total_text, (25, 495))

        cost_text = self.font_sm.render(
            f"Next Rank Cost: {c.next_rank_cost:,.1f} Qi", True, SOFT_BLUE)
        self.screen.blit(cost_text, (25, 515))

        arr_text = self.font_sm.render(
            f"Spirit Array Lv.{c.array_level} — {c.array_qi_per_sec:.2f} Qi/s | "
            f"Upgrade cost: {c._array_upgrade_cost():,.0f} Qi",
            True, (200, 180, 100)
        )
        self.screen.blit(arr_text, (25, 537))

        # Progress bar toward next rank
        bar_total = 460
        prog = min(1.0, c.qi / c.next_rank_cost) if c.next_rank_cost > 0 else 0
        bar_bg = pygame.Rect(25, 565, bar_total, 16)
        bar_fill = pygame.Rect(25, 565, int(bar_total * prog), 16)
        pygame.draw.rect(self.screen, (40, 40, 60), bar_bg, border_radius=4)
        pygame.draw.rect(self.screen, SOFT_BLUE, bar_fill, border_radius=4)
        pygame.draw.rect(self.screen, PANEL_BORDER, bar_bg, 1, border_radius=4)
        pct = self.font_tiny.render(f"{prog*100:.1f}% to next rank", True, WHITE)
        self.screen.blit(pct, (25, 583))

        # --- Middle: Cultivation Log area ---
        log_panel = pygame.Rect(320, 10, 300, 420)
        draw_panel(self.screen, log_panel, "Heavenly Records", self.font_med)

        notif_y = 45
        for n in reversed(self._notifications[-8:]):
            ns = self.font_sm.render(n["msg"], True, n["color"])
            self.screen.blit(ns, (328, notif_y))
            notif_y += 22

        # --- Right: Action Panel ---
        action_panel = pygame.Rect(630, 10, 255, 430)
        draw_panel(self.screen, action_panel, "Actions", self.font_med)

        self._btn_meditate.draw(self.screen)
        self._btn_rankup.draw(self.screen)
        self._btn_upgrade_arr.draw(self.screen)
        self._btn_ascend.draw(self.screen)
        self._btn_save.draw(self.screen)
        self._btn_quit.draw(self.screen)

        # Gender label on action panel
        g_surf = self.font_tiny.render(f"Cultivator: {c.gender}", True, GREY)
        self.screen.blit(g_surf, (640, 440))

    # ---- Ascend Menu Overlay -----------------------------------------------
    def _draw_ascend_menu(self):
        c = self.cultivator
        overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        overlay.fill((5, 0, 20, 200))
        self.screen.blit(overlay, (0, 0))

        panel = pygame.Rect(WINDOW_W // 2 - 220, WINDOW_H // 2 - 160, 440, 280)
        draw_panel(self.screen, panel, font=self.font_big)

        # Compute essence gain preview
        preview = max(1, int(math.log10(max(10, c.total_qi_earned))))
        title = self.font_big.render("✦ Ascension ✦", True, GOLD)
        self.screen.blit(title, title.get_rect(centerx=WINDOW_W // 2, y=panel.y + 20))

        lines = [
            "All Qi and Rank will be reset.",
            f"You will gain +{preview} Heavenly Essence",
            f"(Mult ×{1.0 + (c.heavenly_essence + preview) * 0.25:.2f} after ascension)",
            f"Current Essence: {c.heavenly_essence}",
        ]
        for i, line in enumerate(lines):
            surf = self.font_med.render(line, True, WHITE)
            self.screen.blit(surf, surf.get_rect(centerx=WINDOW_W // 2,
                                                  y=panel.y + 75 + i * 28))

        self._ascend_confirm_btn.draw(self.screen)
        self._ascend_cancel_btn.draw(self.screen)

    # ---- Main Loop ---------------------------------------------------------
    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            self.handle_events(dt)
            self.update(dt)
            self.draw()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
