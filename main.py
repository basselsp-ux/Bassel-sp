import asyncio
import array
import json
import math
import os
import random
import sys
import pygame

# تهيئة Pygame والصوت الخفيف
pygame.init()
try:
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.mixer.init()
    pygame.mixer.set_num_channels(16)
except Exception:
    pass

# أبعاد الشاشة المرجعية (عرضي Landscape) وعرض العالم القابل للتمرير
BASE_WIDTH = 960
BASE_HEIGHT = 440
WORLD_WIDTH = 2200
BOSS_ARENA_START = WORLD_WIDTH - BASE_WIDTH  # 1240: عرض الشاشة بالكامل لمواجهة البوس
TOTAL_LEVELS = 30

MAGAZINE_SIZE = 20
RELOAD_FRAMES = 60  # ~1 ثانية عند 60 FPS

SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "upgrades_save.json")

try:
    screen = pygame.display.set_mode((BASE_WIDTH, BASE_HEIGHT), pygame.RESIZABLE)
except Exception:
    screen = pygame.display.set_mode((BASE_WIDTH, BASE_HEIGHT))

pygame.display.set_caption("Knight Adventure: 30 Levels")
clock = pygame.time.Clock()

# سطح الرسم الداخلي
canvas = pygame.Surface((BASE_WIDTH, BASE_HEIGHT))

# الألوان
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GOLD = (255, 215, 0)
RED = (220, 20, 60)
ORANGE = (255, 120, 35)
CYAN = (95, 210, 255)

# أزرار اللمس للجوال (ثابتة على الشاشة)
BTN_LEFT = pygame.Rect(24, BASE_HEIGHT - 92, 88, 74)
BTN_RIGHT = pygame.Rect(126, BASE_HEIGHT - 92, 88, 74)
BTN_DASH = pygame.Rect(BASE_WIDTH - 294, BASE_HEIGHT - 84, 66, 58)
BTN_JUMP = pygame.Rect(BASE_WIDTH - 216, BASE_HEIGHT - 92, 88, 74)
BTN_SHOOT = pygame.Rect(BASE_WIDTH - 114, BASE_HEIGHT - 92, 88, 74)

# أزرار الشاشة الرئيسية
BTN_ACTION = pygame.Rect(BASE_WIDTH // 2 - 190, 325, 180, 58)
BTN_SHOP_OPEN = pygame.Rect(BASE_WIDTH // 2 + 10, 325, 180, 58)
BTN_SHOP_BACK = pygame.Rect(BASE_WIDTH // 2 - 120, 372, 240, 50)
BTN_SHOP_RESET = pygame.Rect(BASE_WIDTH - 195, 16, 175, 36)

UPGRADE_DEFS = [
    ("dmg", "BULLET DMG", 1200, 850, 5),
    ("fire", "RAPID FIRE", 1050, 750, 5),
    ("spd", "MOVE SPEED", 900, 650, 5),
]

DEFAULT_UPGRADES = {"dmg": 0, "fire": 0, "spd": 0, "bank_score": 0}


def load_save_data():
    data = dict(DEFAULT_UPGRADES)
    try:
        if os.path.exists(SAVE_PATH):
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    for k in DEFAULT_UPGRADES:
                        if isinstance(loaded.get(k), int):
                            data[k] = max(0, loaded[k])
    except Exception:
        pass
    return data


def save_data(data):
    clean = {k: max(0, int(data.get(k, 0))) for k in DEFAULT_UPGRADES}
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(clean, f)
    except Exception:
        pass


def get_upgrade_cost(key, level):
    for k, _, base_cost, step, _ in UPGRADE_DEFS:
        if k == key:
            return base_cost + level * step
    return 9999


class SoundBank:
    """مؤثرات صوتية خفيفة مولّدة برمجياً بدون الحاجة لملفات خارجية"""

    def __init__(self):
        self.enabled = bool(pygame.mixer.get_init())
        self.muted = False
        self.sounds = {}
        if self.enabled:
            self.sounds["jump"] = self._tone(340, 620, 0.09, "tri", 0.14)
            self.sounds["dash"] = self._tone(620, 220, 0.11, "tri", 0.15)
            self.sounds["shoot"] = self._tone(780, 290, 0.07, "sq", 0.09)
            self.sounds["reload"] = self._tone(480, 820, 0.14, "tri", 0.11)
            self.sounds["reload_done"] = self._tone(920, 1280, 0.045, "sin", 0.10)
            self.sounds["coin"] = self._tone(880, 1240, 0.08, "sin", 0.12)
            self.sounds["hit"] = self._tone(240, 120, 0.06, "sq", 0.10)
            self.sounds["hurt"] = self._tone(180, 75, 0.16, "saw", 0.15)
            self.sounds["boss_ko"] = self._tone(520, 140, 0.36, "saw", 0.17)
            self.sounds["portal"] = self._tone(440, 960, 0.24, "sin", 0.14)
            self.sounds["upgrade"] = self._tone(540, 1080, 0.14, "sin", 0.14)

    def _tone(self, f0, f1, duration, wave, volume):
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = array.array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / max(1, n_samples - 1)
            freq = f0 + (f1 - f0) * t
            phase += (2.0 * math.pi * freq) / sample_rate
            if wave == "sin":
                val = math.sin(phase)
            elif wave == "tri":
                val = 2.0 * abs(2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
            elif wave == "sq":
                val = 1.0 if math.sin(phase) >= 0 else -1.0
            else:
                val = 2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0
            env = (1.0 - t) ** 1.4
            sample = int(max(-32767, min(32767, val * env * volume * 32767)))
            buf.append(sample)
        try:
            return pygame.mixer.Sound(buffer=buf.tobytes())
        except Exception:
            return None

    def play(self, name):
        if not self.enabled or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass


SFX = SoundBank()


class AmbientMusic:
    """موسيقى هادئة مولّدة حسب طبيعة المرحلة (غابة/طبيعة vs قلعة/كهف)"""

    def __init__(self):
        self.enabled = bool(pygame.mixer.get_init())
        self.channel = None
        if self.enabled:
            try:
                self.channel = pygame.mixer.Channel(7)
            except Exception:
                self.channel = None
        self.current_key = None
        self.cache = {}

    def _build_loop(self, style, level_num):
        sample_rate = 22050
        if style == "forest":
            chords = [
                (261.63, 329.63, 392.00),
                (174.61, 261.63, 329.63),
                (220.00, 261.63, 329.63),
                (196.00, 293.66, 392.00),
            ]
            arp = [523.25, 659.25, 783.99, 659.25, 587.33, 523.25, 440.00, 392.00]
            base_vol = 0.055
        else:
            chords = [
                (146.83, 220.00, 261.63),
                (116.54, 174.61, 220.00),
                (196.00, 233.08, 293.66),
                (164.81, 220.00, 293.66),
            ]
            arp = [293.66, 349.23, 440.00, 349.23, 329.63, 293.66, 261.63, 220.00]
            base_vol = 0.052

        detune = 1.0 + ((level_num % 3) - 1) * 0.003
        bar_sec = 1.4
        total_samples = int(sample_rate * bar_sec * len(chords))
        buf = array.array("h")
        phases = [0.0, 0.0, 0.0]
        lead_phase = 0.0

        for i in range(total_samples):
            t_global = i / sample_rate
            bar_idx = min(len(chords) - 1, int(t_global / bar_sec))
            bar_t = (t_global % bar_sec) / bar_sec

            env = math.sin(math.pi * bar_t) ** 0.75
            chord = chords[bar_idx]

            pad = 0.0
            for idx, freq in enumerate(chord):
                f = freq * detune
                phases[idx] = (phases[idx] + 2.0 * math.pi * f / sample_rate) % (2.0 * math.pi)
                pad += math.sin(phases[idx]) * (0.45 if idx == 0 else 0.25)

            note_idx = int((t_global / 0.7)) % len(arp)
            note_t = (t_global % 0.7) / 0.7
            note_env = math.exp(-3.2 * note_t) * (1.0 - math.exp(-35.0 * note_t))
            lf = arp[note_idx] * detune
            lead_phase = (lead_phase + 2.0 * math.pi * lf / sample_rate) % (2.0 * math.pi)
            lead = math.sin(lead_phase) * note_env * 0.32

            sample = (pad * 0.55 + lead) * env * base_vol
            buf.append(int(max(-32767, min(32767, sample * 32767))))

        try:
            return pygame.mixer.Sound(buffer=buf.tobytes())
        except Exception:
            return None

    def set_theme(self, style, level_num, muted):
        if not self.enabled or self.channel is None:
            return
        if muted:
            self.channel.stop()
            self.current_key = None
            return
        key = (style, level_num % 3)
        if key == self.current_key and self.channel.get_busy():
            return
        snd = self.cache.get(key)
        if snd is None:
            snd = self._build_loop(style, level_num)
            self.cache[key] = snd
        if snd is not None:
            try:
                self.channel.play(snd, loops=-1)
                self.current_key = key
            except Exception:
                pass


MUSIC = AmbientMusic()


def load_font(size, bold=False):
    try:
        font = pygame.font.SysFont("dejavusans", size, bold=bold)
        if font is not None:
            return font
    except Exception:
        pass
    return pygame.font.Font(None, size)


def get_viewport_transform(window_size):
    win_w, win_h = window_size
    if win_w <= 0 or win_h <= 0:
        return 1.0, 0, 0, BASE_WIDTH, BASE_HEIGHT
    scale = min(win_w / BASE_WIDTH, win_h / BASE_HEIGHT)
    scaled_w = max(1, int(BASE_WIDTH * scale))
    scaled_h = max(1, int(BASE_HEIGHT * scale))
    offset_x = (win_w - scaled_w) // 2
    offset_y = (win_h - scaled_h) // 2
    return scale, offset_x, offset_y, scaled_w, scaled_h


def window_to_game_pos(pos, window_size):
    scale, offset_x, offset_y, _, _ = get_viewport_transform(window_size)
    if scale <= 0:
        return pos
    gx = (pos[0] - offset_x) / scale
    gy = (pos[1] - offset_y) / scale
    gx = max(0, min(BASE_WIDTH - 1, int(gx)))
    gy = max(0, min(BASE_HEIGHT - 1, int(gy)))
    return (gx, gy)


def clamp_rgb(r, g, b):
    return (max(0, min(255, int(r))), max(0, min(255, int(g))), max(0, min(255, int(b))))


def make_pixel_surface(grid, palette, scale=3):
    rows = len(grid)
    cols = len(grid[0])
    base = pygame.Surface((cols, rows), pygame.SRCALPHA)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            color = palette.get(ch)
            if color is not None:
                base.set_at((x, y), color)
    return pygame.transform.scale(base, (cols * scale, rows * scale))


def build_knight_frames():
    """فارس بحجم متوازن وتباين لوني واضح (خوذة فضية، عباءة حمراء، درع أزرق، سيف)"""
    pal = {
        "O": (14, 18, 28),
        "S": (175, 205, 232),
        "H": (235, 248, 255),
        "B": (58, 122, 206),
        "D": (26, 48, 96),
        "R": (215, 38, 48),
        "M": (124, 16, 24),
        "G": (245, 196, 56),
        "W": (240, 248, 255),
        "T": (96, 178, 236),
    }

    def make_grid(mode="idle"):
        rows = [list("." * 26) for _ in range(26)]
        rows[1][10] = "R"
        rows[2][10] = "M"
        rows[2][11] = "R"

        for y in range(3, 10):
            for x in range(9, 17):
                if y == 3 and x in (9, 16):
                    continue
                if y in (4, 5) and 11 <= x <= 14:
                    rows[y][x] = "H"
                elif x >= 15:
                    rows[y][x] = "D"
                else:
                    rows[y][x] = "S"

        cape_dx = -1 if mode == "run1" else (1 if mode == "run2" else 0)
        for y in range(10, 21):
            lx = max(2, 5 + cape_dx - (y - 10) // 5)
            for x in range(lx, 9):
                rows[y][x] = "M" if x == lx else "R"

        for y in range(10, 19):
            for x in range(9, 16):
                rows[y][x] = "D" if x == 15 else ("H" if y == 11 and x in (11, 12) else "B")
        for x in range(9, 16):
            rows[17][x] = "G"

        for y in range(11, 19):
            for x in range(15, 19):
                if y == 18 and x in (15, 18):
                    continue
                rows[y][x] = "G" if (y == 14 and x in (16, 17)) else ("T" if x == 16 else "D")

        if mode == "run1":
            legs = [(9, 19, 12, 25), (13, 19, 16, 23)]
        elif mode == "run2":
            legs = [(10, 19, 13, 23), (12, 19, 15, 25)]
        elif mode == "jump":
            legs = [(9, 19, 12, 22), (13, 19, 16, 23)]
        else:
            legs = [(10, 19, 12, 25), (13, 19, 15, 25)]
        for x0, y0, x1, y1 in legs:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    rows[y][x] = "D" if x == x0 else "B"

        if mode == "atk":
            for x in range(18, 25):
                rows[12][x] = "W"
                rows[13][x] = "H"
            rows[11][19] = "G"
            rows[14][19] = "G"
        else:
            for y in range(7, 18):
                rows[y][20] = "W"
            rows[16][19] = "G"
            rows[16][21] = "G"

        out = [list(r) for r in rows]
        for y in range(26):
            for x in range(26):
                if rows[y][x] == ".":
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < 26 and 0 <= nx < 26 and rows[ny][nx] != ".":
                                out[y][x] = "O"
                                break
                        if out[y][x] == "O":
                            break
        return ["".join(r) for r in out]

    frames = {
        "idle_r": make_pixel_surface(make_grid("idle"), pal, scale=2),
        "run1_r": make_pixel_surface(make_grid("run1"), pal, scale=2),
        "run2_r": make_pixel_surface(make_grid("run2"), pal, scale=2),
        "jump_r": make_pixel_surface(make_grid("jump"), pal, scale=2),
        "atk_r": make_pixel_surface(make_grid("atk"), pal, scale=2),
    }
    for k, surf in list(frames.items()):
        frames[k[:-1] + "l"] = pygame.transform.flip(surf, True, False)
    return frames


KNIGHT_FRAMES = build_knight_frames()


COIN_MAP = [
    "..OOOO..",
    ".OGYYGO.",
    "OGYWWYGO",
    "OGYGGYGO",
    "OGYGGYGO",
    "OGYWWYGO",
    ".OGYYGO.",
    "..OOOO..",
]
COIN_SPRITE = make_pixel_surface(
    COIN_MAP,
    {"O": (48, 32, 8), "G": (232, 178, 30), "Y": (255, 222, 74), "W": (255, 252, 195)},
    scale=3,
)


def create_enemy_surface(enemy_type, tier=1, facing=1):
    """تصاميم الأعداء مع الخفاش القديم الكلاسيكي"""
    if enemy_type == "bat":
        grid = [
            "..OO........OO..",
            ".OPRPO....OPRPO.",
            "OPPPPLPOOOLPPPPO",
            "OPPPPPPPPPPPPPPO",
            ".OOPPPPPPPPPPOO.",
            "...OOOPPOOPPO...",
            ".....OO..OO.....",
        ]
        pal = {
            "O": (26, 16, 34),
            "P": (92, 62, 128),
            "L": (148, 108, 192),
            "R": (235, 55, 75),
        }
        scale = 3
    elif enemy_type == "ghost":
        grid = [
            ".....OOOOOOOO.....",
            "...OOWWWWWWWWOO...",
            "..OWWWWWWWWWWWWO..",
            "..OWWWWWWWWWWWWO..",
            "..OWWKWWWWWKWWWO..",
            "..OWWKWWWWWKWWWO..",
            "..OWWWWWKWMWWWWO..",
            ".OOWWWWWWWWWWWWO..",
            "OOWWWWWWWWWWWWWWO.",
            "OWWWOWWWWWWWWWWWWO",
            "OWWO.OWWWWWWWMWWWO",
            ".OO...OWWWMWWWMWWO",
            ".......OOWWWOO.OOO",
            ".........OO.......",
        ]
        pal = {
            "O": (54, 58, 66),
            "W": (248, 250, 255),
            "M": (205, 212, 224),
            "K": (42, 44, 50),
        }
        scale = 3
    elif enemy_type == "goblin":
        grid = [
            "........OOOOOO........",
            "......OOGGGGGGOO......",
            "...OOOGGLGGGGGGGOO....",
            ".OOGGGGGLGGGGGGGGGGGOO",
            "..OOGGGGGGGGGGGGGGGGO.",
            "....OOGKGGGGGGKGGGO...",
            ".....OGGGGGYGGGGGO....",
            "......OOGGGGGGGGOO....",
            ".....OOBBBBBBBBOOO....",
            "....OOBBBRRRBBBBOOO...",
            "....OOBBBRGYBBBBOOO.OO",
            "....OOBBBBBBBBBBOOO.WO",
            ".....OOBBBOOBBBBO..OWO",
            ".......OGGO.OGGO...OO.",
            ".......OGGO..OGGO.....",
            "......OOGGO..OOGGO....",
            ".......OOO....OOO.....",
        ]
        pal = {
            "O": (26, 36, 24),
            "G": (92, 166, 56),
            "L": (132, 204, 86),
            "Y": (235, 215, 92),
            "B": (138, 72, 34),
            "R": (176, 102, 52),
            "W": (212, 218, 226),
            "K": (24, 24, 22),
        }
        scale = 3
    else:  # boss
        grid = [
            "...OO........OO...",
            "..OGGO......OGGO..",
            ".ORRRROOOOOORRRRO.",
            ".ORRLRRRRRRRLRRRO.",
            "..ORRRRRRRRRRRRO..",
            "..OOKKKKKKKKKKOO..",
            "...ORRRRRRRRRRO...",
            "...ORRLRRRRRLRO...",
            "...ORRRRRRRRRRO...",
            "....ORRO..ORRO....",
            "....ORRO..ORRO....",
            ".....OO....OO.....",
        ]
        boss_pals = [
            {"O": (22, 8, 12), "R": (205, 34, 46), "L": (255, 125, 135), "K": (54, 46, 62), "G": (245, 196, 56)},
            {"O": (18, 12, 34), "R": (132, 54, 212), "L": (205, 155, 255), "K": (42, 34, 68), "G": (140, 220, 255)},
            {"O": (26, 16, 10), "R": (232, 112, 32), "L": (255, 200, 120), "K": (68, 42, 26), "G": (255, 225, 90)},
            {"O": (10, 24, 20), "R": (36, 186, 134), "L": (135, 245, 205), "K": (24, 56, 48), "G": (255, 210, 90)},
        ]
        pal = boss_pals[(tier - 1) % len(boss_pals)]
        scale = 4

    surf = make_pixel_surface(grid, pal, scale=scale)
    if enemy_type in ("goblin", "ghost") and facing < 0:
        surf = pygame.transform.flip(surf, True, False)
    return surf


def create_portal_surface():
    surf = pygame.Surface((62, 88), pygame.SRCALPHA)
    for r in range(5, 0, -1):
        color = (55 + r * 22, 155 + r * 14, 238)
        pygame.draw.ellipse(surf, color, (r * 3, r * 4, 62 - r * 6, 88 - r * 8))
    return surf


PORTAL_SPRITE = create_portal_surface()

LEVEL_THEMES = [
    ("Enchanted Forest", (118, 68, 38), (92, 182, 74), (96, 166, 218), "forest"),
    ("Crimson Keep", (66, 34, 44), (136, 52, 66), (44, 24, 38), "castle"),
    ("Dark Caves", (58, 48, 54), (96, 86, 118), (28, 30, 48), "castle"),
    ("Forgotten Ruins", (128, 104, 72), (146, 168, 96), (92, 126, 154), "forest"),
    ("Volcano Slopes", (78, 34, 28), (185, 76, 36), (52, 24, 28), "castle"),
    ("Ice Summit", (92, 128, 168), (205, 235, 250), (118, 174, 224), "forest"),
    ("Cursed Graveyard", (62, 54, 68), (82, 128, 98), (24, 26, 40), "castle"),
    ("Crystal Caverns", (54, 88, 118), (84, 206, 212), (20, 48, 76), "castle"),
    ("Castle Ramparts", (98, 86, 82), (132, 148, 112), (62, 76, 108), "castle"),
    ("Sky Temple", (168, 146, 108), (188, 226, 176), (124, 184, 228), "forest"),
    ("Obsidian Keep", (54, 46, 62), (142, 72, 152), (24, 18, 34), "castle"),
    ("Sunken Marsh", (56, 78, 58), (98, 156, 88), (54, 96, 98), "forest"),
    ("Golden Dunes", (168, 126, 64), (226, 188, 98), (128, 176, 214), "forest"),
    ("Frost Citadel", (76, 108, 146), (176, 222, 244), (48, 78, 118), "castle"),
    ("Ash Wastes", (72, 64, 62), (148, 96, 68), (44, 36, 38), "castle"),
    ("Emerald Sanctum", (48, 92, 72), (82, 204, 134), (58, 128, 118), "forest"),
    ("Storm Spire", (68, 76, 102), (136, 168, 214), (32, 42, 68), "castle"),
    ("Blood Catacombs", (78, 28, 34), (168, 54, 64), (32, 14, 20), "castle"),
    ("Astral Bridge", (64, 58, 112), (154, 148, 236), (22, 20, 52), "castle"),
    ("Dragon's Lair", (58, 20, 24), (186, 48, 42), (24, 10, 14), "castle"),
    ('Jungle Depths', (70, 50, 30), (60, 170, 80), (80, 150, 180), 'forest'),
    ('Bone Valley', (110, 96, 78), (196, 180, 140), (40, 34, 40), 'castle'),
    ('Lava Core', (70, 24, 18), (230, 100, 30), (48, 14, 10), 'castle'),
    ('Snow Peaks', (100, 130, 170), (220, 240, 255), (100, 160, 220), 'forest'),
    ('Moonlit Fort', (50, 54, 80), (100, 120, 190), (18, 22, 48), 'castle'),
    ('Toxic Swamp', (50, 66, 30), (150, 200, 50), (36, 52, 30), 'castle'),
    ('Thunder Plains', (90, 76, 50), (190, 180, 80), (90, 120, 170), 'forest'),
    ('Shadow Palace', (36, 30, 48), (110, 80, 160), (16, 10, 28), 'castle'),
    ('The Void', (30, 24, 52), (70, 200, 200), (8, 6, 22), 'castle'),
    ('Overlord Throne (FINAL)', (60, 16, 20), (220, 40, 90), (26, 6, 16), 'castle'),
]


def build_backdrop_tile(bg_color, style, level_num):
    tile_w = 480
    tile_h = BASE_HEIGHT - 54
    low_w, low_h = 240, 193
    low = pygame.Surface((low_w, low_h))

    sky_top = clamp_rgb(bg_color[0] * 0.72, bg_color[1] * 0.72, bg_color[2] * 0.78)
    sky_bot = clamp_rgb(bg_color[0] * 1.28 + 18, bg_color[1] * 1.25 + 18, bg_color[2] * 1.2 + 12)

    for y in range(low_h):
        t = y / max(1, low_h - 1)
        r = sky_top[0] + (sky_bot[0] - sky_top[0]) * t
        g = sky_top[1] + (sky_bot[1] - sky_top[1]) * t
        b = sky_top[2] + (sky_bot[2] - sky_top[2]) * t
        pygame.draw.line(low, clamp_rgb(r, g, b), (0, y), (low_w, y))

    dither_col = clamp_rgb(sky_bot[0] + 35, sky_bot[1] + 35, sky_bot[2] + 35)
    for y in range(62, 105, 3):
        for x in range((y % 2), low_w, 4):
            low.set_at((x, y), dither_col)

    if style == "forest":
        cloud_col = (232, 242, 250)
        cloud_sh = (165, 192, 218)
        for cx, cy in [(38, 30), (132, 46), (205, 24)]:
            pygame.draw.ellipse(low, cloud_sh, (cx, cy + 4, 42, 15))
            pygame.draw.ellipse(low, cloud_col, (cx + 2, cy, 38, 13))

        mtn_far = clamp_rgb(bg_color[0] * 0.65, bg_color[1] * 0.82, bg_color[2] * 1.05)
        pts_far = [(0, low_h), (0, 128), (38, 96), (78, 124), (126, 86), (176, 122), (218, 98), (240, 125), (240, low_h)]
        pygame.draw.polygon(low, mtn_far, pts_far)

        rng = random.Random(level_num * 97)
        for tx in [18, 212]:
            trunk = (86, 52, 30)
            pygame.draw.rect(low, trunk, (tx, 128, 14, low_h - 128))
            for ox, oy, rad, col in [
                (-10, 118, 14, (44, 116, 48)),
                (8, 114, 16, (62, 152, 58)),
                (0, 102, 15, (92, 188, 72)),
            ]:
                pygame.draw.circle(low, col, (tx + 7 + ox, oy), rad)
            for _ in range(18):
                px = tx + rng.randint(-14, 24)
                py = rng.randint(92, 136)
                low.set_at((max(0, min(low_w - 1, px)), max(0, min(low_h - 1, py))), (152, 224, 96))
    else:
        wall_dark = clamp_rgb(bg_color[0] * 1.1 + 14, bg_color[1] * 1.1 + 14, bg_color[2] * 1.1 + 18)
        brick_line = clamp_rgb(wall_dark[0] * 0.65, wall_dark[1] * 0.65, wall_dark[2] * 0.65)
        pygame.draw.rect(low, wall_dark, (0, 26, low_w, low_h - 26))
        for by in range(28, low_h, 12):
            pygame.draw.line(low, brick_line, (0, by), (low_w, by))
            shift = 0 if (by // 12) % 2 == 0 else 12
            for bx in range(shift, low_w, 24):
                pygame.draw.line(low, brick_line, (bx, by), (bx, by + 12))

        glow_col = (240, 56, 86) if level_num % 2 == 0 else (245, 145, 55)
        for wx in [28, 108, 188]:
            pygame.draw.rect(low, glow_col, (wx, 30, 24, 38), border_radius=2)
            pygame.draw.rect(low, (255, 210, 220), (wx + 6, 34, 12, 30))

        for torch_x in [58, 166]:
            pygame.draw.rect(low, (72, 62, 68), (torch_x, 126, 14, 24))
            pygame.draw.circle(low, (255, 130, 45), (torch_x + 7, 120), 10)
            pygame.draw.circle(low, (255, 235, 130), (torch_x + 7, 118), 5)

    return pygame.transform.scale(low, (tile_w, tile_h))


class DustParticle:
    def __init__(self, x, y, color=(210, 230, 255)):
        self.x = x
        self.y = y
        self.vx = random.uniform(-2.4, 2.4)
        self.vy = random.uniform(-2.6, -0.6)
        self.life = random.randint(8, 14)
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def draw(self, surface, cam_x):
        if self.life > 0:
            size = 5 if self.life > 7 else 3
            pygame.draw.rect(surface, self.color, (int(self.x - cam_x), int(self.y), size, size))


class SpikeTrap(pygame.sprite.Sprite):
    def __init__(self, x, ground_y, telegraph_frames=28, active_frames=62):
        super().__init__()
        self.width = 44
        self.height = 28
        self.rect = pygame.Rect(x, ground_y - self.height, self.width, self.height)
        self.ground_y = ground_y
        self.telegraph_frames = telegraph_frames
        self.active_frames = active_frames
        self.is_active = False

    def update(self):
        if self.telegraph_frames > 0:
            self.telegraph_frames -= 1
            if self.telegraph_frames == 0:
                self.is_active = True
        elif self.active_frames > 0:
            self.active_frames -= 1
        else:
            self.kill()

    def draw(self, surface, cam_x):
        sx = int(self.rect.x - cam_x)
        if not self.is_active:
            pygame.draw.rect(surface, ORANGE, (sx, self.ground_y - 6, self.width, 6))
            for i in range(0, self.width, 11):
                pygame.draw.polygon(
                    surface,
                    (255, 190, 90),
                    [(sx + i, self.ground_y - 4), (sx + i + 5, self.ground_y - 12), (sx + i + 10, self.ground_y - 4)],
                )
        else:
            for i in range(0, self.width, 11):
                pygame.draw.polygon(
                    surface,
                    (215, 225, 240),
                    [(sx + i, self.ground_y), (sx + i + 5, self.ground_y - self.height), (sx + i + 10, self.ground_y)],
                )
                pygame.draw.line(surface, RED, (sx + i + 5, self.ground_y - self.height + 4), (sx + i + 5, self.ground_y - 2), 2)


class EnemyProjectile(pygame.sprite.Sprite):
    def __init__(self, x, y, vx, vy):
        super().__init__()
        self.image = pygame.Surface((18, 18), pygame.SRCALPHA)
        pygame.draw.circle(self.image, ORANGE, (9, 9), 8)
        pygame.draw.circle(self.image, GOLD, (9, 9), 4)
        self.rect = self.image.get_rect(center=(x, y))
        self.vx = vx
        self.vy = vy
        self.life = 180

    def update(self):
        self.rect.x += int(self.vx)
        self.rect.y += int(self.vy)
        self.life -= 1
        if self.life <= 0 or self.rect.right < 0 or self.rect.left > WORLD_WIDTH or self.rect.top > BASE_HEIGHT:
            self.kill()


class Player(pygame.sprite.Sprite):
    def __init__(self, upgrades):
        super().__init__()
        self.image = KNIGHT_FRAMES["idle_r"]
        self.rect = self.image.get_rect()
        self.rect.x = 70
        self.rect.y = 210
        self.vel_x = 0
        self.vel_y = 0
        self.on_ground = False
        self.max_health = 5 + upgrades.get("hp", 0)
        self.mag_size = (12, 15, 17, 20)[min(3, upgrades.get("mag", 0))]
        self.dash_cd = 120 - 10 * upgrades.get("dash", 0)   # ثانيتان
        self.health = self.max_health
        self.bullet_damage = 1
        self.move_speed = 6.5 + upgrades["spd"] * 0.55
        self.shoot_cooldown_max = max(11, 18 - upgrades["fire"] * 1)
        self.ammo = self.mag_size
        self.reload_timer = 0
        self.dash_timer = 0
        self.dash_cooldown = 0
        self.score = upgrades["bank_score"]
        self.direction = 1
        self.prev_direction = 1
        self.turn_anim_frames = 0
        self.attack_anim_frames = 0
        self.coyote_timer = 0
        self.jump_buffer_timer = 0
        self.jumps_used = 0
        self.max_jumps = 0   # قفزة وحدة من الأرض فقط
        self.invulnerable_frames = 0
        self.walk_phase = 0.0
        self.particles = []

    def try_dash(self):
        if self.dash_timer > 0 or self.dash_cooldown > 0:
            return False
        self.dash_timer = 10
        self.dash_cooldown = self.dash_cd
        self.invulnerable_frames = max(self.invulnerable_frames, 12)
        self.vel_y = 0
        self.spawn_dust(6, CYAN)
        SFX.play("dash")
        return True

    def queue_jump(self):
        self.jump_buffer_timer = 8

    def trigger_attack_anim(self):
        self.attack_anim_frames = 10

    def spawn_dust(self, count=3, color=(210, 230, 255)):
        for _ in range(count):
            self.particles.append(DustParticle(self.rect.centerx, self.rect.bottom - 4, color))

    def update(self, platforms, min_x=0, max_x=WORLD_WIDTH):
        if self.reload_timer > 0:
            self.reload_timer -= 1
            if self.reload_timer == 0:
                self.ammo = self.mag_size
                SFX.play("reload_done")

        if self.dash_cooldown > 0:
            self.dash_cooldown -= 1

        if self.direction != self.prev_direction:
            self.turn_anim_frames = 4
            self.prev_direction = self.direction
            self.spawn_dust(2, (165, 215, 255))

        if self.turn_anim_frames > 0:
            self.turn_anim_frames -= 1
        if self.attack_anim_frames > 0:
            self.attack_anim_frames -= 1
        if self.jump_buffer_timer > 0:
            self.jump_buffer_timer -= 1

        if self.dash_timer > 0:
            self.dash_timer -= 1
            self.vel_x = 15.5 * self.direction
            self.vel_y = 0
            if self.dash_timer % 2 == 0:
                self.spawn_dust(2, CYAN)
        else:
            self.vel_y += 0.72
            if self.vel_y > 12.0:
                self.vel_y = 12.0

        self.rect.x += self.vel_x
        self.collide(self.vel_x, 0, platforms)

        was_on_ground = self.on_ground
        self.rect.y += self.vel_y
        self.on_ground = False
        self.collide(0, self.vel_y, platforms)

        if self.on_ground:
            self.coyote_timer = 7
            self.jumps_used = 0
            if not was_on_ground:
                self.spawn_dust(3, (235, 240, 255))
        elif self.coyote_timer > 0:
            self.coyote_timer -= 1

        if self.jump_buffer_timer > 0:
            if self.coyote_timer > 0:
                self.vel_y = -14.2
                self.on_ground = False
                self.coyote_timer = 0
                self.jump_buffer_timer = 0
                self.jumps_used = 1
                self.spawn_dust(3, (165, 215, 255))
                SFX.play("jump")
            elif self.jumps_used < self.max_jumps:
                self.vel_y = -13.0
                self.jump_buffer_timer = 0
                self.jumps_used += 1
                self.spawn_dust(4, (255, 215, 90))
                SFX.play("jump")

        suffix = "r" if self.direction == 1 else "l"
        if self.attack_anim_frames > 0:
            frame_key = f"atk_{suffix}"
        elif not self.on_ground:
            frame_key = f"jump_{suffix}"
        elif abs(self.vel_x) > 0.1:
            self.walk_phase += 0.25
            frame_key = f"run1_{suffix}" if int(self.walk_phase) % 2 == 0 else f"run2_{suffix}"
        else:
            frame_key = f"idle_{suffix}"

        self.image = KNIGHT_FRAMES[frame_key]

        if self.rect.left < min_x:
            self.rect.left = min_x
        if self.rect.right > max_x:
            self.rect.right = max_x

        if self.invulnerable_frames > 0:
            self.invulnerable_frames -= 1

        for p in self.particles:
            p.update()
        self.particles = [p for p in self.particles if p.life > 0]

    def collide(self, vel_x, vel_y, platforms):
        for p in platforms:
            if pygame.sprite.collide_rect(self, p):
                if vel_x > 0:
                    self.rect.right = p.rect.left
                elif vel_x < 0:
                    self.rect.left = p.rect.right
                if vel_y > 0:
                    self.rect.bottom = p.rect.top
                    self.vel_y = 0
                    self.on_ground = True
                elif vel_y < 0:
                    self.rect.top = p.rect.bottom
                    self.vel_y = 0

    def take_damage(self):
        if self.invulnerable_frames == 0:
            self.health -= 1
            self.invulnerable_frames = 48
            self.vel_y = -6.0
            self.spawn_dust(6, RED)
            SFX.play("hurt")
            return True
        return False

    def draw_with_effects(self, surface, cam_x):
        for p in self.particles:
            p.draw(surface, cam_x)
        if self.invulnerable_frames % 4 < 2:
            shift_x = -2 * self.direction if self.turn_anim_frames > 0 else 0
            surface.blit(self.image, (self.rect.x - cam_x + shift_x, self.rect.y))


class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, direction, damage=1):
        super().__init__()
        self.damage = 1
        self.image = pygame.Surface((26, 12), pygame.SRCALPHA)
        pygame.draw.rect(self.image, (110, 205, 255), (0, 2, 26, 8), border_radius=4)
        pygame.draw.rect(self.image, WHITE, (8, 4, 10, 4), border_radius=2)
        self.rect = self.image.get_rect()
        self.rect.center = (x, y)
        self.speed = 9.5 * direction

    def update(self):
        self.rect.x += self.speed
        if self.rect.right > WORLD_WIDTH or self.rect.left < 0:
            self.kill()


class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y, etype, hp=1, level_num=1, bounds=None):
        super().__init__()
        self.etype = etype
        self.tier = (level_num - 1) // 5 + 1
        self.level_num = level_num
        self.direction = -1 if etype == "boss" else random.choice([-1, 1])
        self.image = create_enemy_surface(etype, tier=self.tier, facing=self.direction)
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y
        self.speed = random.choice([1.3, 1.8]) if etype != "boss" else 2.2 + level_num * 0.08
        self.hp = hp
        self.max_hp = hp
        self.start_x = x
        self.start_y = y

        if bounds is not None:
            self.min_x, self.max_x = bounds
        else:
            self.min_x, self.max_x = max(0, x - 110), min(WORLD_WIDTH, x + 110)

        self.vel_y = 0.0
        self.on_ground = True
        self.action_timer = max(42, 92 - level_num * 2)
        self.state = "patrol"
        self.charge_frames = 0
        self.hit_flash = 0
        self.pattern_index = level_num % 4

    def _sync_facing_sprite(self):
        if self.etype in ("goblin", "ghost"):
            bottom = self.rect.bottom
            centerx = self.rect.centerx
            self.image = create_enemy_surface(self.etype, tier=self.tier, facing=self.direction)
            self.rect = self.image.get_rect()
            self.rect.centerx = centerx
            self.rect.bottom = bottom

    def update(self, player, ground_y, spikes_group, projectiles_group, arena_locked=False):
        if self.hit_flash > 0:
            self.hit_flash -= 1

        if self.etype == "bat":
            self.rect.x += self.speed * self.direction
            self.rect.y = self.start_y + math.sin(pygame.time.get_ticks() * 0.008) * 10
            if self.rect.left <= self.min_x:
                self.rect.left = self.min_x
                self.direction = 1
            elif self.rect.right >= self.max_x:
                self.rect.right = self.max_x
                self.direction = -1
        elif self.etype != "boss":
            prev_dir = self.direction
            self.rect.x += self.speed * self.direction
            if self.etype == "ghost":
                self.rect.y = self.start_y + math.sin(pygame.time.get_ticks() * 0.006) * 8
            if self.rect.left <= self.min_x:
                self.rect.left = self.min_x
                self.direction = 1
            elif self.rect.right >= self.max_x:
                self.rect.right = self.max_x
                self.direction = -1
            if self.direction != prev_dir:
                self._sync_facing_sprite()
        else:
            player_in_arena = arena_locked or (player.rect.centerx >= BOSS_ARENA_START - 60)
            self.action_timer -= 1

            if self.state == "patrol":
                if player_in_arena:
                    self.direction = 1 if player.rect.centerx > self.rect.centerx else -1
                    chase_spd = self.speed * (1.35 if self.hp <= self.max_hp * 0.45 else 1.08)
                    self.rect.x += chase_spd * self.direction
                else:
                    self.rect.x += self.speed * self.direction
                    if self.rect.x < BOSS_ARENA_START + 80:
                        self.direction = 1
                    elif self.rect.right > WORLD_WIDTH - 80:
                        self.direction = -1

                if player_in_arena and self.action_timer <= 0 and self.on_ground:
                    mode = (self.pattern_index + random.randint(0, 2)) % 4
                    dx = player.rect.centerx - self.rect.centerx
                    dy = player.rect.centery - self.rect.centery
                    dist = max(1.0, math.hypot(dx, dy))
                    spd = 5.2 + min(self.level_num, 20) * 0.14
                    self.direction = 1 if dx >= 0 else -1

                    if mode == 0 or self.level_num < 3:
                        self.state = "leap"
                        self.vel_y = -13.4 - min(2.4, self.level_num * 0.1)
                        self.on_ground = False
                        self.action_timer = max(62, 106 - self.level_num * 2)
                    elif mode == 1:
                        projectiles_group.add(
                            EnemyProjectile(self.rect.centerx, self.rect.centery, dx / dist * spd, dy / dist * spd)
                        )
                        if self.level_num >= 8:
                            for ang in (-0.28, 0.28):
                                a = math.atan2(dy, dx) + ang
                                projectiles_group.add(
                                    EnemyProjectile(self.rect.centerx, self.rect.centery, math.cos(a) * spd, math.sin(a) * spd)
                                )
                        if self.level_num >= 16:
                            for ang in (-0.52, 0.52):
                                a = math.atan2(dy, dx) + ang
                                projectiles_group.add(
                                    EnemyProjectile(self.rect.centerx, self.rect.centery, math.cos(a) * spd * 0.92, math.sin(a) * spd * 0.92)
                                )
                        self.action_timer = max(44, 88 - self.level_num * 2)
                    elif mode == 2 and self.level_num >= 5:
                        self.state = "charge"
                        self.charge_frames = 24 + min(14, self.level_num // 2)
                        self.action_timer = max(52, 84 - self.level_num)
                    else:
                        for vx in (-spd * 0.75, 0, spd * 0.75):
                            projectiles_group.add(EnemyProjectile(self.rect.centerx, self.rect.centery, vx, -2.2))
                        self.action_timer = max(54, 92 - self.level_num)

            elif self.state == "leap":
                self.rect.x += self.direction * (4.2 + self.level_num * 0.08)
                self.vel_y += 0.68
                self.rect.y += int(self.vel_y)
                if self.rect.bottom >= ground_y:
                    self.rect.bottom = ground_y
                    self.vel_y = 0
                    self.on_ground = True
                    self.state = "patrol"
                    spike_count = 2 if self.level_num < 8 else (3 if self.level_num < 15 else 4)
                    for i in range(-spike_count, spike_count + 1):
                        if i == 0:
                            continue
                        sx = self.rect.centerx + i * 64
                        if BOSS_ARENA_START + 40 < sx < WORLD_WIDTH - 60:
                            spikes_group.add(
                                SpikeTrap(
                                    sx - 22,
                                    ground_y,
                                    telegraph_frames=max(16, 28 - self.level_num // 2),
                                    active_frames=65 + self.level_num,
                                )
                            )

            elif self.state == "charge":
                self.rect.x += self.direction * (6.8 + min(self.level_num, 20) * 0.14)
                self.charge_frames -= 1
                if self.charge_frames <= 0 or self.rect.left < BOSS_ARENA_START + 10 or self.rect.right > WORLD_WIDTH - 50:
                    self.state = "patrol"

        if arena_locked and self.rect.left < BOSS_ARENA_START:
            self.rect.left = BOSS_ARENA_START
        elif self.rect.left < 0:
            self.rect.left = 0
        if self.rect.right > WORLD_WIDTH:
            self.rect.right = WORLD_WIDTH

    def draw_boss_bar(self, surface, cam_x):
        if self.etype != "boss":
            return
        bar_w = 122
        bar_h = 9
        bx = int(self.rect.centerx - cam_x - bar_w // 2)
        by = int(self.rect.top - 18)
        ratio = max(0.0, self.hp / max(1, self.max_hp))
        pygame.draw.rect(surface, (25, 25, 35), (bx, by, bar_w, bar_h))
        pygame.draw.rect(surface, RED, (bx, by, int(bar_w * ratio), bar_h))
        pygame.draw.rect(surface, GOLD, (bx, by, bar_w, bar_h), width=2)


class Coin(pygame.sprite.Sprite):
    def __init__(self, x, y, value=60):
        super().__init__()
        self.image = COIN_SPRITE
        self.rect = self.image.get_rect()
        self.rect.center = (x, y)
        self.value = value


class Platform(pygame.sprite.Sprite):
    def __init__(self, x, y, w, h, dirt_color, top_color):
        super().__init__()
        self.image = pygame.Surface((w, h), pygame.SRCALPHA)
        self.image.fill(dirt_color)
        top_h = min(9, h)
        pygame.draw.rect(self.image, top_color, (0, 0, w, top_h))
        pygame.draw.rect(self.image, (22, 22, 28), (0, 0, w, h), width=2)

        rng = random.Random(x * 31 + y)
        for tx in range(6, max(7, w - 4), 10):
            shade = rng.randint(-28, 20)
            c = clamp_rgb(dirt_color[0] + shade, dirt_color[1] + shade, dirt_color[2] + shade)
            pygame.draw.rect(self.image, c, (tx, top_h + 2, 8, max(4, h - top_h - 4)))

        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y


class Portal(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = PORTAL_SPRITE
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y


def build_level(level_num):
    ground_platforms = pygame.sprite.Group()
    elevated_platforms = pygame.sprite.Group()
    enemies = pygame.sprite.Group()
    coins = pygame.sprite.Group()
    portal_group = pygame.sprite.GroupSingle()

    theme_name, dirt_color, top_color, bg_color, style = LEVEL_THEMES[level_num - 1]
    backdrop_tile = build_backdrop_tile(bg_color, style, level_num)

    ground_y = BASE_HEIGHT - 54
    ground = Platform(0, ground_y, WORLD_WIDTH, 54, dirt_color, top_color)
    ground_platforms.add(ground)

    rng = random.Random(level_num * 313)

    for gx in range(180, BOSS_ARENA_START - 80, 190):
        coins.add(Coin(gx, ground_y - 24, value=55))

    for i in range(4):
        px = 210 + i * 265
        if px + 195 > BOSS_ARENA_START:
            continue
        py = 296 if i % 2 == 0 else 254
        pw = rng.randint(185, 215)
        plat = Platform(px, py, pw, 22, dirt_color, top_color)
        elevated_platforms.add(plat)
        coins.add(Coin(px + pw // 2 - 35, py - 28, value=65))
        coins.add(Coin(px + pw // 2 + 35, py - 28, value=65))
        etype = rng.choice(["bat", "ghost", "goblin"])
        enemy_surf = create_enemy_surface(etype, tier=(level_num - 1) // 5 + 1)
        eh = enemy_surf.get_height()
        ey = py - eh - (8 if etype in ("bat", "ghost") else 0)
        enemies.add(
            Enemy(
                px + 12,
                ey,
                etype,
                hp=1 + level_num // 8,
                level_num=level_num,
                bounds=(px + 4, px + pw - 4),
            )
        )

    boss_hp = 8 + min(level_num, 20) * 3 + max(0, level_num - 20)
    boss_surf = create_enemy_surface("boss", tier=(level_num - 1) // 5 + 1)
    boss = Enemy(WORLD_WIDTH - 240, ground_y - boss_surf.get_height(), "boss", hp=boss_hp, level_num=level_num)
    enemies.add(boss)

    portal = Portal(WORLD_WIDTH - 125, ground_y - 88)
    portal_group.add(portal)

    return ground_platforms, elevated_platforms, enemies, coins, portal_group, theme_name, bg_color, ground_y, backdrop_tile, style


def draw_parallax_backdrop(surface, cam_x, backdrop_tile, style, ticks):
    tile_w = backdrop_tile.get_width()
    offset = int((cam_x * 0.45) % tile_w)
    x = -offset
    while x < BASE_WIDTH:
        surface.blit(backdrop_tile, (x, 0))
        x += tile_w

    if style == "castle":
        for i in range(14):
            px = int((i * 89 + ticks * 0.04) % BASE_WIDTH)
            py = int((i * 41 + math.sin(ticks * 0.003 + i) * 16) % (BASE_HEIGHT - 60))
            pygame.draw.circle(surface, (255, 110, 130), (px, py), 2 if i % 2 == 0 else 3)


def draw_icon_into_rect(surface, rect, icon_type, color=WHITE):
    cx, cy = rect.center
    if icon_type == "left":
        pygame.draw.polygon(surface, color, [(cx + 18, cy - 20), (cx - 20, cy), (cx + 18, cy + 20)])
    elif icon_type == "right":
        pygame.draw.polygon(surface, color, [(cx - 18, cy - 20), (cx + 20, cy), (cx - 18, cy + 20)])
    elif icon_type == "jump":
        pygame.draw.polygon(surface, color, [(cx, cy - 20), (cx - 20, cy + 18), (cx + 20, cy + 18)])
    elif icon_type == "shoot":
        pygame.draw.polygon(
            surface,
            color,
            [
                (cx, cy - 22),
                (cx + 8, cy - 8),
                (cx + 22, cy),
                (cx + 8, cy + 8),
                (cx, cy + 22),
                (cx - 8, cy + 8),
                (cx - 22, cy),
                (cx - 8, cy - 8),
            ],
        )


def draw_heart(surface, x, y, size=10, color=RED):
    pygame.draw.circle(surface, color, (x - size // 2, y), size // 2)
    pygame.draw.circle(surface, color, (x + size // 2, y), size // 2)
    pygame.draw.polygon(surface, color, [(x - size, y + 1), (x + size, y + 1), (x, y + size + 5)])


def draw_touch_button(surface, rect, label, font, active=False, fill=(30, 30, 45), border=GOLD, icon=None):
    fill_color = (
        min(fill[0] + 35, 255),
        min(fill[1] + 35, 255),
        min(fill[2] + 35, 255),
    ) if active else fill
    pygame.draw.rect(surface, fill_color, rect, border_radius=12)
    pygame.draw.rect(surface, border, rect, width=3, border_radius=12)
    if icon:
        draw_icon_into_rect(surface, rect, icon, GOLD if active else WHITE)
    else:
        text = font.render(label, True, WHITE)
        surface.blit(text, text.get_rect(center=rect.center))




def collect_pointer_points(window_size):
    points = []
    if pygame.mouse.get_pressed()[0]:
        points.append(window_to_game_pos(pygame.mouse.get_pos(), window_size))
    return points




def place_player_on_ground(player, ground_y):
    player.rect.x = 70
    player.rect.bottom = ground_y
    player.vel_x = 0
    player.vel_y = 0
    player.on_ground = True


# ---------- خريطة المراحل + إيقاف مؤقت + قلوب ----------
BTN_PAUSE = pygame.Rect(BASE_WIDTH - 62, 6, 50, 34)
BTN_RESUME = pygame.Rect(BASE_WIDTH // 2 - 120, 130, 240, 56)
BTN_SOUND = pygame.Rect(BASE_WIDTH // 2 - 120, 202, 240, 56)
BTN_MAP = pygame.Rect(BASE_WIDTH // 2 - 120, 274, 240, 56)


def level_rect(level):
    row, col = divmod(level - 1, 5)
    return pygame.Rect(230 + col * 118, 56 + row * 52, 104, 44)


def draw_level_map(surface, unlocked):
    surface.fill((14, 18, 34))
    title = load_font(26, True).render("SELECT LEVEL", True, GOLD)
    surface.blit(title, title.get_rect(center=(BASE_WIDTH // 2, 32)))
    for world in range(TOTAL_LEVELS // 5):
        text = load_font(18, True).render(f"WORLD {world + 1}", True, CYAN)
        surface.blit(text, (90, 67 + world * 52))
    for lv in range(1, TOTAL_LEVELS + 1):
        is_open = lv <= unlocked
        done = lv < unlocked
        draw_touch_button(surface, level_rect(lv), str(lv), load_font(22, True),
                          fill=(35, 105, 65) if done else (35, 75, 135) if is_open else (45, 45, 55),
                          border=GOLD if is_open else (100, 100, 110))
    draw_touch_button(surface, BTN_SHOP_BACK, "BACK", load_font(20, True), fill=(40, 65, 110), border=WHITE)


class Heart(pygame.sprite.Sprite):
    def __init__(self, center):
        super().__init__()
        self.image = pygame.Surface((28, 28), pygame.SRCALPHA)
        draw_heart(self.image, 14, 9, size=11)
        self.rect = self.image.get_rect(center=center)
        self.value = 0


async def main():
    global screen

    upgrades = load_save_data()
    current_level = 1
    player = Player(upgrades)
    bullets = pygame.sprite.Group()
    spikes = pygame.sprite.Group()
    projectiles = pygame.sprite.Group()
    cam_x = 0
    boss_arena_locked = False

    ground_platforms, elevated_platforms, enemies, coins, portal_group, theme_name, bg_color, ground_y, backdrop_tile, style = build_level(current_level)
    place_player_on_ground(player, ground_y)

    font_title = load_font(26, bold=True)
    font_hud = load_font(16, bold=True)
    font_btn = load_font(20, bold=True)
    font_small = load_font(14, bold=True)

    game_state = "START"
    shoot_cooldown = 0
    active_touches = {}
    running = True

    def sync_bank_score():
        upgrades["bank_score"] = max(0, int(player.score))
        save_data(upgrades)

    def reset_run(level=1):
        nonlocal current_level, player, cam_x, boss_arena_locked, ground_platforms, elevated_platforms, enemies, coins, portal_group, theme_name, bg_color, ground_y, backdrop_tile, style
        player = Player(upgrades)
        current_level = level
        cam_x = 0
        boss_arena_locked = False
        bullets.empty()
        spikes.empty()
        projectiles.empty()
        ground_platforms, elevated_platforms, enemies, coins, portal_group, theme_name, bg_color, ground_y, backdrop_tile, style = build_level(current_level)
        place_player_on_ground(player, ground_y)
        if G.get("check") == (G["mode"], current_level):
            player.rect.x = CHECK_X

    def handle_shop_click(pos):
        nonlocal upgrades, player
        if BTN_SHOP_BACK.collidepoint(pos):
            game_state_ref[0] = "START"
            return
        if BTN_SHOP_RESET.collidepoint(pos):
            keep_score = upgrades["bank_score"]
            upgrades = dict(DEFAULT_UPGRADES)
            upgrades["bank_score"] = keep_score
            save_data(upgrades)
            player = Player(upgrades)
            place_player_on_ground(player, ground_y)
            SFX.play("coin")
            return
        for key, _, max_lv, _, btn_rect in get_upgrade_rects():
            if btn_rect.collidepoint(pos):
                lv = upgrades[key]
                if lv < max_lv:
                    cost = get_upgrade_cost(key, lv)
                    if upgrades["bank_score"] >= cost:
                        upgrades["bank_score"] -= cost
                        upgrades[key] = lv + 1
                        save_data(upgrades)
                        player = Player(upgrades)
                        place_player_on_ground(player, ground_y)
                        SFX.play("upgrade")

    paused_frame = None

    story = {"seen": set(), "lines": [], "i": 0, "next": "PLAYING", "time": 0}

    def open_story(kind, after):
        key = (G['mode'], current_level, kind, upgrades['female'])
        bit = 1 << (current_level + (31 if kind == "boss" else 0))
        saved = f"seen{G['mode']}"
        intro = kind == "start" and current_level == 1
        if key in story["seen"]:
            return
        story["seen"].add(key)
        lines = story_lines(current_level, kind)
        if lines:
            if kind in ("start", "boss"):
                upgrades[saved] |= bit
                save_data(upgrades)
            story.update(lines=lines, i=0, next=after, time=pygame.time.get_ticks())
            game_state_ref[0] = "DIALOG"

    def next_line(skip=False):
        now = pygame.time.get_ticks()
        if now - story["time"] < 180:
            return
        story["time"] = now
        story["i"] += 1
        if skip or story["i"] >= len(story["lines"]):
            game_state_ref[0] = story["next"]

    def new_click(pos, state):
        nonlocal paused_frame
        if state == "PLAYING" and BTN_SWORD.collidepoint(pos):
            swing_sword(player, bullets)
            return True
        if state == "PLAYING" and BTN_SPECIAL.collidepoint(pos):
            use_special(player, bullets)
            return True
        if state == "PAUSED" and BTN_QUALITY.collidepoint(pos):
            toggle_quality()
            return True
        if state == "REWARD":
            if take_reward(pos, player):
                game_state_ref[0] = G["back"]
            return True
        if state == "DIALOG":
            next_line(BTN_SKIP.collidepoint(pos))
            return True
        if state == "START" and BTN_ACTION.collidepoint(pos):
            game_state_ref[0] = "LEVELS"
        elif state == "LEVELS":
            for m in range(3):
                if mode_tab(m).collidepoint(pos) and mode_open(m):
                    set_mode(m)
            if BTN_SHOP_BACK.collidepoint(pos):
                game_state_ref[0] = "START"
            for lv in range(1, upgrades[mode_key()] + 1):
                if level_rect(lv).collidepoint(pos):
                    reset_run(lv)
                    game_state_ref[0] = "PLAYING"
        elif state == "PLAYING" and BTN_PAUSE.collidepoint(pos):
            paused_frame = canvas.copy()
            game_state_ref[0] = "PAUSED"
        elif state == "PAUSED":
            if BTN_RESUME.collidepoint(pos):
                game_state_ref[0] = "PLAYING"
            elif BTN_SOUND.collidepoint(pos):
                SFX.muted = not SFX.muted
            elif BTN_MAP.collidepoint(pos):
                sync_bank_score()
                game_state_ref[0] = "LEVELS"
        elif state == "GAME_OVER" and BTN_ACTION.collidepoint(pos):
            reset_run(current_level)
            game_state_ref[0] = "PLAYING"
        elif state == "VICTORY" and BTN_ACTION.collidepoint(pos):
            game_state_ref[0] = "LEVELS"
        else:
            return False
        return True

    game_state_ref = [game_state]

    while running:
        game_state = game_state_ref[0]
        current_surface = pygame.display.get_surface()
        if current_surface is not None:
            screen = current_surface
        win_size = screen.get_size()

        MUSIC.set_theme(style, current_level, SFX.muted)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                sync_bank_score()
                running = False

            if event.type == pygame.VIDEORESIZE:
                current_screen = pygame.display.get_surface()
                if current_screen is not None:
                    screen = current_screen

            if event.type == pygame.FINGERDOWN:
                raw_pos = (int(event.x * win_size[0]), int(event.y * win_size[1]))
                pos = window_to_game_pos(raw_pos, win_size)
                active_touches[event.finger_id] = pos
                if new_click(pos, game_state):
                    continue
                if game_state == "START":
                    if BTN_ACTION.collidepoint(pos):
                        reset_run()
                        game_state_ref[0] = "PLAYING"
                    elif BTN_SHOP_OPEN.collidepoint(pos):
                        game_state_ref[0] = "SHOP"
                elif game_state == "SHOP":
                    handle_shop_click(pos)
                elif game_state in ("GAME_OVER", "VICTORY"):
                    if BTN_ACTION.collidepoint(pos):
                        sync_bank_score()
                        reset_run()
                        game_state_ref[0] = "PLAYING"
                    elif BTN_SHOP_OPEN.collidepoint(pos):
                        sync_bank_score()
                        game_state_ref[0] = "SHOP"
                elif game_state == "PLAYING":
                    if BTN_JUMP.collidepoint(pos):
                        player.queue_jump()
                    if BTN_DASH.collidepoint(pos):
                        player.try_dash()
                    if BTN_SHOOT.collidepoint(pos) and shoot_cooldown == 0:
                        if try_shoot_bullet(player, bullets):
                            shoot_cooldown = player.shoot_cooldown_max

            elif event.type == pygame.FINGERMOTION:
                if event.finger_id in active_touches:
                    raw_pos = (int(event.x * win_size[0]), int(event.y * win_size[1]))
                    active_touches[event.finger_id] = window_to_game_pos(raw_pos, win_size)

            elif event.type == pygame.FINGERUP:
                active_touches.pop(event.finger_id, None)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = window_to_game_pos(event.pos, win_size)
                if new_click(pos, game_state):
                    continue
                if game_state == "START":
                    if BTN_ACTION.collidepoint(pos):
                        reset_run()
                        game_state_ref[0] = "PLAYING"
                    elif BTN_SHOP_OPEN.collidepoint(pos):
                        game_state_ref[0] = "SHOP"
                elif game_state == "SHOP":
                    handle_shop_click(pos)
                elif game_state in ("GAME_OVER", "VICTORY"):
                    if BTN_ACTION.collidepoint(pos):
                        sync_bank_score()
                        reset_run()
                        game_state_ref[0] = "PLAYING"
                    elif BTN_SHOP_OPEN.collidepoint(pos):
                        sync_bank_score()
                        game_state_ref[0] = "SHOP"
                elif game_state == "PLAYING":
                    if BTN_JUMP.collidepoint(pos):
                        player.queue_jump()
                    if BTN_DASH.collidepoint(pos):
                        player.try_dash()
                    if BTN_SHOOT.collidepoint(pos) and shoot_cooldown == 0:
                        if try_shoot_bullet(player, bullets):
                            shoot_cooldown = player.shoot_cooldown_max

            elif event.type == pygame.KEYDOWN:
                if game_state_ref[0] == "DIALOG":
                    next_line()
                    continue
                if event.key == pygame.K_m:
                    SFX.muted = not SFX.muted
                if game_state == "START" and event.key == pygame.K_RETURN:
                    game_state_ref[0] = "LEVELS"
                elif game_state == "SHOP" and event.key == pygame.K_ESCAPE:
                    game_state_ref[0] = "START"
                elif game_state == "PLAYING":
                    if event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                        player.try_dash()
                    if event.key in (pygame.K_SPACE, pygame.K_z) and shoot_cooldown == 0:
                        if try_shoot_bullet(player, bullets):
                            shoot_cooldown = player.shoot_cooldown_max
                    if event.key == pygame.K_c:
                        use_special(player, bullets)
                    if event.key == pygame.K_x:
                        swing_sword(player, bullets)
                    if event.key in (pygame.K_UP, pygame.K_w):
                        player.queue_jump()
                elif game_state in ("GAME_OVER", "VICTORY") and event.key == pygame.K_RETURN:
                    reset_run(current_level)
                    game_state_ref[0] = "PLAYING"

        game_state = game_state_ref[0]
        if shoot_cooldown > 0:
            shoot_cooldown -= 1

        pointer_points = list(active_touches.values()) + collect_pointer_points(win_size)
        left_held = any(BTN_LEFT.collidepoint(p) for p in pointer_points)
        right_held = any(BTN_RIGHT.collidepoint(p) for p in pointer_points)
        dash_held = any(BTN_DASH.collidepoint(p) for p in pointer_points)
        jump_held = any(BTN_JUMP.collidepoint(p) for p in pointer_points)
        shoot_held = any(BTN_SHOOT.collidepoint(p) for p in pointer_points)

        if game_state == "PLAYING":
            if not boss_arena_locked and player.rect.centerx >= BOSS_ARENA_START - 40:
                boss_arena_locked = True
                elevated_platforms.empty()
                coins.empty()
                spikes.empty()
                projectiles.empty()
                cam_x = BOSS_ARENA_START

            keys = pygame.key.get_pressed()
            if player.dash_timer <= 0:
                if keys[pygame.K_LEFT] or keys[pygame.K_a] or left_held:
                    player.vel_x = -player.move_speed
                    player.direction = -1
                elif keys[pygame.K_RIGHT] or keys[pygame.K_d] or right_held:
                    player.vel_x = player.move_speed
                    player.direction = 1
                else:
                    player.vel_x = 0

            if dash_held:
                player.try_dash()

            if jump_held:
                player.queue_jump()

            if shoot_held and shoot_cooldown == 0:
                if try_shoot_bullet(player, bullets):
                    shoot_cooldown = player.shoot_cooldown_max

            active_platforms = list(ground_platforms)
            if not boss_arena_locked:
                active_platforms.extend(elevated_platforms)
            min_player_x = BOSS_ARENA_START if boss_arena_locked else 0
            player.update(active_platforms, min_x=min_player_x, max_x=BASE_WIDTH if G.get("cave") else WORLD_WIDTH)
            bullets.update()
            projectiles.update()
            if not boss_arena_locked and not G.get("cave"):
                spikes.add(*[t for t in TRAPS if not t.alive()])
            for sp in list(spikes):
                sp.update()

            for e in list(enemies):
                e.update(player, ground_y, spikes, projectiles, arena_locked=boss_arena_locked)

            if boss_arena_locked:
                cam_x = BOSS_ARENA_START
            elif G.get("cave"):
                cam_x = 0
            else:
                target_cam = player.rect.centerx - BASE_WIDTH // 2
                cam_x = max(0, min(BOSS_ARENA_START, target_cam))

            for b in list(bullets):
                hit_enemies = b.targets(enemies)
                if hit_enemies:
                    for e in hit_enemies:
                        if e.etype == "boss" and not boss_arena_locked:
                            continue   # الزعيم محمي قبل دخول ساحته
                        e.hp -= b.damage
                        e.hit_flash = 5
                        if e.hp <= 0 and e.etype == "boss" and e.wave < e.waves:
                            e.wave += 1
                            e.hp = e.max_hp
                            player.health = min(player.max_health, player.health + 2)   # قلوب بين الموجات
                            add_fx(player.rect.center, "+2 صحة" if AR_FONT else "+2 HP", RED)
                            spikes.empty()
                            projectiles.empty()
                            player.invulnerable_frames = 90
                            player.ammo, player.reload_timer = player.mag_size, 0
                            story["seen"].discard((G["mode"], current_level, f"wave{e.wave}"))
                            open_story(f"wave{e.wave}", "PLAYING")
                        elif e.hp <= 0:
                            e.kill()
                            player.score += 40 if e.etype != "boss" else 350
                            add_fx(e.rect.center, "+40" if e.etype != "boss" else "+350", GOLD)
                            if e.etype == "boss":
                                SFX.play("boss_ko")
                                spikes.empty()
                                projectiles.empty()
                            else:
                                SFX.play("hit")
                                if random.random() < 0.15 or getattr(e, 'loot', False):
                                    coins.add(Heart(e.rect.center))
                        else:
                            SFX.play("hit")

            if G.get("enter_cave"):
                G["cave"] = {"saved": (elevated_platforms, enemies, coins, portal_group, backdrop_tile), "back": G["enter_cave"], "n": 0}
                G["enter_cave"] = 0
                dirt, top = CAVE_PLATFORMS[G['mode']]
                elevated_platforms = pygame.sprite.Group(Platform(170, 290, 160, 22, dirt, top), Platform(630, 290, 160, 22, dirt, top))
                enemies, coins, portal_group = pygame.sprite.Group(), pygame.sprite.Group(), pygame.sprite.GroupSingle()
                backdrop_tile = cave_backdrop()
                spikes.empty()
                projectiles.empty()
                bullets.empty()
                player.rect.x, cam_x = 80, 0
                player.invulnerable_frames = 90
            cave = G.get("cave")
            if cave and not enemies:
                if cave["n"] <= cave_waves(current_level):
                    cave["n"] += 1
                    if cave["n"] > cave_waves(current_level):
                        elevated_platforms.empty()   # ساحة مفتوحة لنصف الزعيم
                    for number in range(cave_size(cave["n"], current_level)):
                        enemies.add(cave_monster(number, current_level, ground_y, cave["n"]))
                    player.invulnerable_frames = max(player.invulnerable_frames, 45)
                elif not cave.get("portal"):
                    cave["portal"] = pygame.Rect(450, ground_y - 88, 62, 88)
                    G["chest"] = pygame.Rect(230, ground_y - 46, 64, 46)
                    projectiles.empty()
                    SFX.play("upgrade")
                elif not G.get("chest") and player.rect.colliderect(cave["portal"].inflate(-34, -20)):
                    leave_cave(player)
                    elevated_platforms, enemies, coins, portal_group, backdrop_tile = cave["saved"]
                    G["cave"] = None
                    player.rect.centerx = cave["back"] + 60
                    player.health = player.max_health
                    player.score += 100 + current_level * 8
                    player.invulnerable_frames = 90
                    projectiles.empty()
                    bullets.empty()
                    SFX.play("upgrade")

            boss_alive = any(e.etype == "boss" for e in enemies)

            for e in enemies:
                if pygame.sprite.collide_rect(player, e):
                    G['hit_from'] = e.rect.centerx
                    if player.take_damage() and player.health <= 0:
                        sync_bank_score()
                        game_state_ref[0] = "GAME_OVER"

            for proj in projectiles:
                if pygame.sprite.collide_rect(player, proj):
                    G['hit_from'] = proj.rect.centerx
                    proj.kill()
                    if player.take_damage() and player.health <= 0:
                        sync_bank_score()
                        game_state_ref[0] = "GAME_OVER"

            for sp in spikes:
                if sp.is_active and player.rect.colliderect(sp.rect):
                    G['hit_from'] = sp.rect.centerx
                    if player.take_damage() and player.health <= 0:
                        sync_bank_score()
                        game_state_ref[0] = "GAME_OVER"

            hit_coins = pygame.sprite.spritecollide(player, coins, True, touches)
            coins.update()
            for c in hit_coins:
                player.score += c.value
                if c.value:
                    add_fx(c.rect.center, f"+{c.value}", GOLD)
                if isinstance(c, Burrow):
                    c.open(enemies, current_level)
                if isinstance(c, Heart):
                    player.health = min(player.max_health, player.health + 1)
                SFX.play("coin")

            if not boss_alive and pygame.sprite.spritecollide(player, portal_group, False):
                SFX.play("portal")
                if current_level >= upgrades[mode_key()]:
                    if current_level % 5 == 0:
                        player.score += 500
                    G["pending"] = current_level % 10 == 0
                    upgrades[mode_key()] = min(TOTAL_LEVELS, current_level + 1)
                won = current_level
                won_stars = player.health
                finish_level(current_level, player, upgrades)
                banner = G["banner"]
                if current_level >= TOTAL_LEVELS:
                    upgrades["cleared"] |= 1 << G["mode"]
                sync_bank_score()
                if current_level < TOTAL_LEVELS:
                    current_level += 1
                    cam_x = 0
                    boss_arena_locked = False
                    bullets.empty()
                    spikes.empty()
                    projectiles.empty()
                    ground_platforms, elevated_platforms, enemies, coins, portal_group, theme_name, bg_color, ground_y, backdrop_tile, style = build_level(current_level)
                    place_player_on_ground(player, ground_y)
                    G["banner"] = banner
                else:
                    game_state_ref[0] = "VICTORY"

            if player.rect.top > BASE_HEIGHT:
                player.health = 0
                SFX.play("hurt")
                sync_bank_score()
                game_state_ref[0] = "GAME_OVER"

        if G.get("pending") and game_state_ref[0] in ("PLAYING", "VICTORY"):
            G["back"] = game_state_ref[0]
            game_state_ref[0] = "REWARD"
        elif game_state_ref[0] == "PLAYING":
            open_story("boss" if boss_arena_locked else "start", "PLAYING")
        elif game_state_ref[0] == "VICTORY":
            open_story("end", "VICTORY")

        G["lite"] = bool(low_quality() and game_state_ref[0] == "PLAYING" and not G.get("anim"))

        game_state = game_state_ref[0]
        ticks = pygame.time.get_ticks()
        draw_parallax_backdrop(canvas, cam_x, backdrop_tile, style, ticks)
        if game_state != "PLAYING":   # أرضية كاملة بالقوائم بدل الشريط الفاضي
            for ground_part in ground_platforms:
                canvas.blit(ground_part.image, (0, ground_part.rect.y))

        if game_state == "START":
            draw_menu_art(canvas, upgrades)
            draw_touch_button(canvas, BTN_ACTION, "START GAME", font_btn, fill=(35, 75, 135), border=GOLD)
            draw_touch_button(canvas, BTN_SHOP_OPEN, "UPGRADES", font_btn, fill=(85, 55, 25), border=CYAN)

        elif game_state == "DIALOG":
            draw_dialog(canvas, current_level, story["lines"][min(story["i"], len(story["lines"]) - 1)])

        elif game_state == "REWARD":
            draw_reward(canvas)

        elif game_state == "LEVELS":
            draw_level_map(canvas, upgrades[mode_key()])

        elif game_state == "PAUSED":
            canvas.blit(paused_frame, (0, 0))
            draw_touch_button(canvas, BTN_RESUME, "RESUME", font_btn, fill=(35, 105, 65), border=GOLD)
            draw_touch_button(canvas, BTN_SOUND, "SOUND: OFF" if SFX.muted else "SOUND: ON", font_btn, fill=(35, 75, 135), border=CYAN)
            draw_touch_button(canvas, BTN_MAP, "LEVELS", font_btn, fill=(120, 25, 35), border=WHITE)

        elif game_state == "SHOP":
            overlay = pygame.Surface((BASE_WIDTH, BASE_HEIGHT), pygame.SRCALPHA)
            overlay.fill((12, 14, 24, 225))
            canvas.blit(overlay, (0, 0))

            hdr = font_title.render(f"ABILITY SHOP  |  POINTS: {upgrades['bank_score']}", True, GOLD)
            canvas.blit(hdr, (36, 20))
            draw_touch_button(canvas, BTN_SHOP_RESET, "RESET LVL", font_small, fill=(95, 30, 40), border=RED)

            for key, label, max_lv, card_rect, btn_rect in get_upgrade_rects():
                lv = upgrades[key]
                pygame.draw.rect(canvas, (26, 30, 48), card_rect, border_radius=12)
                pygame.draw.rect(canvas, GOLD if lv >= max_lv else (80, 120, 175), card_rect, width=2, border_radius=12)

                lbl_surf = font_btn.render(label, True, WHITE)
                lv_surf = font_hud.render(f"Level: {lv}/{max_lv}", True, CYAN)
                canvas.blit(lbl_surf, (card_rect.x + 18, card_rect.y + 3))
                canvas.blit(lv_surf, (card_rect.x + 18, card_rect.y + 30))

                for b in range(max_lv):
                    bx = card_rect.x + 250 + b * 22
                    by = card_rect.y + 20
                    pygame.draw.rect(canvas, GOLD if b < lv else (55, 62, 82), (bx, by, 16, 14), border_radius=3)

                if lv >= max_lv:
                    draw_touch_button(canvas, btn_rect, "MAX", font_hud, fill=(35, 90, 55), border=GOLD)
                else:
                    cost = get_upgrade_cost(key, lv)
                    can_buy = upgrades["bank_score"] >= cost
                    draw_touch_button(
                        canvas,
                        btn_rect,
                        f"{cost} PTS",
                        font_hud,
                        fill=(35, 105, 65) if can_buy else (55, 45, 50),
                        border=GOLD if can_buy else (120, 120, 130),
                    )

            draw_touch_button(canvas, BTN_SHOP_BACK, "BACK", font_btn, fill=(40, 65, 110), border=WHITE)

        elif game_state == "PLAYING":
            if current_level == 1 and G["mode"] == 0 and not G.get("cave"):
                draw_village(canvas, cam_x, ground_y)
            if G.get("cave"):
                canvas.blit(cave_floor(), (0, ground_y))
            else:
                for p in ground_platforms:
                    canvas.blit(p.image, (p.rect.x - cam_x, p.rect.y))
            if not boss_arena_locked:
                for p in elevated_platforms:
                    canvas.blit(p.image, (p.rect.x - cam_x, p.rect.y))
                for c in coins:
                    canvas.blit(c.image, (c.rect.x - cam_x, c.rect.y))
            else:
                wall_x = int(BOSS_ARENA_START - cam_x)
                pygame.draw.rect(canvas, GOLD, (wall_x, 46, 6, ground_y - 46))

            for sp in spikes:
                sp.draw(canvas, cam_x)
            if not any(e.etype == "boss" for e in enemies):
                for pt in portal_group:
                    canvas.blit(pt.image, (pt.rect.x - cam_x, pt.rect.y))
            for e in enemies:
                canvas.blit(e.image, (e.rect.x - cam_x, e.rect.y))
                e.draw_boss_bar(canvas, cam_x)
            for proj in projectiles:
                canvas.blit(proj.image, (proj.rect.x - cam_x, proj.rect.y))
            for b in bullets:
                canvas.blit(b.image, (b.rect.x - cam_x, b.rect.y))
            player.draw_with_effects(canvas, cam_x)
            draw_fx(canvas, cam_x)

            pygame.draw.rect(canvas, (12, 12, 22), (0, 0, BASE_WIDTH, 46))
            wave_info = "".join(f"  WAVE {e.wave}/{e.waves}" for e in enemies if e.etype == "boss" and boss_arena_locked and e.waves > 1)
            if G.get("cave"):
                wave_info = f"  CAVE {min(G['cave']['n'], cave_waves(current_level))}/{cave_waves(current_level)}"
            lvl_text = font_hud.render(f"STAGE: {current_level}/{TOTAL_LEVELS} - {theme_name}" if not wave_info else f"STAGE: {current_level}{wave_info}", True, GOLD)
            score_text = font_hud.render(f"PTS: {player.score}", True, WHITE)
            ammo_txt = "RELOAD" if player.reload_timer > 0 else f"AMMO:{player.ammo}"
            ammo_col = ORANGE if player.reload_timer > 0 else CYAN
            ammo_text = font_hud.render(ammo_txt, True, ammo_col)
            hp_label = font_hud.render("HP:", True, RED)

            canvas.blit(lvl_text, (16, 13))
            canvas.blit(score_text, (415, 13))
            canvas.blit(ammo_text, (535, 13))
            canvas.blit(hp_label, (685, 13))
            for i in range(max(0, player.health)):
                draw_heart(canvas, 728 + i * (32 if player.max_health <= 5 else 23), 19, size=9, color=RED)
            draw_touch_button(canvas, BTN_PAUSE, "II", font_btn, fill=(40, 40, 60), border=WHITE)

            draw_touch_button(canvas, BTN_LEFT, "", font_btn, active=left_held, icon="left")
            draw_touch_button(canvas, BTN_RIGHT, "", font_btn, active=right_held, icon="right")
            draw_touch_button(
                canvas,
                BTN_DASH,
                "DASH",
                font_small,
                active=dash_held or player.dash_timer > 0,
                fill=(25, 65, 95) if player.dash_cooldown == 0 else (45, 45, 58),
                border=CYAN if player.dash_cooldown == 0 else (110, 110, 125),
            )
            draw_touch_button(canvas, BTN_JUMP, "", font_btn, active=jump_held, fill=(25, 70, 45), border=WHITE, icon="jump")
            draw_touch_button(
                canvas,
                BTN_SHOOT,
                "RLD" if player.reload_timer > 0 else "",
                font_hud,
                active=shoot_held,
                fill=(95, 55, 25) if player.reload_timer > 0 else (40, 85, 145),
                border=ORANGE if player.reload_timer > 0 else GOLD,
                icon=None if player.reload_timer > 0 else "shoot",
            )

        elif game_state == "GAME_OVER":
            over_text = font_title.render("GAME OVER", True, RED)
            score_text = font_hud.render(f"POINTS BANK: {upgrades['bank_score']}", True, WHITE)
            canvas.blit(over_text, (BASE_WIDTH // 2 - over_text.get_width() // 2, 160))
            canvas.blit(score_text, (BASE_WIDTH // 2 - score_text.get_width() // 2, 215))
            draw_touch_button(canvas, BTN_ACTION, "PLAY AGAIN", font_btn, fill=(120, 25, 35), border=WHITE)
            draw_touch_button(canvas, BTN_SHOP_OPEN, "UPGRADES", font_btn, fill=(85, 55, 25), border=CYAN)

        elif game_state == "VICTORY":
            win_text = font_title.render("CONGRATULATIONS! YOU BEAT ALL 30 LEVELS!", True, GOLD)
            score_text = font_hud.render(f"FINAL POINTS: {upgrades['bank_score']}", True, WHITE)
            canvas.blit(win_text, (BASE_WIDTH // 2 - win_text.get_width() // 2, 155))
            canvas.blit(score_text, (BASE_WIDTH // 2 - score_text.get_width() // 2, 210))
            draw_touch_button(canvas, BTN_ACTION, "PLAY AGAIN", font_btn, fill=(35, 75, 135), border=GOLD)
            draw_touch_button(canvas, BTN_SHOP_OPEN, "UPGRADES", font_btn, fill=(85, 55, 25), border=CYAN)

        present()
        await asyncio.sleep(0)
        clock.tick(30 if G.get("lite") else 60)

    pygame.quit()
    sys.exit()

	# ===== تحديث: إصلاحات + رسومات. الصق هذا كله فوق سطر: if __name__ == "__main__": =====

# --- الصوت: pre_init لازم يكون قبل init ---

# --- اللمس كان يُحسب مرتين (لمس + ماوس وهمي) فيشتري الترقية مرتين ---
_event_get = pygame.event.get
def _events_no_fake_mouse(*a, **k):
    return [e for e in _event_get(*a, **k)
            if not (e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and getattr(e, "touch", False))]
pygame.event.get = _events_no_fake_mouse

# --- اللاعب: القفز المزدوج التلقائي، رجفة الوقوف، ترقية الضرر والسرعة ---
_p_init, _p_update = Player.__init__, Player.update
def _player_init(self, upgrades):
    _p_init(self, upgrades)
    self.bullet_damage = 1 + 0.5 * upgrades["dmg"]
    self.frame, self.last_jump_call = 10, 0

def _player_jump(self):
    if self.frame - self.last_jump_call > 1:   # ضغطة جديدة فقط، مو ضغط مستمر
        self.jump_buffer_timer = 8
    self.last_jump_call = self.frame

def _player_update(self, *a, **k):
    self.frame += 1
    self.vel_x = math.copysign(math.floor(abs(self.vel_x) + 0.5), self.vel_x)
    if self.on_ground and self.vel_y == 0:
        self.vel_y = 0.3
    _p_update(self, *a, **k)
Player.__init__, Player.queue_jump, Player.update = _player_init, _player_jump, _player_update

_b_init = Bullet.__init__
def _bullet_init(self, x, y, direction, damage=1):
    _b_init(self, x, y, direction, damage)
    self.damage, self.speed = damage, 10 * direction
Bullet.__init__ = _bullet_init


# --- أدوات الرسم ---
def _shade(surf):
    """إضاءة من فوق وظل من تحت"""
    out = surf.copy()
    w, h = out.get_size()
    for y in range(h):
        v = int(255 - 105 * (y / h) ** 1.3)
        out.fill((v, v, v, 255), (0, y, w, 1), special_flags=pygame.BLEND_RGBA_MULT)
    return out

def _outline(surf, color=(8, 6, 12)):
    w, h = surf.get_size()
    out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
    sil = pygame.mask.from_surface(surf).to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
    for d in ((0, 2), (4, 2), (2, 0), (2, 4)):
        out.blit(sil, d)
    out.blit(surf, (2, 2))
    return out

for _k in list(KNIGHT_FRAMES):
    KNIGHT_FRAMES[_k] = _shade(KNIGHT_FRAMES[_k])

# --- خفاش واقعي بأجنحة ترفرف ---
def _bat_frame(flap):
    s = pygame.Surface((256, 160), pygame.SRCALPHA)
    lift = math.sin(flap) * 46
    for side in (-1, 1):
        def P(x, y, k=1.0):
            return (128 + side * x, y - lift * k)
        wrist = P(58, 52, 0.7)
        tips = [P(124, 50), P(108, 98, 0.8), P(76, 112, 0.5)]
        wing = [(128 + side * 12, 70), wrist, tips[0], P(100, 70, .8), tips[1],
                P(80, 82, .6), tips[2], P(50, 92, .3), (128 + side * 14, 104)]
        pygame.draw.polygon(s, (66, 40, 56), wing)
        pygame.draw.lines(s, (30, 16, 26), True, wing, 3)
        pygame.draw.line(s, (128, 88, 98), (128 + side * 12, 74), wrist, 7)
        for t in tips:
            pygame.draw.line(s, (128, 88, 98), wrist, t, 4)
        pygame.draw.polygon(s, (50, 34, 42), [(128 + side * 6, 52), (128 + side * 26, 16), (128 + side * 24, 62)])
        pygame.draw.polygon(s, (150, 82, 92), [(128 + side * 11, 50), (128 + side * 23, 27), (128 + side * 21, 56)])
    pygame.draw.ellipse(s, (48, 34, 40), (104, 66, 48, 66))
    pygame.draw.circle(s, (66, 48, 54), (128, 66), 24)
    rng = random.Random(7)
    for _ in range(110):  # فرو
        x, y = rng.randint(110, 145), rng.randint(72, 122)
        pygame.draw.line(s, (104, 80, 80), (x, y), (x + rng.randint(-2, 2), y + 5), 2)
    for side in (-1, 1):
        pygame.draw.circle(s, (255, 60, 40), (128 + side * 10, 62), 5)
        pygame.draw.circle(s, (255, 220, 190), (128 + side * 9, 60), 2)
        pygame.draw.polygon(s, WHITE, [(128 + side * 8, 78), (128 + side * 3, 78), (128 + side * 5, 90)])
    return pygame.transform.smoothscale(s, (80, 50))

BAT_FRAMES = [_bat_frame(i * math.tau / 8) for i in range(8)]

# --- زعيم مختلف وواضح لكل مرحلة ---
BOSS_NAMES = ["Forest Brute", "Crimson Lord", "Cave Horror", "Ruin Guardian", "Magma Fiend",
              "Frost Giant", "Grave King", "Crystal Golem", "Iron Warden", "Sky Titan",
              "Obsidian Demon", "Marsh Beast", "Sand Tyrant", "Ice Warlord", "Ash Reaver",
              "Emerald Ogre", "Storm Caller", "Blood Butcher", "Astral Devil", "DRAGON KING"]


_old_enemy_surface = create_enemy_surface
def create_enemy_surface(enemy_type, tier=1, facing=1):
    if enemy_type == "bat":
        return BAT_FRAMES[0]
    return _outline(_shade(_old_enemy_surface(enemy_type, tier, facing)))

_e_init, _e_update, _e_bar = Enemy.__init__, Enemy.update, Enemy.draw_boss_bar
def _enemy_init(self, x, y, etype, hp=1, level_num=1, bounds=None):
    _e_init(self, x, y, etype, hp, level_num, bounds)
    if etype == "boss":
        bottom = self.rect.bottom
        self.image = _boss_surface(level_num)
        self.rect = self.image.get_rect(x=x, bottom=bottom)
    else:
        self.speed = random.choice([1, 2])
    self.base, self.drawn = None, None

def _enemy_update(self, *a, **k):
    if self.base is not None and self.image is self.drawn:
        self.image = self.base
    _e_update(self, *a, **k)
    if self.etype == "bat":
        self.image = BAT_FRAMES[(pygame.time.get_ticks() // 55) % 8]
    self.base = self.drawn = self.image
    if self.hit_flash > 0:  # وميض عند الإصابة
        self.drawn = self.image.copy()
        self.drawn.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.image = self.drawn

def _boss_bar(self, surface, cam_x):
    if self.etype != "boss":
        return
    _e_bar(self, surface, cam_x)
    name = load_font(15, True).render(BOSS_NAMES[self.level_num - 1], True, WHITE, (12, 12, 22))
    surface.blit(name, name.get_rect(midbottom=(self.rect.centerx - cam_x, self.rect.top - 20)))
Enemy.__init__, Enemy.update, Enemy.draw_boss_bar = _enemy_init, _enemy_update, _boss_bar

# --- أرضيات ومنصات بحجارة وعشب ---
_plat_init = Platform.__init__
def _platform_init(self, x, y, w, h, dirt, top):
    _plat_init(self, x, y, w, h, dirt, top)
    img, rng = self.image, random.Random(x * 17 + y)
    img.fill(clamp_rgb(*(c * 0.65 for c in dirt)))
    for row in range(8, h, 11):
        sx = -rng.randint(0, 14)
        while sx < w:
            sw, d = rng.randint(14, 30), rng.randint(-16, 18)
            stone = clamp_rgb(*(c + d for c in dirt))
            pygame.draw.rect(img, stone, (sx, row, sw - 2, 10), border_radius=4)
            pygame.draw.line(img, clamp_rgb(*(c + 30 for c in stone)), (sx + 3, row + 1), (sx + sw - 6, row + 1))
            sx += sw
    pygame.draw.rect(img, top, (0, 0, w, 8))
    for gx in range(0, w, 3):
        c = clamp_rgb(*(v + rng.randint(-35, 40) for v in top))
        pygame.draw.line(img, c, (gx, 9 + rng.randint(0, 5)), (gx + rng.randint(-2, 2), rng.randint(0, 3)), 2)
Platform.__init__ = _platform_init


# update2.py : تسريع + وحوش أوضح + متجر سكنات + إلغاء ترقية الضربة
import functools

# ---------- 1) التسريع ----------
load_font = functools.lru_cache(maxsize=None)(load_font)   # كان الخط يتحمّل كل إطار
canvas = canvas.convert()
BAT_FRAMES = [f.convert_alpha() for f in BAT_FRAMES]

_scale, _BUF = pygame.transform.scale, [None]
def _fast_scale(src, size, *a):
    if src is canvas and not a:
        if _BUF[0] is None or _BUF[0].get_size() != tuple(size):
            _BUF[0] = pygame.Surface(size).convert()
        return _scale(src, size, _BUF[0])
    return _scale(src, size, *a)
pygame.transform.scale = _fast_scale

_backdrop = build_backdrop_tile

_plat2 = Platform.__init__
def _plat_fast(self, *a):
    _plat2(self, *a)
    self.image = self.image.convert_alpha()
Platform.__init__ = _plat_fast

# ---------- 2) وحوش أوضح ----------
def _goblin():
    s = pygame.Surface((64, 60), pygame.SRCALPHA)
    skin, dark = (104, 176, 62), (58, 108, 40)
    for x in (20, 36):
        pygame.draw.rect(s, dark, (x, 46, 9, 13), border_radius=3)
    pygame.draw.rect(s, (130, 76, 40), (18, 30, 30, 22), border_radius=7)
    pygame.draw.rect(s, (70, 40, 22), (18, 42, 30, 5))
    pygame.draw.rect(s, GOLD, (30, 41, 7, 7))
    for ear in ([(20, 12), (2, 6), (18, 26)], [(44, 12), (62, 6), (46, 26)]):
        pygame.draw.polygon(s, skin, ear)
    pygame.draw.ellipse(s, skin, (16, 4, 32, 30))
    for x in (28, 41):
        pygame.draw.circle(s, (255, 225, 60), (x, 16), 4)
        pygame.draw.circle(s, BLACK, (x + 1, 16), 2)
    pygame.draw.line(s, dark, (22, 9), (32, 13), 3)
    pygame.draw.line(s, dark, (46, 9), (37, 13), 3)
    pygame.draw.rect(s, (60, 16, 16), (28, 24, 15, 5))
    for x in (29, 39):
        pygame.draw.polygon(s, WHITE, [(x, 29), (x + 3, 29), (x + 1, 22)])
    pygame.draw.line(s, skin, (44, 36), (54, 42), 7)
    pygame.draw.polygon(s, (215, 225, 235), [(52, 42), (56, 40), (63, 22), (57, 24)])
    return s

def _ghost():
    s = pygame.Surface((54, 56), pygame.SRCALPHA)
    body = (225, 240, 255, 225)
    pygame.draw.circle(s, body, (27, 24), 22)
    pygame.draw.polygon(s, body, [(5, 24), (49, 24), (51, 54), (42, 45), (34, 54), (27, 45), (19, 54), (11, 45), (2, 54)])
    for x in (25, 40):
        pygame.draw.ellipse(s, (20, 24, 44), (x - 5, 15, 10, 14))
        pygame.draw.circle(s, (90, 230, 255), (x + 1, 22), 3)
    pygame.draw.ellipse(s, (20, 24, 44), (28, 33, 11, 9))
    return s

_MON = {}
for _n, _f in (("goblin", _goblin), ("ghost", _ghost)):
    _right = _outline(_shade(_f())).convert_alpha()
    _MON[_n, 1], _MON[_n, -1] = _right, pygame.transform.flip(_right, True, False)

_surf2 = create_enemy_surface
def create_enemy_surface(enemy_type, tier=1, facing=1):
    if (enemy_type, facing) in _MON:
        return _MON[enemy_type, facing]
    return _surf2(enemy_type, tier, facing)

# ---------- 3) إلغاء ترقية الضربة (مع إرجاع نقاطها) ----------
UPGRADE_DEFS = [u for u in UPGRADE_DEFS if u[0] != "dmg"]
DEFAULT_UPGRADES.update({"owned": 1, "skin": 0})

_load = load_save_data
def load_save_data():
    d = _load()
    if d["dmg"]:
        d["bank_score"] += sum(1200 + 850 * i for i in range(d["dmg"]))
        d["dmg"] = 0
        save_data(d)
    return d

# ---------- 4) متجر السكنات ----------
# (الاسم، السعر، لون الدرع، ظل الدرع، العباءة، ظل العباءة)
SKINS = [
    ("CLASSIC", 0, None),
    ("EMERALD", 2500, ((40, 170, 100), (18, 82, 52), (235, 190, 50), (150, 110, 20))),
    ("SHADOW", 5000, ((70, 66, 90), (30, 26, 44), (140, 60, 200), (76, 28, 120))),
    ("INFERNO", 8000, ((205, 62, 30), (110, 24, 14), (255, 150, 30), (180, 80, 10))),
    ("ROYAL GOLD", 12000, ((232, 184, 40), (140, 100, 16), (240, 240, 250), (160, 170, 195))),
]
_frames = {}

_S = {"bank": None, "player": None, "menu": False, "open": False}
_p2 = Player.__init__
def _player_skin(self, upgrades):
    KNIGHT_FRAMES.update(skin_frames(upgrades.get("skin", 0)))
    _p2(self, upgrades)
    _S["bank"], _S["player"] = upgrades, self
Player.__init__ = _player_skin

BTN_SKINS = pygame.Rect(BASE_WIDTH // 2 - 120, 388, 240, 46)
BTN_CLOSE = pygame.Rect(BASE_WIDTH // 2 - 110, 372, 220, 52)
BTN_SHOP_RESET = pygame.Rect(-900, -900, 1, 1)   # أُلغي الزر حتى لا يمسح السكنات


_button = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _button(surface, rect, label, font, *a, **k)
    if label == "START GAME":
        _S["menu"] = True
    elif _S["menu"] and rect == BTN_SHOP_OPEN:
        _button(surface, BTN_SKINS, "SKINS", font, fill=(80, 35, 100), border=GOLD)
        if _S["open"]:
            _draw_skins(surface)


_get2 = pygame.event.get
def _events_skins(*a, **k):
    on_menu, _S["menu"] = _S["menu"], False
    out = []
    for e in _get2(*a, **k):
        if on_menu and e.type in (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN):
            if e.type == pygame.FINGERDOWN:
                w, h = pygame.display.get_surface().get_size()
                raw = (int(e.x * w), int(e.y * h))
            else:
                raw = e.pos
            if _click(window_to_game_pos(raw, pygame.display.get_surface().get_size())):
                continue
        if _S["open"] and e.type == pygame.KEYDOWN:
            continue
        out.append(e)
    return out
pygame.event.get = _events_skins


# ---------- 5) فارس وخلفية بدقة أعلى، وحوش أصغر، زعيم متحرك ----------
INK = (16, 14, 28)

def _knight(pose, step, armor, shade, cape, cape2):
    s = pygame.Surface((44, 36), pygame.SRCALPHA)
    hi = clamp_rgb(*(c + 85 for c in armor))
    steel, skin = (222, 232, 245), (226, 170, 130)
    P = lambda c, pts: pygame.draw.polygon(s, c, pts)
    R = lambda c, *r: pygame.draw.rect(s, c, r)
    L = lambda c, a, b, w=1: pygame.draw.line(s, c, a, b, w)
    low = 6 if pose == "dash" else (1 if pose == "run" and step % 2 else 0)
    wave = (0, 2, 3, 1)[step % 4]
    far = 4 if pose in ("run", "jump", "dash") else 0
    # العباءة
    P(cape, [(17, 13 + low), (23, 13 + low), (19, 29), (8 - far, 30 - wave), (11 - far, 23 - wave), (6 - far, 24 - far - wave)])
    P(cape2, [(17, 17 + low), (19, 29), (9 - far, 30 - wave), (13, 24)])
    # الأرجل
    if pose == "run":
        legs = [((19, 17), (23, 26)), ((21, 23), (19, 24)), ((23, 26), (17, 19)), ((21, 20), (23, 23))][step % 4]
        feet = [(legs[0][1] - 5, 33), (legs[1][1] + 1, 31 if step % 2 else 33)]
    elif pose == "jump":
        feet = [(15, 29), (27, 30)]
    elif pose == "dash":
        feet = [(8, 33), (31, 33)]
    else:
        feet = [(17, 33), (25, 33)]
    for i, (fx, fy) in enumerate(feet):
        c = shade if i == 0 else armor
        L(c, (21 + i * 2, 24 + low // 2), (fx, fy - 2), 4)
        R(shade, fx - 1, fy - 2, 6, 3)
        R(hi, fx + 1, fy - 2, 2, 1)
    # الجذع
    y = 13 + low
    P(armor, [(17, y), (27, y), (28, y + 6), (25, y + 11), (19, y + 11), (17, y + 7)])
    R(shade, 17, y + 2, 3, 8)
    R(hi, 22, y + 1, 4, 3)
    R((110, 72, 36), 18, y + 8, 10, 2)
    R((246, 198, 60), 22, y + 8, 2, 2)
    R(cape, 21, y + 10, 4, 4)
    pygame.draw.circle(s, armor, (18, y + 2), 3)
    R(hi, 17, y, 2, 1)
    # الخوذة
    h = low + (1 if pose == "dash" else 0)
    pygame.draw.ellipse(s, armor, (17, 2 + h, 12, 12))
    R(shade, 17, 8 + h, 4, 5)
    R(hi, 21, 3 + h, 4, 2)
    R(skin, 24, 8 + h, 4, 4)
    R(INK, 23, 7 + h, 6, 2)
    R(steel, 26, 9 + h, 1, 4)
    L(cape, (20, 2 + h), (15, 5 + h), 3)
    # اليد والسيف
    hand, tip = {"atk": ((31, y + 3), (41, y + 2)), "jump": ((29, y - 3), (33, 1)),
                 "dash": ((31, y + 4), (42, y + 6))}.get(pose, ((29, y + 7 + (step % 2 if pose == "run" else 0)), (36, y + 14)))
    L(armor, (24, y + 3), hand, 4)
    if pose in ("atk", "dash", "jump"):
        L(steel, hand, tip, 3)
        L(WHITE, hand, tip, 1)
        L((246, 198, 60), (hand[0], hand[1] - 3), (hand[0], hand[1] + 3), 2)
    pygame.draw.circle(s, hi, hand, 2)
    if pose == "atk":  # وميض الطلقة
        for r, c in ((4, (70, 160, 255)), (3, (150, 225, 255)), (1, WHITE)):
            pygame.draw.circle(s, c, (39, y + 2), r)
    return pygame.transform.scale(_outline(s, INK), (72, 60))

def skin_frames(i):
    if i not in _frames:
        col = SKINS[i][2] or ((64, 116, 196), (30, 54, 108), (200, 34, 44), (122, 16, 28))
        poses = {"idle": ("idle", 0), "jump": ("jump", 0), "atk": ("atk", 0), "dash": ("dash", 0)}
        poses.update({f"run{n + 1}": ("run", n) for n in range(4)})
        f = {}
        for name, (pose, step) in poses.items():
            f[name + "_r"] = _knight(pose, step, *col).convert_alpha()
            f[name + "_l"] = pygame.transform.flip(f[name + "_r"], True, False)
        _frames[i] = f
    return _frames[i]
_frames.clear()
KNIGHT_FRAMES.update(skin_frames(0))

def _draw_knight(self, surface, cam_x):
    for p in self.particles:
        p.draw(surface, cam_x)
    if self.invulnerable_frames % 4 >= 2:
        return
    if self.dash_timer > 0: pose = "dash"
    elif self.attack_anim_frames > 0: pose = "atk"
    elif not self.on_ground: pose = "jump"
    elif abs(self.vel_x) > 0.1: pose = f"run{(pygame.time.get_ticks() // 90) % 4 + 1}"
    else: pose = "idle"
    img = KNIGHT_FRAMES[f"{pose}_{'r' if self.direction == 1 else 'l'}"]
    surface.blit(img, img.get_rect(midbottom=(self.rect.centerx - cam_x, self.rect.bottom + 2)))
Player.draw_with_effects = _draw_knight

# --- الخلفية ---
def _mix(a, b, t):
    return clamp_rgb(*(x + (y - x) * t for x, y in zip(a, b)))

def build_backdrop_tile(bg, style, level):
    W, H = 640, 193
    s = pygame.Surface((W, H))
    rng = random.Random(level * 97)
    day = style == "forest"
    top = (62, 124, 196) if day else _mix(bg, (0, 0, 20), 0.3)
    bot = (150, 204, 236) if day else _mix(bg, (170, 90, 110), 0.35)
    leaf = (66, 140, 46) if day else _mix(LEVEL_THEMES[level - 1][2], (10, 20, 20), 0.5)
    for y in range(H):
        pygame.draw.line(s, _mix(top, bot, y / H), (0, y), (W, y))
    for y in range(56, 96, 2):
        for x in range((y // 2) % 3, W, 3):
            s.set_at((x, y), _mix(bot, WHITE, 0.25))

    def puff(cx, cy, r, base, amount):
        for k, t in enumerate((0.0, 0.18, 0.36)):
            pygame.draw.circle(s, _mix(base, amount, t), (cx - k * 2, cy - k * 2), max(2, r - k * 3))

    def cloud(cx, cy, size):
        col = (196, 218, 238) if day else _mix(bot, WHITE, 0.12)
        for dx, dy, r in ((-22, 4, 10), (-8, -3, 15), (10, 0, 13), (25, 5, 9), (2, 6, 14)):
            puff(cx + int(dx * size), cy + int(dy * size), int(r * size), col, WHITE if day else _mix(bot, WHITE, 0.45))

    for cx, cy, sz in ((140, 28, 0.9), (350, 40, 0.8), (500, 20, 0.6)):
        cloud(cx, cy, sz)
    for cx in range(60, W, 95):
        cloud(cx + rng.randint(-15, 15), 108 + rng.randint(-8, 8), 1.1)
    for base_y, tone, amp in ((118, 0.45, 34), (134, 0.2, 22)):
        col = _mix((48, 84, 140), bot, tone)
        pts, peaks = [(0, H), (0, base_y)], []
        for x in range(30, W, 46):
            peak = (x, base_y - rng.randint(8, amp))
            peaks.append(peak)
            pts += [peak, (x + 23, base_y + rng.randint(0, 8))]
        pygame.draw.polygon(s, col, pts + [(W, base_y), (W, H)])
        for px, py in peaks:
            pygame.draw.polygon(s, _mix(col, WHITE, 0.2), [(px, py), (px - 14, py + 18), (px - 3, py + 13), (px + 1, py + 22)])

    def speckle(cx, cy, rx, ry, n):
        for _ in range(n):
            a, d = rng.uniform(0, 6.28), rng.random() ** 0.5
            x, y = int(cx + math.cos(a) * rx * d), int(cy + math.sin(a) * ry * d)
            c = _mix(leaf, (210, 240, 110) if y < cy else (6, 30, 20), rng.uniform(0.1, 0.55))
            s.fill(c, (x, y, 2, 2))

    for x in range(0, W, 17):  # شجيرات
        puff(x, 150 + rng.randint(-3, 4), rng.randint(8, 13), _mix(leaf, INK, 0.2), _mix(leaf, WHITE, 0.2))
    for tx in (44, 590):  # أشجار كبيرة
        trunk = (122, 74, 40)
        pygame.draw.polygon(s, trunk, [(tx - 10, 165), (tx - 6, 80), (tx + 7, 80), (tx + 12, 165)])
        pygame.draw.line(s, trunk, (tx, 112), (tx + 22, 88), 6)
        for k in range(26):
            x = tx - 6 + k % 6 * 2
            pygame.draw.line(s, _mix(trunk, INK if k % 2 else (200, 140, 80), 0.4), (x, 92 + k * 2), (x, 102 + k * 2))
        for dx, dy, r in ((-22, 70, 22), (22, 72, 21), (0, 52, 30), (32, 92, 14), (-14, 40, 19), (16, 42, 18)):
            puff(tx + dx, dy, r, _mix(leaf, INK, 0.25), leaf)
            speckle(tx + dx, dy, r, r, r * 9)
    meadow = _mix(leaf, (160, 220, 90), 0.45)
    pygame.draw.rect(s, meadow, (0, 158, W, H - 158))
    for _ in range(2600):
        x, y = rng.randrange(W), rng.randrange(155, H)
        s.fill(_mix(meadow, WHITE if rng.random() < 0.4 else INK, rng.uniform(0.08, 0.3)), (x, y, 1, 3))
    return pygame.transform.scale(s, (W * 2, H * 2)).convert()

def _platform_pixel(self, x, y, w, h, dirt, top):
    pygame.sprite.Sprite.__init__(self)
    rng = random.Random(x * 31 + y)
    s = pygame.Surface((w // 2, h // 2))
    grass = _mix(top, (90, 190, 60), 0.35)
    soil = _mix(dirt, (140, 64, 30), 0.45)
    s.fill(soil)
    for _ in range(w * h // 14):
        px, py = rng.randrange(w // 2), rng.randrange(h // 2)
        s.fill(_mix(soil, (235, 150, 80) if rng.random() < 0.4 else INK, rng.uniform(0.2, 0.55)), (px, py, rng.randint(1, 3), 2))
    s.fill(grass, (0, 0, w // 2, 6))
    for px in range(w // 2):
        d = rng.randint(4, 9)
        pygame.draw.line(s, _mix(grass, INK, rng.uniform(0.05, 0.35)), (px, 5), (px, d))
        s.fill(_mix(grass, (225, 250, 130), rng.uniform(0.1, 0.7)), (px, rng.randint(0, 3), 1, 2))
    self.image = pygame.transform.scale(s, (w, h)).convert()
    self.rect = pygame.Rect(x, y, w, h)
Platform.__init__ = _platform_pixel

# --- وحوش أصغر ---
def _small(surf, k=0.66):
    return pygame.transform.smoothscale(surf, (int(surf.get_width() * k), int(surf.get_height() * k)))
BAT_FRAMES = [_small(f) for f in BAT_FRAMES]
_MON = {key: _small(v) for key, v in _MON.items()}

# --- زعيم متحرك يلتف حسب اتجاهه (الرسم الأصلي متجه لليمين) ---
_boss_cache = {}

def _boss_surface(level):
    return _boss_frames(level)[1][0]

_e3_init, _e3_update = Enemy.__init__, Enemy.update
def _boss_init(self, *a, **k):
    _e3_init(self, *a, **k)
    self.face = -1

def _boss_update(self, player, *a, **k):
    _e3_update(self, player, *a, **k)
    if self.etype != "boss":
        return
    if self.state != "patrol" or not k.get("arena_locked"):
        self.face = self.direction
    elif abs(player.rect.centerx - self.rect.centerx) > 20:  # بدون رجفة
        self.face = 1 if player.rect.centerx > self.rect.centerx else -1
    speed = 60 if self.state == "charge" else 100
    self.image = _boss_frames(self.level_num)[self.face][(pygame.time.get_ticks() // speed) % 8]
    self.base = self.drawn = self.image
    if self.hit_flash > 0:
        self.drawn = self.image.copy()
        self.drawn.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.image = self.drawn
Enemy.__init__, Enemy.update = _boss_init, _boss_update


# ---------- 6) المرور تحت المنصات والقفز من خلالها + أزرار شفافة ----------
_p6_init, _p6_collide = Player.__init__, Player.collide

def _player_small(self, upgrades):
    _p6_init(self, upgrades)
    self.rect = pygame.Rect(70, 210, 30, 40)   # جسم اللاعب أصغر من رسمته

def _one_way_collide(self, vel_x, vel_y, platforms):
    _p6_collide(self, vel_x, vel_y, [p for p in platforms if p.rect.h >= 40])
    if vel_y > 0:   # المنصة العالية توقفك فقط وأنت نازل من فوقها
        for p in platforms:
            if p.rect.h < 40 and self.rect.colliderect(p.rect) and self.rect.bottom - int(vel_y) - 2 <= p.rect.top:
                self.rect.bottom = p.rect.top
                self.vel_y = 0
                self.on_ground = True
Player.__init__, Player.collide = _player_small, _one_way_collide

_button6 = draw_touch_button
_layers = {}
def draw_touch_button(surface, rect, label, font, *a, **k):
    if rect not in (BTN_LEFT, BTN_RIGHT, BTN_DASH, BTN_JUMP, BTN_SHOOT):
        return _button6(surface, rect, label, font, *a, **k)
    layer = _layers.get(rect.size)
    if layer is None:
        layer = _layers[rect.size] = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill((0, 0, 0, 0))
    _button6(layer, layer.get_rect(), label, font, *a, **k)
    layer.set_alpha(125)
    surface.blit(layer, rect)


DEFAULT_UPGRADES["unlocked"] = 1

# ---------- 7) أحجام أصغر حتى تبين الساحة أوسع ----------
COIN_SPRITE = pygame.transform.smoothscale(COIN_SPRITE, (18, 18))
_shoot7 = Bullet.__init__
def _bullet_height(self, x, y, direction, damage=1):
    _shoot7(self, x, y - 8, direction, damage)   # الطلقة تطلع من مستوى السيف
Bullet.__init__ = _bullet_height

# ---------- 8) غول جديد يمشي + زعيم جديد بحركات هجوم ----------
def _pix(w, h):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    return (s, lambda c, pts: pygame.draw.polygon(s, c, pts), lambda c, a, b, t=1: pygame.draw.line(s, c, a, b, t),
            lambda c, *r: pygame.draw.ellipse(s, c, r), lambda c, x, y, r: pygame.draw.circle(s, c, (int(x), int(y)), r))

def _goblin_frame(n):
    s, P, L, E, C = _pix(32, 30)
    w = math.sin(n * math.tau / 6)
    b = int(abs(w) * 1.6)
    skin, dark, lite, leather = (108, 178, 60), (62, 112, 40), (158, 214, 92), (132, 80, 40)
    for side, col in ((-w, dark), (w, skin)):  # الأرجل
        foot = (15 + side * 6, 27 - max(0, side) * 3)
        L(col, (15, 20), foot, 3)
        E((70, 42, 24), foot[0] - 2, foot[1] - 1, 7, 4)
    L(dark, (13, 15 - b), (9 - w * 4, 21 - b), 3)
    P(leather, [(10, 13 - b), (20, 13 - b), (21, 22 - b), (17, 20 - b), (14, 23 - b), (9, 21 - b)])
    L((230, 190, 60), (10, 19 - b), (20, 19 - b))
    P(dark, [(13, 7 - b), (1, 2 - b + int(w)), (11, 12 - b)])  # أذن خلفية
    E(skin, 10, 2 - b, 15, 13)
    P(skin, [(22, 7 - b), (30, 11 - b), (22, 12 - b)])  # أنف
    E(lite, 15, 3 - b, 6, 3)
    P(skin, [(13, 7 - b), (4, 7 - b - int(w)), (13, 12 - b)])
    L((205, 120, 110), (7, 8 - b), (12, 9 - b))
    E((255, 228, 60), 19, 5 - b, 4, 4)
    s.fill(INK, (21, 6 - b, 1, 2))
    L(dark, (17, 4 - b), (24, 6 - b))
    L((60, 14, 14), (17, 12 - b), (24, 12 - b), 2)
    s.fill(WHITE, (19, 11 - b, 1, 2))
    s.fill(WHITE, (23, 11 - b, 1, 2))
    hand = (23 + w * 3, 19 - b - abs(w) * 2)
    L(skin, (17, 15 - b), hand, 3)
    P((214, 226, 238), [(hand[0], hand[1] - 2), (hand[0] + 6, hand[1] - 10), (hand[0] + 3, hand[1])])
    C(lite, hand[0], hand[1], 2)
    return pygame.transform.scale(_outline(s, INK), (54, 48)).convert_alpha()

_GOB = {1: [_goblin_frame(n) for n in range(6)]}
_GOB[-1] = [pygame.transform.flip(f, True, False) for f in _GOB[1]]
_MON["goblin", 1], _MON["goblin", -1] = _GOB[1][0], _GOB[-1][0]

def _boss_pose(level, t, pose):
    s, P, L, E, C = _pix(64, 58)
    body = clamp_rgb(*(c * 0.85 + 30 for c in LEVEL_THEMES[level - 1][2]))
    dark, lite, bone, metal = _mix(body, INK, 0.45), _mix(body, WHITE, 0.3), (240, 228, 198), (150, 160, 182)
    w = math.sin(t * math.tau / 8)
    walk = w if pose in ("walk", "charge") else 0
    lean = 6 if pose == "charge" else 0
    b = int(abs(walk) * 2) if pose != "walk" or abs(walk) > 0.5 else int(w > 0)
    if level >= 10:  # أجنحة ترفرف
        f = int(w * 6)
        P(dark, [(24, 26), (1, 8 + f), (8, 22 + f), (0, 34 + f), (11, 32), (17, 40), (26, 36)])
        L(lite, (24, 26), (1, 8 + f))
    for i in range(5):  # ذيل
        C(dark, 20 - i * 4, 43 + i + math.sin(t * math.tau / 8 + i) * 2, 5 - i // 2)
    for side, col in ((-walk, dark), (walk, body)):  # أرجل
        if pose == "jump":
            side = 0.5 if col == body else -0.5
        foot = (31 + side * 10, (50 if pose == "jump" else 54) - max(0, side) * 4)
        L(col, (30, 42), foot, 7)
        E(col, foot[0] - 3, foot[1] - 2, 11, 6)
        s.fill(bone, (int(foot[0]) + 6, int(foot[1]) + 1, 2, 2))
    L(dark, (27, 27 - b), (18 - walk * 6, 38 - b), 6)  # يد خلفية
    C(dark, 18 - walk * 6, 39 - b, 4)
    E(body, 18 + lean // 2, 19 - b, 27, 28)  # الجذع
    E(lite, 30 + lean // 2, 29 - b, 13, 15)
    for y in (33, 37, 41):
        L(_mix(lite, INK, 0.2), (32 + lean // 2, y - b), (40 + lean // 2, y - b))
    P((112, 68, 36), [(22, 41 - b), (43, 41 - b), (40, 49 - b), (35, 45 - b), (31, 50 - b), (25, 46 - b)])
    L(GOLD, (21, 41 - b), (43, 41 - b), 2)
    hx, hy = 30 + lean, 8 - b + (4 if pose == "charge" else 0)
    horns = [[(6, 4), (0, -7), (12, 2)], [(5, 5), (-7, 0), (-2, -6), (10, 2)],
             [(4, 6), (-6, 9), (-3, 14), (-10, 7), (0, 1), (9, 3)], [(8, 3), (10, -8), (15, 3)]][(level - 1) % 4]
    P(_mix(bone, INK, 0.3), [(hx + x + 7, hy + y) for x, y in horns])
    E(body, hx, hy, 21, 17)
    E(body, hx + 11, hy + 7, 15, 10)  # الفك
    E(lite, hx + 5, hy + 2, 8, 4)
    P(bone, [(hx + x, hy + y) for x, y in horns])
    eye = [(255, 232, 40), (255, 66, 40), (90, 240, 255)][level % 3]
    P(eye, [(hx + 12, hy + 6), (hx + 18, hy + 7), (hx + 14, hy + 10)])
    s.fill(WHITE, (hx + 15, hy + 7, 1, 1))
    L(INK, (hx + 9, hy + 3), (hx + 19, hy + 7), 2)
    mouth = 4 if pose in ("attack", "jump") else 2 + int(w > 0.3)
    P((60, 8, 16), [(hx + 13, hy + 12), (hx + 25, hy + 11), (hx + 22, hy + 12 + mouth), (hx + 15, hy + 13 + mouth)])
    for x in (15, 19, 23):
        s.fill(bone, (hx + x, hy + 12, 2, 2))
    P(bone, [(hx + 16, hy + 14 + mouth), (hx + 19, hy + 9), (hx + 20, hy + 14 + mouth)])
    E(metal, 23 + lean // 2, 21 - b, 13, 11)  # درع الكتف
    P(bone, [(25 + lean // 2, 23 - b), (21 + lean // 2, 16 - b), (30 + lean // 2, 22 - b)])
    C(GOLD, 30 + lean // 2, 26 - b, 1)
    # يد السلاح: الوضعية تحدد زاوية الضربة
    hand, tip = {"walk": ((46 + walk * 3, 35 - b), (55 + walk * 3, 17 - b)),
                 "windup": ((38, 17 - b), (19, 3)), "jump": ((43, 13), (33, 0)),
                 "attack": ((50, 38), (60, 50)), "charge": ((48, 32), (62, 26))}[pose]
    shoulder = (31 + lean // 2, 27 - b)
    L(body, shoulder, hand, 7)
    L((104, 66, 34), (hand[0] - (tip[0] - hand[0]) * 0.25, hand[1] - (tip[1] - hand[1]) * 0.25), tip, 3)
    kind = level % 3
    if kind == 0:  # فأس
        P(metal, [(tip[0] - 7, tip[1] - 2), (tip[0], tip[1] - 6), (tip[0] + 3, tip[1] + 5), (tip[0] - 3, tip[1] + 7)])
    elif kind == 1:  # هراوة بمسامير
        C(metal, tip[0], tip[1], 6)
        for dx, dy in ((-7, 0), (6, -1), (0, -7), (0, 6)):
            L(bone, tip, (tip[0] + dx, tip[1] + dy), 2)
    else:  # عصا سحرية
        C(eye, tip[0], tip[1], 5 + int(w > 0))
        C(WHITE, tip[0] - 1, tip[1] - 1, 2)
    C(lite, hand[0], hand[1], 4)
    if pose == "attack":
        pygame.draw.arc(s, WHITE, (30, 14, 34, 42), -0.8, 1.2, 2)
    if level % 5 == 0:  # تاج
        P(GOLD, [(hx + 3, hy + 2), (hx + 2, hy - 7), (hx + 7, hy - 2), (hx + 10, hy - 8), (hx + 13, hy - 2), (hx + 18, hy - 7), (hx + 17, hy + 2)])
    edge = (250, 240, 220) if sum(LEVEL_THEMES[level - 1][3]) < 200 else INK
    return pygame.transform.scale(_outline(s, edge), (102, 93)).convert_alpha()

def _boss_frames(level):
    if level not in _boss_cache:
        d = {1: [_boss_pose(level, n, "walk") for n in range(8)]}
        for pose in ("windup", "attack", "jump", "charge"):
            d[pose, 1] = [_boss_pose(level, n, pose) for n in (0, 2, 4, 6)]
        for key in list(d):
            back = -1 if key == 1 else (key[0], -1)
            d[back] = [pygame.transform.flip(f, True, False) for f in d[key]]
        _boss_cache[level] = d
    return _boss_cache[level]
_boss_cache.clear()

_e8_update = Enemy.update
def _update8(self, player, *a, **k):
    before = getattr(self, "action_timer", 0)
    _e8_update(self, player, *a, **k)
    now = pygame.time.get_ticks()
    if self.etype == "goblin":
        img = _GOB[self.direction][(now // 90) % 6]
    elif self.etype == "boss":
        if self.action_timer > before and self.state == "patrol":
            self.swing = 24   # أطلق للتو: يضرب بسلاحه
        self.swing = max(0, getattr(self, "swing", 0) - 1)
        pose = ("jump" if self.state == "leap" else "charge" if self.state == "charge" else
                "attack" if self.swing else "windup" if k.get("arena_locked") and self.action_timer < 22 else None)
        frames = _boss_frames(self.level_num)
        img = frames[pose, self.face][(now // 100) % 4] if pose else frames[self.face][(now // 110) % 8]
    else:
        return
    self.image = self.base = self.drawn = img
    if self.hit_flash > 0:
        self.drawn = img.copy()
        self.drawn.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        self.image = self.drawn
Enemy.update = _update8

# --- 10 مراحل إضافية ---
BOSS_NAMES += ["Jungle Stalker", "Bone Collector", "Lava Titan", "Snow Reaper", "Night Warden",
               "Venom Lord", "Thunder Ogre", "Shadow Prince", "Void Keeper", "SUPREME OVERLORD"]

# ---------- 9) الزعيم ثابت لحد ما تدخل ساحته ----------
_e9_update = Enemy.update
def _update9(self, player, *a, **k):
    if self.etype == "boss" and not k.get("arena_locked"):
        self.face = -1
        self.image = self.base = self.drawn = _boss_frames(self.level_num)[-1][0]
        return
    _e9_update(self, player, *a, **k)
Enemy.update = _update9

# ---------- 10) الصوت + مراحل أطول + قصة بحوار ----------
import io, wave, unicodedata

def _wav_sound(samples, rate=22050):
    """ملف WAV بالذاكرة: pygame يحوله لصيغة جهازك تلقائياً"""
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array("h", samples).tobytes())
    f.seek(0)
    try:
        return pygame.mixer.Sound(file=f)
    except Exception as err:
        print("SOUND ERROR:", err)
        return None

if not pygame.mixer.get_init():
    try:
        pygame.mixer.init()
    except Exception as err:
        print("MIXER ERROR:", err)

def _tone10(self, f0, f1, duration, shape, volume):
    n, phase, out = int(22050 * duration), 0.0, []
    for i in range(n):
        t = i / n
        phase += 2 * math.pi * (f0 + (f1 - f0) * t) / 22050
        v = math.sin(phase)
        if shape == "sq":
            v = 0.6 if v >= 0 else -0.6
        out.append(int(v * (1 - t) * min(1.0, volume * 4) * 32000))
    return _wav_sound(out)
SoundBank._tone = _tone10

def _music10(self, style, level_num):
    rate, beat, out = 22050, 0.28, []
    if style == "forest":
        tune = [523, 659, 784, 659, 880, 784, 659, 587, 523, 587, 659, 784, 659, 587, 523, 392]
        bass = [131, 175, 147, 196]
    else:
        tune = [440, 523, 659, 523, 587, 523, 494, 440, 415, 494, 587, 494, 523, 494, 440, 330]
        bass = [110, 87, 104, 82]
    for k, note in enumerate(tune):
        low, n = bass[k // 4], int(rate * beat)
        for i in range(n):
            t = i / rate
            env = min(1.0, i / 200) * (1 - i / n)
            v = math.sin(6.2832 * note * t) * 0.6 + math.sin(12.566 * note * t) * 0.15 + math.sin(6.2832 * low * 2 * t) * 0.35
            out.append(int(v * env * 11000))
    return _wav_sound(out)
AmbientMusic._build_loop = _music10

SFX = SoundBank()
MUSIC = AmbientMusic()
try:
    pygame.mixer.set_reserved(1)   # قناة خاصة للموسيقى
    MUSIC.channel = pygame.mixer.Channel(0)
    MUSIC.enabled = True
except Exception as err:
    print("MUSIC ERROR:", err)

# --- مراحل أطول ومنصات بأشكال متنوعة ---
WORLD_WIDTH = 4400
BOSS_ARENA_START = WORLD_WIDTH - BASE_WIDTH
# كل شكل: (بعد المنصة, ارتفاعها, عرضها)
PATTERNS = [
    [(0, 306, 130), (160, 250, 130), (320, 196, 140)],          # درج صاعد
    [(0, 196, 130), (170, 250, 130), (330, 306, 140)],          # درج نازل
    [(0, 306, 150), (120, 224, 220), (320, 306, 150)],          # جسر
    [(0, 270, 200), (270, 270, 200)],                           # منصتين
    [(0, 306, 110), (150, 222, 110), (300, 306, 110), (390, 196, 110)],  # قفزات
]
_old_build = build_level

def build_level(level_num):
    ground, elevated, enemies, coins, portal, name, bg, gy, tile, style = _old_build(level_num)
    for e in list(enemies):
        if e.etype != "boss":
            e.kill()
    elevated.empty()
    coins.empty()
    dirt, top = LEVEL_THEMES[level_num - 1][1:3]
    rng = random.Random(level_num * 911)
    tier, hp = (level_num - 1) // 5 + 1, 1 + level_num // 8

    def monster(x, bottom, etype, bounds):
        h = create_enemy_surface(etype, tier=tier).get_height()
        lift = 8 if etype in ("bat", "ghost") else 0
        enemies.add(Enemy(x, bottom - h - lift, etype, hp=hp, level_num=level_num, bounds=bounds))

    x, order = 330, []
    while x < BOSS_ARENA_START - 620:
        if not order:
            order = rng.sample(PATTERNS, len(PATTERNS))
        shape = order.pop()
        for dx, y, w in shape:
            elevated.add(Platform(x + dx, y, w, 22, dirt, top))
            coins.add(Coin(x + dx + w // 2 - 25, y - 24, value=15), Coin(x + dx + w // 2 + 25, y - 24, value=15))
        dx, y, w = rng.choice(shape)
        monster(x + dx + 12, y, rng.choice(["bat", "ghost", "goblin"]), (x + dx, x + dx + w))
        end = x + max(dx + w for dx, y, w in shape)
        monster(end + 20, gy, "goblin", (end, end + 150))
        for k in range(3):
            coins.add(Coin(end + 40 + k * 45, gy - 24, value=15))
        x = end + 190
    coins.add(Heart((BOSS_ARENA_START // 2, gy - 30)), Heart((BOSS_ARENA_START - 250, gy - 30)))
    return ground, elevated, enemies, coins, portal, name, bg, gy, tile, style

# --- عرض النص العربي ---
def _arabic_font(size):
    for name in ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabicUI-Regular.ttf", "DroidNaskh-Regular.ttf",
                 "DroidSansArabic.ttf", "NotoSansArabic-Regular.ttf", "NotoSansArabicUI-Regular.ttf",
                 "NotoSansArabic.ttf"):
        try:
            font = pygame.font.Font("/system/fonts/" + name, size)
            if font.metrics("\uFE91")[0] is not None:
                return font
        except Exception:
            pass
    return None
AR_FONT = _arabic_font(24)

def _form(ch, kind):
    try:
        return unicodedata.lookup(f"{unicodedata.name(ch)} {kind} FORM")
    except (KeyError, ValueError):
        return None

def shape_arabic(text):
    out, joined = [], False
    for i, ch in enumerate(text):
        nxt = text[i + 1] if i + 1 < len(text) else " "
        can_next = _form(ch, "INITIAL") is not None and _form(nxt, "FINAL") is not None
        kind = ("MEDIAL" if can_next else "FINAL") if joined else ("INITIAL" if can_next else "ISOLATED")
        out.append(_form(ch, kind) or ch)
        joined = can_next
    return "".join(reversed(out))

# (المتكلم: K الفارس / B الزعيم, عربي, انكليزي)
WORLD_STORY = [
    [("K", "سرق ملك الظلام بلورة النور من مملكتنا", "The Dark King stole our Crystal of Light."),
     ("K", "لن أعود قبل أن أسترجعها", "I will not return without it.")],
    [("K", "هذه القلاع يحرسها أتباعه", "His servants guard these keeps."),
     ("K", "البلورة صارت أقرب", "The crystal is getting closer.")],
    [("K", "أسمع الناس يطلبون النجدة", "I hear people calling for help."),
     ("K", "سأحرر هذه الأرض", "I will free this land.")],
    [("K", "الليل يزداد ظلاما", "The night grows darker."),
     ("K", "لكن سيفي ما زال يلمع", "But my sword still shines.")],
    [("K", "وصلت إلى أطراف مملكة الظلام", "I reached the edge of the dark realm."),
     ("K", "لا مجال للتراجع", "There is no turning back.")],
    [("K", "عرش ملك الظلام أمامي", "The Dark King's throne is ahead."),
     ("K", "هذه هي المعركة الأخيرة قريبا", "The final battle is near.")],
]
BOSS_TALK = [
    ("من تجرأ ودخل أرضي", "Who dares enter my land?", "فارس جاء ليأخذ ما سرقتموه", "A knight, here to take back what you stole."),
    ("لن تخرج من هنا حيا", "You will not leave here alive.", "سمعت هذا من الذي قبلك", "The last one said that too."),
    ("سلاحي جائع للقتال", "My weapon is hungry.", "فليجرب إن استطاع", "Let it try."),
    ("ملكنا سيكافئني على رأسك", "My king will reward me for your head.", "قل لملكك إنني قادم", "Tell your king I am coming."),
]
ENDING = [("B", "مستحيل كيف هزمتني", "Impossible. How did you beat me?"),
          ("K", "النور لا يهزمه الظلام", "Darkness cannot defeat the light."),
          ("K", "عادت البلورة وعادت الحياة للمملكة", "The crystal is back. The kingdom lives again.")]

def story_lines(level, kind):
    if kind == "start":
        return WORLD_STORY[(level - 1) // 5] if level % 5 == 1 else []
    if kind == "end":
        return ENDING
    a, b, c, d = BOSS_TALK[(level - 1) % len(BOSS_TALK)]
    if level == TOTAL_LEVELS:
        a, b = "أنا ملك الظلام والبلورة لي", "I am the Dark King. The crystal is mine."
        c, d = "اليوم ينتهي حكمك", "Your reign ends today."
    return [("B", a, b), ("K", c, d)]

BTN_SKIP = pygame.Rect(BASE_WIDTH - 150, 18, 130, 44)


# ---------- 11) ترقيات جديدة + قدرات للوحوش + موجات الزعيم ----------
UPGRADE_DEFS = UPGRADE_DEFS + [
    ("hp", "EXTRA HEART", 3000, 3000, 2),
    ("mag", "BIG MAGAZINE", 1500, 1000, 3),
    ("dash", "QUICK DASH", 1800, 1200, 3),
]
DEFAULT_UPGRADES.update({"hp": 0, "mag": 0, "dash": 0})

def get_upgrade_rects():
    rects = []
    for idx, (key, label, _, _, max_lv) in enumerate(UPGRADE_DEFS):
        card = pygame.Rect(120, 66 + idx * 60, 720, 54)
        rects.append((key, label, max_lv, card, pygame.Rect(card.x + 585, card.y + 7, 118, 40)))
    return rects

def boss_waves(level):
    return 1 if level <= 10 else 2 if level <= 20 else 3

_e11_init, _e11_update = Enemy.__init__, Enemy.update

def _init11(self, *a, **k):
    _e11_init(self, *a, **k)
    self.world = (self.level_num - 1) // 5 + 1
    self.cool = random.randint(90, 170)
    self.dive = 0
    if self.etype == "boss":
        self.wave, self.waves = 1, boss_waves(self.level_num)
        if self.waves > 1:   # كل موجة أقصر شوي حتى ما تصير مملة
            self.hp = self.max_hp = int(self.max_hp * 0.7)

def _update11(self, player, ground_y, spikes, projectiles, **k):
    _e11_update(self, player, ground_y, spikes, projectiles, **k)
    dx = player.rect.centerx - self.rect.centerx
    dy = player.rect.centery - self.rect.centery
    toward = 1 if dx > 0 else -1
    if self.etype == "boss":
        # الموجة الثانية والثالثة: الزعيم أسرع ويهاجم أكثر
        if k.get("arena_locked") and self.wave > 1 and self.state == "patrol":
            self.rect.x += toward * (self.wave - 1)
            if self.action_timer > 2 and pygame.time.get_ticks() % (6 - self.wave) == 0:
                self.action_timer -= 1
        return
    if self.etype == "bat" and self.world >= 2:      # ينقض عليك
        near = abs(dx) < 150 and 0 < dy < 160
        self.dive = min(70, self.dive + 3) if near else max(0, self.dive - 2)
        self.rect.y += self.dive
    elif self.etype == "goblin" and self.world >= 3:  # يركض نحوك
        if abs(dx) < 190 and abs(dy) < 40:
            self.direction = toward
            self.rect.x = max(self.min_x, min(self.max_x - self.rect.width, self.rect.x + toward * 2))
    elif self.etype == "ghost" and self.world >= 4:   # يرمي كرات نار
        self.cool -= 1
        if self.cool <= 0 and abs(dx) < 380:
            self.cool = max(100, 190 - self.world * 12)
            dist = max(1.0, math.hypot(dx, dy))
            projectiles.add(EnemyProjectile(self.rect.centerx, self.rect.centery, dx / dist * 5, dy / dist * 5))
Enemy.__init__, Enemy.update = _init11, _update11

WAVE_TALK = {
    2: [("B", "لم ينته الأمر بعد", "This is not over yet."), ("K", "إذن سأسقطك مرة أخرى", "Then I will knock you down again.")],
    3: [("B", "الآن سترى قوتي الحقيقية", "Now you will see my true power."), ("K", "وأنا ما زلت واقفا", "And I am still standing.")],
}
_story11 = story_lines

def story_lines(level, kind):
    if kind.startswith("wave"):
        return WAVE_TALK[int(kind[4:])]
    return _story11(level, kind)

# ---------- 13) ثلاثة أطوار + أسلحة مرمية + قدرات زعماء + فخاخ + جحر + تعليم ----------
import colorsys
G = {"mode": 0}
DEFAULT_UPGRADES.update({"unlocked1": 1, "unlocked2": 1})
MODE_NAMES = ["THE PRINCESS", "DESERT RESCUE", "FROZEN CURSE"]
MODE_COLORS = [None, ((150, 92, 50), (226, 184, 90), (232, 150, 90)), ((74, 92, 130), (225, 240, 255), (20, 28, 60))]

def mode_key():
    return "unlocked" if G["mode"] == 0 else f"unlocked{G['mode']}"

_names0 = list(BOSS_NAMES)
def set_mode(m):
    G["mode"] = m
    kind = [None, "Scorpion", "Frost Golem"][m]
    BOSS_NAMES[:] = _names0 if kind is None else [f"{kind} {i + 1}" for i in range(TOTAL_LEVELS)]
    _boss_cache.clear()

def mode_tab(i):
    return pygame.Rect(150 + i * 224, 8, 212, 38)

_map13 = draw_level_map
def draw_level_map(surface, unlocked):
    _map13(surface, unlocked)
    surface.fill((14, 18, 34), (0, 0, BASE_WIDTH, 52))
    for i, name in enumerate(MODE_NAMES):
        draw_touch_button(surface, mode_tab(i), name, load_font(17, True),
                          fill=(110, 70, 30) if i == G["mode"] else (40, 45, 70), border=GOLD if i == G["mode"] else (100, 100, 120))

# --- خلفيات الأطوار ---
_backdrop13 = build_backdrop_tile
def build_backdrop_tile(bg, style, level):
    m = G["mode"]
    if m == 0:
        return _backdrop13(bg, style, level)
    s, rng = pygame.Surface((640, 193)), random.Random(level * 53)
    top, bot = ((196, 90, 70), (250, 200, 120)) if m == 1 else ((8, 12, 40), (60, 90, 150))
    shade = (level % 5) * 0.07
    for y in range(193):
        pygame.draw.line(s, _mix(_mix(top, bot, y / 193), INK, shade), (0, y), (640, y))
    pygame.draw.circle(s, (255, 236, 150) if m == 1 else (230, 240, 255), (100 + level * 37 % 440, 40), 22)
    if m == 2:
        for _ in range(130):
            s.fill(WHITE, (rng.randrange(640), rng.randrange(110), 1, 1))
    for base, col in ((135, (176, 108, 76) if m == 1 else (70, 100, 150)), (158, (214, 160, 90) if m == 1 else (170, 195, 230))):
        pts = [(x, base + math.sin(x * math.tau / 320 * (1 + base % 2) + level) * 16) for x in range(0, 641, 20)]
        pygame.draw.polygon(s, col, [(0, 193)] + pts + [(640, 193)])
    for x in range(40, 640, 105):
        x += rng.randint(-20, 20)
        h = rng.randint(30, 55)
        if m == 1:  # صبار
            g = (50, 120, 70)
            s.fill(g, (x, 165 - h, 9, h))
            s.fill(g, (x - 10, 150 - h // 2, 10, 6))
            s.fill(g, (x - 10, 138 - h // 2, 6, 14))
            s.fill(g, (x + 9, 160 - h // 2, 10, 6))
            s.fill(g, (x + 13, 146 - h // 2, 6, 16))
        else:  # صنوبر عليه ثلج
            for k in range(3):
                y, w = 170 - h - 8 + k * 16, 11 + k * 6
                pygame.draw.polygon(s, (30, 74, 84), [(x, y - 14), (x - w, y + 14), (x + w, y + 14)])
                pygame.draw.polygon(s, WHITE, [(x, y - 14), (x - w // 2, y), (x + w // 2, y)])
    return pygame.transform.scale(s, (1280, 386)).convert()

# --- وحوش زعماء الطورين الجديدين ---
def _family_pose(level, t, pose, m):
    s, P, L, E, C = _pix(64, 58)
    r, g, b = colorsys.hsv_to_rgb((level * 0.137) % 1, 0.6, 0.85)
    body = (int(r * 255), int(g * 255), int(b * 255))
    dark, lite = _mix(body, INK, 0.45), _mix(body, WHITE, 0.4)
    w = math.sin(t * math.tau / 8)
    hit = pose == "attack"
    if m == 1:  # عقرب
        for i in range(4):
            x = 14 + i * 10
            L(dark, (x, 42), (x - 6 + w * 3 * (-1) ** i, 55), 3)
        E(body, 10, 30, 40, 18)
        E(lite, 16, 32, 24, 6)
        tail = [(14, 38), (6, 28), (7, 16), (16, 8 + w * 2), (38 if hit else 28, 20 if hit else 8)]
        for i, (x, y) in enumerate(tail[:-1]):
            L(dark, (x, y), tail[i + 1], 6)
            C(body, x, y, 4)
        P((255, 240, 200), [tail[-1], (tail[-1][0] + 9, tail[-1][1] + 5), (tail[-1][0] - 2, tail[-1][1] + 5)])
        reach = 8 if hit or pose == "charge" else w * 3
        for y in (30, 42):
            L(body, (44, 39), (52 + reach, y), 4)
            P(lite, [(50 + reach, y - 5), (63, y - 3), (55 + reach, y), (63, y + 3), (50 + reach, y + 5)])
        E(body, 36, 28, 18, 16)
        eye = (255, 60, 40)
    else:  # غولم جليدي
        for side, x in ((-w, 22), (w, 36)):
            s.fill(dark, (x + int(side * 4), 42, 9, 14 - int(max(0, side) * 4)))
        P(body, [(18, 18), (44, 16), (52, 30), (44, 46), (20, 46), (10, 30)])
        P(lite, [(24, 22), (40, 21), (36, 34), (26, 32)])
        for x, h in ((12, 12), (20, 16), (44, 14)):
            P((200, 240, 255), [(x, 22), (x + 3, 22 - h - w), (x + 8, 20)])
        fist = (55, 46) if hit else (44, 12) if pose in ("windup", "jump") else (52 + w * 4, 38)
        L(dark, (14, 28), (8 - w * 4, 42), 7)
        C(body, 8 - w * 4, 44, 6)
        L(body, (44, 26), fist, 8)
        C(lite, fist[0], fist[1], 7)
        P(body, [(30, 6), (46, 6), (50, 20), (32, 22)])
        eye = (90, 250, 255)
    x, y = (45, 33) if m == 1 else (40, 11)
    s.fill(eye, (x, y, 3, 3))
    s.fill(eye, (x + 6, y, 3, 3))
    if level % 5 == 0:
        P(GOLD, [(x - 3, y - 4), (x - 3, y - 12), (x + 2, y - 8), (x + 5, y - 13), (x + 8, y - 8), (x + 12, y - 12), (x + 11, y - 4)])
    return pygame.transform.scale(_outline(s, INK), (102, 93)).convert_alpha()

_frames13 = _boss_frames
def _boss_frames(level):
    m = G["mode"]
    if m == 0:
        return _frames13(level)
    if level not in _boss_cache:
        d = {1: [_family_pose(level, n, "walk", m) for n in range(8)]}
        for pose in ("windup", "attack", "jump", "charge"):
            d[pose, 1] = [_family_pose(level, n, pose, m) for n in (0, 2, 4, 6)]
        for key in list(d):
            d[-1 if key == 1 else (key[0], -1)] = [pygame.transform.flip(f, True, False) for f in d[key]]
        _boss_cache[level] = d
    return _boss_cache[level]

# --- قدرة خاصة لكل زعيم وشكل ضربته ---
class Shot(EnemyProjectile):
    def __init__(self, x, y, vx, vy, color, homing=None):
        super().__init__(x, y, vx, vy)
        self.fx, self.fy, self.homing = float(x), float(y), homing
        self.image = pygame.Surface((18, 18), pygame.SRCALPHA)
        m = G["mode"]
        if m == 0:
            pygame.draw.circle(self.image, color, (9, 9), 8)
            pygame.draw.circle(self.image, WHITE, (9, 9), 3)
        elif m == 1:
            pygame.draw.polygon(self.image, color, [(9, 0), (12, 7), (18, 9), (12, 11), (9, 18), (6, 11), (0, 9), (6, 7)])
        else:
            pygame.draw.polygon(self.image, (190, 235, 255), [(9, 0), (15, 9), (9, 18), (3, 9)])
            pygame.draw.circle(self.image, color, (9, 9), 4)

    def update(self):
        if self.homing and self.life > 110:
            dx, dy = self.homing.rect.centerx - self.fx, self.homing.rect.centery - self.fy
            d = max(1.0, math.hypot(dx, dy))
            self.vx, self.vy = self.vx * 0.94 + dx / d * 0.25, self.vy * 0.94 + dy / d * 0.25
        self.fx += self.vx
        self.fy += self.vy
        self.rect.center = (round(self.fx), round(self.fy))
        self.life -= 1
        if self.life <= 0 or self.rect.top > BASE_HEIGHT:
            self.kill()

def cast_ability(boss, ability, player, shots, ground_y):
    power = (boss.level_num - 1) // 6
    r, g, b = colorsys.hsv_to_rgb((boss.level_num * 0.137 + ability * 0.11) % 1, 0.8, 1)
    color = (int(r * 255), int(g * 255), int(b * 255))
    x, y = boss.rect.center
    spd = 3.6 + power * 0.35
    aim = math.atan2(player.rect.centery - y, player.rect.centerx - x)
    def shot(px, py, ang, v=spd, homing=None):
        shots.add(Shot(px, py, math.cos(ang) * v, math.sin(ang) * v, color, homing))
    if ability == 0:      # مروحة
        for k in range(-1 - power // 2, 2 + power // 2):
            shot(x, y, aim + k * 0.28)
    elif ability == 1:    # مطر من السما
        for k in range(3 + power):
            shot(BOSS_ARENA_START + random.randint(40, BASE_WIDTH - 40), 50 - k * 22, math.pi / 2)
    elif ability == 2:    # كرة تلاحقك
        shot(x, y, aim, spd * 0.8, player)
    elif ability == 3:    # موجة أرضية تقفز فوقها
        for k in range(1 + power // 2):
            shot(x + k * 70, ground_y - 12, 0, spd + 1)
            shot(x - k * 70, ground_y - 12, math.pi, spd + 1)
    elif ability == 4:    # حلقة
        for k in range(6 + power):
            shot(x, y, k * math.tau / (6 + power), spd * 0.8)
    else:                 # ضربة ثلاثية سريعة
        for k in range(3):
            shot(x, y, aim, spd + k * 1.3)

_update13 = Enemy.update
def _boss_ability(self, player, ground_y, spikes, projectiles, **k):
    before = len(projectiles)
    _update13(self, player, ground_y, spikes, projectiles, **k)
    if self.etype != "boss" or not k.get("arena_locked"):
        return
    self.skill = getattr(self, "skill", 100) - 1
    if self.skill <= 0:
        final = self.level_num == TOTAL_LEVELS
        self.casts = getattr(self, "casts", -1) + 1
        cast_ability(self, self.casts % 6 if final else (self.level_num - 1 + G["mode"] * 2) % 6, player, projectiles, ground_y)
        self.swing = 24
        self.skill = 80 if final else max(100, 210 - self.level_num * 4)
Enemy.update = _boss_ability

# --- أسلحة مرمية: خنجر ثم مطرقة ثم فأس يرجع ---
WEAPONS = [("DAGGER", 1.0, 1.0), ("HAMMER", 2.0, 1.7), ("BOOMERANG AXE", 1.2, 1.4)]

def weapon_for(level):
    return min(2, (level - 1) // 10)

def _weapon_image(kind):
    s = pygame.Surface((26, 26), pygame.SRCALPHA)
    steel, wood = (220, 230, 245), (140, 92, 50)
    if kind == 0:
        pygame.draw.polygon(s, steel, [(9, 10), (25, 13), (9, 16)])
        pygame.draw.rect(s, GOLD, (7, 8, 3, 11))
        pygame.draw.rect(s, wood, (0, 11, 8, 5))
    else:
        pygame.draw.line(s, wood, (4, 22), (17, 9), 5)
        if kind == 1:
            pygame.draw.polygon(s, (150, 158, 176), [(10, 6), (18, 0), (26, 9), (19, 16)])
        else:
            pygame.draw.polygon(s, steel, [(12, 4), (22, 0), (25, 12), (18, 20), (19, 9)])
    return _outline(s, INK)

class Thrown(Bullet):
    def __init__(self, player, kind):
        pygame.sprite.Sprite.__init__(self)
        self.kind, self.owner, self.dir = kind, player, player.direction
        self.base = _weapon_image(kind)
        self.image = self.base if self.dir == 1 else pygame.transform.flip(self.base, True, False)
        self.rect = self.image.get_rect(center=player.rect.center)
        self.damage = WEAPONS[kind][1] * player.bullet_damage
        self.t, self.done = 0, set()
        self.fy = float(self.rect.y)
        self.vy = -3.0 if kind == 1 else 0.0

    def update(self):
        self.t += 1
        if self.kind:
            self.image = pygame.transform.rotate(self.base, -self.t * 24 * self.dir)
        if self.kind == 2 and self.t > 28:   # يرجع لصاحبه
            dx, dy = self.owner.rect.centerx - self.rect.centerx, self.owner.rect.centery - self.rect.centery
            d = max(1.0, math.hypot(dx, dy))
            self.rect.x += int(dx / d * 12)
            self.rect.y += int(dy / d * 12)
            if d < 24 or self.t > 110:
                self.kill()
            return
        self.rect.x += self.dir * (11 if self.kind == 0 else 9)
        if self.kind == 1:
            self.vy += 0.22
            self.fy += self.vy
            self.rect.y = int(self.fy)
        if self.t > 70 or self.rect.bottom > BASE_HEIGHT - 54:
            self.kill()

    def targets(self, enemies):
        hits = [e for e in pygame.sprite.spritecollide(self, enemies, False) if e not in self.done]
        if not hits:
            return []
        if self.kind == 1:   # المطرقة تضرب كل من حولها
            area = self.rect.inflate(90, 60)
            hits = [e for e in enemies if area.colliderect(e.rect)]
        self.done.update(hits)
        if self.kind != 2:
            self.kill()
        return hits

def try_shoot_bullet(player, bullets):
    if player.reload_timer > 0 or player.ammo <= 0:
        return False
    kind = G.get("weapon", 0)
    player.trigger_attack_anim()
    bullets.add(Thrown(player, kind))
    player.ammo -= 1
    player.shoot_cooldown_max = int(max(11, 18 - G.get("fire", 0)) * WEAPONS[kind][2])
    SFX.play("shoot")
    if player.ammo <= 0:
        player.reload_timer = RELOAD_FRAMES
        SFX.play("reload")
    return True

# --- فخاخ وجحر ---

class Burrow(pygame.sprite.Sprite):
    def __init__(self, x, ground_y):
        super().__init__()
        self.image = pygame.Surface((56, 26), pygame.SRCALPHA)
        pygame.draw.ellipse(self.image, (120, 80, 46), (0, 2, 56, 32))
        pygame.draw.ellipse(self.image, (16, 8, 6), (10, 9, 36, 22))
        self.rect = self.image.get_rect(midbottom=(x, ground_y))
        self.value = 0

    def open(self, enemies, level):
        for i in range(3):
            etype = random.choice(["bat", "ghost", "goblin"])
            h = create_enemy_surface(etype).get_height()
            x = self.rect.centerx + 70 + i * 60
            e = Enemy(x, self.rect.bottom - h - (8 if etype != "goblin" else 0), etype,
                      hp=1 + level // 8, level_num=level, bounds=(x - 60, x + 100))
            e.loot = True   # كل وحش من الجحر يترك قلب
            enemies.add(e)

TRAPS = []
_build13 = build_level
def build_level(level_num):
    m, i = G["mode"], level_num - 1
    saved = LEVEL_THEMES[i]
    if m:
        dirt, top, bg = MODE_COLORS[m]
        LEVEL_THEMES[i] = (f"{MODE_NAMES[m].title()} {level_num}", dirt, top, bg, "forest")
    out = _build13(level_num)
    LEVEL_THEMES[i] = saved
    gy = out[7]
    step = max(520, 900 - level_num * 12)   # فخاخ أكثر كل ما تقدمت
    TRAPS[:] = [Trap(x, gy, x % 150) for x in range(800, BOSS_ARENA_START - 250, step)]
    out[3].add(Burrow(1700, gy))
    G["weapon"] = weapon_for(level_num)
    return out

# --- القصص والتعليم ---
_story13 = story_lines
MODE_STORY = {
    1: [("K", "صديقي الحكيم أسير في قلب الصحراء", "My friend the sage is held in the desert."),
        ("K", "العقارب تحرسه ولن أتركه وحده", "Scorpions guard him. I will not leave him.")],
    2: [("K", "قرية كاملة جمدتها لعنة الجليد", "A curse has frozen a whole village."),
        ("K", "سأكسر اللعنة وأعيد الدفء", "I will break it and bring back warmth.")],
}
TUTORIAL = [("K", "الأسهم للحركة والمثلث للقفز", "Arrows move, the triangle jumps."),
            ("K", "النجمة لرمي السلاح وزر داش للاندفاع", "The star throws, DASH dashes."),
            ("K", "الخفاش ينقض والغول يركض والشبح يرمي النار", "Bats dive, goblins run, ghosts shoot."),
            ("K", "ادخل الجحر فوحوشه تترك لك القلوب", "Touch the burrow: its monsters drop hearts.")]


# ---------- 14) هدايا + بطلة + سكنات أسلحة + قصة + عربي + فخاخ ووحوش ----------
import re
DEFAULT_UPGRADES.update({"female": 0, "wskin": 0, "wowned": 1, "seen0": 0, "seen1": 0, "seen2": 0})

# --- الواجهة بالعربي ---
_shape14 = shape_arabic
def shape_arabic(text):
    return re.sub(r"[0-9A-Za-z]+(?:[/:+.][0-9A-Za-z]+)*", lambda m: m[0][::-1], _shape14(text))

AR = {
    "CONGRATULATIONS! YOU BEAT ALL 30 LEVELS!": "مبروك! أنهيت كل المراحل", "KNIGHT ADVENTURE: 30 STAGES": "مغامرة الفارس",
    "Dash + 1s Reload": "اندفع وارمِ", "TAP TO CONTINUE": "اضغط للمتابعة", "START GAME": "ابدأ اللعب", "UPGRADES": "التطويرات",
    "ABILITY SHOP": "متجر القدرات", "SELECT LEVEL": "اختر المرحلة", "PLAY AGAIN": "حاول مجددا", "GAME OVER": "خسرت",
    "FINAL POINTS": "نقاطك", "POINTS BANK": "رصيدك", "POINTS": "النقاط", "SKINS": "الأشكال", "RAPID FIRE": "سرعة الرمي",
    "MOVE SPEED": "سرعة الحركة", "EXTRA HEART": "قلب إضافي", "BIG MAGAZINE": "ذخيرة أكبر", "QUICK DASH": "اندفاع أسرع",
    "Level:": "المستوى:", "MAX": "مكتمل", "PTS": "نقطة", "BACK": "رجوع", "WORLD": "عالم", "LOCK": "مقفل", "RESUME": "أكمل",
    "SOUND: ON": "الصوت يعمل", "SOUND: OFF": "الصوت مغلق", "LEVELS": "المراحل", "STAGE:": "مرحلة:", "AMMO:": "ذخيرة: ",
    "RELOAD": "تعبئة", "DASH": "اندفاع", "HP:": "صحة", "SKIP": "تخطي", "WAVE": "موجة",
    "THE PRINCESS": "الأميرة", "CAVE": "الكهف", "DESERT RESCUE": "الصحراء", "FROZEN CURSE": "الجليد",
}

class ArFont:
    def __init__(self, size, bold):
        self.base, self.ar = _font14(size, bold), _arabic_font(max(12, size - 2))

    def render(self, text, aa, color, *bg):
        out = re.sub(r"(STAGE: \d+/\d+) - .*", r"\1", text) if self.ar else text
        if self.ar:
            for en, ar in AR.items():
                out = out.replace(en, ar)
        if self.ar and re.search("[\u0600-\u06FF]", out):
            return self.ar.render(shape_arabic(out), aa, color, *bg)
        return self.base.render(text, aa, color, *bg)

_font14 = load_font
_fonts = {}
def load_font(size, bold=False):
    if (size, bold) not in _fonts:
        _fonts[size, bold] = ArFont(size, bold)
    return _fonts[size, bold]

# --- أبطال (ذكر/أنثى) وأسلحة ---
SKINS = SKINS[:5] + [
    ("ROSE", 0, ((214, 80, 140), (120, 34, 82), (250, 190, 215), (190, 110, 150))),
    ("OCEAN", 0, ((30, 160, 180), (12, 80, 100), (20, 60, 140), (10, 30, 80))),
    ("STAR", 0, ((235, 235, 245), (150, 150, 180), (90, 60, 190), (50, 30, 110))),
]
SKIN_AR = ["كلاسيكي", "زمردي", "الظل", "الجحيم", "ملكي", "وردي", "محيطي", "نجمي"]
W_SKINS = [("عادي", None), ("ناري", (255, 120, 30)), ("جليدي", (80, 210, 255)), ("سام", (130, 235, 60)), ("أرجواني", (190, 90, 255))]
_skin14 = skin_frames
_female = {}

_weapon14 = _weapon_image
def _weapon_image(kind):
    img = _weapon14(kind)
    color = W_SKINS[(_S["bank"] or {}).get("wskin", 0)][1]
    if color:
        img = img.copy()
        img.fill(color + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        img = _outline(img, color)
    return img

BTN_GENDER = pygame.Rect(40, 380, 220, 48)
BTN_TAB = pygame.Rect(700, 380, 220, 48)
def _card(i):
    return pygame.Rect(48 + (i % 4) * 220, 74 + (i // 4) * 148, 204, 138)

def _text(surface, text, size, color, center):
    img = load_font(size, True).render(text, True, color)
    surface.blit(img, img.get_rect(center=center))


def _equip(kind, i):
    bank = _S["bank"]
    bank[kind] = i
    KNIGHT_FRAMES.update(skin_frames(bank["skin"]))
    save_data(bank)
    SFX.play("upgrade")


# --- هدية كل 10 مراحل ---
BTN_GIFT_HERO = pygame.Rect(180, 210, 280, 100)
BTN_GIFT_WEAPON = pygame.Rect(500, 210, 280, 100)
def draw_reward(surface):
    surface.fill((18, 14, 36))
    _text(surface, "مبروك! اختر هديتك", 34, GOLD, (480, 120))
    _button(surface, BTN_GIFT_HERO, "شكل بطل جديد", load_font(24, True), fill=(80, 35, 100))
    _button(surface, BTN_GIFT_WEAPON, "سلاح جديد", load_font(24, True), fill=(35, 75, 135))


# --- القصة: كل فصل مرة واحدة ---
def _say(text):
    who, line = text.split(":", 1)
    return (who, line, "...")

CHAPTERS = {
 0: ["N:في قرية صغيرة بين الجبال عاش فارس شاب|V:يا ولدي الليلة هاجم جيش الظلام قريتنا|V:أحرقوا البيوت وخطفوا الأميرة نور|K:لن أنام حتى تعود إلى أهلها|V:خذ خنجر أبيك وكن شجاعا",
     "N:خلف الغابة وجد الفارس خاتم الأميرة|K:إنها تترك لي أثرا لأتبعها",
     "V:أنا حداد الجبل وسمعت بقصتك|V:خذ مطرقتي فهي تضرب كل من حولها|K:سأعيدها لك بعد النصر",
     "N:من نافذة قلعة مهجورة سمع صوتا يناديه|K:اصبري يا أميرة فأنا قريب",
     "V:أنا حارس قديم خانه ملك الظلام|V:هذا الفأس يعود دائما إلى يد صاحبه|K:ووعدي أن أعود أنا أيضا إلى قريتي",
     "N:أبواب عرش الظلام انفتحت أخيرا|K:كل من هزمتهم كانوا يحرسون هذا الباب"],
 1: ["N:عادت الأميرة وأقامت القرية عرسا|V:لكن حكيم القرية اختفى في الصحراء|K:هو من علمني القراءة ولن أتركه|N:فحمل زاده ومشى نحو الرمال",
     "K:هذه عصا الحكيم مرمية على الرمل|K:إذن مر من هنا",
     "V:أنا تاجر ضائع والعقارب أخذت قافلتي|K:ابق خلفي وسأفتح لك الطريق",
     "N:هبت عاصفة أخفت كل الآثار|K:سأتبع النجوم كما علمني الحكيم",
     "V:الحكيم سجين عند ملكة العقارب|K:إذن أعرف أين أذهب",
     "N:ظهر قصر من حجر وسط الرمال|K:انتظرني يا معلمي"],
 2: ["N:رجع الفارس مع الحكيم فوجد القرية بيضاء|V:لعنة الجليد جمدت أهلنا جميعا|V:ومفتاحها في قمة الجبل البعيد|K:حميتكم مرتين وسأحميكم الثالثة",
     "K:الأشجار نفسها تجمدت هنا|K:اللعنة أقوى مما ظننت",
     "V:أنا طفلة هربت من اللعنة|K:خذي عباءتي وانتظريني بجانب النار",
     "N:في كهف الثلج رأى صورة أبيه على الجدار|K:أبي حاول كسر اللعنة قبلي",
     "V:ساحرة الجليد كانت يوما تحرس القرية|K:ربما أنقذها هي أيضا",
     "N:على القمة اجتمع كل أعدائه القدامى|K:هذه المعركة من أجل بيتي"],
}
def story_lines(level, kind):
    m = G["mode"]
    if kind == "start":
        lines = [_say(t) for t in CHAPTERS[m][(level - 1) // 5].split("|")] if level % 5 == 1 else []
        return lines + TUTORIAL if level == 1 and m == 0 else lines
    if kind == "end":
        return [_say("N:انكسر الظلام وعاد الفارس إلى قريته"), _say("V:ستحكي الأجيال قصتك")]
    if kind.startswith("wave"):
        return WAVE_TALK[int(kind[4:])] if level in (11, 21) else []
    if level % 10 == 0:
        a, b = [("لن تمر وأنا حي", "إذن ابتعد عن طريقي"), ("قوتي لم يهزمها أحد", "لكل شيء أول مرة"),
                ("جمعت لك كل من هزمتهم", "وسأهزمهم معا مرة أخيرة")][level // 10 - 1]
        return [("B", a, "..."), ("K", b, "...")]
    return []

# --- فخاخ أكبر وأكثر + صخور تسقط + عناكب ---
class Trap(SpikeTrap):
    W = 66
    def __init__(self, x, ground_y, offset):
        super().__init__(x, ground_y)
        self.width, self.height, self.t = self.W, 40, offset
        self.rect = pygame.Rect(x, ground_y - 36, self.W, 36)

    def update(self):
        self.t = (self.t + 1) % 150
        self.is_active = self.t >= 95

    def draw(self, surface, cam_x):
        m, x, gy = G["mode"], int(self.rect.x - cam_x), self.ground_y
        color = [(215, 225, 240), ORANGE, (200, 240, 255)][m]
        pygame.draw.rect(surface, [RED, (120, 40, 20), (90, 150, 210)][m], (x, gy - 7, self.W, 7))
        h = 40 if self.is_active else 10 if self.t > 60 else 0
        if h:
            for i in range(0, self.W, 11):
                tip = h + ((self.t + i) % 7 if m == 1 else 0)
                pygame.draw.polygon(surface, color, [(x + i, gy - 3), (x + i + 5, gy - tip), (x + i + 10, gy - 3)])
                pygame.draw.line(surface, INK, (x + i, gy - 3), (x + i + 5, gy - tip), 1)

class Rock(Trap):
    """صخرة تهتز ثم تسقط"""
    def __init__(self, x, ground_y, offset):
        super().__init__(x, ground_y, offset)
        self.rect = pygame.Rect(x, 52, 40, 40)

    def update(self):
        self.t = (self.t + 1) % 200
        fall = max(0, self.t - 130)
        self.rect.y = min(self.ground_y - 40, 52 + fall * fall // 5)
        self.is_active = fall > 0 and self.t < 180

    def draw(self, surface, cam_x):
        if self.t > 185:
            return
        x = int(self.rect.x - cam_x) + (2 if 100 < self.t <= 130 and self.t % 4 < 2 else 0)
        col = [(128, 112, 100), (176, 120, 70), (170, 215, 245)][G["mode"]]
        pts = [(x + 8, self.rect.y), (x + 32, self.rect.y + 3), (x + 40, self.rect.y + 24), (x + 24, self.rect.bottom), (x + 3, self.rect.y + 28)]
        pygame.draw.polygon(surface, col, pts)
        pygame.draw.polygon(surface, INK, pts, 3)

def _spider(n):
    s, P, L, E, C = _pix(44, 34)
    w = math.sin(n * math.tau / 4) * 3
    for side in (-1, 1):
        for i in range(4):
            knee = (22 + side * (12 + i * 2), 8 + i * 5 + w * (-1) ** i)
            L(INK, (22, 18), knee, 3)
            L(INK, knee, (22 + side * (18 + i), 20 + i * 4), 2)
    E((60, 38, 74), 11, 8, 22, 20)
    E((190, 50, 70), 18, 9, 8, 9)
    for x in (16, 22):
        C((255, 210, 60), x + 2, 22, 3)
    return _outline(s, (220, 200, 240)).convert_alpha()
SPIDER = [_spider(n) for n in range(4)]

_surf14 = create_enemy_surface
def create_enemy_surface(enemy_type, tier=1, facing=1):
    return SPIDER[0] if enemy_type == "spider" else _surf14(enemy_type, tier, facing)

_update14 = Enemy.update
def _upd14(self, player, ground_y, spikes, projectiles, **k):
    if self.etype == "spider":   # ينزل ويطلع على خيطه
        self.hit_flash = max(0, self.hit_flash - 1)
        self.rect.y = int(self.start_y + math.sin(pygame.time.get_ticks() * 0.002 + self.start_x) * 85)
        self.image = SPIDER[(pygame.time.get_ticks() // 110) % 4]
        return
    _update14(self, player, ground_y, spikes, projectiles, **k)
    if self.etype == "boss" and k.get("arena_locked") and getattr(self, "skill", 99) < 30:
        self.image = self.image.copy()   # تحذير قبل الضربة
        pygame.draw.circle(self.image, RED, (self.rect.width // 2, 11), 11)
        pygame.draw.rect(self.image, WHITE, (self.rect.width // 2 - 2, 4, 4, 9))
        pygame.draw.rect(self.image, WHITE, (self.rect.width // 2 - 2, 15, 4, 4))
        self.drawn = self.base = self.image
Enemy.update = _upd14

_build14 = build_level
def build_level(level_num):
    out = _build14(level_num)
    gy, step = out[7], max(380, 700 - level_num * 11)
    TRAPS[:] = [Trap(x, gy, x % 150) for x in range(760, BOSS_ARENA_START - 250, step)]
    TRAPS.extend(Rock(x, gy, x % 200) for x in range(1150, BOSS_ARENA_START - 200, step + 260))
    if level_num >= 2:
        for x in range(1350, BOSS_ARENA_START - 300, max(600, 1300 - level_num * 30)):
            out[2].add(Enemy(x, 150, "spider", hp=1 + level_num // 10, level_num=level_num))
    return out

_back14 = build_backdrop_tile
def build_backdrop_tile(bg, style, level):
    tile = _back14(bg, style, level)
    return tile

# ---------- 15) أداء + خط عربي + كهف تحت الأرض + قرويين وحوارات ----------
import time
DEFAULT_UPGRADES.update({"story2": 0})

# --- الأداء: نرسم الشاشة أقل عند البطء واللعبة تبقى بسرعتها ---
_perf = {"last": time.perf_counter(), "avg": 0.016, "n": 0}

_plat15, _plat_cache = Platform.__init__, {}
def _platform_cached(self, x, y, w, h, dirt, top):
    key = (w, h, tuple(dirt), tuple(top))
    if key not in _plat_cache:
        _plat15(self, x, y, w, h, dirt, top)
        _plat_cache[key] = self.image
    pygame.sprite.Sprite.__init__(self)
    self.image, self.rect = _plat_cache[key], pygame.Rect(x, y, w, h)
Platform.__init__ = _platform_cached

# --- الخط العربي: أكبر وأعرض، وكشف الأجهزة التي تعكس النص لوحدها ---
def _engine_is_rtl(font):
    img = font.render("\u0627\u0640\u0640\u0640\u0640", True, WHITE)
    box = img.get_bounding_rect()
    tops = [x for x in range(box.left, box.right) if img.get_at((x, box.top)).a > 60]
    return bool(tops) and tops[0] > box.centerx

_arfont15, _rtl = _arabic_font, {}
def _arabic_font(size):
    font = _arfont15(size + 4)
    if font:
        font.bold = True
        _rtl.setdefault("native", _engine_is_rtl(font))
    return font

_shape15 = shape_arabic
def shape_arabic(text):
    return text if _rtl.get("native") else _shape15(text)

_render15 = ArFont.render
ArFont.render = functools.lru_cache(maxsize=300)(lambda self, text, aa, color, *bg: _render15(self, text, aa, color, *bg))
_fonts.clear()
AR_FONT = _arabic_font(26)

# --- قرويين ---
def _villager(robe, woman=False):
    s, P, L, E, C = _pix(24, 40)
    skin = (232, 178, 138)
    s.fill((60, 42, 30), (8, 32, 3, 8))
    s.fill((60, 42, 30), (14, 32, 3, 8))
    P(robe, [(7, 15), (17, 15), (21 if woman else 19, 34), (3 if woman else 5, 34)])
    L(skin, (7, 17), (3, 26), 3)
    L(skin, (17, 17), (21, 26), 3)
    C(skin, 12, 9, 6)
    s.fill(INK, (10, 8, 1, 2))
    s.fill(INK, (15, 8, 1, 2))
    if woman:
        P((150, 60, 70), [(5, 10), (8, 1), (16, 1), (19, 10), (21, 20), (17, 9), (7, 9), (3, 20)])
    else:
        P((220, 220, 225), [(8, 12), (16, 12), (12, 22)])
        P((120, 84, 40), [(5, 6), (12, 0), (19, 6)])
    return _outline(s, INK)
VILLAGERS = [_villager((110, 130, 70)), _villager((70, 110, 170), True), _villager((160, 100, 60))]

_back15 = build_backdrop_tile
def build_backdrop_tile(bg, style, level):
    tile = _back15(bg, style, level)
    return tile

def cave_backdrop():
    s, rng = pygame.Surface((960, 386)), random.Random(4)
    s.fill((34, 24, 28))
    for _ in range(900):
        x, y, r = rng.randrange(960), rng.randrange(386), rng.randint(3, 12)
        pygame.draw.circle(s, _mix((58, 40, 40), INK, rng.random()), (x, y), r)
    for x in range(0, 960, 60):
        pygame.draw.polygon(s, (20, 14, 20), [(x, 0), (x + 40, 0), (x + 20, rng.randint(70, 140))])
    for x in (130, 480, 830):
        s.fill((120, 80, 40), (x - 4, 220, 8, 36))
        for r, c in ((18, (150, 70, 30)), (11, (255, 140, 40)), (5, (255, 235, 140))):
            pygame.draw.circle(s, c, (x, 214), r)
    return s.convert()

# --- الحوارات: لكل زعيم كلام مختلف ---
BOSS_LINES = [
 "من هذا الصغير|صغير لكنه لا يهرب", "أحرقت قريتك بيدي|اليوم تدفع الثمن", "لا أحد يعبر كهفي|إذن سأكون الأول",
 "سيفك لا يخيفني|لم تجربه بعد", "ارجع قبل أن تندم|الندم أن أترك أهلي", "البرد والنار تحت أمري|وقلبي لا يبرد ولا يحترق",
 "قتلت رفاقي|هم من بدأ الحرب", "مقبرتي تنتظرك|فلتنتظر طويلا", "بلوراتي ستحبسك|سأحطمها واحدة واحدة",
 "هذه أسواري أنا|والأسوار تسقط", "وصلت أبعد مما ظننت|وسأصل أبعد", "المستنقع ابتلع فرسانا قبلك|لكنه لم يبتلعني",
 "الرمل سيدفنك|أنا أعرف كيف أنهض", "تجمد مكانك|دعاء أمي يدفئني", "لم يبق لك إلا الرماد|من الرماد نبني من جديد",
 "معبدي ليس للغرباء|أعد ما سرقت وأرحل", "البرق يطيعني|فليضرب إن أصاب", "كم مرة تسقط قبل أن تيأس|أنهض مرة أكثر دائما",
 "النجوم شاهدة على موتك|بل على وعدي", "أنا آخر حارس للتنين|إذن الطريق بعدك مفتوح", "الأدغال لا ترحم|ولا أنا أرحم الظالمين",
 "عظام الأبطال تزين عرشي|عظمي ليس للزينة", "خض في النار إن استطعت|خضتها يوم احترق بيتي", "الجبل جبلي|والقرية قريتي",
 "في الليل لا ينصرك أحد|أهلي يدعون لي الآن", "سمي لا دواء له|لن تلمسني حتى أحتاجه", "صوتي كالرعد|والرعد لا يقتل",
 "أنا ظلك الأسود|والظل يختفي بالنور", "الفراغ سيمحو اسمك|اسمي محفوظ في قريتي", "جمعت قوة الجميع|وأنا جمعت شجاعة قريتي",
]
_story15 = story_lines
def story_lines(level, kind):
    G["scene"] = kind
    if kind == "boss":
        a, b = BOSS_LINES[level - 1].split("|")
        return [("B", a, "..."), ("K", b, "...")]
    if kind == "start" and level == 1 and G["mode"] == 0:
        intro = [_say("V:أيها الفارس استيقظ القرية تحترق"), _say("K:ماذا حدث يا عم"),
                 _say("V:جنود الظلام خطفوا الأميرة نور وهربوا نحو الغابة"), _say("K:ابقوا مع الأطفال وأنا سأعيدها")]
        return intro + _story15(level, kind)
    return _story15(level, kind)

def draw_dialog(surface, level, line):
    who, arabic, english = line
    pygame.draw.rect(surface, (60, 110, 50), (0, BASE_HEIGHT - 54, BASE_WIDTH, 54))
    surface.blit(_scale(KNIGHT_FRAMES["idle_r"], (216, 180)), (60, 110))
    if G.get("scene") in ("boss", "end") or who == "B" or str(G.get("scene")).startswith("wave"):
        surface.blit(_scale(_boss_frames(level)[-1][0], (220, 200)), (690, 90))
    else:
        for i, x in enumerate((590, 700, 810)):
            surface.blit(_scale(VILLAGERS[i], (96, 160)), (x, 130))
    box = pygame.Rect(40, 292, 880, 136)
    pygame.draw.rect(surface, (14, 16, 32), box, border_radius=16)
    pygame.draw.rect(surface, GOLD, box, 3, border_radius=16)
    name = {"K": "الفارس", "B": "الزعيم", "V": "القروي", "N": "الراوي"}[who]
    color = {"K": CYAN, "B": RED, "V": (140, 230, 120), "N": GOLD}[who]
    if AR_FONT:
        for text, y, c, size in ((name, 322, color, 24), (arabic, 372, WHITE, 28)):
            img = load_font(size, True).render(text, True, c)
            surface.blit(img, img.get_rect(midright=(box.right - 30, y)))
    else:
        surface.blit(load_font(22, True).render(name + ": " + english, True, WHITE), (70, 350))
    draw_touch_button(surface, BTN_SKIP, "SKIP", load_font(20, True), fill=(40, 40, 60), border=WHITE)

# --- الحفرة: كهف تحت الأرض بخمسة وحوش بالتدريج ---
def _enter(self, enemies, level):
    G["enter_cave"] = self.rect.centerx
Burrow.open = _enter


_build15 = build_level
def build_level(level_num):
    G["cave"], G["enter_cave"] = None, 0
    bank = _S["bank"]
    if bank is not None and not bank.get("story2"):
        bank.update(story2=1, seen0=0, seen1=0, seen2=0)
    return _build15(level_num)

# ---------- 16) حل التعليق + خلفية أنعم + كهف يطاردك + تعليم على الشاشة ----------
DEFAULT_UPGRADES.update({"story3": 0})

# الجوال يكبّر الصورة بمعالج الرسوميات بدل بايثون (أسرع بكثير)
os.environ["SDL_RENDER_SCALE_QUALITY"] = "0"   # تكبير أسرع
try:
    screen = pygame.display.set_mode((BASE_WIDTH, BASE_HEIGHT), pygame.SCALED | pygame.FULLSCREEN)
except Exception as err:
    print("SCALED ERROR:", err)
    screen = pygame.display.set_mode((BASE_WIDTH, BASE_HEIGHT), pygame.RESIZABLE)


# خلفية أدق: تنعيم الحواف + أوراق وعشب وزهور صغيرة
_back16 = build_backdrop_tile
def build_backdrop_tile(bg, style, level):
    tile = _back16(bg, style, level)
    w, h = tile.get_size()
    tile = pygame.transform.scale2x(_scale(tile, (w // 2, h // 2)))
    rng = random.Random(level * 7 + G["mode"])
    for _ in range(2200):
        x, y = rng.randrange(w), rng.randrange(318, h - 3)
        c = tile.get_at((x, y))
        k = rng.choice((0.7, 1.22))
        pygame.draw.line(tile, clamp_rgb(c.r * k, c.g * k, c.b * k), (x, y), (x + rng.randint(-2, 2), y - rng.randint(2, 6)))
    if G["mode"] == 0:
        for _ in range(60):
            x, y = rng.randrange(8, w - 8), rng.randrange(345, h - 6)
            pygame.draw.circle(tile, rng.choice((WHITE, GOLD, (240, 110, 140))), (x, y), 2)
    return tile.convert()

# --- الكهف: موجات 1 ثم 2 ثم 3 ثم 4 ثم 5، والوحوش تطاردك ---
def cave_monster(number, level, ground_y, wave):
    etype = ["bat", "ghost", "spider", "goblin", "bat"][(number + wave - 1) % 5]
    x = 860 - number * 170 if wave > 1 else 760
    y = ground_y - 60 if etype == "goblin" else 70 + (number % 3) * 60
    e = Enemy(x, y, etype, hp=1 + level // 10 + (wave >= 4), level_num=level, bounds=(10, 950))
    if etype == "goblin":
        e.rect.bottom = ground_y
    e.chase = 1.1 + wave * 0.15 + random.random() * 0.5
    e.px, e.py, e.phase, e.delay = float(e.rect.x), float(e.rect.y), random.random() * 6, 45
    return e

_update16 = Enemy.update
def _chase(self, player, ground_y, spikes, projectiles, **k):
    if not hasattr(self, "chase"):
        return _update16(self, player, ground_y, spikes, projectiles, **k)
    self.hit_flash = max(0, self.hit_flash - 1)
    now = pygame.time.get_ticks()
    if self.delay > 0:   # لحظة قبل الهجوم
        self.delay -= 1
    else:
        dx, dy = player.rect.centerx - self.rect.centerx, player.rect.centery - self.rect.centery
        d = max(1.0, math.hypot(dx, dy))
        self.px += dx / d * self.chase + math.sin(now * 0.004 + self.phase) * 1.2
        if self.etype != "goblin":
            self.py += dy / d * self.chase + math.cos(now * 0.005 + self.phase) * 1.4
        self.direction = 1 if dx > 0 else -1
    self.px = max(0.0, min(float(BASE_WIDTH - self.rect.width), self.px))
    self.py = max(50.0, min(float(ground_y - self.rect.height), self.py))
    self.rect.topleft = (round(self.px), round(self.py))
    frames = BAT_FRAMES if self.etype == "bat" else SPIDER if self.etype == "spider" else _GOB[self.direction] if self.etype == "goblin" else [_MON["ghost", self.direction]]
    self.image = frames[(now // 80) % len(frames)]
    if self.hit_flash > 0:
        self.image = self.image.copy()
        self.image.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
Enemy.update = _chase

# --- بداية القصة بدون تكرار + تعليم يؤشر على الشاشة ---
TOUR = [
    (BTN_LEFT.union(BTN_RIGHT), "بالأسهم تتحرك يمين ويسار"), (BTN_JUMP, "هذا الزر للقفز"),
    (BTN_SHOOT, "وهذا لرمي السلاح"), (BTN_DASH, "اندفاع سريع للهرب من الخطر"),
    (BTN_PAUSE, "من هنا توقف اللعبة"), (pygame.Rect(712, 6, 180, 30), "هذه صحتك فحافظ عليها"),
    (pygame.Rect(400, 340, 160, 50), "الحفرة تنزلك للكهف وفيه جائزة"),
]
_story16 = story_lines
def story_lines(level, kind):
    if kind == "start" and level == 1 and G["mode"] == 0:
        G["scene"] = kind
        lines = [_say("V:استيقظ أيها الفارس القرية تحترق"), _say("K:من فعل هذا يا عم"),
                 _say("V:جنود الظلام وقد خطفوا الأميرة نور"), _say("K:إلى أين ذهبوا"),
                 _say("V:نحو الغابة خذ خنجر أبيك وكن شجاعا"), _say("K:لن أعود إلا وهي معي")]
        return lines + [("T", text, rect) for rect, text in TOUR]
    return _story16(level, kind)

_dialog16 = draw_dialog
def draw_dialog(surface, level, line):
    if line[0] != "T":
        return _dialog16(surface, level, line)
    _, text, target = line
    pygame.draw.rect(surface, (60, 110, 50), (0, BASE_HEIGHT - 54, BASE_WIDTH, 54))
    shade = pygame.Surface((BASE_WIDTH, BASE_HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 140))
    surface.blit(shade, (0, 0))
    pygame.draw.rect(surface, (12, 12, 22), (0, 0, BASE_WIDTH, 46))
    for i in range(5):
        draw_heart(surface, 728 + i * 32, 19, size=9)
    for rect, icon, label in ((BTN_LEFT, "left", ""), (BTN_RIGHT, "right", ""), (BTN_JUMP, "jump", ""),
                              (BTN_SHOOT, "shoot", ""), (BTN_DASH, None, "DASH"), (BTN_PAUSE, None, "II")):
        _button6(surface, rect, label, load_font(16, True), icon=icon)
    if target.y == 296:
        hole = Burrow(target.centerx, target.bottom)
        surface.blit(hole.image, hole.rect)
    ring = target.inflate(14, 10)
    pygame.draw.rect(surface, GOLD, ring, 4, border_radius=14)
    up = target.y > 200
    tip_y = ring.top - 6 if up else ring.bottom + 6
    step = -1 if up else 1
    x = max(30, min(BASE_WIDTH - 30, ring.centerx))
    bounce = int(math.sin(pygame.time.get_ticks() * 0.008) * 6)
    pygame.draw.polygon(surface, GOLD, [(x, tip_y + bounce), (x - 18, tip_y + step * 30 + bounce), (x + 18, tip_y + step * 30 + bounce)])
    img = load_font(28, True).render(text, True, WHITE)
    box = img.get_rect(center=(BASE_WIDTH // 2, 180))
    pygame.draw.rect(surface, (14, 16, 32), box.inflate(50, 30), border_radius=14)
    pygame.draw.rect(surface, GOLD, box.inflate(50, 30), 3, border_radius=14)
    surface.blit(img, box)
    draw_touch_button(surface, BTN_SKIP.move(-90, 50), "TAP TO CONTINUE", load_font(18, True))

_build16 = build_level
def build_level(level_num):
    out = _build16(level_num)
    bank = _S["bank"]
    if bank is not None and not bank.get("story3"):
        bank["story3"] = 1
        bank["seen0"] &= ~(1 << 1)   # يظهر التعليم الجديد مرة واحدة
    return out

# ---------- 17) قرية واضحة مرة واحدة + قفل العوالم + شاشة بداية ----------
DEFAULT_UPGRADES.update({"cleared": 0})
AR["SOUND: ON"], AR["SOUND: OFF"] = "الصوت: يعمل", "الصوت: مغلق"
_render17 = ArFont.render
def _render_no_slash(self, text, aa, color, *bg):
    if self.ar:   # بعض الخطوط العربية لا تحتوي الرمز /
        text = re.sub(r"(STAGE: \d+/\d+) - .*", r"\1", text)
        text = re.sub(r"(\d+)/(\d+)", r"\1 من \2", text)
    return _render17(self, text, aa, color, *bg)
ArFont.render = _render_no_slash

# --- القرية: ببداية المرحلة الأولى فقط، وفوق العشب ---
_village = []
def draw_village(surface, cam_x, ground_y):
    if not _village:
        house = pygame.Surface((180, 130), pygame.SRCALPHA)
        pygame.draw.rect(house, (226, 198, 152), (20, 60, 140, 70))
        pygame.draw.polygon(house, (168, 62, 50), [(2, 64), (90, 4), (178, 64)])
        pygame.draw.rect(house, (96, 58, 34), (76, 84, 28, 46))
        for x in (34, 120):
            pygame.draw.rect(house, (255, 222, 120), (x, 76, 26, 24))
            pygame.draw.rect(house, (96, 58, 34), (x, 76, 26, 24), 3)
        _village.append(_outline(house, INK))
        _village.extend(_outline(_scale(v, (48, 80)), WHITE) for v in VILLAGERS)
    for x in (120, 460):
        surface.blit(_village[0], _village[0].get_rect(midbottom=(x - cam_x, ground_y + 2)))
    for i, x in enumerate((245, 330, 565)):
        pygame.draw.ellipse(surface, (30, 70, 30), (x - 24 - cam_x, ground_y - 6, 48, 10))
        img = _village[i + 1]
        surface.blit(img, img.get_rect(midbottom=(x - cam_x, ground_y)))

_build17 = build_level
def build_level(level_num):
    out = _build17(level_num)
    if level_num == 1 and G["mode"] == 0:   # لا فخاخ داخل القرية
        TRAPS[:] = [t for t in TRAPS if t.rect.x > 900]
    return out

# --- قفل العوالم ---
def mode_open(m):
    bank = _S["bank"] or {}
    return m == 0 or bool(bank.get("cleared", 0) >> (m - 1) & 1)

_map17 = draw_level_map
def draw_level_map(surface, unlocked):
    _map17(surface, unlocked)
    for lv in range(unlocked + 1, TOTAL_LEVELS + 1):   # قفل صغير بجانب الرقم
        r = level_rect(lv)
        pygame.draw.circle(surface, (170, 170, 180), (r.right - 18, r.centery - 3), 7, 3)
        pygame.draw.rect(surface, (170, 170, 180), (r.right - 27, r.centery - 2, 18, 13), border_radius=3)
    for m in (1, 2):
        if not mode_open(m):
            draw_touch_button(surface, mode_tab(m), "مقفل: أنه العالم السابق" if AR_FONT else "LOCKED",
                              load_font(16, True), fill=(40, 40, 48), border=(90, 90, 100))

# --- شاشة البداية ---
_art = []
def _menu_art():
    s, rng = pygame.Surface((BASE_WIDTH, BASE_HEIGHT)), random.Random(8)
    zones = [((86, 160, 222), (176, 220, 240), (92, 176, 70)), ((70, 20, 30), (230, 100, 40), (110, 58, 46)),
             ((14, 18, 54), (76, 108, 170), (208, 228, 250))]
    for x in range(0, BASE_WIDTH, 2):   # ثلاثة عوالم تندمج ببعض
        pos = max(0.0, min(1.999, (x - 160) / 320))
        i, t = int(pos), max(0.0, min(1.0, (pos % 1 - 0.35) / 0.3))
        a, b = zones[i], zones[i + 1]
        top, bot, land = (_mix(a[k], b[k], t) for k in range(3))
        for y in range(0, 300, 4):
            s.fill(_mix(top, bot, y / 300), (x, y, 2, 4))
        hill = int(252 + math.sin(x * 0.018) * 18)
        s.fill(_mix(land, INK, 0.22), (x, hill, 2, BASE_HEIGHT - hill))
        front = int(292 + math.sin(x * 0.011 + 2) * 9)
        s.fill(land, (x, front, 2, BASE_HEIGHT - front))
    for _ in range(60):
        s.fill(WHITE, (rng.randrange(700, 955), rng.randrange(8, 130), 2, 2))
    pygame.draw.circle(s, (255, 236, 150), (640, 130), 26)
    pygame.draw.circle(s, (236, 244, 255), (890, 56), 20)
    for x, y in ((90, 60), (250, 130)):
        for dx, r in ((-24, 16), (0, 24), (26, 17)):
            pygame.draw.circle(s, (240, 248, 255), (x + dx, y), r)
    for x, h in ((410, 90), (450, 130), (508, 100)):   # قلعة
        s.fill((96, 84, 130), (x, 260 - h, 42, h))
        pygame.draw.polygon(s, (190, 66, 90), [(x - 6, 260 - h), (x + 21, 224 - h), (x + 48, 260 - h)])
        s.fill((255, 222, 120), (x + 15, 276 - h, 10, 16))
    for x in (34, 112):
        s.fill((110, 70, 40), (x - 6, 230, 12, 62))
        for dx, dy, r in ((-20, 222, 24), (18, 222, 24), (0, 198, 30)):
            pygame.draw.circle(s, (48, 128, 50), (x + dx, dy), r)
    pygame.draw.polygon(s, (56, 28, 32), [(590, 300), (646, 190), (676, 190), (738, 300)])
    pygame.draw.polygon(s, (255, 130, 30), [(646, 190), (676, 190), (668, 208), (664, 250), (654, 206)])
    for x in (835, 915):
        for k in range(3):
            y, w = 200 + k * 28, 18 + k * 9
            pygame.draw.polygon(s, (30, 82, 92), [(x, y - 24), (x - w, y + 24), (x + w, y + 24)])
            pygame.draw.polygon(s, WHITE, [(x, y - 24), (x - w // 2, y), (x + w // 2, y)])
    return s.convert()


# ---------- 18) أحجام مرتبة + أشكال خاصة للبطلة + أسعار متدرجة ----------
# --- البطلة: رسم مستقل (بدون خوذة) ---
F = 8   # أرقام أشكال البطلة تبدأ من 8
SKINS = SKINS[:F] + [   # (الاسم, السعر, (درع, ظله, شعر, رداء))
    ("ياسمين", 0, ((200, 90, 150), (120, 44, 92), (60, 34, 30), (245, 225, 235))),
    ("ربيع", 2500, ((96, 170, 70), (48, 100, 40), (190, 100, 40), (250, 190, 90))),
    ("قمر", 5000, ((100, 110, 190), (50, 56, 120), (225, 230, 250), (44, 40, 110))),
    ("لهب", 8000, ((190, 50, 50), (110, 20, 30), (255, 140, 30), (60, 20, 30))),
    ("أميرة", 12000, ((245, 200, 70), (170, 120, 30), (250, 220, 130), (170, 40, 90))),
    ("لؤلؤة", 0, ((225, 240, 245), (150, 185, 200), (40, 30, 50), (90, 200, 210))),
    ("غابة", 0, ((40, 110, 90), (20, 66, 56), (120, 60, 30), (110, 160, 60))),
    ("بنفسج", 0, ((140, 80, 200), (80, 40, 130), (200, 120, 230), (40, 20, 70))),
]

def _heroine(pose, step, armor, shade, hair, cape):
    s, P, L, E, C = _pix(44, 36)
    skin = (240, 190, 150)
    low = 6 if pose == "dash" else (1 if pose == "run" and step % 2 else 0)
    wave, far = (0, 2, 3, 1)[step % 4], 3 if pose in ("run", "jump", "dash") else 0
    y = 14 + low
    P(cape, [(19, y), (24, y), (18, 28), (10 - far, 29 - wave), (15 - far, 22 - far)])
    if pose == "run":
        feet = [[(18, 33), (28, 33)], [(21, 31), (25, 33)], [(26, 33), (19, 33)], [(24, 33), (22, 31)]][step % 4]
    else:
        feet = {"jump": [(17, 29), (27, 31)], "dash": [(10, 33), (30, 33)]}.get(pose, [(19, 33), (25, 33)])
    for i, (fx, fy) in enumerate(feet):
        L(shade if i == 0 else skin, (22, y + 9), (fx, fy - 2), 2)
        s.fill(shade, (fx - 1, fy - 2, 4, 3))
    P(armor, [(19, y), (26, y), (25, y + 6), (30, y + 12), (16, y + 12), (20, y + 6)])
    L(GOLD, (20, y + 6), (25, y + 6))
    L(shade, (18, y + 11), (28, y + 11))
    E(hair, 15, 2 + low, 14, 13)
    P(hair, [(17, 7 + low), (11 - far, 18 + low - wave), (14 - far, 19 + low - wave), (21, 13 + low)])
    E(skin, 20, 5 + low, 9, 10)
    P(hair, [(19, 6 + low), (24, 3 + low), (29, 7 + low), (23, 7 + low), (20, 12 + low)])
    s.fill(INK, (25, 9 + low, 2, 2))
    L((210, 90, 100), (25, 12 + low), (27, 12 + low))
    L(GOLD, (20, 4 + low), (27, 4 + low))
    C(cape, 24, 3 + low, 1)
    hand, tip = {"atk": ((31, y + 3), (40, y + 2)), "jump": ((29, y - 3), (33, 2)),
                 "dash": ((31, y + 4), (41, y + 6))}.get(pose, ((29, y + 7), (35, y + 13)))
    L(skin, (23, y + 3), hand, 2)
    L((225, 235, 250), hand, tip, 2)
    C(armor, hand[0], hand[1], 2)
    if pose == "atk":
        C((255, 170, 220), 39, y + 2, 3)
        C(WHITE, 39, y + 2, 1)
    return pygame.transform.scale(_outline(s, INK), (72, 60))

_female.clear()
def skin_frames(i):
    if i < F:
        return _skin14(i)
    if i not in _female:
        poses = {"idle": ("idle", 0), "jump": ("jump", 0), "atk": ("atk", 0), "dash": ("dash", 0)}
        poses.update({f"run{n + 1}": ("run", n) for n in range(4)})
        out = {}
        for name, (pose, step) in poses.items():
            out[name + "_r"] = _heroine(pose, step, *SKINS[i][2]).convert_alpha()
            out[name + "_l"] = pygame.transform.flip(out[name + "_r"], True, False)
        _female[i] = out
    return _female[i]

# --- المتجر: صفحة للبطل وصفحة للبطلة، والأغلى هو الأحدث ---
W_PRICES = [0, 3000, 6000, 10000, 15000]
SKIN_AR = SKIN_AR[:F] + [name for name, _, _ in SKINS[F:]]

def _page():
    return range(F, len(SKINS)) if _S["bank"]["female"] else range(F)

def _draw_skins(surface):
    bank, weapons = _S["bank"], _S.get("tab", False)
    surface.fill((14, 16, 30))
    _text(surface, f"النقاط: {bank['bank_score']}", 26, GOLD, (480, 38))
    for k, i in enumerate(range(len(W_SKINS)) if weapons else _page()):
        r = _card(k)
        owned = bank["wowned" if weapons else "owned"] >> i & 1
        used = bank["wskin" if weapons else "skin"] == i
        price = W_PRICES[i] if weapons else SKINS[i][1]
        pygame.draw.rect(surface, (32, 38, 62), r, border_radius=12)
        pygame.draw.rect(surface, GOLD if used else (90, 120, 170), r, 3, border_radius=12)
        if weapons:
            base = _weapon_image(i)
            img = _scale(base, (base.get_width() * 2, base.get_height() * 2))
        else:
            img = skin_frames(i)["idle_r"]
        surface.blit(img, img.get_rect(center=(r.centerx, r.y + 46)))
        state = "مستخدم" if used else "استخدم" if owned else f"{price} PTS" if price else "هدية المراحل"
        _text(surface, W_SKINS[i][0] if weapons else SKIN_AR[i], 18, WHITE, (r.centerx, r.y + 94))
        _text(surface, state, 16, CYAN if owned else (170, 170, 180), (r.centerx, r.y + 119))
    _button(surface, BTN_GENDER, "أنثى" if bank["female"] else "ذكر", load_font(20, True))
    _button(surface, BTN_TAB, "الأبطال" if weapons else "الأسلحة", load_font(20, True))
    _button(surface, BTN_CLOSE, "BACK", load_font(20, True))

def _click(pos):
    if not _S["open"]:
        _S["open"] = BTN_SKINS.collidepoint(pos)
        return _S["open"]
    bank, weapons = _S["bank"], _S.get("tab", False)
    if BTN_CLOSE.collidepoint(pos):
        _S["open"] = False
    elif BTN_TAB.collidepoint(pos):
        _S["tab"] = not weapons
    elif BTN_GENDER.collidepoint(pos):
        bank["female"] = 1 - bank["female"]
        _equip("skin", max(i for i in _page() if bank["owned"] >> i & 1))
    for k, i in enumerate(range(len(W_SKINS)) if weapons else _page()):
        if _card(k).collidepoint(pos):
            key, price = ("wowned", W_PRICES[i]) if weapons else ("owned", SKINS[i][1])
            if not bank[key] >> i & 1:
                if not price or bank["bank_score"] < price:
                    continue
                bank["bank_score"] -= price
                bank[key] |= 1 << i
                _S["player"].score = bank["bank_score"]
            _equip("wskin" if weapons else "skin", i)
    return True

def take_reward(pos, player):
    bank = _S["bank"]
    for rect, key, use, items in ((BTN_GIFT_HERO, "owned", "skin", _page()), (BTN_GIFT_WEAPON, "wowned", "wskin", range(len(W_SKINS)))):
        if rect.collidepoint(pos):
            free = [i for i in items if not bank[key] >> i & 1]
            if free:
                bank[key] |= 1 << free[0]
                _equip(use, free[0])
            else:
                player.score += 1000
            G["pending"] = False
            return True
    return False

_p18 = Player.__init__
def _player18(self, upgrades):
    upgrades["owned"] |= 1 << F   # أول شكل للبطلة مجاني
    if (upgrades["skin"] >= F) != bool(upgrades["female"]):
        upgrades["skin"] = F if upgrades["female"] else 0
    _p18(self, upgrades)
    KNIGHT_FRAMES.update(skin_frames(upgrades["skin"]))
Player.__init__ = _player18

# --- الحوار: شخصيات بحجم مناسب وبدون تداخل ---
def _dialog16(surface, level, line):
    who, arabic, english = line
    pygame.draw.rect(surface, (60, 110, 50), (0, BASE_HEIGHT - 54, BASE_WIDTH, 54))
    def stand(img, x):
        pygame.draw.ellipse(surface, (24, 50, 30), (x - img.get_width() // 2, 266, img.get_width(), 14))
        surface.blit(img, img.get_rect(midbottom=(x, 275)))
    stand(_scale(KNIGHT_FRAMES["idle_r"], (108, 90)), 190)
    if G.get("scene") in ("boss", "end") or who == "B" or str(G.get("scene")).startswith("wave"):
        stand(_scale(_boss_frames(level)[-1][0], (132, 120)), 770)
    else:
        for i, x in enumerate((660, 740, 820)):
            stand(_scale(VILLAGERS[i], (54, 90)), x)
    box = pygame.Rect(40, 292, 880, 136)
    pygame.draw.rect(surface, (14, 16, 32), box, border_radius=16)
    pygame.draw.rect(surface, GOLD, box, 3, border_radius=16)
    name = {"K": "البطلة" if _S["bank"]["female"] else "الفارس", "B": "الزعيم", "V": "القروي", "N": "الراوي"}[who]
    color = {"K": CYAN, "B": RED, "V": (140, 230, 120), "N": GOLD}[who]
    for text, y, c, size in ((name, 322, color, 22), (arabic if AR_FONT else english, 374, WHITE, 26)):
        img = load_font(size, True).render(text, True, c)
        surface.blit(img, img.get_rect(midright=(box.right - 30, y)))
    draw_touch_button(surface, BTN_SKIP, "SKIP", load_font(20, True), fill=(40, 40, 60), border=WHITE)

# --- شاشة البداية بأحجام صغيرة ومتباعدة ---
def draw_menu_art(surface, bank):
    if not _art:
        mode = G["mode"]
        friends = [_scale(_family_pose(n, 0, "walk", m), (78, 71)) for m, n in ((1, 4), (2, 7))]
        G["mode"] = mode
        _art.extend([_menu_art()] + [pygame.transform.flip(f, True, False) for f in friends] +
                    [_scale(VILLAGERS[1], (36, 60)), _scale(_GOB[1][0], (54, 48))])
    back, scorpion, golem, princess, goblin = _art
    ticks = pygame.time.get_ticks()
    bob = int(math.sin(ticks * 0.004) * 4)
    surface.blit(back, (0, 0))
    hero = _scale(KNIGHT_FRAMES["idle_r"], (86, 72))
    for img, x, y in ((goblin, 215, 296), (hero, 440, 298 + bob // 2), (princess, 525, 296), (scorpion, 690, 298 + bob), (golem, 810, 296 - bob)):
        surface.blit(img, img.get_rect(midbottom=(x, y)))
    surface.blit(BAT_FRAMES[(ticks // 70) % len(BAT_FRAMES)], (285, 170 + bob * 2))
    banner = pygame.Rect(270, 18, 420, 88)
    pygame.draw.rect(surface, (28, 22, 52), banner, border_radius=20)
    pygame.draw.rect(surface, GOLD, banner, 4, border_radius=20)
    for text, size, color, y in (("مغامرة الفارس" if AR_FONT else "KNIGHT ADVENTURE", 36, GOLD, 50),
                                 (f"POINTS BANK: {bank['bank_score']}", 16, CYAN, 87)):
        img = load_font(size, True).render(text, True, color)
        surface.blit(img, img.get_rect(center=(480, y)))

# --- القرية لوحدها: بدون منصات أو وحوش أو عملات فوقها ---
_build18 = build_level
def build_level(level_num):
    out = _build18(level_num)
    if level_num == 1 and G["mode"] == 0:
        for group in (out[1], out[2], out[3]):
            for item in list(group):
                if item.rect.x < 900:
                    item.kill()
    return out

# ---------- 19) قصة البطلة + مدخل الكهف + نجوم ومؤثرات ----------
DEFAULT_UPGRADES.update({"stars0": 0, "stars1": 0, "stars2": 0})

F_CHAPTERS = {
 0: ["V:استيقظي يا ليان جنود الظلام في القرية|K:أين أخي سامي|V:أخذوه مع أطفال القرية نحو الغابة|K:خنجر أمي معي وسأعيدهم جميعا|V:الطريق خطير يا ابنتي|K:الأخطر أن أنتظر",
     "N:على غصن مكسور وجدت ليان لعبة أخيها|K:ما زال حيا وأنا قريبة منه",
     "V:أنا صانعة السلاح وكانت أمك صديقتي|V:هذه مطرقتها تضرب كل من حولها|K:ستفخر بي",
     "N:سمعت ليان غناء يأتي من القلعة|K:هذه أغنيتنا سامي يناديني",
     "V:خدمت ملك الظلام مجبرة وأريد أن أكفر|V:خذي الفأس فهو يعود إلى صاحبته|K:عودي إلى أهلك وأنا أكمل",
     "N:خلف الباب الأخير أطفال القرية كلهم|K:لن يخرج أحد من هنا وحده"],
 1: ["N:مرض أطفال القرية بعد عودتهم|V:دواؤهم زهرة لا تنبت إلا في الصحراء|K:سأحضرها قبل اكتمال القمر",
     "K:الرمل يمحو آثاري لكنه لا يمحو وعدي",
     "V:أنا راعية ضاعت أغنامي بين العقارب|K:ابقي خلفي يا خالة",
     "N:ظهرت واحة تحرسها عيون كثيرة|K:الماء هنا يعني أن الزهرة قريبة",
     "V:ملكة العقارب تخبئ الزهرة في قصرها|K:إذن سأطرق بابها",
     "N:أضاءت الزهرة وسط الظلام|K:انتظروني يا صغار"],
 2: ["N:عادت ليان بالدواء فوجدت القرية بيضاء|V:أمك آخر من تجمد وهي تنتظرك|K:سأذيب هذا الجليد ولو بقلبي",
     "K:حتى الطيور وقفت في مكانها",
     "V:أنا ساحرة صغيرة أعرف أصل اللعنة|K:دليني وأنا أحميك",
     "N:رأت صورتها في الجليد تبكي|K:الخوف يزورني لكنه لا يقودني",
     "V:ملكة الثلج فقدت أختها فجمدت قلبها|K:ربما تحتاج من يسمعها",
     "N:على القمة وقفت ليان وحدها أمام الجميع|K:لأجل أمي وقريتي"],
}
F_BOSS = [
 "فتاة وحدها هنا|وحدها تكفي", "أين تظنين نفسك ذاهبة|إلى حيث تخبئون أهلي", "خنجرك يضحكني|اضحك ما دمت تقدر",
 "ابكي وارجعي|بكيت أمس واليوم أقاتل", "لن يسمع أحد صراخك|لن أصرخ أنا هنا لأنتصر", "ناري ستذيب عزمك|عزمي أقدم من نارك",
 "سقط قبلك فرسان|لم يكن معهم سبب مثل سببي", "مقبرتي واسعة|احتفظ بها لنفسك", "المرايا ستحبسك|سأكسرها وأخرج",
 "الأسوار لا تفتح لك|إذن أفتحها بيدي", "من علمك القتال|أمي والأيام الصعبة", "المستنقع جائع|فليصبر طويلا",
 "الرمل قبرك|والرمل يشهد أني وقفت", "يداك ترتجفان|من البرد لا منك", "صرت رمادا مثل بيتك|البيوت تبنى من جديد",
 "المعبد لا يدخله الغرباء|ولا يسكنه اللصوص", "صاعقتي لا تخطئ|وأنا لا أقف مكاني", "استسلمي وأعفو عنك|العفو يطلبه الظالم",
 "نجمك أفل|بل لم يشرق بعد", "التنين سيدي|إذن أخبره أني قادمة", "فروعي ستقيدك|سأقطعها غصنا غصنا",
 "عظامك تنقص مجموعتي|مجموعتك ستبقى ناقصة", "الحمم تحت قدميك|والعزم فوقها", "ثلجي لا يرحم|وأنا لا أطلب الرحمة",
 "الليل ملكي|والفجر لي", "قطرة سم تكفي|إن استطعت الوصول", "رعدي يصم الآذان|صوت أخي أعلى في قلبي",
 "أعرف أسرارك|ولا تعرف شجاعتي", "ستضيعين في الفراغ|قريتي دليلي", "اجتمعنا كلنا عليك|وأنا معي دعاء كل أهلي",
]
_story19 = story_lines
def story_lines(level, kind):
    if not (_S["bank"] or {}).get("female") or kind.startswith("wave"):
        return _story19(level, kind)
    G["scene"], m = kind, G["mode"]
    if kind == "boss":
        a, b = F_BOSS[level - 1].split("|")
        return [("B", a, "..."), ("K", b, "...")]
    if kind == "end":
        return [_say("N:انكسر الظلام وعادت ليان إلى حضن قريتها"), _say("V:صرت حكاية نرويها لبناتنا")]
    if level % 5 != 1:
        return []
    lines = [_say(t) for t in F_CHAPTERS[m][(level - 1) // 5].split("|")]
    if level == 1 and m == 0:
        lines += [("T", text, rect) for rect, text in TOUR]
    return lines

TOUR[-1] = (pygame.Rect(420, 296, 120, 94), "مدخل الكهف فيه وحوش وجائزة")

# --- مدخل الكهف من الخارج ---
def _burrow19(self, x, ground_y):
    pygame.sprite.Sprite.__init__(self)
    s, rng = pygame.Surface((112, 88), pygame.SRCALPHA), random.Random(9)
    rock = [(0, 88), (6, 54), (20, 26), (42, 8), (66, 4), (90, 20), (106, 50), (112, 88)]
    pygame.draw.polygon(s, (108, 98, 104), rock)
    for _ in range(70):
        px, py = rng.randrange(8, 104), rng.randrange(8, 86)
        if s.get_at((px, py)).a:
            pygame.draw.circle(s, rng.choice(((134, 122, 126), (84, 74, 84), (150, 136, 132))), (px, py), rng.randint(3, 8))
    pygame.draw.ellipse(s, (58, 46, 52), (24, 30, 64, 96))
    pygame.draw.ellipse(s, (12, 6, 10), (31, 38, 50, 90))
    for dx, h in ((38, 14), (50, 22), (64, 18), (74, 11)):   # صواعد بالفتحة
        pygame.draw.polygon(s, (150, 138, 140), [(dx - 5, 40), (dx + 5, 40), (dx, 40 + h)])
    for px in (18, 93):
        pygame.draw.rect(s, (110, 70, 36), (px - 3, 52, 6, 30))
    for px in (30, 52, 76):
        pygame.draw.circle(s, (86, 160, 60), (px, 14 + abs(52 - px) // 3), 8)
    self.base = _outline(s, INK)
    self.image = self.base.copy()
    self.rect = self.image.get_rect(midbottom=(x, ground_y + 2))
    self.value = 0

def _burrow_update(self):
    t = pygame.time.get_ticks()
    self.image = self.base.copy()
    for px in (20, 95):
        flame = 8 + int(math.sin(t * 0.02 + px) * 3)
        pygame.draw.ellipse(self.image, (255, 130, 30), (px - 6, 52 - flame, 12, flame + 6))
        pygame.draw.ellipse(self.image, (255, 232, 120), (px - 3, 54 - flame // 2, 6, flame // 2 + 3))
    if t % 3000 > 500:   # عيون ترمش بالداخل
        for px in (51, 65):
            pygame.draw.circle(self.image, (255, 70, 50), (px, 68), 3)
Burrow.__init__, Burrow.update = _burrow19, _burrow_update

# --- مؤثرات: أرقام طائرة وشرر واهتزاز وانتقال ونجوم ---
FX = []
def add_fx(pos, text, color):
    FX.append([float(pos[0]), float(pos[1]), 40, text, color,
               [(random.uniform(-3, 3), random.uniform(-3, 2)) for _ in range(8)]])

def draw_fx(surface, cam_x):
    for f in FX:
        x, y, life, text, color, sparks = f
        f[2] -= 1
        age = 40 - life
        if age < 16:
            for vx, vy in sparks:
                surface.fill(color, (int(x - cam_x + vx * age), int(y + vy * age + age * age * 0.1), 4, 4))
        img = load_font(18, True).render(text, True, color)
        surface.blit(img, img.get_rect(center=(x - cam_x, y - age)))
    FX[:] = [f for f in FX if f[2] > 0]

def get_stars(level):
    return (_S["bank"] or {}).get(f"stars{G['mode']}", 0) >> (level * 2) & 3


def _star(surface, x, y, r, color):
    pts = [(x + math.cos(i * math.pi / 5 - math.pi / 2) * (r if i % 2 == 0 else r / 2.4),
            y + math.sin(i * math.pi / 5 - math.pi / 2) * (r if i % 2 == 0 else r / 2.4)) for i in range(10)]
    pygame.draw.polygon(surface, color, pts)

_take = Player.take_damage
def _take_shake(self):
    hit = _take(self)
    if hit:
        G["shake"] = 12
    return hit
Player.take_damage = _take_shake

_map19 = draw_level_map
def draw_level_map(surface, unlocked):
    _map19(surface, unlocked)
    for lv in range(1, TOTAL_LEVELS + 1):
        r, n = level_rect(lv), get_stars(lv)
        for i in range(n):
            _star(surface, r.right - 30 + i * 11, r.y + 9, 6, GOLD)

def present():
    if G.get("banner"):
        G["banner"][0] -= 1
        t, stars = G["banner"]
        box = pygame.Rect(330, 66, 300, 92)
        pygame.draw.rect(canvas, (24, 22, 48), box, border_radius=16)
        pygame.draw.rect(canvas, GOLD, box, 3, border_radius=16)
        img = load_font(22, True).render("أحسنت! اكتملت المرحلة" if AR_FONT else "STAGE CLEAR!", True, WHITE)
        canvas.blit(img, img.get_rect(center=(480, 90)))
        for i in range(3):
            _star(canvas, 430 + i * 50, 132, 19, GOLD if i < stars and t < 130 - i * 18 else (80, 80, 100))
        if t <= 0:
            G["banner"] = None
    if G.get("fade", 0) > 0:
        G["fade"] -= 1
        veil = pygame.Surface(canvas.get_size())
        veil.set_alpha(G["fade"] * 12)
        canvas.blit(veil, (0, 0))
    dx = 0
    if G.get("shake", 0) > 0:
        G["shake"] -= 1
        dx = random.randint(-G["shake"], G["shake"]) // 2
    _, ox, oy, w, h = get_viewport_transform(screen.get_size())
    if ox or oy or dx:
        screen.fill(BLACK)
    if (w, h) == canvas.get_size():
        screen.blit(canvas, (ox + dx, oy))
    else:
        _scale(canvas, (w, h), screen.subsurface((ox, oy, w, h)))
    pygame.display.flip()

_build19 = build_level
def build_level(level_num):
    out = _build19(level_num)
    TRAPS[:] = [t for t in TRAPS if abs(t.rect.centerx - 1700) > 130]
    FX.clear()
    G["fade"], G["banner"] = 20, None
    return out

# ---------- 20) فخاخ موزعة + كهف متدرج + اختيار البطل + إشارة التعبئة ----------
# --- منشار متحرك ---
class Saw(Trap):
    def __init__(self, x, ground_y, offset):
        super().__init__(x, ground_y, offset)
        self.home, self.rect = x, pygame.Rect(x, ground_y - 30, 30, 30)

    def update(self):
        self.t += 1
        self.rect.x = self.home + int(math.sin(self.t * 0.028) * 70)
        self.is_active = True

    def draw(self, surface, cam_x):
        cx, cy = self.rect.centerx - cam_x, self.ground_y - 17
        pygame.draw.rect(surface, (50, 46, 60), (self.home - 75 - cam_x, self.ground_y - 4, 180, 4))
        pts = [(cx + math.cos(a * math.pi / 9 + self.t * 0.25) * (21 if a % 2 else 14),
                cy + math.sin(a * math.pi / 9 + self.t * 0.25) * (21 if a % 2 else 14)) for a in range(18)]
        pygame.draw.polygon(surface, (205, 214, 228), pts)
        pygame.draw.polygon(surface, INK, pts, 2)
        pygame.draw.circle(surface, RED, (int(cx), int(cy)), 5)

_build20 = build_level
def build_level(level_num):
    out = _build20(level_num)
    gy, rng = out[7], random.Random(level_num * 41 + G["mode"])
    kinds = [Trap, Rock] + ([Saw] if level_num >= 6 else [])
    step = max(330, 560 - level_num * 8)   # المسافة بين فخ وفخ تقل تدريجياً
    x, i, TRAPS[:] = 950, 0, []
    while x < BOSS_ARENA_START - 260:
        px = x + rng.randint(-60, 60)
        if abs(px - 1700) > 170:   # بعيد عن مدخل الكهف
            TRAPS.append(kinds[i % len(kinds)](px, gy, rng.randrange(150)))
            i += 1
        x += step
    return out

# --- الكهف: يصعب كلما تقدمت ---
def cave_waves(level):
    return min(5, 3 + (level - 1) // 7)

_cave20 = cave_monster
def cave_monster(number, level, ground_y, wave):
    e = _cave20(number, level, ground_y, wave)
    hard = (level - 1) / 29
    e.chase *= 0.75 + hard * 0.6
    e.hp = e.max_hp = 1 + int(hard * 3) + (wave >= 4)
    e.delay = int(75 - hard * 45)
    return e

# --- اختيار البطل أول ما تفتح اللعبة ---
G["pick"] = True
BTN_HERO = pygame.Rect(16, 16, 210, 52)
PICK = [pygame.Rect(230, 140, 230, 210), pygame.Rect(500, 140, 230, 210)]

def set_gender(female):
    bank = _S["bank"]
    bank["female"] = female
    bank["owned"] |= 1 << F
    _equip("skin", max(i for i in _page() if bank["owned"] >> i & 1))

_click20 = _click
def _click(pos):
    if G["pick"]:
        for female, rect in enumerate(PICK):
            if rect.collidepoint(pos):
                set_gender(female)
                G["pick"] = False
        return True
    if not _S["open"] and BTN_HERO.collidepoint(pos):
        set_gender(1 - _S["bank"]["female"])
        return True
    return _click20(pos)

_touch20 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch20(surface, rect, label, font, *a, **k)
    if rect == BTN_SHOOT:
        _reload_ring(surface)
    if not (_S["menu"] and rect == BTN_SHOP_OPEN and not _S["open"]):
        return
    female = _S["bank"]["female"]
    _button(surface, BTN_HERO, "البطل: أنثى  ⇄" if female else "البطل: ذكر  ⇄", load_font(20, True), fill=(120, 40, 90) if female else (35, 75, 135))
    if G["pick"]:
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        veil.fill((8, 8, 20, 255))
        surface.blit(veil, (0, 0))
        _text(surface, "اختر بطلك", 36, GOLD, (480, 80))
        for i, (card, name) in enumerate(zip(PICK, ("ذكر", "أنثى"))):
            pygame.draw.rect(surface, (90, 34, 70) if i else (28, 56, 104), card, border_radius=20)
            pygame.draw.rect(surface, GOLD if i == female else (130, 140, 170), card, 4, border_radius=20)
            img = _scale(skin_frames(F if i else 0)["idle_r"], (144, 120))
            surface.blit(img, img.get_rect(center=(card.centerx, card.y + 86)))
            _text(surface, name, 28, WHITE, (card.centerx, card.bottom - 34))
        _text(surface, "فيك تغيره بأي وقت من زر البطل", 18, CYAN, (480, 385))

# --- إشارة التعبئة ---
def _cycle_icon(surface, center, r, color, turn):
    x, y = center
    for k in (0, math.pi):
        a = turn + k
        pygame.draw.arc(surface, color, (x - r, y - r, r * 2, r * 2), -a - 2.2, -a, 4)
        tip = (x + math.cos(a) * r, y + math.sin(a) * r)
        pygame.draw.polygon(surface, color, [(tip[0] + math.cos(a) * 7, tip[1] + math.sin(a) * 7),
                                             (tip[0] - math.cos(a) * 7, tip[1] - math.sin(a) * 7),
                                             (tip[0] - math.sin(a) * 9, tip[1] + math.cos(a) * 9)])

def _reload_ring(surface):
    p = _S["player"]
    if p is None or _S["menu"]:
        return
    if p.reload_timer > 0:
        done = 1 - p.reload_timer / RELOAD_FRAMES
        pygame.draw.rect(surface, (20, 20, 34), BTN_SHOOT, border_radius=12)
        h = int(BTN_SHOOT.height * done)
        pygame.draw.rect(surface, (190, 110, 30), (BTN_SHOOT.x, BTN_SHOOT.bottom - h, BTN_SHOOT.width, h), border_radius=12)
        pygame.draw.rect(surface, GOLD, BTN_SHOOT, 3, border_radius=12)
        _cycle_icon(surface, BTN_SHOOT.center, 21, WHITE, pygame.time.get_ticks() * 0.008)
    elif p.ammo <= 5:
        pygame.draw.circle(surface, RED, (BTN_SHOOT.right - 6, BTN_SHOOT.y + 6), 13)
        _text(surface, str(p.ammo), 14, WHITE, (BTN_SHOOT.right - 6, BTN_SHOOT.y + 6))

_fx20 = draw_fx
def draw_fx(surface, cam_x):
    _fx20(surface, cam_x)
    p = _S["player"]
    if p.reload_timer > 0:   # شريط فوق رأس البطل
        x, y = p.rect.centerx - cam_x, p.rect.top - 30
        pygame.draw.rect(surface, INK, (x - 24, y, 48, 9), border_radius=4)
        pygame.draw.rect(surface, ORANGE, (x - 22, y + 2, int(44 * (1 - p.reload_timer / RELOAD_FRAMES)), 5))
        _cycle_icon(surface, (x, y - 14), 9, WHITE, pygame.time.get_ticks() * 0.01)
    if not G.get("cave") and p.rect.x < BOSS_ARENA_START - 40:   # شريط الطريق للزعيم
        bar = pygame.Rect(330, 53, 300, 8)
        pygame.draw.rect(surface, INK, bar.inflate(4, 4), border_radius=6)
        pygame.draw.rect(surface, GOLD, (bar.x, bar.y, int(bar.width * p.rect.x / (BOSS_ARENA_START - 40)), 8), border_radius=4)
        pygame.draw.circle(surface, RED, (bar.right + 10, bar.centery), 9)
        for dx in (-3, 3):
            pygame.draw.circle(surface, WHITE, (bar.right + 10 + dx, bar.centery - 1), 2)

# ---------- 21) إصابة واضحة + لافا + نص زعيم ----------
MODE_NAMES[1] = "LAVA LAND"
MODE_COLORS[1] = ((74, 46, 44), (128, 70, 56), (110, 30, 24))
AR["LAVA LAND"] = "أرض اللافا"
BOSS_HURT = 26

_back21 = build_backdrop_tile
def build_backdrop_tile(bg, style, level):
    if G["mode"] != 1:
        return _back21(bg, style, level)
    s, rng = pygame.Surface((640, 193)), random.Random(level * 31)
    for y in range(193):
        pygame.draw.line(s, _mix((24, 8, 16), (190, 66, 30), y / 193), (0, y), (640, y))
    for cx in (110, 330, 540):
        top = rng.randint(45, 85)
        pygame.draw.polygon(s, (48, 24, 28), [(cx - 130, 170), (cx - 22, top), (cx + 22, top), (cx + 130, 170)])
        pygame.draw.polygon(s, (255, 130, 30), [(cx - 22, top), (cx + 22, top), (cx + 8, top + 14), (cx + 3, top + 46), (cx - 6, top + 12)])
        for k in range(5):
            pygame.draw.circle(s, _mix((90, 60, 62), INK, k / 8), (cx + rng.randint(-18, 26), top - 8 - k * 9), 8 + k)
    s.fill((60, 30, 30), (0, 162, 640, 31))
    for _ in range(90):
        s.fill(rng.choice(((255, 120, 30), (255, 200, 60), (150, 40, 20))), (rng.randrange(640), rng.randrange(20, 190), 2, 2))
    return pygame.transform.scale2x(s).convert()

def _lava(surface, x, y, w, h):
    t = pygame.time.get_ticks() * 0.006
    surface.fill((230, 80, 20), (x, y, w, h))
    for i in range(0, w, 12):
        pygame.draw.circle(surface, (255, 190, 50), (x + i + 6, y + int(math.sin(t + i) * 3) + 3), 6)

class LavaFall(Trap):
    """شلال لافا: انتظر حتى يتوقف ثم اعبر"""
    def __init__(self, x, ground_y, offset):
        super().__init__(x, ground_y, offset)
        self.rect = pygame.Rect(x, 46, 54, ground_y - 46)

    def update(self):
        self.t = (self.t + 1) % 220
        self.is_active = self.t >= 120

    def draw(self, surface, cam_x):
        x = int(self.rect.x - cam_x)
        surface.fill((60, 40, 40), (x - 6, 46, 66, 16))
        if self.is_active:
            _lava(surface, x, 60, 54, self.ground_y - 60)
            for i in range(6):
                pygame.draw.circle(surface, (255, 225, 90), (x + 8 + i * 8, 62 + (self.t * 9 + i * 57) % (self.ground_y - 70)), 4)
        elif self.t > 80:   # تحذير: قطرات
            for i in range(3):
                pygame.draw.circle(surface, ORANGE, (x + 12 + i * 15, 68 + (self.t * 3 + i * 23) % 60), 4)

class LavaPool(Trap):
    def __init__(self, x, ground_y, width):
        super().__init__(x, ground_y, 0)
        self.rect = pygame.Rect(x, ground_y - 4, width, 8)

    def update(self):
        self.is_active = True

    def draw(self, surface, cam_x):
        _lava(surface, int(self.rect.x - cam_x), self.ground_y - 6, self.rect.width, BASE_HEIGHT - self.ground_y + 6)

class Mover(Platform):
    def __init__(self, x0, x1, y, phase):
        super().__init__(x0, y, 110, 22, (96, 60, 52), (210, 110, 50))
        self.x0, self.x1, self.t, self.dx = x0, x1, phase, 0

    def move(self):
        self.t += 0.022
        new = int(self.x0 + (self.x1 - self.x0) * (0.5 - 0.5 * math.cos(self.t)))
        self.dx, self.rect.x = new - self.rect.x, new

_update21 = Player.update
def _player21(self, platforms, *a, **k):
    movers = [p for p in platforms if isinstance(p, Mover)]
    riding = [p for p in movers if self.on_ground and self.rect.bottom == p.rect.top and p.rect.left - 20 < self.rect.centerx < p.rect.right + 20]
    for p in movers:
        p.move()
    if riding:
        self.rect.x += riding[0].dx
    if getattr(self, "knock", 0) > 0:   # الدفع بعيداً عن الضربة
        self.knock -= 1
        self.vel_x, self.dash_timer = self.knock_dir * 8, 0
    before = self.rect.copy()
    _update21(self, platforms, *a, **k)
    if G.get("cave"):
        return
    for t in TRAPS:
        if isinstance(t, LavaFall) and t.is_active and self.rect.colliderect(t.rect) and not before.colliderect(t.rect):
            self.rect.x, self.dash_timer = before.x, 0   # لا يمكن العبور أثناء التدفق
        if isinstance(t, LavaPool) and self.rect.bottom >= t.ground_y - 2 and t.rect.left < self.rect.centerx < t.rect.right:
            self.take_damage()
            self.vel_y, self.on_ground = -11.5, False
Player.update = _player21

_hurt21 = Player.take_damage
def _hurt(self):
    hit = _hurt21(self)
    if hit:
        source = G.get("hit_from", self.rect.centerx + self.direction)
        self.knock, self.knock_dir = 10, -1 if source > self.rect.centerx else 1
        self.vel_y = -7.5
        G["shake"], G["hurt"] = 9, BOSS_HURT
    return hit
Player.take_damage = _hurt

_fx21 = draw_fx
def draw_fx(surface, cam_x):
    _fx21(surface, cam_x)
    p, t = _S["player"], G.get("hurt", 0)
    _dash_bar(surface, p, cam_x)
    if t <= 0:
        return
    G["hurt"] = t - 1
    if t > BOSS_HURT - 12:   # إطار أحمر خفيف على المعالج
        pygame.draw.rect(surface, (220, 30, 44), (0, 46, BASE_WIDTH, BASE_HEIGHT - 46), 8)
    x, rise = p.rect.centerx - cam_x, (BOSS_HURT - t) * 3
    for side in (-1, 1):   # قلب مكسور يطير
        draw_heart(surface, int(x + side * (6 + rise // 4)), int(p.rect.top - 24 - rise), size=12 if side < 0 else 9)
    pygame.draw.line(surface, WHITE, (x, p.rect.top - 30 - rise), (x - 4, p.rect.top - 12 - rise), 3)
    if t > BOSS_HURT - 8:   # انفجار الضربة
        for k in range(10):
            a, r = k * math.tau / 10, 14 + (BOSS_HURT - t) * 6
            pygame.draw.line(surface, GOLD, (x + math.cos(a) * r, p.rect.centery + math.sin(a) * r),
                             (x + math.cos(a) * (r + 12), p.rect.centery + math.sin(a) * (r + 12)), 4)

def _dash_bar(surface, p, cam_x):
    if p.dash_cooldown > 0:
        x, y = p.rect.centerx - cam_x, p.rect.bottom + 6
        surface.fill(INK, (x - 20, y, 40, 6))
        surface.fill(CYAN, (x - 19, y + 1, int(38 * (1 - p.dash_cooldown / max(1, p.dash_cd))), 4))

# --- طور اللافا + شلالات في كل الأطوار ---
_build21 = build_level
def build_level(level_num):
    out = _build21(level_num)
    ground, elevated, enemies, coins, gy = out[0], out[1], out[2], out[3], out[7]
    pools = []
    if G["mode"] == 1:
        for i, x in enumerate((900, 2150, 2850)):
            width = 320 + min(120, level_num * 4)
            pools.append(LavaPool(x, gy, width))
            for group in (elevated, enemies, coins):
                for item in list(group):
                    if item.rect.right > x - 60 and item.rect.left < x + width + 60 and getattr(item, "etype", "") != "boss":
                        item.kill()
            half = width // 2
            if level_num >= 8 or i == 1:   # منصتين تتحركان
                elevated.add(Mover(x - 10, x + half - 90, gy - 56, 0), Mover(x + half - 20, x + width - 100, gy - 74, math.pi / 2))
            else:
                elevated.add(Mover(x - 10, x + width - 100, gy - 60, 0))
            coins.add(Coin(x + half, gy - 130, value=15))
    falls = [LavaFall(x, gy, x % 200) for x in ((1450, 2000) if level_num >= 2 or G["mode"] == 1 else (2000,))]
    def clear(t):
        return all(abs(t.rect.centerx - f.rect.centerx) > 150 for f in falls) and \
               all(t.rect.right < p.rect.left - 90 or t.rect.left > p.rect.right + 90 for p in pools)
    TRAPS[:] = [t for t in TRAPS if clear(t)] + falls + pools
    return out

# --- قصة طور اللافا ---
MODE_STORY[1] = []
CHAPTERS[1] = [
    "N:ثار بركان قديم وبدأت الأرض تحترق|V:الحكيم صعد إلى البركان ليوقفه ولم يعد|K:هو من رباني ولن أتركه",
    "K:هذه عصا الحكيم بجانب النار|K:إذن مر من هنا",
    "V:أنا حارس المنجم والوحوش أخذت مفاتيحي|K:ابق خلفي وسأفتح الطريق",
    "N:اهتز الجبل وانشقت الأرض|K:المنصات تتحرك فلأحسب خطوتي",
    "V:الحكيم سجين عند سيد النار|K:إذن أعرف أين أذهب",
    "N:ظهر قصر أسود فوق بحر من اللافا|K:انتظرني يا معلمي",
]
F_CHAPTERS[1] = [
    "N:ثار البركان ووصل الدخان إلى القرية|V:يا ليان لا يطفئه إلا حجر الماء في قلبه|K:سأحضره قبل أن تصل النار إلى بيوتنا",
    "K:الأرض حارة لكن خطواتي ثابتة",
    "V:أنا راعية وأغنامي علقت بين النيران|K:ابقي خلفي يا خالة",
    "N:اهتز الجبل وانشقت الأرض|K:المنصات تتحرك فلأنتظر اللحظة المناسبة",
    "V:سيد النار يخبئ حجر الماء في قصره|K:إذن سأطرق بابه",
    "N:لمع حجر الماء وسط اللهب|K:اصبروا قليلا أنا قادمة",
]

# --- نص زعيم في آخر الكهف ---
_cave21 = cave_monster
def cave_monster(number, level, ground_y, wave):
    e = _cave21(number, level, ground_y, wave)
    if wave > cave_waves(level):
        e.big = {"goblin": (135, 120), "bat": (175, 108), "spider": (132, 104), "ghost": (124, 128)}[e.etype]
        e.rect = pygame.Rect((0, 0), e.big)
        e.rect.midbottom = (760, ground_y)
        e.px, e.py = float(e.rect.x), float(e.rect.y)
        e.hp = e.max_hp = 12 + level // 2
        e.image = _scale(e.image, e.big)
        e.rage, e.base_chase = 0, e.chase
    return e

_update22 = Enemy.update
def _mini(self, player, ground_y, spikes, projectiles, **k):
    big = getattr(self, "big", None)
    if big:   # يغضب ويهجم كل بضع ثوان
        self.rage += 1
        self.chase = self.base_chase * (2.8 if self.rage % 180 > 140 else 0.8)
    _update22(self, player, ground_y, spikes, projectiles, **k)
    if big:
        self.image = _scale(self.image, big)
        if 110 < self.rage % 180 <= 140:
            pygame.draw.circle(self.image, RED, (big[0] // 2, 12), 11)
            self.image.fill(WHITE, (big[0] // 2 - 2, 5, 4, 9))
            self.image.fill(WHITE, (big[0] // 2 - 2, 16, 4, 4))
Enemy.update = _mini

_bar21 = Enemy.draw_boss_bar
def _bar(self, surface, cam_x):
    if not getattr(self, "big", None):
        return _bar21(self, surface, cam_x)
    r = pygame.Rect(self.rect.centerx - cam_x - 55, max(50, self.rect.top - 14), 110, 9)
    surface.fill(INK, r)
    surface.fill((200, 70, 220), (r.x, r.y, int(r.width * max(0, self.hp) / self.max_hp), r.height))
    pygame.draw.rect(surface, GOLD, r, 2)
Enemy.draw_boss_bar = _bar

# المنصة المتحركة: صخرة واضحة
_mover_init = Mover.__init__
def _stone_mover(self, *a):
    _mover_init(self, *a)
    self.image = pygame.Surface((110, 22), pygame.SRCALPHA)
    pygame.draw.rect(self.image, (116, 96, 104), (0, 0, 110, 22), border_radius=7)
    pygame.draw.rect(self.image, (214, 190, 186), (5, 2, 100, 5), border_radius=3)
    pygame.draw.rect(self.image, INK, (0, 0, 110, 22), 2, border_radius=7)
Mover.__init__ = _stone_mover

# ---------- 23) إصابة خفيفة + نجوم أسهل + وضع المطور ----------
# السبب القديم للتعليق: طبقة شفافة بحجم الشاشة تُنشأ كل إطار
_edges = []
_hurt23 = Player.take_damage
def _light_hurt(self):
    hit = _hurt23(self)
    if hit:
        G["hurt"], G["shake"], G["ouch"] = 0, 9, 20
        self.invulnerable_frames = 75   # وقت أطول قبل الضربة التالية
    return hit
Player.take_damage = _light_hurt

_fx23 = draw_fx
def draw_fx(surface, cam_x):
    _fx23(surface, cam_x)
    t = G.get("ouch", 0)
    if t <= 0:
        return
    G["ouch"] = t - 1
    if not _edges:   # تُصنع مرة واحدة فقط
        for size in ((16, BASE_HEIGHT - 46), (BASE_WIDTH, 12)):
            bar = pygame.Surface(size)
            bar.fill((220, 20, 40))
            bar.set_alpha(150)
            _edges.append(bar.convert())
    side, low = _edges
    surface.blit(side, (0, 46))
    surface.blit(side, (BASE_WIDTH - 16, 46))
    surface.blit(low, (0, BASE_HEIGHT - 12))
    p = _S["player"]
    x, y = p.rect.centerx - cam_x, p.rect.top - 22 - (20 - t) * 2
    draw_heart(surface, x, y, size=11)
    pygame.draw.line(surface, WHITE, (x + 2, y - 5), (x - 3, y + 14), 3)

# --- ثلاث نجوم أسهل: مسموح تخسر قلبين ---
def finish_level(level, player, bank):
    stars = 3 if player.health >= player.max_health - 2 else 2 if player.health >= 2 else 1
    key = f"stars{G['mode']}"
    if stars > (bank[key] >> (level * 2) & 3):
        bank[key] = bank[key] & ~(3 << (level * 2)) | stars << (level * 2)
    G["banner"] = [150, stars]

# --- وضع المطور: اضغط على عنوان اللعبة 7 مرات ---
DEV_TITLE = pygame.Rect(270, 18, 420, 88)
DEV_BACKUP = os.path.join(os.path.dirname(os.path.abspath(SAVE_PATH)), "dev_backup.json")


_click23 = _click
def _click(pos):
    if not G["pick"] and not _S["open"] and DEV_TITLE.collidepoint(pos):
        G["taps"] = G.get("taps", 0) + 1
        if G["taps"] >= 7:
            G["taps"] = 0
            toggle_dev()
        return True
    G["taps"] = 0
    return _click23(pos)

_art23 = draw_menu_art
def draw_menu_art(surface, bank):
    _art23(surface, bank)
    if G.get("toast") and G["toast"][0] > 0:
        G["toast"][0] -= 1
        img = load_font(20, True).render(G["toast"][1], True, WHITE)
        box = img.get_rect(center=(480, 135))
        pygame.draw.rect(surface, (28, 22, 52), box.inflate(30, 16), border_radius=10)
        surface.blit(img, box)

# --- وضع المطور المخفي: 7 ضغطات على عنوان اللعبة (و7 ثانية للرجوع) ---
DEFAULT_UPGRADES.update({"dev": 0})
TITLE_RECT = pygame.Rect(270, 18, 420, 88)
_taps = []

def toggle_dev():
    bank, backup = _S["bank"], SAVE_PATH + ".bak"
    if bank.get("dev"):   # رجوع لتقدمك الأصلي
        try:
            with open(backup, "r", encoding="utf-8") as f:
                old = json.load(f)
        except Exception as err:
            print("BACKUP ERROR:", err)
            return
        bank.update(DEFAULT_UPGRADES)
        bank.update(old)
    else:
        try:
            with open(backup, "w", encoding="utf-8") as f:
                json.dump(bank, f)
        except Exception as err:
            print("BACKUP ERROR:", err)
            return   # بدون نسخة احتياطية لا نغيّر شيئاً
        bank.update(dev=1, unlocked=TOTAL_LEVELS, unlocked1=TOTAL_LEVELS, unlocked2=TOTAL_LEVELS, cleared=7,
                    bank_score=999999, owned=(1 << len(SKINS)) - 1, wowned=(1 << len(W_SKINS)) - 1)
    save_data(bank)
    _S["player"].score = bank["bank_score"]
    KNIGHT_FRAMES.update(skin_frames(bank["skin"]))
    SFX.play("upgrade")

_click_dev = _click
def _click(pos):
    if not G["pick"] and not _S["open"] and TITLE_RECT.collidepoint(pos):
        now = pygame.time.get_ticks()
        _taps[:] = [t for t in _taps if now - t < 4000] + [now]
        if len(_taps) >= 7:
            _taps.clear()
            toggle_dev()
        return True
    return _click_dev(pos)

_touch_dev = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch_dev(surface, rect, label, font, *a, **k)
    if _S["menu"] and rect == BTN_SHOP_OPEN and not _S["open"] and not G["pick"] and _S["bank"].get("dev"):
        _text(surface, "وضع المطور", 18, GOLD, (870, 36))

# ---------- 24) نقاط حفظ + مكافأة يومية + مهام + دليل الوحوش ----------
import datetime
DEFAULT_UPGRADES.update({"daily": 0, "streak": 0, "mk": 0, "mc": 0, "mf": 0, "tk": 0, "tc": 0, "tf": 0})
CHECK_X = 1850
MISSIONS = [("mk", "tk", "اقتل {} وحش", 15, 500), ("mc", "tc", "اجمع {} عملة", 40, 400), ("mf", "tf", "أنه {} مرحلة بدون إصابة", 1, 800)]

def toast(text):
    G["toast"] = [150, text]

def mission_step(key):
    bank = _S["bank"]
    if bank is None or bank.get("dev"):
        return
    bank[key] += 1
    for k, tier, text, base, prize in MISSIONS:
        if k == key and bank[k] >= base * (bank[tier] + 1):
            bank[k] = 0
            bank[tier] += 1
            bank["bank_score"] += prize
            _S["player"].score += prize
            save_data(bank)
            toast(f"مهمة مكتملة! +{prize}")

_kill24 = Enemy.kill
def _count_kill(self):
    if self.etype != "boss" and self.hp <= 0 and self.alive():
        mission_step("mk")
    _kill24(self)
Enemy.kill = _count_kill

def _count_coin(self):
    if self.value and _S["player"] is not None and self.rect.colliderect(_S["player"].rect):
        mission_step("mc")
    pygame.sprite.Sprite.kill(self)
Coin.kill = _count_coin

_finish24 = finish_level
def finish_level(level, player, bank):
    _finish24(level, player, bank)
    G["check"] = None
    if player.health >= player.max_health:
        mission_step("mf")

_build24 = build_level
def build_level(level_num):
    out = _build24(level_num)
    TRAPS[:] = [t for t in TRAPS if isinstance(t, LavaPool) or abs(t.rect.centerx - CHECK_X) > 150]
    return out

_fx24 = draw_fx
def draw_fx(surface, cam_x):
    p = _S["player"]
    here = (G["mode"], G.get("level"))
    if not G.get("cave"):
        if G.get("check") != here and CHECK_X <= p.rect.x < CHECK_X + 200:
            G["check"] = here
            toast("تم حفظ مكانك")
            SFX.play("upgrade")
        x, gy = CHECK_X - cam_x, BASE_HEIGHT - 54
        pygame.draw.rect(surface, (200, 190, 170), (x, gy - 70, 5, 70))
        wave = int(math.sin(pygame.time.get_ticks() * 0.008) * 4)
        pygame.draw.polygon(surface, (80, 220, 100) if G.get("check") == here else (150, 150, 160),
                            [(x + 5, gy - 70), (x + 40, gy - 60 + wave), (x + 5, gy - 46)])
    _fx24(surface, cam_x)

_level24 = build_level
def build_level(level_num):
    G["level"] = level_num
    return _level24(level_num)

# --- المكافأة اليومية ---
def check_daily():
    bank = _S["bank"]
    today = datetime.date.today().toordinal()
    if G.get("gift") is not None or bank is None or bank["daily"] >= today:
        return
    bank["streak"] = bank["streak"] % 7 + 1 if bank["daily"] == today - 1 else 1
    prize = 200 + 100 * bank["streak"]
    bank["daily"] = today
    bank["bank_score"] += prize
    _S["player"].score = bank["bank_score"]
    save_data(bank)
    G["gift"] = (bank["streak"], prize)

# --- شاشات القائمة: المهام والدليل ---
BTN_QUEST = pygame.Rect(150, 388, 190, 46)
BTN_BOOK = pygame.Rect(620, 388, 190, 46)
BOOK = [("goblin", "الغول: يركض نحوك فاقفز فوقه أو ارمه من بعيد"), ("bat", "الخفاش: ينقض من فوق فتحرك قبل أن يصل"),
        ("ghost", "الشبح: يرمي النار فاقفز فوق كراته"), ("spider", "العنكبوت: ينزل بخيطه فانتظر صعوده"),
        ("boss", "الزعيم: علامة التعجب تعني ضربة قادمة")]

def _panel(surface, title):
    surface.fill((14, 18, 34))
    _text(surface, title, 30, GOLD, (480, 36))
    _button(surface, BTN_CLOSE, "BACK", load_font(20, True))

def _draw_page(surface):
    bank = _S["bank"]
    if G["page"] == "quest":
        _panel(surface, "المهام")
        for i, (k, tier, text, base, prize) in enumerate(MISSIONS):
            need, y = base * (bank[tier] + 1), 80 + i * 92
            pygame.draw.rect(surface, (30, 38, 64), (180, y, 600, 78), border_radius=12)
            _text(surface, text.format(need), 22, WHITE, (480, y + 24))
            pygame.draw.rect(surface, INK, (210, y + 52, 440, 12), border_radius=6)
            pygame.draw.rect(surface, CYAN, (210, y + 52, int(440 * min(1, bank[k] / need)), 12), border_radius=6)
            _text(surface, f"+{prize}", 18, GOLD, (715, y + 56))
    else:
        _panel(surface, "دليل الوحوش")
        for i, (kind, text) in enumerate(BOOK):
            y = 66 + i * 60
            img = _boss_frames(1)[1][0] if kind == "boss" else SPIDER[0] if kind == "spider" else create_enemy_surface(kind)
            k = min(1.0, 54 / img.get_height())
            img = _scale(img, (int(img.get_width() * k), int(img.get_height() * k)))
            pygame.draw.rect(surface, (30, 38, 64), (90, y, 780, 56), border_radius=10)
            surface.blit(img, img.get_rect(center=(830, y + 28)))
            _text(surface, text, 20, WHITE, (450, y + 28))

_click24 = _click
def _click(pos):
    if G["pick"]:
        return _click24(pos)
    if G.get("gift"):
        G["gift"] = ()
        return True
    if G.get("page"):
        if BTN_CLOSE.collidepoint(pos):
            G["page"] = None
        return True
    if not _S["open"]:
        for rect, page in ((BTN_QUEST, "quest"), (BTN_BOOK, "book")):
            if rect.collidepoint(pos):
                G["page"] = page
                return True
    return _click24(pos)

_touch24 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch24(surface, rect, label, font, *a, **k)
    if not (_S["menu"] and rect == BTN_SHOP_OPEN and not _S["open"] and not G["pick"]):
        return
    check_daily()
    _button(surface, BTN_QUEST, "المهام", load_font(20, True), fill=(40, 90, 60), border=GOLD)
    _button(surface, BTN_BOOK, "دليل الوحوش", load_font(20, True), fill=(90, 60, 30), border=GOLD)
    if G.get("page"):
        _draw_page(surface)
    elif G.get("gift"):
        day, prize = G["gift"]
        box = pygame.Rect(280, 130, 400, 170)
        pygame.draw.rect(surface, (30, 24, 56), box, border_radius=18)
        pygame.draw.rect(surface, GOLD, box, 4, border_radius=18)
        _text(surface, "المكافأة اليومية", 28, GOLD, (480, 165))
        _text(surface, f"اليوم {day} من 7", 20, WHITE, (480, 208))
        _text(surface, f"+{prize} نقطة", 26, CYAN, (480, 245))
        _text(surface, "اضغط للاستلام", 16, WHITE, (480, 280))

_present24 = present
def present():
    if G.get("toast"):
        G["toast"][0] -= 1
        img = load_font(20, True).render(G["toast"][1], True, WHITE)
        box = img.get_rect(center=(480, 82))
        pygame.draw.rect(canvas, (30, 70, 50), box.inflate(30, 12), border_radius=10)
        canvas.blit(img, box)
        if G["toast"][0] <= 0:
            G["toast"] = None
    _present24()

# ---------- 25) كهف عشوائي + غولم جليدي أدق + حوارات مختلفة لكل جزء ----------
CAVE_TYPES = ["goblin", "bat", "ghost", "spider"]

def cave_size(wave, level):
    """عدد وحوش الموجة: يزيد كلما تقدمت، والموجة الأخيرة نصف زعيم واحد"""
    return 1 if wave > cave_waves(level) else min(8, wave + (level - 1) // 5)

def cave_monster(number, level, ground_y, wave):
    mini = wave > cave_waves(level)
    if mini:
        etype = random.choice([t for t in CAVE_TYPES if t != G.get("last_mini")])
        G["last_mini"] = etype
    else:
        etype = random.choice(CAVE_TYPES)
    x = random.randint(600, 820) if mini else random.randint(330, 900)
    e = Enemy(x, random.randint(60, 230), etype, level_num=level, bounds=(10, 950))
    hard = (level - 1) / 29
    e.chase = (1.0 + wave * 0.12) * (0.75 + hard * 0.6) * random.uniform(0.8, 1.2)
    e.hp = 1 + int(hard * 3) + (wave >= 4)
    if mini:
        e.big = {"goblin": (135, 120), "bat": (175, 108), "spider": (132, 104), "ghost": (124, 128)}[etype]
        e.rect = pygame.Rect((0, 0), e.big)
        e.rect.topleft = (x, ground_y - e.big[1])
        e.hp, e.rage = 12 + level // 2, 0
        e.chase = 0.9 + level * 0.03
        e.base_chase = e.chase
    elif etype == "goblin":
        e.rect.bottom = ground_y
    e.max_hp = e.hp
    e.px, e.py, e.phase = float(e.rect.x), float(e.rect.y), random.random() * 6
    e.delay = int(75 - hard * 40) + number * 12   # يهجمون بالتتابع
    return e

# --- الغولم الجليدي بدقة أعلى ---
def _golem(level, t, pose):
    s, P, L, E, C = _pix(100, 90)
    base = _mix((110, 185, 235), [(90, 220, 215), (150, 160, 250), (200, 230, 255)][level % 3], 0.45)
    dark, deep, lite = _mix(base, INK, 0.35), _mix(base, INK, 0.6), _mix(base, WHITE, 0.55)
    w = math.sin(t * math.tau / 8)
    walk = w if pose in ("walk", "charge") else 0
    lean, b = (7 if pose == "charge" else 0), int(abs(w) * 2)

    def crystal(points, color, edge=deep):
        P(color, points)
        pygame.draw.polygon(s, edge, points, 1)
        L(WHITE, points[0], points[1])

    def fist(x, y, color):
        crystal([(x - 10, y - 6), (x - 2, y - 11), (x + 9, y - 6), (x + 11, y + 5), (x + 1, y + 11), (x - 9, y + 7)], color)
        for k in (-4, 2, 8):
            crystal([(x + k - 3, y + 7), (x + k + 1, y + 16), (x + k + 3, y + 7)], lite)

    for x, h, lean_x in ((24, 24, -10), (36, 30, -5), (64, 20, 7)):   # بلورات الظهر
        crystal([(x + lean, 28 - b), (x + lean_x + lean, 28 - h - b + int(w)), (x + 11 + lean, 27 - b)], lite)
    L(deep, (27 + lean, 36 - b), (15 - walk * 7, 55 - b), 11)
    fist(15 - walk * 7, 60 - b, dark)
    for side, x, color in ((-walk, 36, dark), (walk, 58, base)):   # أرجل
        fx, fy = x + side * 9, 82 - max(0, side) * 6
        crystal([(x - 7, 60), (x + 7, 60), (fx + 9, fy), (fx - 8, fy)], color)
        crystal([(fx - 10, fy - 2), (fx + 11, fy - 2), (fx + 14, fy + 6), (fx - 11, fy + 6)], color)
    body = [(24 + lean, 32 - b), (44 + lean, 24 - b), (68 + lean, 29 - b), (76 + lean, 44 - b), (66 + lean, 66 - b), (36 + lean, 66 - b), (22 + lean, 49 - b)]
    crystal(body, base)
    P(dark, [(24 + lean, 32 - b), (22 + lean, 49 - b), (36 + lean, 66 - b), (40 + lean, 44 - b)])
    P(lite, [(44 + lean, 24 - b), (68 + lean, 29 - b), (58 + lean, 38 - b), (42 + lean, 36 - b)])
    for a, c in (((40, 36), (48, 46)), ((68, 34), (62, 44)), ((36, 58), (46, 52)), ((66, 60), (60, 52))):
        L(deep, (a[0] + lean, a[1] - b), (c[0] + lean, c[1] - b))
    glow = 6 + int(w * 2)
    for r, color in ((glow + 3, dark), (glow, (90, 235, 255)), (glow - 3, WHITE)):   # قلب متوهج
        P(color, [(54 + lean, 49 - b - r), (54 + lean + r, 49 - b), (54 + lean, 49 - b + r), (54 + lean - r, 49 - b)])
    hx, hy = 52 + lean, 9 - b + (6 if pose == "charge" else 0)
    crystal([(hx, hy + 6), (hx + 12, hy), (hx + 28, hy + 4), (hx + 31, hy + 19), (hx + 18, hy + 26), (hx + 3, hy + 20)], base)
    for dx, tip in ((2, -9), (13, -12), (23, -7)):
        crystal([(hx + dx, hy + 4), (hx + dx + 3, hy + tip), (hx + dx + 8, hy + 3)], lite)
    P(deep, [(hx + 8, hy + 8), (hx + 31, hy + 10), (hx + 29, hy + 13), (hx + 10, hy + 13)])
    for ex in (14, 24):
        s.fill((150, 250, 255), (hx + ex, hy + 11, 5, 3))
        s.fill(WHITE, (hx + ex + 2, hy + 11, 2, 2))
    mouth = 6 if pose in ("attack", "jump") else 3
    P(INK, [(hx + 13, hy + 18), (hx + 29, hy + 17), (hx + 26, hy + 18 + mouth), (hx + 16, hy + 19 + mouth)])
    for tx in (15, 20, 25):
        P(WHITE, [(hx + tx, hy + 18), (hx + tx + 3, hy + 18), (hx + tx + 1, hy + 22)])
    hand = {"walk": (80 + walk * 5, 54 - b), "windup": (70, 14), "jump": (78, 18), "attack": (82, 70), "charge": (87, 48)}[pose]
    L(base, (66 + lean, 36 - b), hand, 13)
    L(lite, (66 + lean, 33 - b), (hand[0], hand[1] - 4), 3)
    fist(hand[0], hand[1], base)
    if level % 5 == 0:
        P(GOLD, [(hx + 4, hy + 3), (hx + 3, hy - 9), (hx + 10, hy - 2), (hx + 15, hy - 11), (hx + 20, hy - 2), (hx + 27, hy - 8), (hx + 26, hy + 4)])
    if pose == "attack":
        for dx in (-18, -6, 8):
            crystal([(84 + dx, 88), (87 + dx, 72), (91 + dx, 88)], lite)
    return pygame.transform.smoothscale(_outline(s, INK), (112, 101)).convert_alpha()

_family25 = _family_pose
def _family_pose(level, t, pose, m):
    return _golem(level, t, pose) if m == 2 else _family25(level, t, pose, m)
_boss_cache.clear()

# --- حوارات الزعماء في اللافا والجليد: (بداية | ردود) ---
TALK = {
 1: ("دخلت أرض النار|الحمم تعرف اسمك الآن|حرارتي تذيب الحديد|سمعت خطواتك على الصخر|جبلي لا يرحب بالضيوف|رائحة الدخان تخيفك أليس كذلك|كل من عبر الجسر احترق|لسعتي من جمر|تحت قدميك بحر يغلي|أنت أعند من الصخر",
     "ولن تخرج منها|وسأصنع من رمادك أثرا|فاهرب ما دمت تستطيع",
     "جئت ولن أعود وحدي|النار لا توقف من له عهد|سأعبر ولو فوق الجمر|احفظ كلامك لما بعد المعركة|لست ضيفا جئت آخذ حقي|الدخان يزول والحق يبقى|إذن سأكون أول من ينجو|جربت ألما أشد من لسعتك|والسماء فوق رأسي|والصخر يصمد أمام النار"),
 2: ("تجرأت على ثلجي|أنفاسك تتجمد أمامي|هذا الجبل صامت منذ دهر|قلبي من جليد لا يلين|العاصفة خادمتي|كل أثر تتركه يمحوه الثلج|نام هنا كثيرون ولم يستيقظوا|بردي يكسر السيوف|القمة ليست للبشر|دفؤك الصغير يزعجني",
     "وستصير تمثالا يزين قصري|ولن يذكرك أحد|فارجع قبل أن يهبط الليل",
     "الدفء الذي معي أقوى|أنفاسي تقول إني حي|سأوقظ هذا الجبل|حتى الجليد يذوب مع الصبر|العاصفة تمر وأنا أبقى|أثري محفوظ في قلوب أهلي|أنا لم آت لأنام|عزمي لا ينكسر|سأصل إليها خطوة خطوة|إذن انتظر حتى ترى ناره"),
}
_story25 = story_lines
def story_lines(level, kind):
    m = G["mode"]
    if kind != "boss" or m not in TALK:
        return _story25(level, kind)
    G["scene"] = kind
    openers, tails, replies = (part.split("|") for part in TALK[m])
    i, j = (level - 1) % 10, (level - 1) // 10
    return [("B", f"{openers[i]} {tails[j]}", "..."), ("K", replies[(i + j * 3) % 10], "...")]

# ---------- 26) سيف + مراحل أطول + أنهار لافا + موسيقى وخط وجوائز ----------
DEFAULT_UPGRADES.update({"picked": 0})
WORLD_WIDTH = 6000
BOSS_ARENA_START = WORLD_WIDTH - BASE_WIDTH
CHECK_X = 2750

# --- السيف: ضربة قريبة قوية بدون ذخيرة، وترد كرات الزعيم ---
BTN_SWORD = pygame.Rect(BASE_WIDTH - 114, BASE_HEIGHT - 176, 88, 72)

class Slash(pygame.sprite.Sprite):
    def __init__(self, player):
        super().__init__()
        self.owner, self.t, self.done = player, 0, set()
        self.damage = 2 * player.bullet_damage
        self.rect = pygame.Rect(0, 0, 62, 58)
        self.image = pygame.Surface((78, 66), pygame.SRCALPHA)
        self.update()

    def update(self):
        self.t += 1
        p, d = self.owner, self.owner.direction
        self.rect.midleft = (p.rect.centerx, p.rect.centery - 4)
        if d < 0:
            self.rect.midright = (p.rect.centerx, p.rect.centery - 4)
        s = pygame.Surface((78, 66), pygame.SRCALPHA)
        end = 1.3 - self.t * 0.3
        pygame.draw.arc(s, (170, 220, 255), (-4, 2, 76, 62), end, end + 1.5, 9)
        pygame.draw.arc(s, WHITE, (0, 6, 68, 54), end, end + 1.3, 4)
        self.image = s if d > 0 else pygame.transform.flip(s, True, False)
        for shot in list(G.get("shots") or []):
            if self.rect.colliderect(shot.rect):
                shot.kill()
                add_fx(shot.rect.center, "صد!" if AR_FONT else "BLOCK", CYAN)
        if self.t > 7:
            self.kill()

    def targets(self, enemies):
        hits = [e for e in pygame.sprite.spritecollide(self, enemies, False) if e not in self.done]
        self.done.update(hits)
        return hits

_swing = {"next": 0}
def swing_sword(player, bullets):
    now = pygame.time.get_ticks()
    if now >= _swing["next"]:
        _swing["next"] = now + 380
        player.trigger_attack_anim()
        bullets.add(Slash(player))
        SFX.play("dash")

_shots26 = Enemy.update
def _remember_shots(self, player, ground_y, spikes, projectiles, **k):
    G["shots"] = projectiles
    _shots26(self, player, ground_y, spikes, projectiles, **k)
Enemy.update = _remember_shots

_touch26 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    bank = _S["bank"]
    if G["pick"] and bank is not None and bank.get("picked"):
        G["pick"] = False   # الاختيار مرة واحدة فقط
    _touch26(surface, rect, label, font, *a, **k)
    if rect == BTN_SHOOT:
        layer = pygame.Surface(BTN_SWORD.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (90, 40, 110), layer.get_rect(), border_radius=12)
        pygame.draw.rect(layer, GOLD, layer.get_rect(), 3, border_radius=12)
        icon = pygame.transform.rotate(_scale(_weapon_image(weapon_id()), (80, 36)), 40)
        layer.blit(icon, icon.get_rect(center=(44, 36)))
        layer.set_alpha(150)
        surface.blit(layer, BTN_SWORD)
    if _S["menu"] and rect == BTN_SHOP_OPEN and G.get("gift") and not G["pick"] and not G.get("page"):
        draw_gifts(surface)

_click26 = _click
def _click(pos):
    was = G["pick"]
    used = _click26(pos)
    if was and not G["pick"]:
        _S["bank"]["picked"] = 1
        save_data(_S["bank"])
    return used

# --- قائمة الجوائز اليومية كاملة ---
def draw_gifts(surface):
    today = G["gift"][0]
    veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    veil.fill((8, 8, 20, 235))
    surface.blit(veil, (0, 0))
    _text(surface, "الجوائز اليومية", 34, GOLD, (480, 50))
    for day in range(1, 8):
        i = day - 1
        card = pygame.Rect(150 + (i % 4) * 170, 95 + (i // 4) * 130, 150, 115)
        if day == 7:
            card.width = 150
        pygame.draw.rect(surface, (90, 66, 20) if day == today else (30, 70, 50) if day < today else (34, 38, 64), card, border_radius=14)
        pygame.draw.rect(surface, GOLD if day == today else (100, 110, 150), card, 4 if day == today else 2, border_radius=14)
        _text(surface, f"اليوم {day}", 18, WHITE, (card.centerx, card.y + 22))
        for k in range(min(4, 1 + day // 2)):
            surface.blit(COIN_SPRITE, (card.centerx - 9 + (k - min(3, day // 2) / 2) * 16, card.y + 46))
        _text(surface, f"+{200 + 100 * day}", 22, CYAN, (card.centerx, card.y + 86))
        if day < today:
            pygame.draw.lines(surface, (120, 255, 140), False, [(card.right - 30, card.y + 18), (card.right - 22, card.y + 27), (card.right - 8, card.y + 9)], 4)
    _text(surface, "اضغط للاستلام", 20, WHITE, (480, 390))

# --- خط أوضح: ظل خلف الكتابة ---
_render26 = ArFont.render
@functools.lru_cache(maxsize=300)
def _shadow_text(font, text, aa, color):
    front, back = _render26(font, text, aa, color), _render26(font, text, aa, (10, 8, 20))
    out = pygame.Surface((front.get_width() + 2, front.get_height() + 2), pygame.SRCALPHA)
    for d in ((2, 2), (0, 2), (2, 0)):
        out.blit(back, d)
    out.blit(front, (0, 0))
    return out

def _nice_render(self, text, aa, color, *bg):
    return _render26(self, text, aa, color, *bg) if bg else _shadow_text(self, text, aa, tuple(color))
ArFont.render = _nice_render

# --- موسيقى أغنى: لحن طويل + باس + إيقاع ---
_SINE = [math.sin(i * math.tau / 1024) for i in range(1024)]
def _music26(self, style, level_num):
    rate, beat = 22050, 0.24
    n = int(rate * beat)
    if style == "forest":
        chords = [(262, 330, 392), (220, 262, 330), (175, 220, 262), (196, 247, 294)]
        tune = [659, 0, 784, 880, 784, 0, 659, 523, 440, 523, 659, 0, 587, 523, 440, 0,
                523, 0, 440, 523, 698, 659, 523, 0, 587, 659, 784, 0, 988, 880, 784, 0]
    else:
        chords = [(220, 262, 330), (175, 220, 262), (147, 175, 220), (165, 208, 247)]
        tune = [440, 523, 659, 0, 659, 587, 523, 494, 523, 0, 440, 349, 440, 0, 523, 0,
                587, 0, 698, 659, 587, 523, 440, 0, 494, 0, 659, 0, 831, 659, 494, 0]
    out, rng = [0] * (n * len(tune)), random.Random(level_num % 3)
    def add(start, freq, length, vol, decay):
        step, phase = freq * 1024 / rate, 0.0
        for i in range(length):
            env = min(1.0, i / 180) * (1 - i / length) ** decay
            j = start + i
            out[j] += int(_SINE[int(phase) & 1023] * env * vol)
            phase += step
    for k, note in enumerate(tune):
        chord = chords[k // 8]
        if note:
            add(k * n, note, n, 6500, 1.2)
        add(k * n, chord[(0, 1, 2, 1)[k % 4]], n, 3200, 1.0)
        if k % 4 == 0:
            add(k * n, chord[0] / 2, min(n * 4, len(out) - k * n), 5000, 0.7)
            add(k * n, 62, 1600, 7000, 2.0)
        elif k % 4 == 2:
            for i in range(700):
                out[k * n + i] += int(rng.uniform(-1, 1) * 2200 * (1 - i / 700) ** 2)
    return _wav_sound([max(-32000, min(32000, v)) for v in out])
AmbientMusic._build_loop = _music26
MUSIC.cache.clear()
MUSIC.current_key = None

# --- لافا واقعية ---
_glow = pygame.Surface((BASE_WIDTH, 60), pygame.SRCALPHA)
for _y in range(60):
    _glow.fill((255, 110, 20, int(90 * (_y / 60) ** 2)), (0, _y, BASE_WIDTH, 1))

def _lava_pool(self, surface, cam_x):
    left, right = max(0, self.rect.x - cam_x), min(BASE_WIDTH, self.rect.right - cam_x)
    if right <= left:
        return
    top, t = self.ground_y - 6, pygame.time.get_ticks() * 0.0025
    surface.blit(_glow, (left, top - 56), (0, 0, right - left, 60))
    def wave(x, depth, amp):
        wx = x + cam_x
        return top + depth + math.sin(wx * 0.035 + t * 2) * amp + math.sin(wx * 0.093 - t * 3) * amp * 0.5
    for depth, amp, color in ((0, 4, (255, 190, 40)), (5, 4, (240, 100, 15)), (20, 5, (190, 45, 8)), (40, 4, (120, 18, 6))):
        pts = [(x, wave(x, depth, amp)) for x in range(int(left), int(right) + 1, 16)] + [(right, wave(right, depth, amp))]
        pygame.draw.polygon(surface, color, pts + [(right, BASE_HEIGHT), (left, BASE_HEIGHT)])
    for k in range(self.rect.width // 90):
        x = self.rect.x + (k * 90 + int(t * 14)) % self.rect.width - cam_x
        if left < x < right - 34:   # قشرة صخرية تطفو
            y = wave(x, 12 + k % 3 * 7, 3)
            pygame.draw.polygon(surface, (70, 26, 20), [(x, y), (x + 10, y - 5), (x + 28, y - 2), (x + 34, y + 5), (x + 8, y + 7)])
    for k in range(self.rect.width // 130):
        x = self.rect.x + (k * 131 + 40) % self.rect.width - cam_x
        if left < x < right:
            life = (t * 0.9 + k * 0.37) % 1.0
            pygame.draw.circle(surface, (255, 215, 80), (int(x), int(top + 14 - life * 6)), int(3 + life * 7), 2)
            pygame.draw.circle(surface, ORANGE, (int(x + math.sin(t * 4 + k) * 8), int(top - life * 70)), max(1, int(3 * (1 - life))))
LavaPool.draw = _lava_pool

# --- أنهار لافا طويلة: من صخرة لصخرة ---
class Stone(Platform):
    def __init__(self, x, y, w):
        pygame.sprite.Sprite.__init__(self)
        self.rect = pygame.Rect(x, y, w, 22)
        self.image = pygame.Surface((w, 30), pygame.SRCALPHA)
        rock = [(0, 4), (8, 0), (w - 10, 1), (w, 6), (w - 14, 22), (w // 2, 29), (14, 21)]
        pygame.draw.polygon(self.image, (92, 68, 70), rock)
        pygame.draw.rect(self.image, (160, 126, 118), (6, 1, w - 14, 5), border_radius=2)
        pygame.draw.line(self.image, (255, 120, 30), (w // 4, 19), (w * 3 // 4, 22), 3)
        pygame.draw.polygon(self.image, INK, rock, 2)

LAVA_RIVERS = [(900, 2500), (3150, 4850)]
_build26 = build_level
def build_level(level_num):
    out = _build26(level_num)
    if G["mode"] != 1:
        return out
    elevated, enemies, coins, gy = out[1], out[2], out[3], out[7]
    TRAPS[:] = [t for t in TRAPS if not isinstance(t, (LavaPool, LavaFall))]
    for m in [p for p in elevated if isinstance(p, Mover)]:
        m.kill()
    for a, b in LAVA_RIVERS:
        for group in (elevated, enemies, coins):
            for item in list(group):
                if item.rect.right > a - 40 and item.rect.left < b + 40 and getattr(item, "etype", "") not in ("boss", "spider"):
                    item.kill()
        TRAPS[:] = [t for t in TRAPS if t.rect.right < a - 80 or t.rect.left > b + 80]
        TRAPS.append(LavaPool(a, gy, b - a))
        x, i = a + 70, 0
        while x < b - 120:
            y = gy - (60, 96, 76, 104, 68)[i % 5]
            if i % 3 == 2 and x + 280 < b:   # صخرة متحركة
                elevated.add(Mover(x, x + 180, y, i))
                x += 290 + 120
            else:
                w = max(84, 130 - level_num)
                elevated.add(Stone(x, y, w))
                coins.add(Coin(x + w // 2, y - 26, value=15))
                x += w + 135
            if i % 4 == 3 and level_num >= 3:
                enemies.add(Enemy(x - 60, gy - 210, "bat", level_num=level_num, bounds=(x - 180, x + 80)))
            i += 1
    for c in coins:
        if isinstance(c, Burrow):
            c.rect.midbottom = (2950, gy + 2)
    return out

_safe26 = Player.update
def _lava_respawn(self, platforms, *a, **k):
    _safe26(self, platforms, *a, **k)
    if G.get("cave"):
        return
    pools = [t for t in TRAPS if isinstance(t, LavaPool)]
    over = any(t.rect.left < self.rect.centerx < t.rect.right for t in pools)
    if over and self.rect.bottom >= BASE_HEIGHT - 58:   # سقط: يرجع لآخر صخرة
        self.rect.midbottom = getattr(self, "safe", (80, BASE_HEIGHT - 54))
        self.vel_y, self.knock = 0, 0
    elif self.on_ground and (not over or any(isinstance(p, Stone) and p.rect.top == self.rect.bottom
                                             and p.rect.left <= self.rect.centerx <= p.rect.right for p in platforms)):
        self.safe = self.rect.midbottom
Player.update = _lava_respawn

# ---------- 27) كهف أقوى مع حركة دخول + سيف ولافا أواقع + موجات + طول ----------
WORLD_WIDTH = 7200
BOSS_ARENA_START = WORLD_WIDTH - BASE_WIDTH
CHECK_X = 3200
LAVA_RIVERS = [(900, 3000), (3600, 6000)]

def boss_waves(level):
    """الأميرة: موجتين بعد المرحلة 5، اللافا: موجتين، الجليد: ثلاث"""
    if G["mode"] == 2:
        return 3
    return 2 if G["mode"] == 1 or level > 5 else 1

_build27 = build_level
def build_level(level_num):
    out = _build27(level_num)
    G["anim"] = 0
    if G["mode"] == 1:
        for c in out[3]:
            if isinstance(c, Burrow):
                c.rect.midbottom = (3420, out[7] + 2)
    return out

# --- الكهف: يتحركون فوراً، ونصف الزعيم أصعب وأسرع ---
_cave27 = cave_monster
def cave_monster(number, level, ground_y, wave):
    e = _cave27(number, level, ground_y, wave)
    e.delay = 0
    px = _S["player"].rect.centerx
    if abs(e.rect.centerx - px) < 260:   # لا يظهر فوق البطل
        e.rect.x = (px + 330 + number * 40) % (BASE_WIDTH - e.rect.width)
        e.px = float(e.rect.x)
    if wave > cave_waves(level):
        e.hp = e.max_hp = int(e.hp * 1.7)
        e.chase = e.base_chase = e.base_chase * 1.7
    return e

# --- حركة الدخول للكهف ---
_open27 = Burrow.open
def _open_anim(self, enemies, level):
    _open27(self, enemies, level)
    G["anim"] = 90
    SFX.play("portal")
Burrow.open = _open_anim

_freeze27 = Enemy.update
def _wait_anim(self, *a, **k):
    if not G.get("anim"):
        _freeze27(self, *a, **k)
Enemy.update = _wait_anim

def draw_cave_anim(surface, t):
    k = (90 - t) / 90
    surface.fill((22, 14, 18))
    for i in range(16):   # جدران النفق تمر للأعلى
        y = (i * 70 - (90 - t) * 16) % 560 - 60
        for x, w in ((0, 250 + i * 37 % 90), (BASE_WIDTH, -(250 + i * 53 % 90))):
            pygame.draw.polygon(surface, (58 + i % 3 * 10, 40, 40), [(x, y), (x + w, y + 30), (x + w * 0.7, y + 66), (x, y + 84)])
    for i in range(30):
        x, y = 300 + i * 97 % 360, (i * 131 - (90 - t) * 26) % BASE_HEIGHT
        pygame.draw.line(surface, (150, 130, 130), (x, y), (x, y + 26), 2)
    hero = pygame.transform.rotate(_scale(KNIGHT_FRAMES["jump_r"], (108, 90)), math.sin(k * 14) * 18)
    y = -70 + min(1.0, k * 1.5) * 330
    surface.blit(hero, hero.get_rect(center=(480, int(y))))
    if k > 0.67:   # ارتطام وغبار
        r = int((k - 0.67) * 500)
        for i in range(14):
            a = math.pi + i * math.pi / 13
            pygame.draw.circle(surface, (150, 120, 100), (int(480 + math.cos(a) * r), int(310 + math.sin(a) * r * 0.45)), max(2, 16 - r // 12))
    _text(surface, "تنزل إلى الكهف...", 30, GOLD, (480, 395))

_present27 = present
def present():
    if G.get("anim"):
        G["anim"] -= 1
        draw_cave_anim(canvas, G["anim"])
        if G["anim"] == 28:
            G["shake"] = 14
    _present27()

_hold27 = Player.update
def _hold_anim(self, platforms, *a, **k):
    if G.get("anim"):
        self.vel_x = self.dash_timer = 0
        self.invulnerable_frames = max(self.invulnerable_frames, 40)
    _hold27(self, platforms, *a, **k)
Player.update = _hold_anim

# --- السيف: سلاح يدور مع أثر وشرر ودفع ---
_slash_init, _slash_update, _slash_targets = Slash.__init__, Slash.update, Slash.targets
def _new_slash(self, player):
    _slash_init(self, player)
    G["slash"] = self
    player.attack_anim_frames = 0
Slash.__init__ = _new_slash

def _slash_step(self):
    _slash_update(self)
    self.image = pygame.Surface((1, 1), pygame.SRCALPHA)   # الرسم الحقيقي في draw_sword
Slash.update = _slash_step

def _slash_hit(self, enemies):
    hits = _slash_targets(self, enemies)
    d = self.owner.direction
    for e in hits:
        add_fx(e.rect.center, "ضربة!" if AR_FONT else "SLASH", WHITE)
        G["shake"], G["impact"] = 6, [e.rect.centerx, e.rect.centery, 9]
        if e.etype != "boss":
            e.rect.x += 34 * d
            if hasattr(e, "px"):
                e.px += 34 * d
    return hits
Slash.targets = _slash_hit

def draw_sword(surface, cam_x):
    s = G.get("slash")
    if s is not None and s.alive():
        p, d = s.owner, s.owner.direction
        hx, hy = p.rect.centerx - cam_x + d * 14, p.rect.centery - 6
        def at(angle, r):
            return (hx + d * math.cos(angle) * r, hy + math.sin(angle) * r)
        k = min(1.0, s.t / 6)
        now = -2.1 + 3.0 * (1 - (1 - k) ** 2)   # من فوق الرأس إلى الأسفل
        trail = max(-2.1, now - 1.5)
        steps = [trail + (now - trail) * i / 8 for i in range(9)]
        for inner, color in ((30, (110, 170, 255)), (46, (190, 225, 255)), (57, WHITE)):
            pygame.draw.polygon(surface, color, [at(a, 66) for a in steps] + [at(a, 66 - (66 - inner) * i / 8) for i, a in reversed(list(enumerate(steps)))])
        side = now + math.pi / 2
        def blade(r, off):
            x, y = at(now, r)
            return (x + d * math.cos(side) * off, y + math.sin(side) * off)
        shape = [blade(12, -5), blade(56, -4), blade(70, 0), blade(56, 4), blade(12, 5)]
        pygame.draw.polygon(surface, (214, 224, 240), shape)
        pygame.draw.polygon(surface, INK, shape, 2)
        pygame.draw.line(surface, WHITE, blade(14, -1), blade(62, -1), 2)
        pygame.draw.line(surface, GOLD, blade(11, -11), blade(11, 11), 5)
        pygame.draw.line(surface, (120, 76, 40), at(now, 0), at(now, 10), 6)
    hit = G.get("impact")
    if hit and hit[2] > 0:
        x, y, t = hit[0] - cam_x, hit[1], hit[2]
        hit[2] -= 1
        for i in range(8):
            a, r = i * math.tau / 8 + 0.3, (10 - t) * 6
            pygame.draw.line(surface, GOLD if i % 2 else WHITE, (x + math.cos(a) * r, y + math.sin(a) * r),
                             (x + math.cos(a) * (r + t * 2), y + math.sin(a) * (r + t * 2)), 3)

_fx27 = draw_fx
def draw_fx(surface, cam_x):
    _fx27(surface, cam_x)
    draw_sword(surface, cam_x)

# --- لافا أواقع: نسيج متدفق + قشرة + فقاعات ---
def _molten(w, h, seed):
    rng = random.Random(seed)
    small = pygame.Surface((w // 16, h // 8))
    for x in range(w // 16):
        for y in range(h // 8):
            small.set_at((x, y), rng.choice(((120, 16, 4), (190, 40, 6), (235, 90, 10), (255, 150, 20), (255, 205, 60))))
    small.blit(small, (small.get_width() - 1, 0), (0, 0, 1, small.get_height()))   # حافة متصلة
    tile = pygame.transform.smoothscale(small, (w, h))
    for _ in range(14):   # قشرة سوداء متشققة
        x, y = rng.randrange(10, w - 40), rng.randrange(14, h - 10)
        pts = [(x, y), (x + 11, y - 6), (x + 29, y - 2), (x + 33, y + 6), (x + 14, y + 9)]
        pygame.draw.polygon(tile, (54, 14, 10), pts)
        pygame.draw.polygon(tile, (255, 120, 20), pts, 2)
    return tile.convert()
_flow = _molten(320, 80, 5)

def _lava_pool2(self, surface, cam_x):
    left, right = int(max(0, self.rect.x - cam_x)), int(min(BASE_WIDTH, self.rect.right - cam_x))
    if right <= left:
        return
    top, ticks = self.ground_y - 6, pygame.time.get_ticks()
    t = ticks * 0.0025
    surface.blit(_glow, (left, top - 56), (0, 0, right - left, 60))
    old = surface.get_clip()
    surface.set_clip(pygame.Rect(left, top - 10, right - left, BASE_HEIGHT - top + 10))
    x = left - (cam_x + ticks // 40) % 320
    while x < right:
        surface.blit(_flow, (x, top + 4))
        x += 320
    def wave(x):
        wx = x + cam_x
        return top + 3 + math.sin(wx * 0.035 + t * 2) * 4 + math.sin(wx * 0.093 - t * 3) * 2
    line = [(x, wave(x)) for x in range(left, right + 12, 12)]
    pygame.draw.polygon(surface, (240, 100, 14), line + [(right + 12, top + 12), (left, top + 12)])
    pygame.draw.lines(surface, (255, 200, 50), False, line, 5)
    pygame.draw.lines(surface, (255, 248, 170), False, [(x, y - 2) for x, y in line], 2)
    surface.set_clip(old)
    for k in range(self.rect.width // 110):
        x = self.rect.x + (k * 113 + 40) % self.rect.width - cam_x
        if left < x < right:
            life = (t * 0.8 + k * 0.37) % 1.0
            if life < 0.75:   # فقاعة تكبر
                r = int(3 + life * 12)
                pygame.draw.circle(surface, (255, 150, 20), (int(x), int(top + 8)), r)
                pygame.draw.circle(surface, (255, 235, 130), (int(x - r // 3), int(top + 8 - r // 3)), max(1, r // 3))
            else:             # تنفجر
                for i in range(-2, 3):
                    age = (life - 0.75) * 4
                    pygame.draw.circle(surface, GOLD, (int(x + i * 14 * age), int(top - 34 * age + 30 * age * age)), 3)
            rise = (t * 0.45 + k * 0.61) % 1.0
            surface.fill(ORANGE, (int(x + 30 + math.sin(t * 3 + k) * 12), int(top - rise * 110), 3, 3))
LavaPool.draw = _lava_pool2

_fall_draw27 = LavaFall.draw
def _fall_realistic(self, surface, cam_x):
    _fall_draw27(self, surface, cam_x)
    if self.is_active:
        x, gy, t = int(self.rect.x - cam_x), self.ground_y, pygame.time.get_ticks()
        old = surface.get_clip()
        surface.set_clip(pygame.Rect(x + 6, 60, 42, gy - 60))
        for y in range(60 - 80 + (t // 4) % 80, gy, 80):
            surface.blit(_flow, (x + 6, y), (60, 0, 42, 80))
        surface.set_clip(old)
        for i in range(9):   # رذاذ عند الأرض
            age = (t * 0.003 + i * 0.31) % 1.0
            side = i - 4
            pygame.draw.circle(surface, (255, 190, 40), (int(x + 27 + side * 16 * age), int(gy - 50 * age + 52 * age * age)), 4)
LavaFall.draw = _fall_realistic

# ---------- 28) زعماء متدرجين أسهل + حوار وشكل لكل موجة + لافا ثابتة ----------
def boss_power(level):
    """قوة متصلة بين العوالم: آخر زعيم بعالم = أول زعيم بالعالم اللي بعده"""
    return G["mode"] * 29 + level

_boss28_init = Enemy.__init__
def _balanced(self, *a, **k):
    _boss28_init(self, *a, **k)
    if self.etype == "boss":
        power = boss_power(self.level_num)
        self.hp = self.max_hp = int(10 + power * 0.45)   # صحة كل موجة
        self.speed = 1.5 + power * 0.012
Enemy.__init__ = _balanced

_boss28_update = Enemy.update
def _calm_boss(self, player, *a, **k):
    if self.etype != "boss":
        return _boss28_update(self, player, *a, **k)
    timer, skill = self.action_timer, getattr(self, "skill", 100)
    _boss28_update(self, player, *a, **k)
    faster = 0.88 ** (self.wave - 1)
    if self.action_timer > timer:
        self.action_timer = int(self.action_timer * 1.45 * faster)
    if getattr(self, "skill", 100) > skill:
        self.skill = int(max(130, 260 - boss_power(self.level_num) * 1.4) * faster)
    G["boss"] = self
    if self.wave > 1 and k.get("arena_locked"):
        self.image = _rage_look(self.image, self.wave)
        self.base = self.drawn = self.image
Enemy.update = _calm_boss

_rage = {}
def _rage_look(img, wave):
    """موجة 2 لون غاضب، موجة 3 لون ظلامي"""
    key = (id(img), wave)
    if key not in _rage:
        tinted = img.copy()
        tinted.fill((255, 160, 140, 255) if wave == 2 else (190, 120, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
        tinted.fill((45, 0, 0, 0) if wave == 2 else (30, 0, 55, 0), special_flags=pygame.BLEND_RGBA_ADD)
        _rage[key] = (img, _outline(tinted, ORANGE if wave == 2 else (210, 90, 255)))
    return _rage[key][1]

_fx28 = draw_fx
def draw_fx(surface, cam_x):
    b = G.get("boss")
    if b is not None and b.alive() and b.wave > 1 and not G.get("cave"):   # هالة حول الزعيم
        t = pygame.time.get_ticks() * 0.001
        for i in range(14):
            life = (t * 1.3 + i * 0.173) % 1.0
            x = b.rect.x - cam_x + (i * 37) % max(1, b.rect.width)
            pygame.draw.circle(surface, ORANGE if b.wave == 2 else (200, 90, 255), (int(x), int(b.rect.bottom - life * (b.rect.height + 30))), max(1, int(5 * (1 - life))))
    _fx28(surface, cam_x)

# --- حوار قصير قبل كل موجة ---
WAVES_SAY = {
    2: [("لم ينته الأمر! هذه قوتي الثانية", "جيد فأنا لم أتعب بعد"), ("أيقظت غضبي", "الغضب لا يغلب الشجاعة"),
        ("الآن تبدأ المعركة", "إذن فلنكملها"), ("صرت أقوى مما كنت", "وأنا صرت أعرف حركاتك")],
    3: [("هذه موجتي الأخيرة ولن ترحمك", "وهي آخر ما سأتحمله منك"), ("سأطلق كل ما عندي", "وأنا لن أتراجع خطوة"),
        ("لم ير أحد هذا الشكل ونجا", "سأكون أول من يرويه")],
}
_story28 = story_lines
def story_lines(level, kind):
    if not kind.startswith("wave"):
        return _story28(level, kind)
    G["scene"], n = kind, int(kind[4:])
    a, b = WAVES_SAY[n][level % len(WAVES_SAY[n])]
    return [("B", f"{a}", "..."), ("K", b, "...")]

# --- عقرب النار بشكل أوضح ---
def _scorpion(level, t, pose):
    s, P, L, E, C = _pix(100, 90)
    base = [(214, 66, 30), (190, 40, 46), (232, 112, 28)][level % 3]
    dark, lite, lava = _mix(base, INK, 0.5), _mix(base, WHITE, 0.3), (255, 214, 60)
    w = math.sin(t * math.tau / 8)
    walk, hit = (w if pose in ("walk", "charge") else 0), pose == "attack"
    for side, color in ((-1, dark), (1, base)):   # أرجل بمفاصل
        for i in range(4):
            x = 24 + i * 11 + (0 if side > 0 else 5)
            knee = (x - 9 + walk * 5 * side * (-1) ** i, 66 - (0 if side > 0 else 4))
            L(color, (x, 64), knee, 5)
            L(color, knee, (knee[0] - 3, 87 - (0 if side > 0 else 4)), 4)
    tail = [(26, 58), (12, 48 + w), (9, 32), (16, 17 + w * 2), (30, 9 + w * 2), (46, 13 + w * 3)]
    if hit:
        tail = [(26, 58), (16, 40), (24, 22), (42, 16), (62, 24), (76, 40)]
    elif pose in ("windup", "jump"):
        tail = [(26, 58), (10, 42), (6, 22), (14, 8), (28, 3), (40, 6)]
    for i, (x, y) in enumerate(tail):
        if i:
            L(dark, tail[i - 1], (x, y), 10 - i // 2)
        C(dark, x, y, 10 - i // 2)
        C(base, x + 1, y - 1, 8 - i // 2)
        C(lava, x + 1, y + 1, 2)
    tx, ty = tail[-1]
    P((255, 120, 20), [(tx + 2, ty - 6), (tx + 20, ty + 8), (tx + 12, ty + 9), (tx - 1, ty + 6)])
    P(lava, [(tx + 4, ty - 2), (tx + 17, ty + 7), (tx + 5, ty + 4)])
    for i, (x, y, wd, hg) in enumerate(((18, 50, 30, 24), (34, 46, 30, 30), (50, 48, 28, 28))):   # دروع الظهر
        E(dark, x - 1, y - 1, wd + 2, hg + 2)
        E(base, x, y, wd, hg - 4)
        E(lite, x + 6, y + 3, wd - 14, 6)
        L(lava, (x + 8, y + 17), (x + 14, y + 11), 2)
        L(lava, (x + 14, y + 11), (x + 21, y + 16), 2)
        P(lite, [(x + 9, y + 2), (x + 13, y - 7), (x + 18, y + 2)])
    E(base, 66, 52, 22, 20)   # الرأس
    for ex in (77, 83):
        C(lava, ex, 58, 3)
        C(WHITE, ex, 57, 1)
    P((250, 235, 200), [(80, 68), (83, 76), (86, 68)])
    reach = 9 if hit or pose == "charge" else int(w * 3)
    for y, color, lift in ((74, dark, -6), (60, base, 0)):   # كماشتان
        up = -22 if pose in ("windup", "jump") else 0
        L(color, (64, y - 4), (76 + reach // 2, y + up // 2), 8)
        cx, cy = 80 + reach, y + up + lift
        E(color, cx - 8, cy - 8, 18, 16)
        P(color, [(cx + 2, cy - 8), (cx + 19, cy - 9), (cx + 14, cy - 2), (cx + 5, cy - 1)])
        P(color, [(cx + 2, cy + 8), (cx + 18, cy + 6), (cx + 12, cy + 1), (cx + 5, cy + 2)])
        L(lava, (cx - 2, cy), (cx + 8, cy), 2)
    if level % 5 == 0:
        P(GOLD, [(69, 54), (68, 41), (73, 48), (77, 38), (81, 48), (86, 42), (85, 54)])
    return pygame.transform.smoothscale(_outline(s, INK), (114, 101)).convert_alpha()

_family28 = _family_pose
def _family_pose(level, t, pose, m):
    return _scorpion(level, t, pose) if m == 1 else _family28(level, t, pose, m)
_boss_cache.clear()

# --- سيف أصغر ---
def draw_sword(surface, cam_x):
    s = G.get("slash")
    if s is not None and s.alive():
        p, d = s.owner, s.owner.direction
        hx, hy = p.rect.centerx - cam_x + d * 11, p.rect.centery - 4
        def at(angle, r):
            return (hx + d * math.cos(angle) * r, hy + math.sin(angle) * r)
        k = min(1.0, s.t / 6)
        now = -1.9 + 2.7 * (1 - (1 - k) ** 2)
        trail = max(-1.9, now - 1.2)
        steps = [trail + (now - trail) * i / 8 for i in range(9)]
        for inner, color in ((28, (140, 190, 255)), (39, WHITE)):
            pygame.draw.polygon(surface, color, [at(a, 44) for a in steps] + [at(a, 44 - (44 - inner) * i / 8) for i, a in reversed(list(enumerate(steps)))])
        side = now + math.pi / 2
        def blade(r, off):
            x, y = at(now, r)
            return (x + d * math.cos(side) * off, y + math.sin(side) * off)
        shape = [blade(8, -3), blade(38, -3), blade(47, 0), blade(38, 3), blade(8, 3)]
        pygame.draw.polygon(surface, (220, 230, 244), shape)
        pygame.draw.polygon(surface, INK, shape, 1)
        pygame.draw.line(surface, GOLD, blade(8, -7), blade(8, 7), 3)
        pygame.draw.line(surface, (120, 76, 40), at(now, 0), at(now, 7), 4)
    hit = G.get("impact")
    if hit and hit[2] > 0:
        x, y, t = hit[0] - cam_x, hit[1], hit[2]
        hit[2] -= 1
        for i in range(6):
            a, r = i * math.tau / 6 + 0.3, (10 - t) * 4
            pygame.draw.line(surface, GOLD if i % 2 else WHITE, (x + math.cos(a) * r, y + math.sin(a) * r),
                             (x + math.cos(a) * (r + t), y + math.sin(a) * (r + t)), 2)

# --- لافا ناعمة ثابتة بمكانها ---
def _magma(w, h, seed, colors):
    rng = random.Random(seed)
    small = pygame.Surface((w // 24, h // 16))
    for x in range(w // 24):
        for y in range(h // 16):
            small.set_at((x, y), rng.choice(colors))
    small.blit(small, (small.get_width() - 1, 0), (0, 0, 1, small.get_height()))
    return pygame.transform.smoothscale(small, (w, h)).convert()
_under = _magma(480, 64, 11, ((150, 22, 4), (196, 44, 4), (232, 82, 6), (255, 128, 14)))
_over = _magma(360, 64, 23, ((0, 0, 0), (0, 0, 0), (60, 20, 0), (150, 80, 10)))

def _lava_pool3(self, surface, cam_x):
    start = self.rect.x - int(cam_x)
    left, right = max(0, start), min(BASE_WIDTH, self.rect.right - int(cam_x))
    if right <= left:
        return
    top, ticks = self.ground_y - 6, pygame.time.get_ticks()
    t = ticks * 0.0018
    surface.blit(_glow, (left, top - 56), (0, 0, right - left, 60))
    old = surface.get_clip()
    surface.set_clip(pygame.Rect(left, top + 6, right - left, BASE_HEIGHT - top))
    for tile, speed, flag in ((_under, 70, 0), (_over, -45, pygame.BLEND_RGB_ADD)):
        w = tile.get_width()
        x = start + (ticks // speed) % w - w   # مربوطة بمكان البركة وليس بالكاميرا
        while x < right:
            if x + w > left:
                surface.blit(tile, (x, top + 4), special_flags=flag)
            x += w
    surface.set_clip(old)
    def wave(x):
        wx = x - start
        return top + 3 + math.sin(wx * 0.03 + t * 2) * 3 + math.sin(wx * 0.071 - t * 3) * 1.5
    line = [(x, wave(x)) for x in range(left, right, 14)] + [(right, wave(right))]
    pygame.draw.polygon(surface, (246, 110, 14), line + [(right, top + 10), (left, top + 10)])
    pygame.draw.lines(surface, (255, 214, 80), False, line, 3)
    for k in range(self.rect.width // 160):
        x = start + (k * 163 + 60) % self.rect.width
        life = (t + k * 0.41) % 1.0
        if left < x < right:
            pygame.draw.circle(surface, (255, 190, 50), (x, int(top + 12 - life * 8)), int(2 + life * 7), 2)
            surface.fill(ORANGE, (x + 40, int(top - life * 80), 3, 3))
LavaPool.draw = _lava_pool3

# --- اللافا على مقاطع قصيرة والباقي أرض عادية ---
LAVA_RIVERS = [(1250, 2350), (4550, 5550)]

# لا توجد قفزة أبعد من قدرة البطل
_build28 = build_level
def build_level(level_num):
    out = _build28(level_num)
    if G["mode"] != 1:
        return out
    elevated, gy = out[1], out[7]
    for a, b in LAVA_RIVERS:
        spans = sorted((p.x0, p.x1 + p.rect.width) if isinstance(p, Mover) else (p.rect.left, p.rect.right)
                       for p in elevated if a < p.rect.x < b)
        edge = a
        for left, right in spans + [(b, b)]:
            if left - edge > 160:   # صخرة إضافية في منتصف المسافة
                elevated.add(Stone((edge + left) // 2 - 45, gy - 72, 90))
            edge = right
    return out

# ---------- 29) خمسة أسلحة مختلفة: ترميها وتضرب فيها ----------
# (الاسم, قوة الرمي, تباطؤ الرمي, طريقة الطيران, قوة الضربة, مدى الضربة, زمن الضربة, تفتح بمرحلة)
ARSENAL = [
    ("خنجر", 1.0, 1.0, 0, 1.5, 48, 260, 1),
    ("سيف", 1.3, 1.2, 0, 2.0, 62, 380, 6),
    ("مطرقة", 2.0, 1.7, 1, 3.0, 58, 600, 11),
    ("رمح", 1.4, 1.3, 0, 2.0, 86, 430, 16),
    ("فأس", 1.6, 1.4, 2, 2.5, 62, 480, 21),
]
W_SKINS = [(w[0], None) for w in ARSENAL]
W_PRICES = [0, 3000, 6000, 10000, 15000]

def weapon_id():
    return (_S["bank"] or {}).get("wskin", 0)

_weapons = {}
def _weapon_image(i):
    """كل سلاح له شكله، ورأسه متجه لليمين"""
    if i not in _weapons:
        w = 56 if i == 3 else 42
        s = pygame.Surface((w, 24), pygame.SRCALPHA)
        P = lambda c, pts: pygame.draw.polygon(s, c, pts)
        steel, shine, wood, dark = (206, 218, 236), WHITE, (140, 92, 50), (128, 138, 160)
        if i == 0:      # خنجر
            pygame.draw.rect(s, wood, (6, 10, 9, 5))
            pygame.draw.rect(s, GOLD, (14, 7, 4, 11))
            P(steel, [(18, 9), (30, 10), (36, 12), (30, 15), (18, 15)])
            pygame.draw.line(s, shine, (19, 11), (31, 11), 1)
        elif i == 1:    # سيف طويل
            pygame.draw.circle(s, GOLD, (3, 12), 3)
            pygame.draw.rect(s, (110, 40, 40), (5, 10, 8, 5))
            P(GOLD, [(12, 4), (16, 7), (16, 17), (12, 20)])
            P(steel, [(16, 9), (35, 9), (41, 12), (35, 15), (16, 15)])
            pygame.draw.line(s, dark, (17, 13), (34, 13), 1)
            pygame.draw.line(s, shine, (17, 10), (36, 10), 1)
        elif i == 2:    # مطرقة
            pygame.draw.rect(s, wood, (2, 10, 27, 5))
            pygame.draw.rect(s, dark, (27, 2, 13, 21), border_radius=3)
            pygame.draw.rect(s, steel, (29, 4, 4, 17))
            pygame.draw.rect(s, GOLD, (25, 9, 3, 7))
        elif i == 3:    # رمح
            pygame.draw.rect(s, wood, (1, 11, 42, 3))
            P((200, 40, 50), [(37, 12), (32, 20), (40, 14)])
            P(steel, [(41, 7), (55, 12), (41, 17), (44, 12)])
            pygame.draw.line(s, shine, (43, 11), (52, 12), 1)
        else:           # فأس
            pygame.draw.rect(s, wood, (2, 11, 34, 4))
            P(steel, [(24, 11), (27, 2), (38, 1), (41, 12), (38, 23), (27, 22), (24, 14), (32, 12)])
            pygame.draw.arc(s, shine, (22, 1, 19, 22), -1.2, 1.2, 2)
        _weapons[i] = _outline(s, INK)
    return _weapons[i]

def try_shoot_bullet(player, bullets):
    if player.reload_timer > 0 or player.ammo <= 0:
        return False
    i = weapon_id()
    name, damage, slow, flight = ARSENAL[i][:4]
    player.trigger_attack_anim()
    shot = Thrown(player, 0)
    shot.kind, shot.weapon, shot.base = flight, i, _weapon_image(i)
    shot.image = shot.base if shot.dir == 1 else pygame.transform.flip(shot.base, True, False)
    shot.rect = shot.image.get_rect(center=(player.rect.centerx, player.rect.centery - 6))
    shot.damage, shot.fy = damage * player.bullet_damage, float(shot.rect.y)
    shot.vy = -3.0 if flight == 1 else 0.0
    bullets.add(shot)
    player.ammo -= 1
    player.shoot_cooldown_max = int(max(11, 18 - G.get("fire", 0)) * slow)
    SFX.play("shoot")
    if player.ammo <= 0:
        player.reload_timer = RELOAD_FRAMES
        SFX.play("reload")
    return True

_thrown_targets = Thrown.targets
def _spear_pierce(self, enemies):
    if getattr(self, "weapon", 0) != 3:
        return _thrown_targets(self, enemies)
    hits = [e for e in pygame.sprite.spritecollide(self, enemies, False) if e not in self.done]
    self.done.update(hits)   # الرمح يخترق
    return hits
Thrown.targets = _spear_pierce

# --- زر الضربة يضرب بالسلاح الذي بيدك ---
def swing_sword(player, bullets):
    now = pygame.time.get_ticks()
    if now < _swing["next"]:
        return
    i = weapon_id()
    _swing["next"] = now + ARSENAL[i][6]
    player.trigger_attack_anim()
    hit = Slash(player)
    hit.weapon, hit.damage = i, ARSENAL[i][4] * player.bullet_damage
    hit.rect.size = (ARSENAL[i][5], 58)
    hit.update()
    hit.t = 1
    bullets.add(hit)
    SFX.play("dash")

def draw_sword(surface, cam_x):
    s = G.get("slash")
    if s is not None and s.alive():
        p, d, i = s.owner, s.owner.direction, getattr(s, "weapon", 0)
        hx, hy, reach = p.rect.centerx - cam_x + d * 10, p.rect.centery - 4, ARSENAL[i][5]
        def at(angle, r):
            return (hx + d * math.cos(angle) * r, hy + math.sin(angle) * r)
        k = min(1.0, s.t / 6)
        if i == 3:      # الرمح طعنة مستقيمة
            angle, center = 0.0, at(0, 4 + math.sin(k * math.pi * 0.75) * (reach - 36))
            for dy in (-7, 0, 7):
                pygame.draw.line(surface, (200, 230, 255), (hx + d * 16, hy + dy), (hx + d * (20 + k * reach * 0.7), hy + dy), 2)
        else:
            angle = -1.9 + 2.7 * (1 - (1 - k) ** 2)
            center = at(angle, reach * 0.42)
            trail = max(-1.9, angle - 1.2)
            steps = [trail + (angle - trail) * n / 8 for n in range(9)]
            for inner, color in ((reach * 0.62, (140, 190, 255)), (reach * 0.82, WHITE)):
                pygame.draw.polygon(surface, color, [at(a, reach * 0.9) for a in steps] +
                                    [at(a, reach * 0.9 - (reach * 0.9 - inner) * n / 8) for n, a in reversed(list(enumerate(steps)))])
        img = pygame.transform.rotate(_weapon_image(i), -math.degrees(angle))
        if d < 0:
            img = pygame.transform.flip(img, True, False)
        surface.blit(img, img.get_rect(center=(int(center[0]), int(center[1]))))
    hit = G.get("impact")
    if hit and hit[2] > 0:
        x, y, t = hit[0] - cam_x, hit[1], hit[2]
        hit[2] -= 1
        for n in range(6):
            a, r = n * math.tau / 6 + 0.3, (10 - t) * 4
            pygame.draw.line(surface, GOLD if n % 2 else WHITE, (x + math.cos(a) * r, y + math.sin(a) * r),
                             (x + math.cos(a) * (r + t), y + math.sin(a) * (r + t)), 2)

# --- سلاح جديد كل ما تقدمت ---
_build29 = build_level
def build_level(level_num):
    out = _build29(level_num)
    bank = _S["bank"]
    if bank is not None and not bank.get("dev"):
        fresh = [i for i, w in enumerate(ARSENAL) if level_num >= w[7] and not bank["wowned"] >> i & 1]
        if fresh:
            for i in fresh:
                bank["wowned"] |= 1 << i
            bank["wskin"] = fresh[-1]
            save_data(bank)
            toast(f"سلاح جديد: {ARSENAL[fresh[-1]][0]}")
    return out

# أثناء الضربة لا يظهر سلاح ثانٍ بيد البطل
_hero29 = Player.draw_with_effects
def _one_weapon(self, surface, cam_x):
    s = G.get("slash")
    if s is None or not s.alive():
        return _hero29(self, surface, cam_x)
    ground, frames = self.on_ground, self.attack_anim_frames
    self.on_ground, self.attack_anim_frames = True, 0
    _hero29(self, surface, cam_x)
    self.on_ground, self.attack_anim_frames = ground, frames
Player.draw_with_effects = _one_weapon

# ---------- 30) لافا خفيفة + فأس لا يرجع + دخول وخروج الكهف ----------
# --- اللافا: صورة واحدة جاهزة بدل طبقات شفافة كل إطار ---
_bake = _under.copy()
_bake.blit(_over, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
_bake.blit(_over, (360, 0), special_flags=pygame.BLEND_RGB_ADD)
_bake = _bake.convert()

def _lava_light(self, surface, cam_x):
    start = self.rect.x - int(cam_x)
    left, right = max(0, start), min(BASE_WIDTH, self.rect.right - int(cam_x))
    if right <= left:
        return
    top, ticks = self.ground_y - 6, pygame.time.get_ticks()
    x = start + (ticks // 60) % 480 - 480   # مربوطة بمكان البركة
    while x < right:
        a, b = max(x, left), min(x + 480, right)
        if b > a:
            surface.blit(_bake, (a, top + 4), (a - x, 0, b - a, BASE_HEIGHT - top - 4))
        x += 480
    t = ticks * 0.0036
    line = [(px, top + 3 + math.sin((px - start) * 0.03 + t) * 3) for px in range(left, right, 32)]
    line.append((right, top + 3))
    pygame.draw.polygon(surface, (246, 110, 14), line + [(right, top + 9), (left, top + 9)])
    pygame.draw.lines(surface, (255, 214, 80), False, line, 3)
    for k in range(self.rect.width // 260):
        px = start + (k * 263 + 90) % self.rect.width
        if left < px < right:
            life = (ticks * 0.0012 + k * 0.41) % 1.0
            pygame.draw.circle(surface, (255, 190, 50), (px, int(top + 12 - life * 8)), int(2 + life * 7), 2)
LavaPool.draw = _lava_light

_fall30 = LavaFall.draw
def _fall_visible(self, surface, cam_x):
    if -100 < self.rect.x - cam_x < BASE_WIDTH + 20:
        _fall30(self, surface, cam_x)
LavaFall.draw = _fall_visible

_stone30, _mover30 = Stone.__init__, Mover.__init__
def _fast_stone(self, *a):
    _stone30(self, *a)
    self.image = self.image.convert_alpha()
def _fast_mover(self, *a):
    _mover30(self, *a)
    self.image = self.image.convert_alpha()
Stone.__init__, Mover.__init__ = _fast_stone, _fast_mover

# --- فأس حربي بشفرتين، يدور ولا يرجع ---
ARSENAL[4] = ("فأس", 2.0, 1.4, 0, 2.5, 62, 480, 21)
_art30 = _weapon_image
def _weapon_image(i):
    if i != 4:
        return _art30(i)
    if "axe" not in _weapons:
        s = pygame.Surface((46, 34), pygame.SRCALPHA)
        P = lambda c, pts: pygame.draw.polygon(s, c, pts)
        pygame.draw.rect(s, (112, 68, 36), (1, 15, 36, 5))
        for x in (5, 9, 13):
            pygame.draw.line(s, (60, 36, 20), (x, 15), (x + 2, 19), 2)
        for flip in (1, -1):
            Y = lambda y: 17 + flip * y
            P((176, 188, 210), [(27, Y(2)), (22, Y(12)), (26, Y(16)), (35, Y(17)), (44, Y(12)), (38, Y(9)), (37, Y(2))])
            pygame.draw.lines(s, WHITE, False, [(23, Y(13)), (27, Y(15)), (35, Y(16)), (43, Y(12))], 2)
            pygame.draw.line(s, (112, 122, 148), (29, Y(5)), (34, Y(10)), 2)
        P(GOLD, [(26, 13), (38, 13), (42, 17), (38, 21), (26, 21)])
        pygame.draw.circle(s, (200, 40, 50), (32, 17), 3)
        _weapons["axe"] = _outline(s, INK)
    return _weapons["axe"]

_thrown30 = Thrown.update
def _axe_spin(self):
    if getattr(self, "weapon", 0) != 4:
        return _thrown30(self)
    self.t += 1
    center = (self.rect.centerx + self.dir * 10, self.rect.centery)
    self.image = pygame.transform.rotate(self.base, -self.t * 26 * self.dir)
    self.rect = self.image.get_rect(center=center)
    if self.t > 70:
        self.kill()
Thrown.update = _axe_spin

# --- الكهف: تدخل من الفتحة السوداء ثم تقع، وتخرج من بوابة ---
def touches(player, item):
    if isinstance(item, Burrow):   # لازم تصل لقلب الفتحة وأنت على الأرض
        return abs(player.rect.centerx - item.rect.centerx) < 16 and player.rect.bottom >= item.rect.bottom - 12
    return player.rect.colliderect(item.rect)

_fx30 = draw_fx
def draw_fx(surface, cam_x):
    G["cam"] = cam_x
    cave = G.get("cave")
    if cave and cave.get("portal"):
        t, c = pygame.time.get_ticks() * 0.006, (cave["portal"].centerx, cave["portal"].centery)
        surface.blit(PORTAL_SPRITE, cave["portal"])
        for i in range(10):
            a = t + i * math.tau / 10
            pygame.draw.circle(surface, CYAN, (int(c[0] + math.cos(a) * 36), int(c[1] + math.sin(a) * 50)), 3)
        _text(surface, "ادخل البوابة", 20, WHITE, (c[0], cave["portal"].top - 20))
    _fx30(surface, cam_x)

_open30 = Burrow.open
def _open_snap(self, enemies, level):
    G["snap"] = canvas.copy()
    G["mouth"] = (self.rect.centerx - G.get("cam", 0), self.rect.bottom - 30)
    _open30(self, enemies, level)
    G["anim"] = 115
Burrow.open = _open_snap

_fall_anim = draw_cave_anim
def draw_cave_anim(surface, t):
    if t <= 72:
        return _fall_anim(surface, int(t * 90 / 72))   # السقوط
    k = min(1.0, (115 - t) / 38)   # يمشي داخل الفتحة ويختفي
    x, y = G["mouth"]
    surface.blit(G["snap"], (0, 0))
    pygame.draw.ellipse(surface, (10, 4, 8), (x - 36, y - 30, 72, 62))
    size = (max(4, int(72 * (1 - k * 0.8))), max(4, int(60 * (1 - k * 0.8))))
    hero = _scale(KNIGHT_FRAMES[f"run{(t // 5) % 4 + 1}_r"], size)
    hero.set_alpha(int(255 * (1 - k)))
    surface.blit(hero, hero.get_rect(midbottom=(x, y + 30 - k * 14)))
    r = int(1100 - k * 1080)   # دائرة سوداء تنغلق على الفتحة
    pygame.draw.circle(surface, (0, 0, 0), (x, y), r + 900, 900)

def leave_cave(player):
    G["out"] = 60
    SFX.play("portal")

_present30 = present
def present():
    if G.get("out"):
        G["out"] -= 1
        k = G["out"] / 60
        p = _S["player"]
        x, y = p.rect.centerx - G.get("cam", 0), p.rect.centery
        pygame.draw.circle(canvas, (0, 0, 0), (x, y), int((1 - k) * 1100) + 900, 900)
        for i in range(3):
            r = int(20 + ((1 - k) * 90 + i * 22) % 80)
            pygame.draw.circle(canvas, [CYAN, WHITE, (110, 160, 255)][i], (x, y), r, max(1, int(5 * k)))
    _present30()

# ---------- 31) صندوق الكهف + كهوف مختلفة + ضربة خاصة + جودة منخفضة ----------
DEFAULT_UPGRADES.update({"lowq": 0})

# --- صندوق قبل البوابة ---
def open_chest(player):
    box = G.pop("chest", None)
    if box:
        player.score += 150
        player.health = player.max_health
        add_fx(box.center, "+150", GOLD)
        SFX.play("coin")

def _check_chest(attack, player):
    if G.get("chest") and G.get("cave") and attack.rect.colliderect(G["chest"]):
        open_chest(player)

_slash31, _thrown31 = Slash.update, Thrown.update
def _slash_chest(self):
    _slash31(self)
    _check_chest(self, self.owner)
def _thrown_chest(self):
    _thrown31(self)
    _check_chest(self, self.owner)
Slash.update, Thrown.update = _slash_chest, _thrown_chest

# --- كهف لكل عالم ---
_cavebg = cave_backdrop
def cave_backdrop():
    s, m, rng = _cavebg(), G["mode"], random.Random(9)
    if m:
        s.fill((255, 150, 120) if m == 1 else (140, 190, 255), special_flags=pygame.BLEND_RGB_MULT)
        for _ in range(28):
            x, y = rng.randrange(960), rng.randrange(90, 370)
            if m == 1:   # شقوق نار
                pygame.draw.lines(s, (255, 130, 30), False, [(x, y), (x + 14, y + 8), (x + 10, y + 22), (x + 26, y + 30)], 3)
            else:        # كريستال
                h = rng.randint(14, 34)
                pygame.draw.polygon(s, (150, 235, 255), [(x, y), (x + 7, y - h), (x + 14, y), (x + 7, y + 6)])
    return s

# --- ضربة خاصة: تتعبأ بقتل 6 وحوش ---
BTN_SPECIAL = pygame.Rect(BASE_WIDTH - 210, BASE_HEIGHT - 176, 88, 72)
NEED = 6
_kill31 = Enemy.kill
def _charge(self):
    if self.etype != "boss" and self.hp <= 0 and self.alive():
        G["charge"] = min(NEED, G.get("charge", 0) + 1)
    _kill31(self)
Enemy.kill = _charge

class Burst(Thrown):
    def __init__(self, player, weapon, vx, vy):
        pygame.sprite.Sprite.__init__(self)
        self.owner, self.weapon, self.vx, self.vy = player, weapon, vx, vy
        self.base = pygame.transform.rotate(_weapon_image(weapon), -math.degrees(math.atan2(vy, vx)))
        self.image, self.t, self.done = self.base, 0, set()
        self.rect = self.image.get_rect(center=player.rect.center)
        self.damage = 3 * player.bullet_damage

    def update(self):
        self.t += 1
        self.rect.x += int(self.vx)
        self.rect.y += int(self.vy)
        add = self.t % 4 == 0 and self.weapon == 2
        if add:
            self.rect.inflate_ip(8, 8)   # موجة المطرقة تكبر
        _check_chest(self, self.owner)
        if self.t > 55:
            self.kill()

    def targets(self, enemies):   # تخترق الجميع
        hits = [e for e in pygame.sprite.spritecollide(self, enemies, False) if e not in self.done]
        self.done.update(hits)
        return hits

def use_special(player, bullets):
    if G.get("charge", 0) < NEED:
        return
    G["charge"], d, w = 0, player.direction, weapon_id()
    patterns = [[(11 * d, a) for a in (-4, -2, 0, 2, 4)],          # خنجر: مروحة
                [(12, 0), (-12, 0)],                               # سيف: للجهتين
                [(8, 0), (-8, 0), (0, -8)],                        # مطرقة: موجة
                [(15 * d, 0), (13 * d, -3), (13 * d, 3)],          # رمح: ثلاثي
                [(math.cos(i * math.tau / 8) * 10, math.sin(i * math.tau / 8) * 10) for i in range(8)]]
    for vx, vy in patterns[w]:
        bullets.add(Burst(player, w, vx, vy))
    G["shake"] = 14
    player.invulnerable_frames = max(player.invulnerable_frames, 45)
    SFX.play("boss_ko")

# --- جودة منخفضة ---
BTN_QUALITY = pygame.Rect(BASE_WIDTH // 2 - 120, 346, 240, 52)
def low_quality():
    return bool((_S["bank"] or {}).get("lowq"))

def toggle_quality():
    _S["bank"]["lowq"] = 1 - _S["bank"]["lowq"]
    save_data(_S["bank"])

_par31 = draw_parallax_backdrop
_flat = {}
def draw_parallax_backdrop(surface, cam_x, tile, style, ticks):
    if not low_quality():
        return _par31(surface, cam_x, tile, style, ticks)
    if id(tile) not in _flat:
        _flat[id(tile)] = (tile, tile.get_at((5, 60)))
    surface.fill(_flat[id(tile)][1])

_pool31 = LavaPool.draw
def _pool_q(self, surface, cam_x):
    if not low_quality():
        return _pool31(self, surface, cam_x)
    r = pygame.Rect(self.rect.x - cam_x, self.ground_y - 3, self.rect.width, BASE_HEIGHT - self.ground_y + 3)
    surface.fill((230, 90, 10), r)
    surface.fill((255, 214, 80), (r.x, r.y, r.width, 4))
LavaPool.draw = _pool_q

_touch31 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch31(surface, rect, label, font, *a, **k)
    if rect == BTN_MAP:
        _button(surface, BTN_QUALITY, "الوضع: سريع" if low_quality() else "الوضع: جودة عالية", load_font(20, True))
    if rect == BTN_SHOOT:
        n = G.get("charge", 0)
        layer = pygame.Surface(BTN_SPECIAL.size, pygame.SRCALPHA)
        pygame.draw.rect(layer, (40, 30, 60), layer.get_rect(), border_radius=12)
        fill = int(72 * n / NEED)
        pygame.draw.rect(layer, (230, 150, 20), (0, 72 - fill, 88, fill), border_radius=12)
        pygame.draw.rect(layer, WHITE if n >= NEED else (130, 130, 150), layer.get_rect(), 3, border_radius=12)
        _star(layer, 44, 36, 22, GOLD if n >= NEED else (170, 170, 180))
        layer.set_alpha(220 if n >= NEED else 120)
        surface.blit(layer, BTN_SPECIAL)

_fx31 = draw_fx
def draw_fx(surface, cam_x):
    box = G.get("chest")
    if box and G.get("cave"):
        pygame.draw.rect(surface, (132, 82, 38), box, border_radius=8)
        pygame.draw.rect(surface, GOLD, box, 3, border_radius=8)
        pygame.draw.line(surface, GOLD, (box.x, box.y + 16), (box.right, box.y + 16), 4)
        pygame.draw.circle(surface, GOLD, (box.centerx, box.y + 22), 6)
        _text(surface, "اضرب الصندوق", 18, WHITE, (box.centerx, box.y - 16))
    _fx31(surface, cam_x)

_build31 = build_level
def build_level(level_num):
    G["chest"], G["charge"] = None, 0
    return _build31(level_num)

# ---------- 32) إصلاح الجودة المنخفضة + تخفيف التعليق + أرض الحمم + قلوب بين الموجات ----------
AR["LAVA LAND"] = "أرض الحمم"

def draw_parallax_backdrop(surface, cam_x, tile, style, ticks):
    if not low_quality():
        return _par31(surface, cam_x, tile, style, ticks)
    w = tile.get_width()   # نفس الخلفية بدون مؤثرات
    x = -int((cam_x * 0.45) % w)
    while x < BASE_WIDTH:
        surface.blit(tile, (x, 0))
        x += w

def _pool_safe(self, surface, cam_x):
    if not low_quality():
        return _pool31(self, surface, cam_x)
    area = pygame.Rect(self.rect.x - int(cam_x), self.ground_y - 3, self.rect.width, BASE_HEIGHT - self.ground_y + 3)
    area = area.clip(pygame.Rect(0, 0, BASE_WIDTH, BASE_HEIGHT))   # لا نرسم خارج الشاشة
    if area.width > 0:
        surface.fill((190, 60, 8), area)
        surface.fill((255, 200, 60), (area.x, area.y, area.width, 4))
LavaPool.draw = _pool_safe


# ---------- 33) حركة أنعم: بدون تجاوز صور + تنظيف ذاكرة أهدأ + عداد سرعة ----------
import gc
gc.collect()
gc.freeze()                     # الأشياء المحملة لا تُفحص من جديد
gc.set_threshold(50000, 50, 50)  # توقفات تنظيف أقل أثناء اللعب

_meter = {"last": time.perf_counter(), "frames": []}
_present33 = present
def present():
    _present33()
    now = time.perf_counter()
    _meter["frames"] = _meter["frames"][-119:] + [now - _meter["last"]]
    _meter["last"] = now

_touch33 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch33(surface, rect, label, font, *a, **k)
    if rect == BTN_RESUME and _meter["frames"]:   # قياس قبل الإيقاف
        if "shown" not in _meter:
            f = sorted(_meter["frames"])
            _meter["shown"] = f"FPS {len(f) / sum(f):.0f}   MAX {f[-2 if len(f) > 1 else -1] * 1000:.0f} ms"
        img = pygame.font.Font(None, 30).render(_meter["shown"], True, WHITE, (0, 0, 0))
        surface.blit(img, img.get_rect(center=(480, 95)))
    elif rect == BTN_SHOOT:
        _meter.pop("shown", None)

# ---------- 34) وضع خفيف بسرعة كاملة + حمم نظيفة ----------
DEFAULT_UPGRADES.update({"perf1": 0})
canvas = canvas.convert()   # نفس صيغة الشاشة الحالية، فيصير النسخ أسرع بكثير

_load34 = load_save_data
def load_save_data():
    d = _load34()
    if not d.get("perf1"):   # تشغيل الوضع الخفيف أول مرة
        d.update(lowq=1, perf1=1)
        save_data(d)
    return d

def draw_parallax_backdrop(surface, cam_x, tile, style, ticks):
    if not low_quality():
        return _par31(surface, cam_x, tile, style, ticks)
    surface.blit(tile, (0, 0))   # صورة ثابتة واحدة
    if tile.get_width() < BASE_WIDTH:
        surface.blit(tile, (tile.get_width(), 0))

_touch34 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    if low_quality() and rect in (BTN_LEFT, BTN_RIGHT, BTN_JUMP, BTN_DASH) and not _S["menu"]:
        pygame.draw.rect(surface, WHITE, rect, 2, border_radius=12)   # أزرار بدون شفافية
        if k.get("icon"):
            draw_icon_into_rect(surface, rect, k["icon"], WHITE)
        else:
            img = font.render(label, True, WHITE)
            surface.blit(img, img.get_rect(center=rect.center))
        return
    _touch34(surface, rect, label, font, *a, **k)

def _clean_lava(self, surface, cam_x):
    start = self.rect.x - int(cam_x)
    left, right = max(0, start), min(BASE_WIDTH, start + self.rect.width)
    if right <= left:
        return
    top, t = self.ground_y - 4, pygame.time.get_ticks() * 0.003
    surface.fill((150, 28, 8), (left, top + 6, right - left, BASE_HEIGHT - top - 6))
    xs = list(range(left, right, 24)) + [right]
    for depth, amp, color in ((0, 3, (255, 190, 50)), (5, 3, (240, 96, 16)), (24, 4, (200, 52, 10))):
        line = [(x, top + depth + math.sin((x - start) * 0.035 + t + depth) * amp) for x in xs]
        pygame.draw.polygon(surface, color, line + [(right, BASE_HEIGHT), (left, BASE_HEIGHT)])
    for k in range(self.rect.width // 190):
        x = start + (k * 191 + 70) % self.rect.width
        if left + 8 < x < right - 8:
            life = (t * 0.4 + k * 0.37) % 1.0
            pygame.draw.circle(surface, (255, 215, 90), (x, int(top + 20 - life * 12)), int(2 + life * 6), 2)
    for edge in (start, start + self.rect.width):   # حواف صخرية
        if -20 < edge < BASE_WIDTH + 20:
            pygame.draw.polygon(surface, (70, 46, 44), [(edge - 14, top + 2), (edge - 4, top - 6), (edge + 10, top), (edge + 6, BASE_HEIGHT), (edge - 10, BASE_HEIGHT)])
LavaPool.draw = _clean_lava

def _clean_fall(self, surface, cam_x):
    x, top, gy = int(self.rect.x - cam_x), self.rect.y, self.ground_y
    if not -100 < x < BASE_WIDTH + 20:
        return
    pygame.draw.rect(surface, (70, 44, 40), (x - 6, top, 82, 22), border_radius=8)
    tick = pygame.time.get_ticks()
    if 100 <= self.t < 140:   # تحذير
        for i in range(3):
            pygame.draw.circle(surface, ORANGE, (x + 20 + i * 15, top + 24 + (self.t * 9 + i * 47) % (gy - 80)), 4)
    if not self.is_active:
        return
    bottom = min(gy, top + 22 + (self.t - 139) * 40)
    if bottom <= top + 30:   # بداية النزول: لا يوجد شكل لرسمه بعد
        return
    for inset, color, amp in ((12, (200, 52, 10), 4), (19, (250, 120, 20), 3), (30, (255, 214, 90), 2)):
        ys = list(range(top + 20, bottom, 28)) + [bottom]
        wob = [math.sin(y * 0.05 - tick * 0.012) * amp for y in ys]
        pts = [(x + inset + w, y) for y, w in zip(ys, wob)] + [(x + 70 - inset + w, y) for y, w in zip(reversed(ys), reversed(wob))]
        pygame.draw.polygon(surface, color, pts)
    if bottom >= gy:
        pygame.draw.ellipse(surface, (250, 120, 20), (x + 2, gy - 10, 66, 16))
        for i in range(6):
            age = (tick * 0.003 + i * 0.31) % 1.0
            pygame.draw.circle(surface, (255, 200, 60), (int(x + 35 + (i - 2.5) * 20 * age), int(gy - 40 * age + 42 * age * age)), 3)
LavaFall.draw = _clean_fall

# ---------- 35) دخول الكهف بدون توقف الشاشة +  ----------
ENTER_STEPS = 40

def _walk_in(self, enemies, level):
    G["entering"] = {"t": 0, "hole": self.image.copy(), "at": self.rect.copy()}
    SFX.play("portal")
Burrow.open = _walk_in

_move35 = Player.update
def _go_inside(self, platforms, *a, **k):
    e = G.get("entering")
    if not e:
        return _move35(self, platforms, *a, **k)
    e["t"] += 1
    self.vel_x = self.vel_y = self.dash_timer = 0
    self.invulnerable_frames = max(self.invulnerable_frames, 60)
    self.rect.centerx += max(-2, min(2, e["at"].centerx - self.rect.centerx))
    if e["t"] >= ENTER_STEPS:   # صار كله بالداخل
        G["entering"], G["enter_cave"], G["anim"] = None, e["at"].centerx, 72   # بعدها حركة الوقوع
Player.update = _go_inside

_draw35 = Player.draw_with_effects
def _draw_inside(self, surface, cam_x):
    e = G.get("entering")
    if not e:
        return _draw35(self, surface, cam_x)
    hole = e["at"].move(-cam_x, 0)
    surface.blit(e["hole"], hole)
    k = e["t"] / ENTER_STEPS   # يمشي للعمق: يصغر ويعتم حتى يختفي
    size = (int(72 * (1 - 0.45 * k)), int(60 * (1 - 0.45 * k)))
    hero = _scale(KNIGHT_FRAMES[f"run{e['t'] // 5 % 4 + 1}_r"], size)
    shade = int(255 * max(0.0, 1 - k * 1.1))
    hero.fill((shade, shade, shade, 255), special_flags=pygame.BLEND_RGBA_MULT)
    hero.set_alpha(int(255 * min(1.0, (1 - k) * 2.5)))
    surface.blit(hero, hero.get_rect(midbottom=(self.rect.centerx - cam_x, self.rect.bottom + 2 - int(k * 10))))
Player.draw_with_effects = _draw_inside

_build35 = build_level
def build_level(level_num):
    G["entering"] = None
    return _build35(level_num)

# ---------- 36) كهف خاص لكل أرض ----------
def cave_backdrop():
    m, rng = G["mode"], random.Random(20 + G["mode"])
    base, rock = [((22, 30, 24), (54, 70, 46)), ((30, 10, 10), (84, 34, 26)), ((12, 24, 46), (52, 92, 134))][m]
    s = pygame.Surface((BASE_WIDTH, 386))
    s.fill(base)
    for _ in range(420):
        pygame.draw.circle(s, _mix(rock, base, rng.random()), (rng.randrange(960), rng.randrange(386)), rng.randint(5, 22))
    spike = [(40, 54, 34), (60, 24, 20), (190, 232, 255)][m]
    for x in range(10, 960, 64):   # صواعد من السقف
        h = rng.randint(60, 140)
        pygame.draw.polygon(s, spike, [(x, 0), (x + 36, 0), (x + 18, h)])
        pygame.draw.line(s, _mix(spike, WHITE, 0.3), (x + 8, 2), (x + 18, h - 6), 2)
    if m == 0:      # جذور وفطر مضيء وشلال ماء
        for x in (90, 370, 640, 880):
            pts = [(x + math.sin(i * 0.8 + x) * 14, i * 24) for i in range(rng.randint(6, 10))]
            pygame.draw.lines(s, (110, 76, 42), False, pts, 7)
        for k, c in ((0, (80, 150, 190)), (10, (140, 210, 235))):
            pygame.draw.rect(s, c, (745 + k, 40, 34 - k * 2, 346))
        for x in range(50, 960, 105):
            y = 372 - rng.randint(0, 14)
            col = rng.choice(((90, 240, 190), (240, 120, 210), (250, 220, 90)))
            pygame.draw.circle(s, _mix(col, base, 0.7), (x, y - 16), 24)
            pygame.draw.rect(s, (230, 220, 200), (x - 4, y - 16, 8, 30))
            pygame.draw.ellipse(s, col, (x - 16, y - 30, 32, 18))
    elif m == 1:    # عروق حمم وسلاسل وعظام
        for x in (120, 410, 700, 905):
            pts = [(x + rng.randint(-26, 26), y) for y in range(90, 390, 42)]
            pygame.draw.lines(s, (200, 60, 10), False, pts, 11)
            pygame.draw.lines(s, (255, 190, 50), False, pts, 4)
        for x in (260, 560, 820):
            for i in range(rng.randint(8, 13)):
                pygame.draw.ellipse(s, (130, 120, 126), (x - 6, i * 15, 12, 21), 3)
        for x in (200, 500, 780):
            pygame.draw.circle(s, (222, 210, 180), (x, 366), 13)
            s.fill(base, (x - 7, 362, 5, 6))
            s.fill(base, (x + 3, 362, 5, 6))
    else:           # بلورات ضخمة وتمثال متجمد
        for x in range(60, 960, 150):
            for dx, h, c in ((-22, 70, (110, 180, 230)), (0, 130, (170, 230, 255)), (24, 90, (130, 205, 245))):
                h += rng.randint(-20, 20)
                pts = [(x + dx - 12, 386), (x + dx - 9, 386 - h + 18), (x + dx, 386 - h), (x + dx + 10, 386 - h + 20), (x + dx + 12, 386)]
                pygame.draw.polygon(s, c, pts)
                pygame.draw.line(s, WHITE, pts[2], (x + dx - 3, 380), 2)
        pygame.draw.ellipse(s, (120, 190, 235), (440, 150, 90, 150))
        pygame.draw.circle(s, (60, 90, 130), (485, 190), 16)
        pygame.draw.polygon(s, (60, 90, 130), [(465, 280), (475, 208), (495, 208), (508, 280)])
        for _ in range(130):
            s.fill(WHITE, (rng.randrange(960), rng.randrange(386), 2, 2))
    return s.convert()

_floors = {}
def cave_floor():
    m = G["mode"]
    if m not in _floors:
        rng = random.Random(m + 3)
        body, top = [((48, 38, 30), (86, 150, 74)), ((44, 20, 18), (240, 110, 30)), ((40, 70, 110), (220, 245, 255))][m]
        s = pygame.Surface((BASE_WIDTH, 54))
        s.fill(body)
        for _ in range(520):
            s.fill(_mix(body, rng.choice((WHITE, INK)), rng.random() * 0.35), (rng.randrange(960), rng.randrange(8, 54), rng.randint(3, 9), 3))
        for x in range(0, 960, 12):
            pygame.draw.polygon(s, top, [(x, 0), (x + 12, 0), (x + 6, rng.randint(7, 14))])
        s.fill(top, (0, 0, 960, 5))
        _floors[m] = s.convert()
    return _floors[m]

CAVE_PLATFORMS = [((70, 52, 36), (100, 170, 80)), ((64, 30, 26), (200, 90, 40)), ((80, 130, 180), (225, 245, 255))]

# ---------- 37) اختيار اللغة + اسم اللعبة + إعدادات التطبيق ----------
DEFAULT_UPGRADES.update({"lang": 0})
if "ANDROID_PRIVATE" in os.environ:   # نسخة التطبيق: حفظ دائم وبدون وضع المطور
    SAVE_PATH = os.path.join(os.environ["ANDROID_PRIVATE"], "upgrades_save.json")
    TITLE_RECT = pygame.Rect(-900, -900, 1, 1)

def _zip(ar, en):
    return dict(zip(ar, en.split("|")))

EN = {}
def _chap(ar_list, en_list):
    for ar, en in zip(ar_list, en_list):
        for line, text in zip(ar.split("|"), en.split("|")):
            EN[line.split(":", 1)[1]] = text

_chap(CHAPTERS[0], [
 "In a small village between the mountains lived a young knight|My son, the army of darkness attacked tonight|They burned our homes and took Princess Nour|I will not sleep until she is home|Take your father's dagger and be brave",
 "Beyond the forest the knight found the princess's ring|She is leaving me a trail",
 "I am the mountain smith and I heard your story|Take my hammer, it strikes all around it|I will return it after victory",
 "From an empty keep a voice called him|Hold on, princess, I am close",
 "I am an old guard the Dark King betrayed|This axe was forged for heroes|I promise I will make it home",
 "The gates of the dark throne finally opened|All those I defeated were guarding this door"])
_chap(F_CHAPTERS[0], [
 "Wake up, Layan, dark soldiers are in the village|Where is my brother Sami?|They took him and the children to the forest|I have my mother's dagger and I will bring them back|The road is dangerous, my child|Waiting is more dangerous",
 "On a broken branch Layan found her brother's toy|He is alive and I am close",
 "I am the weaponsmith, your mother was my friend|This was her hammer|She will be proud of me",
 "Layan heard singing from the castle|That is our song, Sami is calling me",
 "I served the Dark King by force and I want to make amends|Take this axe|Go back to your family, I will finish it",
 "Behind the last door were all the village children|No one leaves here alone"])
_chap(CHAPTERS[1], [
 "The princess returned and the village held a wedding|But the fire mountain woke and took our sage|He taught me to read, I will not abandon him",
 "This is the sage's staff on the hot rocks|So he passed this way",
 "I am a miner and fire scorpions trapped me|Stay behind me, I will clear the way",
 "The bridges fell into the river of lava|I will jump across the floating rocks",
 "The sage is a prisoner of the scorpion queen|Now I know where to go",
 "A black palace rose inside the crater|Wait for me, teacher"])
_chap(F_CHAPTERS[1], [
 "The fire mountain woke and its smoke made the children ill|Their cure is a flower in the heart of the volcano|I will bring it before the full moon",
 "The heat burns my feet but not my promise",
 "I am a shepherd, I lost my sheep among fire scorpions|Stay behind me, auntie",
 "A river of lava blocks the road|The floating rocks are my bridge",
 "The scorpion queen hides the flower|Then I will knock on her door",
 "The flower glowed through the smoke|Wait for me, little ones"])
_chap(CHAPTERS[2], [
 "The knight returned and found the village white|An ice curse has frozen our people|Its key is on the far mountain top|I saved you twice and I will again",
 "Even the trees froze here|The curse is stronger than I thought",
 "I am a girl who escaped the curse|Take my cloak and wait by the fire",
 "In a snow cave he saw his father's mark on the wall|My father tried to break the curse before me",
 "The ice witch once guarded the village|Maybe I can save her too",
 "On the summit all his old enemies gathered|This fight is for my home"])
_chap(F_CHAPTERS[2], [
 "Layan returned with the cure and found the village white|Your mother froze last, waiting for you|I will melt this ice with my heart if I must",
 "Even the birds stopped in the air",
 "I am a young witch who knows the curse|Guide me and I will protect you",
 "She saw herself crying in the ice|Fear visits me but does not lead me",
 "The snow queen lost her sister and froze her heart|Maybe she needs someone to listen",
 "On the summit Layan stood alone before them all|For my mother and my village"])

def _pairs(ar_pairs, en_pairs):
    for ar, en in zip(ar_pairs, en_pairs):
        for a, e in zip(ar.split("|"), en.split("/")):
            EN[a] = e

_pairs(BOSS_LINES, """Who is this little one?/Small, but I do not run|I burned your village myself/Today you pay|No one crosses my cave/Then I will be the first|Your sword does not scare me/You have not tried it yet|Go back before you regret it/Leaving my people is the regret|Frost and fire obey me/My heart neither freezes nor burns|You killed my companions/They started the war|My graveyard awaits you/Let it wait|My crystals will trap you/I will break them one by one|These are my walls/Walls fall|You came farther than I thought/And I will go farther|The swamp swallowed knights before you/It will not swallow me|The sand will bury you/I know how to rise|Freeze where you stand/My mother's prayer keeps me warm|Only ash remains for you/From ash we build again|My temple is not for strangers/Return what you stole|Lightning obeys me/Let it strike if it can|How many falls before you give up?/I always rise once more|The stars will see your death/They will see my promise|I am the last guard of the dragon/Then the road beyond you is open|The jungle shows no mercy/Nor do I to tyrants|Heroes' bones decorate my throne/Mine are not for decoration|Walk into the fire if you dare/I did when my house burned|The mountain is mine/And the village is mine|At night no one will help you/My people pray for me now|My venom has no cure/You will not touch me|My voice is like thunder/Thunder does not kill|I am your dark shadow/Shadows vanish in light|The void will erase your name/My village remembers it|I gathered everyone's power/I gathered my village's courage""".split("|"))
_pairs(F_BOSS, """A girl all alone?/Alone is enough|Where do you think you are going?/Where you hide my people|Your dagger makes me laugh/Laugh while you can|Cry and go home/I cried yesterday, today I fight|No one will hear you scream/I will not scream, I will win|My fire will melt your will/My will is older than your fire|Knights fell before you/They had no reason like mine|My graveyard is wide/Keep it for yourself|The mirrors will trap you/I will break them|The walls will not open for you/I will open them myself|Who taught you to fight?/My mother and hard days|The swamp is hungry/Let it wait|The sand is your grave/It will see me stand|Your hands are shaking/From the cold, not from you|Your home is ash/Homes can be rebuilt|Strangers may not enter my temple/Nor may thieves live in it|My lightning never misses/I never stand still|Surrender and I will forgive you/Tyrants should ask forgiveness|Your star has set/It has not even risen|The dragon is my master/Tell him I am coming|My branches will bind you/I will cut them one by one|Your bones will complete my collection/It will stay incomplete|Lava under your feet/Courage above it|My snow has no mercy/I ask for none|The night is mine/The dawn is mine|One drop of venom is enough/If you can reach me|My thunder deafens/My brother's voice is louder|I know your secrets/You do not know my courage|You will be lost in the void/My village is my guide|We all gathered against you/My people's prayers are with me""".split("|"))
for m in TALK:
    parts_en = {
        1: ("You entered the land of fire|The lava knows your name now|My heat melts iron|I heard your steps on the rocks|My mountain hates guests|The smoke scares you, does it not?|All who crossed the bridge burned|My sting is a burning coal|A boiling sea lies under your feet|You are harder than stone",
            "and you will not leave it|and your ashes will mark the spot|so run while you can",
            "I came and will not leave alone|Fire cannot stop a promise|I will cross even on embers|Save your words for later|I came to take what is mine|Smoke fades, truth remains|Then I will be the first to survive|I have felt worse than your sting|And the sky is above me|Stone stands against fire"),
        2: ("You dare walk on my snow|Your breath freezes before me|This mountain has been silent for ages|My heart of ice never softens|The storm is my servant|Snow erases every track|Many slept here and never woke|My cold breaks swords|The summit is not for humans|Your little warmth annoys me",
            "and you will be a statue in my palace|and no one will remember you|so turn back before night",
            "The warmth within me is stronger|My breath says I am alive|I will wake this mountain|Even ice melts with patience|Storms pass, I remain|My path lives in my people's hearts|I did not come to sleep|My will does not break|I will reach the top step by step|Then wait until you see its fire"),
    }[m]
    for ar_part, en_part in zip(TALK[m], parts_en):
        EN.update(_zip(ar_part.split("|"), en_part))
    ar_open, ar_tail = TALK[m][0].split("|"), TALK[m][1].split("|")
    en_open, en_tail = parts_en[0].split("|"), parts_en[1].split("|")
    for o, eo in zip(ar_open, en_open):
        for t, et in zip(ar_tail, en_tail):
            EN[f"{o} {t}"] = f"{eo} {et}"
EN.update(_zip([a for n in (2, 3) for pair in WAVES_SAY[n] for a in pair],
    "It is not over! This is my second power|Good, I am not tired yet|You woke my rage|Rage cannot beat courage|Now the fight begins|Then let us finish it|I am stronger than before|And I know your moves now|This is my last wave, no mercy|It is the last I will take from you|I will unleash everything|I will not step back|No one saw this form and lived|I will be the first to tell it"))
for n in (2, 3):
    pass
EN.update(_zip([t for _, t in TOUR],
    "Arrows move left and right|This button jumps|This throws your weapon|Dash to escape danger|Pause the game here|Your health, protect it|The cave: monsters and a prize"))
EN.update(_zip([t for _, t in BOOK],
    "Goblin: runs at you, jump over or throw from afar|Bat: dives from above, move before it arrives|Ghost: throws fire, jump over it|Spider: drops on its thread, wait until it climbs|Boss: the ! mark means an attack is coming"))
EN.update(_zip([w[0] for w in ARSENAL], "Dagger|Sword|Hammer|Spear|Axe"))
EN.update(_zip(SKIN_AR, "Classic|Emerald|Shadow|Inferno|Royal|Rose|Ocean|Star|Jasmine|Spring|Moon|Flame|Princess|Pearl|Forest|Violet"))
EN.update(_zip([x[2] for x in MISSIONS], "Defeat {} monsters|Collect {} coins|Finish {} levels unhurt"))
EN.update(_zip(["إلى أين ذهبوا", "استيقظ أيها الفارس القرية تحترق", "انكسر الظلام وعاد الفارس إلى قريته", "انكسر الظلام وعادت ليان إلى حضن قريتها",
                "جنود الظلام وقد خطفوا الأميرة نور", "ستحكي الأجيال قصتك", "صرت حكاية نرويها لبناتنا", "لن أعود إلا وهي معي", "من فعل هذا يا عم", "نحو الغابة خذ خنجر أبيك وكن شجاعا"],
    "Where did they go?|Wake up, knight, the village is burning|The darkness broke and the knight came home|The darkness broke and Layan came home|Dark soldiers took Princess Nour|Generations will tell your story|You are a tale we will tell our daughters|I will not return without her|Who did this?|To the forest. Take your father's dagger and be brave"))
# جمل تظهر داخل نصوص مركبة (الأطول أولاً)
UI_EN = [
    ("مقفل: أنه العالم السابق", "Finish previous world"), ("أحسنت! اكتملت المرحلة", "Stage clear!"), ("فيك تغيره بأي وقت من زر البطل", "Change it any time with the Hero button"),
    ("صندوق: +300 وصحة كاملة", "Chest: +300 and full health"), ("اضرب الصندوق بسلاحك", "Hit the chest with your weapon"), ("البطل: أنثى", "Hero: Female"), ("البطل: ذكر", "Hero: Male"),
    ("اضغط للاستلام", "Tap to claim"), ("المكافأة اليومية", "Daily reward"), ("الجوائز اليومية", "Daily rewards"), ("مبروك! اختر هديتك", "Choose your gift"),
    ("شكل بطل جديد", "New hero look"), ("سلاح جديد", "New weapon"), ("مهمة مكتملة!", "Mission complete!"), ("هدية المراحل", "Stage gift"), ("تم حفظ مكانك", "Checkpoint saved"),
    ("تنزل إلى الكهف...", "Down into the cave..."), ("الجودة: منخفضة", "Quality: Low"), ("الجودة: عالية", "Quality: High"), ("دليل الوحوش", "Monster guide"),
    ("ادخل البوابة", "Enter the portal"), ("وضع المطور", "Developer mode"), ("اختر بطلك", "Choose your hero"), ("مغامرة الفارس", "Knight of Light"),
    ("الأسلحة", "Weapons"), ("الأبطال", "Heroes"), ("المهام", "Missions"), ("النقاط", "Points"), ("مستخدم", "In use"), ("استخدم", "Use"), ("الفارس", "Knight"), ("البطلة", "Heroine"),
    ("الزعيم", "Boss"), ("القروي", "Villager"), ("الراوي", "Narrator"), ("اليوم ", "Day "), (" من ", " of "), ("نقطة", "pts"), ("ضربة!", "Hit!"), ("صد!", "Block!"), ("زلزال!", "Quake!"),
    ("أنثى", "Female"), ("ذكر", "Male"), ("صحة", "HP"),
]

def is_en():
    return (_S["bank"] or {}).get("lang") == 2

def translate(text):
    if text in EN:
        return EN[text]
    for _, _, template, _, _ in MISSIONS:
        m = re.fullmatch(template.replace("{}", r"(\d+)"), text)
        if m:
            return EN[template].format(m[1])
    for ar, en in UI_EN:
        text = text.replace(ar, en)
    for ar, en in EN.items():
        if len(ar) < 14 and ar in text:
            text = text.replace(ar, en)
    return text

_render37 = ArFont.render
def _lang_render(self, text, aa, color, *bg):
    if not is_en():
        return _render37(self, text.replace("مغامرة الفارس", "فارس النور"), aa, color, *bg)
    text = translate(text)
    if re.search("[\u0600-\u06FF]", text):   # نص بلا ترجمة
        return _render37(self, text, aa, color, *bg)
    return self.base.render(text.replace("⇄", "").strip(), aa, color, *bg)
ArFont.render = _lang_render

# --- شاشة اختيار اللغة قبل اختيار البطل ---
LANG_RECTS = [pygame.Rect(230, 170, 230, 120), pygame.Rect(500, 170, 230, 120)]
BTN_LANG = pygame.Rect(BASE_WIDTH - 150, 16, 134, 44)

def set_lang(n):
    _S["bank"]["lang"] = n
    save_data(_S["bank"])

_click37 = _click
def _click(pos):
    if _S["bank"] and not _S["bank"].get("lang"):
        for i, rect in enumerate(LANG_RECTS):
            if rect.collidepoint(pos):
                set_lang(i + 1)
        return True
    if not G["pick"] and not _S["open"] and not G.get("page") and not G.get("gift") and BTN_LANG.collidepoint(pos):
        set_lang(3 - _S["bank"]["lang"])
        return True
    return _click37(pos)

_touch37 = draw_touch_button
def draw_touch_button(surface, rect, label, font, *a, **k):
    _touch37(surface, rect, label, font, *a, **k)
    if not (_S["menu"] and rect == BTN_SHOP_OPEN and not _S["open"] and _S["bank"]):
        return
    if not _S["bank"].get("lang"):
        surface.fill((8, 8, 20))
        for i, (card, name) in enumerate(zip(LANG_RECTS, ("العربية", "English"))):
            pygame.draw.rect(surface, (28, 56, 104), card, border_radius=20)
            pygame.draw.rect(surface, GOLD, card, 4, border_radius=20)
            f = load_font(34, True)
            img = _render37(f, name, True, WHITE) if i == 0 else f.base.render(name, True, WHITE)
            surface.blit(img, img.get_rect(center=card.center))
        img = load_font(30, True).base.render("Choose your language", True, GOLD)
        surface.blit(img, img.get_rect(center=(480, 100)))
    elif not G["pick"] and not G.get("page") and not G.get("gift"):
        pygame.draw.rect(surface, (30, 30, 50), BTN_LANG, border_radius=12)
        pygame.draw.rect(surface, GOLD, BTN_LANG, 2, border_radius=12)
        f = load_font(20, True)
        img = _render37(f, "العربية", True, WHITE) if is_en() else f.base.render("English", True, WHITE)
        surface.blit(img, img.get_rect(center=BTN_LANG.center))

# ---------- 38) شلال الجليد + كهف أرض الحمم + سرعة ثابتة قصوى ----------
# سرعة الحركة = آخر تطويرة دائماً، وتُحذف من المتجر مع إرجاع نقاطها
UPGRADE_DEFS = [u for u in UPGRADE_DEFS if u[0] != "spd"]
_load38 = load_save_data
def load_save_data():
    d = _load38()
    if d.get("spd"):
        d["bank_score"] += sum(900 + 650 * i for i in range(d["spd"]))
        d["spd"] = 0
        save_data(d)
    return d

_speed38 = Player.__init__
def _fast_hero(self, upgrades):
    _speed38(self, upgrades)
    self.move_speed = 6.5 + 5 * 0.55
Player.__init__ = _fast_hero

_build38 = build_level
def build_level(level_num):
    out = _build38(level_num)
    coins, gy = out[3], out[7]
    if G["mode"] == 1 and not any(isinstance(c, Burrow) for c in coins):
        coins.add(Burrow(3420, gy))   # كهف أرض الحمم كان يُحذف مع نهر الحمم
        TRAPS[:] = [t for t in TRAPS if isinstance(t, LavaPool) or abs(t.rect.centerx - 3420) > 170]
    if G["mode"] == 2:                # الجليد: شلال واحد فقط
        falls = [t for t in TRAPS if isinstance(t, LavaFall)]
        TRAPS[:] = [t for t in TRAPS if t not in falls[1:]]
    return out

# لمس الشلال وهو نازل يحرق، سواء كنت تحته أو مشيت إليه
_burn38 = Player.update
def _touch_burns(self, platforms, *a, **k):
    _burn38(self, platforms, *a, **k)
    if G.get("cave") or G.get("entering"):
        return
    for t in TRAPS:
        if isinstance(t, LavaFall) and t.is_active and self.rect.inflate(24, 0).colliderect(t.rect):
            G["hit_from"] = G["threat"] = t.rect.centerx
            if self.dash_timer > 0:   # الاندفاع لا يحمي من الحمم
                self.dash_timer = self.invulnerable_frames = 0
            if self.rect.centerx < t.rect.centerx:
                self.rect.right = t.rect.left - 20
            else:
                self.rect.left = t.rect.right + 20
            self.take_damage()
Player.update = _touch_burns

if __name__ == "__main__":
    asyncio.run(main())
