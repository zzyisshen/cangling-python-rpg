# -*- coding: utf-8 -*-
"""
V3 总装配器：把十系神格 / 四槽装备 / 15 地图 / 43 怪物 / 动态战斗与美术 UI 补丁安装到 LegendGame 上。
入口文件 game_gui.py 只需在 main() 中调用 v3_patch.install(LegendGame, sys.modules[__name__]) 即可。
"""
import json
import time
import tkinter as tk
import tkinter.font as tkfont

import v3_content as C
from v3_render import UIRenderer
import v3_ui_core
import v3_screens
import v3_battle


def _merge_bank(g, app):
    """合并三路题库（基础+扩展+V4新增）并按题干去重，补齐三段式解析。"""
    try:
        import v4_bank
        return v4_bank.load_bank(g, app)
    except Exception as exc:
        print("[V4 题库加载异常，回退合并]", exc)
        extra_path = g.BASE_DIR / "question_bank_extra.json"
        if extra_path.exists():
            extra = json.loads(extra_path.read_text(encoding="utf-8"))
            seen_ids = {q.get("id") for q in app.bank}
            app.bank = list(app.bank) + [q for q in extra if q.get("id") not in seen_ids]
            app.deck = g.core.QuestionDeck(app.bank)
        return len(app.bank)

def _clean_st_v3(st):
    st = C.ensure_v3_state(st)
    # 装备槽键兼容迁移：旧版若只有 equipped_weapon，已兼容；帽子/衣服/裤子初始化在 ensure_v3_state
    st["weapons"] = [w for w in st.get("weapons", ["iron_sword"]) if w in C.WEAPON_MAP]
    if "iron_sword" not in st["weapons"]:
        st["weapons"].insert(0, "iron_sword")
    if st.get("equipped_weapon") not in C.WEAPON_MAP:
        st["equipped_weapon"] = "iron_sword"
    st["owned_armor"] = [a for a in st.get("owned_armor", []) if a in C.ARMOR_MAP]
    for sl in ("hat", "armor", "pants"):
        if st["equip"].get(sl) not in C.ARMOR_MAP:
            st["equip"][sl] = None
    st["skins"] = [k for k in st.get("skins", ["default"]) if k in C.SKINS_V3]
    if "default" not in st["skins"]:
        st["skins"].insert(0, "default")
    if st.get("active_skin") not in C.SKINS_V3:
        st["active_skin"] = "default"
    # 技能槽中若存在已删除技能 key 清空
    for sl in ("slot_a", "slot_b", "slot_c", "slot_d"):
        sid = st.get(sl)
        if sid and (sid not in st["skills"] or st["skills"].get(sid, 0) <= 0):
            # 保留已拥有技能引用，仅清掉不在技能池里的非法 id
            try:
                sc, si = sid.rsplit("_", 1)
                if sc not in C.SCHOOLS_V3 or int(si) >= len(C.SCHOOLS_V3[sc]["skills"]):
                    st[sl] = None
            except Exception:
                st[sl] = None
    return st


