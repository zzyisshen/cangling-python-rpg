# -*- coding: utf-8 -*-
"""
V4 界面与交互扩展层（原神风衬线标题 + 细金线石板蓝 UI，stroke=0）。
由 v3_patch.install 在末尾调用 install(LegendGame, g)。

包含：
- 开场署名页（显著「作者：张致远」）、扩展神殿总览
- 48 区域世界地图大厅、17 领主专属竞技场 + 140+ 怪物图鉴（可单挑任意怪）
- 十系 400 技能奥义树、80 天赋神座、90 武器/60 防具/17 时装兵装库与神铸觉醒
- 15 灵宠×4 阶进化殿（战斗扑击 _atk 帧 + 专属灵技）、16 坐骑灵苑
- 主角 9 形态神姿与自由/自动属性加点、41 秘宝背包商城
"""
import math
import random
import time

import rpg_data as D
import v3_content as C
import v3_battle
import v4_content as V4

# 原神风色板：米白、暖金、石板蓝
GOLD = "#E8C77B"
GOLD_D = "#C9A45C"
IVORY = "#F5EFE4"
TEXT = "#ECE5D8"
MUTED = "#B4BED2"
GREEN = "#8CE8B2"
RED = "#FF95A8"
BLUE = "#8AD0FF"
PURPLE = "#D9AEFF"
CARD_FILL = "#162238"

SCHOOL_CN = {
    "metal": "金系", "wood": "草系", "water": "水系", "fire": "火系", "earth": "土系",
    "light": "光明系", "dark": "恶魔系", "spirit": "精灵系", "poison": "毒系", "beast": "动物系",
}
SCHOOL_EVO_CN = {
    "metal": "钻石系", "wood": "藤蔓系", "water": "海洋系", "fire": "岩浆系", "earth": "山岳系",
    "light": "太阳神阿波罗", "dark": "路西法神格", "spirit": "星灵神域", "poison": "万毒蛊神", "beast": "百兽神皇",
}
SCHOOLS = list(C.SCHOOL_ORDER_V3)


# ======================================================================
# 通用轻量 UI 工具（全部 tag=("ui",)，不会被 tick 清除）
# ======================================================================
def _tw_units(s):
    """估算文本宽度单位（中文算 1，英文数字算 0.56）。"""
    u = 0.0
    for ch in str(s):
        u += 1.0 if ord(ch) > 127 else 0.56
    return u


def _wrap_lines(s, max_units):
    import re as _re
    out = []
    for para in str(s).split("\n"):
        tokens = _re.findall(r"[A-Za-z0-9_.\-]+|[^A-Za-z0-9_.\-]", para)
        cur = ""
        cu = 0.0
        for tk in tokens:
            w = sum(1.0 if ord(ch) > 127 else 0.56 for ch in tk)
            if cu + w > max_units and cur:
                out.append(cur.rstrip())
                cur, cu = ("" if tk == " " else tk), (0.0 if tk == " " else w)
            else:
                cur += tk
                cu += w
        if cur or not para:
            out.append(cur)
    return out


def _card_bg(app, x, y, w, h, selected, accent, tag):
    """手绘原神羊皮纸选中态/深海石板卡片背景（带独立 tag，方便整块点击）。"""
    c = app.canvas
    if selected:
        c.create_rectangle(x, y, x + w, y + h, fill="#C9A45C", outline="", tags=("ui", tag))
        c.create_rectangle(x + 2, y + 2, x + w - 2, y + h - 2, fill="#EAE0C8", outline="", tags=("ui", tag))
        c.create_rectangle(x + 6, y + 6, x + w - 6, y + h - 6, fill="", outline="#B79858", width=1, tags=("ui", tag))
    else:
        c.create_rectangle(x, y, x + w, y + h, fill="#516383", outline="", tags=("ui", tag))
        c.create_rectangle(x + 1, y + 1, x + w - 1, y + h - 1, fill="#1D2B44", outline="", tags=("ui", tag))


def _bind_card(app, tag, cmd):
    if cmd:
        app.canvas.tag_bind(tag, "<Button-1>", lambda e: cmd())
    app.canvas.tag_bind(tag, "<Enter>", lambda e: app.canvas.configure(cursor="hand2"))
    app.canvas.tag_bind(tag, "<Leave>", lambda e: app.canvas.configure(cursor=""))


def _select_card(app, x, y, w, h, icon_key, title, lines, selected, accent, cmd, icon_px=104):
    """左侧大图标 + 右侧多行属性的装备/防具卡片。"""
    tag = f"sc_{x}_{y}"
    _card_bg(app, x, y, w, h, selected, accent, tag)
    c = app.canvas
    mc_x, mc_y = x + 14 + icon_px // 2, y + h // 2
    c.create_oval(mc_x - icon_px // 2, mc_y - icon_px // 2, mc_x + icon_px // 2, mc_y + icon_px // 2,
                  fill="#0E1728", outline=accent if selected else "#516383", width=1, tags=("ui", tag))
    if icon_key and icon_key in app.manifest:
        im = app.thumb_tk(icon_key, icon_px - 8, icon_px - 8)
        c.create_image(mc_x, mc_y, image=im, anchor="center", tags=("ui", tag))
    tx = x + 26 + icon_px
    tcol = "#3B2A18" if selected else "#F6E7BD"
    scol = "#5A4932" if selected else "#B8C8E8"
    app.ptext(tx, y + 24, title[:12], size=14, style="serif", color=tcol, tags=("ui", tag))
    yy = y + 58
    for ln in lines[:4]:
        app.ptext(tx, yy, str(ln)[:22], size=10, style="sans", color=scol, tags=("ui", tag))
        yy += 21
    _bind_card(app, tag, cmd)


def _dex_card(app, x, y, w, h, icon_key, title, lines, selected, accent, cmd):
    """宝可梦图鉴风大立绘卡片：上方大原画 + 贴地阴影，下方中文名与状态。"""
    tag = f"dc_{x}_{y}"
    _card_bg(app, x, y, w, h, selected, accent, tag)
    c = app.canvas
    cx = x + w // 2
    c.create_oval(cx - 62, y + 162, cx + 62, y + 180, fill="#0B1220" if not selected else "#C6B898",
                  outline="", tags=("ui", tag))
    if icon_key and icon_key in app.manifest:
        im = app.thumb_tk(icon_key, w - 40, 160)
        c.create_image(cx, y + 168, image=im, anchor="s", tags=("ui", tag))
    tcol = "#3B2A18" if selected else "#F6E7BD"
    scol = "#5A4932" if selected else "#B8C8E8"
    app.ptext(cx, y + 190, title[:12], size=14, style="serif", color=tcol, anchor="n", tags=("ui", tag))
    yy = y + 220
    for ln in lines[:2]:
        app.ptext(cx, yy, str(ln)[:24], size=10, style="sans", color=scol, anchor="n", tags=("ui", tag))
        yy += 22
    _bind_card(app, tag, cmd)


