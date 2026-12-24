import datetime
import io
import json
import math
import os
import random
import struct
import subprocess
import sys
import wave

# 打包后的 exe 用 “--pick 目录 输出文件” 重新启动自己，只弹出文件选择框
if len(sys.argv) == 4 and sys.argv[1] == "--pick":
  import tkinter
  from tkinter import filedialog

  root = tkinter.Tk()
  root.withdraw()
  root.attributes("-topmost", True)
  chosen = filedialog.askopenfilename(
      initialdir=sys.argv[2], filetypes=[("复盘文件", "*.json")])
  with open(sys.argv[3], "w", encoding="utf-8") as out:
    out.write(chosen or "")
  sys.exit()

import tempfile
import pygame

IS_ANDROID = "ANDROID_ARGUMENT" in os.environ
FROZEN = getattr(sys, "frozen", False)
RES_DIR = os.path.dirname(os.path.abspath(__file__))
if IS_ANDROID:
  from jnius import autoclass

  activity = autoclass("org.kivy.android.PythonActivity").mActivity
  DATA_DIR = activity.getExternalFilesDir(None).getAbsolutePath()
elif FROZEN:
  DATA_DIR = os.path.dirname(sys.executable)  # 存档放在 exe 旁边
else:
  DATA_DIR = RES_DIR

pygame.init()
try:
  pygame.mixer.init(frequency=22050, size=-16, channels=1)
  AUDIO_ENABLED = True
except Exception:
  AUDIO_ENABLED = False

SETTINGS_FILE = os.path.join(DATA_DIR, "junqi_settings.json")

# ================= 颜色与紧凑尺寸配置 =================
SCREEN_W, SCREEN_H = 740, 662
BG_COLOR = (78, 82, 48)
PANEL_BG = (76, 82, 48)
PANEL_BORDER = (165, 178, 118)
ROAD_COLOR = (130, 145, 80)
RAIL_OUTER = (110, 150, 190)
RAIL_INNER = (225, 238, 252)
CAMP_BORDER = (160, 125, 70)
CAMP_BG = (80, 84, 50)
TEXT_WHITE = (255, 255, 255)
TEXT_MUTED = (218, 224, 196)
SELECT_COLOR = (255, 230, 0)
START_ICON_COLOR = (80, 240, 140)
END_ICON_COLOR = (80, 215, 255)
EXPLOSION_COLOR = (255, 75, 35)

FACTION_COLORS = {
    0: (148, 70, 185),  # 紫 (下/己方)
    1: (100, 165, 20),  # 绿 (右)
    2: (40, 105, 165),  # 蓝 (上/盟友)
    3: (215, 105, 10),  # 橙 (左)
}
FACTION_NAMES = {0: "紫方", 1: "绿方", 2: "蓝方", 3: "橙方"}

GRID_SIZE = 38
BOARD_SPAN = 16 * GRID_SIZE
OFFSET_X = (SCREEN_W - BOARD_SPAN) // 2
OFFSET_Y = 26
PIECE_W, PIECE_H = 39, 26
SIDE_W, SIDE_H = 29, 36  # 左右两家的竖放棋子

RANKS = {
    "司令": 9,
    "军长": 8,
    "师长": 7,
    "旅长": 6,
    "团长": 5,
    "营长": 4,
    "连长": 3,
    "排长": 2,
    "工兵": 1,
    "地雷": 10,
    "炸弹": 11,
    "军旗": 0,
}

SCORE_RANK_TIERS = [
    (6000, "司令"),
    (3500, "军长"),
    (2000, "师长"),
    (1100, "旅长"),
    (600, "团长"),
    (300, "营长"),
    (120, "连长"),
    (40, "排长"),
    (11, "小兵"),
]

DEFAULT_BOTTOM_LAYOUT = [
    ["师长", "连长", "营长", "团长", "排长"],
    ["炸弹", None, "工兵", None, "司令"],
    ["军长", "炸弹", None, "工兵", "团长"],
    ["旅长", None, "营长", None, "连长"],
    ["排长", "师长", "旅长", "工兵", "地雷"],
    ["地雷", "军旗", "地雷", "排长", "连长"],
]

# 网上公开的四国军棋阵型（共20套，均已通过子数与摆放规则校验）
# 主要来源：gameabc.com/news/201704/3389.html、haoccd.com/news/51552.html
# 每行从前线到底线，行营不写
LAYOUT_BOOKS = [
    "师兵连排师|旅连炸|炸营团旅|军兵连|司兵营雷排|团排雷旗雷",  # 双喜临门
    "连旅司兵团|师炸军|团排连兵|排营营|雷雷连师炸|雷旗旅排兵",  # 午夜风铃
    "连司军兵师|师连旅|团炸炸团|营排营|旅兵兵排雷|雷旗雷排连",  # 飞花逐月
    "师兵连旅师|团连炸|团营炸营|司兵连|军兵旅雷排|排排雷旗雷",  # 飘香一剑
    "师兵军排营|团兵旅|师炸连司|炸排连|营雷连雷团|旅旗雷排兵",  # 于无声处
    "军兵兵排团|司连排|师排炸师|团连营|旅炸旅连雷|兵雷营旗雷",  # 河东狮吼
    "营兵团排连|师兵司|旅连军排|连兵团|炸旅师营雷|炸排雷旗雷",  # 乌龙摆尾
    "团排军兵司|连兵团|师炸兵连|排连旅|雷营师炸旅|雷旗雷排营",  # 三节阵
    "团兵旅师连|营兵军|司兵炸师|排炸团|营旅连雷连|排排雷旗雷",  # 狼来了
    "连排兵兵团|师连司|团营营师|炸兵旅|军连旅雷炸|雷旗雷排排",  # 雾山重剑
    "师连团营师|炸兵炸|司旅兵连|连营团|军排旅兵雷|雷旗雷排排",  # 灵活阵
    "师军兵连团|团兵连|炸旅旅连|炸师排|司营雷营雷|兵雷排旗排",  # 降龙阵
    "师兵司连旅|团兵营|排连炸军|炸营连|排师雷兵旅|雷旗雷排团",  # 四暗甲
    "团排兵旅排|炸军师|司连兵炸|师连连|营雷旅雷营|雷旗兵排团",  # 双明阵
    "旅兵排连师|连兵师|军炸炸司|团营连|雷雷营兵旅|排旗雷排团",  # 四暗乙
    "军司兵兵旅|师兵炸|炸营团旅|师连团|连连排雷营|排排雷旗雷",  # 问答甲
    "营连司兵营|军兵师|师连连炸|炸兵团|雷旅旅雷雷|排旗团排排",  # 问答乙
    "排军旅兵团|师兵炸|连连旅师|营连兵|雷营雷雷炸|司旗排排团",  # 均衡阵
    "司兵团连师|团旅炸|师兵排炸|排连连|雷雷营兵军|雷旗营排旅",  # 双明乙
    "营师军兵旅|排炸团|师炸连司|兵连排|旅雷连团兵|雷旗雷排营",  # 自荐阵
]
PIECE_ALIAS = {n[0]: n for n in RANKS}
PIECE_ALIAS.update({"兵": "工兵", "旗": "军旗", "雷": "地雷"})
PIECE_ALIAS["军"] = "军长"
CAMPS = {(1, 1), (1, 3), (2, 2), (3, 1), (3, 3)}


def book_layout(text, mirror=False):
  """把棋谱字符串展开成 6x5 布阵表"""
  rows = []
  for r, line in enumerate(text.split("|")):
    chars = iter(line)
    row = [None if (r, c) in CAMPS else PIECE_ALIAS[next(chars)] for c in range(5)]
    rows.append(row[::-1] if mirror else row)
  return rows


ARC_RAIL_PAIRS = {
    frozenset({(6, 5), (5, 6)}),
    frozenset({(10, 5), (11, 6)}),
    frozenset({(6, 11), (5, 10)}),
    frozenset({(10, 11), (11, 10)}),
}

