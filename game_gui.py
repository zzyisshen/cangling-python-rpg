# -*- coding: utf-8 -*-
"""《元素神域 · Python 试炼传说》精美立绘版游戏主程序。

运行方式：双击「开始可视化游戏.bat」，或用本机 Python 3 运行：
    python game_gui.py

说明：
- 美术：所有地图原画、角色、Boss、宠物、坐骑、武器立绘均由 AI 生图模型生成，
  存放在 assets/ 目录下，经 Pillow 预处理后由 tkinter PhotoImage 原尺寸读取。
- 题库与判题：复用同目录 game.py 中的 10000 题库、错题本与编程自动判题。
- 仅使用 Python 标准库（Pillow 只可选用于背景淡入淡出与动态画卷，不影响主流程）。
"""
import ctypes
import io
import json
import math
import os
import random
import sys
import time
import tkinter as tk
from pathlib import Path
try:
    import winsound
except ImportError:
    class _WinsoundStub:
        SND_FILENAME = SND_ASYNC = SND_ALIAS = SND_MEMORY = SND_NODEFAULT = 0
        def PlaySound(self, *a, **k): pass
        def Beep(self, *a, **k): pass
    winsound = _WinsoundStub()

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import game as core  # noqa: E402  复用题库、错题本、编程判题核心
import rpg_data as data  # noqa: E402  学派、技能、地图、宠物、坐骑、神兵配置表

try:
    from PIL import Image, ImageTk  # noqa: E402
except Exception:
    Image = None
    ImageTk = None

# Windows 下开启 DPI 感知，保证立绘像素级清晰不糊
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

WIDTH, HEIGHT = 1280, 800
FONT = "Noto Sans SC"
MONO = "Consolas"
SAVE_FILE = BASE_DIR / "save_data.json"

# 五行与光暗克制关系（克制时伤害 +28%）
COUNTERS = {
    "metal": ["wood"], "wood": ["earth"], "earth": ["water"],
    "water": ["fire"], "fire": ["metal"], "light": ["dark"], "dark": ["light"],
}


# ======================================================================
# 音效工具（标准库 winsound 内存合成和弦音效）
# ======================================================================
class SoundFX:
    """用正弦波与包络合成简短游戏音效，无需外部音频文件。"""

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.cache = {}

    def _make_tone(self, freqs, duration_ms=220, volume=0.25):
        import wave
        rate = 22050
        n = int(rate * duration_ms / 1000)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            frames = bytearray()
            for i in range(n):
                t = i / rate
                env = min(1.0, t / 0.015) * math.exp(-3.2 * t / (duration_ms / 1000))
                val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
                # 加一点高频泛音让音色更明亮
                val += 0.15 * math.sin(2 * math.pi * freqs[0] * 2 * t)
                sample = int(max(-1.0, min(1.0, val * env * volume)) * 32767)
                frames += sample.to_bytes(2, "little", signed=True)
            wf.writeframes(bytes(frames))
        return buf.getvalue()

    def play(self, kind):
        if not self.enabled:
            return
        scores = {
            "ok": ([523, 659, 784], 200),
            "hit": ([220, 330, 440], 160),
            "crit": ([392, 587, 784, 1046], 330),
            "wrong": ([196, 207], 320),
            "win": ([523, 659, 784, 1046], 600),
            "lose": ([330, 277, 220], 520),
            "buy": ([659, 880], 220),
            "click": ([520], 90),
            "magic": ([330, 440, 660, 880], 420),
        }
        if kind not in scores:
            return
        try:
            if kind not in self.cache:
                freqs, dur = scores[kind]
                self.cache[kind] = self._make_tone(freqs, dur)
            winsound.PlaySound(self.cache[kind], winsound.SND_MEMORY | winsound.SND_ASYNC)
        except Exception:
            pass


# ======================================================================
# 本地视频播放辅助（MCI 播放 MP4 + 系统播放器兜底）
# ======================================================================
def mci_command(cmd):
    """发送 MCI 指令，返回 (错误码, 返回文本)。"""
    buf = ctypes.create_string_buffer(1024)
    err = ctypes.windll.winmm.mciSendStringW(cmd, buf, 1024, None)
    text = buf.value.decode("gbk", errors="ignore") if isinstance(buf.value, bytes) else ""
    return err, text


# ======================================================================
# 绘图辅助函数
# ======================================================================
def round_rect(c, x1, y1, x2, y2, r, **kwargs):
    """在 Canvas 上绘制平滑圆角矩形。"""
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return c.create_polygon(pts, smooth=True, **kwargs)


def wrap_cn(text, max_units):
    """按显示宽度折行（中文算 2 单位，英文数字算 1 单位），返回行列表。"""
    lines, cur, width = [], "", 0
    for ch in str(text):
        w = 2 if ord(ch) > 127 else 1
        if ch == "\n":
            lines.append(cur)
            cur, width = "", 0
            continue
        if width + w > max_units and cur:
            lines.append(cur)
            cur, width = ch, w
        else:
            cur += ch
            width += w
    if cur or not lines:
        lines.append(cur)
    return lines


def fit_cn(text, max_units):
    lines = wrap_cn(text, max_units)
    if len(lines) <= 1:
        return str(text)
    return lines[0] + "…"


def make_lines_text(lines, max_lines):
    if len(lines) <= max_lines:
        return "\n".join(lines)
    kept = lines[:max_lines]
    kept[-1] = kept[-1][:-1] + "…"
    return "\n".join(kept)


# ======================================================================
# 默认存档与养成计算（纯函数与类方法分离，便于初学者阅读）
# ======================================================================
def default_state():
    st = {
        "name": "试炼者", "level": 1, "exp": 0, "gold": 300, "crystals": 2, "crystal_total": 2,
        "bonus_hp": 0, "bonus_atk": 0, "bonus_df": 0, "stat_points": 0,
        "qi": {k: 0 for k in data.SCHOOL_ORDER},
        "cat_correct": {c: 0 for c in core.CATEGORY_CHOICE_LIST},
        "cat_wrong": {c: 0 for c in core.CATEGORY_CHOICE_LIST},
        "total_correct": 0, "total_answered": 0, "max_combo": 0, "wrong_cleared": 0,
        "skills": {}, "passives": {}, "slot_a": None, "slot_b": None,
        "pets": {k: {"owned": False, "stage": 1, "lv": 1, "exp": 0, "bond": 0} for k in data.PETS},
        "active_pet": None,
        "mounts": {}, "active_mount": None,
        "weapons": ["iron_sword"], "equipped_weapon": "iron_sword",
        "shards": {k: 0 for k in data.SCHOOL_ORDER}, "iron": 0,
        "cleared": [], "boss_kills": 0, "potions": 3, "pills": 1,
        "hero_form": 1, "sound_on": True,
    }
    return st


def exp_needed(level):
    return int(60 * (level ** 1.35) + 40 * level)


def has_cleared(st, r, s):
    return f"{r}-{s}" in st["cleared"]


def learned_skill_count(st):
    return sum(1 for v in st["skills"].values() if v > 0)


def owned_pet_count(st):
    return sum(1 for p in st["pets"].values() if p["owned"])


def hero_form_unlocked(st, form_id):
    if form_id == 1:
        return True
    if form_id == 2:
        return (st["level"] >= 8 and has_cleared(st, 2, 3) and learned_skill_count(st) >= 3)
    if form_id == 3:
        has_lv3 = any(v >= 3 for v in st["skills"].values())
        return st["level"] >= 22 and has_cleared(st, 5, 3) and has_lv3
    return False


def get_weapon_def(wid):
    for w in data.WEAPONS:
        if w["id"] == wid:
            return w
    return data.WEAPONS[0]


def player_stats(st):
    """汇总玩家等级、装备、宠物、坐骑、被动天赋后的全部战斗属性。"""
    lv = st["level"]
    p = st["passives"]
    lv_of = lambda s, i: p.get(f"{s}_{i}", 0)
    wpn = get_weapon_def(st["equipped_weapon"])

    max_hp = 135 + (lv - 1) * 24 + st["bonus_hp"] * 15 + lv_of("wood", 0) * 25 + lv_of("earth", 0) * 20 + lv_of("light", 0) * 30
    atk = 24 + (lv - 1) * 5.5 + st["bonus_atk"] * 4 + wpn.get("atk", 0)
    atk += lv_of("metal", 0) * 5 + lv_of("fire", 1) * 4 + lv_of("dark", 1) * 6
    df = 8 + (lv - 1) * 2.6 + st["bonus_df"] * 4 + wpn.get("df", 0) + lv_of("water", 0) * 4 + lv_of("earth", 0) * 3 + lv_of("light", 0) * 2
    crit = 8 + wpn.get("crit", 0) + lv_of("metal", 1) * 3 + lv_of("light", 1) * 2 + lv_of("dark", 1) * 2
    crit_dmg = 150 + lv_of("fire", 0) * 12
    lifesteal = lv_of("dark", 0) * 0.03 + wpn.get("lifesteal", 0)
    regen = lv_of("wood", 1) * 8 + wpn.get("regen", 0)
    shield_start, block, gold_pct = 0, 0, lv_of("light", 1) * 8
    mana_regen_bonus = lv_of("water", 1) * 5

    form = data.HERO_FORMS[st["hero_form"] - 1]
    atk += form["bonus_atk"]
    df += form["bonus_df"]

    active_pet = st["active_pet"]
    if active_pet and st["pets"][active_pet]["owned"]:
        pinfo = data.PETS[active_pet]
        idx = st["pets"][active_pet]["stage"] - 1
        if "passive_atk" in pinfo:
            atk += pinfo["passive_atk"][idx]
            crit += pinfo["passive_crit"][idx]
        if "passive_def" in pinfo:
            df += pinfo["passive_def"][idx]
            regen += pinfo["passive_regen"][idx]
        if "passive_critdmg" in pinfo:
            crit_dmg += pinfo["passive_critdmg"][idx]
            gold_pct += [10, 20, 35][idx]

    mount_id = st["active_mount"]
    if mount_id and st["mounts"].get(str(mount_id)):
        m = next(m for m in data.MOUNTS if m["id"] == int(mount_id))
        max_hp += m["hp"]
        atk += m["atk"]
        df += m["df"]
        shield_start += m["shield"]
        block = max(block, m["block"])
        crit += m["crit"]
        gold_pct += m["gold_pct"]

    return {
        "max_hp": int(max_hp), "atk": int(atk), "df": int(df),
        "crit": min(75, crit), "crit_dmg": crit_dmg, "lifesteal": lifesteal,
        "regen": regen, "shield_start": shield_start, "block": block,
        "gold_pct": gold_pct, "mana_bonus": mana_regen_bonus, "wpn": wpn,
    }


def element_multiplier(atk_school, def_school):
    if not atk_school or not def_school:
        return 1.0
    if def_school in COUNTERS.get(atk_school, []):
        return 1.28
    if atk_school in COUNTERS.get(def_school, []):
        return 0.9
    return 1.0


def region_unlock_checks(st, region):
    u = region["unlock"]
    checks = []
    if u["clear"]:
        ok = has_cleared(st, u["clear"], 3)
        rname = data.REGIONS[u["clear"] - 1]["name"]
        checks.append((f"通关{rname}第3关", ok))
    if u["lv"] > 1:
        checks.append((f"等级 ≥ {u['lv']}（当前 {st['level']}）", st["level"] >= u["lv"]))
    if u["pet"]:
        checks.append(("拥有至少 1 只灵宠", owned_pet_count(st) >= u["pet"]))
    if u["skills"]:
        checks.append((f"学会 ≥ {u['skills']} 个主动技能（当前 {learned_skill_count(st)}）", learned_skill_count(st) >= u["skills"]))
    if u["crystal_total"]:
        checks.append((f"累计获得神魂晶石 ≥ {u['crystal_total']}（当前 {st['crystal_total']}）", st["crystal_total"] >= u["crystal_total"]))
    if u["qi"]:
        best = max(st["qi"].values())
        checks.append((f"任意一系修为 ≥ {u['qi']}（当前最高 {best}）", best >= u["qi"]))
    if u["weapon"]:
        has_wpn = any(get_weapon_def(w).get("school") for w in st["weapons"])
        checks.append(("已锻造任意传说神兵并装备或持有", has_wpn))
    return checks


def skill_cost(school, idx, target_lv):
    base = data.SKILL_TIER_COSTS[target_lv - 1]
    m = data.SKILL_SLOT_MULT[idx]
    return {
        "qi": int(base["qi"] * m), "gold": int(base["gold"] * m),
        "crystal": int(base["crystal"] * m), "prev_lv": base["prev_lv"],
        "need_cat": int(base["need_cat"] * m) if base["need_cat"] else 0,
        "need_clear": base["need_clear"],
    }


def skill_checks(st, school, idx, target_lv):
    """返回某主动技能学习/进化到 target_lv 的条件清单 (文字, 是否满足)。"""
    c = skill_cost(school, idx, target_lv)
    cur_lv = st["skills"].get(f"{school}_{idx}", 0)
    cat0 = data.SCHOOLS[school]["categories"][0]
    checks = [
        (f"修为 ≥ {c['qi']}（当前 {st['qi'][school]}）", st["qi"][school] >= c["qi"]),
        (f"金币 ≥ {c['gold']}（当前 {st['gold']}）", st["gold"] >= c["gold"]),
    ]
    if c["crystal"]:
        checks.append((f"神魂晶石 ≥ {c['crystal']}（当前 {st['crystals']}）", st["crystals"] >= c["crystal"]))
    if target_lv == 1:
        if idx > 0:
            prev_lv = st["skills"].get(f"{school}_{idx - 1}", 0)
            checks.append((f"前置：上一技能已学习（当前 Lv{prev_lv}）", prev_lv >= 1))
    else:
        checks.append((f"需先达到 Lv{target_lv - 1}（当前 Lv{cur_lv}）", cur_lv >= target_lv - 1))
        checks.append((f"{cat0} 累计答对 ≥ {c['need_cat']} 题（当前 {st['cat_correct'].get(cat0, 0)}）",
                       st["cat_correct"].get(cat0, 0) >= c["need_cat"]))
        if c["need_clear"]:
            rname = data.REGIONS[c["need_clear"] - 1]["name"]
            checks.append((f"通关{rname}第3关", has_cleared(st, c["need_clear"], 3)))
    return checks