def _strip(app, x, y, w, text, color=GOLD, size=11, h=28):
    """深色石板细金边信息托底条，确保在浅色云海/水晶地图上同样清晰可读。"""
    app.canvas.create_rectangle(x, y, x + w, y + h, fill="#182338", outline="#4E5E7E", width=1, tags=("ui",))
    _txt(app, x + 12, y + (h - size - 2) // 2, text, size=size, color=color)


def _txt(app, x, y, s, size=13, color=TEXT, style="sans", anchor="nw"):
    return app.ptext(x, y, s, size=size, color=color, style=style, anchor=anchor, stroke=0, tags=("ui",))


def _para(app, x, y, s, max_units=34, size=12, color=MUTED, lh=None, max_lines=4):
    lh = lh or (size + 6)
    lines = _wrap_lines(s, max_units)[:max_lines]
    for i, ln in enumerate(lines):
        _txt(app, x, y + i * lh, ln, size=size, color=color)
    return y + len(lines) * lh


def _bg(app, base_key, fallback="map1"):
    if f"{base_key}_bg" in app.manifest:
        app.set_bg(base_key)
    elif f"{fallback}_bg" in app.manifest:
        app.set_bg(fallback)


def _thumb(app, key, w, h, cx, cy, anchor="center"):
    if not key:
        return None
    if key not in app.manifest:
        return None
    ph = app.thumb_tk(key, w, h)
    if ph is None:
        return None
    return app.canvas.create_image(cx, cy, image=ph, anchor=anchor, tags=("ui",))


def _pager(app, page, total_items, per_page, cb, y=738, x_center=430):
    pages = max(1, (total_items + per_page - 1) // per_page)
    page = max(0, min(pages - 1, page))
    app.pbtn(x_center - 180, y, 110, 34, "← 上一页", lambda: cb(max(0, page - 1)),
             size=12, disabled=(page <= 0))
    _txt(app, x_center, y + 17, f"第 {page + 1} / {pages} 页", size=12, color=GOLD, style="serif", anchor="center")
    app.pbtn(x_center + 70, y, 110, 34, "下一页 →", lambda: cb(min(pages - 1, page + 1)),
             size=12, disabled=(page >= pages - 1))
    return page


def _school_tabs(app, sk, cb, y=66):
    for i, s in enumerate(SCHOOLS):
        x = 22 + i * 123
        sinfo = C.SCHOOLS_V3[s]
        tag = "◆" if app.st.get("school_evo", {}).get(s) else ""
        lbl = f"{tag}{SCHOOL_CN.get(s, s)}"
        app.pbtn(x, y, 116, 34, lbl, lambda s=s: cb(s), size=12,
                 accent=sinfo["color"], selected=(s == sk),
                 sub=None)


def _pet_art_key(app, key, stage, atk=False):
    stg = max(1, min(4, stage))
    cands = []
    if atk:
        cands.append(f"pet_{key}_{stg}_atk")
    cands += [f"pet_{key}_{stg}_show", f"pet_{key}_{stg}"]
    if atk:
        cands += [f"pet_{key}_1_atk"]
    cands += [f"pet_{key}_1_show", f"pet_{key}_1"]
    for c in cands:
        if c in app.manifest:
            return c
    return None


def _mount_art_key(app, m):
    cands = [m.get("art_key"), f"{m['key']}_show", m["key"], f"{m['key']}_card"]
    for c in cands:
        if c and c in app.manifest:
            return c
    return None


def _region_unlock(app, rid):
    rg = C.REGION_V3_MAP[rid]
    # 起点区域（MAP_ORDER 第一个或 id==8）直接解锁
    if rid == C.MAP_ORDER[0] or rid == 8 and rid not in C.REGION_V3_MAP:
        return True, [("初始区域，随时可出发", True)]
    try:
        ok, checks = C.region_unlock_v3(app.st, rg)
        return bool(ok), list(checks)
    except Exception:
        ok = app.st.get("level", 1) >= rg.get("rec_lv", 1)
        return ok, [(f"等级 ≥ {rg.get('rec_lv', 1)}", ok)]


def _boss_for_arena(rid):
    rg = C.REGION_V3_MAP[rid]
    bkey = rg.get("arena_mon") or rg.get("boss")
    return bkey, C.MONSTER_MAP.get(bkey, {})


# ======================================================================
# 主安装函数
# ======================================================================
def install(LegendGame, g):
    if getattr(LegendGame, "_v4_ext_installed", False):
        return
    LegendGame._v4_ext_installed = True

    # 用 PIL 解码重写 img()：原生 tk.PhotoImage(file=webp) 不支持 webp，统一转为 PNG data 注入 Tk
    import io as _io
    import tkinter as _tk

    def img_pil_v4(self, key):
        if key not in self.images:
            if key in self.manifest:
                pil_im = self.pil_src(key)
                if pil_im is not None:
                    buf = _io.BytesIO()
                    pil_im.save(buf, format="PNG")
                    self.images[key] = _tk.PhotoImage(master=self.root, data=buf.getvalue())
                else:
                    self.images[key] = _tk.PhotoImage(master=self.root, file=str(g.BASE_DIR / self.manifest[key]))
            else:
                self.images[key] = _tk.PhotoImage(master=self.root, file=str(g.BASE_DIR / key))
            if len(self.images) > 48:
                for old_k in list(self.images.keys())[:12]:
                    self.images.pop(old_k, None)
        return self.images[key]

    LegendGame.img = img_pil_v4

    # ==================================================================
    # 一、战斗钩子增强（宠物扑杀、专属舞台回跳、胜利掉宝、强化静态检查）
    # ==================================================================
    def _v4_pet_heal(self, amount):
        b = getattr(self, "battle", None)
        if not b or b.get("over"):
            return
        b["hp"] = min(b["max_hp"], b["hp"] + amount)
        if "vfx_heal_fx" in self.manifest:
            self.spawn_vfx("vfx_heal_fx", 315, 330, scale0=0.3, scale1=0.7, dur=0.7)
        self.float_dmg(f"灵宠回春 +{amount}", 315, 265, "#8CE8B2", size=20)

    LegendGame._v4_pet_heal = _v4_pet_heal

    def exec_pet_assist_v4(self):
        b = getattr(self, "battle", None)
        ap = self.st.get("active_pet")
        if not b or b.get("over") or not ap or not self.st.get("pets", {}).get(ap, {}).get("owned"):
            return self.battle_strike_damage()
        if b.get("mp", 0) < 15:
            self.show_toast("灵力不足 15，宠物暂时无法助战！")
            return
        pinfo = D.PETS.get(ap)
        if not pinfo:
            return
        ps = self.st["pets"][ap]
        stg = max(1, min(4, ps.get("stage", 1)))
        b["mp"] -= 15
        b["pet_cd"] = 2
        b["pet_lunge_until"] = time.monotonic() + 1.05

        sk_v3 = pinfo.get("school_v3", "fire")
        if sk_v3 not in C.SCHOOLS_V3:
            sk_v3 = "fire"
        sinfo = C.SCHOOLS_V3[sk_v3]
        mx = getattr(v3_battle, "MON_X0", 960)

        # 起手灵光环 + 落点爆发 + 专属 vfx4 AI 特效贴图两段连击
        self.schedule(0.08, lambda: self.spawn_vfx(sinfo["vfx"], 305, 360, scale0=0.3, scale1=0.7, dur=0.45))
        k_a = f"vfx4_{sk_v3}_{(stg * 3) % 16 + 1}"
        k_b = f"vfx4_{sk_v3}_{(stg * 5 + 2) % 16 + 1}"
        if k_a in self.manifest:
            self.schedule(0.36, lambda: self.spawn_vfx(k_a, mx - 24, 335, scale0=0.45, scale1=1.35, dur=0.7))
        else:
            self.schedule(0.36, lambda: self.spawn_vfx(sinfo["vfx"], mx - 24, 335, scale0=0.45, scale1=1.25, dur=0.65))
        if k_b in self.manifest and stg >= 2:
            self.schedule(0.62, lambda: self.spawn_vfx(k_b, mx + 10, 310, scale0=0.4, scale1=1.2, dur=0.6))

        mult = 1.55 + stg * 0.58 + ps.get("lv", 1) * 0.06
        nm = pinfo.get("stage_names", [pinfo["name"]])[stg - 1]
        self.schedule(0.40, lambda: self.deal_final_damage(
            int(self.stats["atk"] * mult), school=sk_v3, name=f"{nm}·灵兽扑杀"))
        if stg >= 3:
            heal = int(b["max_hp"] * (0.05 + stg * 0.015))
            self.schedule(0.55, lambda: self._v4_pet_heal(heal))
        self.push_battle_log(f"出战灵宠【{nm}】飞身扑击，释放专属灵技（阶段 {stg}/4）！", "#FF9BC4")
        try:
            self._draw_action_buttons()
        except Exception:
            pass

    LegendGame.exec_pet_assist = exec_pet_assist_v4

    # 宠物按钮名称显示当前阶形态名
    def c_school_pet_name(k):
        p = D.PETS.get(k)
        return p["name"] if p else "契约灵宠"

    v3_battle.C_SCHOOL_PET_NAME = c_school_pet_name
    if hasattr(g, "C_SCHOOL_PET_NAME"):
        g.C_SCHOOL_PET_NAME = c_school_pet_name

    # 在 draw_battle_dynamic 后叠加一段长距离飞身扑咬动画帧（增强临场感）
    orig_draw_bd = LegendGame.draw_battle_dynamic

    def draw_battle_dynamic_v4(self, t, dt):
        orig_draw_bd(self, t, dt)
        b = getattr(self, "battle", None)
        if not b or self.screen != "battle":
            return
        now = time.monotonic()
        pu = b.get("pet_lunge_until", 0)
        if pu > now:
            ap = self.st.get("active_pet")
            stg = max(1, min(4, self.st["pets"].get(ap, {}).get("stage", 1)))
            key = _pet_art_key(self, ap, stg, atk=True)
            if key:
                # pu 设置 1.05s 窗口：前 0.35 扑出、0.35~0.7 撕咬、0.7~1.05 归位
                rem = pu - now
                el = 1.05 - rem
                if el < 0.35:
                    p = el / 0.35
                elif el < 0.7:
                    p = 1.0
                else:
                    p = max(0.0, 1.0 - (el - 0.7) / 0.35)
                lx = 296 + 470 * p
                ly = 446 - math.sin(p * math.pi) * 130
                if p > 0.05:
                    # 残影
                    ph_g = self.sprite_tk(key, scale=0.92, angle=-18 * p, alpha=0.22, max_px=165)
                    self.canvas.create_image(lx - 34, ly - 8, image=ph_g, anchor="s", tags=("dyn",))
                ph = self.sprite_tk(key, scale=1.0 + 0.12 * math.sin(p * math.pi),
                                    angle=(-14 if el < 0.7 else 8) * (p if el < 0.7 else 1 - p),
                                    alpha=1.0, max_px=168)
                self.canvas.create_image(lx, ly, image=ph, anchor="s", tags=("dyn",))

    LegendGame.draw_battle_dynamic = draw_battle_dynamic_v4

    # 装备工坊左侧舞台立绘修复（皮肤统一加 _battle 后缀 + 贴地无上下浮动）
    def draw_workshop_stage_dynamic_v4(self, t):
        c = self.canvas
        cx, feet_y = 198, 520
        if "vfx_magic_circle_ring" in self.manifest:
            ph = self.sprite_tk("vfx_magic_circle_ring", scale=0.56, angle=t * 12, alpha=0.6)
            c.create_image(cx, feet_y - 10, image=ph, anchor="center", tags=("dyn",))
        skin_key = C.hero_base_asset_key(self.st)
        pose_key = f"{skin_key}_battle"
        if pose_key not in self.manifest:
            pose_key = f"{skin_key}" if skin_key in self.manifest else "hero1_battle"
        ph = self.sprite_tk(pose_key, scale=0.86, angle=math.sin(t * 1.2) * 0.7)
        c.create_image(cx, feet_y, image=ph, anchor="s", tags=("dyn",))
        wpn = self.stats.get("wpn") or C.WEAPON_MAP.get(self.st.get("equipped_weapon"), {})
        wk = C.weapon_icon(wpn, "lg")
        if wk not in self.manifest:
            wk = C.weapon_icon(wpn, "icon")
        if wk in self.manifest:
            w_ph = self.sprite_tk(wk, scale=0.72, angle=math.sin(t * 1.6) * 5)
            c.create_image(cx + 108, feet_y - 150, image=w_ph, anchor="center", tags=("dyn",))

    LegendGame.draw_workshop_stage_dynamic = draw_workshop_stage_dynamic_v4

    # 静态装备检查：在原版基础上支持区域通关 clear 条件
    orig_item_checks = LegendGame._item_static_checks

    def _item_static_checks_v4(self, tab, it, u):
        res = orig_item_checks(self, tab, it, u)
        checks = list(res[0]) if isinstance(res, tuple) else list(res)
        tail = res[1] if isinstance(res, tuple) and len(res) > 1 else None
        clear_s = u.get("clear")
        if clear_s:
            cr, cs = str(clear_s).split("-")
            rname = V4.region_name_v4(int(cr))
            ok = f"{int(cr)}-{int(cs)}" in self.st.get("cleared", [])
            checks.append((f"通关【{rname}】第 {cs} 关", ok))
        return checks, tail

    LegendGame._item_static_checks = _item_static_checks_v4

    # 锻造入口强制静态自检（原版 start_item_forge 只在按钮层检查，这里兜底）
    orig_start_forge = LegendGame.start_item_forge

    def start_item_forge_v4(self, tab, oid):
        try:
            it = self._find_equip_obj(tab, oid)
        except Exception:
            it = None
        if not it:
            self.show_toast("未找到对应装备数据。")
            return
        u = it.get("unlock", {})
        checks, _ = self._item_static_checks(tab, it, u)
        unmet = [m for m, ok in checks if not ok]
        if unmet:
            self.show_toast("暂不满足锻造条件：\n\n" + "\n".join("· " + m for m in unmet[:6]), 640, 210)
            return
        return orig_start_forge(self, tab, oid)

    LegendGame.start_item_forge = start_item_forge_v4

    # 返回地图 / 撤退分流（竞技场回到 Boss 圣殿，普通地图回 48 地图大厅）
    orig_back_map = LegendGame.back_to_map

    def back_to_map_v4(self, rid=None):
        b_rid = self.battle.get("rid") if isinstance(self.battle, dict) else rid
        use_rid = rid if isinstance(rid, int) else b_rid
        if isinstance(use_rid, int) and use_rid >= 9000:
            self.battle = None
            self.timeline = []
            self.show_boss_v4(tab="dex" if use_rid == 9200 else "arena")
            return
        fallback = use_rid if isinstance(use_rid, int) else (getattr(self, "selected_region", 1) or 1)
        return orig_back_map(self, fallback)

    LegendGame.back_to_map = back_to_map_v4

    orig_retreat = LegendGame.retreat_battle

    def retreat_battle_v4(self):
        b = getattr(self, "battle", None)
        rid = b.get("rid", 0) if isinstance(b, dict) else 0
        if rid and rid >= 9000 and (not b.get("over")):
            self.battle = None
            self.timeline = []
            self.show_boss_v4(tab="dex" if rid == 9200 else "arena")
            return
        if rid and rid >= 9000 and b and b.get("over"):
            self.show_battle_result_screen()
            return
        return orig_retreat(self)

    LegendGame.retreat_battle = retreat_battle_v4

    # 胜利结算增强：记录 Boss 击破次数与随机秘宝掉落
    orig_finish_battle = LegendGame.finish_battle

    def finish_battle_v4(self, won):
        b = getattr(self, "battle", None)
        rid = b.get("rid") if isinstance(b, dict) else None
        mon_key = b.get("mon_key") if isinstance(b, dict) else None
        if isinstance(b, dict):
            # 竞技场信息优先从区域表取
            rg = C.REGION_V3_MAP.get(rid, {})
            mon_key = rg.get("arena_mon") or (b.get("mon_base", {}) or {}).get("key") or mon_key
        orig_finish_battle(self, won)
        if won:
            try:
                V4.ensure_state_v4(self.st)
                if isinstance(rid, int) and rid >= 9000 and mon_key:
                    bc = self.st["boss_v4_clears"]
                    bc[mon_key] = bc.get(mon_key, 0) + 1
                    # 高概率掉落秘宝，更有寻宝感
                    items = V4.ITEM_41_EFFECTS
                    drop_n = 2 if rid in range(9011, 9018) or rid == 9200 else 1
                    for _ in range(drop_n):
                        it = random.choice(items)
                        bag = self.st["potion_bag"]
                        bag[it["key"]] = bag.get(it["key"], 0) + 1
                    self.show_toast(f"◆ 领主珍藏掉落：获得秘宝/宝匣共 {drop_n} 件！已放入秘宝背包。", 640, 180)
                elif rid and rid < 9000 and random.random() < 0.4:
                    it = random.choice(V4.ITEM_41_EFFECTS)
                    bag = self.st["potion_bag"]
                    bag[it["key"]] = bag.get(it["key"], 0) + 1
                self.save_state()
            except Exception as exc:
                print("[V4 finish_battle 附加奖励异常]", exc)

    LegendGame.finish_battle = finish_battle_v4

    # 存档兜底：确保任何老存档都补全 V4 字段
    orig_save_state = LegendGame.save_state

    def save_state_v4(self):
        V4.ensure_state_v4(self.st)
        return orig_save_state(self)

    LegendGame.save_state = save_state_v4

    # ==================================================================
    # 二、灵宠与坐骑旧方法兼容重写（支持 4 阶 + 48 区域名称安全查询）
    # ==================================================================
    def pet_need_checks_v4(self, key):
        pinfo = D.PETS[key]
        need = pinfo["need"]
        checks = []
        if need.get("clear_r"):
            rname = V4.region_name_v4(need["clear_r"])
            ok = f"{int(need['clear_r'])}-{int(need['clear_s'])}" in self.st.get("cleared", [])
            checks.append((f"通关{rname}第{need['clear_s']}关", ok))
        qk, qv = need.get("qi", ("fire", 50))
        qsk = qk if qk in C.SCHOOLS_V3 else "fire"
        cur_qi = self.st.get("qi", {}).get(qsk, 0)
        sname = C.SCHOOLS_V3[qsk].get("name", SCHOOL_CN.get(qsk, qsk))
        checks.append((f"{sname}修为 ≥ {qv}（现 {cur_qi}）", cur_qi >= qv))
        if "cat" in need:
            ck, cv = need["cat"]
            cur = self.st.get("cat_correct", {}).get(ck, 0)
            checks.append((f"【{ck}】答对 ≥ {cv} 题（现 {cur}）", cur >= cv))
        checks.append((f"金币 ≥ {need.get('gold', 0)}（通过后扣除）", self.st.get("gold", 0) >= need.get("gold", 0)))
        if need.get("crystal"):
            checks.append((f"神魂晶石 ≥ {need['crystal']}（通过后扣除）", self.st.get("crystals", 0) >= need["crystal"]))
        return checks

    def pet_evo_checks_v4(self, key):
        p = self.st["pets"][key]
        pinfo = D.PETS[key]
        next_stg = p["stage"] + 1
        if next_stg > 4:
            return [("已达四阶至高神形，进化圆满", True)]
        cost = pinfo["evo_cost"][next_stg - 1]
        checks = [
            (f"宠物等级 ≥ {cost['lv']}（现 Lv{p['lv']}）", p["lv"] >= cost["lv"]),
            (f"亲密度 ≥ {cost['bond']}（现 {p['bond']}）", p["bond"] >= cost["bond"]),
            (f"神魂晶石 ≥ {cost['crystal']}（现 {self.st['crystals']}）", self.st["crystals"] >= cost["crystal"]),
            (f"金币 ≥ {cost['gold']}（现 {self.st['gold']}）", self.st["gold"] >= cost["gold"]),
        ]
        cr, cs = map(int, str(cost.get("clear", "1-3")).split("-"))
        rname = V4.region_name_v4(cr)
        ok = f"{cr}-{cs}" in self.st.get("cleared", [])
        checks.append((f"通关{rname}第{cs}关", ok))
        return checks

    LegendGame.pet_need_checks = pet_need_checks_v4
    LegendGame.pet_evo_checks = pet_evo_checks_v4

    def evolve_pet_v4(self, key):
        ps = self.st["pets"][key]
        pinfo = D.PETS[key]
        if ps["stage"] >= 4 or not all(ok for _, ok in self.pet_evo_checks(key)):
            self.show_toast("暂不满足进化条件，请先达成全部试炼门槛！", 640, 220)
            return False
        cost = pinfo["evo_cost"][ps["stage"]]
        self.st["crystals"] -= cost["crystal"]
        self.st["gold"] -= cost["gold"]
        ps["stage"] += 1
        self.stats = C.player_stats_v3(self.st)
        self.sound.play("win")
        self.save_state()
        scol = C.SCHOOLS_V3.get(pinfo.get("school_v3", "fire"), C.SCHOOLS_V3["fire"])["color"]
        self.burst_particles(640, 360, scol, 90, 360)
        self.add_ring(640, 360, GOLD, 260, 0.8, points=12)
        self.show_toast(f"◆ 进化成功！蜕变至四阶神形之第 {ps['stage']} 阶【{pinfo['stage_names'][ps['stage'] - 1]}】！", 640, 220)
        return True

    LegendGame.evolve_pet = evolve_pet_v4

    # ==================================================================
    # 三、技能树与天赋系统的进阶检查扩展（idx 5..39 高难专属规则）
    # ==================================================================
    orig_skill_checks = LegendGame._skill_unlock_checks

    def _skill_unlock_checks_v4(self, school_key, idx, target_lv):
        if idx < 5:
            return orig_skill_checks(self, school_key, idx, target_lv)
        s = self.st
        sinfo = C.SCHOOLS_V3[school_key]
        u0 = C.SKILL_UNLOCKS[target_lv - 1]
        tier = idx // 10
        u = dict(u0)
        u["lv"] = u0["lv"] + 6 + tier * 10
        u["qi"] = int(u0["qi"] * (1.5 + tier * 0.45))
        u["cat_n"] = int(u0.get("cat_n", 20)) + 20 + tier * 25 + (idx % 10) * 3
        u["gold"] = int(u0["gold"] * (1.6 + tier * 0.55))
        u["trial"] = min(13, u0["trial"] + 2 + tier)
        if "trial_time" in u:
            u["trial_time"] = max(18, u0.get("trial_time", 30) - tier * 2)
        clear_rid = min(48, 10 + (idx - 5) % 39)

        checks = []
        if target_lv == 4 and not s["school_evo"].get(school_key):
            checks.append(("需先完成本学派【神格进化】", False))
        elif target_lv == 4:
            checks.append(("学派神格已觉醒", True))
        checks.append((f"人物等级 ≥ {u['lv']}（当前 {s['level']}）", s["level"] >= u["lv"]))
        checks.append((f"{sinfo.get('name', SCHOOL_CN[school_key])}修为 ≥ {u['qi']}（当前 {s['qi'].get(school_key, 0)}）",
                       s["qi"].get(school_key, 0) >= u["qi"]))
        cat0 = sinfo["categories"][0]
        cc = s.get("cat_correct", {}).get(cat0, 0)
        checks.append((f"【{cat0[:8]}】累计答对 ≥ {u['cat_n']}（当前 {cc}）", cc >= u["cat_n"]))
        cr, cs = clear_rid, 3
        rname = V4.region_name_v4(cr)
        cok = f"{cr}-{cs}" in s.get("cleared", [])
        checks.append((f"通关秘境【{rname}】第 3 关", cok))
        checks.append((f"金币 ≥ {u['gold']}（当前 {s['gold']}）", s["gold"] >= u["gold"]))
        return checks, u["gold"], u

    LegendGame._skill_unlock_checks = _skill_unlock_checks_v4

    def upgrade_talent_v4(self, sk, idx):
        s = self.st
        pl = C.SCHOOLS_V3[sk]["passives"]
        p = pl[idx]
        lv = s["passives"].get(f"{sk}_{idx}", 0)
        mx = p.get("max", 4)
        if lv >= mx:
            self.show_toast("该天赋已臻至圆满！")
            return
        cg, cq = 150 + lv * 180, 25 + lv * 30
        if s["gold"] < cg or s.get("qi", {}).get(sk, 0) < cq:
            self.show_toast(f"铭刻资源不足！需金币 {cg}（现 {s['gold']}）、{SCHOOL_CN[sk]}修为 {cq}（现 {s.get('qi', {}).get(sk, 0)}）。\n多做对应分类题目可提升学派修为！", 640, 230)
            return
        s["gold"] -= cg
        s["qi"][sk] = s.get("qi", {}).get(sk, 0) - cq
        s["passives"][f"{sk}_{idx}"] = lv + 1
        self.stats = C.player_stats_v3(s)
        self.save_state()
        self.sound.play("win")
        self.burst_particles(640, 360, C.SCHOOLS_V3[sk]["color"], 45, 220)
        self.show_talents_v4(sk)

    LegendGame.upgrade_talent_v4 = upgrade_talent_v4

    # ==================================================================
    # 四、开场署名页 + 扩展神殿总览
    # ==================================================================
    def show_splash(self):
        self.screen = "splash"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map30", "map1")
        self.canvas.create_rectangle(0, 0, 1280, 800, fill="", outline="", tags=("ui",))
        self.panel(190, 110, 900, 570, kind="card", accent=GOLD_D, alpha=232)
        c = self.canvas
        for yy in (138, 650):
            c.create_line(240, yy, 1040, yy, fill=GOLD_D, width=1, tags=("ui",))
        c.create_polygon(640, 128, 648, 138, 640, 148, 632, 138, fill=GOLD, outline="", tags=("ui",))

        _txt(self, 640, 156, "P Y T H O N   二 级 试 炼  ·  十 系 神 座 幻 想 录",
             size=15, color=GOLD, style="serif", anchor="n")
        _txt(self, 640, 196, "苍灵神域 · 试炼编年史", size=46, color="#F6E7BD", style="serif", anchor="n")
        _txt(self, 640, 274, "计算机二级 Python 备考沉浸式幻想 RPG", size=16, color=IVORY, style="sans", anchor="n")

        # 醒目的作者署名金框
        self.panel(400, 322, 480, 84, kind="card", accent=GOLD, alpha=246)
        _txt(self, 640, 334, "作  者  ：  张  致  远", size=30, color="#FFE39A", style="serif", anchor="n")
        _txt(self, 640, 422, "1000 幅 AI 美术原画  ·  400 奥义  ·  80 天赋  ·  140+ 魔物  ·  48 秘境  ·  5.6 万题库",
             size=12, color="#D8D2C6", anchor="n")

        self.pbtn(440, 466, 400, 66, "◆ 踏 入 神 域 · 开 始 试 炼 ◆",
                  self.show_home, sub="进入主舞台，也可从下方直达扩展神殿", size=18, accent=GOLD)
        self.pbtn(490, 544, 300, 40, "直达 V4 扩展神殿总览", self.show_home_v4, size=13, accent=BLUE)
        _txt(self, 640, 608, "作者：张致远   |   Noto Serif 衬线原神风界面   |   本地 Tkinter 运行 · 56,423 题库精讲",
             size=11, color=MUTED, anchor="n")
        # 版权/底部署名再次呼应
        _txt(self, 640, 750, "——  作者：张致远  ·  试炼编年史 V4 豪华版  ——", size=12, color=GOLD_D, style="serif", anchor="n")

    LegendGame.show_splash = show_splash

    def show_home_v4(self):
        self.screen = "home_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map17", "map1")
        self.top_bar("◆ 扩展神殿 · 神域万象总览", self.show_home)
        s = self.st
        st_v = C.player_stats_v3(s)

        cards = [
            ("世界地图 · 48 秘境", "十五大洲至四十八神境", "海岛、雨林、沙漠、天宫、星海……每张地图风景与怪物属性独立设计，领主驻守。", "map16_card", GOLD, lambda: self.show_map_v4(0, None)),
            ("领主圣殿 · 百战图鉴", "17 位专属领主 + 140 魔物", "十系学派守护 Boss、七位阶灭世世界 Boss 配专属竞技背景；支持单挑图鉴任意怪物。", C.mon_asset_key("wboss_s") if C.mon_asset_key("wboss_s") in self.manifest else "wboss_s_battle", "#FF9C8A", lambda: self.show_boss_v4(0, "arena")),
            ("十系奥义树 · 400 技能", "近战 / 远攻 / 召唤 / 附魔 / 奥义", "金木水火土、光明、恶魔、精灵、毒、动物十系各 40 技，名字酷炫、派系神格进化 + AI 技能特效。", f"vfx4_fire_{1}" if "vfx4_fire_1" in self.manifest else C.SCHOOLS_V3["fire"]["vfx"], "#FF8C69", lambda: self.show_skills_v4("fire", 0, 0)),
            ("天赋神座 · 80 符文天赋", "十系各 8 枚徽章天赋", "精美金属符文徽章原画，自由铭刻叠加攻击、防御、生命、暴击、吸血与灵力。", "tal_ico_light_6" if "tal_ico_light_6" in self.manifest else "tal_ico_metal_0", "#F5D06B", lambda: self.show_talents_v4("light")),
            ("神铸兵装库 · 90 武 60 甲", "72 新神兵 + 神铸觉醒发光态", "唐刀、村正、圣枪、魔典、纸伞剑、三叉戟、琵琶……觉醒后立绘与武器图标绽放神光！", C.weapon_icon(C.WEAPON_MAP["wpn4_01"], "lg"), GOLD, lambda: self.show_armory_v4("weapon", 0, "wpn4_01")),
            ("灵宠进化殿 · 15 宠四阶", "15 灵宠 × 4 阶进化 + 扑杀技", "藤系、毒系、精灵、冰晶、雷兽、钻石、金乌、堕天使……四阶立绘全开，战斗飞身扑咬敌人。", _pet_art_key(self, "sun", 4) or _pet_art_key(self, "fire", 4), "#FF9CC6", lambda: self.show_pets_v4("fire", 0)),
            ("坐骑灵苑 · 16 神骑", "雷霆独角兽至混沌时空麒麟", "16 匹神骏坐骑贴地驰骋，属性加成与专属神魂坐骑试炼，高门槛稀有收藏。", _mount_art_key(self, {"art_key": "mountv_16", "key": "mount16"}), "#A8D8FF", lambda: self.show_mounts_v4(0, None)),
            ("九重神姿 · 主角形态与加点", "同脸模微进阶 9 形态 + 自动加点", "从银甲少年勇者一路进阶至太阳神神王、太初创世神；支持自由加点与一键自动分配。", "hero8_battle" if "hero8_battle" in self.manifest else "hero1_battle", GOLD, lambda: self.show_hero_v4("forms", 1)),
            ("秘宝背包 · 41 神药宝匣", "灵药、灵珠、勋章、史诗传说宝箱", "41 款 AI 道具图标原画，服用永久强化或开箱得晶石金币；战斗胜利随机掉落！", "ico4_36_lg" if "ico4_36_lg" in self.manifest else "ico4_36", "#9CE8B8", lambda: self.show_bag_v4(0, "ico4_01")),
        ]
        for i, (title, sub, desc, icon, ac, cmd) in enumerate(cards):
            col, row = i % 3, i // 3
            x, y = 28 + col * 414, 74 + row * 198
            self.panel(x, y, 396, 188, kind="card", accent=ac, alpha=236)
            self.canvas.create_rectangle(x, y, x + 5, y + 188, fill=ac, outline="", tags=("ui",))
            # 左侧图标圆底
            self.canvas.create_oval(x + 14, y + 28, x + 114, y + 128, fill="#10192B", outline=ac, width=1, tags=("ui",))
            _thumb(self, icon, 98, 98, x + 64, y + 78, anchor="center")
            _txt(self, x + 126, y + 14, title, size=17, color="#F4E6C1", style="serif")
            _txt(self, x + 126, y + 40, sub, size=11, color=ac)
            _para(self, x + 126, y + 60, desc, max_units=20, size=11, color=TEXT, lh=17, max_lines=3)
            self.pbtn(x + 14, y + 140, 368, 36, "进入 》", cmd, size=12, accent=ac)

        # 底部状态条
        self.panel(28, 670, 1212, 64, kind="card", accent=GOLD_D, alpha=232)
        stat_line = (f"Lv.{s['level']}  |  生命 {st_v['max_hp']}  攻击 {st_v['atk']}  防御 {st_v['df']}  "
                     f"暴击 {st_v['crit']}%  攻速 {st_v['speed']}  附魔 {st_v.get('enchant', st_v.get('ench', 0))}")
        _txt(self, 46, 680, stat_line, size=12, color=IVORY)
        _txt(self, 46, 704, f"金币 {s.get('gold', 0)} · 神魂晶石 {s.get('crystals', 0)} · 已通关关卡 {len(s.get('cleared', []))} · 累计答对 {s.get('total_correct', 0)} 题 · 作者：张致远",
             size=11, color=MUTED)
        self.pbtn(1000, 678, 112, 48, "属性加点", lambda: self.show_hero_v4("stats", 1), size=12, accent=BLUE)
        self.pbtn(1124, 678, 104, 48, "主舞台", self.show_home, size=12, accent=GOLD)

    LegendGame.show_home_v4 = show_home_v4

    # ==================================================================
    # 五、世界地图大厅（48 区域）+ Boss 圣殿与怪物图鉴
    # ==================================================================
    def show_map_v4(self, page=0, sel_rid=None):
        self.screen = "map_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map2", "map1")
        self.top_bar("世界地图 · 四十八神境巡礼", self.show_home_v4)

        ids = list(C.MAP_ORDER)
        per_page = 6
        pages = max(1, (len(ids) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        if sel_rid not in ids or sel_rid // 6 != page:
            # 默认选当前页第一个可解锁区域
            sel_rid = ids[page * per_page]
        sel_rid = int(sel_rid)
        rg = C.REGION_V3_MAP[sel_rid]

        for i, rid in enumerate(ids[page * per_page:(page + 1) * per_page]):
            r = C.REGION_V3_MAP[rid]
            col, row = i % 2, i // 2
            x, y = 24 + col * 418, 76 + row * 206
            ok, _ = _region_unlock(self, rid)
            status = "已解锁 · 可讨伐" if ok else f"未解锁（推荐 Lv.{r['rec_lv']}）"
            c_tag = f"通关 {sum(1 for s in (1, 2, 3) if f'{rid}-{s}' in self.st.get('cleared', []))}/3 关"
            sub = f"{r.get('theme', '')[:16]} | {status} | {c_tag}"
            icon = f"{r['map_key']}_card" if f"{r['map_key']}_card" in self.manifest else f"{r['map_key']}_bg"
            self.pbtn(x, y, 402, 192, f"{rid:02d} · {r['name']}", lambda rid=rid: self.show_map_v4(page, rid),
                      sub=sub, icon_key=icon if icon in self.manifest else None,
                      size=15, accent=GOLD if rid == sel_rid else "#7FA6D9", selected=(rid == sel_rid))

        # 右侧详情面板
        self.panel(864, 76, 392, 596, kind="card", accent=GOLD, alpha=238)
        bkey = rg.get("map_key", "map1")
        _thumb(self, f"{bkey}_bg", 364, 172, 880, 92, anchor="nw")
        _txt(self, 884, 274, f"【{bkey.upper()}】 {rg['name']}", size=20, color="#F6E7BD", style="serif")
        _txt(self, 884, 304, f"推荐等级 Lv.{rg['rec_lv']}   位阶 { ' / '.join(rg.get('ranks', [])) }", size=12, color=GOLD)
        ny = _para(self, 884, 328, rg.get("desc", ""), max_units=28, size=12, color=TEXT, lh=19, max_lines=3)
        sch_txt = " / ".join(SCHOOL_CN.get(s, s) for s in rg.get("schools", []))
        _txt(self, 884, ny + 4, f"属性学派：{sch_txt}", size=11, color=BLUE)

        uok, uchecks = _region_unlock(self, sel_rid)
        cy = ny + 30
        for txt_c, ok_c in uchecks[:2]:
            _txt(self, 884, cy, ("√ " if ok_c else "× ") + txt_c[:28], size=11, color=GREEN if ok_c else RED)
            cy += 20

        # Boss 预览
        boss_m = C.MONSTER_MAP.get(rg.get("boss"), {})
        if boss_m:
            _txt(self, 884, cy + 4, f"镇守领主：{boss_m['name']}（{boss_m['rank']}阶）", size=12, color="#FFB98A", style="serif")
            _thumb(self, C.mon_asset_key(boss_m["key"]), 74, 74, 1214, cy - 8, anchor="ne")

        s = self.st
        by = 526
        for k, (lbl, stage, sub_l, ac) in enumerate((
            ("Ⅰ · 魔物巡猎", 1, "遭遇普通魔物，熟悉地图属性", "#7FA6D9"),
            ("Ⅱ · 精英试炼", 2, "强敌现身，经验与金币提升", PURPLE),
            ("Ⅲ · 领主决战", 3, f"挑战镇守领主，解锁下一秘境", GOLD),
        )):
            self.pbtn(884, by + k * 48, 352, 42, lbl, lambda stg=stage: self.start_battle(sel_rid, stg),
                      sub=None if k != 2 else sub_l, size=13, accent=ac)

        _pager(self, page, len(ids), per_page, lambda p: self.show_map_v4(p, ids[p * per_page]), y=704, x_center=428)
        self.pbtn(28, 742, 150, 34, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)
        _txt(self, 196, 750, "提示：击败每个区域第 3 关领主可解锁下一秘境；高等级玩家也可越级挑战。", size=11, color=MUTED)

    LegendGame.show_map_v4 = show_map_v4

    # 原 show_map 重定向到 48 区域世界地图（保留原实现引用备用）
    LegendGame._orig_show_map_v3 = LegendGame.show_map

    def show_map_dispatch(self, *args, **kwargs):
        sel = getattr(self, "selected_region", None)
        if not isinstance(sel, int) or sel >= 9000:
            sel = C.MAP_ORDER[0]
        # 计算选中区域所在页
        try:
            pg = list(C.MAP_ORDER).index(sel) // 6
        except ValueError:
            pg = 0
            sel = C.MAP_ORDER[0]
        self.show_map_v4(pg, sel)

    LegendGame.show_map = show_map_dispatch

    def _fight_single_mon(self, mkey):
        m = C.MONSTER_MAP.get(mkey)
        if not m:
            return
        bg_id = ((abs(hash(mkey)) % 33) + 16)
        C.REGION_V3_MAP[9200] = {
            "id": 9200, "map_key": f"map{bg_id}", "name": m["name"] + "·狩猎场",
            "en_name": "SOLO ARENA", "theme": "图鉴单挑", "rec_lv": 1,
            "schools": [m["school"]], "ranks": [m["rank"]],
            "pool": [mkey], "boss": mkey, "shard_school": m["school"],
            "desc": "图鉴单挑试炼", "is_arena": True, "arena_mon": mkey,
        }
        self.start_battle(9200, 3)

    LegendGame._fight_single_mon = _fight_single_mon

    def show_boss_v4(self, page=0, tab="arena"):
        self.screen = "boss_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map_boss_1" if "map_boss_1_bg" in self.manifest else "map14", "map1")
        self.top_bar("领主圣殿 · 神魔竞技场与图鉴", self.show_home_v4)

        self.pbtn(24, 68, 220, 36, "◆ 17 位专属领主决战", lambda: self.show_boss_v4(0, "arena"),
                  size=12, accent=GOLD, selected=(tab == "arena"))
        self.pbtn(256, 68, 220, 36, "◆ 全魔物图鉴（140+）", lambda: self.show_boss_v4(0, "dex"),
                  size=12, accent=BLUE, selected=(tab == "dex"))

        if tab == "arena":
            arenas = [(rid, _boss_for_arena(rid)) for rid in range(9001, 9018) if rid in C.REGION_V3_MAP]
            per_page = 6
            pages = max(1, (len(arenas) + per_page - 1) // per_page)
            page = max(0, min(pages - 1, page))
            for i, (rid, (bkey, bm)) in enumerate(arenas[page * per_page:(page + 1) * per_page]):
                col, row = i % 3, i // 3
                x, y = 24 + col * 414, 118 + row * 288
                rk = bm.get("rank", "A")
                rinfo = C.RANKS.get(rk, {})
                ac = rinfo.get("color", GOLD)
                self.panel(x, y, 396, 274, kind="card", accent=ac, alpha=236)
                _thumb(self, f"{bkey}_battle", 124, 124, x + 268, y + 16, anchor="nw")
                rname = rinfo.get("name", rk)
                _txt(self, x + 14, y + 12, f"【{rname}】", size=12, color=ac, style="serif")
                _txt(self, x + 14, y + 34, bm.get("name", bkey)[:9], size=15, color="#F6E7BD", style="serif")
                if len(bm.get("name", "")) > 9:
                    _txt(self, x + 14, y + 56, bm.get("name", "")[9:18], size=15, color="#F6E7BD", style="serif")
                _txt(self, x + 14, y + 88, SCHOOL_CN.get(bm.get("school"), "") + f" · {rk} 位阶", size=11, color=MUTED)
                cnt = self.st.get("boss_v4_clears", {}).get(bkey, 0)
                self.panel(x + 14, y + 152, 368, 54, kind="card", accent=ac, alpha=210)
                _txt(self, x + 24, y + 158, f"基础生命 {bm.get('hp', 0)}  攻击 {bm.get('atk', 0)}", size=11, color=IVORY)
                _txt(self, x + 24, y + 178, f"已击败 {cnt} 次 · 世界 Boss 二阶段变身", size=11, color=GOLD_D)
                self.pbtn(x + 14, y + 218, 368, 42, "踏入专属领域 · 决战",
                          lambda rid=rid: self.start_battle(rid, 3), size=13, accent=ac)
            _pager(self, page, len(arenas), per_page, lambda p: self.show_boss_v4(p, "arena"), y=704, x_center=640)
        else:
            mons = list(C.MONSTERS_V3)
            per_page = 12
            pages = max(1, (len(mons) + per_page - 1) // per_page)
            page = max(0, min(pages - 1, page))
            for i, m in enumerate(mons[page * per_page:(page + 1) * per_page]):
                col, row = i % 4, i // 4
                x, y = 22 + col * 312, 116 + row * 192
                rk = m.get("rank", "D")
                ac = C.RANKS.get(rk, {}).get("color", GOLD)
                self.panel(x, y, 296, 180, kind="card", accent=ac if m.get("rank") in ("S", "X") else "#4A5E82", alpha=236)
                mkey = m["key"]
                ik = C.mon_asset_key(mkey)
                if ik not in self.manifest:
                    ik = mkey
                _thumb(self, ik, 88, 88, x + 8, y + 10, anchor="nw")
                _txt(self, x + 102, y + 12, f"{rk} · {m.get('name', '')[:7]}", size=12, color="#F4E6C1", style="serif")
                _txt(self, x + 102, y + 34, SCHOOL_CN.get(m.get("school"), m.get("school", "")), size=10, color=ac)
                _txt(self, x + 102, y + 52, f"HP {m.get('hp', 0)} ATK {m.get('atk', 0)}", size=9, color=MUTED)
                mv = " / ".join(m.get("moves", [])[:2])[:24]
                _para(self, x + 12, y + 104, "招式：" + mv, max_units=25, size=10, color=TEXT, lh=15, max_lines=2)
                self.pbtn(x + 12, y + 138, 272, 32, "单挑此怪 》", lambda k=mkey: self._fight_single_mon(k), size=11, accent=ac)
            _pager(self, page, len(mons), per_page, lambda p: self.show_boss_v4(p, "dex"), y=696, x_center=640)

        self.pbtn(24, 750, 150, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)

    LegendGame.show_boss_v4 = show_boss_v4

    # ==================================================================
    # 六、十系 400 奥义树与学派神格进化
    # ==================================================================
    def try_evo_school_v4(self, sk):
        s = self.st
        sinfo = C.SCHOOLS_V3[sk]
        rid_clear = min(48, 10 + SCHOOLS.index(sk) * 3)
        checks = [
            (f"等级 ≥ 20（现 {s['level']}）", s["level"] >= 20),
            (f"{SCHOOL_CN[sk]}修为 ≥ 260（现 {s.get('qi', {}).get(sk, 0)}）", s.get("qi", {}).get(sk, 0) >= 260),
            (f"金币 ≥ 8000（现 {s['gold']}）", s["gold"] >= 8000),
            (f"通关【{V4.region_name_v4(rid_clear)}】第 3 关", f"{rid_clear}-3" in s.get("cleared", [])),
        ]
        unmet = [m for m, ok in checks if not ok]
        if unmet:
            self.show_toast(f"【{SCHOOL_CN[sk]} → {SCHOOL_EVO_CN[sk]}】神格进化未达成：\n\n" + "\n".join("· " + m for m in unmet), 640, 230)
            return

        def on_pass():
            if self.st["gold"] < 8000:
                self.show_toast("金币不足，进化中断！")
                return
            self.st["gold"] -= 8000
            self.st["qi"][sk] = max(0, self.st.get("qi", {}).get(sk, 0) - 260)
            self.st["school_evo"][sk] = True
            self.stats = C.player_stats_v3(self.st)
            self.save_state()
            self.sound.play("win")
            self.burst_particles(640, 360, sinfo["color"], 120, 420)
            self.add_ring(640, 360, sinfo["color"], 300, 0.9, points=16)
            self.show_toast(f"◆ 神格觉醒！{SCHOOL_CN[sk]}正式进化为【{SCHOOL_EVO_CN[sk]}】，Lv.4 神阶奥义解锁！", 640, 220)
            self.show_skills_v4(sk, 4, 0)

        self.start_trial(f"{SCHOOL_CN[sk]}神格进化 · 神位试炼", {"cats": sinfo["categories"], "count": 10, "time": 24}, on_pass)

    LegendGame.try_evo_school_v4 = try_evo_school_v4

    def show_skills_v4(self, sk="fire", tier=0, page=0):
        if sk not in C.SCHOOLS_V3:
            sk = "fire"
        self.screen = "skills_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, f"map{min(48, 8 + SCHOOLS.index(sk) * 3)}", "map1")
        s = self.st
        sinfo = C.SCHOOLS_V3[sk]
        evo = bool(s.get("school_evo", {}).get(sk))
        evo_name = SCHOOL_EVO_CN[sk] if evo else "未觉醒"
        self.top_bar(f"十系奥义树 · {SCHOOL_CN[sk]}（{evo_name}）", self.show_home_v4)

        _school_tabs(self, sk, lambda s: self.show_skills_v4(s, 0, 0), y=66)

        # 阶段筛选 + 神格进化按钮
        filters = [(0, "全部 40 技"), (1, "初阶 1-10"), (2, "中阶 11-20"), (3, "高阶 21-30"), (4, "神阶 31-40")]
        for i, (tf, lbl) in enumerate(filters):
            self.pbtn(24 + i * 114, 108, 106, 32, lbl, lambda tf=tf: self.show_skills_v4(sk, tf, 0),
                      size=11, accent=sinfo["color"], selected=(tf == tier))

        qi_cur = s.get("qi", {}).get(sk, 0)
        _strip(self, 596, 108, 404, f"{SCHOOL_CN[sk]}修为：{qi_cur}  |  题库：{sinfo['categories'][0][:10]}", color=GOLD, size=11, h=32)
        if not evo:
            self.pbtn(1010, 106, 246, 34, "◆ 神格进化（解锁 Lv.4）",
                      lambda: self.try_evo_school_v4(sk), size=11, accent=GOLD)
        else:
            self.pbtn(1010, 106, 246, 34, "◆ 神格已觉醒 · 全阶可修",
                      None, size=11, accent=GREEN, disabled=True)

        if tier == 0:
            idxs = list(range(40))
        else:
            a, b = (tier - 1) * 10, tier * 10
            idxs = list(range(a, b))
        per_page = 6
        pages = max(1, (len(idxs) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        cur_idxs = idxs[page * per_page:(page + 1) * per_page]
        max_lv = 4 if evo else 3

        for i, idx in enumerate(cur_idxs):
            skd = sinfo["skills"][idx]
            col, row = i % 2, i // 2
            x, y = 24 + col * 622, 152 + row * 186
            w, h = 606, 176
            sk_id = f"{sk}_{idx}"
            cur_lv = s.get("skills", {}).get(sk_id, 0)
            kind_lbl = skd.get("kind_label") or C.skill_kind_label(skd["kind"])
            ac = sinfo["color"] if cur_lv > 0 else "#5A6B8C"
            self.panel(x, y, w, h, kind="card", accent=ac, alpha=238)
            self.canvas.create_rectangle(x, y, x + 5, y + h, fill=sinfo["color"], outline="", tags=("ui",))

            fx = skd.get("fx", {})
            vk = fx.get("_vfx_img") if fx.get("_vfx_img") in self.manifest else sinfo["vfx"]
            _thumb(self, vk, 104, 104, x + 10, y + 10, anchor="nw")
            kc_map = {"近战": "#FF9C6B", "远攻": "#78CFFF", "召唤": "#D28BFF", "附魔": "#8AF0B0", "奥义": "#FFD25E"}
            kc = kc_map.get(kind_lbl, sinfo["color"])
            self.canvas.create_rectangle(x + 14, y + 120, x + 102, y + 144, fill="#0F182B", outline=kc, width=1, tags=("ui",))
            _txt(self, x + 58, y + 132, kind_lbl, size=11, color=kc, anchor="center")
            _txt(self, x + 58, y + 152, f"#{idx + 1:02d}", size=10, color=MUTED, anchor="center")

            nm = C.skill_name(sk, idx, max(1, cur_lv), evo) if cur_lv > 0 else skd["names"][0]
            _txt(self, x + 126, y + 10, nm[:17], size=17, color="#F6E7BD" if cur_lv else IVORY, style="serif")
            lv_txt = f"Lv.{cur_lv}/4" if cur_lv >= 4 else f"Lv.{cur_lv}/{max_lv}"
            mult_str = f"{skd['mult'][0]}~{skd['mult'][2]}" + (f"（神阶 {skd['evo_mult']}）" if evo else "")
            _txt(self, x + 126, y + 36, f"{lv_txt} · MP {skd['mp']} · 倍率 {mult_str}", size=11, color=sinfo["color"])

            # 招式说明（三段进阶名展示）
            names_line = " → ".join(skd["names"][:3])
            _para(self, x + 126, y + 58, "进阶形态：" + names_line, max_units=44, size=10, color=MUTED, lh=15, max_lines=2)

            # 下一阶解锁摘要
            target_lv = min(4, cur_lv + 1) if cur_lv < max_lv else None
            by = y + 100
            if cur_lv >= 4:
                self.pbtn(x + 126, y + 134, w - 144, 32, "◆ 神阶大圆满", None, size=11, accent=GOLD, disabled=True)
            else:
                tl = target_lv if target_lv <= max_lv else None
                if tl is None:
                    # 已达非神格上限 3 级
                    self.pbtn(x + 126, y + 134, w - 144, 32, "已满 Lv.3 · 需先完成本系神格进化",
                              lambda: self.try_evo_school_v4(sk), size=11, accent=GOLD)
                else:
                    try:
                        checks, gold, u = self._skill_unlock_checks(sk, idx, tl)
                        brief = f"突破需：Lv.{u['lv']} · 修为{u['qi']} · 答题{u['cat_n']} · 金币{gold}" + (f" · 试炼{u['trial']}题" if tl > 1 else "")
                        if cur_lv == 0:
                            brief = f"习得需：Lv.{u['lv']} · 修为{u['qi']} · 金币{gold} · 试炼{u['trial']}题"
                        _para(self, x + 126, y + 100, brief, max_units=46, size=10, color=TEXT, lh=14, max_lines=1)
                        unmet_n = sum(1 for _, ok in checks if not ok)
                        lbl_b = (f"习得 {names_line.split(' → ')[0][:10]}" if cur_lv == 0 else f"突破至 Lv.{tl}")
                        if unmet_n:
                            lbl_b += f"（缺 {unmet_n} 项条件）"
                        self.pbtn(x + 126, y + 134, w - 144, 32, lbl_b,
                                  lambda idx=idx, tl=tl: self.try_upgrade_skill(sk, idx, tl),
                                  size=11, accent=sinfo["color"])
                    except Exception:
                        self.pbtn(x + 126, y + 134, w - 144, 32, "修炼", lambda idx=idx: self.try_upgrade_skill(sk, idx, min(3, cur_lv + 1)),
                                  size=11, accent=sinfo["color"])

        _pager(self, page, len(idxs), per_page, lambda p: self.show_skills_v4(sk, tier, p), y=710, x_center=430)
        # 显示当前装备技能槽
        def _sk_cn(sid):
            if sid and "_" in sid:
                sc0, si0 = sid.rsplit("_", 1)
                if sc0 in C.SCHOOLS_V3 and si0.isdigit() and int(si0) < len(C.SCHOOLS_V3[sc0]["skills"]):
                    return C.SCHOOLS_V3[sc0]["skills"][int(si0)]["names"][0][:7]
            return "空"
        slots_txt = "  ".join(f"{t}:{_sk_cn(s.get(k))}" for t, k in (("A", "slot_a"), ("B", "slot_b"), ("C", "slot_c"), ("D", "slot_d")))
        _txt(self, 640, 732, "已装备槽位 " + slots_txt[:52], size=11, color=GOLD)
        self.pbtn(24, 758, 150, 30, "返回神殿总览", self.show_home_v4, size=10, accent=GOLD_D)

    LegendGame.show_skills_v4 = show_skills_v4

    # 包装 show_skills 与 show_equip：试炼/装备回调后回到 V4 对应界面
    orig_show_skills = LegendGame.show_skills

    def show_skills_dispatch(self, school=None, *args, **kwargs):
        if getattr(self, "screen", None) == "skills_v4":
            # 若事件回调时仍停留在 V4 树，跳回 V4 树（默认当前系或参数指定系）
            sk_now = school if isinstance(school, str) and school in C.SCHOOLS_V3 else "fire"
            self.show_skills_v4(sk_now, 0, 0)
            return
        return orig_show_skills(self, school, *args, **kwargs)

    LegendGame.show_skills = show_skills_dispatch

    # ==================================================================
    # 七、天赋神座（80 枚徽章天赋）
    # ==================================================================
    def show_talents_v4(self, sk="light"):
        if sk not in C.SCHOOLS_V3:
            sk = "light"
        self.screen = "talents_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map45" if "map45_bg" in self.manifest else "map1", "map1")
        sinfo = C.SCHOOLS_V3[sk]
        s = self.st
        self.top_bar(f"天赋神座 · {SCHOOL_CN[sk]}符文神殿（八座天赋）", self.show_home_v4)
        _school_tabs(self, sk, self.show_talents_v4, y=66)

        pl = sinfo["passives"]
        _strip(self, 24, 106, 1228, f"{SCHOOL_CN[sk]}专属修为：{s.get('qi', {}).get(sk, 0)}   |   铭刻消耗：金币 150+lv×180 与对应学派修为 25+lv×30（多做对应分类题可涨修为）",
               color=GOLD, size=11, h=28)
        for idx in range(8):
            p = pl[idx]
            col, row = idx % 2, idx // 2
            x, y = 24 + col * 622, 140 + row * 138
            w, h = 606, 126
            lv = s.get("passives", {}).get(f"{sk}_{idx}", 0)
            mx = p.get("max", 4)
            self.panel(x, y, w, h, kind="card", accent=sinfo["color"] if lv else "#56678A", alpha=238)

            ik = f"tal_ico_{sk}_{idx}"
            self.canvas.create_oval(x + 14, y + 14, x + 104, y + 104, fill="#0E1729", outline=GOLD_D, width=1, tags=("ui",))
            if not _thumb(self, ik, 90, 90, x + 59, y + 59, anchor="center"):
                _txt(self, x + 59, y + 59, SCHOOL_CN[sk][0], size=24, color=GOLD, anchor="center")
            _txt(self, x + 59, y + 112, f"第 {idx + 1} 天赋", size=9, color=MUTED, anchor="center")

            _txt(self, x + 116, y + 10, p["name"], size=17, color="#F6E7BD", style="serif")
            _txt(self, x + 270, y + 13, f"Lv.{lv} / {mx}", size=12, color=sinfo["color"])

            if p.get("v4"):
                stat = p.get("stat", "atk")
                val = p.get("val", 1)
                lbl = V4.TALENT_STAT_TEXT.get(stat, stat)
                if stat == "lifesteal":
                    cur_txt = f"当前偷取 +{lv * val * 100:.1f}%  →  下级 +{(lv + 1) * val * 100:.1f}%"
                else:
                    cur_txt = f"当前 +{lbl} {lv * val:g}  →  下级 {((lv + 1) * val):g}"
                _txt(self, x + 116, y + 40, cur_txt, size=12, color=GREEN if lv else MUTED)
            else:
                _para(self, x + 116, y + 38, p.get("desc", "本源被动天赋"), max_units=40, size=11, color=MUTED, lh=16, max_lines=2)

            cg, cq = 150 + lv * 180, 25 + lv * 30
            _txt(self, x + 116, y + 80, f"消耗：金币 {cg}  +  {SCHOOL_CN[sk]}修为 {cq}", size=11, color=GOLD_D)
            if lv >= mx:
                self.pbtn(x + 452, y + 38, 136, 52, "已圆满", None, size=12, accent=GOLD, disabled=True)
            else:
                self.pbtn(x + 452, y + 38, 136, 52, "◆ 铭刻天赋", lambda idx=idx: self.upgrade_talent_v4(sk, idx),
                          sub=f"{lv}→{lv + 1} 级", size=12, accent=sinfo["color"])

        # 底部提示与快捷入口
        self.panel(24, 692, 1228, 48, kind="card", accent=GOLD_D, alpha=228)
        _txt(self, 42, 704, "后 6 枚新增天赋属性由 stats_v4 永久叠加至角色面板与战斗属性；前 2 枚沿用本源天赋效果。天赋宝石图标全部 AI 原画生成。",
             size=11, color=TEXT)
        self.pbtn(24, 750, 150, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)
        self.pbtn(186, 750, 190, 32, "前往本系技能树 →", lambda: self.show_skills_v4(sk, 0, 0), size=11, accent=sinfo["color"])

    LegendGame.show_talents_v4 = show_talents_v4

    # ==================================================================
    # 八、神铸兵装库（90 武器 / 60 防具 / 17 时装 / 神铸觉醒）
    # ==================================================================
    def _armory_items(self, tab):
        if tab == "weapon":
            return list(C.WEAPONS_V3)
        if tab in ("hat", "armor", "pants"):
            return [a for a in C.ARMOR_ITEMS if a["slot"] == tab]
        if tab == "skin":
            return list(C.SKINS_V3.values())
        return [w for w in C.WEAPONS_V3 if w["id"].startswith("wpn4_")]

    def _armory_oid(self, tab, it):
        if tab == "skin":
            return it.get("key", it.get("id"))
        return it["id"]

    def _armory_icon(self, tab, it, big=False):
        if tab == "weapon" or tab == "awaken":
            sz = "lg" if big else "icon"
            k = C.weapon_icon(it, sz)
            if k in self.manifest:
                return k
            k2 = C.weapon_icon(it, "lg")
            return k2 if k2 in self.manifest else C.weapon_icon(it, "icon")
        if tab == "skin":
            if it["key"] == "default":
                k = "hero1_battle"
                return k
            k = f"hero_skin_{it['key']}_battle" if not big else f"{it.get('art') or 'hero_skin_' + it['key']}_show"
            if k in self.manifest:
                return k
            k2 = f"hero_skin_{it['key']}_battle"
            return k2 if k2 in self.manifest else "hero1_battle"
        sz = "lg" if big else "icon"
        k = C.armor_icon(it, sz)
        return k if k in self.manifest else C.armor_icon(it, "icon")

    def show_armory_v4(self, tab="weapon", page=0, sel=None):
        self.screen = "armory_v4"
        self._armory_v4_ctx = (tab, page, sel)
        self.timeline = []
        self.clear_screen()
        _bg(self, "map47" if "map47_bg" in self.manifest else "map1", "map1")
        self.top_bar("神铸兵装库 · 神兵、防具、时装与觉醒", self.show_home_v4)

        tabs = [("weapon", "武器 90"), ("hat", "帽子 20"), ("armor", "衣服 20"), ("pants", "裤子 20"),
                ("skin", "时装 17"), ("awaken", "神铸觉醒")]
        for i, (tk, lbl) in enumerate(tabs):
            self.pbtn(22 + i * 130, 66, 122, 34, lbl, lambda tk=tk: self.show_armory_v4(tk, 0, None),
                      size=12, accent=GOLD, selected=(tk == tab))

        items = self._armory_items(tab)
        per_page = 6
        pages = max(1, (len(items) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        if sel is None and items:
            sel = self._armory_oid(tab, items[page * per_page])
        ids_now = [self._armory_oid(tab, it) for it in items]
        if sel not in ids_now:
            sel = ids_now[page * per_page] if page * per_page < len(ids_now) else (ids_now[0] if ids_now else None)
        # 若选中项不在本页，跳转到它所在页
        if sel in ids_now:
            ip = ids_now.index(sel) // per_page
            if ip != page:
                page = ip

        cur_items = items[page * per_page:(page + 1) * per_page]
        sel_item = None
        for it in cur_items:
            oid = self._armory_oid(tab, it)
            if oid == sel:
                sel_item = it
            is_eq = self._item_is_equipped("skin" if tab == "skin" else tab, it) if tab != "awaken" else (self.st.get("equipped_weapon") == oid)
            owned = self._item_is_owned("skin" if tab == "skin" else tab, it) if tab != "awaken" else (oid in self.st.get("weapons", []))
            if tab == "awaken":
                is_eq = (oid in self.st.get("weapon_awaken", []))
                st_lbl = "已觉醒 ◆" if is_eq else ("可觉醒" if owned else "需先锻造")
                ac = GOLD if is_eq else "#7FA6D9"
            else:
                st_lbl = "穿戴中" if is_eq else ("已拥有" if owned else "未锻造")
                ac = GREEN if is_eq else (GOLD if owned else "#7FA6D9")
            ik = self._armory_icon(tab, it, big=False)
            extra = ""
            if tab in ("weapon", "awaken"):
                extra = f"攻{it.get('atk', 0)} 暴击{it.get('crit', 0)}% · {st_lbl}"
            elif tab == "skin":
                extra = f"{st_lbl} · {it.get('name', '')}"
            else:
                extra = f"防{it.get('df', 0)} 生命{it.get('hp', 0)} · {st_lbl}"
            sub = extra[:32]
            nm = it.get("name", oid)
            if tab == "awaken":
                nm = nm + "（神铸）"
            x = 22 + (cur_items.index(it) % 2) * 406
            y = 110 + (cur_items.index(it) // 2) * 186
            extra_lines = [sub[:24], f"类型：{it.get('wtype', '') or {'hat':'帽子','armor':'衣服','pants':'裤子','skin':'时装'}.get(tab, '')}"]
            _select_card(self, x, y, 392, 174, ik if ik in self.manifest else None, nm, extra_lines,
                         (oid == sel), ac, lambda oid=oid: self.show_armory_v4(tab, page, oid), icon_px=108)

        _pager(self, page, len(items), per_page, lambda p: self.show_armory_v4(tab, p, ids_now[p * per_page] if p * per_page < len(ids_now) else None),
               y=676, x_center=414)

        # 右侧详情面板
        self.panel(846, 108, 412, 606, kind="card", accent=GOLD, alpha=240)
        if sel_item:
            it = sel_item
            oid = self._armory_oid(tab, it)
            if tab == "awaken":
                # 普通 vs 神铸觉醒并排展示
                ik_norm = C.weapon_icon({**it, "awakened": False, "icon": f"wpn4_{it.get('num', 1):02d}"}, "lg")
                ik_aw = f"wpn4_{it.get('num', 1):02d}_aw_lg"
                if ik_aw not in self.manifest:
                    ik_aw = f"wpn4_{it.get('num', 1):02d}_aw"
                _txt(self, 870, 122, "锻造原形", size=11, color=MUTED)
                _txt(self, 1070, 122, "神铸觉醒后 ◆", size=11, color=GOLD)
                _thumb(self, ik_norm if ik_norm in self.manifest else self._armory_icon("weapon", it, True), 166, 166, 890, 142, anchor="nw")
                _thumb(self, ik_aw if ik_aw in self.manifest else self._armory_icon("weapon", it, True), 166, 166, 1082, 142, anchor="nw")
                self.canvas.create_line(872, 324, 1232, 324, fill=GOLD_D, width=1, tags=("ui",))
            else:
                ik_big = self._armory_icon(tab, it, big=True)
                _thumb(self, ik_big, 200, 204, 1052, 236, anchor="center")
                self.canvas.create_line(872, 336, 1232, 336, fill=GOLD_D, width=1, tags=("ui",))

            nm_full = it.get("name", oid)
            if tab == "awaken":
                _txt(self, 1052, 340, nm_full[:14] + " · 神铸", size=18, color=GOLD, style="serif", anchor="n")
            else:
                _txt(self, 1052, 340, nm_full[:16], size=19, color="#F6E7BD", style="serif", anchor="n")

            yy = 372
            if tab in ("weapon", "awaken"):
                rows = [
                    f"类型：{it.get('wtype', '')}（{'远程' if it.get('style') == 'ranged' else '近战'}）",
                    f"攻击 +{it.get('atk', 0)}  防御 +{it.get('df', 0)}  暴击 +{it.get('crit', 0)}%",
                    f"攻速 +{it.get('speed', 0)}  附魔 +{it.get('ench', 0)}  吸血 {it.get('lifesteal', 0) * 100:.1f}%",
                    f"学派：{SCHOOL_CN.get(it.get('school'), it.get('elem', ''))}",
                ]
            elif tab == "skin":
                b = it.get("bonus", {})
                rows = [
                    f"生命 +{b.get('hp', 0)}  攻击 +{b.get('atk', 0)}  防御 +{b.get('df', 0)}",
                    f"暴击 +{b.get('crit', 0)}%  攻速 +{b.get('speed', 0)}  回复 +{b.get('regen', 0)}",
                    "学派加成：" + (f"{SCHOOL_CN.get(b['school_bonus'][0], b['school_bonus'][0])}伤害 +{int(b['school_bonus'][1] * 100)}%" if b.get("school_bonus") else "无"),
                    it.get("desc", "")[:30],
                ]
            else:
                rows = [
                    f"部位：{ {'hat': '帽子', 'armor': '衣服', 'pants': '裤子'}[tab] }",
                    f"防御 +{it.get('df', 0)}  生命 +{it.get('hp', 0)}",
                    f"攻击 +{it.get('atk', 0)}  攻速 +{it.get('speed', 0)}  暴击 +{it.get('crit', 0)}%",
                    f"套装：{C.ARMOR_SETS.get(it.get('set'), {}).get('name', '')}",
                ]
            for r in rows:
                _txt(self, 870, yy, r, size=11, color=IVORY)
                yy += 21
            if tab not in ("skin", "awaken"):
                sb = C.ARMOR_SETS.get(it.get("set"), {}).get("bonus_text")
                if sb and yy < 478:
                    yy = _para(self, 870, yy, sb, max_units=34, size=10, color=GOLD_D, lh=15, max_lines=2)

            # 条件与操作按钮
            by = max(490, yy + 4)
            if tab == "awaken":
                cost = it.get("awaken_cost", {"gold": 2000, "crystal": 15, "trial": 7})
                owned = oid in self.st.get("weapons", [])
                awakened = oid in self.st.get("weapon_awaken", [])
                conds = [
                    ("已锻造并拥有该武器", owned),
                    (f"金币 ≥ {cost['gold']}（现 {self.st['gold']}）", self.st["gold"] >= cost["gold"]),
                    (f"神魂晶石 ≥ {cost['crystal']}（现 {self.st['crystals']}）", self.st["crystals"] >= cost["crystal"]),
                ]
                for lbl_c, ok_c in conds:
                    _txt(self, 870, by, ("√ " if ok_c else "× ") + lbl_c[:30], size=11, color=GREEN if ok_c else RED)
                    by += 21
                if awakened:
                    self.pbtn(870, 618, 364, 42, "◆ 已觉醒神光形态", None, size=12, accent=GOLD, disabled=True)
                else:
                    def do_awaken(it=it, cost=cost, oid=oid):
                        if not (oid in self.st.get("weapons", []) and self.st["gold"] >= cost["gold"] and self.st["crystals"] >= cost["crystal"]):
                            self.show_toast("请先满足武器持有与金币/晶石条件再开启神铸试炼！", 640, 220)
                            return

                        def on_pass():
                            if self.st["gold"] < cost["gold"] or self.st["crystals"] < cost["crystal"]:
                                self.show_toast("资源不足，神铸失败。")
                                return
                            self.st["gold"] -= cost["gold"]
                            self.st["crystals"] -= cost["crystal"]
                            if oid not in self.st["weapon_awaken"]:
                                self.st["weapon_awaken"].append(oid)
                            self.stats = C.player_stats_v3(self.st)
                            self.save_state()
                            self.sound.play("win")
                            self.burst_particles(640, 360, GOLD, 100, 360)
                            self.show_toast(f"◆ 神铸成功！【{it['name']}】进化为觉醒发光形态，属性巨幅提升！", 640, 220)
                            self.show_armory_v4("awaken", self._armory_page_safe(oid, items, per_page), oid)

                        cats = it.get("unlock", {}).get("cats", ["基础语法与运算"])
                        self.start_trial(f"神铸觉醒试炼 · {it['name']}", {"cats": cats, "count": min(10, cost.get("trial", 7)), "time": 26}, on_pass)

                    self.pbtn(870, 618, 364, 42, f"开启神铸试炼（{cost.get('trial', 7)} 题）", do_awaken, size=12, accent=GOLD)
            else:
                orig_tab = "skin" if tab == "skin" else tab
                owned = self._item_is_owned(orig_tab, it)
                equipped = self._item_is_equipped(orig_tab, it)
                if owned:
                    lbl = "√ 当前穿戴中" if equipped else ("穿上时装" if tab == "skin" else "立即装备")
                    def equip_it(orig_tab=orig_tab, it=it, oid=oid):
                        if equipped:
                            return
                        if orig_tab == "skin":
                            self.st["active_skin"] = it["key"]
                        elif orig_tab == "weapon":
                            self.st["equipped_weapon"] = it["id"]
                        else:
                            self.st["equip"][orig_tab] = it["id"]
                        self.stats = C.player_stats_v3(self.st)
                        self.save_state()
                        self.sound.play("ok")
                        self.show_armory_v4(tab, page, oid)
                    self.pbtn(870, 604, 364, 44, lbl, equip_it if not equipped else None, size=13, accent=GREEN if equipped else GOLD, disabled=equipped)
                else:
                    checks, _ = self._item_static_checks(orig_tab, it, it.get("unlock", {}))
                    unmet = sum(1 for _, ok in checks if not ok)
                    for j, (lbl_c, ok_c) in enumerate(checks[:4]):
                        _txt(self, 870, by + j * 20, ("√ " if ok_c else "× ") + lbl_c[:31], size=10, color=GREEN if ok_c else RED)
                    def forge_it(orig_tab=orig_tab, oid=oid):
                        self.start_item_forge(orig_tab, oid)
                    self.pbtn(870, 606, 364, 44, f"开启锻造/契约试炼（缺 {unmet} 项）", forge_it, size=12, accent=GOLD)
            _para(self, 870, 660, it.get("special") or it.get("desc") or "", max_units=30, size=10, color=MUTED, lh=15, max_lines=2)

        self.pbtn(24, 744, 170, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)
        # 直接打开原版装备工坊（方便旧习惯操作）
        self.pbtn(204, 744, 190, 32, "原版装备工坊界面", lambda: self.show_equip("weapon"), size=11, accent=BLUE)

    LegendGame._armory_items = _armory_items
    LegendGame._armory_oid = _armory_oid
    LegendGame._armory_icon = _armory_icon
    LegendGame.show_armory_v4 = show_armory_v4

    def _armory_page_safe(self, oid, items, per_page):
        ids = [it["id"] for it in items]
        try:
            return ids.index(oid) // per_page
        except ValueError:
            return 0

    LegendGame._armory_page_safe = _armory_page_safe

    def show_toast_v4(self, msg, width=620, height=110):
        """非阻塞悬浮提示横幅：不弹模态窗口、不抢焦点，2.6 秒后自动消失。"""
        try:
            c = self.canvas
            c.delete("toast_v4")
            s = str(msg)
            lines = _wrap_lines(s, max(26, int(width / 12) - 4))[:3]
            bh = 26 + len(lines) * 20
            x0, y0 = 640 - max(240, min(360, width // 2)), 66
            x1, y1 = 640 + max(240, min(360, width // 2)), 66 + bh
            c.create_rectangle(x0, y0, x1, y1, fill="#B99A5A", outline="", tags=("ui", "toast_v4"))
            c.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, fill="#16223A", outline="", tags=("ui", "toast_v4"))
            for i, ln in enumerate(lines):
                self.ptext(640, y0 + 14 + i * 20, ln[:44], size=12, style="sans",
                           color="#FFE7A8", anchor="n", tags=("ui", "toast_v4"))
            try:
                self.root.after(2600, lambda: c.delete("toast_v4"))
            except Exception:
                pass
        except Exception:
            pass

    LegendGame.show_toast = show_toast_v4

    # 包装 show_equip 使锻造完成后回到 V4 兵装库对应页
    orig_show_equip = LegendGame.show_equip

    def show_equip_dispatch(self, tab="weapon", oid=None, page=0, *args, **kwargs):
        if getattr(self, "screen", None) == "armory_v4":
            ctx = getattr(self, "_armory_v4_ctx", (tab, page, oid))
            vtab = ctx[0]
            self.show_armory_v4(vtab, ctx[1], oid or ctx[2])
            return
        return orig_show_equip(self, tab, oid, page, *args, **kwargs)

    LegendGame.show_equip = show_equip_dispatch

    # ==================================================================
    # 九、灵宠进化殿（15 灵宠 × 4 阶）与坐骑灵苑（16 坐骑）
    # ==================================================================
    def show_pets_v4(self, sel="fire", page=0):
        self.screen = "pets_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map46" if "map46_bg" in self.manifest else "map1", "map1")
        self.top_bar("灵宠进化殿 · 十五灵兽四阶神形", self.show_home_v4)

        keys = list(D.PETS.keys())
        per_page = 4
        pages = max(1, (len(keys) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        if sel not in keys:
            sel = keys[page * per_page]
        if keys.index(sel) // per_page != page:
            page = keys.index(sel) // per_page

        for i, k in enumerate(keys[page * per_page:(page + 1) * per_page]):
            pinfo = D.PETS[k]
            ps = self.st["pets"][k]
            stg = max(1, min(4, ps.get("stage", 1)))
            owned = ps.get("owned", False)
            nm = pinfo.get("stage_names", [pinfo["name"]])[stg - 1]
            l1 = f"{stg} / 4 阶 · Lv.{ps.get('lv', 1)}"
            l2 = "已缔结契约 √" if owned else "未契约 · 试炼解锁"
            ik = _pet_art_key(self, k, stg)
            x = 22 + (i % 2) * 316
            y = 76 + (i // 2) * 296
            _dex_card(self, x, y, 306, 284, ik, nm, [l1, l2],
                      (k == sel), GOLD, lambda k=k: self.show_pets_v4(k, page))

        _pager(self, page, len(keys), per_page, lambda p: self.show_pets_v4(keys[p * per_page], p), y=684, x_center=328)

        # 右侧详情面板
        pinfo = D.PETS[sel]
        ps = self.st["pets"][sel]
        stg = max(1, min(4, ps.get("stage", 1)))
        owned = ps.get("owned", False)
        sk_v3 = pinfo.get("school_v3", "fire")
        ac = C.SCHOOLS_V3.get(sk_v3, C.SCHOOLS_V3["fire"])["color"]
        self.panel(654, 74, 604, 638, kind="card", accent=ac, alpha=240)

        nm_now = pinfo.get("stage_names", [pinfo["name"]])[stg - 1]
        _txt(self, 676, 88, nm_now, size=24, color="#F6E7BD", style="serif")
        _txt(self, 676, 122, f"{SCHOOL_CN.get(sk_v3, sk_v3)}灵宠 · 当前 {stg}/4 阶 · 等级 Lv.{ps['lv']} · 亲密度 {ps['bond']} · {'出战灵兽' if self.st.get('active_pet') == sel else ('已契约' if owned else '未契约')}",
             size=11, color=ac)

        # 四阶进化链缩略展示
        _txt(self, 676, 148, "四阶进化链：", size=11, color=GOLD)
        for s_i in range(1, 5):
            bx = 776 + (s_i - 1) * 112
            self.canvas.create_oval(bx, 144, bx + 68, 212, fill="#0F192B", outline=ac if s_i == stg else "#4A5B7A", width=2 if s_i == stg else 1, tags=("ui",))
            _thumb(self, _pet_art_key(self, sel, s_i), 62, 62, bx + 34, 178, anchor="center")
            _txt(self, bx + 34, 216, f"第{s_i}阶" + ("（当前）" if s_i == stg else ""), size=9, color=ac if s_i == stg else MUTED, anchor="n")

        # 当前大立绘（贴地或站立展示）
        big_k = _pet_art_key(self, sel, stg)
        _thumb(self, big_k, 220, 220, 676, 246, anchor="nw")
        # 右侧被动与技能说明
        rx = 904
        def arr_v(arr, dflt=0):
            if isinstance(arr, list) and arr:
                return arr[max(0, min(stg - 1, len(arr) - 1))]
            return dflt

        pa = arr_v(pinfo.get("passive_atk"))
        pc = arr_v(pinfo.get("passive_crit"))
        pd = arr_v(pinfo.get("passive_def"))
        pr = arr_v(pinfo.get("passive_regen"))
        rows = [
            f"出战攻击加成：+{pa}",
            f"出战暴击加成：+{pc}%",
            f"防御加成：+{pd}   回合回复：+{pr}",
            f"专属灵技：{pinfo.get('assist_names', [pinfo.get('assist_name', '')])[stg - 1]}",
            f"助战冷却：{pinfo.get('assist_cd', 2)} 回合（灵力 -15）",
        ]
        yy = 248
        for r in rows:
            _para(self, rx, yy, r, max_units=22, size=11, color=IVORY, lh=16, max_lines=2)
            yy += 42

        self.canvas.create_line(676, 480, 1236, 480, fill=GOLD_D, width=1, tags=("ui",))

        if not owned:
            checks = self.pet_need_checks(sel)
            for j, (lbl_c, ok_c) in enumerate(checks[:6]):
                cx = 676 + (j % 2) * 285
                cy = 490 + (j // 2) * 22
                _txt(self, cx, cy, ("√ " if ok_c else "× ") + lbl_c[:24], size=10, color=GREEN if ok_c else RED)
            unmet = sum(1 for _, ok in checks if not ok)
            def try_contract(k=sel):
                checks2 = self.pet_need_checks(k)
                if not all(ok for _, ok in checks2):
                    self.show_toast("灵宠缔结条件苛刻，请先达成全部条件：\n\n" + "\n".join("· " + m for m, ok in checks2 if not ok), 640, 220)
                    return
                pinfo_k = D.PETS[k]

                def on_pass():
                    need = pinfo_k["need"]
                    self.st["gold"] = max(0, self.st["gold"] - need.get("gold", 0))
                    self.st["crystals"] = max(0, self.st["crystals"] - need.get("crystal", 0))
                    pst = self.st["pets"][k]
                    pst["owned"] = True
                    if self.st.get("active_pet") is None:
                        self.st["active_pet"] = k
                    self.stats = C.player_stats_v3(self.st)
                    self.save_state()
                    self.sound.play("win")
                    self.show_toast(f"◆ 契约达成！【{pinfo_k['name']}】加入你的队伍！", 640, 220)
                    self.show_pets_v4(k, 0)

                tr = pinfo_k.get("trial", {"cats": ["基础语法与运算"], "count": 7, "time": 28})
                self.start_trial(f"灵宠契约试炼 · {pinfo_k['name']}", {"cats": tr.get("cats", ["基础语法与运算"]), "count": max(7, tr.get("count", 6)), "time": 28}, on_pass)

            self.pbtn(676, 574, 562, 44, f"开启契约试炼（尚缺 {unmet} 项硬条件）", try_contract, size=13, accent=ac)
        else:
            # 已契约：设为出战、训练升级、喂食、进化（4 阶试炼）
            def set_active(k=sel):
                self.st["active_pet"] = k
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.show_pets_v4(k, 0)

            def feed_pet(k=sel):
                if self.st["gold"] < 600:
                    self.show_toast("金币不足 600，无法购买灵兽仙粮！")
                    return
                self.st["gold"] -= 600
                self.st["pets"][k]["bond"] += 25
                self.st["pets"][k]["exp"] += 30
                self.save_state()
                self.show_toast("亲密度 +25、宠物经验 +30！")
                self.show_pets_v4(k, 0)

            def train_pet(k=sel):
                if self.st["gold"] < 1200:
                    self.show_toast("训练灵兽需金币 1200！")
                    return
                if self.st["pets"][k]["lv"] >= 100:
                    self.show_toast("灵宠等级已达 100 上限！")
                    return
                self.st["gold"] -= 1200
                self.st["pets"][k]["lv"] += 2
                self.st["pets"][k]["exp"] = 0
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.show_pets_v4(k, 0)

            self.pbtn(676, 490, 180, 38, "已设为出战" if self.st.get("active_pet") == sel else "设为出战",
                      set_active if self.st.get("active_pet") != sel else None, size=11, accent=GREEN, disabled=(self.st.get("active_pet") == sel))
            self.pbtn(868, 490, 180, 38, "喂食仙粮 (+25 亲密)", feed_pet, size=11, accent=GOLD)
            self.pbtn(1060, 490, 178, 38, "灵兽训练 (Lv+2)", train_pet, size=11, accent=BLUE)

            if stg < 4:
                echecks = self.pet_evo_checks(sel)
                for j, (lbl_c, ok_c) in enumerate(echecks[:5]):
                    cx = 676 + (j % 3) * 188
                    cy = 542 + (j // 3) * 22
                    _txt(self, cx, cy, ("√ " if ok_c else "× ") + lbl_c[:16], size=9, color=GREEN if ok_c else RED)
                unmet_e = sum(1 for _, ok in echecks if not ok)
                next_nm = pinfo.get("stage_names", ["", ""])[stg]
                def do_evo(k=sel):
                    if not self.evolve_pet(k):
                        return
                    # 进化也加一场试炼守护（第 3、4 阶需战斗试炼才圆满）——evolve_pet 已扣资源并升阶，
                    # 这里改为先弹试炼再扣资源的严格版本见下方
                def do_evo_trial(k=sel):
                    checks_e = self.pet_evo_checks(k)
                    if not all(ok for _, ok in checks_e):
                        self.show_toast("进化条件未全部达成：\n\n" + "\n".join("· " + m for m, ok in checks_e if not ok), 640, 220)
                        return
                    pk_info = D.PETS[k]
                    nst = self.st["pets"][k]["stage"] + 1
                    cost = pk_info["evo_cost"][nst - 1]

                    def on_pass():
                        ps2 = self.st["pets"][k]
                        if ps2["stage"] >= 4:
                            return
                        if self.st["gold"] < cost["gold"] or self.st["crystals"] < cost["crystal"]:
                            self.show_toast("进化资源不足，进化中止。")
                            return
                        self.st["gold"] -= cost["gold"]
                        self.st["crystals"] -= cost["crystal"]
                        ps2["stage"] += 1
                        ps2["bond"] += 10
                        self.stats = C.player_stats_v3(self.st)
                        self.save_state()
                        self.sound.play("win")
                        self.burst_particles(640, 360, ac, 100, 360)
                        self.add_ring(640, 360, GOLD, 280, 0.85, points=12)
                        self.show_toast(f"◆ 灵兽蜕凡进化！晋升第 {ps2['stage']} 阶【{pk_info['stage_names'][ps2['stage'] - 1]}】！", 640, 220)
                        self.show_pets_v4(k, page)

                    cats = pk_info.get("trial", {}).get("cats", ["基础语法与运算"])
                    self.start_trial(f"四阶神形进化试炼 · 冲击第 {nst} 阶",
                                     {"cats": cats, "count": 6 + nst, "time": 26}, on_pass)

                self.pbtn(676, 600, 562, 48, f"◆ 进化至第 {stg + 1} 阶【{next_nm[:12]}】（缺 {unmet_e} 项）",
                          do_evo_trial, size=13, accent=ac)
            else:
                self.pbtn(676, 600, 562, 48, "◆ 四阶神形圆满 · 至高神兽", None, size=13, accent=GOLD, disabled=True)

        # 底部额外提示
        _txt(self, 676, 666, "提示：助战耗灵力15飞身扑击；3阶以上额外回血，4阶爆发神技。", size=10, color=MUTED)
        self.pbtn(24, 748, 160, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)
        self.pbtn(196, 748, 160, 32, "坐骑灵苑 →", self.show_mounts_v4, size=11, accent=BLUE)

    LegendGame.show_pets_v4 = show_pets_v4

    def show_mounts_v4(self, page=0, sel=None):
        self.screen = "mounts_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map26" if "map26_bg" in self.manifest else "map1", "map1")
        self.top_bar("坐骑灵苑 · 十六神骏驰骋山海", self.show_home_v4)

        ms = list(D.MOUNTS)
        per_page = 4
        pages = max(1, (len(ms) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        ids = [m["id"] for m in ms]
        if sel not in ids:
            sel = ids[page * per_page]
        if ids.index(sel) // per_page != page:
            page = ids.index(sel) // per_page

        for i, m in enumerate(ms[page * per_page:(page + 1) * per_page]):
            mid = m["id"]
            owned = bool(self.st.get("mounts", {}).get(str(mid)))
            riding = str(self.st.get("active_mount")) == str(mid)
            sub = (f"骑乘中 ◆ · 攻+{m['atk']} 防+{m['df']}" if riding else
                   (f"已驯服 · 攻+{m['atk']} 防+{m['df']}" if owned else f"未驯服 · 需 Lv.{m['unlock']['lv']} 与领主试炼"))
            ik = _mount_art_key(self, m)
            l1 = f"攻+{m['atk']}  防+{m['df']}  生命+{m['hp']}"
            l2 = ("骑乘中 ◆" if riding else ("已驯服 · 可骑乘" if owned else f"未驯服 · 需 Lv.{m['unlock']['lv']}")) if not riding else ("骑乘中 ◆" if riding else "")
            if riding:
                l2 = "骑乘中 ◆ 正在加成"
            x = 22 + (i % 2) * 316
            y = 76 + (i // 2) * 296
            _dex_card(self, x, y, 306, 284, ik, m["name"], [l1, l2],
                      (mid == sel), GOLD, lambda mid=mid: self.show_mounts_v4(page, mid))

        _pager(self, page, len(ms), per_page, lambda p: self.show_mounts_v4(p, ids[p * per_page]), y=684, x_center=328)

        # 右侧详情
        m = next((x for x in ms if x["id"] == sel), ms[0])
        mid = m["id"]
        u = m["unlock"]
        owned = bool(self.st.get("mounts", {}).get(str(mid)))
        riding = str(self.st.get("active_mount")) == str(mid)
        self.panel(654, 74, 604, 638, kind="card", accent="#E8B878", alpha=240)
        _txt(self, 676, 88, f"◆ {m['name']}", size=25, color="#FFE2AE", style="serif")
        _para(self, 676, 126, m.get("sub") or m.get("desc_seg", ""), max_units=48, size=12, color=MUTED, lh=18, max_lines=2)

        # 地面阴影 + 坐骑贴地立绘（anchor=s 不漂浮）
        self.canvas.create_oval(694, 446, 924, 478, fill="#0E1626", outline="#C99E5F", width=1, tags=("ui",))
        ik = _mount_art_key(self, m)
        if ik:
            _thumb(self, ik, 260, 218, 810, 462, anchor="s")
        rows = [
            f"生命 +{m['hp']}  攻击 +{m['atk']}  防御 +{m['df']}",
            f"坐骑护盾 +{m.get('shield', 0)}  暴击 +{m.get('crit', 0)}%  金币加成 +{m.get('gold_pct', 0)}%",
        ]
        for i, r in enumerate(rows):
            _txt(self, 948, 266 + i * 26, r, size=11, color=IVORY)
        _para(self, 948, 322, "骑乘加成直接计入 stats_v4 面板属性，主页与战斗内坐骑立绘同步显示。", max_units=15, size=10, color=MUTED, lh=15, max_lines=4)

        self.canvas.create_line(676, 488, 1236, 488, fill=GOLD_D, width=1, tags=("ui",))

        if owned:
            def toggle_ride(mid=mid):
                if str(self.st.get("active_mount")) == str(mid):
                    self.st["active_mount"] = None
                else:
                    self.st["active_mount"] = str(mid)
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.sound.play("ok")
                self.show_mounts_v4(page, mid)

            self.pbtn(676, 560, 562, 56, "卸下坐骑（步行）" if riding else "骑乘此坐骑 ◆", toggle_ride,
                      size=15, accent=GOLD if not riding else BLUE)
        else:
            cr, cs = map(int, str(u.get("clear", "2-3")).split("-"))
            rname = V4.region_name_v4(cr)
            conds = [
                (f"等级 ≥ {u['lv']}（现 {self.st['level']}）", self.st["level"] >= u["lv"]),
                (f"最大连击 ≥ {u.get('max_combo', 5)}（现 {self.st.get('max_combo', 0)}）", self.st.get("max_combo", 0) >= u.get("max_combo", 5)),
                (f"金币 ≥ {u['gold']}（现 {self.st['gold']}）", self.st["gold"] >= u["gold"]),
                (f"晶石 ≥ {u['crystal']}（现 {self.st['crystals']}）", self.st["crystals"] >= u["crystal"]),
                (f"通关{rname}第 {cs} 关", f"{cr}-{cs}" in self.st.get("cleared", [])),
            ]
            for j, (lbl_c, ok_c) in enumerate(conds):
                cx = 676 + (j % 2) * 284
                cy = 496 + (j // 2) * 22
                _txt(self, cx, cy, ("√ " if ok_c else "× ") + lbl_c[:24], size=10, color=GREEN if ok_c else RED)
            unmet = sum(1 for _, ok in conds if not ok)

            def do_mount_trial(m=m, u=u):
                checks_now = []
                u2 = m["unlock"]
                cr2, cs2 = map(int, str(u2.get("clear", "2-3")).split("-"))
                ok_all = (self.st["level"] >= u2["lv"] and self.st.get("max_combo", 0) >= u2.get("max_combo", 5)
                          and self.st["gold"] >= u2["gold"] and self.st["crystals"] >= u2["crystal"]
                          and f"{cr2}-{cs2}" in self.st.get("cleared", []))
                if not ok_all:
                    self.show_toast("坐骑驯服条件严苛，请先在主界面或任务中达成全部条件！", 640, 220)
                    return

                def on_pass():
                    uu = m["unlock"]
                    self.st["gold"] -= uu["gold"]
                    self.st["crystals"] = max(0, self.st["crystals"] - uu["crystal"])
                    self.st.setdefault("mounts", {})[str(m["id"])] = True
                    self.st["active_mount"] = str(m["id"])
                    self.stats = C.player_stats_v3(self.st)
                    self.save_state()
                    self.sound.play("win")
                    self.burst_particles(640, 360, "#FFD28A", 100, 360)
                    self.show_toast(f"◆ 驯服成功！【{m['name']}】已成为你的专属坐骑并自动骑乘！", 640, 220)
                    self.show_mounts_v4(page, m["id"])

                tr = m.get("trial", {"cats": ["基础语法与运算"], "count": 7, "time": 28})
                self.start_trial(f"神骏驯服试炼 · {m['name']}", {"cats": tr["cats"], "count": tr["count"], "time": tr.get("time", 28)}, on_pass)

            self.pbtn(676, 582, 562, 46, f"开启驯服试炼（缺 {unmet} 项条件）", do_mount_trial, size=13, accent=GOLD)

        self.pbtn(24, 748, 160, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)
        self.pbtn(196, 748, 160, 32, "灵宠进化殿 →", self.show_pets_v4, size=11, accent=BLUE)

    LegendGame.show_mounts_v4 = show_mounts_v4

    # 旧神宠圣殿入口直接进 V4 大厅（界面更完整且兼容 15 宠 / 16 坐骑）
    def show_pets_mounts_v4(self, tab="pets"):
        if tab == "mounts":
            self.show_mounts_v4(0, None)
        else:
            self.show_pets_v4(self.st.get("active_pet") or "fire", 0)

    LegendGame.show_pets_mounts = show_pets_mounts_v4

    # ==================================================================
    # 十、主角九形态神姿 + 自由/自动属性加点
    # ==================================================================
    def show_hero_v4(self, tab="forms", sel_form=1):
        self.screen = "hero_v4"
        self.timeline = []
        self.clear_screen()
        _bg(self, "map48" if "map48_bg" in self.manifest else "map1", "map1")
        s = self.st
        self.top_bar("主角神姿 · 九重形态与属性分配", self.show_home_v4)

        self.pbtn(24, 66, 220, 36, "◆ 九重形态神姿", lambda: self.show_hero_v4("forms", s.get("hero_form", 1)),
                  size=12, accent=GOLD, selected=(tab == "forms"))
        self.pbtn(256, 66, 220, 36, "◆ 属性加点（自动/手动）", lambda: self.show_hero_v4("stats", 1),
                  size=12, accent=BLUE, selected=(tab == "stats"))
        self.pbtn(488, 66, 210, 36, "时装衣橱（17 套）", lambda: self.show_armory_v4("skin", 0, None),
                  size=12, accent=PURPLE)

        if tab == "forms":
            forms = V4.HERO_FORM_V4
            sel_form = max(1, min(9, int(sel_form or 1)))
            for i, f in enumerate(forms):
                fid = f["id"]
                col, row = i % 3, i // 3
                x, y = 22 + col * 272, 114 + row * 198
                unlocked = g.hero_form_unlocked(s, fid)
                cur = (s.get("hero_form", 1) == fid)
                ac = GOLD if cur else ("#8CE8B2" if unlocked else "#6A7B9E")
                self.panel(x, y, 260, 186, kind="card", accent=ac, alpha=236)
                _thumb(self, f"{f['key']}_show" if f"{f['key']}_show" in self.manifest else f"{f['key']}_battle",
                       86, 106, x + 10, y + 12, anchor="nw")
                _txt(self, x + 102, y + 12, f"{fid}阶", size=12, color=ac)
                _para(self, x + 102, y + 32, f["name"], max_units=9, size=13, color="#F6E7BD", lh=18, max_lines=2)
                _txt(self, x + 102, y + 74, f"攻+{f['bonus_atk']}", size=10, color=GOLD)
                _txt(self, x + 102, y + 92, f"防+{f['bonus_df']}", size=10, color=GOLD)
                st_txt = "当前形态 √" if cur else ("可切换" if unlocked else f"Lv.{f['need_lv']}")
                self.pbtn(x + 12, y + 136, 236, 38, st_txt,
                          lambda fid=fid: self.show_hero_v4("forms", fid), size=11, accent=ac, selected=cur)

            # 右侧预览
            hf = forms[sel_form - 1]
            self.panel(844, 114, 414, 584, kind="card", accent=GOLD, alpha=240)
            _txt(self, 1051, 126, f"{sel_form} 阶 · {hf['name']}", size=20, color="#F6E7BD", style="serif", anchor="n")
            self.canvas.create_oval(936, 474, 1166, 504, fill="#0E1728", outline=GOLD_D, width=1, tags=("ui",))
            pk = f"{hf['key']}_battle"
            if pk in self.manifest:
                ph = self.thumb_tk(pk, 340, 312)
                self.canvas.create_image(1051, 492, image=ph, anchor="s", tags=("ui",))
            _txt(self, 1051, 514, f"生命 +{hf['bonus_hp']} · 攻击 +{hf['bonus_atk']} · 防御 +{hf['bonus_df']}", size=12, color=GOLD, anchor="n")
            _para(self, 872, 542, hf["desc"], max_units=34, size=11, color=TEXT, lh=17, max_lines=2)
            _para(self, 872, 586, f"解锁条件：等级 ≥ {hf['need_lv']}（现 {s['level']}）且累计答对 ≥ {hf['need_correct']} 题（现 {s.get('total_correct', 0)}）",
                  max_units=40, size=10, color=MUTED, lh=16, max_lines=2)
            unlocked = g.hero_form_unlocked(s, sel_form)
            is_cur = (s.get("hero_form", 1) == sel_form)
            def apply_form(fid=sel_form):
                if not g.hero_form_unlocked(self.st, fid):
                    self.show_toast("形态尚未解锁！请提升等级与累计答题正确数。")
                    return
                self.st["hero_form"] = fid
                self.st["active_skin"] = "default"
                if fid not in self.st.get("form_v4_unlocked", []):
                    self.st.setdefault("form_v4_unlocked", []).append(fid)
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.sound.play("win")
                self.show_toast(f"◆ 已化身为第 {fid} 阶形态【{V4.HERO_FORM_V4[fid - 1]['name']}】！（已卸下时装以展示本体神姿）", 640, 220)
                self.show_hero_v4("forms", fid)
            if is_cur:
                self.pbtn(872, 646, 358, 40, "当前形态使用中", None, size=12, accent=GREEN, disabled=True)
            else:
                self.pbtn(872, 646, 358, 40, "◆ 解锁并切换此形态" if unlocked else "未满足解锁条件（点击查看缺项）",
                          apply_form, size=12, accent=GOLD if unlocked else "#7C8AA8")
        else:
            # 属性加点面板
            self.panel(24, 114, 596, 584, kind="card", accent=BLUE, alpha=240)
            st_v = C.player_stats_v3(s)
            _txt(self, 48, 130, "自由分配属性点 · 每次升级 +3 点", size=20, color="#DCEBFF", style="serif")
            _txt(self, 48, 166, f"当前剩余可分配点数：{s.get('stat_points', 0)}  |  自动分配开关：{'已开启 ◆' if s.get('auto_alloc') else '未开启'}",
                 size=13, color=GOLD)

            alloc_rows = [
                ("bonus_atk", "力量 · 攻击向", "每 1 点永久提升攻击力 +4.5"),
                ("bonus_hp", "体魄 · 生存向", "每 1 点永久提升最大生命 +18"),
                ("bonus_df", "坚韧 · 护甲向", "每 1 点永久提升防御力 +4.5"),
            ]

            def alloc_add(field, n):
                av = self.st.get("stat_points", 0)
                take = min(av, n)
                if take <= 0:
                    self.show_toast("没有可分配的属性点！升级或重置加点后再试。", 640, 220)
                    return
                self.st["stat_points"] = av - take
                self.st[field] = self.st.get(field, 0) + take
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.sound.play("ok")
                self.show_hero_v4("stats", 1)

            yy = 210
            for fld, title, desc in alloc_rows:
                self.panel(44, yy, 556, 94, kind="card", accent=BLUE, alpha=220)
                _txt(self, 62, yy + 10, f"{title}  ·  已投入 {s.get(fld, 0)} 点", size=15, color="#F6E7BD", style="serif")
                _txt(self, 62, yy + 36, desc, size=11, color=MUTED)
                self.pbtn(442, yy + 20, 66, 52, "+1", lambda f=fld: alloc_add(f, 1), size=13, accent=BLUE)
                self.pbtn(516, yy + 20, 68, 52, "+10", lambda f=fld: alloc_add(f, 10), size=13, accent=BLUE)
                yy += 106

            def auto_alloc_now():
                pts = self.st.get("stat_points", 0)
                if pts <= 0:
                    self.show_toast("当前没有剩余属性点可分配。", 640, 220)
                    return
                w0 = C.WEAPON_MAP.get(self.st.get("equipped_weapon"), {})
                ratios = (0.5, 0.3, 0.2) if w0.get("style") == "ranged" else (0.45, 0.3, 0.25)
                ba = max(1, int(round(pts * ratios[0])))
                bh = max(1, int(round(pts * ratios[1])))
                bd = max(0, pts - ba - bh)
                self.st["bonus_atk"] = self.st.get("bonus_atk", 0) + ba
                self.st["bonus_hp"] = self.st.get("bonus_hp", 0) + bh
                self.st["bonus_df"] = self.st.get("bonus_df", 0) + bd
                self.st["stat_points"] = 0
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.sound.play("win")
                self.show_toast(f"已自动分配 {pts} 点：力量 +{ba}、体魄 +{bh}、坚韧 +{bd}！", 640, 220)
                self.show_hero_v4("stats", 1)

            def toggle_auto():
                self.st["auto_alloc"] = not self.st.get("auto_alloc")
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.show_hero_v4("stats", 1)

            def reset_alloc():
                total = s.get("bonus_atk", 0) + s.get("bonus_hp", 0) + s.get("bonus_df", 0)
                if total <= 0:
                    self.show_toast("当前没有已投入的加点。")
                    return
                self.st["stat_points"] = self.st.get("stat_points", 0) + total
                self.st["bonus_atk"] = self.st["bonus_hp"] = self.st["bonus_df"] = 0
                self.st["auto_alloc"] = False
                self.stats = C.player_stats_v3(self.st)
                self.save_state()
                self.show_hero_v4("stats", 1)

            self.pbtn(44, 536, 176, 44, "立即智能分配全部", auto_alloc_now, size=11, accent=GOLD)
            self.pbtn(232, 536, 176, 44, "自动加点：开" if s.get("auto_alloc") else "自动加点：关", toggle_auto,
                      size=11, accent=GREEN if s.get("auto_alloc") else "#8A9BB8")
            self.pbtn(420, 536, 180, 44, "重置全部已投加点", reset_alloc, size=11, accent=RED)
            _para(self, 48, 594, "开启“自动加点”后，今后每次升级获得的属性点将在属性刷新时按武器近战/远程倾向自动投入，无需手动点按。", max_units=50, size=11, color=MUTED, lh=17, max_lines=3)

            # 右侧全属性总览
            self.panel(642, 114, 616, 584, kind="card", accent=GOLD, alpha=238)
            _txt(self, 668, 132, "当前角色面板属性总览（含装备/天赋/形态/坐骑）", size=18, color="#F6E7BD", style="serif")
            p_rows = [
                ("等级", f"Lv.{s['level']}（经验 {s.get('exp', 0)}/{C.exp_needed_v3(s['level'])}）"),
                ("最大生命", f"{st_v['max_hp']}"), ("最大灵力", f"{st_v.get('max_mp', 100)}"),
                ("攻击力", f"{st_v['atk']}"), ("防御力", f"{st_v['df']}"),
                ("暴击率", f"{st_v['crit']}%"), ("暴击伤害", f"{st_v.get('crit_dmg', 150)}%"),
                ("攻击速度", f"{st_v.get('speed', 100)}"), ("攻击附魔强度", f"{st_v.get('enchant', st_v.get('ench', 0))}"),
                ("生命偷取", f"{st_v.get('lifesteal', 0) * 100:.1f}%"), ("每回合回复", f"{st_v.get('regen', 0)}"),
                ("初始护盾", f"{st_v.get('shield_start', 0)}"), ("金币获取加成", f"+{st_v.get('gold_pct', 0)}%"),
            ]
            for i, (k, v) in enumerate(p_rows):
                cx = 672 + (i % 2) * 290
                cy = 182 + (i // 2) * 38
                self.canvas.create_rectangle(cx, cy, cx + 270, cy + 30, fill="#101A2E", outline="#34486E", width=1, tags=("ui",))
                _txt(self, cx + 12, cy + 7, k, size=12, color=MUTED)
                _txt(self, cx + 256, cy + 7, str(v), size=12, color=IVORY, anchor="ne")

        self.pbtn(24, 744, 160, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)

    LegendGame.show_hero_v4 = show_hero_v4

    # ==================================================================
    # 十一、秘宝背包与商城（41 道具图标原画）
    # ==================================================================
    def _use_bag_item(self, key):
        s = self.st
        bag = s.get("potion_bag", {})
        if bag.get(key, 0) <= 0:
            self.show_toast("背包中没有这件秘宝！")
            return
        item = next((x for x in V4.ITEM_41_EFFECTS if x["key"] == key), None)
        if not item:
            return
        bag[key] -= 1
        eff, val = item["effect"], item["val"]
        ep = s.setdefault("elixir_perma", {"hp": 0, "atk": 0, "df": 0, "crit": 0, "speed": 0})
        if eff == "hp":
            ep["hp"] = ep.get("hp", 0) + val
        elif eff == "atk":
            ep["atk"] = ep.get("atk", 0) + val
        elif eff == "df":
            ep["df"] = ep.get("df", 0) + val
        elif eff == "exp":
            self.gain_exp(val)
        elif eff == "gold":
            s["gold"] = s.get("gold", 0) + val
        elif eff == "crystal":
            s["crystals"] = s.get("crystals", 0) + val
        elif eff == "crit_speed":
            ep["crit"] = ep.get("crit", 0) + 1
            ep["speed"] = ep.get("speed", 0) + 3
        self.stats = C.player_stats_v3(self.st)
        self.save_state()
        self.sound.play("ok")
        self.burst_particles(1050, 260, GOLD, 35, 180)
        self.show_toast(f"◆ 已使用【{item['name']}】：{item['desc']}！", 640, 220)
        self.show_bag_v4(getattr(self, "_bag_v4_page", 0), key)

    LegendGame._use_bag_item = _use_bag_item

    def show_bag_v4(self, page=0, sel="ico4_01"):
        self.screen = "bag_v4"
        self._bag_v4_page = page
        self.timeline = []
        self.clear_screen()
        _bg(self, "map28" if "map28_bg" in self.manifest else "map1", "map1")
        self.top_bar("秘宝背包与炼金商城 · 四十一秘药宝匣", self.show_home_v4)
        s = self.st
        items = V4.ITEM_41_EFFECTS
        per_page = 6
        pages = max(1, (len(items) + per_page - 1) // per_page)
        page = max(0, min(pages - 1, page))
        keys = [x["key"] for x in items]
        if sel not in keys:
            sel = items[page * per_page]["key"]
        if keys.index(sel) // per_page != page:
            page = keys.index(sel) // per_page

        for i, it in enumerate(items[page * per_page:(page + 1) * per_page]):
            k = it["key"]
            cnt = s.get("potion_bag", {}).get(k, 0)
            ik = f"{k}_lg" if f"{k}_lg" in self.manifest else k
            sub = f"持有 {cnt} 件 · {it['desc'][:18]}"
            x = 22 + (i % 2) * 406
            y = 76 + (i // 2) * 198
            self.pbtn(x, y, 392, 184, it["name"][:14], lambda k=k: self.show_bag_v4(page, k),
                      sub=sub, icon_key=ik, size=13, accent=GOLD if k == sel else "#7FA6D9", selected=(k == sel))

        _pager(self, page, len(items), per_page, lambda p: self.show_bag_v4(p, items[p * per_page]["key"]), y=684, x_center=414)

        # 右侧详情
        it = next((x for x in items if x["key"] == sel), items[0])
        cnt = s.get("potion_bag", {}).get(it["key"], 0)
        ik = f"{it['key']}_lg" if f"{it['key']}_lg" in self.manifest else it["key"]
        self.panel(846, 74, 412, 638, kind="card", accent=GOLD, alpha=240)
        _txt(self, 1052, 92, it["name"], size=24, color="#F6E7BD", style="serif", anchor="n")
        self.canvas.create_oval(952, 126, 1152, 326, fill="#0F182B", outline=GOLD_D, width=1, tags=("ui",))
        _thumb(self, ik, 190, 190, 1052, 226, anchor="center")
        _txt(self, 1052, 336, f"当前持有：{cnt} 件   |   金币单价：{it['price']}  |   你的金币：{s.get('gold', 0)}",
             size=11, color=GOLD, anchor="n")
        self.panel(868, 368, 368, 64, kind="card", accent=GREEN, alpha=220)
        _para(self, 882, 378, "效果：" + it["desc"], max_units=32, size=12, color=GREEN, lh=19, max_lines=2)
        _para(self, 870, 446, it.get("full", it["name"]), max_units=34, size=11, color=MUTED, lh=17, max_lines=4)
        _para(self, 870, 516, "获取途径：在商城用金币购买，或击败怪物与领主时随机掉落宝匣秘药。秘药提供的生命/攻击/防御加成为永久加成。", max_units=34, size=10, color=TEXT, lh=16, max_lines=4)

        def buy_it(key=it["key"], price=it["price"]):
            if self.st["gold"] < price:
                self.show_toast(f"金币不足 {price}，去刷怪或答题赚金币吧！", 640, 220)
                return
            self.st["gold"] -= price
            bag = self.st.setdefault("potion_bag", {})
            bag[key] = bag.get(key, 0) + 1
            self.save_state()
            self.sound.play("ok")
            self.show_toast(f"购买成功！获得【{it['name']}】×1", 640, 220)
            self.show_bag_v4(page, key)

        self.pbtn(870, 594, 364, 44, f"商城购买（金币 {it['price']}）", buy_it, size=13, accent=GOLD)
        self.pbtn(870, 648, 364, 44, "立即服用 / 开启一件",
                  lambda: self._use_bag_item(it["key"]), size=13, accent=GREEN, disabled=(cnt <= 0))

        self.pbtn(24, 744, 160, 32, "返回神殿总览", self.show_home_v4, size=11, accent=GOLD_D)

    LegendGame.show_bag_v4 = show_bag_v4

    # ==================================================================
    # 十二、包装 __init__ 与主页入口，开场弹出作者署名页
    # ==================================================================
    orig_init_v3 = LegendGame.__init__

    def init_v4(self, root, *args, **kwargs):
        orig_init_v3(self, root, *args, **kwargs)
        V4.ensure_state_v4(self.st)
        self.stats = C.player_stats_v3(self.st)
        try:
            self.root.bind("<Escape>", lambda e: (self.show_home_v4() if str(self.screen).endswith("_v4") else None))
        except Exception:
            pass
        self.show_splash()

    LegendGame.__init__ = init_v4

    # 主页左下或右下确保可进入扩展神殿（静态 v3_screens 已带 show_home_v4 按钮，若未显示也兜底注入按钮）
    orig_show_home = LegendGame.show_home

    def show_home_v4_entry(self, *args, **kwargs):
        res = orig_show_home(self, *args, **kwargs)
        return res

    LegendGame.show_home = show_home_v4_entry
    return True