ARC_EXIT_DIRS = {
    ((6, 5), (5, 6)): (0, 1),
    ((5, 6), (6, 5)): (1, 0),
    ((10, 5), (11, 6)): (0, 1),
    ((11, 6), (10, 5)): (-1, 0),
    ((6, 11), (5, 10)): (0, -1),
    ((5, 10), (6, 11)): (1, 0),
    ((10, 11), (11, 10)): (0, -1),
    ((11, 10), (10, 11)): (-1, 0),
}


def score_to_rank(score):
  if score <= 10:
    return "小兵"
  if score >= 6000:
    return "司令"
  for threshold, rank in SCORE_RANK_TIERS:
    if score >= threshold:
      return rank
  return "小兵"


def get_font(size):
  if IS_ANDROID:  # 安卓系统字体按名字找不到，使用随包字体
    return pygame.font.Font(os.path.join(RES_DIR, "font.ttc"), size)
  for name in [
      "microsoftyahei",
      "simhei",
      "pingfangsc",
      "stheiti",
      "wenquanyimicrohei",
  ]:
    font = pygame.font.SysFont(name, size, bold=True)
    if font:
      return font
  return pygame.font.Font(None, size)


FONT_PIECE = get_font(13)
FONT_UI = get_font(14)
FONT_PANEL = get_font(14)
FONT_SMALL = get_font(12)