# ======================================================================
# 主游戏窗口类
# ======================================================================
class LegendGame:
    def __init__(self, root):
        self.root = root
        self.root.title("元素神域 · Python 试炼传说 — 二级通关养成 RPG")
        self.root.resizable(False, False)
        self.root.configure(bg="#0B1020")

        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, highlightthickness=0, bg="#0B1020")
        self.canvas.pack()

        self.images = {}
        self.manifest = json.loads((BASE_DIR / "assets" / "manifest.json").read_text(encoding="utf-8"))
        self.bank = core.load_question_bank()
        self.deck = core.QuestionDeck(self.bank)
        self.wrong_book = core.load_wrong_book()
        self.sound = SoundFX(True)

        self.st = self.load_state()
        self.sound.enabled = self.st.get("sound_on", True)
        self.stats = player_stats(self.st)

        # 界面路由与动画状态
        self.screen = "home"
        self.ui_refs = {}
        self._btn_seq = 0
        self.start_time = time.monotonic()
        self.last_tick = self.start_time

        # 特效列表：粒子、光刃、法阵、飘字、飞行武器
        self.particles = []
        self.slashes = []
        self.rings = []
        self.floats = []
        self.projectiles = []
        self.ambient_motes = []

        # 战斗与界面专用数据占位
        self.battle = None
        self.map_selected = 1
        self.skill_school = "fire"
        self.pet_tab = "pets"
        self.weapon_selected = "fire"
        self.practice = None
        self.exam = None
        self.coding_index = 0
        self.modal_windows = []
        self.embedded_widgets = []

        # 主页背景轮播缓存（Pillow 可用时做平滑淡入淡出）
        self.home_fade_cache = {}
        self.home_map_idx = 0

        # 键盘快捷键：战斗中按 A/B/C/D 选项
        self.root.bind("<Key>", self.on_key)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.show_home()
        self.root.after(33, self.tick)

    # ------------------------------------------------------------------
    # 图片加载缓存
    # ------------------------------------------------------------------
    def img(self, key):
        if key not in self.images:
            path = BASE_DIR / self.manifest[key]
            self.images[key] = tk.PhotoImage(file=str(path))
        return self.images[key]

    # ------------------------------------------------------------------
    # 存档读写
    # ------------------------------------------------------------------
    def load_state(self):
        if SAVE_FILE.exists():
            try:
                saved = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
                st = default_state()
                st.update(saved)
                # 补齐嵌套字典的新增键，防止旧存档缺字段
                for k, v in default_state().items():
                    if isinstance(v, dict) and isinstance(st.get(k), dict):
                        for kk, vv in v.items():
                            st[k].setdefault(kk, vv)
                return st
            except Exception:
                pass
        return default_state()

    def save_state(self):
        try:
            self.st["sound_on"] = self.sound.enabled
            SAVE_FILE.write_text(json.dumps(self.st, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as exc:
            print("存档写入失败：", exc)

    def on_close(self):
        self.save_state()
        for m in list(self.modal_windows):
            try:
                m.destroy()
            except Exception:
                pass
        self.root.destroy()

    # ------------------------------------------------------------------
    # 通用按钮与面板
    # ------------------------------------------------------------------
    def panel(self, x1, y1, x2, y2, fill="#121D33", outline="#4A679A", alpha_tag="ui", r=16, width=2):
        # 阴影底层 + 主面板（纯色叠底保证文字清晰）
        round_rect(self.canvas, x1 + 4, y1 + 5, x2 + 4, y2 + 5, r, fill="#070B14", outline="", tags=(alpha_tag,))
        return round_rect(self.canvas, x1, y1, x2, y2, r, fill=fill, outline=outline, width=width, tags=(alpha_tag,))

    def text(self, x, y, s, size=13, color="#EDF2FF", anchor="nw", bold=False, width=0, tag="ui", mono=False):
        family = MONO if mono else FONT
        font = (family, size, "bold") if bold else (family, size)
        return self.canvas.create_text(x, y, text=s, fill=color, anchor=anchor, font=font, width=width, tags=(tag,))

    def button(self, x, y, w, h, label, cmd, bg="#1C2F52", outline="#5E82C9", fg="#F2F6FF",
               size=12, icon=None, accent=None, sub=None, disabled=False, small_bg=None, extra_tag=None):
        self._btn_seq += 1
        btag = f"btn{self._btn_seq}"
        tags = ("ui", btag) + ((extra_tag,) if extra_tag else ())
        bg_color = "#151E30" if disabled else bg
        ol_color = "#35425C" if disabled else outline
        fg_color = "#77859E" if disabled else fg

        box = round_rect(self.canvas, x, y, x + w, y + h, 11, fill=bg_color, outline=ol_color, width=2, tags=tags)
        if accent and not disabled:
            self.canvas.create_rectangle(x + 4, y + 10, x + 9, y + h - 10, fill=accent, outline="", tags=tags)

        text_x = x + w / 2
        if icon:
            self.canvas.create_image(x + 26, y + h / 2, image=self.img(icon), tags=tags)
            text_x = x + 48 + (w - 48) / 2

        items_text = []
        text_w = max(40, int(w - (62 if icon else 12)))
        if sub:
            # 主标题底对齐于中线上方、副标题顶对齐于中线下方：换行也不会互相重叠
            sub_font = 9 if h < 52 else max(9, size - 3)
            lbl_size = max(10, size - 1) if h < 52 else size
            items_text.append(self.canvas.create_text(
                text_x, y + h * 0.52, text=label, fill=fg_color,
                font=(FONT, lbl_size, "bold"), anchor="s", width=text_w, tags=tags))
            # 用字体引擎实测像素宽度并截断到单行，width=0 禁止换行，确保副标题永不越界
            if not hasattr(self, "_sub_fonts"):
                self._sub_fonts = {}
            if sub_font not in self._sub_fonts:
                import tkinter.font as _tkfont
                self._sub_fonts[sub_font] = _tkfont.Font(root=self.root, family=FONT, size=sub_font)
            sf = self._sub_fonts[sub_font]
            sub_txt = " ".join(str(sub).split())
            if sf.measure(sub_txt) > text_w:
                lo, hi = 0, len(sub_txt)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if sf.measure(sub_txt[:mid] + "…") <= text_w:
                        lo = mid
                    else:
                        hi = mid - 1
                sub_txt = sub_txt[:lo] + "…"
            items_text.append(self.canvas.create_text(
                text_x, y + h * 0.72, text=sub_txt, fill="#A9B9D8",
                font=(FONT, sub_font), anchor="center", width=0, tags=tags))
        else:
            items_text.append(self.canvas.create_text(
                text_x, y + h / 2, text=label, fill=fg_color, font=(FONT, size, "bold"), anchor="center", width=text_w, tags=tags))

        if not disabled:
            def on_enter(_e, b=box, o=ol_color, f=outline):
                self.canvas.itemconfig(b, fill=small_bg or "#294574", outline=f)
                self.canvas.configure(cursor="hand2")
            def on_leave(_e, b=box, orig=bg_color, ol=ol_color):
                self.canvas.itemconfig(b, fill=orig, outline=ol)
                self.canvas.configure(cursor="")
            def on_click(_e):
                self.sound.play("click")
                cmd()

            self.canvas.tag_bind(btag, "<Enter>", on_enter)
            self.canvas.tag_bind(btag, "<Leave>", on_leave)
            self.canvas.tag_bind(btag, "<Button-1>", on_click)
            for it in items_text:
                self.canvas.itemconfig(it, fill=fg_color)
            self.canvas.tag_bind(btag, "<ButtonRelease-1>", lambda _e: None)
        return btag

    def delete_tag(self, tag):
        # 删除某标签下全部画布元素并解绑事件，避免重绘后残留绑定
        for ev in ("<Button-1>", "<Enter>", "<Leave>"):
            try:
                self.canvas.tag_unbind(tag, ev)
            except Exception:
                pass
        self.canvas.delete(tag)

    def clear_screen(self):
        for w in self.embedded_widgets:
            try:
                w.destroy()
            except Exception:
                pass
        self.embedded_widgets = []
        self.canvas.delete("all")
        self.ui_refs = {}
        self.particles.clear()
        self.slashes.clear()
        self.rings.clear()
        self.floats.clear()
        self.projectiles.clear()
        self.ambient_motes = [
            {"x": random.uniform(0, WIDTH), "y": random.uniform(60, 760),
             "vx": random.uniform(-12, 12), "vy": random.uniform(-24, -8),
             "size": random.uniform(1.5, 4), "phase": random.uniform(0, 6)}
            for _ in range(26)
        ]

    def set_bg(self, map_key):
        self.canvas.create_image(0, 0, image=self.img(f"{map_key}_bg"), anchor="nw", tags=("bg",))
        self.canvas.tag_lower("bg")

    def top_bar(self, title, back_cmd=None):
        round_rect(self.canvas, 0, 0, WIDTH, 60, 0, fill="#121A2B", outline="", tags=("ui",))
        self.canvas.create_line(0, 60, WIDTH, 60, fill="#C9A45C", width=1, tags=("ui",))
        self.canvas.create_oval(18, 27, 26, 35, fill="#D3BC8E", outline="", tags=("ui",))
        if hasattr(self, "ptext"):
            self.ptext(34, 14, title, size=19, style="serif", color="#EFE5CF", stroke=0)
        else:
            self.text(34, 16, title, size=17, color="#EFE5CF", bold=True)
        s = self.st
        info = f"Lv.{s['level']} {s['name']}   金币 {s['gold']}   晶石 {s['crystals']}   答对 {s.get('total_correct', 0)}"
        if hasattr(self, "ptext"):
            self.ptext(1064, 20, info, size=11, style="sans", color="#D8D2C6", anchor="ne")
        else:
            self.text(1064, 23, info, size=10, color="#C8D4E8", anchor="ne")
        if back_cmd:
            if hasattr(self, "pbtn"):
                self.pbtn(1080, 12, 86, 36, "返回主页", back_cmd, size=11)
            else:
                self.button(1080, 12, 86, 36, "返回主页", back_cmd, size=11)
        if hasattr(self, "pbtn"):
            self.pbtn(1176, 12, 92, 36, "音效:" + ("开" if self.sound.enabled else "关"), self.toggle_sound, size=10)
        else:
            self.button(1176, 12, 92, 36, "音效:" + ("开" if self.sound.enabled else "关"), self.toggle_sound, size=11)

    def toggle_sound(self):
        self.sound.enabled = not self.sound.enabled
        self.st["sound_on"] = self.sound.enabled
        self.refresh_current_screen()

    def refresh_current_screen(self):
        cur = self.screen
        if cur == "home":
            self.show_home()
        elif cur == "map":
            self.show_map()
        elif cur == "skills":
            self.show_skills(self.skill_school)
        elif cur == "pets":
            self.show_pets_mounts(self.pet_tab)
        elif cur == "weapons":
            self.show_weapons(self.weapon_selected)
        elif cur == "practice":
            self.show_practice_menu()

    # ------------------------------------------------------------------
    # 通用特效发射器（被各系统复用）
    # ------------------------------------------------------------------
    def burst_particles(self, x, y, color, count=32, speed=220):
        for _ in range(count):
            ang = random.uniform(0, math.pi * 2)
            v = random.uniform(0.3, 1.0) * speed
            self.particles.append({
                "x": x, "y": y, "vx": math.cos(ang) * v, "vy": math.sin(ang) * v - 40,
                "life": 0.0, "max": random.uniform(0.45, 0.95), "color": color,
                "r": random.uniform(2, 5.5),
            })

    def add_float(self, x, y, text, color="#FFE066", size=20):
        self.floats.append({"x": x, "y": y, "text": text, "color": color, "size": size, "life": 0.0, "max": 1.15})

    def add_ring(self, x, y, color, r_max=150, duration=0.55, points=8):
        self.rings.append({"x": x, "y": y, "color": color, "r_max": r_max, "life": 0.0, "max": duration, "pts": points})

    def add_slash(self, x, y, color, scale=1.0):
        self.slashes.append({"x": x, "y": y, "color": color, "angle": random.uniform(-0.9, -0.35), "life": 0.0, "max": 0.35, "scale": scale})

    def fire_weapon_projectile(self, weapon_icon, color):
        """主角装备的传说武器化作流光斩向 Boss。"""
        self.projectiles.append({
            "icon": weapon_icon, "color": color, "x0": 480, "y0": 340, "x1": 1020, "y1": 300,
            "life": 0.0, "max": 0.42,
        })

    # ------------------------------------------------------------------
    # 主页（含 7 大风景原画轮播 + 主角形态立绘 + 属性加点）
    # ------------------------------------------------------------------
    def show_home(self):
        self.screen = "home"
        self.battle = None
        self.clear_screen()
        # 默认先铺第 1 张图，tick 中平滑淡入淡出切换 7 张地图
        self.bg_items = [self.canvas.create_image(0, 0, image=self.img("map1_bg"), anchor="nw", tags=("bg",)),
                         self.canvas.create_image(0, 0, image=self.img("map2_bg"), anchor="nw", tags=("bg",))]
        self.canvas.tag_lower("bg")
        # 左侧菜单背板压暗，托住文字按钮
        round_rect(self.canvas, 24, 82, 610, 782, 22, fill="#0D1629", outline="#C9A45C", width=2, tags=("ui",))
        self.canvas.itemconfig(self.bg_items[1], state="hidden")

        self.text(48, 86, "元素神域", size=30, color="#FFE39A", bold=True)
        self.text(268, 98, "Python 试炼传说", size=19, color="#B8D4FF", bold=True)
        self.text(50, 147, "10000 题库驱动 · 七系天赋 · 神宠进化 · 坐骑同行 · 传说神兵", size=11, color="#B9CEF0")

        s = self.st
        menu = [
            ("◆ 世界地图远征", "七大原画地域，击败七位元素之王", self.show_map, "#24467E", "#7FB2FF"),
            ("◆ 七系技能树", "金木水火土光暗 · 做题学修为 · 技能进化", lambda: self.show_skills(), "#342A63", "#B9A0FF"),
            ("◆ 神宠与坐骑", "三大灵宠三阶进化 · 神兽契约与骑乘", lambda: self.show_pets_mounts("pets"), "#213D36", "#6FF0C8"),
            ("◆ 神兵锻造坊", "七把传说神兵 · 残卷收集与锻造试炼", lambda: self.show_weapons(), "#4B2B1E", "#FFAE7A"),
            ("◆ 万题库刷题", "按学派刷题涨修为，附易混点与代码例子", lambda: self.show_practice_menu(), "#1E3352", "#7DC4FF"),
            ("≡ 仿真模拟考", "10 公共基础 + 30 Python，120 分钟规则", self.show_exam_intro, "#23354D", "#9FD8FF"),
            ("◆ 编程实操判题", "15 道高频编程真题，本地自动判题", self.show_coding, "#2B2F45", "#C4CEFF"),
            ("+ 错题本修炼", "攻克历史错题，每答对一题涨恶魔修为", self.show_wrongbook_menu, "#42243A", "#FF8EC6"),
            ("▶ CG 放映室", "本地 MP4 播放器 + 立绘动态画卷演出", self.show_cinema, "#2A2740", "#D2B8FF"),
            ("◆ 新手指南", "七系修为、进化与刷题联动规则一览", self.show_help_dialog, "#243B4B", "#8FE3FF"),
        ]
        for i, (label, sub, cmd, bg, ol) in enumerate(menu):
            col, row = i % 2, i // 2
            x, y = 42 + col * 280, 182 + row * 84
            self.button(x, y, 270, 74, label, cmd, bg=bg, outline=ol, size=13, sub=sub)

        # 底部角色信息与属性加点行
        st_obj = player_stats(s)
        self.text(48, 610, f"生命 {st_obj['max_hp']}  |  攻击 {st_obj['atk']}  |  防御 {st_obj['df']}  |  暴击 {st_obj['crit']}%", size=13, color="#FFD98A", bold=True)
        self.text(48, 636, fit_cn(f"武器：{st_obj['wpn']['name']}  |  槽A：{self.slot_label(s['slot_a'])}  |  槽B：{self.slot_label(s['slot_b'])}", 88), size=10, color="#B8C8E8")
        self.text(48, 660, f"题库正确率：{(s['total_correct']/s['total_answered']*100 if s['total_answered'] else 0):.1f}%   最高连对：{s['max_combo']}   错题本：{len(self.wrong_book)} 题", size=11, color="#B8C8E8")

        self.button(42, 698, 150, 38, "分配属性点", self.show_stat_allocate,
                    bg="#3D3164", outline="#B9A0FF", size=11,
                    sub=(f"可加点数：{s['stat_points']}" if s["stat_points"] else "升级获得 +3 点"))
        self.button(204, 698, 170, 38, "切换主角形态", self.show_hero_forms, bg="#1F365C", outline="#6FB2FF", size=11,
                    sub=data.HERO_FORMS[s["hero_form"] - 1]["name"])
        self.button(386, 698, 204, 38, "修改名字 / 立即存档", self.show_profile_dialog, bg="#1F3A33", outline="#6FF0C8", size=11)

        # 右侧立绘舞台底座光环（动态光环在 tick 中更新）
        round_rect(self.canvas, 760, 78, 1264, 142, 12, fill="#101B30", outline="#C9A45C", width=1, tags=("ui",))
        self.text(774, 88, f"当前形态：{data.HERO_FORMS[s['hero_form'] - 1]['name']}", size=13, color="#FFE39A", bold=True)
        mount_s = "无"
        if s["active_mount"]:
            mount_s = next(m["name"] for m in data.MOUNTS if m["id"] == int(s["active_mount"]))
        self.text(774, 114, f"坐骑同行：{mount_s}   |   出战灵宠：{data.PETS[s['active_pet']]['name'] if s['active_pet'] else '无'}", size=11, color="#9FF3E8")
        round_rect(self.canvas, 960, 758, 1264, 786, 8, fill="#101B30", outline="", tags=("ui",))
        self.text(1248, 771, "背景每 12 秒轮换七大原画地域", size=10, color="#D4E2FF", anchor="ne")

    def slot_label(self, slot):
        if not slot:
            return "未装备"
        sc, idx = slot.rsplit("_", 1)
        sk = data.SCHOOLS[sc]["skills"][int(idx)]
        lv = self.st["skills"].get(slot, 1)
        return f"{sk['names'][lv - 1]} Lv{lv}"

    # ------------------------------------------------------------------
    # 属性加点 / 主角形态切换 / 改名存档（弹窗）
    # ------------------------------------------------------------------
    def open_dialog(self, title, w=680, h=480):
        top = tk.Toplevel(self.root)
        top.title(title)
        top.configure(bg="#111A2E")
        top.resizable(False, False)
        top.transient(self.root)
        # 居中于主窗口
        x = self.root.winfo_rootx() + (WIDTH - w) // 2
        y = self.root.winfo_rooty() + (HEIGHT - h) // 2
        top.geometry(f"{w}x{h}+{x}+{y}")
        top.grab_set()
        self.modal_windows.append(top)
        top.protocol("WM_DELETE_WINDOW", lambda: self.close_dialog(top))
        return top

    def close_dialog(self, top):
        if top in self.modal_windows:
            self.modal_windows.remove(top)
        try:
            top.grab_release()
            top.destroy()
        except Exception:
            pass

    def dlg_label(self, top, text, x, y, size=12, color="#E6EEFF", bold=False, wrap=620):
        lb = tk.Label(top, text=text, bg="#111A2E", fg=color, font=(FONT, size, "bold" if bold else "normal"),
                      justify="left", anchor="w", wraplength=wrap)
        lb.place(x=x, y=y)
        return lb

    def dlg_button(self, top, text, x, y, w, h, cmd, bg="#234070", fg="#FFFFFF"):
        b = tk.Button(top, text=text, command=cmd, bg=bg, fg=fg, activebackground="#3A63A3",
                      activeforeground="#FFFFFF", font=(FONT, 11, "bold"), relief="flat", cursor="hand2")
        b.place(x=x, y=y, width=w, height=h)
        return b

    def show_stat_allocate(self):
        top = self.open_dialog("分配自由属性点", 560, 420)
        self.dlg_label(top, "自由属性点分配", 30, 22, 20, "#FFE39A", True)
        info = tk.Label(top, bg="#111A2E", fg="#AFC6F5", font=(FONT, 13))
        info.place(x=30, y=70)

        def refresh():
            info.config(text=f"剩余可分配点数：{self.st['stat_points']}\n\n"
                            f"当前加成投入：生命体质 {self.st['bonus_hp']} 点  |  力量攻击 {self.st['bonus_atk']} 点  |  坚韧防御 {self.st['bonus_df']} 点\n"
                            f"每点体质 = 生命上限 +15，每点力量 = 攻击 +4，每点坚韧 = 防御 +4")
            for b, key in zip(btns, ("hp", "atk", "df")):
                b.config(state="normal" if self.st["stat_points"] > 0 else "disabled")

        def add_stat(kind):
            if self.st["stat_points"] <= 0:
                return
            self.st["stat_points"] -= 1
            if kind == "hp":
                self.st["bonus_hp"] += 1
            elif kind == "atk":
                self.st["bonus_atk"] += 1
            else:
                self.st["bonus_df"] += 1
            self.stats = player_stats(self.st)
            self.sound.play("ok")
            self.save_state()
            refresh()

        btns = [
            self.dlg_button(top, "＋ 体质（生命）", 30, 210, 150, 48, lambda: add_stat("hp"), "#27472E"),
            self.dlg_button(top, "＋ 力量（攻击）", 205, 210, 150, 48, lambda: add_stat("atk"), "#5A2929"),
            self.dlg_button(top, "＋ 坚韧（防御）", 380, 210, 150, 48, lambda: add_stat("df"), "#264A63"),
        ]
        self.dlg_button(top, "完成", 190, 320, 180, 44, lambda: (self.close_dialog(top), self.refresh_current_screen()))
        refresh()

    def show_hero_forms(self):
        top = self.open_dialog("主角形态与立绘进化", 720, 520)
        self.dlg_label(top, "主角形态进化（满足条件自动解锁，可随时切换）", 28, 20, 18, "#FFE39A", True)
        self.canvas.update_idletasks()
        imgs = []
        for i, form in enumerate(data.HERO_FORMS, 1):
            col = i - 1
            x = 28 + col * 228
            card = tk.Frame(top, bg="#192844", highlightbackground="#C9A45C", highlightthickness=2)
            card.place(x=x, y=70, width=214, height=410)
            unlocked = hero_form_unlocked(self.st, i)
            try:
                im = Image.open(BASE_DIR / self.manifest[form["key"] + "_show"]) if Image else None
                if im:
                    im.thumbnail((190, 200), Image.LANCZOS)
                    photo = ImageTk.PhotoImage(im)
                else:
                    photo = tk.PhotoImage(file=str(BASE_DIR / self.manifest[form["key"] + "_battle"]))
                imgs.append(photo)
                lbl = tk.Label(card, image=photo, bg="#192844")
                lbl.image = photo
                lbl.pack(pady=(6, 2))
            except Exception:
                tk.Label(card, text="立绘加载中", bg="#192844", fg="#fff").pack(pady=50)
            tk.Label(card, text=form["name"], bg="#192844", fg="#FFE39A", font=(FONT, 12, "bold")).pack()
            tk.Label(card, text=f"攻击+{form['bonus_atk']}  防御+{form['bonus_df']}\n\n{form['need_text']}",
                     bg="#192844", fg="#C9D8F7" if unlocked else "#98A6C5", font=(FONT, 9), wraplength=190, justify="center").pack()
            state = "disabled" if not unlocked else "normal"
            cur_mark = "（当前）" if self.st["hero_form"] == i else "切换此形态"
            tk.Button(card, text=cur_mark if unlocked else "未解锁", state=state,
                      command=lambda fid=i: self.select_hero_form(fid, top),
                      bg="#2B528F", fg="white", relief="flat", font=(FONT, 10, "bold")).pack(pady=10)

    def select_hero_form(self, fid, top):
        if hero_form_unlocked(self.st, fid):
            self.st["hero_form"] = fid
            self.stats = player_stats(self.st)
            self.sound.play("win")
            self.save_state()
            self.close_dialog(top)
            self.show_home()

    def show_profile_dialog(self):
        top = self.open_dialog("角色档案与存档", 540, 300)
        self.dlg_label(top, "角色名字：", 30, 32, 14, bold=True)
        entry = tk.Entry(top, font=(FONT, 14), bg="#1C2B48", fg="#FFFFFF", insertbackground="#FFFFFF")
        entry.insert(0, self.st["name"])
        entry.place(x=140, y=28, width=220, height=34)

        def save_and_close():
            val = entry.get().strip()
            if val:
                self.st["name"] = val[:12]
            self.save_state()
            self.sound.play("buy")
            self.close_dialog(top)
            self.show_home()

        self.dlg_button(top, "保存名字并立即存档", 30, 100, 240, 46, save_and_close)
        self.dlg_button(top, "存档进度说明", 290, 100, 210, 46, lambda: self.dlg_label(
            top, "游戏会在打怪结算、学习技能、进化、答题后自动存档。\n存档文件：save_data.json（与 game_gui.py 同目录）。", 30, 170, 11, "#9FE8C8"))
        self.dlg_label(top, "提示：进度保存在本地 JSON 文件，关闭窗口时也会自动保存。", 30, 175, 11, "#AFC6F5")


    def show_help_dialog(self):
        top = self.open_dialog("新手攻略 · 系统联动指南", 860, 620)
        txt = (
            "【核心循环】刷题 / 打怪 → 获得修为、金币、晶石与残卷 → 解锁技能、进化神宠、锻造神兵 → 挑战更高地域！\n\n"
            "1. 七系修为与做题联动：做【基础语法与运算】涨火系修为，做【列表与元组】涨木系修为，做【字符串】涨水系修为，\n"
            "   做【字典与集合】涨金系修为，做【公共基础/流程控制与函数】涨光明修为；错题本答对额外涨恶魔修为！\n"
            "2. 技能进化：每个学派 3 个主动技能，每个可升到 Lv3 神阶（名字、倍率、特效全面升级）。学习条件包含修为、金币、\n"
            "   晶石以及对应分类的累计答对题数（例如火系 Lv3 需该分类累计答对题达标并通关特定地区）——真正靠刷题变强！\n"
            "3. 战斗机制：先点左侧战技按钮选择本次要释放的技能，再点击 A/B/C/D 选项或按键盘 A/B/C/D 作答。答对才释放技能；\n"
            "   答错技能失败、记录错题并遭受怪物反击。注意 Boss 蓄力计数，下回合大招前用护盾、冰冻或水系控制！\n"
            "4. 高门槛获取：传说神兵需要对应地区掉落的残卷 + 学派修为 + 晶石 + 连续答对试炼；灵宠与坐骑需契约/驯服试炼。\n"
            "5. 二级备考规则：模拟考严格按官方 10 道公共基础 + 30 道 Python（每题 1 分，获证需选择题 ≥20 分且总分 ≥60）组卷。\n"
            "6. 本地存档：进度实时保存在同目录 save_data.json，关闭窗口自动存档。"
        )
        self.dlg_label(top, txt, 26, 24, 12, "#E2ECFF", wrap=806)
        self.dlg_button(top, "明白了，开始试炼", 330, 552, 200, 44, lambda: self.close_dialog(top), "#2B528F")

    # ------------------------------------------------------------------
    # 键盘快捷键
    # ------------------------------------------------------------------
    def on_key(self, event):
        ch = (event.char or "").upper()
        if self.screen == "battle" and self.battle and self.battle.get("q"):
            mapping = {"A": 0, "B": 1, "C": 2, "D": 3, "1": 0, "2": 1, "3": 2, "4": 3}
            if ch in mapping:
                self.answer_battle(mapping[ch])

    # ------------------------------------------------------------------
    # 帧循环（30 FPS）：背景切换、立绘呼吸、粒子、光刃、飞行武器、飘字
    # ------------------------------------------------------------------
    def tick(self):
        now = time.monotonic()
        dt = min(0.06, now - self.last_tick)
        self.last_tick = now
        t = now - self.start_time
        c = self.canvas

        # 主页背景平滑交叉淡化
        if self.screen == "home" and self.bg_items:
            cycle = 12.0
            phase = (t % cycle) / cycle
            idx_a = int(t // cycle) % 7
            idx_b = (idx_a + 1) % 7
            fade = 0.0
            if phase > 0.88:
                fade = (phase - 0.88) / 0.12
            # 用预缩放原图做 blend（每 0.08 秒最多重算一次，缓存 7×9 帧）
            if Image is not None and (phase > 0.86 or self.home_map_idx != idx_a):
                if self.home_map_idx != idx_a or now - getattr(self, "_last_fade_t", 0) > 0.1:
                    self._last_fade_t = now
                    step = int(round(fade * 6))  # 0..6 档
                    key = (idx_a, step)
                    if key not in self.home_fade_cache:
                        im1 = self.home_full_img(idx_a)
                        im2 = self.home_full_img(idx_b)
                        blended = Image.blend(im1, im2, step / 6.0)
                        self.home_fade_cache[key] = ImageTk.PhotoImage(blended)
                    c.itemconfig(self.bg_items[0], image=self.home_fade_cache[key])
                    self.home_map_idx = idx_a

        # 动态层重绘
        c.delete("dyn")

        # 环境漂浮光点
        for m in self.ambient_motes:
            m["x"] += m["vx"] * dt
            m["y"] += m["vy"] * dt
            if m["y"] < 50:
                m["y"] = 785
                m["x"] = random.uniform(0, WIDTH)
            if m["x"] < 0 or m["x"] > WIDTH:
                m["x"] = WIDTH / 2
            pulse = 0.5 + 0.5 * math.sin(t * 2.5 + m["phase"])
            col = "#FFE9A6" if pulse > 0.6 else "#8FD8FF"
            r = m["size"]
            c.create_oval(m["x"] - r, m["y"] - r, m["x"] + r, m["y"] + r, fill=col, outline="", tags=("dyn",))

        # 非战斗界面的动态立绘展示区
        if self.screen == "home":
            self.draw_home_actors(t)
        elif self.screen == "cinema_play":
            self.tick_cinema(dt, t)

        # 战斗动态角色
        if self.screen == "battle" and self.battle:
            self.draw_battle_actors(t)

        # 更新粒子
        alive = []
        for p in self.particles:
            p["life"] += dt
            if p["life"] < p["max"]:
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                p["vy"] += 180 * dt
                ratio = 1 - p["life"] / p["max"]
                r = max(1.0, p["r"] * ratio)
                c.create_oval(p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r, fill=p["color"], outline="", tags=("dyn",))
                alive.append(p)
        self.particles = alive

        # 更新法阵光环
        rings_alive = []
        for rg in self.rings:
            rg["life"] += dt
            if rg["life"] < rg["max"]:
                ratio = rg["life"] / rg["max"]
                rad = rg["r_max"] * (0.25 + 0.75 * ratio)
                x, y = rg["x"], rg["y"]
                col = rg["color"]
                c.create_oval(x - rad, y - rad, x + rad, y + rad, outline=col, width=3, tags=("dyn",))
                c.create_oval(x - rad * 0.72, y - rad * 0.72, x + rad * 0.72, y + rad * 0.72, outline="#FFFFFF", width=1, tags=("dyn",))
                pts = []
                for k in range(rg["pts"] * 2):
                    a = k * math.pi / rg["pts"] + t * 3
                    rr = rad * (0.95 if k % 2 == 0 else 0.74)
                    pts.extend([x + math.cos(a) * rr, y + math.sin(a) * rr])
                c.create_polygon(pts, outline=col, fill="", width=2, tags=("dyn",))
                rings_alive.append(rg)
        self.rings = rings_alive

        # 更新剑气光刃
        slashes_alive = []
        for sl in self.slashes:
            sl["life"] += dt
            if sl["life"] < sl["max"]:
                ratio = 1 - sl["life"] / sl["max"]
                x, y = sl["x"], sl["y"]
                length = 260 * sl["scale"] * ratio
                dx, dy = math.cos(sl["angle"]) * length, math.sin(sl["angle"]) * length
                c.create_line(x - dx / 2, y - dy / 2, x + dx / 2, y + dy / 2, fill=sl["color"], width=12, capstyle="round", tags=("dyn",))
                c.create_line(x - dx / 2, y - dy / 2, x + dx / 2, y + dy / 2, fill="#FFFFFF", width=4, capstyle="round", tags=("dyn",))
                slashes_alive.append(sl)
        self.slashes = slashes_alive

        # 更新飞行武器
        proj_alive = []
        for pr in self.projectiles:
            pr["life"] += dt
            ratio = pr["life"] / pr["max"]
            if ratio < 1.0:
                px = pr["x0"] + (pr["x1"] - pr["x0"]) * ratio
                py = pr["y0"] + (pr["y1"] - pr["y0"]) * ratio - math.sin(ratio * math.pi) * 90
                c.create_oval(px - 38, py - 38, px + 38, py + 38, fill=pr["color"], outline="#FFFFFF", width=2, stipple="gray50", tags=("dyn",))
                c.create_image(px, py, image=self.img(pr["icon"]), tags=("dyn",))
                proj_alive.append(pr)
        self.projectiles = proj_alive

        # 更新伤害飘字
        floats_alive = []
        for fl in self.floats:
            fl["life"] += dt
            if fl["life"] < fl["max"]:
                yy = fl["y"] - fl["life"] * 58
                c.create_text(fl["x"] + 2, yy + 2, text=fl["text"], fill="#0A0E1A",
                              font=(FONT, fl["size"], "bold"), tags=("dyn",))
                c.create_text(fl["x"], yy, text=fl["text"], fill=fl["color"],
                              font=(FONT, fl["size"], "bold"), tags=("dyn",))
                floats_alive.append(fl)
        self.floats = floats_alive

        # 保证层级：背景 < 动态立绘与特效 < 固定 UI 面板与按钮
        c.tag_lower("bg")
        c.tag_lower("dyn", "ui")
        c.tag_raise("ui")

        # 战斗 UI 平滑血条更新
        if self.screen == "battle" and self.battle:
            self.update_battle_bars(dt)
        if self.screen == "exam" and self.exam and not self.exam.get("submitted"):
            self.update_exam_timer()

        self.root.after(33, self.tick)

    def home_full_img(self, idx):
        if not hasattr(self, "_home_full_cache"):
            self._home_full_cache = {}
        if idx not in self._home_full_cache:
            im = Image.open(BASE_DIR / self.manifest[f"map{idx + 1}_bg"]).convert("RGB")
            self._home_full_cache[idx] = im
        return self._home_full_cache[idx]

    def draw_home_actors(self, t):
        c = self.canvas
        s = self.st
        hero_key = data.HERO_FORMS[s["hero_form"] - 1]["key"] + "_show"
        bob = math.sin(t * 2.1) * 7

        # 地面旋转法阵光环
        rx, ry = 1000, 742
        for ring_i, (rad_x, rad_y, col) in enumerate([(220, 42, "#C9A45C"), (175, 32, "#7FD8FF")]):
            spin = t * (0.8 if ring_i == 0 else -1.1)
            c.create_oval(rx - rad_x, ry - rad_y, rx + rad_x, ry + rad_y, outline=col, width=2, tags=("dyn",))
            for k in range(10):
                a = spin + k * math.pi / 5
                px, py = rx + math.cos(a) * rad_x, ry + math.sin(a) * rad_y
                c.create_oval(px - 3, py - 3, px + 3, py + 3, fill=col, outline="", tags=("dyn",))

        # 坐骑同行立绘（站在勇者右后方）
        if s["active_mount"]:
            mk = f"mount{s['active_mount']}_show"
            c.create_image(1130, 735, image=self.img(mk), anchor="s", tags=("dyn",))

        # 主角立绘
        c.create_image(960, 736 + bob, image=self.img(hero_key), anchor="s", tags=("dyn",))

        # 出战宠物悬浮在主角左肩旁
        if s["active_pet"] and s["pets"][s["active_pet"]]["owned"]:
            pk = f"pet_{s['active_pet']}_{s['pets'][s['active_pet']]['stage']}"
            py = 560 + math.sin(t * 3.4) * 12
            c.create_oval(768, py - 64, 876, py + 54, fill="#294A78", outline="#7FD8FF", width=2, stipple="gray50", tags=("dyn",))
            c.create_image(822, py - 8, image=self.img(pk), anchor="center", tags=("dyn",))

    # ==================================================================
    # 世界地图：七大原画地域
    # ==================================================================
    def show_map(self):
        self.screen = "map"
        self.clear_screen()
        self.set_bg("map1")
        # 半透明深色整屏遮罩，突出七张地图缩略卡
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0B1324", outline="", tags=("ui",))
        self.top_bar("世界地图 · 七大试炼地域", self.show_home)

        for idx, reg in enumerate(data.REGIONS):
            col, row = idx % 4, idx // 4
            x = 24 + col * 314
            y = 78 + row * 266
            w, h = 292, 250
            is_sel = self.map_selected == reg["id"]
            checks = region_unlock_checks(self.st, reg)
            unlocked = all(ok for _, ok in checks)

            border = "#FFD66E" if is_sel else ("#5ECF8B" if unlocked else "#44536E")
            self.panel(x, y, x + w, y + h, fill="#16233C" if unlocked else "#121A2B", outline=border, width=3 if is_sel else 2)
            self.canvas.create_image(x + 13, y + 10, image=self.img(f"{reg['key']}_card"), anchor="nw", tags=("ui",))

            badge_col = "#6FF0A8" if unlocked else "#D7B57A"
            badge_txt = "√ 可远征" if unlocked else "【未解锁】未解锁"
            self.text(x + 16, y + 123, reg["name"], size=15, color="#FFE39A", bold=True)
            self.text(x + w - 16, y + 127, badge_txt, size=10, color=badge_col, anchor="ne")
            self.text(x + 16, y + 152, f"推荐 Lv{reg['rec_lv']}  ·  残卷：{reg['shard_name']}", size=10, color="#B8CBF0")

            # 3 个小关卡进度圆点
            for s_i in (1, 2, 3):
                cleared = has_cleared(self.st, reg["id"], s_i)
                cx = x + 24 + (s_i - 1) * 30
                self.canvas.create_oval(cx - 9, y + 184, cx + 9, y + 202, fill="#2F8F5B" if cleared else "#2B3D5E",
                                        outline="#9FF0BD" if cleared else "#5A739E", width=2, tags=("ui",))
                self.text(cx, y + 193, str(s_i), size=9, color="#FFFFFF", anchor="center", bold=True)
            self.text(x + w - 16, y + 186, "击败顺序解锁关卡", size=10, color="#8FA4CC", anchor="ne")
            self.button(x + 12, y + 212, w - 24, 30, "查看详情与出征 →", lambda rid=reg["id"]: self.select_region(rid),
                        bg="#22406B" if unlocked else "#1E2B42", size=11)

        # 第 8 个格子放「神铁熔炉」与远征指南
        gx, gy, gw, gh = 24 + 3 * 314, 78 + 266, 292, 250
        self.panel(gx, gy, gx + gw, gy + gh, fill="#221B38", outline="#B98CFF", width=2)
        self.text(gx + 18, gy + 18, "◆ 神铁熔炉与补给", size=16, color="#E2C8FF", bold=True)
        self.text(gx + 18, gy + 52, f"混沌神铁：{self.st['iron']}（打高难度领主掉落）\n作用：兑换任意地区的武器残卷",
                  size=11, color="#CFC4EC")
        self.button(gx + 16, gy + 112, gw - 32, 48, "残卷兑换（晶石 / 神铁）", self.show_iron_exchange,
                    bg="#3C2D63", outline="#B98CFF", size=11)
        self.button(gx + 16, gy + 172, gw - 32, 48, "晶石补给商城", self.show_crystal_shop,
                    bg="#243B5E", outline="#7FB2FF", size=11, sub="金币与神魂晶石互换")

        self.draw_map_detail()

    def select_region(self, rid):
        self.map_selected = rid
        self.show_map()

    def draw_map_detail(self):
        for item in self.canvas.find_withtag("map_detail"):
            self.canvas.delete(item)
        reg = data.REGIONS[self.map_selected - 1]
        x1, y1, x2, y2 = 24, 614, 1256, 786
        round_rect(self.canvas, x1, y1, x2, y2, 16, fill="#101C32", outline="#C9A45C", width=2, tags=("ui", "map_detail"))
        self.text(x1 + 22, y1 + 12, f"【{reg['name']}】 {reg['en']}", size=16, color="#FFE39A", bold=True, tag="ui")
        self.text(x1 + 22, y1 + 40, reg["scenery_desc"], size=12, color="#C9DAF8", tag="ui")
        self.text(x1 + 22, y1 + 66, f"属性：{data.SCHOOLS[reg['elem']]['name']}系  |  掉落：{reg['shard_name']}、神魂晶石、金币与经验", size=12, color="#8FE8C0", tag="ui")
        checks = region_unlock_checks(self.st, reg)
        if all(ok for _, ok in checks):
            self.text(x1 + 22, y1 + 96, "√ 地区已解锁！建议答对率保持 60% 以上挑战高阶关卡。", size=12, color="#6FF0A8", bold=True, tag="ui")
        else:
            missing = "；".join(t for t, ok in checks if not ok)
            wrapped_miss = "\n".join(wrap_cn("解锁条件未满足：" + missing, 74)[:2])
            self.text(x1 + 22, y1 + 90, wrapped_miss, size=11, color="#FFB38A", tag="ui")

        # 三个关卡按钮
        for s_i in (1, 2, 3):
            bx = x1 + 650 + (s_i - 1) * 186
            prev_ok = s_i == 1 or has_cleared(self.st, reg["id"], s_i - 1)
            can = all(ok for _, ok in checks) and prev_ok
            cleared = has_cleared(self.st, reg["id"], s_i)
            label = f"第{s_i}关 {reg['stage_names'][s_i - 1][:5]}"
            sub = ("√ 已通关·可重刷" if cleared else ("◆ 点击出征挑战" if can else "【未解锁】未解锁"))
            self.button(bx, y1 + 22, 174, 114, label,
                        lambda rid=reg["id"], stg=s_i: self.start_battle(rid, stg),
                        bg="#2B4B7C" if s_i < 3 else "#573242", outline="#8CC4FF" if s_i < 3 else "#FF8E9E",
                        size=12, sub=sub, disabled=not can)

    def show_iron_exchange(self):
        top = self.open_dialog("神铁熔炉 · 残卷与晶石兑换", 640, 440)
        self.dlg_label(top, "在这里用富余的晶石或混沌神铁兑换指定残卷", 26, 20, 17, "#FFE39A", True)
        info = tk.Label(top, bg="#111A2E", fg="#B8D4FF", font=(FONT, 12))
        info.place(x=26, y=62)

        def refresh():
            sh = self.st["shards"]
            txt = f"当前：晶石 {self.st['crystals']}   混沌神铁 {self.st['iron']}\n残卷持有："
            txt += "  ".join(f"{data.SCHOOLS[k]['name']}:{sh[k]}" for k in data.SCHOOL_ORDER)
            info.config(text=txt)

        for i, sk in enumerate(data.SCHOOL_ORDER):
            row, col = i % 4, i // 4
            x, y = 26 + col * 148, 128 + row * 110
            sk_name = data.SCHOOLS[sk]["name"]

            def buy_crystal_s(skill=sk):
                if self.st["crystals"] >= 5:
                    self.st["crystals"] -= 5
                    self.st["shards"][skill] += 1
                    self.sound.play("buy")
                    self.save_state()
                    refresh()
                    self.show_map()

            def buy_iron(skill=sk):
                if self.st["iron"] >= 2:
                    self.st["iron"] -= 2
                    self.st["shards"][skill] += 1
                    self.sound.play("buy")
                    self.save_state()
                    refresh()
                    self.show_map()

            self.dlg_label(top, f"{sk_name}系残卷", x, y - 10, 11, "#FFE39A", True)
            self.dlg_button(top, "5晶石换1张", x, y + 22, 140, 32, buy_crystal_s, "#2A4675")
            self.dlg_button(top, "2神铁换1张", x, y + 58, 140, 32, buy_iron, "#4A316B")

        def to_iron():
            if self.st["crystals"] >= 10:
                self.st["crystals"] -= 10
                self.st["iron"] += 1
                self.save_state()
                refresh()

        self.dlg_button(top, "10 神魂晶石 → 熔炼 1 块混沌神铁", 160, 372, 320, 40, to_iron, "#5A3B22")
        refresh()

    def show_crystal_shop(self):
        top = self.open_dialog("晶石与金币兑换所", 540, 300)
        self.dlg_label(top, "在金币与神魂晶石之间调剂资源（兑换比例偏贵，谨慎使用）", 26, 24, 13, "#B8D4FF")

        def swap_gold_to_crystal():
            if self.st["gold"] >= 300:
                self.st["gold"] -= 300
                self.st["crystals"] += 2
                self.st["crystal_total"] += 2
                self.sound.play("buy")
                self.save_state()
                self.show_map()

        def swap_crystal_to_gold():
            if self.st["crystals"] >= 3:
                self.st["crystals"] -= 3
                self.st["gold"] += 320
                self.sound.play("buy")
                self.save_state()
                self.show_map()

        self.dlg_button(top, "300 金币 → 2 神魂晶石", 40, 90, 210, 52, swap_gold_to_crystal, "#2A4B7A")
        self.dlg_button(top, "3 神魂晶石 → 320 金币", 285, 90, 210, 52, swap_crystal_to_gold, "#4E3B24")
        self.dlg_label(top, "刷 Boss 第 3 关（地区之王）是获取晶石和残卷最主要的途径！", 40, 180, 12, "#9FE8C8")

    # ==================================================================
    # 回合制战斗系统（全立绘 + 学派克制 + 技能特效）
    # ==================================================================
    def start_battle(self, r_id, stage):
        self.battle_token = getattr(self, "battle_token", 0) + 1
        reg = data.REGIONS[r_id - 1]
        self.stats = player_stats(self.st)
        s = self.stats

        hp_mult = 0.68 if stage == 1 else (0.88 if stage == 2 else 1.2)
        atk_mult = 0.76 if stage == 1 else (0.90 if stage == 2 else 1.12)
        df_mult = 0.85 if stage == 1 else (1.0 if stage == 2 else 1.25)
        boss_hp = int((150 + 125 * (r_id - 1)) * hp_mult)
        boss_atk = int((17 + 7.2 * (r_id - 1)) * atk_mult)
        boss_df = int((3 + 2.4 * (r_id - 1)) * df_mult)

        self.battle = {
            "r": r_id, "stage": stage, "region": reg,
            "boss_name": reg["stage_names"][stage - 1], "boss_school": reg["elem"],
            "boss_img": f"{reg['boss_img']}_s{stage}",
            "boss_hp": boss_hp, "boss_max_hp": boss_hp, "boss_disp_hp": boss_hp,
            "boss_atk": boss_atk, "boss_df": boss_df,
            "hero_hp": s["max_hp"], "hero_disp_hp": s["max_hp"], "hero_max_hp": s["max_hp"],
            "mp": 55, "max_mp": 100, "shield": s["shield_start"],
            "combo": 0, "round_no": 1, "answered": 0, "correct": 0, "gold_earned": 0,
            "pet_cd": 0, "boss_cd": 3, "weaken_turns": 0, "fortify_turns": 0, "burn_turns": 0, "burn_dmg": 0,
            "pending_action": "skill_a" if self.st["slot_a"] else "basic",
            "q": None, "locked": False, "over": False,
            "log": [f"踏入【{reg['name']}】，遭遇 {reg['stage_names'][stage - 1]}！"],
            "hero_hit_t": -10, "boss_hit_t": -10, "hero_shake_t": -10, "boss_shake_t": -10, "pet_hit_t": -10,
            "end_time": 0,
        }
        # 保证开场所准备动作可用
        if self.battle["pending_action"] == "skill_a" and not self.st["slot_a"]:
            self.battle["pending_action"] = "basic"

        self.screen = "battle"
        self.clear_screen()
        self.set_bg(reg["key"])
        self.build_battle_static_ui()
        self.next_battle_question()

    def build_battle_static_ui(self):
        b = self.battle
        reg = b["region"]
        # 顶部信息栏
        round_rect(self.canvas, 0, 0, WIDTH, 58, 0, fill="#0D1629", outline="", tags=("ui",))
        self.canvas.create_rectangle(0, 56, WIDTH, 58, fill="#C9A45C", outline="", tags=("ui",))
        self.text(18, 16, f"{reg['name']} · 第{b['stage']}关", size=16, color="#FFE39A", bold=True)
        self.text(300, 19, f"金币 {self.st['gold']}   晶石 {self.st['crystals']}   药剂×{self.st['potions']}   击败 {self.st['boss_kills']} Boss", size=12, color="#E0EAFF")
        self.button(1082, 10, 86, 38, "撤退", self.flee_battle, size=11, bg="#4B2530", outline="#E87878")
        self.button(1176, 10, 90, 38, "音效" + ("开" if self.sound.enabled else "关"), self.toggle_battle_sound, size=11)

        # 血条框（血条填充部分在 update_battle_bars 中平滑更新）
        self.panel(242, 66, 592, 118, fill="#111B30", outline="#4C8C66", r=12, width=2)
        self.ui_refs["hero_hp_bg"] = self.canvas.create_rectangle(252, 90, 582, 110, fill="#23314A", outline="", tags=("ui",))
        self.ui_refs["hero_hp"] = self.canvas.create_rectangle(252, 90, 582, 110, fill="#48D17C", outline="", tags=("ui",))
        self.ui_refs["hero_hp_txt"] = self.text(417, 100, "", size=11, color="#FFFFFF", anchor="center", bold=True)
        self.text(252, 73, f"Lv.{self.st['level']} {self.st['name']}", size=10, color="#BFE8CE", bold=True)
        self.ui_refs["shield_txt"] = self.text(580, 73, "", size=10, color="#9FE8FF", anchor="ne")

        self.panel(868, 66, 1236, 118, fill="#241423", outline="#C95B6B", r=12, width=2)
        self.ui_refs["boss_hp_bg"] = self.canvas.create_rectangle(878, 90, 1226, 110, fill="#3A2330", outline="", tags=("ui",))
        self.ui_refs["boss_hp"] = self.canvas.create_rectangle(878, 90, 1226, 110, fill="#F05768", outline="", tags=("ui",))
        self.ui_refs["boss_hp_txt"] = self.text(1052, 100, "", size=11, color="#FFFFFF", anchor="center", bold=True)
        sc_name = data.SCHOOLS[b["boss_school"]]["name"]
        self.text(878, 73, f"【{b['boss_name']}】 {sc_name}系", size=10, color="#FFC9CE", bold=True)
        self.ui_refs["boss_state_txt"] = self.text(1224, 73, "", size=10, color="#FFD98A", anchor="ne")

        # 右侧连击/法力与战斗日志面板
        self.panel(1064, 492, 1272, 792, fill="#101B30", outline="#5A78AD", r=12)
        self.ui_refs["combo_txt"] = self.text(1168, 518, "连击 ×0", size=14, color="#FFD66E", anchor="center", bold=True)
        self.canvas.create_rectangle(1076, 546, 1260, 564, fill="#1F3052", outline="", tags=("ui",))
        self.ui_refs["mp_bar"] = self.canvas.create_rectangle(1076, 546, 1180, 564, fill="#4AA8FF", outline="", tags=("ui",))
        self.ui_refs["mp_txt"] = self.text(1168, 555, "", size=10, color="#FFFFFF", anchor="center", bold=True)
        self.ui_refs["charge_txt"] = self.text(1076, 575, "", size=10, color="#FFAE8A")
        self.text(1076, 598, "战况记录", size=11, color="#FFE39A", bold=True)
        self.ui_refs["log_txt"] = self.text(1076, 618, "", size=9, color="#CFDDF8")

        # 左侧指令面板底
        self.panel(8, 492, 216, 792, fill="#101B30", outline="#5A78AD", r=12)
        self.text(112, 508, "战技指令（选后答题释放）", size=10, color="#FFE39A", anchor="center", bold=True)

        # 题目卡片底
        self.panel(224, 492, 1056, 792, fill="#0E192E", outline="#C9A45C", r=14, width=2)
        self.ui_refs["q_head"] = self.text(242, 505, "", size=11, color="#9EC3FF", bold=True)
        self.ui_refs["q_text"] = self.text(242, 526, "", size=14, color="#F4F7FF", bold=True)
        self.ui_refs["armed_txt"] = self.text(1038, 506, "", size=11, color="#FFE39A", anchor="ne")

    def toggle_battle_sound(self):
        self.sound.enabled = not self.sound.enabled
        self.st["sound_on"] = self.sound.enabled
        # 简单重绘顶部按钮（通过重进同阶段静态底过重，这里直接重绘战斗屏并保持状态）
        # 保存当前战斗引用，仅重建 UI 层
        b = self.battle
        self.canvas.delete("ui")
        self.build_battle_static_ui()
        if b["q"] and not b["over"]:
            self.render_battle_question()
        self.rebuild_battle_buttons()

    def next_battle_question(self):
        b = self.battle
        if not b or b["over"]:
            return
        # 每第 4 题穿插一道综合题或公共基础，保证二级全科覆盖
        if b["answered"] % 4 == 3:
            cats = None
        else:
            cats = data.SCHOOLS[b["boss_school"]]["categories"]
        b["q"] = self.deck.draw(cats)
        b["locked"] = False
        # 若当前准备释放的技能蓝不够，自动切回普攻
        action = b["pending_action"]
        if action in ("skill_a", "skill_b"):
            sk_slot = self.st["slot_a"] if action == "skill_a" else self.st["slot_b"]
            if not sk_slot:
                b["pending_action"] = "basic"
            else:
                sc, si = sk_slot.rsplit("_", 1)
                sk_lv = self.st["skills"].get(sk_slot, 1)
                cost_mp = data.SCHOOLS[sc]["skills"][int(si)]["mp"]
                if b["mp"] < cost_mp:
                    b["pending_action"] = "basic"
        elif b["pending_action"] == "pet":
            if b["pet_cd"] > 0 or not (self.st["active_pet"] and self.st["pets"][self.st["active_pet"]]["owned"]):
                b["pending_action"] = "basic"
        self.render_battle_question()
        self.rebuild_battle_buttons()

    def render_battle_question(self):
        b = self.battle
        q = b["q"]
        if not q:
            return
        diff_stars = "★" * q["difficulty"] + "☆" * (3 - q["difficulty"])
        self.canvas.itemconfig(self.ui_refs["q_head"],
                               text=f"[{q['category']} · {diff_stars}]  第 {b['round_no']} 回合")
        text = q["question"]
        lines = wrap_cn(text, 76)
        size = 14 if len(lines) <= 2 else (12 if len(lines) == 3 else 11)
        show = "\n".join(lines[:4])
        self.canvas.itemconfig(self.ui_refs["q_text"], text=show, font=(FONT, size, "bold"))

        action_names = {
            "basic": "普攻·回蓝25",
            "skill_a": "技能A：" + self.slot_label(self.st["slot_a"]),
            "skill_b": "技能B：" + self.slot_label(self.st["slot_b"]),
            "pet": f"宠物助战：{data.PETS[self.st['active_pet']]['assist_name'] if self.st['active_pet'] else ''}",
        }
        self.canvas.itemconfig(self.ui_refs["armed_txt"], text="本次答对释放 → " + action_names.get(b["pending_action"], ""))

        # 重绘四个选项卡
        self.delete_tag("opt_dyn")
        letters = ["A", "B", "C", "D"]
        pos = [(238, 618), (648, 618), (238, 706), (648, 706)]
        for i, (ox, oy) in enumerate(pos):
            self.draw_option_card(ox, oy, 396, 80, letters[i], q["options"][i], i)

    def draw_option_card(self, x, y, w, h, letter, content, idx):
        btag = f"opt_btn_{idx}_{time.monotonic_ns() % 100000}"
        tags = ("ui", "opt_dyn", btag)
        armed = self.battle["pending_action"]
        border = "#8AC8FF" if armed == "basic" else "#C9A45C"
        box = round_rect(self.canvas, x, y, x + w, y + h, 12, fill="#1B2D4D", outline=border, width=2, tags=tags)
        self.canvas.create_oval(x + 12, y + h / 2 - 17, x + 46, y + h / 2 + 17, fill="#2E528F", outline="#8EC2FF", width=2, tags=tags)
        self.canvas.create_text(x + 29, y + h / 2, text=letter, fill="#FFFFFF", font=(FONT, 13, "bold"), tags=tags)
        s = str(content)
        units = 66
        lines = wrap_cn(s, units)
        fsize = 13 if len(lines) <= 1 and len(s) < 28 else (11 if len(lines) <= 2 else 10)
        shown = make_lines_text(lines, 3 if fsize <= 11 else 2)
        self.canvas.create_text(x + 58, y + h / 2, text=shown, fill="#EEF4FF", font=(FONT, fsize, "bold"),
                                anchor="w", justify="left", tags=tags)
        self.canvas.tag_bind(btag, "<Enter>", lambda _e, i=box: self.canvas.itemconfig(i, fill="#2A4A7F"))
        self.canvas.tag_bind(btag, "<Leave>", lambda _e, i=box: self.canvas.itemconfig(i, fill="#1B2D4D"))
        self.canvas.tag_bind(btag, "<Button-1>", lambda _e, i=idx: self.answer_battle(i))

    def rebuild_battle_buttons(self):
        self.delete_tag("bbtn")
        b = self.battle
        s = self.st
        bx, bw, bh = 14, 196, 40

        def arm(act):
            b["pending_action"] = act
            self.render_battle_question()
            self.rebuild_battle_buttons()

        def skill_btn(idx, slot):
            slot_id = s["slot_a"] if slot == "a" else s["slot_b"]
            if not slot_id:
                return f"技能槽{'A' if slot == 'a' else 'B'}（空）", "去技能树装备", False
            sc, si = slot_id.rsplit("_", 1)
            lv = s["skills"].get(slot_id, 1)
            sk = data.SCHOOLS[sc]["skills"][int(si)]
            cost = sk["mp"]
            name = sk["names"][lv - 1]
            label = f"{'A' if slot == 'a' else 'B'}·{name[:5]}"
            return label, f"{data.SCHOOLS[sc]['name']}系Lv{lv} · {cost}蓝", b["mp"] >= cost

        items = [("普攻·斩击", "+25法力", True, "basic")]
        for slot in ("a", "b"):
            lb, sub, ok = skill_btn(0, slot)
            items.append((lb, sub, ok, f"skill_{slot}"))
        pet_ok = bool(s["active_pet"] and s["pets"][s["active_pet"]]["owned"] and b["pet_cd"] == 0)
        pet_name = "宠物助战"
        if s["active_pet"]:
            pet_name = f"助战·{data.PETS[s['active_pet']]['assist_name'][:4]}"
        pet_sub = "冷却中(%d回合)" % b["pet_cd"] if b["pet_cd"] > 0 else ("答对触发" if pet_ok else "无出战灵宠")
        items.append((pet_name, pet_sub, pet_ok, "pet"))
        items.append((f"圣愈药剂 ×{s['potions']}", "立即回血40%", s["potions"] > 0, "potion"))
        items.append(("营地补给", "买药/回城休整", True, "supply"))

        for i, (lb, sub, ok, act) in enumerate(items):
            y = 528 + i * 43
            if act == "potion":
                cmd = self.use_battle_potion
                bg = "#274733"
                ol = "#7CE89B"
            elif act == "supply":
                cmd = self.show_battle_supply
                bg = "#2B3552"
                ol = "#8FA8D8"
            else:
                selected = b["pending_action"] == act
                bg = "#3C5C99" if selected else "#1D3054"
                ol = "#FFE066" if selected else "#5E82C9"
                cmd = (lambda a=act, can=ok: arm(a) if can else self.add_log("条件不足，暂时无法使用该战技。"))
            self.button(bx, y, bw, bh, lb, cmd, bg=bg, outline=ol, size=11, sub=sub, disabled=not ok, extra_tag="bbtn")

    def add_log(self, msg):
        if not self.battle:
            return
        logs = self.battle["log"]
        for seg in str(msg).split("\n"):
            wrapped = wrap_cn(seg, 23)
            for w in wrapped:
                logs.append(w)
        self.canvas.itemconfig(self.ui_refs["log_txt"], text="\n".join(logs[-10:]))

    def update_battle_bars(self, dt):
        b = self.battle
        # 血条平滑过渡
        for key in ("hero", "boss"):
            cur = b[key + "_disp_hp"]
            target = max(0, b[key + "_hp"])
            if abs(cur - target) > 0.5:
                cur += (target - cur) * min(1.0, dt * 10)
                b[key + "_disp_hp"] = cur
            else:
                b[key + "_disp_hp"] = target
            ratio = max(0.0, b[key + "_disp_hp"] / b[key + "_max_hp"])
            x1, x2 = (252, 582) if key == "hero" else (878, 1226)
            nx2 = x1 + (x2 - x1) * ratio
            self.canvas.coords(self.ui_refs[key + "_hp"], x1, 90, max(x1 + 1, nx2), 110)

        self.canvas.itemconfig(self.ui_refs["hero_hp_txt"], text=f"{max(0, b['hero_hp'])} / {b['hero_max_hp']}")
        self.canvas.itemconfig(self.ui_refs["boss_hp_txt"], text=f"{max(0, b['boss_hp'])} / {b['boss_max_hp']}")
        self.canvas.itemconfig(self.ui_refs["shield_txt"], text=f"护盾 {b['shield']}" if b["shield"] > 0 else "")
        st_list = []
        if b["burn_turns"] > 0:
            st_list.append(f"灼烧{b['burn_turns']}")
        if b["weaken_turns"] > 0:
            st_list.append(f"虚弱{b['weaken_turns']}")
        self.canvas.itemconfig(self.ui_refs["boss_state_txt"], text=" ".join(st_list))

        mp_ratio = max(0, min(1, b["mp"] / b["max_mp"]))
        self.canvas.coords(self.ui_refs["mp_bar"], 1076, 546, max(1076.5, 1076 + 184 * mp_ratio), 564)
        self.canvas.itemconfig(self.ui_refs["mp_txt"], text=f"法力 MP {int(b['mp'])}/100")
        self.canvas.itemconfig(self.ui_refs["combo_txt"], text=f"连击 ×{b['combo']}")
        charge_s = "【警报】Boss 下回合大招！" if b["boss_cd"] == 1 else f"Boss 蓄力计数：{b['boss_cd']}"
        self.canvas.itemconfig(self.ui_refs["charge_txt"], text=charge_s, fill="#FF8F7A" if b["boss_cd"] == 1 else "#AFC6F5")

    def draw_battle_actors(self, t):
        c = self.canvas
        b = self.battle
        now = time.monotonic()

        # 角色脚底阴影与光环
        for cx, rx, col in ((76, 60, "#6B4226"), (245, 92, "#4A6B9B"), (455, 110, "#C9A45C"), (1020, 130, "#C0455E")):
            c.create_oval(cx - rx, 468, cx + rx, 492, fill="#0B1020", outline=col, width=2, tags=("dyn",))

        # 灵宠位置与动画
        if self.st["active_pet"] and self.st["pets"][self.st["active_pet"]]["owned"]:
            pk = f"pet_{self.st['active_pet']}_{self.st['pets'][self.st['active_pet']]['stage']}"
            pt = now - b["pet_hit_t"]
            lunge = 160 * math.sin(pt / 0.45 * math.pi) if 0 <= pt < 0.45 else 0
            py = 480 - (24 + 12 * math.sin(t * 3.2)) * (0 if lunge else 1)
            c.create_image(76 + lunge * 1.5, py, image=self.img(pk), anchor="s", tags=("dyn",))

        # 坐骑立绘
        if self.st["active_mount"]:
            mk = f"mount{self.st['active_mount']}_side"
            c.create_image(245, 482, image=self.img(mk), anchor="s", tags=("dyn",))

        # 主角立绘（突刺与受击抖动）
        ht = now - b["hero_hit_t"]
        hero_dx = 65 * math.sin(ht / 0.36 * math.pi) if 0 <= ht < 0.36 else 0
        st = now - b["hero_shake_t"]
        shake_x = random.uniform(-9, 9) if 0 <= st < 0.25 else 0
        hero_key = data.HERO_FORMS[self.st["hero_form"] - 1]["key"] + "_battle"
        # 主角待机呼吸法阵
        c.create_oval(455 - 95, 474, 455 + 95, 490, outline="#6BB8FF", width=1, tags=("dyn",))
        c.create_image(455 + hero_dx + shake_x, 484 + math.sin(t * 2.5) * 3, image=self.img(hero_key), anchor="s", tags=("dyn",))

        # Boss 立绘（蓄力时脚下出现预警红圈）
        bt = now - b["boss_hit_t"]
        boss_dx = -65 * math.sin(bt / 0.4 * math.pi) if 0 <= bt < 0.4 else 0
        bst = now - b["boss_shake_t"]
        b_shake = random.uniform(-11, 11) if 0 <= bst < 0.3 else 0
        if b["boss_cd"] == 1:
            pulse = 0.5 + 0.5 * math.sin(t * 10)
            rad = 120 + 14 * pulse
            c.create_oval(1020 - rad, 478 - 12, 1020 + rad, 492 + 6, outline="#FF4D5E", width=4, tags=("dyn",))
        if b["boss_hp"] > 0:
            pass
        if b["weaken_turns"] > 0:
            c.create_oval(1020 - 130, 150, 1020 + 130, 490, outline="#C26BFF", width=3, tags=("dyn",))
        c.create_image(1020 + boss_dx + b_shake, 486 + math.sin(t * 1.9) * 3, image=self.img(b["boss_img"]), anchor="s", tags=("dyn",))

        # 装备的是传说武器时，在主角身侧悬浮一柄召唤神兵
        wpn = player_stats(self.st)["wpn"]
        if wpn.get("icon"):
            wy = 290 + math.sin(t * 2.8) * 10
            c.create_oval(594, wy - 46, 682, wy + 46, outline=wpn.get("color", "#FFD66E"), width=2, tags=("dyn",))
            c.create_image(638, wy, image=self.img(wpn["icon"]), tags=("dyn",))

    # ------------------------------------------------------------------
    # 答题与回合结算
    # ------------------------------------------------------------------
    def answer_battle(self, opt_idx):
        b = self.battle
        if not b or b["locked"] or b["over"] or not b.get("q"):
            return
        b["locked"] = True
        q = b["q"]
        correct_letter = q["answer"]
        chosen_letter = "ABCD"[opt_idx]
        is_right = chosen_letter == correct_letter
        cat = q["category"]

        self.st["total_answered"] += 1
        b["answered"] += 1
        b["round_no"] += 1
        b["pet_cd"] = max(0, b["pet_cd"] - 1)
        b["fortify_turns"] = max(0, b["fortify_turns"] - 1)
        b["weaken_turns"] = max(0, b["weaken_turns"] - 1)

        stats = player_stats(self.st)
        b["hero_max_hp"] = stats["max_hp"]

        # 高亮玩家所选项并解除绑定，避免连点（选项保留展示到下一题再刷新）
        all_opts = self.canvas.find_withtag("opt_dyn")
        # 每个选项卡有 4 个绘制元素（圆角底、圆徽、字母字、文字），第 0 个为底框
        base_count = 4
        for group_i in range(len(all_opts) // base_count):
            bid = all_opts[group_i * base_count]
            if group_i == opt_idx:
                self.canvas.itemconfig(bid, fill="#365B99", outline="#FFD66E", width=3)

        if is_right:
            self.st["total_correct"] += 1
            b["correct"] += 1
            b["combo"] += 1
            self.st["max_combo"] = max(self.st["max_combo"], b["combo"])
            self.st["cat_correct"][cat] = self.st["cat_correct"].get(cat, 0) + 1

            # 学派修为增长：做对应分类的题给对应学派修为
            for sk_key, sk_info in data.SCHOOLS.items():
                if cat in sk_info["categories"]:
                    gain = 6 + q["difficulty"] * 2 + min(10, b["combo"] // 4)
                    self.st["qi"][sk_key] += gain

            # 答对给予少量金币和经验奖励（刷题本身有成长）
            self.st["gold"] += 3 + q["difficulty"] * 2
            b["gold_earned"] += 3 + q["difficulty"] * 2
            self.gain_exp(6 + q["difficulty"] * 4, quiet=True)
            self.feed_pet_by_question(quiet=True)

            # 执行准备的战技
            action = b["pending_action"]
            if action == "pet":
                self.execute_pet_assist(stats)
            elif action in ("skill_a", "skill_b"):
                slot_id = self.st["slot_a"] if action == "skill_a" else self.st["slot_b"]
                if slot_id:
                    sc, si = slot_id.rsplit("_", 1)
                    si = int(si)
                    sk = data.SCHOOLS[sc]["skills"][si]
                    lv = self.st["skills"].get(slot_id, 1)
                    if b["mp"] >= sk["mp"]:
                        self.execute_school_skill(sc, si, lv, stats)
                    else:
                        b["mp"] = min(b["max_mp"], b["mp"] + 25)
                        self.execute_basic_attack(stats)
                else:
                    self.execute_basic_attack(stats)
            else:
                self.execute_basic_attack(stats)

            b["pending_action"] = "basic"
        else:
            # 答错：记入错题本，扣连击，Boss 趁机反击
            self.st["cat_wrong"][cat] = self.st["cat_wrong"].get(cat, 0) + 1
            b["combo"] = 0
            if core.add_wrong(self.wrong_book, q):
                core.save_wrong_book(self.wrong_book)
            self.sound.play("wrong")
            b["hero_shake_t"] = time.monotonic()
            self.burst_particles(455, 330, "#FF4D6D", 26, 200)
            self.add_float(455, 260, "技能释放失败！", "#FF7A8A", 20)
            self.add_log(f"× 答错（正解 {correct_letter}），法术反噬！")
            self.add_log("解析：" + q["explanation"][:60])
            # 答错受到反噬伤害（8点）再遭怪物攻击
            b["hero_hp"] -= 8
            self.add_float(455, 230, "-8 反噬", "#FF6B6B", 14)

        # 灼烧结算
        if b["burn_turns"] > 0 and b["boss_hp"] > 0:
            bd = b["burn_dmg"]
            b["boss_hp"] -= bd
            b["burn_turns"] -= 1
            self.burst_particles(1020, 320, "#FF6B3D", 14, 120)
            self.add_float(1020, 230, f"灼烧 -{bd}", "#FF9E5E", 16)

        # 怪物回合
        if b["boss_hp"] > 0:
            if is_right and self.battle.get("skip_boss_once"):
                self.battle["skip_boss_once"] = False
                self.add_log(f"※ 【{b['boss_name']}】被控住，本回合无法反击！")
                self.add_float(1020, 200, "冻结/眩晕！", "#7FE8FF", 20)
                self.burst_particles(1020, 300, "#7FE8FF", 30, 160)
            else:
                self.boss_turn(stats)
        else:
            # 击败 Boss
            self.battle["boss_hp"] = 0
            self.burst_particles(1020, 300, "#FFD66E", 70, 320)
            self.add_ring(1020, 300, "#FFE9A6", 220, 0.7)
            self.add_log(f"◆ 击败【{b['boss_name']}】！")

        # 自然回复（被动与武器）
        if b["hero_hp"] > 0:
            regen = stats["regen"]
            if regen and b["boss_hp"] > 0:
                b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + regen)
            b["mp"] = min(b["max_mp"], b["mp"])

        self.save_state()

        # 胜负判定（留出动画演出时间）
        tok = self.battle_token
        if b["boss_hp"] <= 0:
            b["over"] = True
            b["locked"] = True
            self.root.after(900, lambda tok=tok: self.finish_battle(True) if (self.battle is b and self.battle_token == tok) else None)
        elif b["hero_hp"] <= 0:
            b["hero_hp"] = 0
            b["over"] = True
            b["locked"] = True
            self.sound.play("lose")
            self.root.after(900, lambda tok=tok: self.finish_battle(False) if (self.battle is b and self.battle_token == tok) else None)
        else:
            self.root.after(650, lambda tok=tok: self.next_battle_question() if (self.battle is b and self.battle_token == tok) else None)

    def execute_basic_attack(self, stats):
        b = self.battle
        dmg = max(5, int(stats["atk"] * 1.0 - b["boss_df"] * 0.6))
        crit = random.randint(1, 100) <= stats["crit"]
        if crit:
            dmg = int(dmg * stats["crit_dmg"] / 100)
        b["boss_hp"] -= dmg
        b["mp"] = min(b["max_mp"], b["mp"] + 25 + stats["mana_bonus"])
        b["hero_hit_t"] = time.monotonic()
        b["boss_shake_t"] = time.monotonic()
        wpn = stats["wpn"]
        col = data.SCHOOLS[wpn["school"]]["color"] if wpn.get("school") else "#B8D4FF"
        if wpn.get("icon"):
            self.fire_weapon_projectile(wpn["icon"], col)
        self.add_slash(1020, 310, col, 0.9)
        self.burst_particles(1020, 320, col, 24, 220)
        self.add_float(1020 + random.randint(-30, 30), 250, ("暴击 " if crit else "-") + str(dmg), "#FFE066" if crit else "#FFFFFF", 24 if crit else 20)
        if wpn.get("shield_hit"):
            b["shield"] += wpn["shield_hit"]
        self.sound.play("crit" if crit else "hit")
        self.add_log(f"普攻命中，造成 {dmg} 伤害" + ("（暴击！）" if crit else ""))

    def execute_school_skill(self, sc, si, lv, stats):
        b = self.battle
        sk = data.SCHOOLS[sc]["skills"][si]
        school_color = data.SCHOOLS[sc]["color"]
        mult = sk["mult"][lv - 1]
        b["mp"] -= sk["mp"]
        b["mp"] = min(b["max_mp"], b["mp"] + 8)  # 技能命中回一点蓝
        b["hero_hit_t"] = time.monotonic()

        # 武器对应系加成与学派修为微量加成
        wpn = stats["wpn"]
        bonus = wpn.get("bonus_skill", 0) if wpn.get("school") == sc else 0
        qi_bonus = min(0.25, self.st["qi"][sc] / 2500.0)
        pierce = 0.4 if sk["effect"] == "pierce" else 0.1
        eff_def = b["boss_df"] * (1 - pierce)

        em = element_multiplier(sc, b["boss_school"])
        dmg = max(8, int((stats["atk"] * mult * (1 + bonus + qi_bonus)) - eff_def) * em)

        crit_chance = stats["crit"] + (20 if sk["effect"] == "crit" else 0)
        crit = random.randint(1, 100) <= crit_chance
        if crit:
            dmg = int(dmg * stats["crit_dmg"] / 100)

        effect = sk["effect"]
        extra_text = ""
        if effect == "heal":
            h = int(b["hero_max_hp"] * 0.18)
            b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + h)
            extra_text = f" 回复{h}血"
        elif effect == "heal_big":
            h = int(b["hero_max_hp"] * 0.28)
            b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + h)
            extra_text = f" 圣愈{h}血"
        elif effect == "shield":
            sh = 35 + lv * 8
            b["shield"] += sh
            extra_text = f" 护盾+{sh}"
        elif effect == "fortify":
            b["fortify_turns"] = 2
            b["shield"] += 30
            extra_text = " 金刚护体"
        elif effect in ("burn", "multi"):
            b["burn_turns"] = 2
            b["burn_dmg"] = int(stats["atk"] * (0.35 if effect == "burn" else 0.25))
            extra_text = " 附加灼烧" if effect == "burn" else f" 连斩{lv+1}段"
        elif effect in ("freeze", "stun"):
            chance = 55 if effect == "freeze" else 50
            chance += (lv - 1) * 12
            if random.randint(1, 100) <= chance:
                b["skip_boss_once"] = True
                extra_text = " 控住Boss！"
        elif effect == "weaken":
            b["weaken_turns"] = 2
            extra_text = " Boss虚弱"
        elif effect == "bind":
            b["weaken_turns"] = 1
            if random.randint(1, 100) <= 45 + lv * 8:
                b["skip_boss_once"] = True
                extra_text = " 藤曼束缚！"

        # 吸血与恶魔血脉
        ls = stats["lifesteal"]
        if effect == "lifesteal":
            ls += 0.30
        if ls:
            heal = int(dmg * ls)
            b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + heal)

        b["boss_hp"] -= dmg
        b["boss_shake_t"] = time.monotonic()

        # 华丽特效：脚下展开学派魔法阵、神兵飞出、数道光刃与粒子风暴
        self.add_ring(455, 330, school_color, 170, 0.6, points=6 + lv * 2)
        self.add_ring(1020, 300, school_color, 210 + lv * 30, 0.65, points=8)
        if wpn.get("icon"):
            self.fire_weapon_projectile(wpn["icon"], school_color)
        for k in range(2 + lv):
            self.root.after(k * 70, lambda: self.add_slash(1020 + random.randint(-50, 50), 300 + random.randint(-50, 40), school_color, 1.2 + lv * 0.15))
        self.burst_particles(1020, 310, school_color, 40 + lv * 12, 280)
        self.burst_particles(1020, 310, data.SCHOOLS[sc]["light"], 20, 180)
        self.add_float(1020, 220, ("暴击 " if crit else "") + f"-{dmg}", school_color if not crit else "#FFE066", 26 if lv >= 2 or crit else 22)
        if extra_text:
            self.add_float(455, 200, extra_text.strip(), "#8FFFC0", 16)
        self.sound.play("magic" if lv >= 2 else "crit")
        self.add_log(f"【{sk['names'][lv - 1]}】造成 {dmg} 伤害{('（暴击）' if crit else '')}{extra_text}")

    def execute_pet_assist(self, stats):
        b = self.battle
        pk = self.st["active_pet"]
        pinfo = data.PETS[pk]
        stg = self.st["pets"][pk]["stage"]
        b["pet_cd"] = pinfo["assist_cd"]
        b["pet_hit_t"] = time.monotonic()
        col = data.SCHOOLS[pk]["color"] if pk != "light" else "#FFF4B8"
        b["mp"] = min(b["max_mp"], b["mp"] + 15)

        if pk == "light":
            heal = int(b["hero_max_hp"] * (0.28 + (stg - 1) * 0.05))
            b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + heal)
            b["shield"] += 40 + stg * 15
            self.add_ring(455, 330, "#FFF4B8", 190, 0.7, points=10)
            self.burst_particles(455, 310, "#FFF4B8", 45, 200)
            self.add_float(455, 210, f"圣光祝福 +{heal}HP", "#FFF4B8", 22)
            self.add_log(f"灵宠释放【{pinfo['assist_name']}】，回复 {heal} 生命并加护盾！")
            self.sound.play("win")
        else:
            mult = 2.3 if pk == "fire" else 2.9
            dmg = max(12, int(stats["atk"] * mult - b["boss_df"] * 0.5))
            b["boss_hp"] -= dmg
            b["boss_shake_t"] = time.monotonic()
            if pk == "fire":
                b["burn_turns"] = 2
                b["burn_dmg"] = int(stats["atk"] * 0.4)
            else:
                h = int(dmg * 0.6)
                b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + h)
                self.add_float(455, 210, f"噬魂回复 +{h}", "#C26BFF", 16)
            self.add_ring(1020, 310, col, 180, 0.55)
            self.burst_particles(1020, 310, col, 50, 260)
            self.add_float(1020, 230, f"灵宠 -{dmg}", col, 24)
            self.sound.play("crit")
            self.add_log(f"灵宠释放【{pinfo['assist_name']}】造成 {dmg} 伤害！")

    def boss_turn(self, stats):
        b = self.battle
        raw = b["boss_atk"]
        if b["weaken_turns"] > 0:
            raw = int(raw * 0.68)
        b_atk_def = stats["df"] * 0.52 + (25 if b["fortify_turns"] > 0 else 0)

        is_heavy = b["boss_cd"] == 1
        b["boss_cd"] -= 1
        if is_heavy:
            b["boss_cd"] = 3
            raw = int(raw * 1.55)

        dmg = max(4, int(raw - b_atk_def))

        # 霜狼王坐骑格挡判定
        if stats["block"] and random.randint(1, 100) <= stats["block"]:
            dmg = max(1, int(dmg * 0.55))
            self.add_float(455, 260, "冰甲格挡！", "#9FE8FF", 16)

        # 护盾吸收
        if b["shield"] > 0:
            absorbed = min(b["shield"], dmg)
            b["shield"] -= absorbed
            dmg -= absorbed
            if absorbed > 0:
                self.add_float(380, 270, f"盾挡 -{absorbed}", "#7FE8FF", 14)

        b["hero_hp"] -= dmg
        b["boss_hit_t"] = time.monotonic()
        b["hero_shake_t"] = time.monotonic()

        col = data.SCHOOLS[b["boss_school"]]["color"]
        self.add_slash(455, 330, col, 1.1 if is_heavy else 0.85)
        self.burst_particles(455, 330, col, 38 if is_heavy else 20, 240)
        self.add_float(455, 230, f"-{dmg}", "#FF6B6B", 24 if is_heavy else 20)
        self.sound.play("crit" if is_heavy else "hit")
        skill_note = f"释放绝招【{b['region']['boss_skill']}】" if is_heavy else "发起反击"
        self.add_log(f"怪物{skill_note}，对你造成 {dmg} 伤害")

        # 暗渊与终焉 Boss 特殊效果：吸血
        if b["region"]["id"] == 5 and is_heavy:
            heal_boss = int(dmg * 0.6)
            b["boss_hp"] = min(b["boss_max_hp"], b["boss_hp"] + heal_boss)
            self.add_float(1020, 210, f"吸血+{heal_boss}", "#C26BFF", 16)

    def use_battle_potion(self):
        b = self.battle
        if not b or b["locked"] or b["over"]:
            return
        if self.st["potions"] <= 0:
            return
        self.st["potions"] -= 1
        h = int(b["hero_max_hp"] * 0.40)
        b["hero_hp"] = min(b["hero_max_hp"], b["hero_hp"] + h)
        self.sound.play("ok")
        self.burst_particles(455, 340, "#6FF0A8", 28, 180)
        self.add_float(455, 220, f"圣药 +{h}HP", "#6FF0A8", 20)
        self.add_log(f"使用圣愈药剂，回复 {h} 点生命（不占回合）。")
        self.save_state()
        self.rebuild_battle_buttons()

    def show_battle_supply(self):
        top = self.open_dialog("随身背包与补给", 500, 320)
        lbl = self.dlg_label(top, "", 26, 26, 13, "#E6EEFF")
        def refresh():
            lbl.config(text=f"当前金币：{self.st['gold']}\n背包圣愈药剂：{self.st['potions']} 瓶\n（战斗内购买立即放入背包，可点左侧「圣愈药剂」随时饮用）")
        def buy_p():
            if self.st["gold"] >= 45:
                self.st["gold"] -= 45
                self.st["potions"] += 1
                self.sound.play("buy")
                self.save_state()
                refresh()
        self.dlg_button(top, "购买圣愈药剂（45 金币）", 40, 150, 420, 48, buy_p, "#27472E")
        self.dlg_button(top, "关闭", 170, 240, 160, 40, lambda: (self.close_dialog(top), self.rebuild_battle_buttons()))

    def flee_battle(self):
        b = self.battle
        if not b:
            return
        b["over"] = True
        self.battle_token = getattr(self, "battle_token", 0) + 1
        # 撤退无额外奖励，但不扣除已有做题收益
        self.save_state()
        self.battle = None
        self.show_map()

    def gain_exp(self, amount, quiet=False):
        s = self.st
        s["exp"] += amount
        leveled = False
        while s["exp"] >= exp_needed(s["level"]):
            s["exp"] -= exp_needed(s["level"])
            s["level"] += 1
            s["stat_points"] += 3
            leveled = True
        self.stats = player_stats(s)
        if leveled and not quiet:
            self.sound.play("win")
        return leveled

    def feed_pet_by_question(self, quiet=True):
        pk = self.st["active_pet"]
        if not pk or not self.st["pets"][pk]["owned"]:
            return
        p = self.st["pets"][pk]
        p["exp"] += 4
        if self.st["total_correct"] % 5 == 0:
            p["bond"] += 1
        threshold = p["lv"] * 20
        while p["exp"] >= threshold and p["lv"] < 40:
            p["exp"] -= threshold
            p["lv"] += 1
            threshold = p["lv"] * 20

    def finish_battle(self, won):
        b = self.battle
        if not b:
            return
        reg = b["region"]
        r_id, stage = b["r"], b["stage"]
        summary = {"won": won, "r": r_id, "stage": stage, "boss_name": b["boss_name"],
                   "correct": b["correct"], "answered": b["answered"], "region_name": reg["name"],
                   "rewards": [], "unlocks": [], "shards_drop": 0}

        if won:
            self.st["boss_kills"] += 1
            mult = 0.55 if stage == 1 else (0.8 if stage == 2 else 1.25)
            stats = player_stats(self.st)
            gold_gain = int(reg["reward_gold"] * mult * (1 + stats["gold_pct"] / 100))
            exp_gain = int(reg["reward_exp"] * mult) + b["correct"] * 4
            cd = reg["crystal_drop"][stage - 1]
            crystal_gain = max(1, cd + random.choice([-1, 0, 1]))
            shard_prob = {1: 0.65, 2: 1.2, 3: 2.2}[stage]
            shard_gain = int(shard_prob) + (1 if random.random() < (shard_prob - int(shard_prob)) else 0)

            self.st["gold"] += gold_gain
            self.st["crystals"] += crystal_gain
            self.st["crystal_total"] += crystal_gain
            self.st["shards"][reg["shard_school"]] += shard_gain
            summary["shards_drop"] = shard_gain
            summary["rewards"] = [
                f"金币 +{gold_gain}", f"经验值 +{exp_gain}", f"神魂晶石 +{crystal_gain}",
                f"{reg['shard_name']} +{shard_gain} 张",
            ]
            if stage >= 2 and (random.random() < 0.35 or r_id == 7):
                self.st["iron"] += 1
                summary["rewards"].append("稀有掉落：混沌神铁 +1")

            key = f"{r_id}-{stage}"
            first_clear = key not in self.st["cleared"]
            if first_clear:
                self.st["cleared"].append(key)
                summary["rewards"].append("首通勋章达成！新区域/新技能解锁进度更新")

            self.gain_exp(exp_gain)
            # 灵宠出战经验与亲密
            pk = self.st["active_pet"]
            if pk and self.st["pets"][pk]["owned"]:
                p = self.st["pets"][pk]
                p["exp"] += 25 + stage * 10
                p["bond"] += 3
                while p["exp"] >= p["lv"] * 20 and p["lv"] < 40:
                    p["exp"] -= p["lv"] * 20
                    p["lv"] += 1

            # 检查主角形态是否达成新进化
            for fid in (2, 3):
                if hero_form_unlocked(self.st, fid) and self.st["hero_form"] < fid:
                    summary["unlocks"].append(f"主角新形态【{data.HERO_FORMS[fid - 1]['name']}】已满足解锁条件！（主页→切换主角立绘形态）")

            # 检查后续地区解锁
            for nreg in data.REGIONS[r_id:]:
                if all(ok for _, ok in region_unlock_checks(self.st, nreg)):
                    summary["unlocks"].append(f"新地区【{nreg['name']}】已可挑战！")
                    break
            self.sound.play("win")
        else:
            # 失败也获得一半刷题经验和 20 金币安慰，错题已自动收录
            self.st["gold"] += 20
            summary["rewards"] = ["历练安慰：金币 +20", f"本场错题已自动收入错题本（{b['answered'] - b['correct']} 题答错）"]
            summary["unlocks"] = ["提升建议：① 先去万题库刷对应分类涨修为 ② 学习/升级学派技能 ③ 买药剂、锻造装备或培养灵宠后再来挑战"]

        self.save_state()
        self.battle = None
        self.show_battle_result(summary)

    def show_battle_result(self, sm):
        self.screen = "result"
        self.clear_screen()
        reg = data.REGIONS[sm["r"] - 1]
        self.set_bg(reg["key"])
        round_rect(self.canvas, 0, 0, WIDTH, HEIGHT, 0, fill="#0B1324", outline="", stipple="gray50", tags=("ui",))
        self.panel(260, 90, 1020, 730, fill="#121F38", outline="#FFD66E" if sm["won"] else "#C95B6B", r=24, width=3)

        title = "◆ 战斗胜利 ◆" if sm["won"] else "◆ 历练受挫 · 虽败犹荣 ◆"
        col = "#FFD66E" if sm["won"] else "#FF8E9E"
        self.text(640, 130, title, size=32, color=col, anchor="n", bold=True)
        self.text(640, 182, f"{sm['region_name']} · 第 {sm['stage']} 关 — {sm['boss_name']}", size=15, color="#DCE7FF", anchor="n")

        # 展示主角当前立绘
        hero_key = data.HERO_FORMS[self.st["hero_form"] - 1]["key"] + "_show"
        self.canvas.create_image(385, 704, image=self.img(hero_key), anchor="s", tags=("ui",))

        self.text(628, 246, f"作答：答对 {sm['correct']} / {sm['answered']} 题  |  Lv.{self.st['level']}", size=13, color="#BFE3FF", bold=True)
        self.text(628, 284, "获得战利品", size=17, color="#FFE39A", bold=True)
        for i, rline in enumerate(sm["rewards"]):
            self.text(628, 320 + i * 30, "· " + rline, size=13, color="#EAF2FF")
        y0 = 320 + len(sm["rewards"]) * 30 + 20
        for i, u in enumerate(sm["unlocks"][:3]):
            self.text(628, y0 + i * 52, "\n".join(wrap_cn(u, 48)[:2]), size=11, color="#6FF0C8")

        self.button(616, 652, 188, 52, "返回世界地图", self.show_map, bg="#24467E", outline="#7FB2FF", size=13)
        self.button(822, 652, 188, 52, "回营地主页", self.show_home, bg="#23473D", outline="#6FF0C8", size=13)

    # ==================================================================
    # 契约 / 坐骑 / 神兵锻造试炼（连续答对 N 题的小试炼弹窗）
    # ==================================================================
    def start_trial(self, title, trial_cfg, on_pass, attempt_fee=0):
        if self.st["gold"] < attempt_fee:
            self.show_toast("金币不足，无法支付试炼入场费（需 %d 金币）。" % attempt_fee)
            return

        top = self.open_dialog(title, 820, 640)
        top.configure(bg="#10192C")
        need_count = trial_cfg["count"]
        limit_sec = trial_cfg["time"]
        tstate = {"idx": 0, "streak": 0, "q": None, "deadline": time.monotonic() + limit_sec, "done": False, "job": None}

        tk.Label(top, text=title, bg="#10192C", fg="#FFE39A", font=(FONT, 18, "bold")).place(x=28, y=18)
        prog_lbl = tk.Label(top, bg="#10192C", fg="#7FD8FF", font=(FONT, 13, "bold"))
        prog_lbl.place(x=28, y=58)
        timer_lbl = tk.Label(top, bg="#10192C", fg="#FFB38A", font=(MONO, 13, "bold"))
        timer_lbl.place(x=630, y=58)
        q_lbl = tk.Label(top, bg="#172440", fg="#FFFFFF", font=(FONT, 13, "bold"), justify="left", wraplength=740, padx=18, pady=14, anchor="nw")
        q_lbl.place(x=28, y=96, width=764, height=130)
        fb_lbl = tk.Label(top, text=f"规则：限时内连续答对 {need_count} 题！答错或超时即失败。",
                          bg="#10192C", fg="#B8D4FF", font=(FONT, 12), wraplength=750, justify="left")
        fb_lbl.place(x=28, y=238)
        btns = []
        for i in range(4):
            bx = 28 + (i % 2) * 386
            by = 300 + (i // 2) * 96
            b = tk.Button(top, text="", bg="#1E335C", fg="#FFFFFF", activebackground="#33588F",
                          font=(FONT, 11, "bold"), wraplength=350, justify="left", relief="flat", cursor="hand2",
                          command=lambda k=i: answer(k))
            b.place(x=bx, y=by, width=372, height=84)
            btns.append(b)

        def cleanup_job():
            if tstate["job"]:
                try:
                    top.after_cancel(tstate["job"])
                except Exception:
                    pass
                tstate["job"] = None

        top.protocol("WM_DELETE_WINDOW", lambda: (cleanup_job(), self.close_dialog(top)))

        def finish(ok, reason=""):
            tstate["done"] = True
            cleanup_job()
            for b in btns:
                b.config(state="disabled")
            if ok:
                self.sound.play("win")
                fb_lbl.config(text="★ 试炼通过！" + reason, fg="#6FF0A8", font=(FONT, 13, "bold"))
                self.dlg_button(top, "领取试炼成果", 270, 534, 280, 56, lambda: (cleanup_job(), self.close_dialog(top), on_pass()), "#2B5E44")
            else:
                self.sound.play("wrong")
                fb_lbl.config(text=f"试炼失败：{reason}。回去多刷对应题目再来挑战吧！", fg="#FF8E9E", font=(FONT, 12, "bold"))
                retry = lambda: (cleanup_job(), self.close_dialog(top), self.start_trial(title, trial_cfg, on_pass, attempt_fee))
                self.dlg_button(top, "再次挑战", 210, 534, 180, 52, retry, "#24467E")
                self.dlg_button(top, "关闭", 420, 534, 180, 52, lambda: (cleanup_job(), self.close_dialog(top)), "#3A3F52")

        def load_next():
            if tstate["streak"] >= need_count:
                finish(True, f"你在高压下连续答对了 {need_count} 道题，获得认可！")
                return
            tstate["q"] = self.deck.draw(trial_cfg["cats"])
            q = tstate["q"]
            tstate["deadline"] = time.monotonic() + limit_sec
            q_lbl.config(text=f"[{q['category']} · 难度 {'★' * q['difficulty']}]  {q['question']}")
            for i, b in enumerate(btns):
                b.config(text=f"{'ABCD'[i]}. {q['options'][i]}", state="normal")
            prog_lbl.config(text=f"试炼进度：已通过 {tstate['streak']} / {need_count} 题   " + "●" * tstate["streak"] + "○" * (need_count - tstate["streak"]))

        def tick_timer():
            if tstate["done"] or not top.winfo_exists():
                return
            remain = tstate["deadline"] - time.monotonic()
            if remain <= 0:
                finish(False, "回答超时！")
                return
            timer_lbl.config(text=f"剩余时间：{remain:04.1f}s")
            tstate["job"] = top.after(100, tick_timer)

        def answer(i):
            if tstate["done"]:
                return
            chosen = "ABCD"[i]
            q = tstate["q"]
            if chosen == q["answer"]:
                tstate["streak"] += 1
                self.st["total_answered"] += 1
                self.st["total_correct"] += 1
                cat = q["category"]
                self.st["cat_correct"][cat] = self.st["cat_correct"].get(cat, 0) + 1
                # 试炼答对也涨对应学派修为
                for sk_key, sk_info in data.SCHOOLS.items():
                    if cat in sk_info["categories"]:
                        self.st["qi"][sk_key] += 5
                self.gain_exp(8, quiet=True)
                self.sound.play("ok")
                self.save_state()
                load_next()
            else:
                self.st["total_answered"] += 1
                self.st["cat_wrong"][q["category"]] = self.st["cat_wrong"].get(q["category"], 0) + 1
                core.add_wrong(self.wrong_book, q)
                core.save_wrong_book(self.wrong_book)
                self.save_state()
                finish(False, f"答错（正确答案是 {q['answer']}）。解析：{q['explanation'][:45]}")

        load_next()
        tick_timer()

    def show_toast(self, msg, width=560, height=200):
        top = self.open_dialog("提示", width, height)
        self.dlg_label(top, msg, 30, 30, 13, "#FFE9A6")
        self.dlg_button(top, "知道了", width // 2 - 90, height - 70, 180, 44, lambda: self.close_dialog(top), "#2B528F")

    # ==================================================================
    # 七系技能树（做题攒修为学技能，3 阶进化，可装备 2 个主动战技）
    # ==================================================================
    def show_skills(self, school=None):
        self.screen = "skills"
        if school:
            self.skill_school = school
        sc = self.skill_school
        sinfo = data.SCHOOLS[sc]
        self.clear_screen()
        self.set_bg("map5")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D1426", outline="", tags=("ui",))
        self.top_bar("七系技能树 · 做题学习天赋与进化", self.show_home)

        # 左侧学派列表（带小神兵图标与修为）
        for i, sk_key in enumerate(data.SCHOOL_ORDER):
            sk = data.SCHOOLS[sk_key]
            y = 76 + i * 100
            sel = sk_key == sc
            self.button(16, y, 212, 90, f"{sk['name']} · {sk['title'][:4]}",
                        lambda k=sk_key: self.show_skills(k),
                        bg="#342B52" if sel else "#17233B",
                        outline=sk["color"] if sel else "#445A80",
                        accent=sk["color"], size=12,
                        icon=f"wpn_{sk_key}_sm",
                        sub=f"修为 {self.st['qi'][sk_key]}")

        # 当前学派顶部横幅
        self.panel(240, 74, 1264, 212, fill="#18233D", outline=sinfo["color"], width=2)
        self.text(262, 82, f"{sinfo['name']}系 · {sinfo['title']}", size=20, color=sinfo["light"], bold=True)
        self.text(262, 124, sinfo["lore"], size=12, color="#C8D6F2")
        self.text(262, 150, f"修为值：{self.st['qi'][sc]}（{sinfo['gain_text']}）", size=12, color=sinfo["color"], bold=True)
        cat_txt = " / ".join(sinfo["categories"])
        self.text(262, 176, f"主修答题分类：{cat_txt}    错题修炼额外 +8 恶魔修为", size=11, color="#9FE8C8")

        # 右侧显示当前出战双技能槽与切换按钮
        self.text(860, 90, "当前出战技能槽：", size=12, color="#FFE39A", bold=True)
        self.text(860, 116, f"槽 A：{self.slot_label(self.st['slot_a'])}", size=11, color="#DCE7FF")
        self.text(860, 140, f"槽 B：{self.slot_label(self.st['slot_b'])}", size=11, color="#DCE7FF")
        self.text(860, 172, "提示：学习技能时若槽位为空会自动装备", size=10, color="#9FB6DF")

        # 3 个主动技能卡（3 阶进化）
        for idx, sk in enumerate(sinfo["skills"]):
            x = 240 + idx * 344
            y = 222
            w, h = 330, 314
            cur_lv = self.st["skills"].get(f"{sc}_{idx}", 0)
            slot_key = f"{sc}_{idx}"
            self.panel(x, y, x + w, y + h, fill="#142036", outline=sinfo["color"] if cur_lv > 0 else "#3D5178", r=14, width=2)
            self.canvas.create_rectangle(x, y, x + w, y + 5, fill=sinfo["color"], outline="", tags=("ui",))
            disp_name = sk["names"][cur_lv - 1] if cur_lv > 0 else sk["names"][0]
            self.text(x + 16, y + 14, disp_name, size=16, color=sinfo["light"], bold=True)
            self.text(x + w - 14, y + 18, f"Lv.{cur_lv} / 3" if cur_lv else "未学习", size=11, color=sinfo["color"], anchor="ne", bold=True)
            mult_txt = f"倍率 {sk['mult'][cur_lv-1]}x" if cur_lv else f"倍率 {sk['mult'][0]}x"
            next_txt = f" → 下级 {sk['mult'][cur_lv]}x" if cur_lv < 3 else "（已满阶）"
            self.text(x + 16, y + 42, fit_cn(f"耗蓝 {sk['mp']} | {mult_txt}{next_txt}", 50), size=10, color="#B8D4FF")
            self.text(x + 16, y + 64, fit_cn(sk["desc"], 46), size=10, color="#CFE8FF")

            if cur_lv < 3:
                t_lv = cur_lv + 1
                head_txt = "学习条件" if cur_lv == 0 else f"进化至 Lv{t_lv}（更名：{sk['names'][t_lv - 1]}）"
                self.text(x + 16, y + 88, head_txt + "：", size=10, color="#FFE39A", bold=True)
                checks = skill_checks(self.st, sc, idx, t_lv)
                for ci, (label, ok) in enumerate(checks[:5]):
                    self.text(x + 16, y + 110 + ci * 21, ("√ " if ok else "× ") + fit_cn(label, 35),
                              size=10, color="#7AF0A6" if ok else "#FF9C9C")

                can = all(ok for _, ok in checks)
                btn_label = "学习 Lv1" if cur_lv == 0 else f"进化至 Lv{t_lv}"
                self.button(x + 14, y + h - 56, 184, 44, btn_label, lambda k=sc, i=idx: self.buy_skill(k, i),
                            bg="#2B4E7E" if can else "#1B273E", outline=sinfo["color"], size=12, disabled=not can)
            else:
                self.text(x + 16, y + 100, "◆ 已达最高神阶形态 ◆", size=13, color="#FFD66E", bold=True)
                self.text(x + 16, y + 132, "终极力量已觉醒，可装备到出战槽\n在战斗中一锤定音！", size=11, color="#B8D4FF")

            # 装备槽 A / B 按钮（上下排列对齐主按钮高度）
            eq_dis = cur_lv == 0
            self.button(x + 206, y + h - 56, 112, 21, "装备到槽 A", lambda k=slot_key: self.equip_skill(k, "slot_a"),
                        size=9, disabled=eq_dis, bg="#1F3E66")
            self.button(x + 206, y + h - 33, 112, 21, "装备到槽 B", lambda k=slot_key: self.equip_skill(k, "slot_b"),
                        size=9, disabled=eq_dis, bg="#1F3E66")
            in_a = self.st["slot_a"] == slot_key
            in_b = self.st["slot_b"] == slot_key
            if in_a or in_b:
                self.text(x + 320, y + h - 74, "已装备:" + ("A" if in_a else "") + ("B" if in_b else ""),
                          size=9, color="#6FF0A8", anchor="ne")

        # 底部左侧：两个被动天赋
        for pi, pas in enumerate(sinfo["passives"]):
            x = 240 + pi * 344
            y = 546
            w, h = 330, 238
            lv = self.st["passives"].get(f"{sc}_{pi}", 0)
            self.panel(x, y, x + w, y + h, fill="#15223A", outline="#4B6796")
            self.text(x + 16, y + 12, f"被动天赋 · {pas['name']}", size=14, color="#CFE3FF", bold=True)
            self.text(x + w - 14, y + 16, f"Lv.{lv}/{pas['max']}", size=11, color="#FFD66E", anchor="ne")
            self.text(x + 16, y + 42, pas["desc"], size=11, color="#B8D4FF")
            if lv < pas["max"]:
                q_need, g_need = pas["qi"][lv], pas["gold"][lv]
                ok = self.st["qi"][sc] >= q_need and self.st["gold"] >= g_need
                self.text(x + 16, y + 74, f"需修为 {q_need}（现 {self.st['qi'][sc]}）\n需金币 {g_need}（现 {self.st['gold']}）",
                          size=11, color="#8FF0B4" if ok else "#FFB0B0")
                self.button(x + 16, y + h - 56, 298, 44, "升级被动天赋" if lv else "领悟被动天赋",
                            lambda k=sc, p=pi: self.buy_passive(k, p), size=12, disabled=not ok,
                            bg="#2B4E7E" if ok else "#1B273E")
            else:
                self.text(x + 16, y + 100, "√ 被动天赋已圆满", size=13, color="#6FF0A8", bold=True)

        # 底部右侧：主角立绘进化预览卡
        px, py, pw, ph = 928, 546, 336, 238
        self.panel(px, py, px + pw, py + ph, fill="#1E1B36", outline="#C9A45C")
        cur_form = data.HERO_FORMS[self.st["hero_form"] - 1]
        self.text(px + 14, py + 12, "主角形态进化", size=14, color="#FFE39A", bold=True)
        self.text(px + 14, py + 40, f"当前：{cur_form['name']}\n属性加成：攻击+{cur_form['bonus_atk']} 防御+{cur_form['bonus_df']}",
                  size=10, color="#DCE7FF")
        for fid in (1, 2, 3):
            un = hero_form_unlocked(self.st, fid)
            self.text(px + 14, py + 92 + (fid - 1) * 22,
                      f"{'√' if un else '×'} 形态{fid}：{data.HERO_FORMS[fid-1]['name']}",
                      size=10, color="#7AF0A6" if un else "#9FAECB")
        self.button(px + 14, py + 168, 180, 50, "切换已解锁形态", self.show_hero_forms, size=11, bg="#3B2E63", outline="#C9A45C")
        # 展示当前主角立绘（放在 UI 层不被面板盖住）
        hk = cur_form["key"] + "_battle"
        self.canvas.create_image(px + 266, py + ph - 10, image=self.img(cur_form["key"] + "_mini"), anchor="s", tags=("ui",))

    def buy_skill(self, school, idx):
        key = f"{school}_{idx}"
        cur_lv = self.st["skills"].get(key, 0)
        if cur_lv >= 3:
            return
        target = cur_lv + 1
        checks = skill_checks(self.st, school, idx, target)
        if not all(ok for _, ok in checks):
            return
        cost = skill_cost(school, idx, target)
        self.st["gold"] -= cost["gold"]
        self.st["crystals"] -= cost["crystal"]
        self.st["skills"][key] = target
        # 自动填入空的技能槽
        if not self.st["slot_a"]:
            self.st["slot_a"] = key
        elif not self.st["slot_b"] and self.st["slot_a"] != key:
            self.st["slot_b"] = key
        self.stats = player_stats(self.st)
        self.sound.play("win")
        self.save_state()
        self.skill_school = school
        self.show_skills(school)
        self.burst_particles(640, 400, data.SCHOOLS[school]["color"], 60, 300)
        self.show_toast(f"恭喜！学会/进化技能【{data.SCHOOLS[school]['skills'][idx]['names'][target-1]} Lv{target}】！")

    def equip_skill(self, slot_key, which):
        if self.st["skills"].get(slot_key, 0) <= 0:
            return
        # 避免两个槽装同一个技能
        other = "slot_b" if which == "slot_a" else "slot_a"
        if self.st[other] == slot_key:
            self.st[other] = self.st[which]
        self.st[which] = slot_key
        self.sound.play("buy")
        self.save_state()
        self.show_skills()

    def buy_passive(self, school, pidx):
        pas = data.SCHOOLS[school]["passives"][pidx]
        key = f"{school}_{pidx}"
        lv = self.st["passives"].get(key, 0)
        if lv >= pas["max"]:
            return
        if self.st["qi"][school] >= pas["qi"][lv] and self.st["gold"] >= pas["gold"][lv]:
            self.st["gold"] -= pas["gold"][lv]
            self.st["passives"][key] = lv + 1
            self.stats = player_stats(self.st)
            self.sound.play("buy")
            self.save_state()
            self.show_skills(school)

    # ==================================================================
    # 神宠圣殿与神兽坐骑
    # ==================================================================
    def pet_need_checks(self, key):
        p = data.PETS[key]
        need = p["need"]
        checks = []
        if need["clear_r"]:
            ok = has_cleared(self.st, need["clear_r"], need["clear_s"])
            rname = data.REGIONS[need["clear_r"] - 1]["name"]
            checks.append((f"通关{rname}第{need['clear_s']}关", ok))
        qk, qv = need["qi"]
        checks.append((f"{data.SCHOOLS[qk]['name']}系修为 ≥ {qv}（现 {self.st['qi'][qk]}）", self.st["qi"][qk] >= qv))
        if "cat" in need:
            ck, cv = need["cat"]
            cur = self.st["cat_correct"].get(ck, 0)
            checks.append((f"{ck}答对 ≥ {cv} 题（现 {cur}）", cur >= cv))
        if "wrong" in need:
            checks.append((f"错题本重练答对 ≥ {need['wrong']} 题（现 {self.st['wrong_cleared']}）", self.st["wrong_cleared"] >= need["wrong"]))
        checks.append((f"金币 ≥ {need['gold']}（试炼通过后扣除）", self.st["gold"] >= need["gold"]))
        if need["crystal"]:
            checks.append((f"神魂晶石 ≥ {need['crystal']}（通过后扣除）", self.st["crystals"] >= need["crystal"]))
        return checks

    def pet_evo_checks(self, key):
        p = self.st["pets"][key]
        pinfo = data.PETS[key]
        next_stg = p["stage"] + 1
        cost = pinfo["evo_cost"][next_stg - 1]
        need_clear = cost["clear"]
        cr, cs = map(int, need_clear.split("-"))
        rname = data.REGIONS[cr - 1]["name"]
        return [
            (f"宠物等级 ≥ {cost['lv']}（现 Lv{p['lv']}）", p["lv"] >= cost["lv"]),
            (f"亲密度 ≥ {cost['bond']}（现 {p['bond']}，答对题与喂食可增加）", p["bond"] >= cost["bond"]),
            (f"神魂晶石 ≥ {cost['crystal']}（现 {self.st['crystals']}）", self.st["crystals"] >= cost["crystal"]),
            (f"金币 ≥ {cost['gold']}（现 {self.st['gold']}）", self.st["gold"] >= cost["gold"]),
            (f"通关{rname}第{cs}关", has_cleared(self.st, cr, cs)),
        ]

    def show_pets_mounts(self, tab="pets"):
        self.screen = "pets"
        self.pet_tab = tab
        self.clear_screen()
        self.set_bg("map3")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D1628", outline="", tags=("ui",))
        self.top_bar("神宠圣殿 · 神兽坐骑" if tab == "pets" else "神兽坐骑 · 并肩远征", self.show_home)

        self.button(24, 74, 250, 40, "◆ 灵宠契约与进化", lambda: self.show_pets_mounts("pets"),
                    bg="#2C4E78" if tab == "pets" else "#18263E", outline="#7FD8FF" if tab == "pets" else "#445A80", size=12)
        self.button(286, 74, 250, 40, "神兽坐骑驯服", lambda: self.show_pets_mounts("mounts"),
                    bg="#4A3220" if tab == "mounts" else "#18263E", outline="#FFC078" if tab == "mounts" else "#445A80", size=12)

        if tab == "pets":
            for i, key in enumerate(("fire", "light", "dark")):
                self.draw_pet_card(key, 24 + i * 416, 126, 394, 658)
        else:
            for i, m in enumerate(data.MOUNTS):
                self.draw_mount_card(m, 24 + i * 416, 126, 394, 658)

    def draw_pet_card(self, key, x, y, w, h):
        pinfo = data.PETS[key]
        ps = self.st["pets"][key]
        stg = ps["stage"]
        owned = ps["owned"]
        col = data.SCHOOLS[pinfo["school"]]["color"]
        self.panel(x, y, x + w, y + h, fill="#142138", outline=col if owned else "#4A5E80", width=2 if owned else 1)

        title = f"{pinfo['name']} · {pinfo['stage_names'][stg - 1] if owned else pinfo['stage_names'][0] + '（未契约）'}"
        self.text(x + 16, y + 14, title, size=15, color=col if owned else "#DCE7FF", bold=True)
        if self.st["active_pet"] == key and owned:
            self.text(x + w - 14, y + 18, "★ 出战中", size=11, color="#6FF0A8", anchor="ne", bold=True)

        # 宠物立绘与展示光圈
        self.canvas.create_oval(x + 62, y + 292, x + w - 62, y + 322, fill="#0A1220", outline=col, width=2, tags=("ui",))
        self.canvas.create_image(x + w / 2, y + 308, image=self.img(f"pet_{key}_{stg}_card"), anchor="s", tags=("ui",))

        # 三阶进化形态指示
        for s_i in (1, 2, 3):
            bx = x + 60 + (s_i - 1) * 128
            reached = owned and stg >= s_i
            round_rect(self.canvas, bx - 48, y + 322, bx + 48, y + 346, 8, fill="#244B3C" if reached else "#1B2842", outline=col if reached else "#3A4C6E", width=1, tags=("ui",))
            self.text(bx, y + 334, f"{s_i}阶", size=10, color="#8FFFC0" if reached else "#8FA4CC", anchor="center", bold=True)

        if not owned:
            self.text(x + 16, y + 358, "契约条件（全部达成后开启试炼）：", size=11, color="#FFE39A", bold=True)
            checks = self.pet_need_checks(key)
            for ci, (lb, ok) in enumerate(checks):
                self.text(x + 16, y + 384 + ci * 23, ("√ " if ok else "× ") + lb[:28], size=10, color="#7AF0A6" if ok else "#FFA6A6")

            trial = pinfo["trial"]
            self.text(x + 16, y + 510, f"试炼：从对应题库抽题，限时内连续答对 {trial['count']} 题", size=10, color="#9FE8C8")
            can = all(ok for _, ok in checks)
            self.button(x + 16, y + 542, w - 32, 52, "开启契约试炼", lambda k=key: self.run_pet_trial(k),
                        bg="#244C78" if can else "#1B273E", outline=col, size=13, disabled=not can,
                        sub="试炼通过后自动扣除金币/晶石并缔结契约" if can else "先达成上方全部契约条件")
            self.text(x + 16, y + 608, "助战效果：\n" + fit_cn(pinfo["assist_desc"], 32), size=10, color="#B8D4FF")
        else:
            self.text(x + 16, y + 356, f"等级 Lv.{ps['lv']}   成长经验 {ps['exp']}/{ps['lv']*20}   亲密度 {ps['bond']}", size=11, color="#FFE39A", bold=True)
            self.text(x + 16, y + 384, fit_cn(pinfo["passive_desc"][stg - 1], 48), size=10, color="#8FF0C8")
            self.text(x + 16, y + 408, fit_cn("助战：" + pinfo["assist_desc"], 50), size=10, color="#C8DAF8")

            self.button(x + 16, y + 446, 178, 42, "设为出战灵宠", lambda k=key: self.set_active_pet(k),
                        bg="#2C4E78" if self.st["active_pet"] != key else "#234B3A", size=11,
                        disabled=self.st["active_pet"] == key)
            self.button(x + 202, y + 446, 176, 42, f"喂灵宠丹×{self.st['pills']}", lambda k=key: self.feed_pet_pill(k),
                        bg="#3C2D5C", size=11, disabled=self.st["pills"] <= 0)

            if stg < 3:
                self.text(x + 16, y + 496, f"进化至「{pinfo['stage_names'][stg]}」条件：", size=10, color="#FFE39A", bold=True)
                checks = self.pet_evo_checks(key)
                short_labels = [
                    f"等级≥{pinfo['evo_cost'][stg]['lv']}（现Lv{ps['lv']}）",
                    f"亲密≥{pinfo['evo_cost'][stg]['bond']}（现{ps['bond']}）",
                    f"晶石≥{pinfo['evo_cost'][stg]['crystal']}（现{self.st['crystals']}）",
                    f"金币≥{pinfo['evo_cost'][stg]['gold']}（现{self.st['gold']}）",
                ]
                for ci in range(4):
                    col_i, row_i = ci % 2, ci // 2
                    self.text(x + 16 + col_i * 188, y + 518 + row_i * 20,
                              ("√ " if checks[ci][1] else "× ") + short_labels[ci],
                              size=9, color="#7AF0A6" if checks[ci][1] else "#FFA6A6")
                cr_txt = f"通关需求：{pinfo['evo_clear_text'][stg]}"
                self.text(x + 16, y + 558, ("√ " if checks[4][1] else "× ") + cr_txt,
                          size=9, color="#7AF0A6" if checks[4][1] else "#FFA6A6")
                can_evo = all(ok for _, ok in checks)
                self.button(x + 16, y + 586, w - 32, 58, f"◆ 进化：{pinfo['stage_names'][stg]}",
                            lambda k=key: self.evolve_pet(k), bg="#4B3B22" if can_evo else "#1B273E",
                            outline="#FFD66E" if can_evo else "#3A4C6E", size=12, disabled=not can_evo,
                            sub="进化后立绘形态、被动加成与助战全面强化")
            else:
                self.text(x + 16, y + 530, "◆ 已进化为终极神兽形态 ◆\n本系灵宠已达最高生命层次", size=13, color="#FFD66E", bold=True)

    def set_active_pet(self, key):
        if self.st["pets"][key]["owned"]:
            self.st["active_pet"] = key
            self.stats = player_stats(self.st)
            self.sound.play("buy")
            self.save_state()
            self.show_pets_mounts("pets")

    def feed_pet_pill(self, key):
        if self.st["pills"] <= 0 or not self.st["pets"][key]["owned"]:
            return
        self.st["pills"] -= 1
        p = self.st["pets"][key]
        p["exp"] += 30
        p["bond"] += 10
        while p["exp"] >= p["lv"] * 20 and p["lv"] < 40:
            p["exp"] -= p["lv"] * 20
            p["lv"] += 1
        self.sound.play("ok")
        self.save_state()
        self.show_pets_mounts("pets")

    def run_pet_trial(self, key):
        pinfo = data.PETS[key]
        need = pinfo["need"]

        def on_pass():
            self.st["gold"] -= need["gold"]
            self.st["crystals"] -= need.get("crystal", 0)
            ps = self.st["pets"][key]
            ps["owned"] = True
            self.st["active_pet"] = key  # 新契约自动设为出战，惊喜立即可见
            self.stats = player_stats(self.st)
            self.save_state()
            self.show_pets_mounts("pets")
            self.burst_particles(640, 400, data.SCHOOLS[pinfo["school"]]["color"], 80, 340)
            self.show_toast(f"契约达成！【{pinfo['stage_names'][0]}】成为你的伙伴，已自动设为出战灵宠！")

        self.start_trial(f"{pinfo['name']} · 契约试炼", pinfo["trial"], on_pass)

    def evolve_pet(self, key):
        pinfo = data.PETS[key]
        ps = self.st["pets"][key]
        checks = self.pet_evo_checks(key)
        if ps["stage"] >= 3 or not all(ok for _, ok in checks):
            return
        cost = pinfo["evo_cost"][ps["stage"]]
        self.st["crystals"] -= cost["crystal"]
        self.st["gold"] -= cost["gold"]
        ps["stage"] += 1
        self.stats = player_stats(self.st)
        self.sound.play("win")
        self.save_state()
        self.show_pets_mounts("pets")
        self.burst_particles(640, 360, data.SCHOOLS[pinfo["school"]]["color"], 90, 360)
        self.add_ring(640, 360, "#FFD66E", 260, 0.8, points=12)
        self.show_toast(f"◆ 进化成功！{pinfo['name']} 蜕变为【{pinfo['stage_names'][ps['stage'] - 1]}】，战力大幅提升！")

    def draw_mount_card(self, m, x, y, w, h):
        owned = bool(self.st["mounts"].get(str(m["id"])))
        riding = str(self.st["active_mount"]) == str(m["id"])
        self.panel(x, y, x + w, y + h, fill="#1A2238", outline="#FFB86B" if riding else "#5A6E96", width=2 if riding else 1)
        self.text(x + 16, y + 16, f"◆ {m['name']}", size=20, color="#FFD8A8", bold=True)
        self.text(x + 16, y + 52, m["sub"], size=10, color="#B8D4FF")
        self.canvas.create_oval(x + 30, y + 326, x + w - 30, y + 356, fill="#0A1220", outline="#FFB86B", width=2, tags=("ui",))
        self.canvas.create_image(x + w / 2, y + 336, image=self.img(f"{m['key']}_card"), anchor="s", tags=("ui",))
        bonus_lines = "\n".join(wrap_cn(m["bonus_text"], 46)[:2])
        self.text(x + 16, y + 360, bonus_lines, size=10, color="#FFE39A", bold=True)

        if not owned:
            u = m["unlock"]
            cr, cs = map(int, u["clear"].split("-"))
            ok_clear = has_cleared(self.st, cr, cs)
            checks = [
                (u["clear_text"], ok_clear),
                (f"等级 ≥ {u['lv']}（现 {self.st['level']}）", self.st["level"] >= u["lv"]),
                (f"历史最高连对 ≥ {u['max_combo']}（现 {self.st['max_combo']}）", self.st["max_combo"] >= u["max_combo"]),
                (f"金币 ≥ {u['gold']}（通过后扣）", self.st["gold"] >= u["gold"]),
                (f"神魂晶石 ≥ {u['crystal']}（通过后扣）", self.st["crystals"] >= u["crystal"]),
            ]
            for ci, (lb, ok) in enumerate(checks):
                self.text(x + 16, y + 412 + ci * 25, ("√ " if ok else "× ") + fit_cn(lb, 46), size=10, color="#7AF0A6" if ok else "#FFA6A6")
            can = all(ok for _, ok in checks)
            trial_n = m["trial"]["count"]
            self.button(x + 16, y + 556, w - 32, 64, "开启神兽驯服试炼",
                        lambda mm=m: self.run_mount_trial(mm),
                        bg="#5A3B20" if can else "#1B273E", outline="#FFB86B", size=12, disabled=not can,
                        sub=f"驯服试炼：限时内连续答对 {trial_n} 题" if can else "先达成上方驯服条件")

        else:
            self.text(x + 16, y + 410, "√ 已驯服此神兽坐骑", size=15, color="#6FF0A8", bold=True)
            self.text(x + 16, y + 446, "骑乘后坐骑立绘将出现在主页与战场左侧，\n为你提供坐骑光环属性与战斗特效。", size=11, color="#C8DAF8")
            self.button(x + 16, y + 540, w - 32, 56, "正在骑乘（点击卸下）" if riding else "骑乘出征",
                        lambda mid=m["id"]: self.toggle_mount_ride(mid), bg="#4E3622" if riding else "#244C78", size=13)

    def run_mount_trial(self, m):
        u = m["unlock"]

        def on_pass():
            self.st["gold"] -= u["gold"]
            self.st["crystals"] -= u["crystal"]
            self.st["mounts"][str(m["id"])] = True
            self.st["active_mount"] = str(m["id"])
            self.stats = player_stats(self.st)
            self.save_state()
            self.show_pets_mounts("mounts")
            self.burst_particles(640, 360, "#FFB86B", 90, 360)
            self.show_toast(f"驯服成功！【{m['name']}】已认你为主并自动骑乘！")

        self.start_trial(f"{m['name']} · 驯服试炼", m["trial"], on_pass)

    def toggle_mount_ride(self, mid):
        key = str(mid)
        if self.st["active_mount"] == key:
            self.st["active_mount"] = None
        else:
            self.st["active_mount"] = key
        self.stats = player_stats(self.st)
        self.sound.play("buy")
        self.save_state()
        self.show_pets_mounts("mounts")

    # ==================================================================
    # 神兵锻造坊与营地补给
    # ==================================================================
    def show_weapons(self, selected="fire"):
        self.screen = "weapons"
        # 允许传入传说武器字典 id 或老 id
        legend = [w for w in data.WEAPONS if not w.get("shop_only")]
        if selected not in [w["id"] for w in legend]:
            selected = "fire"
        self.weapon_selected = selected
        self.clear_screen()
        self.set_bg("map4")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0E1526", outline="", tags=("ui",))
        self.top_bar("神兵锻造坊 · 七系传说武器", self.show_home)

        for i, w in enumerate(legend):
            x = 24 + i * 178
            y = 74
            sel = w["id"] == selected
            owned = w["id"] in self.st["weapons"]
            eq = self.st["equipped_weapon"] == w["id"]
            sc = data.SCHOOLS[w["school"]]
            btag = f"wsel{i}"
            self.panel(x, y, x + 168, y + 168, fill="#1E2A44" if sel else "#142036",
                       outline="#FFD66E" if sel else "#4A5F85", width=3 if sel else 1)
            iid = self.canvas.create_image(x + 84, y + 58, image=self.img(w["icon"] + "_mid"), anchor="center", tags=("ui", btag))
            t1 = self.text(x + 84, y + 112, w["name"], size=11, color=sc["light"], anchor="n", bold=True)
            self.canvas.addtag_withtag(btag, t1)
            tag_txt = "√ 已装备" if eq else ("已锻造" if owned else f"{w['tier']}")
            t2 = self.text(x + 84, y + 138, tag_txt, size=10, color="#6FF0A8" if (eq or owned) else "#B8D4FF", anchor="n")
            self.canvas.addtag_withtag(btag, t2)
            self.canvas.tag_bind(btag, "<Button-1>", lambda _e, wid=w["id"]: self.show_weapons(wid))

        self.draw_weapon_detail()
        self.draw_camp_shop()

    def draw_weapon_detail(self):
        w = get_weapon_def(self.weapon_selected)
        sc = data.SCHOOLS[w["school"]]
        x, y, pw, ph = 24, 254, 520, 532
        self.panel(x, y, x + pw, y + ph, fill="#152138", outline=sc["color"], width=2)
        self.canvas.create_image(x + 118, y + 134, image=self.img(w["icon"] + "_show"), anchor="center", tags=("ui",))
        self.text(x + 248, y + 26, w["name"], size=20, color=sc["light"], bold=True)
        self.text(x + 248, y + 62, f"{w['tier']} · {sc['name']}系神兵", size=11, color=sc["color"], bold=True)
        self.text(x + 248, y + 94, f"攻击 +{w['atk']}  防御 +{w['df']}\n暴击率 +{w['crit']}%", size=11, color="#FFE39A", bold=True)
        self.text(x + 248, y + 138, "\n".join(wrap_cn(w["special"], 24)[:3]), size=10, color="#B8D4FF")

        owned = w["id"] in self.st["weapons"]
        eq = self.st["equipped_weapon"] == w["id"]
        src_reg = data.SHARD_SOURCE_REGION[w["school"]]
        src_rname = data.REGIONS[src_reg - 1]["name"]

        if not owned:
            self.text(x + 24, y + 266, "神兵锻造条件（高门槛试炼，残卷收集为主）：", size=12, color="#FFE39A", bold=True)
            shard_have = self.st["shards"][w["school"]]
            checks = [
                (f"金币 ≥ {w['gold']}（锻造后扣）", self.st["gold"] >= w["gold"]),
                (f"{sc['name']}系修为 ≥ {w['qi']}（{self.st['qi'][w['school']]}）", self.st["qi"][w["school"]] >= w["qi"]),
                (f"{reg_shard_name(w['school'])} ≥ {w['shards']}（{shard_have}）", shard_have >= w["shards"]),
                (f"晶石 ≥ {w['crystal']}（当前 {self.st['crystals']}）", self.st["crystals"] >= w["crystal"]),
            ]
            for ci, (lb, ok) in enumerate(checks):
                col_i, row_i = ci % 2, ci // 2
                self.text(x + 24 + col_i * 244, y + 296 + row_i * 28, ("√ " if ok else "× ") + lb, size=10, color="#7AF0A6" if ok else "#FFA6A6")
            tip1 = wrap_cn(f"残卷出处：【{src_rname}】领主/地区之王掉落，或神铁熔炉兑换。", 74)[:2]
            tip2 = wrap_cn(f"锻造试炼：限时连续答对 {w['trial_n']} 题（入场费 50 金币）。", 74)[:2]
            self.text(x + 24, y + 360, "\n".join(tip1), size=10, color="#9FE8C8")
            self.text(x + 24, y + 398, "\n".join(tip2), size=10, color="#9FE8C8")
            can = all(ok for _, ok in checks) and self.st["gold"] >= 50
            self.button(x + 24, y + 448, pw - 48, 68, "开启神兵锻造试炼", lambda wp=w: self.run_weapon_forge(wp),
                        bg="#633821" if can else "#1B273E", outline=sc["color"], size=15, disabled=not can,
                        sub="满足材料后开启试炼 · 成功后自动装备" if can else "先达成上方残卷、修为与晶石条件")
        else:
            self.text(x + 24, y + 240, "√ 此神兵已被你锻造并收入囊中！", size=15, color="#6FF0A8", bold=True)
            self.text(x + 24, y + 284, f"武器特性：{w['special']}\n\n装备后，主角身侧将悬浮该神兵虚影，普通攻击与技能释放\n时化作流光飞剑直取 Boss，并附带对应学派光效！", size=12, color="#CFE0FA")
            self.button(x + 24, y + 444, pw - 48, 68, "已装备此神兵" if eq else "立即装备此神兵",
                        lambda wid=w["id"]: self.equip_weapon(wid), bg="#2C5B43" if eq else "#2B528F",
                        outline="#6FF0A8" if eq else "#8CC4FF", size=15, disabled=eq)

    def run_weapon_forge(self, w):
        fee = 50
        if self.st["gold"] < fee:
            self.show_toast("需要至少 50 金币支付炉火费！")
            return
        trial_cfg = {"cats": data.SCHOOLS[w["school"]]["categories"], "count": w["trial_n"], "time": 35}

        def on_pass():
            self.st["gold"] -= w["gold"]
            self.st["crystals"] -= w["crystal"]
            self.st["shards"][w["school"]] -= w["shards"]
            if w["id"] not in self.st["weapons"]:
                self.st["weapons"].append(w["id"])
            self.st["equipped_weapon"] = w["id"]
            self.stats = player_stats(self.st)
            self.save_state()
            self.show_weapons(w["id"])
            self.burst_particles(640, 360, data.SCHOOLS[w["school"]]["color"], 100, 380)
            self.show_toast(f"锻造成功！【{w['name']}】横空出世，已自动装备！", width=600)

        self.start_trial(f"{w['name']} · 神兵锻造试炼", trial_cfg, on_pass, attempt_fee=fee)

    def equip_weapon(self, wid):
        if wid in self.st["weapons"]:
            self.st["equipped_weapon"] = wid
            self.stats = player_stats(self.st)
            self.sound.play("buy")
            self.save_state()
            self.show_weapons(self.weapon_selected)

    def draw_camp_shop(self):
        x, y, pw, ph = 560, 254, 700, 532
        self.panel(x, y, x + pw, y + ph, fill="#152038", outline="#6B88B8", width=2)
        self.text(x + 24, y + 18, "营地补给站（金币直接购买，无需试炼）", size=16, color="#FFE39A", bold=True)

        # 补给品列表
        for i, wid in enumerate(("iron_sword", "steel_sword")):
            wp = get_weapon_def(wid)
            oy = y + 58 + i * 66
            owned = wid in self.st["weapons"]
            eq = self.st["equipped_weapon"] == wid
            can_buy = (not owned) and self.st["gold"] >= wp["price"] and (not wp["need_clear"] or has_cleared(self.st, 1, 3))
            desc = f"{wp['name']}  [攻+{wp['atk']} 防+{wp['df']} 暴击+{wp['crit']}%]"
            sub = ("√ 已装备" if eq else ("已购买（点右侧装备）" if owned else f"售价 {wp['price']} 金币")) + (f" | {wp['special']}" if not owned else "")
            self.button(x + 20, oy, 460, 56, desc, lambda k=wid: self.buy_or_equip_basic_weapon(k),
                        bg="#27466B" if can_buy else "#1E2E4B", size=12, sub=sub, disabled=False,
                        outline="#7FB2FF" if can_buy else "#445A80")

        # 药剂与灵宠丹购买行
        self.button(x + 20, y + 196, 222, 64, f"圣愈药剂 ×{self.st['potions']}", lambda: self.buy_supply("potion"),
                    bg="#234B35", outline="#7CE89B", size=13, sub="45金币 · 战斗回血40%")
        self.button(x + 258, y + 196, 222, 64, f"灵宠丹 ×{self.st['pills']}", lambda: self.buy_supply("pill"),
                    bg="#3E2C5E", outline="#C39BFF", size=13, sub="90金币 · 宠物经验+30")

        # 当前角色战力面板 + 立绘预览
        st_obj = player_stats(self.st)
        round_rect(self.canvas, x + 20, y + 282, x + 492, y + ph - 18, 12, fill="#0F1A2E", outline="#3E5988", width=1, tags=("ui",))
        self.text(x + 34, y + 294, "角色当前综合战力面板", size=13, color="#FFE39A", bold=True)
        lines = [
            f"生命上限：{st_obj['max_hp']}     攻击力：{st_obj['atk']}     防御力：{st_obj['df']}",
            f"暴击率：{st_obj['crit']}%     暴击伤害：{st_obj['crit_dmg']}%     吸血：{int(st_obj['lifesteal']*100)}%",
            f"每回合回复：{st_obj['regen']} HP     金币加成：+{st_obj['gold_pct']}%",
            f"出战宠物：{data.PETS[self.st['active_pet']]['name'] if self.st['active_pet'] else '无'}",
            f"当前坐骑：{next((m['name'] for m in data.MOUNTS if str(m['id']) == str(self.st['active_mount'])), '无')}",
        ]
        for i, ln in enumerate(lines):
            self.text(x + 34, y + 328 + i * 32, ln, size=12, color="#DCE7FF")

        self.canvas.create_image(x + 598, y + ph - 16, image=self.img(data.HERO_FORMS[self.st["hero_form"] - 1]["key"] + "_shop"), anchor="s", tags=("ui",))

    def buy_or_equip_basic_weapon(self, wid):
        wp = get_weapon_def(wid)
        if wid in self.st["weapons"]:
            self.st["equipped_weapon"] = wid
        else:
            if wp["need_clear"] and not has_cleared(self.st, 1, 3):
                self.show_toast("需要通关翡翠幽林第3关后才能在营地购买百炼精钢剑。")
                return
            if self.st["gold"] < wp["price"]:
                self.show_toast("金币不足！")
                return
            self.st["gold"] -= wp["price"]
            self.st["weapons"].append(wid)
            self.st["equipped_weapon"] = wid
        self.sound.play("buy")
        self.save_state()
        self.show_weapons(self.weapon_selected)

    def buy_supply(self, kind):
        price = 45 if kind == "potion" else 90
        if self.st["gold"] < price:
            self.show_toast("金币不足！去刷题或挑战怪物赚取金币吧。")
            return
        self.st["gold"] -= price
        if kind == "potion":
            self.st["potions"] += 1
        else:
            self.st["pills"] += 1
        self.sound.play("buy")
        self.save_state()
        self.show_weapons(self.weapon_selected)

    # ==================================================================
    # 万题库自由刷题（答题后给出解法 + 相关知识点 + 易混概念 + 代码例子）
    # ==================================================================
    def show_practice_menu(self):
        self.screen = "practice"
        self.clear_screen()
        self.set_bg("map3")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D172B", outline="", tags=("ui",))
        self.top_bar("21500 题库自由刷题 · 边学边涨学派修为", self.show_home)

        self.practice_diff = getattr(self, "practice_diff", None)
        diff_names = {None: "全部难度（1~3星混合）", 1: "难度 1 星（基础巩固）", 2: "难度 2 星（进阶提升）", 3: "难度 3 星（冲刺压轴）"}
        self.text(24, 76, "选择专题分类开始刷题。答对题目自动为对应学派积累【修为】，用于解锁与进化技能：", size=12, color="#C8DAF8")
        self.button(980, 72, 278, 36, "难度筛选：" + diff_names[self.practice_diff], self.cycle_practice_diff, size=11)

        cat_to_schools = {}
        for sk, info in data.SCHOOLS.items():
            for cat in info["categories"]:
                cat_to_schools.setdefault(cat, []).append(f"{info['name']}系")

        for i, cat in enumerate(core.CATEGORY_CHOICE_LIST):
            col, row = i % 2, i // 2
            x = 24 + col * 620
            y = 124 + row * 126
            cnt = len(self.deck.by_category.get(cat, []))
            sch_txt = "、".join(cat_to_schools.get(cat, ["恶魔系(错题修炼)"]))
            self.panel(x, y, x + 596, y + 112, fill="#152440", outline="#4E74AD")
            self.text(x + 20, y + 12, f"{cat}", size=17, color="#FFE39A", bold=True)
            self.text(x + 20, y + 44, f"题库数量：{cnt} 题  |  关联学派：{sch_txt}", size=11, color="#9FD4FF")
            self.text(x + 20, y + 70, f"你的战绩：答对 {self.st['cat_correct'].get(cat, 0)} 题 / 答错 {self.st['cat_wrong'].get(cat, 0)} 题", size=10, color="#B8C8E8")
            self.button(x + 424, y + 28, 156, 58, "开始刷题", lambda c=cat: self.start_practice(c), bg="#244B7E", outline="#7FB2FF", size=13)

        # 第 8 个卡片：综合随机模式
        x, y = 24 + 620, 124 + 3 * 126
        self.panel(x, y, x + 596, y + 112, fill="#2B2146", outline="#B99BFF")
        self.text(x + 20, y + 12, "全科综合随机大练兵", size=17, color="#E2C8FF", bold=True)
        self.text(x + 20, y + 44, "随机抽取 21,500 题中的任意分类题目，模拟真实考场的混合题型", size=11, color="#D4C6F8")
        self.button(x + 424, y + 28, 156, 58, "随机刷题", lambda: self.start_practice(None), bg="#4B357C", outline="#C8A8FF", size=13)

    def cycle_practice_diff(self):
        order = [None, 1, 2, 3]
        self.practice_diff = order[(order.index(getattr(self, "practice_diff", None)) + 1) % 4]
        self.show_practice_menu()

    def draw_practice_question(self, q, show_ans, next_label="下一题 →", next_cmd=None):
        """刷题与错题本共用：左立绘数据栏 + 右题干选项与深度解析面板。"""
        mode = self.practice.get("mode", "free")
        self.clear_screen()
        self.set_bg("map3")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0B1528", outline="", tags=("ui",))
        self.top_bar("错题本修炼 · 答对即毕业并涨恶魔修为" if mode == "wrongbook" else "自由刷题 · 真题解析与考点拓展",
                     self.show_practice_menu if mode == "free" else self.show_wrongbook_menu)

        # 左侧数据栏与主角立绘
        self.panel(18, 76, 284, 430, fill="#14233C", outline="#5A7DB5")
        self.text(34, 90, "本轮战绩", size=15, color="#FFE39A", bold=True)
        total, corr = self.practice["total"], self.practice["correct"]
        rate = (corr / total * 100) if total else 0.0
        self.text(34, 126, f"已答：{total} 题\n答对：{corr} 题\n正确率：{rate:.1f}%\n当前连击：{self.practice['combo']}", size=12, color="#DCE7FF")
        self.text(34, 254, f"恶魔系修为：{self.st['qi']['dark']}\n错题本剩余：{len(self.wrong_book)} 题\n题库总答题：{self.st['total_answered']}", size=11, color="#9FE8C8")
        if mode == "wrongbook":
            self.button(34, 370, 234, 42, "重新抽取剩余错题", lambda: self.start_wrong_quiz(), size=11)

        hk = data.HERO_FORMS[self.st["hero_form"] - 1]["key"] + "_battle"
        self.canvas.create_image(150, 786, image=self.img(hk), anchor="s", tags=("ui",))

        # 右侧题干面板
        self.panel(300, 76, 1264, 788, fill="#101C33", outline="#C9A45C", width=2)
        stars = "★" * q["difficulty"] + "☆" * (3 - q["difficulty"])
        self.text(320, 88, f"[{q['category']}]  难度：{stars}  考点：{q.get('knowledge_point', '')}", size=12, color="#8EC8FF", bold=True)

        qlines = wrap_cn(q["question"], 108)
        qsize = 15 if len(qlines) <= 2 else 13
        self.text(320, 118, "\n".join(qlines[:4]), size=qsize, color="#FFFFFF", bold=True)

        self.practice_opt_boxes = []
        for i in range(4):
            ox = 320 + (i % 2) * 466
            oy = 214 + (i // 2) * 78
            letter = "ABCD"[i]
            txt = str(q["options"][i])
            lines = wrap_cn(f"{letter}. {txt}", 70)
            shown = make_lines_text(lines, 2)
            bg_col, ol_col = "#1C3054", "#5C82C2"
            if show_ans:
                if letter == q["answer"]:
                    bg_col, ol_col = "#1D4D36", "#5AF098"
                elif self.practice["picked"] == letter:
                    bg_col, ol_col = "#572530", "#FF6E7E"
            oid = round_rect(self.canvas, ox, oy, ox + 450, oy + 68, 10, fill=bg_col, outline=ol_col, width=2, tags=("ui",))
            tid = self.canvas.create_text(ox + 16, oy + 34, text=shown, fill="#F2F7FF", font=(FONT, 12, "bold"),
                                          anchor="w", justify="left", tags=("ui",))
            self.practice_opt_boxes.append(oid)
            if not show_ans:
                self.canvas.tag_bind(oid, "<Button-1>", lambda _e, k=i: self.practice_answer("ABCD"[k]))
                self.canvas.tag_bind(tid, "<Button-1>", lambda _e, k=i: self.practice_answer("ABCD"[k]))

        if not show_ans:
            self.text(320, 380, "提示：点击选项卡片作答，答错会自动加入错题本；错题本中答对可自动毕业移出。", size=11, color="#9FB6DF")
            return

        # 解析与知识拓展区
        ans_right = (self.practice["picked"] == q["answer"])
        banner = f"√ 回答正确！{'错题已毕业移出错题本，恶魔修为 +8' if mode == 'wrongbook' else '修为已增长'}" if ans_right else f"× 回答错误，正确答案：{q['answer']}（已自动收录错题本）"
        self.text(320, 376, banner, size=13, color="#6FF0A8" if ans_right else "#FF8E9E", bold=True)

        exp_lines = make_lines_text(wrap_cn("解析：" + q["explanation"], 88), 2)
        self.text(320, 404, exp_lines, size=11, color="#E4ECFF", width=916)

        point, confuse, example = data.get_knowledge_tip(q)
        pt_txt = make_lines_text(wrap_cn("【相关知识点】" + point, 92), 2)
        cf_txt = make_lines_text(wrap_cn("【易混概念】" + confuse, 92), 2)
        self.text(320, 450, pt_txt, size=10, color="#9FD8FF", width=916)
        self.text(320, 492, cf_txt, size=10, color="#FFD48A", width=916)

        # 代码示例框（等宽字体，深色底）
        round_rect(self.canvas, 320, 540, 1238, 700, 10, fill="#09111F", outline="#35598C", width=1, tags=("ui",))
        self.text(334, 550, "【配套代码例子】", size=10, color="#7FD8FF", bold=True)
        self.canvas.create_text(334, 576, text=example, fill="#B8F2C8", font=(MONO, 10), anchor="nw", justify="left", tags=("ui",))

        self.button(1010, 718, 230, 54, next_label, next_cmd or self.practice_next, bg="#2B528F", outline="#8CC4FF", size=14)

    def start_practice(self, cat):
        self.practice = {"mode": "free", "cat": cat, "diff": getattr(self, "practice_diff", None),
                         "q": None, "picked": None, "correct": 0, "total": 0, "combo": 0}
        self.practice_next()

    def practice_next(self):
        p = self.practice
        if not p:
            return
        if p.get("mode") == "wrongbook":
            pool = list(self.wrong_book)
            if not pool:
                self.show_toast("太棒了！错题本已清空，所有错题均已攻克毕业！")
                self.show_wrongbook_menu()
                return
            p["q"] = random.choice(pool)
        else:
            q = self.deck.draw(p["cat"])
            if p["diff"]:
                # 从对应难度池中尽量抽对应难度题
                pool = [x for x in (self.deck.by_category.get(p["cat"], self.bank) if p["cat"] else self.bank) if x["difficulty"] == p["diff"]]
                q = random.choice(pool) if pool else q
            p["q"] = q
        p["picked"] = None
        self.draw_practice_question(p["q"], False)

    def practice_answer(self, letter):
        p = self.practice
        if not p or p["picked"] is not None:
            return
        p["picked"] = letter
        q = p["q"]
        p["total"] += 1
        right = letter == q["answer"]
        cat = q["category"]
        self.st["total_answered"] += 1
        if right:
            p["correct"] += 1
            p["combo"] += 1
            self.st["total_correct"] += 1
            self.st["cat_correct"][cat] = self.st["cat_correct"].get(cat, 0) + 1
            self.st["max_combo"] = max(self.st["max_combo"], p["combo"])
            for sk, info in data.SCHOOLS.items():
                if cat in info["categories"]:
                    self.st["qi"][sk] += 5 + q["difficulty"]
            self.gain_exp(5, quiet=True)
            self.st["gold"] += 2

            if p.get("mode") == "wrongbook":
                self.st["wrong_cleared"] += 1
                self.st["qi"]["dark"] += 8
                self.wrong_book = [w for w in self.wrong_book if w["question"] != q["question"]]
                core.save_wrong_book(self.wrong_book)
                self.save_state()
            self.sound.play("ok")
        else:
            p["combo"] = 0
            self.st["cat_wrong"][cat] = self.st["cat_wrong"].get(cat, 0) + 1
            core.add_wrong(self.wrong_book, q)
            core.save_wrong_book(self.wrong_book)
            self.sound.play("wrong")
        self.save_state()
        self.draw_practice_question(q, True)

    # ==================================================================
    # 错题本修炼入口
    # ==================================================================
    def show_wrongbook_menu(self):
        self.screen = "wrongbook"
        self.clear_screen()
        self.set_bg("map5")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#120E22", outline="", tags=("ui",))
        self.top_bar(f"错题本修炼（当前 {len(self.wrong_book)} 道未掌握错题）", self.show_home)
        self.panel(220, 130, 1060, 680, fill="#1B1733", outline="#C26BFF", width=2)

        self.text(640, 180, f"错题本共有 {len(self.wrong_book)} 题待攻克", size=24, color="#F2D8FF", anchor="n", bold=True)
        self.text(252, 228, "修炼规则：\n"
                            "· 题目来自你在战斗、刷题、模拟考与试炼中答错的题（自动收录）。\n"
                            "· 在错题重练中【答对】即可让该题毕业，自动移出错题本，并额外获得 +8 恶魔修为、+1 错题攻克数。\n"
                            "· 暗系灵宠【深渊魔灵】的契约条件之一就是错题重练答对满 20 题！\n"
                            "· 错题重练中答错不会被删除，而是留在错题本里下次继续考你。",
                  size=12, color="#DCD4F5", anchor="nw", width=780)

        self.button(350, 548, 270, 64, "开始错题重练", self.start_wrong_quiz,
                    bg="#4B2C72", outline="#C26BFF", size=15, disabled=(len(self.wrong_book) == 0))
        self.button(660, 548, 270, 64, "返回主页", self.show_home, bg="#223A63", outline="#7FB2FF", size=15)

    def start_wrong_quiz(self):
        if not self.wrong_book:
            self.show_wrongbook_menu()
            return
        self.practice = {"mode": "wrongbook", "q": None, "picked": None, "correct": 0, "total": 0, "combo": 0}
        self.practice_next()

    # ==================================================================
    # 计算机二级 Python 仿真模拟考（公共基础 10 题 + Python 30 题，每题 1 分）
    # ==================================================================
    def show_exam_intro(self):
        self.screen = "exam_intro"
        self.clear_screen()
        self.set_bg("map6")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D1728", outline="", tags=("ui",))
        self.top_bar("全国计算机等级考试 二级 Python · 选择题仿真", self.show_home)
        self.panel(200, 112, 1080, 720, fill="#142238", outline="#C9A45C", width=2)
        self.text(640, 148, "官方题型结构与过关标准", size=24, color="#FFE39A", anchor="n", bold=True)
        self.text(250, 210,
                  "1. 单项选择题共 40 题，每题 1 分，满分 40 分：\n"
                  "   · 公共基础知识 10 题（10 分）+ Python 语言程序设计 30 题（30 分）。\n"
                  "   · 本模拟器严格按此比例从 10000 题库中不重复抽题，限时 120 分钟。\n"
                  "2. 官方获证标准（科目代码 66）：总分（含操作题）达到 60 分及以上，\n"
                  "   且【选择题得分达到 20 分及以上（即本卷选择题一半分数）】。\n"
                  "3. 答题过程中不显示对错，可随时通过右侧【答题卡】跳题检查；\n"
                  "   点击【交卷】后统一判分，并给出每道错题的解析与考点拓展。",
                  size=14, color="#E2ECFF")
        self.button(360, 590, 260, 68, "开始全真模拟（40题）", self.start_exam, bg="#2C5A8A", outline="#8CC4FF", size=16)
        self.button(660, 590, 260, 68, "返回主页", self.show_home, bg="#263A58", size=16)

    def start_exam(self):
        pub = list(self.deck.by_category.get("公共基础知识", []))
        py_pool = [q for c in core.CATEGORY_CHOICE_LIST if c != "公共基础知识" for q in self.deck.by_category.get(c, [])]
        random.shuffle(pub)
        random.shuffle(py_pool)
        qs = pub[:10] + py_pool[:30]
        random.shuffle(qs)
        self.exam = {"qs": qs, "ans": {}, "cur": 0, "end_ts": time.monotonic() + 120 * 60, "submitted": False}
        self.render_exam()

    def render_exam(self):
        ex = self.exam
        if not ex or ex["submitted"]:
            return
        idx = ex["cur"]
        q = ex["qs"][idx]
        self.clear_screen()
        self.set_bg("map4")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D172A", outline="", tags=("ui",))
        self.top_bar(f"二级 Python 模拟考试 · 第 {idx + 1} / 40 题", self.show_home)
        self.ui_refs["exam_timer"] = self.text(920, 96, "", size=13, color="#FFD66E", anchor="ne", bold=True)

        # 题干
        self.panel(22, 78, 944, 788, fill="#101D34", outline="#C9A45C", width=2)
        self.text(42, 94, f"第 {idx + 1} 题  [{q['category']}]  （1 分）", size=13, color="#8EC8FF", bold=True)
        qlines = wrap_cn(q["question"], 92)
        self.text(42, 130, "\n".join(qlines[:4]), size=15, color="#FFFFFF", bold=True)

        cur_ans = ex["ans"].get(idx)
        for i in range(4):
            letter = "ABCD"[i]
            oy = 248 + i * 112
            chosen = cur_ans == letter
            bg_c = "#2B548A" if chosen else "#1A2C4B"
            ol_c = "#FFD66E" if chosen else "#4E6FA8"
            oid = round_rect(self.canvas, 42, oy, 922, oy + 94, 12, fill=bg_c, outline=ol_c, width=2, tags=("ui",))
            opt_txt = "\n".join(make_lines_text(wrap_cn(f"{letter}. {q['options'][i]}", 92), 2).split("\n"))
            tid = self.canvas.create_text(62, oy + 47, text=opt_txt, fill="#F4F8FF", font=(FONT, 13, "bold"),
                                          anchor="w", justify="left", tags=("ui",))
            for item in (oid, tid):
                self.canvas.tag_bind(item, "<Button-1>", lambda _e, l=letter: self.exam_choose(l))

        self.button(42, 720, 180, 48, "← 上一题", lambda: self.exam_jump(idx - 1), disabled=(idx == 0))
        self.button(250, 720, 180, 48, "下一题 →", lambda: self.exam_jump(idx + 1), disabled=(idx == 39))
        self.button(700, 720, 222, 48, "交卷并评分", self.confirm_submit_exam, bg="#5E2B35", outline="#FF8E9E")

        # 右侧答题卡
        self.panel(962, 78, 1264, 788, fill="#142036", outline="#5A78AD")
        self.text(1113, 96, "答 题 卡", size=16, color="#FFE39A", anchor="n", bold=True)
        for i in range(40):
            col, row = i % 5, i // 5
            bx = 980 + col * 54
            by = 140 + row * 50
            ansed = i in ex["ans"]
            fill_c = "#2D6CA8" if ansed else "#1D2C47"
            ol_c = "#FFD66E" if i == idx else ("#8CC4FF" if ansed else "#415578")
            rid = round_rect(self.canvas, bx, by, bx + 42, by + 38, 6, fill=fill_c, outline=ol_c, width=2 if i == idx else 1, tags=("ui",))
            tid = self.canvas.create_text(bx + 21, by + 19, text=str(i + 1), fill="#FFFFFF", font=(FONT, 10, "bold"), tags=("ui",))
            for item in (rid, tid):
                self.canvas.tag_bind(item, "<Button-1>", lambda _e, k=i: self.exam_jump(k))
        self.text(1113, 560, f"已答：{len(ex['ans'])} / 40 题", size=13, color="#8FF0B4", anchor="n", bold=True)
        self.text(1113, 596, "蓝块为已答，金框为当前题", size=10, color="#B8D4FF", anchor="n")
        self.button(984, 650, 256, 46, "交卷并评分", self.confirm_submit_exam, bg="#5E2B35", outline="#FF8E9E", size=13)
        self.update_exam_timer()

    def update_exam_timer(self):
        if self.screen != "exam" or not self.exam or self.exam["submitted"]:
            return
        left = max(0, int(self.exam["end_ts"] - time.monotonic()))
        m, s = divmod(left, 60)
        if "exam_timer" in self.ui_refs:
            self.canvas.itemconfig(self.ui_refs["exam_timer"], text=f"剩余时间 {m:02d}:{s:02d}")
        if left <= 0:
            self.submit_exam()

    def exam_choose(self, letter):
        ex = self.exam
        if ex and not ex["submitted"]:
            ex["ans"][ex["cur"]] = letter
            self.sound.play("click")
            self.render_exam()

    def exam_jump(self, i):
        if 0 <= i < 40 and self.exam and not self.exam["submitted"]:
            self.exam["cur"] = i
            self.render_exam()

    def confirm_submit_exam(self):
        top = self.open_dialog("确认交卷？", 500, 250)
        un = 40 - len(self.exam["ans"])
        self.dlg_label(top, f"你已作答 {40 - un} / 40 题，还有 {un} 题未作答。\n交卷后不可修改，是否立即交卷评分？", 30, 34, 13, "#FFE9A6")
        self.dlg_button(top, "确认交卷", 60, 160, 170, 48, lambda: (self.close_dialog(top), self.submit_exam()), "#8A3342")
        self.dlg_button(top, "继续答题", 270, 160, 170, 48, lambda: self.close_dialog(top), "#2B528F")

    def submit_exam(self):
        ex = self.exam
        if not ex or ex["submitted"]:
            return
        ex["submitted"] = True
        score = 0
        pub_ok = 0
        wrong_list = []
        for i, q in enumerate(ex["qs"]):
            user = ex["ans"].get(i)
            if user == q["answer"]:
                score += 1
                if q["category"] == "公共基础知识":
                    pub_ok += 1
            else:
                wrong_list.append((i, q, user))
                core.add_wrong(self.wrong_book, q)
        core.save_wrong_book(self.wrong_book)
        self.wrong_book = core.load_wrong_book()
        self.st["total_answered"] += len(ex["ans"])
        self.st["total_correct"] += score
        self.st["gold"] += score * 4
        self.save_state()
        self.show_exam_result(score, pub_ok, wrong_list)

    def show_exam_result(self, score, pub_ok, wrong_list):
        self.screen = "exam_result"
        self.clear_screen()
        self.set_bg("map6")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0E172B", outline="", tags=("ui",))
        self.top_bar("模拟考试 · 成绩单", self.show_home)
        self.panel(180, 92, 1100, 730, fill="#13223A", outline="#6FF0A8" if score >= 20 else "#FF8E9E", width=3)

        passed_choice = score >= 20
        self.text(640, 130, f"选择题得分：{score} / 40 分", size=36, color="#6FF0A8" if passed_choice else "#FF8E9E", anchor="n", bold=True)
        self.text(640, 192, "√ 已达到官方获证选择题 ≥ 20 分门槛！" if passed_choice else "× 未达到官方选择题 20 分及格线，继续加油刷题！",
                  size=16, color="#CFFFE0" if passed_choice else "#FFD2D8", anchor="n")
        py_score = score - pub_ok
        self.text(640, 242, f"公共基础知识：{pub_ok} / 10 分     Python 程序设计：{py_score} / 30 分     错题数：{len(wrong_list)}", size=14, color="#DCE7FF", anchor="n")
        self.text(640, 286, "提示：官方证书还要求总分（选择 40 + 操作 60）≥ 60 分；错题已全部自动收入错题本。", size=12, color="#9FB6DF", anchor="n")

        if wrong_list:
            self.button(330, 590, 290, 62, f"逐题复盘错题（{len(wrong_list)} 题）", lambda: self.show_exam_review(wrong_list, 0),
                        bg="#5E2E3B", outline="#FF9EB0", size=15)
        self.button(670, 590, 130, 62, "再考一次", self.start_exam, bg="#2B528F", size=14)
        self.button(820, 590, 150, 62, "回主页", self.show_home, bg="#23473D", size=14)

        # 展示前 8 道错题简览
        self.text(240, 340, "错题速览（题号 · 正确答案 · 你的答案）：", size=13, color="#FFE39A", bold=True)
        for k, (idx, q, user) in enumerate(wrong_list[:8]):
            col, row = k % 2, k // 2
            u_txt = user if user else "未答"
            self.text(240 + col * 430, 374 + row * 42, f"第{idx+1}题 [{q['knowledge_point'][:8]}] 正解{q['answer']} / 你选{u_txt}", size=11, color="#FFD8D8")

    def show_exam_review(self, wrong_list, pos):
        i_idx, q, user = wrong_list[pos]
        # 复用刷题解析界面展示错题复盘（只读解析 + 返回成绩单）
        self.practice = {"mode": "free", "picked": user or "Z", "correct": 0, "total": 0, "combo": 0, "q": q}
        lbl = "下一道错题 →" if pos + 1 < len(wrong_list) else "完成复盘 · 回主页"
        cmd = (lambda: self.show_exam_review(wrong_list, pos + 1)) if pos + 1 < len(wrong_list) else self.show_home
        self.draw_practice_question(q, True, next_label=lbl, next_cmd=cmd)

    # ==================================================================
    # 编程实操判题（复用 game.py 的 15 道二级编程题与自动测试）
    # ==================================================================
    def show_coding(self, idx=None):
        self.screen = "coding"
        if idx is not None:
            self.coding_index = idx
        self.st.setdefault("code_passed", [])
        task = core.CODING_TASKS[self.coding_index]
        self.clear_screen()
        self.set_bg("map1")
        round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0C1526", outline="", tags=("ui",))
        self.top_bar("编程实操判题 · 二级操作题真题模拟", self.show_home)

        # 左侧 15 题列表
        self.panel(14, 74, 272, 788, fill="#131F36", outline="#5A78AD")
        for i, t in enumerate(core.CODING_TASKS):
            y = 86 + i * 46
            passed = t["id"] in self.st["code_passed"]
            sel = i == self.coding_index
            lb = ("√ " if passed else "") + f"{t['id']}. {t['title'][:8]}"
            self.button(22, y, 242, 40, lb, lambda k=i: self.show_coding(k),
                        bg="#2B4F82" if sel else ("#1E3E30" if passed else "#182842"),
                        outline="#8CC4FF" if sel else "#3E567D", size=10, extra_tag="ctask")

        # 题目说明
        self.panel(286, 74, 1266, 242, fill="#15223C", outline="#C9A45C")
        self.text(306, 84, f"第 {task['id']} 题：{task['title']}   考点：{task['point']}", size=15, color="#FFE39A", bold=True)
        self.text(306, 114, task["desc"], size=11, color="#E6EEFF", width=930)
        self.text(306, 196, "判题用例：" + "、".join(f"{e} → {r}" for e, r in task["tests"][:4]), size=10, color="#9FE8C8")

        # 代码编辑器与输出框（嵌入原生 Text 控件，切屏时统一销毁）
        editor_frame = tk.Frame(self.root, bg="#0A1222", highlightbackground="#4E74AD", highlightthickness=2)
        editor = tk.Text(editor_frame, bg="#0B1424", fg="#E8F0FF", insertbackground="#FFFFFF",
                         font=(MONO, 12), undo=True, relief="flat", wrap="none")
        sb = tk.Scrollbar(editor_frame, command=editor.yview)
        editor.configure(yscrollcommand=sb.set)
        editor.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        win1 = self.canvas.create_window(286, 252, window=editor_frame, anchor="nw", width=980, height=330, tags=("ui",))
        self.embedded_widgets.append(editor_frame)

        out_frame = tk.Frame(self.root, bg="#0A1222", highlightbackground="#3B5886", highlightthickness=2)
        out_text = tk.Text(out_frame, bg="#0B1424", fg="#B8F2C8", font=(MONO, 10), relief="flat", wrap="word", state="normal")
        out_text.pack(fill="both", expand=True, padx=8, pady=6)
        win2 = self.canvas.create_window(286, 628, window=out_frame, anchor="nw", width=980, height=158, tags=("ui",))
        self.embedded_widgets.append(out_frame)

        # 初始化工作文件内容：编辑器里只放干净的 stub 函数体，判题时由 write_starter_file 写出
        self.code_files_dir = core.PRACTICE_DIR
        work_path = Path(core.PRACTICE_DIR) / f"gui_task_{task['id']}.py"
        # 若已有历史作答且未通过，读取上次代码；否则写模板
        saved_path = Path(core.PRACTICE_DIR) / f"last_task_{task['id']}.py"
        if saved_path.exists() and task["id"] not in self.st["code_passed"]:
            code = saved_path.read_text(encoding="utf-8", errors="ignore")
        else:
            code = task["stub"]
        editor.insert("1.0", code)

        def write_out(msg):
            out_text.config(state="normal")
            out_text.delete("1.0", "end")
            out_text.insert("1.0", msg)
            out_text.see("end")

        def save_code_only():
            src = editor.get("1.0", "end").strip() + "\n"
            Path(core.PRACTICE_DIR).mkdir(parents=True, exist_ok=True)
            saved_path.write_text(src, encoding="utf-8")
            return src

        def run_judge():
            src = save_code_only()
            write_out("正在本地 Python 子进程中运行测试用例……")
            self.root.update_idletasks()
            # write_starter_file 负责生成含判题入口的临时文件；这里把用户函数源码放入其中
            Path(work_path).write_text(src, encoding="utf-8")
            results, err = core.run_code_task(str(work_path), task)
            if err:
                write_out("× 判题失败：\n" + err)
                self.sound.play("wrong")
                return
            lines_out = []
            for item in results:
                if isinstance(item, dict):
                    ok_one = bool(item.get("pass"))
                    mark = "√" if ok_one else "×"
                    lines_out.append(f"{mark} {item.get('desc', '')}：返回 {item.get('got')}，期望 {item.get('expected')}")
                else:
                    lines_out.append(str(item))
            ok_flag = bool(results) and all(isinstance(it, dict) and it.get("pass") for it in results) and len(results) == len(task["tests"])
            write_out(("★ 全部测试通过！\n" if ok_flag else "【警报】部分测试未通过，请检查逻辑：\n") + "\n".join(lines_out))
            if ok_flag:
                if task["id"] not in self.st["code_passed"]:
                    self.st["code_passed"].append(task["id"])
                self.st["gold"] += 120
                self.st["crystals"] += 1
                self.st["crystal_total"] += 1
                self.gain_exp(60, quiet=True)
                self.save_state()
                self.sound.play("win")

        self.button(286, 590, 200, 32, "▶ 保存并自动判题", run_judge, bg="#23633D", outline="#6FF0A8", size=11)
        self.button(498, 590, 160, 32, "重置为题目模板", lambda: (editor.delete("1.0", "end"), editor.insert("1.0", task["stub"]), saved_path.unlink(missing_ok=True)), size=11)
        self.button(670, 590, 130, 32, "查看提示", lambda: write_out("【思路提示】\n" + task["hint"]), bg="#3D3164", size=11)
        self.button(812, 590, 180, 32, "参考解法与解析", lambda: write_out("【参考解法】\n" + task["ref"] + "\n【二级考点解析】\n" + task["explain"]), bg="#4A3A1E", size=11)
        self.button(1004, 590, 262, 32, "在文件夹中打开作答目录", lambda: os.startfile(str(core.PRACTICE_DIR)), size=11)

    def add_log_coding_reward(self, write_out, task):
        prev = self.canvas.find_withtag("out_last")  # 不覆盖输出区，直接追加奖励提示即可
        self.show_toast(f"编程题【{task['title']}】判题通过！奖励：金币 +120、神魂晶石 +1、经验 +60！")


# ======================================================================
# CG 放映室（MCI 内嵌 MP4 播放 + 立绘动态画卷演出）
# ======================================================================

def cinema_show(self):
    """CG 放映室主界面。"""
    self.screen = "cinema"
    self.clear_screen()
    self.set_bg("map7")
    round_rect(self.canvas, 0, 62, WIDTH, HEIGHT, 0, fill="#0D1224", outline="", tags=("ui",))
    self.top_bar("CG 放映室 · 视频播放器与立绘动态画卷", self.show_home)
    self.panel(50, 96, 1230, 756, fill="#141B30", outline="#B98CFF", width=2)

    self.text(82, 122, "关于视频生成与播放功能（如实说明）", size=20, color="#FFE39A", bold=True)
    msg = (
        "· 你确认生成视频后，豆包视频模型接口正式返回：「当前免费体验套餐不支持创作功能（需开通订阅）」，\n"
        "  并明确要求不要自动重试。因此本次没有产出 AI 视频文件（失败发生在扣费前，未消耗你的视频额度）。\n"
        "· 游戏内已为你预置完整【本地 MP4 播放器】：你可以把任意 MP4 文件放进 assets/videos/ 文件夹，\n"
        "  或直接点击右侧按钮选择一个本地视频文件，即可在游戏内嵌窗口中用 MCI 引擎直接播放。\n"
        "· 下方也可播放用游戏原画立绘制作的【动态画卷演出】（镜头推拉、光效粒子、圣魔神王出场），\n"
        "  它由游戏画面实时渲染，不是 AI 视频模型产物，仅供在暂无视频素材时观赏战斗意境。"
    )
    self.text(82, 172, msg, size=13, color="#DCE7FF")

    # 中间放圣魔神王立绘预览
    self.canvas.create_image(320, 720, image=self.img("hero3_show"), anchor="s", tags=("ui",))

    self.button(590, 400, 560, 68, "◆ 选择本地视频文件内嵌播放（MP4 / AVI / WMV）", self.cinema_pick_video,
                bg="#2B4478", outline="#8CC4FF", size=15, sub="使用 Windows MCI 播放器直接嵌入窗口，若格式不支持则调系统播放器")
    self.button(590, 490, 270, 68, "▶ 播放动态画卷演出", self.cinema_play_kenburns,
                bg="#4B2E78", outline="#C39BFF", size=14, sub="约 9 秒立绘运镜与原画特效演出")
    self.button(880, 490, 270, 68, "打开 assets/videos 目录", lambda: os.startfile(str(BASE_DIR / "assets" / "videos")),
                bg="#234C42", outline="#6FF0C8", size=13, sub="把自己下载的 MP4 放进此文件夹")

    self.cinema_video_list = []
    vdir = BASE_DIR / "assets" / "videos"
    mp4s = list(vdir.glob("*.mp4")) if vdir.exists() else []
    if mp4s:
        self.text(590, 592, f"检测到 {len(mp4s)} 个本地 MP4 素材，点击下方一键播放：", size=12, color="#9FE8C8")
        for i, p in enumerate(mp4s[:2]):
            self.button(590 + i * 285, 626, 275, 48, f"播放 {p.name[:16]}", lambda pp=str(p): self.cinema_play_file(pp), size=11)


def cinema_pick_video(self):
    from tkinter import filedialog
    path = filedialog.askopenfilename(title="选择一个本地视频文件", filetypes=[("视频文件", "*.mp4 *.avi *.wmv *.mkv *.mov")])
    if path:
        self.cinema_play_file(path)


def cinema_play_file(self, path):
    """在独立窗口里用 MCI 内嵌播放本地视频，失败则自动回退系统默认播放器。"""
    top = self.open_dialog("本地视频播放器", 1020, 650)
    frame = tk.Frame(top, bg="#000000")
    frame.place(x=20, y=20, width=980, height=551)
    top.update_idletasks()

    status = self.dlg_label(top, f"正在播放：{Path(path).name}", 20, 586, 12, "#B8D4FF", wrap=680)
    st_hwnd = frame.winfo_id()
    alias = "cgplayer"
    mci_command(f"close {alias}")
    code, txt = mci_command(f'open "{path}" alias {alias}')
    ok_embed = False
    if code == 0:
        mci_command(f"window {alias} handle {st_hwnd}")
        mci_command(f"put {alias} destination at 0 0 980 551")
        mci_command(f"window {alias} style 0x40000000")
        play_code, _ = mci_command(f"play {alias}")
        ok_embed = play_code == 0

    def stop_and_close():
        mci_command(f"stop {alias}")
        mci_command(f"close {alias}")
        self.close_dialog(top)

    top.protocol("WM_DELETE_WINDOW", stop_and_close)
    self.dlg_button(top, "暂停 / 继续", 560, 584, 130, 38, lambda: mci_command(f"pause {alias}"), "#2B528F")
    self.dlg_button(top, "停止播放", 700, 584, 110, 38, lambda: mci_command(f"stop {alias}"), "#5E2B35")
    self.dlg_button(top, "用系统播放器打开", 820, 584, 176, 38, lambda: os.startfile(path), "#234C42")

    if not ok_embed:
        status.config(text="内嵌窗口播放不受当前解码器支持，已为你调用系统默认视频播放器打开此文件。", fg="#FFD48A")
        try:
            os.startfile(path)
        except Exception as exc:
            status.config(text=f"无法打开视频：{exc}")


def cinema_play_kenburns(self):
    """9 秒原画镜头推拉 + 立绘与魔法粒子演出（实时渲染，明确非 AI 视频）。"""
    self.screen = "cinema_play"
    self.clear_screen()
    self.cin_start = time.monotonic()
    self.cin_last_frame = 0.0
    self.cin_photo = None

    self.cin_bg_item = self.canvas.create_image(0, 0, image=self.img("map1_bg"), anchor="nw", tags=("bg",))
    round_rect(self.canvas, 240, 48, 1040, 166, 16, fill="#0D1629", outline="#C9A45C", width=2, tags=("ui",))
    self.cin_hero_item = self.canvas.create_image(360, 790, image=self.img("hero1_show"), anchor="s", tags=("ui",))
    self.cin_boss_item = self.canvas.create_image(980, 790, image=self.img("boss2_show"), anchor="s", tags=("ui",))
    self.cin_title = self.canvas.create_text(640, 88, text="元素神域 · 试炼序章", fill="#FFE39A", font=(FONT, 28, "bold"), tags=("cin_ui", "ui"))
    self.cin_sub = self.canvas.create_text(640, 138, text="立绘动态画卷演出（实时画面渲染，非 AI 视频）", fill="#DCE7FF", font=(FONT, 12), tags=("cin_ui", "ui"))
    self.button(1110, 734, 150, 44, "跳过演出", self.show_cinema, size=12)
    self.cin_srcs = [Image.open(BASE_DIR / self.manifest[f"map{k}_bg"]).convert("RGB") for k in (1, 2, 6)] if Image else []


def tick_cinema(self, dt, t):
    el = time.monotonic() - self.cin_start
    if el > 9.0:
        self.show_cinema()
        return
    c = self.canvas
    # 每 50ms 更新一帧背景推拉与立绘动作（约 20FPS）
    if el - self.cin_last_frame < 0.05:
        # 粒子照常发射
        if el < 8.6 and random.random() < 0.4:
            self.burst_particles(random.randint(200, 1080), 740, random.choice(["#FFD66E", "#8FD8FF", "#C26BFF"]), 3, 120)
        return
    self.cin_last_frame = el

    # 分三幕：1-翡翠启程，2-赤谷激战，3-圣辉神王觉醒
    if el < 3.0:
        scene, local_t, hero_k, boss_k = 0, el / 3.0, "hero1_show", None
        title, sub = "第一幕 · 翡翠幽林启程", "银甲少年执剑踏入迷雾森林，试炼传说由此展开"
    elif el < 6.0:
        scene, local_t, hero_k, boss_k = 1, (el - 3.0) / 3.0, "hero2_show", "boss2_show"
        title, sub = "第二幕 · 熔岩赤谷激战", "五色元素觉醒，迎战炼狱魔神"
    else:
        scene, local_t, hero_k, boss_k = 2, (el - 6.0) / 3.0, "hero3_show", "boss7_show"
        title, sub = "终幕 · 圣魔神王觉醒", "圣光与深渊双翼齐展，斩断混沌终焉"

    c.itemconfig(self.cin_title, text=title)
    c.itemconfig(self.cin_sub, text=sub + "  （立绘动态画卷演出）")

    if Image and self.cin_srcs:
        src = self.cin_srcs[scene]
        # 缓慢推进缩放：从 1.0 放大到 1.10
        zoom = 1.0 + 0.10 * local_t
        cw, ch = int(src.width / zoom), int(src.height / zoom)
        left = (src.width - cw) // 2 + int(math.sin(local_t * math.pi) * 20)
        top = (src.height - ch) // 2
        frame = src.crop((left, top, left + cw, top + ch)).resize((WIDTH, HEIGHT), Image.BILINEAR)
        # 底部压暗便于显示文字
        self.cin_photo = ImageTk.PhotoImage(frame)
        c.itemconfig(self.cin_bg_item, image=self.cin_photo)

    if hero_k:
        hx = 330 + int(30 * math.sin(local_t * math.pi))
        hy = 740 - int(30 * math.sin(local_t * math.pi))
        h_im = self.img(hero_k)
        c.itemconfig(self.cin_hero_item, image=h_im)
        c.coords(self.cin_hero_item, hx, hy)

    if boss_k:
        b_im = self.img(boss_k)
        c.itemconfig(self.cin_boss_item, image=b_im, state="normal")
        bx = 1000 - int(35 * math.sin(local_t * math.pi))
        c.coords(self.cin_boss_item, bx, 735)
        if random.random() < 0.25:
            self.burst_particles(bx + random.randint(-80, 80), 420, "#FF6B3D" if scene == 1 else "#C26BFF", 4, 150)
    else:
        c.itemconfig(self.cin_boss_item, state="hidden")



# 绑定放映室相关方法到主类
LegendGame.show_cinema = cinema_show
LegendGame.cinema_pick_video = cinema_pick_video
LegendGame.cinema_play_file = cinema_play_file
LegendGame.cinema_play_kenburns = cinema_play_kenburns
LegendGame.tick_cinema = tick_cinema



# ======================================================================
# 程序入口
# ======================================================================
def main():
    root = tk.Tk()
    # 让窗口尺寸为精确的 1280x800 并居中显示
    try:
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(0, (sw - WIDTH) // 2)
        y = max(0, (sh - HEIGHT) // 2)
        root.geometry(f"{WIDTH}x{HEIGHT}+{x}+{y}")
    except Exception:
        pass
    import v3_patch
    v3_patch.install(LegendGame, sys.modules[__name__])
    app = LegendGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()

def reg_shard_name(school_key):
    for reg in data.REGIONS:
        if reg["shard_school"] == school_key:
            return reg["shard_name"]
    return "对应残卷"