def install(LegendGame, g):
    if getattr(LegendGame, "_v3_installed", False):
        return False
    LegendGame._v3_installed = True

    # 1. 替换模块级全局数值函数（旧版 gain_exp / load_state 等动态按模块名查找它们）
    orig_default_state = g.default_state
    def default_state_g():
        return C.default_state_v3(orig_default_state())
    g.default_state = default_state_g
    g.player_stats = C.player_stats_v3
    g.exp_needed = C.exp_needed_v3
    g.element_multiplier = lambda a, b: C.element_mult(a, b) if (a and b) else 1.0
    g.FONT = "Noto Sans SC"

    # 2. 扩展 rpg_data 学派字典到十系（供自由刷题、试炼答对后自动积累十系修为）
    d = g.data
    legacy_colors = {"spirit": ("#6BF5C4", "#E2FFF3", "#2A7A62"), "poison": ("#9BE62E", "#E5FFB0", "#4E7A12"),
                     "beast": ("#FF9D42", "#FFE4BE", "#8F4A16")}
    for sk in C.SCHOOL_ORDER_V3:
        cs = C.SCHOOLS_V3[sk]
        if sk not in d.SCHOOLS:
            col = cs["color"]
            lt = legacy_colors.get(sk, (col, "#FFFFFF", "#333333"))[1]
            dk = legacy_colors.get(sk, (col, col, "#333333"))[2]
            d.SCHOOLS[sk] = {
                "name": cs["short"], "title": cs["name"], "color": col, "light": lt, "dark": dk,
                "weapon": "wood" if sk == "spirit" else "fire",
                "categories": list(cs["categories"]),
                "gain_text": f"做【{'/'.join(cs['categories'][:2])}】积累{cs['name']}修为",
                "lore": cs["lore"], "passives": [],
            }
        else:
            # 旧七系也补上辅修分类，让十系修为增长更顺畅（不同主分类给得多，辅分类也积累）
            merged_cats = list(dict.fromkeys(list(d.SCHOOLS[sk]["categories"]) + cs["categories"][:1]))
            d.SCHOOLS[sk]["categories"] = merged_cats
    d.SCHOOLS["wood"]["name"] = "草"  # 用户指定：草系（内部 key 仍为 wood），进化藤蔓系

    # 3. 安装核心 UI 方法与主循环
    v3_ui_core._bind_helpers(g, LegendGame)
    # 双签名 panel 同时兼容旧界面四角坐标
    v3_screens.bind_screens(LegendGame)
    v3_battle.bind_battle(LegendGame)

    # 兼容战斗里键盘 A/B/C/D 或 1/2/3/4 选答案（数字键切技能意图也支持）
    orig_on_key = LegendGame.on_key if hasattr(LegendGame, "on_key") else None
    def on_key_v3(self, event):
        if self.screen == "battle" and self.battle and not self.battle["over"] and not self.battle["locked"]:
            ch = (event.char or "").lower()
            keysym = (event.keysym or "").lower()
            mapping = {"a": 0, "b": 1, "c": 2, "d": 3, "1": 0, "2": 1, "3": 2, "4": 3}
            if ch in mapping or keysym in mapping:
                self.answer_battle(mapping.get(ch, mapping.get(keysym)))
                return
        if orig_on_key:
            orig_on_key(self, event)
    LegendGame.on_key = on_key_v3

    # 包裹 load_state 保证读档即升级到 V3 数据结构
    orig_load_state = LegendGame.load_state
    def load_state_v3(self):
        st = orig_load_state(self)
        return _clean_st_v3(st)
    LegendGame.load_state = load_state_v3

    # 包裹 gain_exp：升级立即执行自动加点，提升人物全属性并刷新 stats
    orig_gain_exp = LegendGame.gain_exp
    def gain_exp_v3(self, amount, quiet=False):
        before_lv = self.st["level"]
        leveled = orig_gain_exp(self, amount, quiet=quiet)
        if leveled:
            # 每次升级除 stat_points 外自动叠加基础成长（HP/攻/防本身已随等级公式增长，额外回复生命）
            # 自动加点按 auto_alloc 模式分配 stat_points
            self.apply_auto_alloc()
            self.stats = C.player_stats_v3(self.st)
            if not quiet and self.screen != "battle":
                self.show_toast(f"恭喜升级！当前等级 Lv.{self.st['level']}！\n生命、攻击、防御与全技能威力已随等级自动提升！", 520, 210)
        return leveled
    LegendGame.gain_exp = gain_exp_v3

    # 兼容新版装备工坊 screen=="weapons" 与属性面板在旧路由刷新中正确分发
    def refresh_current_screen_v3(self):
        cur = self.screen
        if cur == "home":
            self.show_home()
        elif cur == "map":
            self.show_map()
        elif cur == "skills":
            self.show_skills(getattr(self, "skill_school", "fire"))
        elif cur == "weapons":
            self.show_equip(getattr(self, "equip_tab", "weapon"), getattr(self, "weapon_selected", None), getattr(self, "equip_page", 0))
        elif cur == "stats_panel":
            self.show_stats_panel()
        elif cur == "pets":
            self.show_pets_mounts(self.pet_tab)
        elif cur == "practice":
            self.show_practice_menu()
        elif cur == "help":
            self.show_help_v3()
    LegendGame.refresh_current_screen = refresh_current_screen_v3

    # 把 show_weapons 路由到新版四槽装备工坊（宠物圣殿等其他旧界面内部若返回武器页也走新版）
    def show_weapons_alias(self, selected=None):
        self.show_equip("weapon", selected if selected in C.WEAPON_MAP else None, 0)
    LegendGame.show_weapons = show_weapons_alias

    # 包裹 __init__：预置渲染器与动态缓存，完成后再合并 2.15 万题库与绑定鼠标互动
    orig_init = LegendGame.__init__
    def init_v3(self, root):
        self.ui = UIRenderer()
        self._pil_cache = {}
        self._sprite_cache = {}
        self._frame_photos = []
        self._hover_refs = {}
        self._ui_hold_photos = []
        self._act_item_ids = []
        self._q_item_ids = []
        self.particles_v3 = []
        self.timeline = []
        self.vfx_anims = []
        self.dmg_floats = []
        self.afterimages = []
        self.proj_v3 = []
        self.mouse_pos = (640, 400)
        self.boop_until = 0.0
        self.boop_text = ""
        self.shake_until = 0.0
        self.shake_mag = 0
        self.selected_region = 8
        orig_init(self, root)
        # 取消 orig_init 内部注册的初始定时器，确保全局只有一条 33ms tick 循环
        try:
            for tid in self.root.tk.call("after", "info"):
                self.root.after_cancel(tid)
        except Exception:
            pass
        self.root.after(33, self.tick)
        self.st = _clean_st_v3(self.st)
        self.stats = C.player_stats_v3(self.st)
        _merge_bank(g, self)
        self.root.title("Python 试炼录 · 十系神格觉醒 — 全国计算机二级备考 RPG")
        try:
            tkfont.nametofont("TkDefaultFont").configure(family="Noto Sans SC", size=10)
            tkfont.nametofont("TkMenuFont").configure(family="Noto Sans SC", size=10)
        except Exception:
            pass
        self.canvas.bind("<Motion>", self.on_mouse_motion_v3, add="+")
        self.canvas.bind("<Button-1>", self.on_canvas_click_v3, add="+")
        self.show_home()

    LegendGame.__init__ = init_v3

    # 包裹 clear_screen：同步清理挂在实例上的烘焙图片引用池，防内存无限增长与悬空图片
    orig_clear = LegendGame.clear_screen
    def clear_screen_v3(self):
        orig_clear(self)
        self._ui_hold_photos = []
        self._act_item_ids = []
        self._q_item_ids = []
    LegendGame.clear_screen = clear_screen_v3

    # 挂载 V4 内容扩容与全新界面（在 LegendGame.__init__ 已替换之后）
    import v4_content
    import v4_ext
    v4_content.apply(g)
    v4_ext.install(LegendGame, g)
    return True