# ================= 纯代码音效合成 =================
def synth_tone(freq, duration_ms, wave_type="sine", volume=0.25, sweep_to=None):
  if not AUDIO_ENABLED:
    return None
  sr = 22050
  n = max(1, int(sr * duration_ms / 1000.0))
  buf = io.BytesIO()
  with wave.open(buf, "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(sr)
    frames = bytearray()
    phase = 0.0
    for i in range(n):
      t = i / n
      f = freq if sweep_to is None else freq + (sweep_to - freq) * t
      phase += 2.0 * math.pi * f / sr
      if wave_type == "square":
        val = 1.0 if math.sin(phase) >= 0 else -1.0
      elif wave_type == "noise":
        val = random.uniform(-1.0, 1.0)
      else:
        val = math.sin(phase)
      env = 1.0 - t
      sample = int(max(-1.0, min(1.0, val * env * volume)) * 32767)
      frames += struct.pack("<h", sample)
    wf.writeframes(bytes(frames))
  buf.seek(0)
  try:
    return pygame.mixer.Sound(file=buf)
  except Exception:
    return None


class SoundFX:

  def __init__(self):
    self.muted = False
    self.sounds = {
        "select": synth_tone(660, 55, "sine", 0.18),
        "move": synth_tone(380, 80, "sine", 0.2),
        "capture": synth_tone(520, 130, "square", 0.16, sweep_to=260),
        "explode": synth_tone(140, 320, "noise", 0.35, sweep_to=45),
        "promote": synth_tone(587, 220, "sine", 0.25, sweep_to=988),
        "win": synth_tone(784, 380, "sine", 0.28, sweep_to=1046),
    }

  def play(self, key):
    if not AUDIO_ENABLED or self.muted:
      return
    snd = self.sounds.get(key)
    if snd:
      try:
        snd.play()
      except Exception:
        pass


# ================= 数据结构 =================
class BoardNode:

  def __init__(self, gx, gy, node_type="normal", owner=-1):
    self.gx = gx
    self.gy = gy
    self.node_type = node_type
    self.owner = owner
    self.is_rail = False
    self.adj = []
    self.rail_adj = []
    self.piece = None

  @property
  def coord(self):
    return (self.gx, self.gy)

  @property
  def pixel_pos(self):
    return (OFFSET_X + self.gx * GRID_SIZE, OFFSET_Y + self.gy * GRID_SIZE)


class Piece:

  def __init__(self, name, faction):
    self.name = name
    self.faction = faction
    self.rank = RANKS[name]
    self.alive = True


class ExplosionMarker:

  def __init__(self, pos, start_ms, duration_ms=950):
    self.pos = pos
    self.start_ms = start_ms
    self.duration_ms = duration_ms


# ================= 主游戏类 =================
class JunqiGame:

  def __init__(self):
    flags = pygame.SCALED | pygame.FULLSCREEN if IS_ANDROID else 0
    self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags)
    pygame.display.set_caption("四国军棋 - QQ规则复刻版")
    self.clock = pygame.time.Clock()
    self.sfx = SoundFX()

    self.settings = self.load_settings()
    self.ai_delay_sec = float(self.settings.get("ai_delay_sec", 5.0))
    self.player_scores = {
        int(k): int(v)
        for k, v in self.settings.get(
            "player_scores", {"0": 0, "1": 0, "2": 0, "3": 0}
        ).items()
    }
    self.custom_layout = self.settings.get(
        "custom_layout", [row[:] for row in DEFAULT_BOTTOM_LAYOUT]
    )
    self.sfx.muted = bool(self.settings.get("muted", False))

    self.reset_game(keep_setup_phase=True)
    self.compute_layout()

  def compute_layout(self):
    """按棋盘十字形的四个空角自动对齐按钮与面板（紧凑排列，不遮挡棋子）"""
    half_w, half_h = PIECE_W // 2, PIECE_H // 2
    pts = [n.pixel_pos for n in self.nodes.values()]
    # 上下两臂的左右边界、左右两臂的上下边界
    vert = [n.pixel_pos[0] for n in self.nodes.values() if n.gy < 6]
    horiz = [n.pixel_pos[1] for n in self.nodes.values() if n.gx < 6]
    arm_left = min(vert) - half_w
    arm_right = max(vert) + half_w + 1
    arm_top = min(horiz) - SIDE_H // 2
    arm_bottom = max(horiz) + SIDE_H // 2 + 1
    board_top = min(y for _, y in pts) - half_h
    board_bottom = max(y for _, y in pts) + half_h + 1

    margin = 10  # 与棋盘的水平间距
    gap = 6      # 按钮之间的间距
    top_h = arm_top - (PIECE_H // 2 - 1) - board_top
    bottom_y = arm_bottom + (PIECE_H // 2 - 1)
    bottom_h = board_bottom - bottom_y
    panel_w = 230
    right_x = arm_right + margin
    block_right = arm_left - margin

    # 左上角：2x2 小按钮 + 导出复盘 + 状态提示，整体右对齐贴着蓝方
    bw, bh = 84, 30
    block_w = bw * 2 + gap
    x0 = block_right - block_w
    x1 = x0 + bw + gap
    y0 = board_top
    y1 = y0 + bh + gap
    y2 = y1 + bh + gap
    y3 = y2 + bh + gap
    self.btn_auto = pygame.Rect(x0, y0, bw, bh)
    self.btn_pause = pygame.Rect(x1, y0, bw, bh)
    self.btn_mute = pygame.Rect(x0, y1, bw, bh)
    self.btn_reset = pygame.Rect(x1, y1, bw, bh)
    self.btn_export = pygame.Rect(x0, y2, bw, bh)
    self.btn_load = pygame.Rect(x1, y2, bw, bh)
    self.btn_open_folder = pygame.Rect(x0, y3, block_w, bh)
    status_w = 216
    self.status_rect = pygame.Rect(
        block_right - status_w, y3, status_w, board_top + top_h - y3
    )
    # 导出后要在上方放“打开文件夹”，状态框相应下移
    y4 = y3 + bh + gap
    self.status_rect_low = pygame.Rect(
        block_right - status_w, y4, status_w, board_top + top_h - y4
    )

    # 右上 / 右下 / 左下三个角
    self.panel_top_right = pygame.Rect(right_x, board_top, panel_w, top_h)
    self.panel_bottom_right = pygame.Rect(right_x, bottom_y, panel_w, bottom_h)
    self.panel_bottom_left = pygame.Rect(
        block_right - panel_w, bottom_y, panel_w, bottom_h
    )

    # 复盘控制（占用右下角面板）
    bx, by = right_x + 10, bottom_y
    self.replay_bar = pygame.Rect(bx, by + 60, panel_w - 20, 10)
    steps = [("|<", "first"), ("-10", -10), ("<", -1),
             (">", 1), ("+10", 10), (">|", "last")]
    self.replay_buttons = [
        (pygame.Rect(bx + i * 36, by + 80, 30, 30), label, action)
        for i, (label, action) in enumerate(steps)
    ]
    self.replay_buttons += [
        (pygame.Rect(bx, by + 118, panel_w - 20, 32), "自动播放", "play"),
        (pygame.Rect(bx, by + 156, panel_w - 20, 30), "退出复盘", "exit"),
    ]

    # 右下角内部控件流式对齐
    pad = 10
    inner_w = panel_w - pad * 2
    row_y = self.panel_bottom_right.y + 62
    btn_sq = 28
    self.btn_delay_minus = pygame.Rect(right_x + pad, row_y, btn_sq, btn_sq)
    self.btn_delay_plus = pygame.Rect(
        right_x + panel_w - pad - btn_sq, row_y, btn_sq, btn_sq
    )
    self.delay_val_rect = pygame.Rect(
        self.btn_delay_minus.right + 5,
        row_y,
        inner_w - (btn_sq + 5) * 2,
        btn_sq,
    )
    self.btn_start_match = pygame.Rect(right_x + pad, row_y + 38, inner_w, 34)
    self.btn_reset_layout = pygame.Rect(right_x + pad, row_y + 80, inner_w, 30)

  def draw_status_box(self):
    """状态提示框：文字按宽度自动换行并居中"""
    box = self.status_rect_low if self.last_export else self.status_rect
    self.draw_panel(box)

    lines, line = [], ""
    for ch in self.message:
      if line and FONT_UI.size(line + ch)[0] > box.width - 16:
        lines.append(line)
        line = ch
      else:
        line += ch
    lines.append(line)

    line_h = FONT_UI.get_linesize()
    lines = lines[: max(1, (box.height - 8) // line_h)]
    y = box.centery - line_h * len(lines) // 2
    for text in lines:
      surf = FONT_UI.render(text, True, (245, 245, 205))
      self.screen.blit(surf, surf.get_rect(midtop=(box.centerx, y)))
      y += line_h

  def load_settings(self):
    if not os.path.exists(SETTINGS_FILE):
      return {}
    try:
      with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
      if isinstance(data, dict):
        return data
    except Exception:
      pass
    return {}

  def save_settings(self):
    payload = {
        "ai_delay_sec": round(self.ai_delay_sec, 2),
        "player_scores": {str(k): int(v) for k, v in self.player_scores.items()},
        "custom_layout": self.custom_layout,
        "muted": self.sfx.muted,
    }
    try:
      with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception:
      pass

  def reset_game(self, keep_setup_phase=False):
    self.last_export = None
    self.replay = None
    self.frames = []
    self.frame_board = {}
    self.nodes = {}
    self.factions_alive = {0: True, 1: True, 2: True, 3: True}
    self.replay_records = []
    self.step_events = []
    self.step_counter = 0

    self.turn = 0
    self.selected_node = None
    self.valid_moves = set()

    self.setup_phase = keep_setup_phase
    self.auto_all = False
    self.paused = False
    self.player_takeover = False
    self.match_settled = False

    self.last_start_pos = None
    self.last_end_pos = None
    self.explosions = []

    self.message = (
        "布阵：点紫方棋子调位，点【开始对局】"
        if self.setup_phase
        else "对局开始"
    )
    self.game_over = False
    self.ai_timer = pygame.time.get_ticks()

    self.build_board()
    self.setup_pieces()

  def add_node(self, gx, gy, node_type="normal", owner=-1, is_rail=False):
    node = BoardNode(gx, gy, node_type, owner)
    node.is_rail = is_rail
    self.nodes[(gx, gy)] = node
    return node

  def connect_road(self, p1, p2):
    if p1 in self.nodes and p2 in self.nodes:
      n1, n2 = self.nodes[p1], self.nodes[p2]
      if n2 not in n1.adj:
        n1.adj.append(n2)
      if n1 not in n2.adj:
        n2.adj.append(n1)

  def connect_rail(self, p1, p2):
    if p1 in self.nodes and p2 in self.nodes:
      n1, n2 = self.nodes[p1], self.nodes[p2]
      if n2 not in n1.rail_adj:
        n1.rail_adj.append(n2)
      if n1 not in n2.rail_adj:
        n2.rail_adj.append(n1)
      self.connect_road(p1, p2)

  def build_board(self):
    mid_coords = [6, 8, 10]
    for x in mid_coords:
      for y in mid_coords:
        self.add_node(x, y, "normal", -1, is_rail=True)
    for i in range(3):
      for j in range(2):
        self.connect_rail(
            (mid_coords[i], mid_coords[j]), (mid_coords[i], mid_coords[j + 1])
        )
        self.connect_rail(
            (mid_coords[j], mid_coords[i]), (mid_coords[j + 1], mid_coords[i])
        )

    for faction in range(4):
      local_to_global = {}
      for r in range(6):
        for c in range(5):
          gx, gy = self.get_global_coord(faction, r, c)
          if (r, c) in [(1, 1), (1, 3), (2, 2), (3, 1), (3, 3)]:
            ntype = "camp"
          elif (r, c) in [(5, 1), (5, 3)]:
            ntype = "hq"
          else:
            ntype = "normal"
          is_rail = (r in [0, 4]) or (c in [0, 4] and r < 5)
          self.add_node(gx, gy, ntype, faction, is_rail)
          local_to_global[(r, c)] = (gx, gy)

      for r in range(6):
        for c in range(5):
          p = local_to_global[(r, c)]
          if c < 4:
            p_right = local_to_global[(r, c + 1)]
            if r in [0, 4]:
              self.connect_rail(p, p_right)
            else:
              self.connect_road(p, p_right)
          if r < 5:
            p_down = local_to_global[(r + 1, c)]
            if c in [0, 4] and r < 4:
              self.connect_rail(p, p_down)
            else:
              self.connect_road(p, p_down)

      camps = [(1, 1), (1, 3), (2, 2), (3, 1), (3, 3)]
      for cr, cc in camps:
        p = local_to_global[(cr, cc)]
        for dr in [-1, 1]:
          for dc in [-1, 1]:
            if (cr + dr, cc + dc) in local_to_global:
              self.connect_road(p, local_to_global[(cr + dr, cc + dc)])

      for c in [0, 2, 4]:
        p_front = local_to_global[(0, c)]
        if faction == 0:
          self.connect_rail(p_front, (6 + c, 10))
        elif faction == 2:
          self.connect_rail(p_front, (10 - c, 6))
        elif faction == 1:
          self.connect_rail(p_front, (10, 10 - c))
        elif faction == 3:
          self.connect_rail(p_front, (6, 6 + c))

    for pair in ARC_RAIL_PAIRS:
      a, b = tuple(pair)
      self.connect_rail(a, b)

  def get_global_coord(self, faction, r, c):
    if faction == 0:
      return (6 + c, 11 + r)
    if faction == 2:
      return (10 - c, 5 - r)
    if faction == 1:
      return (11 + r, 10 - c)
    return (5 - r, 6 + c)

  def setup_pieces(self):
    for faction in range(4):
      layout = (
          self.custom_layout
          if faction == 0
          else book_layout(random.choice(LAYOUT_BOOKS), random.random() < 0.5)
      )
      for r in range(6):
        for c in range(5):
          name = layout[r][c]
          if name:
            pos = self.get_global_coord(faction, r, c)
            self.nodes[pos].piece = Piece(name, faction)

  def sync_custom_layout_from_board(self):
    new_layout = [[None for _ in range(5)] for _ in range(6)]
    for r in range(6):
      for c in range(5):
        pos = self.get_global_coord(0, r, c)
        p = self.nodes[pos].piece
        new_layout[r][c] = p.name if p else None
    self.custom_layout = new_layout
    self.save_settings()

  def can_swap_setup_nodes(self, a, b):
    if a is b:
      return False
    for node in (a, b):
      if node.owner != 0 or node.node_type == "camp":
        return False
    pa, pb = a.piece, b.piece
    if pa and pa.name == "军旗" and b.node_type != "hq":
      return False
    if pb and pb.name == "军旗" and a.node_type != "hq":
      return False
    return True

  def is_ally(self, f1, f2):
    return (f1 % 2) == (f2 % 2)

  def can_enter(self, piece, target_node):
    if target_node.piece is None:
      return True
    if self.is_ally(piece.faction, target_node.piece.faction):
      return False
    if target_node.node_type in ("camp", "hq"):
      return False
    return True

  def _rail_step_vector(self, a, b):
    dx = b.gx - a.gx
    dy = b.gy - a.gy
    sx = 0 if dx == 0 else (1 if dx > 0 else -1)
    sy = 0 if dy == 0 else (1 if dy > 0 else -1)
    return (sx, sy)

  def _is_arc_rail(self, a, b):
    return frozenset({a.coord, b.coord}) in ARC_RAIL_PAIRS

  def get_valid_moves(self, start_node):
    piece = start_node.piece
    if not piece or not piece.alive:
      return set()
    if piece.name in ("地雷", "军旗"):
      return set()
    if start_node.node_type == "hq":
      return set()

    moves = set()

    for nxt in start_node.adj:
      if self.can_enter(piece, nxt):
        moves.add(nxt)

    if start_node.is_rail:
      if piece.name == "工兵":
        visited = {start_node}
        queue = [start_node]
        while queue:
          curr = queue.pop(0)
          for nxt in curr.rail_adj:
            if nxt in visited:
              continue
            visited.add(nxt)
            if nxt.piece is None:
              moves.add(nxt)
              queue.append(nxt)
            elif self.can_enter(piece, nxt):
              moves.add(nxt)
      else:
        visited_states = set()
        stack = []
        for nxt in start_node.rail_adj:
          is_arc = self._is_arc_rail(start_node, nxt)
          vec = self._rail_step_vector(start_node, nxt)
          state = (nxt.coord, "arc" if is_arc else vec)
          if state in visited_states:
            continue
          visited_states.add(state)
          if nxt.piece is None:
            moves.add(nxt)
            stack.append((start_node, nxt, vec, is_arc))
          elif self.can_enter(piece, nxt):
            moves.add(nxt)

        while stack:
          prev_node, curr, prev_vec, prev_was_arc = stack.pop()
          for nxt in curr.rail_adj:
            if nxt is prev_node or nxt is start_node:
              continue
            is_arc = self._is_arc_rail(curr, nxt)
            vec = self._rail_step_vector(curr, nxt)
            if prev_was_arc:
              expected_dir = ARC_EXIT_DIRS.get((prev_node.coord, curr.coord))
              if is_arc or expected_dir != vec:
                continue
            elif is_arc:
              if (prev_node.coord, curr.coord) not in ARC_EXIT_DIRS:
                continue
              if ARC_EXIT_DIRS[(curr.coord, nxt.coord)] != prev_vec:
                continue
            else:
              if vec != prev_vec:
                continue

            state = (nxt.coord, "arc" if is_arc else vec)
            if state in visited_states:
              continue
            visited_states.add(state)
            if nxt.piece is None:
              moves.add(nxt)
              stack.append((curr, nxt, vec, is_arc))
            elif self.can_enter(piece, nxt):
              moves.add(nxt)

    return moves

  def _push_event(self, text):
    self.step_counter += 1
    self.step_events.append(f"#{self.step_counter} {text}")
    if len(self.step_events) > 120:
      self.step_events = self.step_events[-120:]

  def _record_replay(self, attacker, defender, from_node, to_node, outcome):
    self.replay_records.append({
        "step": self.step_counter,
        "faction": FACTION_NAMES[attacker.faction],
        "attacker": attacker.name,
        "defender": defender.name if defender else None,
        "defender_faction": (
            FACTION_NAMES[defender.faction] if defender else None
        ),
        "from": [from_node.gx, from_node.gy],
        "to": [to_node.gx, to_node.gy],
        "outcome": outcome,
    })

  def export_replay(self):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = DATA_DIR
    json_path = os.path.join(folder, f"junqi_replay_{ts}.json")
    md_path = os.path.join(folder, f"junqi_replay_{ts}.md")

    last = dict(self.frame_board)
    self._capture_frame("终局")
    if self.frame_board == last:
      self.frames.pop()

    payload = {
        "frames": self.frames,
        "exported_at": datetime.datetime.now().isoformat(),
        "ai_delay_sec": self.ai_delay_sec,
        "game_over": self.game_over,
        "factions_alive": {
            FACTION_NAMES[k]: v for k, v in self.factions_alive.items()
        },
        "player_scores": {
            FACTION_NAMES[k]: v for k, v in self.player_scores.items()
        },
        "player_ranks": {
            FACTION_NAMES[k]: score_to_rank(v)
            for k, v in self.player_scores.items()
        },
        "steps": self.replay_records,
    }
    with open(json_path, "w", encoding="utf-8") as f:
      json.dump(payload, f, ensure_ascii=False, indent=2)

    lines = [
        "# 四国军棋复盘记录",
        f"- 导出时间：{payload['exported_at']}",
        f"- 总步数：{len(self.replay_records)}",
        "",
        "| 步数 | 阵营 | 棋子 | 起点 | 终点 | 目标 | 结果 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in self.replay_records:
      target = (
          f"{r['defender_faction']} {r['defender']}" if r["defender"] else "-"
      )
      lines.append(
          f"| {r['step']} | {r['faction']} | {r['attacker']} | {r['from']} |"
          f" {r['to']} | {target} | {r['outcome']} |"
      )
    with open(md_path, "w", encoding="utf-8") as f:
      f.write("\n".join(lines))

    self.last_export = json_path
    self.message = f"已导出：{os.path.basename(json_path)}"

  def open_export_folder(self):
    """在系统文件管理器中打开复盘所在文件夹（Windows/macOS 会选中文件）"""
    path = os.path.normpath(self.last_export)
    if IS_ANDROID:
      self.message = "文件在 Android/data/org.junqi.siguo/files"
      return
    try:
      if sys.platform.startswith("win"):
        if os.path.exists(path):
          subprocess.Popen(f'explorer /select,"{path}"')
        else:
          os.startfile(os.path.dirname(path))
      elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
      else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])
      self.message = "已打开复盘文件夹"
    except OSError as e:
      self.message = f"打开文件夹失败：{e}"

  def choose_replay_file(self):
    """弹出系统选择框（放在子进程里，避免 tkinter 与 pygame 冲突）"""
    folder = DATA_DIR
    if IS_ANDROID:  # 手机上每点一次，依次载入更早的一局
      files = sorted(
          (f for f in os.listdir(folder) if f.startswith("junqi_replay_")
           and f.endswith(".json")), reverse=True)
      if not files:
        self.message = "还没有导出过复盘"
        return
      self.pick_index = getattr(self, "pick_index", -1) + 1
      self.load_replay(os.path.join(folder, files[self.pick_index % len(files)]))
      return
    out = os.path.join(tempfile.gettempdir(), f"junqi_pick_{os.getpid()}.txt")
    command = [sys.executable] + ([] if FROZEN else [os.path.abspath(__file__)])
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    try:
      subprocess.run(command + ["--pick", folder, out], check=True, env=env)
      with open(out, encoding="utf-8") as f:
        path = f.read()
      os.remove(out)
    except (OSError, subprocess.CalledProcessError):
      self.message = "无法打开选择框，请把复盘文件拖进窗口"
      return
    if path:
      self.load_replay(path)

  def load_replay(self, path):
    try:
      with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
      if "frames" not in data:
        self.message = "旧版复盘没有棋盘记录，无法读取"
        return
      board, frames = {}, []
      for fr in data["frames"]:
        for key, value in fr["changes"].items():
          coord = tuple(int(v) for v in key.split(","))
          if coord not in self.nodes:
            raise ValueError("坐标错误")
          if value is None:
            board.pop(coord, None)
          else:
            faction, name = value
            if faction not in FACTION_NAMES or name not in RANKS:
              raise ValueError("棋子错误")
            board[coord] = (faction, name)
        ends = [
            self.nodes[tuple(fr[k])].pixel_pos if fr[k] else None
            for k in ("from", "to")
        ]
        frames.append((dict(board), str(fr["text"]), ends))
      if not frames:
        raise ValueError("空复盘")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
      self.message = "读取失败：不是有效的复盘文件"
      return
    self.reset_game()
    self.replay = {"frames": frames, "index": 0, "playing": False, "tick": 0}
    self.show_frame(0)
    self.message = f"复盘（全明棋）：{os.path.basename(path)}"

  def show_frame(self, index):
    frames = self.replay["frames"]
    index = max(0, min(index, len(frames) - 1))
    self.replay["index"] = index
    board, _, (self.last_start_pos, self.last_end_pos) = frames[index]
    for coord, node in self.nodes.items():
      node.piece = Piece(board[coord][1], board[coord][0]) if coord in board else None
    self.explosions = []
    self.step_events = [
        f"#{i} {part}" for i in range(index + 1)
        for part in frames[i][1].split("；")  # 认输、胜负单独成行
    ]

  def replay_action(self, action):
    """action: 步数增量、"first"、"last"、"play" 或 "exit" """
    if action == "exit":
      self.reset_game(keep_setup_phase=True)
      return
    last = len(self.replay["frames"]) - 1
    if action == "play":
      self.replay["playing"] = not self.replay["playing"]
      self.replay["tick"] = pygame.time.get_ticks()
      if self.replay["playing"] and self.replay["index"] == last:
        self.show_frame(0)
      return
    self.replay["playing"] = False
    if action == "first":
      self.show_frame(0)
    elif action == "last":
      self.show_frame(last)
    else:
      self.show_frame(self.replay["index"] + action)

  def tick_replay(self, now_ms):
    if self.replay["playing"] and now_ms - self.replay["tick"] >= 500:
      self.replay["tick"] = now_ms
      self.show_frame(self.replay["index"] + 1)
      if self.replay["index"] == len(self.replay["frames"]) - 1:
        self.replay["playing"] = False

  def handle_replay_click(self, pos):
    if self.replay_bar.inflate(0, 10).collidepoint(pos):
      ratio = (pos[0] - self.replay_bar.x) / self.replay_bar.width
      target = round(ratio * (len(self.replay["frames"]) - 1))
      self.replay_action(target - self.replay["index"])
      return
    for rect, _, action in self.replay_buttons:
      if rect.collidepoint(pos):
        self.replay_action(action)
        return

  def draw_replay_panel(self):
    panel = self.panel_bottom_right
    self.draw_panel(panel)
    index, total = self.replay["index"], len(self.replay["frames"]) - 1
    self.screen.blit(
        FONT_UI.render("复盘浏览", True, (255, 235, 130)),
        (panel.x + 12, panel.y + 10))
    self.screen.blit(
        FONT_UI.render(f"第 {index} / {total} 步", True, TEXT_WHITE),
        (panel.x + 12, panel.y + 34))
    bar = self.replay_bar
    pygame.draw.rect(self.screen, (48, 54, 30), bar, border_radius=5)
    filled = int(bar.width * index / max(1, total))
    pygame.draw.rect(
        self.screen, (200, 190, 90),
        pygame.Rect(bar.x, bar.y, filled, bar.height), border_radius=5)
    for rect, label, action in self.replay_buttons:
      if action == "play" and self.replay["playing"]:
        label = "停止播放"
      self.draw_button(rect, label, action == "play")
    self.screen.blit(
        FONT_SMALL.render("←→单步 ↑↓十步 空格播放", True, TEXT_MUTED),
        (panel.x + 12, panel.bottom - 20))

  def execute_move(self, from_node, to_node):
    attacker = from_node.piece
    defender = to_node.piece
    if not attacker:
      return
    if not self.frames:
      self._capture_frame("开局")
    seen_counter = self.step_counter

    self.last_start_pos = from_node.pixel_pos
    self.last_end_pos = to_node.pixel_pos
    from_node.piece = None

    if defender is None:
      to_node.piece = attacker
      self.sfx.play("move")
      msg = f"{FACTION_NAMES[attacker.faction]} {attacker.name} 移动"
      self.message = msg
      self._push_event(msg)
      self._record_replay(attacker, None, from_node, to_node, "移动")
    else:
      atk_f = attacker.faction
      def_f = defender.faction
      if attacker.name == "炸弹" or defender.name == "炸弹":
        to_node.piece = None
        attacker.alive = False
        defender.alive = False
        self.explosions.append(
            ExplosionMarker(to_node.pixel_pos, pygame.time.get_ticks())
        )
        self.sfx.play("explode")
        msg = f"同归于尽：{FACTION_NAMES[atk_f]} 与 {FACTION_NAMES[def_f]}"
        self.message = msg
        self._push_event(msg)
        self._record_replay(
            attacker, defender, from_node, to_node, "炸弹同归于尽"
        )
      elif defender.name == "军旗":
        to_node.piece = attacker
        defender.alive = False
        self.eliminate_faction(def_f)
        self.sfx.play("capture")
        msg = f"夺旗灭国：{FACTION_NAMES[atk_f]} 灭 {FACTION_NAMES[def_f]}"
        self.message = msg
        self._push_event(msg)
        self._record_replay(attacker, defender, from_node, to_node, "夺旗灭国")
      elif defender.name == "地雷":
        if attacker.name == "工兵":
          to_node.piece = attacker
          defender.alive = False
          self.sfx.play("capture")
          msg = f"{FACTION_NAMES[atk_f]} 工兵排雷"
          self.message = msg
          self._push_event(msg)
          self._record_replay(attacker, defender, from_node, to_node, "工兵排雷")
        else:
          attacker.alive = False
          to_node.piece = defender
          self.explosions.append(
              ExplosionMarker(to_node.pixel_pos, pygame.time.get_ticks())
          )
          self.sfx.play("explode")
          msg = f"{FACTION_NAMES[atk_f]} {attacker.name} 触雷"
          self.message = msg
          self._push_event(msg)
          self._record_replay(attacker, defender, from_node, to_node, "触雷阵亡")
      else:
        if attacker.rank > defender.rank:
          to_node.piece = attacker
          defender.alive = False
          self.sfx.play("capture")
          msg = (
              f"{FACTION_NAMES[atk_f]} 吃 {FACTION_NAMES[def_f]}"
              f" {defender.name}"
          )
          self.message = msg
          self._push_event(msg)
          self._record_replay(attacker, defender, from_node, to_node, "吃子")
        elif attacker.rank == defender.rank:
          to_node.piece = None
          attacker.alive = False
          defender.alive = False
          self.explosions.append(
              ExplosionMarker(to_node.pixel_pos, pygame.time.get_ticks())
          )
          self.sfx.play("explode")
          msg = f"同级同归于尽：{attacker.name}"
          self.message = msg
          self._push_event(msg)
          self._record_replay(
              attacker, defender, from_node, to_node, "同级同归于尽"
          )
        else:
          attacker.alive = False
          to_node.piece = defender
          self.sfx.play("capture")
          msg = f"{FACTION_NAMES[atk_f]} 负，{FACTION_NAMES[def_f]} 胜"
          self.message = msg
          self._push_event(msg)
          self._record_replay(attacker, defender, from_node, to_node, "进攻失利")

    self._mask_event(attacker, defender)
    self.check_win()
    self.next_turn()

    r = self.replay_records[-1]
    text = f"{r['faction'][0]}{r['attacker']}"
    if r["defender"]:
      text += f"→{r['defender_faction'][0]}{r['defender']}"
    text += f" {r['outcome']}"
    extra = [
        e.split(" ", 1)[1]
        for e in self.step_events[-(self.step_counter - seen_counter):]
        if "认输" in e or "获胜" in e
    ]
    self._capture_frame("；".join([text] + extra), from_node.coord, to_node.coord)

  def _capture_frame(self, text, start=None, end=None):
    """记录一帧：只保存与上一帧相比发生变化的格子"""
    board = {
        f"{n.gx},{n.gy}": [n.piece.faction, n.piece.name]
        for n in self.nodes.values()
        if n.piece and n.piece.alive
    }
    changes = {
        k: board.get(k)
        for k in set(board) | set(self.frame_board)
        if board.get(k) != self.frame_board.get(k)
    }
    self.frames.append(
        {"text": text, "from": start, "to": end, "changes": changes})
    self.frame_board = board

  def _mask_event(self, attacker, defender):
    """重写本步提示：只显示己方棋子名称"""
    if defender is not None and defender.name == "军旗" and attacker.alive:
      return  # 夺旗提示不含需要保密的棋子

    def label(p):
      return FACTION_NAMES[p.faction] + (p.name if p.faction == 0 else "棋子")

    if defender is None:
      msg = f"{label(attacker)} 移动"
    else:
      if attacker.alive:
        result = "进攻成功"
      elif defender.alive:
        result = "进攻失利"
      else:
        result = "同归于尽"
      msg = f"{label(attacker)}→{label(defender)} {result}"
    self.step_events.pop()  # 撤下刚写入的详细提示
    self.step_counter -= 1
    self.message = msg
    self._push_event(msg)

  def eliminate_faction(self, faction):
    self.factions_alive[faction] = False
    for node in self.nodes.values():
      if node.piece and node.piece.faction == faction:
        node.piece.alive = False
        node.piece = None

  def settle_match_scores(self, winning_team):
    if self.match_settled:
      return
    self.match_settled = True
    for f in range(4):
      team = f % 2
      if winning_team == -1:
        delta = 0
      elif team == winning_team:
        delta = 2
      else:
        delta = -1
      self.player_scores[f] = min(6000, self.player_scores[f] + delta)
    self.save_settings()

  def check_win(self):
    team0_alive = self.factions_alive[0] or self.factions_alive[2]
    team1_alive = self.factions_alive[1] or self.factions_alive[3]
    if not team1_alive:
      self.game_over = True
      self.auto_all = False
      self.settle_match_scores(0)
      self.sfx.play("win")
      msg = "紫/蓝 联盟获胜 (+2/-1)"
      self.message = msg
      self._push_event(msg)
    elif not team0_alive:
      self.game_over = True
      self.auto_all = False
      self.settle_match_scores(1)
      self.sfx.play("win")
      msg = "绿/橙 联盟获胜 (+2/-1)"
      self.message = msg
      self._push_event(msg)

  def surrender_if_stuck(self, faction):
    """轮到某方却没有任何合法走法时，自动认输出局"""
    for node in self.nodes.values():
      if node.piece and node.piece.faction == faction:
        if self.get_valid_moves(node):
          return False
    self.eliminate_faction(faction)
    msg = f"{FACTION_NAMES[faction]} 无棋可走，自动认输"
    self.message = msg
    self._push_event(msg)
    self.check_win()
    return True

  def next_turn(self):
    for _ in range(4):
      if self.game_over:
        return
      self.turn = (self.turn + 1) % 4
      if self.factions_alive[self.turn]:
        if not self.surrender_if_stuck(self.turn):
          break
    self.ai_timer = pygame.time.get_ticks()

  def ai_move(self):
    if self.game_over or self.paused or self.setup_phase:
      return
    faction = self.turn
    candidates = []
    for node in self.nodes.values():
      if node.piece and node.piece.faction == faction:
        for m in self.get_valid_moves(node):
          candidates.append((node, m))
    if not candidates:
      self.surrender_if_stuck(faction)
      self.next_turn()
      return
    attacks = [c for c in candidates if c[1].piece is not None]
    choice = random.choice(attacks) if attacks else random.choice(candidates)
    self.execute_move(choice[0], choice[1])

  def is_human_turn(self):
    if self.game_over or self.paused or self.auto_all or self.setup_phase:
      return False
    return self.turn == 0

  def handle_click(self, pos):
    if self.replay:
      if self.btn_load.collidepoint(pos):
        self.choose_replay_file()
      elif self.btn_mute.collidepoint(pos):
        self.sfx.muted = not self.sfx.muted
        self.save_settings()
      elif self.btn_reset.collidepoint(pos):
        self.reset_game(keep_setup_phase=True)
      else:
        self.handle_replay_click(pos)
      return
    if self.btn_auto.collidepoint(pos):
      if self.setup_phase:
        self.setup_phase = False
      self.auto_all = not self.auto_all
      self.paused = False
      self.player_takeover = False
      self.selected_node = None
      self.valid_moves = set()
      self.message = "自动极速已开启" if self.auto_all else "已退出自动极速"
      return
    if self.btn_pause.collidepoint(pos):
      if self.setup_phase:
        return
      if self.auto_all:
        self.auto_all = False
        self.paused = False
        self.player_takeover = True
        if self.factions_alive[0]:
          self.turn = 0
        self.message = "已接管紫方"
        if self.factions_alive[0] and self.surrender_if_stuck(0):
          self.next_turn()
      else:
        self.paused = not self.paused
        self.message = "已暂停" if self.paused else "已恢复"
      return
    if self.btn_mute.collidepoint(pos):
      self.sfx.muted = not self.sfx.muted
      self.save_settings()
      self.message = "已静音" if self.sfx.muted else "音效已开"
      return
    if self.btn_reset.collidepoint(pos):
      self.reset_game(keep_setup_phase=True)
      return
    if self.last_export and self.btn_open_folder.collidepoint(pos):
      self.open_export_folder()
      return
    if self.btn_load.collidepoint(pos):
      self.choose_replay_file()
      return
    if self.btn_export.collidepoint(pos):
      if self.game_over:
        self.export_replay()
      else:
        self.message = "终局后才能导出复盘"
      return

    if self.btn_delay_minus.collidepoint(pos):
      self.ai_delay_sec = max(0.2, round(self.ai_delay_sec - 0.5, 2))
      self.save_settings()
      self.message = f"间隔 {self.ai_delay_sec:.1f}s"
      return
    if self.btn_delay_plus.collidepoint(pos):
      self.ai_delay_sec = min(30.0, round(self.ai_delay_sec + 0.5, 2))
      self.save_settings()
      self.message = f"间隔 {self.ai_delay_sec:.1f}s"
      return
    if self.btn_start_match.collidepoint(pos):
      if self.setup_phase:
        self.sync_custom_layout_from_board()
        self.setup_phase = False
        self.paused = False
        self.turn = 0
        self.selected_node = None
        self.valid_moves = set()
        self.ai_timer = pygame.time.get_ticks()
        self.message = "对局开始"
        self._push_event("开始对局")
      else:
        self.reset_game(keep_setup_phase=True)
      return
    if self.btn_reset_layout.collidepoint(pos):
      self.custom_layout = [row[:] for row in DEFAULT_BOTTOM_LAYOUT]
      self.save_settings()
      self.reset_game(keep_setup_phase=True)
      self.message = "已恢复默认布阵"
      return

    mx, my = pos
    clicked_node = None
    for node in self.nodes.values():
      nx, ny = node.pixel_pos
      if abs(mx - nx) <= PIECE_W // 2 + 3 and abs(my - ny) <= PIECE_H // 2 + 5:
        clicked_node = node
        break

    if not clicked_node:
      self.selected_node = None
      self.valid_moves = set()
      return

    if self.setup_phase:
      if self.selected_node is None:
        if clicked_node.owner == 0 and clicked_node.node_type != "camp":
          self.selected_node = clicked_node
          self.sfx.play("select")
      else:
        if self.can_swap_setup_nodes(self.selected_node, clicked_node):
          self.selected_node.piece, clicked_node.piece = (
              clicked_node.piece,
              self.selected_node.piece,
          )
          self.sync_custom_layout_from_board()
          self.sfx.play("move")
          self.message = "布阵已保存"
        self.selected_node = None
      return

    if not self.is_human_turn():
      return

    if self.selected_node and clicked_node in self.valid_moves:
      self.execute_move(self.selected_node, clicked_node)
      self.selected_node = None
      self.valid_moves = set()
    elif clicked_node.piece and clicked_node.piece.faction == 0:
      self.selected_node = clicked_node
      self.valid_moves = self.get_valid_moves(clicked_node)
      self.sfx.play("select")
    else:
      self.selected_node = None
      self.valid_moves = set()

  def piece_rect(self, pos, grow=0):
    """按位置返回棋子矩形：左右两翼为竖放，其余为横放"""
    side = abs(pos[0] - (OFFSET_X + 8 * GRID_SIZE)) > 2 * GRID_SIZE
    w, h = (SIDE_W, SIDE_H) if side else (PIECE_W, PIECE_H)
    return pygame.Rect(
        pos[0] - w // 2 - grow, pos[1] - h // 2 - grow, w + grow * 2, h + grow * 2
    )

  def make_background(self):
    """生成一次带颗粒质感的深橄榄绿底纹并缓存"""
    bg = pygame.Surface((SCREEN_W, SCREEN_H))
    bg.fill(BG_COLOR)
    rng = random.Random(7)  # 独立随机源，不影响对局随机数
    for _ in range(9000):
      d = rng.randint(-9, 9)
      color = tuple(c + d for c in BG_COLOR)
      size = rng.randint(2, 5)
      bg.fill(color, (rng.randrange(SCREEN_W), rng.randrange(SCREEN_H), size, size))
    return bg

  def draw_panel(self, rect):
    pygame.draw.rect(self.screen, (34, 38, 22), rect.move(3, 4), border_radius=10)
    pygame.draw.rect(self.screen, PANEL_BG, rect, border_radius=10)
    pygame.draw.rect(self.screen, (40, 46, 26), rect, 3, border_radius=10)
    pygame.draw.rect(
        self.screen, PANEL_BORDER, rect.inflate(-4, -4), 1, border_radius=8
    )

  def rail_points(self, n1, n2):
    """直线返回两端点；四个拐角返回贝塞尔弧线"""
    p0, p2 = n1.pixel_pos, n2.pixel_pos
    key = (n1.coord, n2.coord)
    if key not in ARC_EXIT_DIRS:
      return [p0, p2]
    dx, dy = ARC_EXIT_DIRS[key]
    p1 = (p0[0] + dx * GRID_SIZE, p0[1] + dy * GRID_SIZE)
    pts = []
    for i in range(13):
      t = i / 12
      pts.append(tuple(
          (1 - t) ** 2 * p0[k] + 2 * (1 - t) * t * p1[k] + t * t * p2[k]
          for k in range(2)
      ))
    return pts

  def draw_board(self):
    for node in self.nodes.values():
      for nxt in node.adj:
        pygame.draw.line(
            self.screen, (52, 58, 32), node.pixel_pos, nxt.pixel_pos, 6)
        pygame.draw.line(
            self.screen, (142, 160, 92), node.pixel_pos, nxt.pixel_pos, 2)

    rails, seen = [], set()
    for node in self.nodes.values():
      for nxt in node.rail_adj:
        edge = frozenset((node.coord, nxt.coord))
        if edge not in seen:
          seen.add(edge)
          rails.append(self.rail_points(node, nxt))
    for color, width in (((42, 58, 66), 11), ((128, 166, 188), 7)):
      for pts in rails:
        pygame.draw.lines(self.screen, color, False, pts, width)
    for pts in rails:  # 白色虚线轨道
      for a, b in zip(pts, pts[1:]):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        step = 0
        while step < length:
          t0, t1 = step / length, min(step + 7, length) / length
          pygame.draw.line(
              self.screen, (240, 248, 255),
              (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
              (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1), 2)
          step += 12

    for node in self.nodes.values():
      x, y = node.pixel_pos
      if node.node_type == "camp":
        pygame.draw.circle(self.screen, (44, 48, 26), (x + 1, y + 2), 17)
        pygame.draw.circle(self.screen, CAMP_BG, (x, y), 17)
        pygame.draw.circle(self.screen, (196, 154, 92), (x, y), 17, 4)
        pygame.draw.circle(self.screen, (232, 200, 140), (x, y), 17, 1)
      elif node.node_type == "hq":
        rect = self.piece_rect((x, y), -3)
        pygame.draw.rect(self.screen, CAMP_BG, rect, border_radius=8)
        pygame.draw.rect(self.screen, (196, 154, 92), rect, 3, border_radius=8)
      elif 6 <= node.gx <= 10 and 6 <= node.gy <= 10:  # 中央九宫车站
        rect = pygame.Rect(x - 12, y - 12, 24, 24)
        pygame.draw.rect(self.screen, (42, 58, 66), rect, border_radius=7)
        pygame.draw.rect(
            self.screen, (128, 166, 188), rect.inflate(-4, -4), 3, border_radius=6)

  def draw_piece(self, node, show_name):
    p = node.piece
    rect = self.piece_rect(node.pixel_pos)
    color = FACTION_COLORS[p.faction]
    dark = tuple(int(c * 0.6) for c in color)
    light = tuple(min(255, c + 55) for c in color)
    pygame.draw.rect(self.screen, (28, 30, 18), rect.move(2, 3), border_radius=4)
    pygame.draw.rect(self.screen, dark, rect, border_radius=4)
    face = pygame.Rect(rect.x + 1, rect.y + 1, rect.width - 3, rect.height - 4)
    pygame.draw.rect(self.screen, color, face, border_radius=3)
    pygame.draw.line(
        self.screen, light, (face.x + 2, face.y + 1), (face.right - 3, face.y + 1), 2)
    pygame.draw.line(
        self.screen, light, (face.x + 1, face.y + 2), (face.x + 1, face.bottom - 3))
    if node == self.selected_node:
      pygame.draw.rect(self.screen, SELECT_COLOR, rect, 3, border_radius=4)
    if show_name:
      angle = {1: 90, 3: -90}.get(p.faction, 0)
      for tint, shift in ((dark, 1), (TEXT_WHITE, 0)):
        txt = pygame.transform.rotate(FONT_PIECE.render(p.name, True, tint), angle)
        self.screen.blit(txt, txt.get_rect(
            center=(face.centerx + shift, face.centery + shift)))

  def draw_button(self, rect, text, active=False):
    hover = rect.collidepoint(pygame.mouse.get_pos())
    bg = (126, 152, 70) if active else (84, 96, 54)
    if hover:
      bg = tuple(c + 18 for c in bg)
    pygame.draw.rect(self.screen, (34, 38, 22), rect.move(2, 3), border_radius=8)
    pygame.draw.rect(self.screen, bg, rect, border_radius=8)
    pygame.draw.line(
        self.screen, tuple(c + 30 for c in bg),
        (rect.x + 7, rect.y + 3), (rect.right - 8, rect.y + 3), 2)
    pygame.draw.rect(self.screen, (185, 200, 135), rect, 1, border_radius=8)
    surf = FONT_UI.render(text, True, (248, 252, 228))
    self.screen.blit(surf, surf.get_rect(center=rect.center))

  def draw_status_icons(self, now_ms):
    if self.last_start_pos:
      sx, sy = self.last_start_pos
      r_start = self.piece_rect(self.last_start_pos, 3)
      pygame.draw.rect(
          self.screen, START_ICON_COLOR, r_start, 2, border_radius=4
      )

    if self.last_end_pos:
      ex, ey = self.last_end_pos
      r_end = self.piece_rect(self.last_end_pos, 4)
      pygame.draw.rect(self.screen, END_ICON_COLOR, r_end, 2, border_radius=4)

    alive_explosions = []
    for exp in self.explosions:
      elapsed = now_ms - exp.start_ms
      if elapsed <= exp.duration_ms:
        alive_explosions.append(exp)
        cx, cy = exp.pos
        t = elapsed / exp.duration_ms
        radius = int(16 + 18 * math.sin(t * math.pi))
        pygame.draw.circle(self.screen, EXPLOSION_COLOR, (cx, cy), radius, 3)
        for k in range(8):
          ang = k * math.pi / 4 + t * 1.5
          x2 = cx + int(math.cos(ang) * (radius + 8))
          y2 = cy + int(math.sin(ang) * (radius + 8))
          pygame.draw.line(
              self.screen, (255, 220, 60), (cx, cy), (x2, y2), 2
          )
        pygame.draw.line(
            self.screen, TEXT_WHITE, (cx - 8, cy - 8), (cx + 8, cy + 8), 3
        )
        pygame.draw.line(
            self.screen, TEXT_WHITE, (cx + 8, cy - 8), (cx - 8, cy + 8), 3
        )
    self.explosions = alive_explosions

  def draw_right_top_rank_panel(self):
    panel = self.panel_top_right
    self.draw_panel(panel)

    self.screen.blit(
        FONT_UI.render("军衔 & 积分榜", True, (255, 235, 130)),
        (panel.x + 12, panel.y + 10),
    )
    for f in range(4):
      y = panel.y + 40 + f * 41
      score = self.player_scores[f]
      rank = score_to_rank(score)
      row_rect = pygame.Rect(panel.x + 10, y, panel.width - 20, 35)
      pygame.draw.rect(self.screen, (62, 68, 40), row_rect, border_radius=4)
      pygame.draw.rect(
          self.screen, FACTION_COLORS[f], (panel.x + 10, y, 6, 35), border_radius=2
      )
      self.screen.blit(
          FONT_PANEL.render(FACTION_NAMES[f], True, TEXT_WHITE),
          (panel.x + 22, y + 9),
      )
      self.screen.blit(
          FONT_PANEL.render(f"【{rank}】", True, (255, 230, 120)),
          (panel.x + 74, y + 9),
      )
      self.screen.blit(
          FONT_PANEL.render(f"{score}分", True, (215, 245, 215)),
          (panel.x + panel.width - 68, y + 9),
      )

  def draw_left_bottom_event_panel(self):
    panel = self.panel_bottom_left
    self.draw_panel(panel)

    self.screen.blit(
        FONT_UI.render("步数事件统计（不计分）", True, (255, 235, 130)),
        (panel.x + 12, panel.y + 10),
    )

    max_rows = max(1, (panel.height - 46) // 20)
    visible = self.step_events[-max_rows:]
    if not visible:
      self.screen.blit(
          FONT_SMALL.render("暂无事件", True, TEXT_MUTED),
          (panel.x + 12, panel.y + 38),
      )
      return

    for idx, ev in enumerate(visible):
      y = panel.y + 36 + idx * 20
      self.screen.blit(
          FONT_SMALL.render(ev[:30], True, (240, 245, 222)), (panel.x + 12, y)
      )

  def draw_right_bottom_control_panel(self):
    panel = self.panel_bottom_right
    self.draw_panel(panel)

    self.screen.blit(
        FONT_UI.render("节奏 & 布阵设置", True, (255, 235, 130)),
        (panel.x + 12, panel.y + 10),
    )
    self.screen.blit(
        FONT_SMALL.render(
            f"人机间隔(默认5.0s): {self.ai_delay_sec:.1f}s", True, TEXT_WHITE
        ),
        (panel.x + 12, panel.y + 38),
    )

    self.draw_button(self.btn_delay_minus, "-", False)
    self.draw_button(self.btn_delay_plus, "+", False)
    pygame.draw.rect(
        self.screen, (58, 64, 38), self.delay_val_rect, border_radius=4
    )
    val_surf = FONT_UI.render(
        f"{self.ai_delay_sec:.1f}s / 步", True, (255, 240, 150)
    )
    self.screen.blit(
        val_surf, val_surf.get_rect(center=self.delay_val_rect.center)
    )

    start_label = "开始对局" if self.setup_phase else "返回布阵重开"
    self.draw_button(self.btn_start_match, start_label, self.setup_phase)
    self.draw_button(self.btn_reset_layout, "恢复默认布阵", False)

    status_txt = "对局已结束" if self.game_over else (
        "布阵中: 点紫方两格交换"
        if self.setup_phase
        else f"行棋中: {FACTION_NAMES[self.turn]}"
    )
    self.screen.blit(
        FONT_SMALL.render(status_txt, True, TEXT_MUTED),
        (panel.x + 12, panel.bottom - 24),
    )

  def draw(self, now_ms):
    if not hasattr(self, "background"):
      self.background = self.make_background()
    self.screen.blit(self.background, (0, 0))
    self.draw_board()

    for node in self.valid_moves:
      x, y = node.pixel_pos
      pygame.draw.circle(self.screen, SELECT_COLOR, (x, y), 9, 3)

    self.draw_status_icons(now_ms)

    for node in self.nodes.values():
      p = node.piece
      if p and p.alive:
        self.draw_piece(
            node,
            p.faction == 0 or self.game_over or bool(self.replay),
        )

    # 左上角按钮组
    self.draw_button(self.btn_auto, "自动极速", self.auto_all)
    pause_label = (
        "接管紫方" if self.auto_all else ("继续" if self.paused else "暂停")
    )
    self.draw_button(
        self.btn_pause, pause_label, self.paused or self.player_takeover
    )
    self.draw_button(
        self.btn_mute, "静音" if self.sfx.muted else "音效", self.sfx.muted
    )
    self.draw_button(self.btn_reset, "重开", False)
    self.draw_button(self.btn_export, "导出复盘", False)
    self.draw_button(self.btn_load, "读取复盘", False)
    if self.last_export:
      self.draw_button(self.btn_open_folder, "打开文件夹", True)

    self.draw_status_box()

    # 自动贴边对齐的三块面板
    self.draw_right_top_rank_panel()
    self.draw_left_bottom_event_panel()
    if self.replay:
      self.draw_replay_panel()
    else:
      self.draw_right_bottom_control_panel()

    pygame.display.flip()

  def run(self):
    pygame.key.set_repeat(300, 60)  # 长按方向键连续翻步
    while True:
      now_ms = pygame.time.get_ticks()
      self.clock.tick(60)
      for event in pygame.event.get():
        if event.type == pygame.QUIT:
          self.save_settings()
          pygame.quit()
          sys.exit()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
          self.handle_click(event.pos)
        elif event.type == pygame.DROPFILE:
          self.load_replay(event.file)
        elif event.type == pygame.KEYDOWN and self.replay:
          actions = {
              pygame.K_LEFT: -1, pygame.K_RIGHT: 1,
              pygame.K_UP: -10, pygame.K_DOWN: 10,
              pygame.K_HOME: "first", pygame.K_END: "last",
              pygame.K_SPACE: "play",
          }
          if event.key in actions:
            self.replay_action(actions[event.key])

      if self.replay:
        self.tick_replay(now_ms)
      elif not self.game_over and not self.paused and not self.setup_phase:
        if self.auto_all:
          for _ in range(3):
            if not self.game_over:
              self.ai_move()
        elif self.turn != 0:
          if now_ms - self.ai_timer >= int(self.ai_delay_sec * 1000):
            self.ai_move()

      self.draw(now_ms)


if __name__ == "__main__":
  JunqiGame().run()
