# -*- coding: utf-8 -*-
"""
V3 非战斗主界面：主页、15 图世界地图、十系技能树、四槽装备与时装工坊、属性面板、帮助页。
"""
import io
import math
import random
import time
import tkinter as tk
from PIL import Image, ImageDraw, ImageFilter

import v3_content as C
from v3_render import get_font, lerp, rgb


def fit_lines(text, max_chars):
    """按字符数近似折行（兼顾中英文宽度）。"""
    out = []
    cur = ""
    wsum = 0.0
    for ch in str(text):
        w = 1.0 if ord(ch) > 255 else 0.55
        if wsum + w > max_chars and cur:
            out.append(cur)
            cur = ch
            wsum = w
        else:
            cur += ch
            wsum += w
    if cur:
        out.append(cur)
    return out


def _draw_wrapped_pil(d, text, x, y, max_w, font, fill, line_h, max_lines=2):
    lines, cur = [], ""
    for ch in str(text):
        test = cur + ch
        if d.textlength(test, font=font) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur = test
    if cur:
        lines.append(cur)
    for i, ln in enumerate(lines[:max_lines]):
        if i == max_lines - 1 and len(lines) > max_lines:
            ln = ln[:-1] + "…"
        d.text((x, y + i * line_h), ln, font=font, fill=fill)
    return min(len(lines), max_lines) * line_h


def photo_from_pil(im):
    import base64
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return tk.PhotoImage(data=buf.getvalue())


class ScreensMixin:
    """要绑定到 LegendGame 的方法集合。"""

    # ==================================================================
    # 一、主页（活体展示台 + 12 张原画大卡入口）
    # ==================================================================
    def show_home(self):
        self.screen = "home"
        self.clear_screen()
        # 背景按当前时装或主菜单轮换的美丽地图
        bg_choice = {"wood": "map1", "fire": "map2", "dark": "map5", "light": "map6"}.get(
            self.st.get("active_skin"), ["map14", "map10", "map9", "map15"][int((time.monotonic() - self.start_time) // 18) % 4])
        self.set_bg(bg_choice)
        c = self.canvas
        # 半透明深色托底，让角色和标题突出（放在 bg 层，位于底图之上、立绘之下）
        ov = self._home_overlay_photo()
        c.create_image(0, 0, image=ov, anchor="nw", tags=("bg",))

        # 左侧角色展示台面板（放在 bg 层）
        self.panel(18, 106, 434, 680, kind="card", accent="#E5C37E", alpha=175, tags=("bg",))

        # 顶部标题（思源宋体渐变描边金字）
        self.ptext(478, 18, "Python 试炼录", size=44, style="serif", color="#FFE8A8",
                   grad=("#FFF8DC", "#E6B24C"), stroke=0, glow=None)
        self.ptext(482, 88, "全国计算机二级 Python 备考   ·   作者：张致远", size=12, color="#CFE0FF")

        # 右上资源条
        s = self.st
        self.panel(904, 20, 356, 74, kind="banner", accent="#C9A45C", alpha=225)
        self.text(922, 30, f"Lv.{s['level']}  {s['name']}", size=15, color="#FFE08A", bold=True)
        self.text(922, 60, f"金币 {s['gold']}   晶石 {s['crystals']}", size=11, color="#D5E3FF", bold=True)
        self.pbtn(1158, 33, 90, 46, "音效" + ("开" if self.sound.enabled else "关"), self.toggle_sound, size=11)

        # 经验条（顶部横幅下方）
        exp = s["exp"]
        exp_max = C.exp_needed_v3(s["level"])
        self._bar(480, 112, 410, 12, min(1.0, exp / max(1, exp_max)), "#7C5B1A", "#FFD25E", tags=("ui",))
        self.text(898, 108, f"EXP {exp}/{exp_max}", size=10, color="#FFE7A3", bold=True)
        self.text(1254, 108, f"题库 {len(self.bank):,} 题", size=10, color="#9FD8FF", anchor="ne", bold=True)

        # 左下角名牌与快捷换装按钮
        skin = C.SKINS_V3.get(s.get("active_skin", "default"), C.SKINS_V3["default"])
        st_stats = self.stats
        self.text(36, 642, f"当前时装：{skin['name']}", size=13, color="#FFE6A3", bold=True)
        self.text(36, 668, f"武器：{st_stats['wpn']['name']}（{st_stats['wpn']['wtype']}）", size=11, color="#D4E2FF")
        sets = sorted(st_stats.get("active_sets", []))
        set_txt = "  ".join(C.ARMOR_SETS[x]["name"] for x in sets) if sets else "尚未激活套装（穿戴同套 3 件自动激活）"
        self.text(36, 692, "套装：" + set_txt[:28], size=10, color="#9FE8B8" if sets else "#B7C5E2")
        self.pbtn(34, 722, 122, 48, "切换时装", self.cycle_skin, sub=f"{len(s['skins'])}/{len(C.SKINS_V3)} 已拥有", size=11)
        self.pbtn(164, 722, 122, 48, "装备工坊", lambda: self.show_equip("weapon"), size=11)
        self.pbtn(294, 722, 140, 48, "◆ 扩展神殿", lambda: self.show_home_v4(), sub="天赋/觉醒/形态/秘药", size=11, accent="#FFD98E")

        # 右侧 12 张 AI 原画入口大卡（4×3）
        cards = [
            ("出征世界", "48 大秘境 · 140+魔物", "map14_thumb", "#FF7A66", lambda: self.show_map()),
            ("十系神格", "400 技能 · 神格进化", "summon_fire", "#FF9D42", lambda: self.show_skills_v4(getattr(self, "skill_school", "fire"), 0, 0)),
            ("装备工坊", "90 神兵 · 60 防具 · 17 时装", "itm_scythe_lg", "#E5C37E", lambda: self.show_armory_v4("weapon", 0, None)),
            ("属性加点", "战力面板与自动加点", "itm_hammer_lg", "#8ED8FF", lambda: self.show_stats_panel()),
            ("自由刷题", "5.6 万题库逐题精讲", "mon_b6_thumb", "#7CE8A8", lambda: self.show_practice_menu()),
            ("宠物圣殿", "15 灵宠 × 4 阶进化", self._pet_icon_key(), "#FF9BC4", lambda: self.show_pets_mounts("pets")),
            ("坐骑圣殿", "16 神骏 · 驯服试炼", self._mount_icon_key(), "#9CCBFF", lambda: self.show_pets_mounts("mounts")),
            ("错题修炼", f"错题本 {len(self.wrong_book)} 题待攻克", "mon_d5_thumb", "#C88BFF", lambda: self.show_wrongbook_menu()),
            ("二级模拟考", "40 题全真官方规则", "mon_a1_thumb", "#FFD25E", lambda: self.show_exam_intro()),
            ("编程判题", "本地运行真实代码", "itm_gun_lg", "#7EF9E1", lambda: self.show_coding()),
            ("动态画卷", "立绘剧场与精彩回放", "hero3_show", "#FF6FA5", lambda: self.show_cinema()),
            ("冒险指南", "规则说明 / 重开存档", "summon_light", "#B5FF3D", lambda: self.show_help_v3()),
        ]
        for i, (title, sub, ik, acc, cmd) in enumerate(cards):
            col, row = i % 4, i // 4
            x, y = 470 + col * 198, 136 + row * 214
            self._menu_art_card(x, y, 186, 202, title, sub, ik, acc, cmd)

        # 底部数据条（题库规模与击败统计）
        st = self.st
        kills = sum(st.get("boss_kills_by_rank", {}).values()) + st.get("hunt_kills", 0)
        self.text(484, 772, f"累计击杀 {kills}  |  已通关 {len(st['cleared'])} 个关卡  |  鼠标移到角色身上或点击角色有惊喜互动",
                  size=10, color="#D5E3FF")

        # 主动初始化部分动态立绘，保证第一帧截图也完整
        self.draw_home_stage_dynamic(0.0)

    def _pet_icon_key(self):
        ap = self.st.get("active_pet")
        if ap and self.st.get("pets", {}).get(ap, {}).get("owned"):
            stage = self.st["pets"][ap]["stage"]
            for cand in (f"pet_{ap}_{stage}_show", f"pet_{ap}_{stage}", f"pet_{ap}_1_show"):
                if cand in self.manifest:
                    return cand
        return "pet_fire_1"

    def _mount_icon_key(self):
        am = self.st.get("active_mount")
        if am and (self.st.get("mounts", {}).get(str(am)) or self.st.get("mounts", {}).get(am)):
            for cand in (f"mount{am}_show", f"mount{am}_battle"):
                if cand in self.manifest:
                    return cand
        return "mount1_show"

    def _home_overlay_photo(self):
        if hasattr(self, "_home_ov_cache"):
            return self._home_ov_cache
        W, H = 1280, 800
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for y in range(H):
            # 上半较亮展示原画风景，下半加深托底
            a = int(55 + max(0, (y - 120) / 680) * 145)
            d.line([(0, y), (W, y)], fill=(8, 13, 26, a))
        # 左侧角色舞台背光压暗边缘
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rectangle([0, 0, 460, H], fill=(10, 18, 36, 65))
        im.alpha_composite(ov)
        ph = photo_from_pil(im)
        self._home_ov_cache = ph
        return ph

    def _floor_ring_photo(self):
        ck = ("floor_ring",)
        ph = self.ui.tk_cache.get(ck)
        if ph is None:
            src = self.pil_src("vfx_magic_circle_ring")
            if src is None:
                return None
            im = src.resize((330, 112), Image.LANCZOS)
            ph = photo_from_pil(im)
            self.ui.tk_cache[ck] = ph
        return ph

    def _menu_art_card(self, x, y, w, h, title, sub, img_key, accent, cmd):
        """把原画缩略图 + 渐变暗罩 + 美术字标题合成一张卡片按钮。"""
        cache_key = ("mc", w, h, title, sub, img_key, accent)
        im = self.ui.pil_cache.get(cache_key)
        if im is None:
            scale = 2
            W, H = w * scale, h * scale
            canvas_im = Image.new("RGBA", (W + 12, H + 12), (0, 0, 0, 0))
            ox, oy = 6, 6
            r = 14 * scale
            mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=255)

            card_bg = Image.new("RGBA", (W, H), (20, 30, 52, 250))
            src = self.pil_src(img_key)
            if src is not None:
                art = src.copy()
                # 居中裁成 (w) x (h*0.63) 比例
                target_w, target_h = W, int(H * 0.64)
                ratio = max(target_w / art.width, target_h / art.height)
                art = art.resize((max(1, int(art.width * ratio)), max(1, int(art.height * ratio))), Image.LANCZOS)
                left = (art.width - target_w) // 2
                top = max(0, (art.height - target_h) // 3)
                art = art.crop((left, top, left + target_w, top + target_h)).convert("RGBA")
                # 如果是透明底立绘/图标，垫一张深色渐变底再贴
                bg_grad = Image.new("RGBA", (W, target_h))
                bgd = ImageDraw.Draw(bg_grad)
                acc_c = rgb(accent)
                for yy in range(target_h):
                    t = yy / max(1, target_h - 1)
                    bgd.line([(0, yy), (W, yy)], fill=lerp(tuple(int(v * 0.55) for v in acc_c), (14, 22, 38), t) + (255,))
                bg_grad.alpha_composite(art, ((W - art.width) // 2, (target_h - art.height) // 2))
                card_bg.paste(bg_grad, (0, 0))

            # 底部渐变过渡带
            overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            for yy in range(int(H * 0.42), H):
                t = (yy - int(H * 0.42)) / max(1, H - int(H * 0.42))
                a = int(min(252, t * 265))
                od.line([(0, yy), (W, yy)], fill=(12, 19, 34, a))
            card_bg.alpha_composite(overlay)

            d = ImageDraw.Draw(card_bg)
            f_title = get_font(17 * scale, "serif")
            f_sub = get_font(10 * scale, "sans")
            d.text((12 * scale, int(H * 0.71)), title, font=f_title, fill=(255, 236, 186, 255),
                   stroke_width=0)
            _draw_wrapped_pil(d, sub, 12 * scale, int(H * 0.71) + 27 * scale, W - 24 * scale,
                              f_sub, (210, 224, 250, 240), 14 * scale, max_lines=2)

            tmp = Image.new("RGBA", canvas_im.size, (0, 0, 0, 0))
            tmp.paste(card_bg, (ox, oy), mask)
            canvas_im = Image.alpha_composite(canvas_im, tmp)
            dc = ImageDraw.Draw(canvas_im)
            dc.rounded_rectangle([ox, oy, ox + W - 1, oy + H - 1], radius=r, outline=rgb(accent) + (220,), width=2 * scale)
            im = canvas_im.resize((w + 6, h + 6), Image.LANCZOS)
            self.ui.pil_cache[cache_key] = im

        ph = photo_from_pil(im)
        c = self.canvas
        item = c.create_image(x - 3, y - 3, image=ph, anchor="nw", tags=("ui",))
        self._ui_hold_photos.append(ph)
        c.tag_bind(item, "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
        c.tag_bind(item, "<Leave>", lambda e: self.canvas.configure(cursor="arrow"))
        c.tag_bind(item, "<Button-1>", lambda e: (self.sound.play("click"), cmd()))
        return item

    def draw_home_stage_dynamic(self, t):
        """主页动态立绘 V4：脚踏实地站姿（多站姿帧缓慢轮换 + 呼吸角摆，脚底锚定零上下漂浮）。"""
        s = self.st
        c = self.canvas
        cx, feet_y = 235, 584
        mx, my = getattr(self, "mouse_pos", (cx, feet_y))
        dx = max(-1.0, min(1.0, (mx - cx) / 280.0))
        hover_near = abs(mx - cx) < 180 and 140 < my < 640

        # 脚下固定地面法阵与椭圆线（y 坐标完全固定）
        if "vfx_magic_circle_ring" in self.manifest:
            ring_ph = self._floor_ring_photo()
            c.create_image(cx, feet_y - 6, image=ring_ph, anchor="center", tags=("dyn",))
        c.create_oval(cx - 112, feet_y - 22, cx + 112, feet_y - 2, outline="#D3BC8E", width=1, tags=("dyn",))

        # 坐骑：稳稳踏地站立（anchor='s' 锚定脚底，仅极轻微角摆无 y 轴浮动）
        am = s.get("active_mount")
        if am and (s.get("mounts", {}).get(str(am)) or s.get("mounts", {}).get(am)):
            for cand in (f"mount{am}_show", f"mount{am}_battle"):
                if cand in self.manifest:
                    ph = self.sprite_tk(cand, scale=0.40, angle=math.sin(t * 1.1) * 0.8, alpha=0.98, max_px=280)
                    c.create_image(cx - 116, feet_y - 2, image=ph, anchor="s", tags=("dyn",))
                    break
        # 灵宠：陪伴身旁，anchor='s' 贴地轻摆
        ap = s.get("active_pet")
        if ap and s.get("pets", {}).get(ap, {}).get("owned"):
            ik = self._pet_icon_key()
            ph = self.sprite_tk(ik, scale=0.42, angle=math.sin(t * 1.8) * 2.0, alpha=1.0, max_px=180)
            c.create_image(cx + 128, feet_y, image=ph, anchor="s", tags=("dyn",))

        # 主角：多站姿帧轮换（待机姿态自然换重心），anchor='s' 固定脚底；仅点击互动时跳跃
        skin_key = C.hero_base_asset_key(s)
        idle_keys = [k for k in (f"{skin_key}_battle", f"{skin_key}_idle2_battle", f"{skin_key}_idle3_battle")
                     if k in self.manifest]
        if not idle_keys:
            idle_keys = ["hero1_battle"] if "hero1_battle" in self.manifest else []
        pose_key = idle_keys[int(t * 0.85) % len(idle_keys)] if idle_keys else "hero1_battle"
        bob = 0.0
        angle = dx * 2.5 + math.sin(t * 1.3) * 0.5
        now = time.monotonic()
        if getattr(self, "boop_until", 0) > now:
            p = 1 - (self.boop_until - now) / 0.65
            bob = -math.sin(p * math.pi) * 36
            angle += math.sin(p * math.pi * 4) * 10

        ph = self.sprite_tk(pose_key, scale=1.02, angle=angle, alpha=1.0, max_px=440)
        c.create_image(cx + dx * 6, feet_y + bob, image=ph, anchor="s", tags=("dyn",))

        # 武器展陈（左侧展台缓慢旋转，带小型底座光点）
        wpn = self.stats["wpn"]
        wk = C.weapon_icon(wpn, "lg")
        if wk not in self.manifest:
            wk = C.weapon_icon(wpn, "icon")
        if wk in self.manifest:
            w_ph = self.sprite_tk(wk, scale=0.95, angle=-14 + math.sin(t * 1.4) * 4, alpha=0.98, max_px=130)
            c.create_image(cx - 136, feet_y - 215 + math.sin(t * 1.8) * 4, image=w_ph, anchor="center", tags=("dyn",))

        if getattr(self, "boop_until", 0) > now and getattr(self, "boop_text", ""):
            txt = self.boop_text
            self.panel(38, 122, 394, 58, kind="banner", accent="#FFE08A", alpha=235, tags=("dyn",))
            for i, ln in enumerate(fit_lines(txt, 21)[:2]):
                self.text(235, 138 + i * 20, ln, size=11, color="#FFF1C2", bold=False, anchor="n", tag="dyn")

        if random.random() < 0.35:
            self.particles_v3.append({
                "x": cx + random.uniform(-110, 110), "y": feet_y - random.uniform(10, 170),
                "vx": random.uniform(-8, 8), "vy": random.uniform(-20, -8), "grav": -3,
                "r": random.uniform(1.6, 3.2), "life": 0, "max": random.uniform(1.2, 2.0),
                "color": random.choice(["#E8D3A1", "#8FD8FF", "#C9D8FF"]),
            })

    def cycle_skin(self):
        owned = self.st.get("skins", ["default"])
        cur = self.st.get("active_skin", "default")
        idx = (owned.index(cur) + 1) % len(owned) if cur in owned else 0
        self.st["active_skin"] = owned[idx]
        # 同时同步形态感（非本体皮肤时 hero_form 仅作属性记录）
        self.stats = C.player_stats_v3(self.st)
        self.save_state()
        self.show_home()

    # ==================================================================
    # 二、世界地图（15 张原画一屏全览 + 关卡出征 + 野外猎场）
    # ==================================================================
    def show_map(self):
        self.screen = "map"
        if not hasattr(self, "selected_region") or self.selected_region not in C.REGION_V3_MAP:
            self.selected_region = 8
        self.clear_screen()
        self.set_bg("map14")
        self.panel(0, 62, 1280, 738, kind="card", accent="#C9A45C", alpha=238, tags=("bg",))
        self.top_bar("世界版图 · 15 大属性秘境（含海岛 / 雨林 / 沙漠 / 大城市 / 小村庄 / 山谷 / 新手村）", self.show_home)

        ordered = [C.REGION_V3_MAP[rid] for rid in C.MAP_ORDER]
        for i, rg in enumerate(ordered):
            col, row = i % 5, i // 5
            x, y = 20 + col * 248, 72 + row * 162
            self._map_region_card(x, y, 238, 152, rg)

        # 底部详情面板（y=562..788, h=226）
        sel = C.REGION_V3_MAP[self.selected_region]
        ok, checks = C.region_unlock_v3(self.st, sel)
        self.panel(20, 562, 1240, 226, kind="banner", accent="#E8C77B" if ok else "#6B7A96", alpha=236)
        c = self.canvas
        # 左：原画大图预览
        t_ph = self.cover_photo(f"{sel['map_key']}_bg", 312, 128)
        if t_ph is not None:
            self.canvas.create_image(34, 576, image=t_ph, anchor="nw", tags=("ui",))
        self.text(34, 712, f"{sel['theme']}  ·  原画实景预览", size=10, color="#FFE2A0", bold=True)

        # 中：介绍、属性、怪物预览（严格限宽在 x<=736 内，不碰右侧关卡按钮）
        self.ptext(366, 568, f"{sel['name']}  ·  推荐 Lv.{sel['rec_lv']}", size=19, color="#FFE8A8", style="serif")
        self.tk_lines(366, 602, sel["desc"], size=10, color="#DCE7FF", max_w=366, max_lines=1)
        self.text(366, 638, f"主要属性：{' / '.join(C.SCHOOLS_V3[s]['name'] for s in sel['schools'][:5])}", size=10, color="#9FE8C8")
        # 位阶标签
        bx = 366
        for rk in sel["ranks"]:
            rk_info = C.RANKS[rk]
            c.create_rectangle(bx, 660, bx + 52, 682, fill=rgb_tuple(rk_info["color"], dark=0.28), outline=rk_info["color"], tags=("ui",))
            self.text(bx + 26, 671, rk_info["short"], size=10, color=rk_info["color"], bold=True, anchor="center")
            bx += 58
        # 怪物头像缩略图横排（等比缩进格子，不互相遮挡，名字独立下方居中）
        for j, mk in enumerate(sel["pool"][:5]):
            m = C.MONSTER_MAP.get(mk)
            if not m:
                continue
            mx = 360 + j * 74
            ik = f"{m['key']}_thumb" if f"{m['key']}_thumb" in self.manifest else C.mon_asset_key(m["key"])
            m_ph = self.thumb_tk(ik, 62, 56)
            if m_ph is not None:
                self.canvas.create_image(mx + 36, 688, image=m_ph, anchor="n", tags=("ui",))
            self.text(mx + 36, 752, m["name"][:5], size=9, color="#D5E3FF", anchor="n")

        # 右：关卡与猎场出征按钮
        if not ok:
            self.text(750, 574, "解锁条件（达成后自动开放）：", size=12, color="#FFB4B4", bold=True)
            for idx, (txt, passed) in enumerate(checks):
                self.text(750, 602 + idx * 24, ("[达成] " if passed else "[未达成] ") + txt, size=10,
                          color="#7CE8A8" if passed else "#FF8E9E", bold=True)
            self.pbtn(1004, 650, 238, 56, "尚未解锁", None, sub="先通关前置地区并提升等级", size=14, disabled=True)
        else:
            prog = sum(1 for s2 in (1, 2, 3) if f"{sel['id']}-{s2}" in self.st["cleared"])
            self.text(750, 574, f"主线进度：{prog}/3 关已通关  |  野外击杀 {self.st.get('hunt_kills', 0)}", size=11, color="#FFE3A3", bold=True)
            labels = [
                ("第 1 关 · 巡猎探索", "普通 / 精英小怪云集"),
                ("第 2 关 · 强敌讨伐", "高阶精英与鬼级出没"),
                ("第 3 关 · 领主决战", "镇关首领与属性核心"),
            ]
            for s2 in (1, 2, 3):
                lbl, sub = labels[s2 - 1]
                cleared = f"{sel['id']}-{s2}" in self.st["cleared"]
                self.pbtn(748, 598 + (s2 - 1) * 60, 246, 52, lbl + ("（已通关）" if cleared else ""), lambda stg=s2: self.start_battle(sel["id"], stg),
                          sub=sub, size=12, accent="#7CE8A8" if cleared else "#E8C77B")
            self.pbtn(1008, 600, 234, 172, "野外猎场 · 无限刷怪", lambda: self.start_battle(sel["id"], "hunt"),
                      sub="随机遇怪\n刷题练级圣地", size=15, accent="#FF7A66", bg=(70, 34, 38), bg2=(38, 18, 26))
        # 补偿右侧空位：未解锁时也画点东西填满美观

    def _map_region_card(self, x, y, w, h, rg):
        rid = rg["id"]
        ok, _ = C.region_unlock_v3(self.st, rg)
        sel = self.selected_region == rid
        prog = sum(1 for s2 in (1, 2, 3) if f"{rid}-{s2}" in self.st["cleared"])
        key = ("rc", rid, ok, sel, prog)
        im = self.ui.pil_cache.get(key)
        if im is None:
            W, H = w, h
            im = Image.new("RGBA", (W + 6, H + 6), (0, 0, 0, 0))
            card = Image.new("RGBA", (W, H), (18, 26, 44, 255))
            src = self.pil_src(f"{rg['map_key']}_card") or self.pil_src(f"{rg['map_key']}_bg")
            if src is not None:
                sw, sh = src.size
                # 宽幅中段裁切（包含地标主体，不是纯天空），再缩放到卡片尺寸
                ch = max(1, int(sh * 0.56))
                cy0 = max(0, min(sh - ch, int(sh * 0.22)))
                art = src.convert("RGBA").crop((0, cy0, sw, cy0 + ch)).resize((W, 98), Image.LANCZOS)
                if not ok:
                    from PIL import ImageEnhance
                    art = ImageEnhance.Brightness(art).enhance(0.66)
                card.alpha_composite(art, (0, 0))
            overlay = Image.new("RGBA", card.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(overlay)
            # 顶部名字条渐变（独立 overlay 合成，不破坏原画 Alpha）
            for yy in range(48, 108):
                a = int(max(0, (yy - 48) / 60) * 226)
                d.line([(0, yy), (W, yy)], fill=(10, 16, 30, a))
            f_name = get_font(18, "serif")
            f_sub = get_font(11, "bold")
            d.text((10, 68), rg["name"], font=f_name, fill=(255, 240, 200, 255) if ok else (190, 198, 216, 255), stroke_width=2, stroke_fill=(0, 0, 0, 220))
            # 等级徽章
            badge_bg = (220, 170, 70, 255) if ok else (80, 88, 108, 255)
            d.rounded_rectangle([W - 66, 6, W - 8, 28], radius=6, fill=badge_bg)
            d.text((W - 37, 17), f"Lv.{rg['rec_lv']}", font=get_font(11, "bold"), fill=(25, 18, 6, 255) if ok else (240, 240, 240, 255), anchor="mm")
            status = f"推荐位阶 {'/'.join(rg['ranks'][:4])}"
            if not ok:
                status = f"【未解锁】需通关前置地区"
                # 避免 emoji 缺字形，换纯文字
                status = f"未解锁 · 需 Lv.{rg['rec_lv']}"
            elif prog == 3:
                status = "已全通关 · 野外猎场开放"
            d.text((10, 110), status, font=f_sub, fill=(160, 245, 190, 255) if prog == 3 and ok else ((255, 196, 110, 255) if not ok else (200, 220, 255, 255)))
            d.text((10, 130), rg["theme"][:14], font=get_font(10, "sans"), fill=(170, 192, 228, 230))
            # 选中发光金边
            border_col = (255, 225, 120, 255) if sel else ((230, 185, 90, 180) if ok else (80, 95, 125, 150))
            d.rounded_rectangle([1, 1, W - 2, H - 2], radius=10, outline=border_col, width=4 if sel else 2)
            card.alpha_composite(overlay, (0, 0))
            im.alpha_composite(card, (3, 3))
            self.ui.pil_cache[key] = im

        ph = photo_from_pil(im)
        c = self.canvas
        item = c.create_image(x - 3, y - 3, image=ph, anchor="nw", tags=("ui",))
        self._ui_hold_photos.append(ph)
        c.tag_bind(item, "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
        c.tag_bind(item, "<Leave>", lambda e: self.canvas.configure(cursor="arrow"))
        c.tag_bind(item, "<Button-1>", lambda e, r=rid: (self.sound.play("click"), self._select_region(r)))
        return item

    def _select_region(self, rid):
        self.selected_region = rid
        self.show_map()

    # ==================================================================
    # 三、十系技能树（学派进化 + 5 技能 + 2 被动 + 自动加点）
    # ==================================================================
    def show_skills(self, school=None):
        self.screen = "skills"
        if school not in C.SCHOOLS_V3:
            school = "fire"
        self.skill_school = school
        sinfo = C.SCHOOLS_V3[school]
        s = self.st
        st_stats = self.stats

        self.clear_screen()
        self.set_bg("map5")
        self.panel(0, 62, 1280, 738, kind="card", accent=sinfo["color"], alpha=236, tags=("bg",))
        self.top_bar("十系天赋神格 · 做题积攒修为 · 学派进化蜕变神祇", self.show_home)

        # 左侧 10 系选择（2 列 × 5 行，带召唤神小头像与学派名）
        for i, sk in enumerate(C.SCHOOL_ORDER_V3):
            info = C.SCHOOLS_V3[sk]
            col, row = i % 2, i // 2
            x, y = 14 + col * 122, 74 + row * 140
            self._school_tab_card(x, y, 116, 130, sk, selected=(sk == school))

        # 右上学派主横幅
        bx, by, bw, bh = 266, 72, 996, 148
        self.panel(bx, by, bw, bh, kind="banner", accent=sinfo["color"], alpha=236)
        # 系名大徽章
        c = self.canvas
        c.create_oval(bx + 18, by + 28, bx + 108, by + 118, fill=C_SCHOOL_DARK(sinfo), outline=sinfo["color"], width=3, tags=("ui",))
        self.ptext(bx + 63, by + 73, sinfo["short"], size=34, color=sinfo["light"], style="serif", anchor="center", stroke=2)
        self.ptext(bx + 122, by + 14, f"{sinfo['name']}  →  神格进化【{sinfo['evo_name']}】", size=21,
                   color=sinfo["light"], style="serif", glow=sinfo["color"])
        cats_txt = " / ".join(sinfo["categories"])
        self.text(bx + 124, by + 52, f"主修积累：答对【{cats_txt}】或相关试炼可获得 {sinfo['name']} 修为", size=11, color="#DCE7FF")
        # 克制关系展示
        strong_names = "、".join(C.SCHOOLS_V3[k]["short"] for k in C.STRONG.get(school, []))
        weak_names = "、".join(C.SCHOOLS_V3[k]["short"] for k in C.SCHOOL_ORDER_V3 if school in C.STRONG.get(k, []))
        self.text(bx + 124, by + 74, f"属性克制：克制 [{strong_names or '无'}]（伤害+38%）  被克 [{weak_names or '无'}]（受伤注意）", size=10, color="#FFD58A")
        # 学派进化进度条与条件
        evo_need = sinfo["evo_need"]
        evo_done = s["school_evo"].get(school, False)
        if evo_done:
            self.panel(bx + 124, by + 102, 486, 32, kind="gold", accent=sinfo["color"], alpha=200)
            self.text(bx + 132, by + 110, f"◆ 神格已觉醒【{sinfo['evo_name']}】· 解锁神阶 Lv4 与真身助战", size=10, color="#FFE8A3", bold=True)
        else:
            evo_txt = f"进化条件：Lv.{evo_need['level']}（当前{s['level']}）| 修为 {s['qi'].get(school, 0)}/{evo_need['qi']} | 累计答对 {s['total_correct']}/{evo_need['correct']}"
            for li, ln in enumerate(fit_lines(evo_txt, 24)[:2]):
                self.text(bx + 124, by + 96 + li * 19, ln, size=10, color="#FFE3A3")

        # 右上角神祇召唤兽预览与进化按钮（各据一方互不重叠）
        summon_show = sinfo["summon"] + "_show"
        s_ph = self.thumb_tk(summon_show, 108, 98)
        if s_ph is not None:
            self.canvas.create_image(bx + bw - 96, by + 4, image=s_ph, anchor="n", tags=("ui",))
        self.text(bx + bw - 96, by + 108, f"召唤·{sinfo['summon_name']}", size=10, color=sinfo["light"], bold=True, anchor="n")
        if not evo_done:
            can_try, reason = self._school_evo_ready(school)
            self.pbtn(bx + bw - 378, by + 94, 234, 44, "开启神格进化试炼", lambda: self.start_school_evo(school) if can_try else self.show_toast(reason, 560, 230),
                      sub=f"限时 {evo_need['time']}s 连对 {evo_need['trial']} 题" if can_try else "条件未满足",
                      size=12, accent=sinfo["color"], disabled=False)

        # 3×2 网格：5 个主动技能卡 + 右下被动与加点卡
        for idx in range(5):
            col, row = idx % 3, idx // 3
            x, y = 266 + col * 336, 230 + row * 276
            self._skill_card_v3(x, y, 324, 268, school, idx)
        self._passive_card_v3(266 + 2 * 336, 230 + 276, 324, 268, school)

    def _school_tab_card(self, x, y, w, h, sk, selected):
        info = C.SCHOOLS_V3[sk]
        evo_done = self.st["school_evo"].get(sk, False)
        q = self.st["qi"].get(sk, 0)
        self.panel(x, y, w, h, kind="card", accent=info["color"] if selected else "#4C5C7E", alpha=244)
        ik = info["summon"] + "_show" if info["summon"] + "_show" in self.manifest else info["summon"]
        t_ph = self.thumb_tk(ik, 66, 68)
        ids = []
        if t_ph is not None:
            ids.append(self.canvas.create_image(x + w / 2, y + 5, image=t_ph, anchor="n", tags=("ui",)))
        ids.append(self.text(x + w / 2, y + 78, info["name"], size=12, color=info["light"] if selected else "#E6EEFF", bold=True, anchor="n"))
        ids.append(self.text(x + w / 2, y + 98, ("神格◆" if evo_done else "修为") + str(q), size=9,
                             color="#FFE08A" if evo_done else "#9FD8FF", anchor="n", bold=evo_done))
        for cid in ids:
            self.canvas.tag_bind(cid, "<Button-1>", lambda e, k=sk: (self.sound.play("click"), self.show_skills(k)))
        if selected:
            self.canvas.create_rectangle(x, y, x + w, y + h, outline=info["color"], width=3, tags=("ui",))
        return ids

    def _school_evo_ready(self, sk):
        s = self.st
        need = C.SCHOOLS_V3[sk]["evo_need"]
        if s["school_evo"].get(sk):
            return False, "该学派已完成神格进化！"
        miss = []
        if s["level"] < need["level"]:
            miss.append(f"等级需达到 Lv.{need['level']}（当前 {s['level']}）")
        if s["qi"].get(sk, 0) < need["qi"]:
            miss.append(f"{C.SCHOOLS_V3[sk]['name']}修为需 {need['qi']}（当前 {s['qi'].get(sk, 0)}），多做对应分类题目")
        if s["total_correct"] < need["correct"]:
            miss.append(f"累计答对需 {need['correct']} 题（当前 {s['total_correct']}）")
        return len(miss) == 0, "\n".join(miss) if miss else "条件满足！"

    def start_school_evo(self, sk):
        sinfo = C.SCHOOLS_V3[sk]
        need = sinfo["evo_need"]
        ok, reason = self._school_evo_ready(sk)
        if not ok:
            self.show_toast(reason, 600, 240)
            return

        def on_pass():
            self.st["school_evo"][sk] = True
            self.st["crystals"] += 3
            self.stats = C.player_stats_v3(self.st)
            self.save_state()
            self.show_toast(f"神格觉醒成功！{sinfo['name']}已进化为【{sinfo['evo_name']}】！\n所有主动技能解锁【神阶 Lv4】上限，召唤神祇获得真身之力，全属性额外提升！另赠晶石 +3。", 680, 270)
            self.show_skills(sk)

        self.start_trial(f"{sinfo['name']}神格觉醒 · {sinfo['evo_name']}试炼",
                         {"cats": sinfo["categories"], "count": need["trial"], "time": need["time"]}, on_pass)

    def _skill_unlock_checks(self, school_key, idx, target_lv):
        """检查学习/升级 target_lv（1~4）是否满足静态门槛，返回 [(说明, 是否达成), ...] 与金币。"""
        s = self.st
        u = C.SKILL_UNLOCKS[target_lv - 1]
        sk_info = C.SCHOOLS_V3[school_key]
        cat0 = sk_info["categories"][0]
        checks = []
        if target_lv == 4 and not s["school_evo"].get(school_key):
            checks.append(("需先完成本学派【神格进化】", False))
        elif target_lv == 4:
            checks.append(("学派神格已觉醒", True))
        checks.append((f"人物等级 ≥ {u['lv']}（当前 {s['level']}）", s["level"] >= u["lv"]))
        checks.append((f"{sk_info['name']}修为 ≥ {u['qi']}（当前 {s['qi'].get(school_key, 0)}）", s["qi"].get(school_key, 0) >= u["qi"]))
        cc = s.get("cat_correct", {}).get(cat0, 0)
        checks.append((f"【{cat0[:6]}】累计答对 ≥ {u['cat_n']}（当前 {cc}）", cc >= u["cat_n"]))
        checks.append((f"金币 ≥ {u['gold']}（当前 {s['gold']}）", s["gold"] >= u["gold"]))
        return checks, u["gold"], u

    def _skill_card_v3(self, x, y, w, h, school_key, idx):
        s = self.st
        sinfo = C.SCHOOLS_V3[school_key]
        sk = sinfo["skills"][idx]
        sk_id = f"{school_key}_{idx}"
        cur_lv = s["skills"].get(sk_id, 0)
        max_lv = 4 if s["school_evo"].get(school_key) else 3
        kind_tag = C.skill_kind_label(sk["kind"])
        kind_colors = {"近战": "#FF9C6B", "远攻": "#78CFFF", "召唤": "#D28BFF", "附魔": "#8AF0B0", "奥义": "#FFD25E"}
        kc = kind_colors.get(kind_tag, sinfo["color"])

        self.panel(x, y, w, h, kind="card", accent=kc if cur_lv > 0 else "#5C6B88", alpha=236)
        # 类型标签块 + 等级标签
        c = self.canvas
        c.create_rectangle(x + 12, y + 10, x + 66, y + 34, fill=C_HEX_DARK(kc), outline=kc, tags=("ui",))
        self.text(x + 39, y + 15, kind_tag, size=10, color=kc, bold=True, anchor="n")
        lv_txt = ("神阶" if cur_lv >= 4 else f"Lv.{cur_lv}/3") if cur_lv > 0 else f"未习得 (上限{'神阶' if max_lv==4 else '3阶'})"
        self.text(x + w - 14, y + 14, lv_txt, size=11, color=sinfo["light"] if cur_lv >= 4 else "#FFE3A3", bold=True, anchor="ne")

        # 招式名（华文新魏书法字）
        disp_lv = cur_lv if cur_lv > 0 else 1
        nm = C.skill_name(school_key, idx, disp_lv, s["school_evo"].get(school_key, False))
        if cur_lv >= 4 or s["school_evo"].get(school_key):
            if cur_lv == 0:
                nm = sk["names"][0]  # 未学习时显示初始名
        self.ptext(x + 14, y + 40, nm, size=20 if len(nm) <= 11 else 16, color=sinfo["light"] if cur_lv > 0 else "#E6EEFF",
                   style="wei", glow=sinfo["color"] if cur_lv > 0 else None)

        # 伤害预览（随人物等级自动增长）：左蓝耗倍率、右预估伤害
        show_lv = max(1, min(max_lv, cur_lv))
        pwr, mp = C.skill_display_power(s, self.stats, school_key, idx, show_lv)
        mult = sk["evo_mult"] if show_lv >= 4 else sk["mult"][show_lv - 1]
        self.text(x + 14, y + 78, f"蓝耗 {mp} · 倍率 {mult:.2f}x", size=10, color="#FFE3A3", bold=True)
        self.text(x + w - 14, y + 78, f"伤害≈{pwr}", size=10, color="#8CF0B2", bold=True, anchor="ne")

        # 技能机制描述（限宽 2 行防切字与压按钮）
        fx_desc = skill_fx_desc(sk)
        lines = self.tk_wrap(fx_desc, 10, w - 28, False, 2)
        for i, ln in enumerate(lines):
            self.text(x + 14, y + 100 + i * 17, ln, size=10, color="#C9D8F5")

        # 底部按钮区
        if cur_lv < max_lv:
            target = cur_lv + 1
            checks, gold, u = self._skill_unlock_checks(school_key, idx, target)
            ok_static = all(ok for _, ok in checks)
            unmet = [t for t, ok in checks if not ok]
            hint_txt = "条件达成：可挑战试炼！" if ok_static else "未满足：" + unmet[0].split("（")[0]
            btn_lbl = ("神格突破试炼" if target >= 3 else "学习技能") if cur_lv == 0 else ("进阶神阶试炼" if target == 4 else "突破进阶试炼")
            self.pbtn(x + 12, y + 138, w - 24, 44, btn_lbl, lambda k=school_key, i=idx, t=target: self.try_upgrade_skill(k, i, t),
                      sub=f"限时试炼解锁 · {u['trial']}题/{u['trial_time']}s" if u["trial"] else "满足条件即可领悟",
                      size=12, accent=sinfo["color"], disabled=not ok_static)
            self.text(x + 14, y + 186, hint_txt[:26], size=9,
                      color="#8CF0B2" if ok_static else "#FFB3B3")
        elif cur_lv == 3 and max_lv == 4:
            self.pbtn(x + 12, y + 138, w - 24, 44, "神阶突破（试炼）", lambda: self.try_upgrade_skill(school_key, idx, 4),
                      sub=f"连对 {C.SKILL_UNLOCKS[3]['trial']} 题解锁神阶奥义", size=12, accent="#FFD25E")
            self.text(x + 14, y + 186, "通关本学派进化后开启终极试炼", size=9, color="#CFE2FF")
        else:
            self.text(x + 14, y + 148, "★ 已达当前神格最高奥义境界", size=12, color="#FFE08A", bold=True)
            self.text(x + 14, y + 174, "下方槽位可随时调整出战技能", size=9, color="#C9D8F5")

        # 装配到战斗技能槽 1~4 号位（区别于答题选项 A~D）
        self.text(x + 14, y + 206, "装配槽位：", size=9, color="#B8C8E8", bold=True)
        slots = ["slot_a", "slot_b", "slot_c", "slot_d"]
        cur_slots = [s.get(k) for k in slots]
        for j, sl in enumerate(slots):
            is_eq = cur_slots[j] == sk_id
            bx = x + 76 + j * 59
            self.pbtn(bx, y + h - 40, 55, 30, f"{j+1}号槽",
                      lambda k=school_key, i=idx, slot_name=sl: self.equip_skill_slot(k, i, slot_name),
                      size=9, accent=sinfo["color"], disabled=(cur_lv == 0),
                      selected=is_eq, bg=(44, 68, 46) if is_eq else (26, 40, 66))

    def equip_skill(self, slot_key, which="slot_a"):
        """兼容旧版调用：slot_key 形如 'fire_0'，which 为槽位名。"""
        if "_" not in str(slot_key):
            return
        sc, si = slot_key.rsplit("_", 1)
        try:
            si = int(si)
        except ValueError:
            return
        self.equip_skill_slot(sc, si, which)

    def _passive_card_v3(self, x, y, w, h, school_key):
        s = self.st
        sinfo = C.SCHOOLS_V3[school_key]
        self.panel(x, y, w, h, kind="card", accent=sinfo["color"], alpha=236)
        self.ptext(x + 14, y + 12, "天赋被动 & 属性分配", size=17, color=sinfo["light"], style="serif")
        for i, p in enumerate(sinfo["passives"]):
            lv = s["passives"].get(f"{school_key}_{i}", 0)
            yy = y + 44 + i * 76
            self.text(x + 14, yy, f"{p['name']}  Lv.{lv}/{p['max']}", size=12, color="#FFE3A3", bold=True)
            for li, dln in enumerate(self.tk_wrap(p["desc"], 10, 177, False, 2)):
                self.text(x + 14, yy + 20 + li * 17, dln, size=10, color="#C9D8F5")
            if lv < p["max"]:
                cost_gold = 150 + lv * 180
                cost_qi = 25 + lv * 30
                can = s["gold"] >= cost_gold and s["qi"].get(school_key, 0) >= cost_qi
                self.pbtn(x + 192, yy - 6, 118, 46, "升级天赋", lambda idx=i: self.upgrade_passive_v3(school_key, idx),
                          sub=f"{cost_qi}修为/{cost_gold}金", size=11, accent=sinfo["color"], disabled=not can)
            else:
                self.text(x + 200, yy + 6, "已满级", size=11, color="#7CE8A8", bold=True)

        # 自动加点模式切换
        cur_mode = s.get("auto_alloc", "balance")
        mode_txt = C.AUTO_ALLOC_MODES.get(cur_mode, "均衡")
        self.pbtn(x + 12, y + h - 64, w - 24, 48, "属性分配：" + mode_txt, self.cycle_auto_alloc,
                  sub=f"未分配 {s.get('stat_points', 0)} 点 · 点击切换自动/手动", size=11, accent="#FFD25E")

    def cycle_auto_alloc(self):
        modes = list(C.AUTO_ALLOC_MODES.keys())
        cur = self.st.get("auto_alloc", "balance")
        self.st["auto_alloc"] = modes[(modes.index(cur) + 1) % len(modes)]
        self.apply_auto_alloc()
        self.stats = C.player_stats_v3(self.st)
        self.save_state()
        if self.screen == "skills":
            self.show_skills(self.skill_school)
        elif self.screen == "stats_panel":
            self.show_stats_panel()

    def apply_auto_alloc(self):
        s = self.st
        pts = s.get("stat_points", 0)
        mode = s.get("auto_alloc", "balance")
        if pts <= 0 or mode == "off":
            return
        for _ in range(pts):
            if mode == "balance":
                s["bonus_atk"] += 1
                s["bonus_hp"] += 1
                s["bonus_df"] += 1
            elif mode == "atk":
                s["bonus_atk"] += 2
                s["bonus_hp"] += 1
            elif mode == "def":
                s["bonus_df"] += 2
                s["bonus_hp"] += 1
            elif mode == "speed":
                s["bonus_speed"] += 12
                s["bonus_atk"] += 1
        s["stat_points"] = 0

    def upgrade_passive_v3(self, sk, idx):
        s = self.st
        lv = s["passives"].get(f"{sk}_{idx}", 0)
        max_lv = C.SCHOOLS_V3[sk]["passives"][idx]["max"]
        if lv >= max_lv:
            return
        cg, cq = 150 + lv * 180, 25 + lv * 30
        if s["gold"] < cg or s["qi"].get(sk, 0) < cq:
            return
        s["gold"] -= cg
        s["qi"][sk] -= cq
        s["passives"][f"{sk}_{idx}"] = lv + 1
        self.stats = C.player_stats_v3(s)
        self.save_state()
        self.sound.play("win")
        self.show_skills(sk)

    def try_upgrade_skill(self, school_key, idx, target_lv):
        s = self.st
        sk_info = C.SCHOOLS_V3[school_key]
        sk_id = f"{school_key}_{idx}"
        if target_lv > 1 and s["skills"].get(sk_id, 0) < target_lv - 1:
            self.show_toast("请先学习/突破前置等级再冲击高阶奥义！")
            return
        checks, gold, u = self._skill_unlock_checks(school_key, idx, target_lv)
        unmet = [t for t, ok in checks if not ok]
        if unmet:
            self.show_toast("暂不满足进阶条件：\n\n" + "\n".join("· " + m for m in unmet) +
                            f"\n\n提示：多做【{' / '.join(sk_info['categories'])}】分类题目可涨修为！",
                            640, 330)
            return

        def on_pass():
            if s["gold"] < gold:
                self.show_toast("金币在试炼中被消耗了？金币不足，请刷怪补足后再领成果。", 560, 210)
                return
            s["gold"] -= gold
            s["skills"][sk_id] = target_lv
            # 自动把新学技能装进第一个空技能槽
            slots = ["slot_a", "slot_b", "slot_c", "slot_d"]
            if sk_id not in [s.get(k) for k in slots]:
                for k in slots:
                    if not s.get(k):
                        s[k] = sk_id
                        break
            self.stats = C.player_stats_v3(s)
            self.save_state()
            new_nm = C.skill_name(school_key, idx, target_lv, s["school_evo"].get(school_key, False))
            self.show_toast(f"领悟成功！习得【{new_nm}】（Lv.{target_lv}）！\n威力随人物等级与修为自动增长。点击卡片下方 槽1~槽4 可自由装配。", 640, 240)
            self.show_skills(school_key)

        trial_cfg = {"cats": sk_info["categories"], "count": u["trial"], "time": u["trial_time"]}
        self.start_trial(f"{sk_info['name']}战技试炼 · {sk_info['skills'][idx]['names'][0]}", trial_cfg, on_pass)

    def equip_skill_slot(self, school_key, idx, slot_name):
        sk_id = f"{school_key}_{idx}"
        s = self.st
        if s["skills"].get(sk_id, 0) <= 0:
            return
        # 若已在其它槽装备，先清掉原槽位，避免同一招重复占两格
        for k in ("slot_a", "slot_b", "slot_c", "slot_d"):
            if s.get(k) == sk_id and k != slot_name:
                s[k] = None
        s[slot_name] = None if s.get(slot_name) == sk_id else sk_id
        self.save_state()
        self.sound.play("ok")
        self.show_skills(school_key)

    # ==================================================================
    # 四、四槽装备工坊（武器 / 帽子 / 衣服 / 裤子 / 时装衣橱）
    # ==================================================================
    def show_equip(self, tab="weapon", selected=None, page=0):
        self.screen = "weapons"  # 复用旧 screen 路由键
        self.equip_tab = tab
        self.equip_page = page
        self.weapon_selected = selected
        s = self.st
        st_stats = self.stats

        self.clear_screen()
        self.set_bg("map13")
        self.panel(0, 62, 1280, 738, kind="card", accent="#E5C37E", alpha=238, tags=("bg",))
        self.top_bar("装备与时装工坊 · 四槽模型皮肤 · 所有装备均通过做题试炼锻造", self.show_home)

        # 顶部 5 个分页标签
        tabs = [("weapon", "武器库（18 把）"), ("hat", "帽子（5 款）"), ("armor", "衣服（5 款）"),
                ("pants", "裤子（5 款）"), ("skin", "时装衣橱（5 套）")]
        for i, (k, lbl) in enumerate(tabs):
            self.pbtn(20 + i * 248, 72, 238, 44, lbl, lambda kk=k: self.show_equip(kk, None, 0),
                      selected=(tab == k), accent="#E8C77B", size=12)

        # 左侧角色试穿预览面板（bg 层，动态立绘画在上面）
        self.panel(20, 126, 356, 662, kind="card", accent="#C9A45C", alpha=210, tags=("bg",))
        # 下方四槽模型栏（在动态立绘下方 y=590 起）
        eq = s["equip"]
        slots_show = [("武器", C.WEAPON_MAP.get(s["equipped_weapon"]), True), ("帽子", C.ARMOR_MAP.get(eq.get("hat")), False),
                      ("衣服", C.ARMOR_MAP.get(eq.get("armor")), False), ("裤子", C.ARMOR_MAP.get(eq.get("pants")), False)]
        for i, (sl_name, obj, is_w) in enumerate(slots_show):
            yy = 566 + i * 53
            self.panel(32, yy, 332, 48, kind="banner", accent="#C9A45C", alpha=220)
            if obj:
                ik = C.weapon_icon(obj, "sm") if is_w else C.armor_icon(obj, "sm")
                i_ph = self.thumb_tk(ik, 44, 42)
                if i_ph is not None:
                    self.canvas.create_image(38, yy + 3, image=i_ph, anchor="nw", tags=("ui",))
                self.text(94, yy + 6, f"{sl_name}：{obj['name']}", size=11, color="#FFE8A3", bold=True)
                info2 = (f"攻+{obj['atk']} 速+{obj['speed']} 暴击+{obj['crit']}%" if is_w
                         else f"防+{obj['df']} 血+{obj['hp']} 速+{obj['speed']}")
                self.text(94, yy + 25, info2, size=10, color="#BFD0F2")
            else:
                self.text(42, yy + 15, f"{sl_name}：未穿戴（点击右侧已拥有装备即可穿上）", size=10, color="#B8C6E2")

        # 属性小条
        self.text(32, 542, f"攻 {st_stats['atk']}  防 {st_stats['df']}  速 {st_stats['speed']}  附魔 {st_stats['enchant']}",
                  size=10, color="#8CF0B2", bold=True)

        # 右侧物品列表
        items = self._equip_items_for_tab(tab)
        per_page = 10  # 5 列 × 2 行
        max_page = max(0, (len(items) - 1) // per_page)
        page = max(0, min(max_page, page))
        self.equip_page = page
        page_items = items[page * per_page:(page + 1) * per_page]
        if selected is None and page_items:
            # 默认选中第一件已装备或首件
            selected = page_items[0]["id"] if tab != "skin" else s.get("active_skin", "default")
            self.weapon_selected = selected

        for i, it in enumerate(page_items):
            col, row = i % 5, i // 5
            x, y = 390 + col * 176, 126 + row * 208
            self._item_card(x, y, 168, 200, tab, it, is_sel=(it["id"] == selected))

        # 单行卡片的下半空白区补充「套装共鸣与试炼指南」面板，避免大面留白
        if len(items) <= 5:
            self.panel(390, 340, 872, 204, kind="banner", accent="#8FD8FF", alpha=224)
            self.ptext(408, 350, "四槽套装共鸣与锻造指南", size=17, color="#FFE8A8", style="serif")
            guide_lines = [
                ("套装羁绊", "帽 + 衣 + 裤穿满同一系列 3 件立即激活套装属性加成，并自动联动对应专属时装立绘。"),
                ("五大防具套装", "旅者行装 → 森语游侠 → 熔核龙骑（烈焰时装）→ 霜狼银辉 → 圣辉神裁（圣辉时装）。"),
                ("武器流派手感", "大刀魔镰 → 近战挥砍；神弓手枪 → 连射弹体；魔杖魔法书 → 法阵弹幕。"),
                ("解锁方式", "所有装备外观均通过对应学派限时做题试炼解锁，击败高阶怪物还会直接掉落稀有锻造核心。"),
            ]
            for gi, (gk, gv) in enumerate(guide_lines):
                gy = 386 + gi * 38
                self.text(408, gy, f"◆ {gk}", size=11, color="#8FD8FF", bold=True)
                self.tk_lines(558, gy, gv, size=10, color="#DCE7FF", max_w=692, max_lines=1)

        # 底部详情面板
        sel_obj = self._find_equip_obj(tab, selected)
        if sel_obj:
            self._equip_detail_panel(390, 556, 872, 232, tab, sel_obj)
        if max_page > 0:
            self.pbtn(1004, 552, 120, 30, "上一页", lambda: self.show_equip(tab, selected, page - 1),
                      size=10, disabled=(page == 0))
            self.pbtn(1132, 552, 124, 30, f"下一页 {page+1}/{max_page+1}", lambda: self.show_equip(tab, selected, page + 1),
                      size=10, disabled=(page >= max_page))

    def _equip_items_for_tab(self, tab):
        if tab == "weapon":
            return C.WEAPONS_V3
        if tab in ("hat", "armor", "pants"):
            return [a for a in C.ARMOR_ITEMS if a["slot"] == tab]
        if tab == "skin":
            return list(C.SKINS_V3.values())
        return []

    def _find_equip_obj(self, tab, oid):
        if not oid:
            return None
        if tab == "weapon":
            return C.WEAPON_MAP.get(oid)
        if tab in ("hat", "armor", "pants"):
            return C.ARMOR_MAP.get(oid)
        return C.SKINS_V3.get(oid)

    def _item_icon_key(self, tab, it):
        if tab == "weapon":
            k = C.weapon_icon(it, "lg")
            return k if k in self.manifest else C.weapon_icon(it, "icon")
        if tab == "skin":
            if it["key"] == "default":
                return "hero2_battle"
            return f"hero_skin_{it['key']}_battle"
        k = C.armor_icon(it, "lg")
        return k if k in self.manifest else C.armor_icon(it, "icon")

    def _item_is_owned(self, tab, it):
        s = self.st
        if tab == "weapon":
            return it["id"] in s["weapons"]
        if tab in ("hat", "armor", "pants"):
            return it["id"] in s.get("owned_armor", [])
        return it["key"] in s.get("skins", ["default"])

    def _item_is_equipped(self, tab, it):
        s = self.st
        if tab == "weapon":
            return s["equipped_weapon"] == it["id"]
        if tab in ("hat", "armor", "pants"):
            return s["equip"].get(tab) == it["id"]
        return s.get("active_skin", "default") == it["key"]

    def _item_card(self, x, y, w, h, tab, it, is_sel):
        owned = self._item_is_owned(tab, it)
        eq = self._item_is_equipped(tab, it)
        accent = "#7CE8A8" if eq else ("#E8C77B" if is_sel else "#6E80A0")
        self.panel(x, y, w, h, kind="card", accent=accent, alpha=238)
        ik = self._item_icon_key(tab, it)
        click_ids = []
        t_ph = self.thumb_tk(ik, 106, 104)
        if t_ph is not None:
            click_ids.append(self.canvas.create_image(x + w / 2, y + 12, image=t_ph, anchor="n", tags=("ui",)))
        name = "本体战甲（三形态）" if it["name"] == "本体战甲（三形态进阶）" else it["name"]
        click_ids.append(self.text(x + w / 2, y + 122, name, size=11 if len(name) <= 8 else 10,
                                   color="#FFE8B0" if owned else "#C8D3EA", bold=True, anchor="n"))
        if tab == "weapon":
            stat = f"{it['wtype']}·攻+{it['atk']}·速{it['speed']}"
        elif tab == "skin":
            stat = "时装立绘" + ("（穿戴中）" if eq else "")
        else:
            stat = f"防+{it['df']} 生命+{it['hp']}"
        click_ids.append(self.text(x + w / 2, y + 145, stat, size=9, color="#9FD8FF", anchor="n"))
        tag = "穿戴中" if eq else ("已拥有" if owned else "试炼解锁")
        click_ids.append(self.text(x + w / 2, y + 170, tag, size=10, color="#7CE8A8" if eq else ("#8FD8FF" if owned else "#FFB88A"),
                                   bold=True, anchor="n"))
        # 绑定到卡片上每一个可见元素（整卡任意位置都可点击）
        for cid in click_ids:
            c = self.canvas
            c.tag_bind(cid, "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
            c.tag_bind(cid, "<Leave>", lambda e: self.canvas.configure(cursor="arrow"))
            c.tag_bind(cid, "<Button-1>", lambda e: (self.sound.play("click"), self.show_equip(tab, it["id"], getattr(self, "equip_page", 0))))

    def _equip_detail_panel(self, x, y, w, h, tab, it):
        self.panel(x, y, w, h, kind="banner", accent="#E8C77B", alpha=242)
        owned = self._item_is_owned(tab, it)
        eq = self._item_is_equipped(tab, it)
        ik = self._item_icon_key(tab, it)
        d_ph = self.thumb_tk(ik, 132, 106)
        if d_ph is not None:
            # 图标放在详情卡右侧留白处（避开右上翻页按钮与底部穿戴按钮）
            self.canvas.create_image(x + w - 82, y + 94, image=d_ph, anchor="center", tags=("ui",))
        self.ptext(x + 18, y + 12, it["name"], size=20, color="#FFE8A8", style="serif")

        # 属性与说明文字
        desc_x = x + 18
        if tab == "weapon":
            elem_s = C.SCHOOLS_V3[it["elem"]]["name"] if it.get("elem") else "无属性（纯物理）"
            style_s = "近战冲刺挥砍" if it["style"] == "melee" else "远程射击弹道"
            self.text(desc_x, y + 48, f"类型：{it['wtype']} | {style_s} | 元素：{elem_s} | 攻速：{it['speed']}（攻速越高连击段数越多！）", size=11, color="#CFE2FF")
            self.text(desc_x, y + 70, f"攻击 +{it['atk']}  防御 +{it['df']}  暴击 +{it['crit']}%  攻击附魔伤害 +{it['ench']}  吸血 {int(it.get('lifesteal',0)*100)}%", size=11, color="#FFE3A3", bold=True)
            self.text(desc_x, y + 92, "特效：" + it["special"], size=10, color="#9FE8C8")
        elif tab in ("hat", "armor", "pants"):
            set_info = C.ARMOR_SETS[it["set"]]
            self.text(desc_x, y + 48, f"部位：{ {'hat':'帽子','armor':'衣服','pants':'裤子'}[tab] }  |  防御 +{it['df']}  生命 +{it['hp']}  攻击 +{it['atk']}  攻速 +{it['speed']}  暴击 +{it['crit']}%",
                      size=11, color="#FFE3A3", bold=True)
            self.text(desc_x, y + 74, f"所属套装：【{set_info['name']}】 —— {set_info['bonus_text']}", size=11, color="#8FD8FF")
            # 当前已穿同套几件
            eq_dict = self.st["equip"]
            cnt = sum(1 for sl in ("hat", "armor", "pants") if eq_dict.get(sl) and C.ARMOR_MAP[eq_dict[sl]]["set"] == it["set"])
            self.text(desc_x, y + 98, f"当前身上同套穿戴件数：{cnt}/3（穿满 3 件立即自动触发套装羁绊与时装联动！）", size=10, color="#CFE2FF")
        else:
            self.text(desc_x, y + 48, it["desc"][:36], size=11, color="#CFE2FF")
            if len(it["desc"]) > 36:
                self.text(desc_x, y + 70, it["desc"][36:72], size=11, color="#CFE2FF")
            self.text(desc_x, y + 96, "穿戴后主页与战斗立绘立即切换为该 AI 原画皮肤，并获得皮肤属性加成。", size=10, color="#FFE3A3")

        # 解锁条件与操作按钮
        u = it.get("unlock")
        if not owned and u:
            checks, u_school = self._item_static_checks(tab, it, u)
            for idx, (txt, passed) in enumerate(checks[:3]):
                self.text(desc_x, y + 120 + idx * 19, ("[达成] " if passed else "[缺] ") + txt, size=10,
                          color="#7CE8A8" if passed else "#FF9EA8", bold=passed)
            ok_static = all(p for _, p in checks)
            btn_sub = f"试炼：{u['time']}秒内连续答对 {u['trial']} 题 · 成功后付 {u.get('gold',0)} 金币"
            self.pbtn(x + 530, y + 156, 322, 58, "开启锻造试炼（通过后领取）" if ok_static else "静态条件未达标",
                      lambda: self.start_item_forge(tab, it["id"]) if ok_static else self.show_toast(
                          "需要先完成以下基础条件再来锻造：\n\n" + "\n".join("· " + t for t, ok in checks if not ok), 600, 270),
                      sub=btn_sub if ok_static else "刷题即可积累答对题数、等级与修为",
                      size=13, accent="#FFD25E", disabled=not ok_static)
        else:
            # 已拥有
            if tab == "skin" and eq:
                # 非本体皮肤允许切回本体
                if it["key"] != "default":
                    self.pbtn(x + 560, y + 156, 280, 58, "恢复本体战甲外观", lambda: self.equip_item(tab, "default"),
                              sub="卸下时装，穿回三形态战甲", size=13, accent="#8FD8FF")
                else:
                    self.text(x + 560, y + 176, "当前正在穿戴此本体战甲", size=13, color="#7CE8A8", bold=True)
            else:
                lbl = "当前已装备穿戴中" if eq else ("立即穿上 / 切换外观" if tab == "skin" else "立即装备穿戴")
                self.pbtn(x + 560, y + 156, 280, 58, lbl, lambda: self.equip_item(tab, it["id"]),
                          sub="立即生效到属性、主页与战场", size=13, accent="#7CE8A8", disabled=eq)

    def _item_static_checks(self, tab, it, u):
        s = self.st
        checks = []
        if u.get("lv", 1) > 1:
            checks.append((f"人物等级 ≥ {u['lv']}（当前 {s['level']}）", s["level"] >= u["lv"]))
        if u.get("correct", 0) > 0:
            checks.append((f"累计答对 ≥ {u['correct']} 题（当前 {s['total_correct']}）", s["total_correct"] >= u["correct"]))
        if u.get("qi"):
            sk_q = it["id"] if it["id"] in C.SCHOOLS_V3 else (it.get("elem") or "metal")
            q_now = s["qi"].get(sk_q, 0)
            checks.append((f"{C.SCHOOLS_V3[sk_q]['name']}修为 ≥ {u['qi']}（当前 {q_now}）", q_now >= u["qi"]))
        checks.append((f"金币 ≥ {u.get('gold', 0)}（当前 {s['gold']}）", s["gold"] >= u.get("gold", 0)))
        return checks, None

    def start_item_forge(self, tab, oid):
        it = self._find_equip_obj(tab, oid)
        u = it["unlock"]
        cats = list(u.get("cats") or ["基础语法与运算"])

        def on_pass():
            s = self.st
            cost = u.get("gold", 0)
            if s["gold"] < cost:
                self.show_toast("试炼虽过，但金币不够支付炉火费了！去战斗或答题攒金币后再领吧。", 580, 220)
                return
            s["gold"] -= cost
            if tab == "weapon":
                if oid not in s["weapons"]:
                    s["weapons"].append(oid)
                s["equipped_weapon"] = oid
            elif tab in ("hat", "armor", "pants"):
                if oid not in s["owned_armor"]:
                    s["owned_armor"].append(oid)
                s["equip"][tab] = oid
            else:
                if oid not in s["skins"]:
                    s["skins"].append(oid)
                s["active_skin"] = oid

            # 防具穿戴后自动套装联动时装
            auto_skin_msg = self._apply_set_auto_skin()
            self.stats = C.player_stats_v3(s)
            self.save_state()
            self.sound.play("win")
            self.show_toast(f"恭喜锻造/缔结成功！已自动穿戴【{it['name']}】！{auto_skin_msg}\n该模型外观已同步到主页与战斗舞台。", 620, 240)
            self.show_equip(tab, oid, self.equip_page)

        self.start_trial(f"锻造试炼 · {it['name']}", {"cats": cats, "count": u["trial"], "time": u["time"]}, on_pass)

    def equip_item(self, tab, oid):
        s = self.st
        if tab == "weapon":
            if oid in s["weapons"]:
                s["equipped_weapon"] = oid
        elif tab in ("hat", "armor", "pants"):
            if oid in s["owned_armor"]:
                s["equip"][tab] = oid
        else:
            if oid in s["skins"]:
                s["active_skin"] = oid
        auto_skin_msg = self._apply_set_auto_skin()
        self.stats = C.player_stats_v3(s)
        self.save_state()
        self.sound.play("ok")
        self.show_equip(tab, oid, self.equip_page)

    def _apply_set_auto_skin(self):
        """若穿满 wood / fire 三件套且当前没穿高级皮肤冲突，自动换上对应时装；divine 套优先换圣辉或深渊。"""
        st = self.st
        eq = st["equip"]
        sets = [C.ARMOR_MAP[eq[s]]["set"] for s in ("hat", "armor", "pants") if eq.get(s) and eq[s] in C.ARMOR_MAP]
        extra = ""
        for target_set, sk_key in (("wood", "wood"), ("fire", "fire")):
            if sets.count(target_set) == 3:
                if sk_key not in st["skins"]:
                    st["skins"].append(sk_key)
                    extra += f"\n集齐三件套自动解锁【{C.SKINS_V3[sk_key]['name']}】时装！"
                st["active_skin"] = sk_key
                break
        if sets.count("divine") == 3:
            if "light" not in st["skins"]:
                st["skins"].append("light")
            if "dark" not in st["skins"]:
                st["skins"].append("dark")
            # 神魔套自动配圣辉（保持亮白高贵，可在衣橱手切深渊魔神）
            st["active_skin"] = "light"
            extra += "\n集齐神魔圣冕套！已解锁【圣辉太阳神】与【深渊魔神】双时装，可在衣橱自由切换！"
        return extra

    def draw_workshop_stage_dynamic(self, t):
        """装备工坊左侧舞台的动态主角立绘（换装立即可见 + 呼吸浮动）。"""
        c = self.canvas
        cx, feet_y = 198, 520
        if "vfx_magic_circle_ring" in self.manifest:
            ph = self.sprite_tk("vfx_magic_circle_ring", scale=0.56, angle=t * 15, alpha=0.65)
            c.create_image(cx, feet_y - 10, image=ph, anchor="center", tags=("dyn",))
        skin_key = C.hero_base_asset_key(self.st)
        pose_key = skin_key if skin_key.startswith("hero_skin") else f"{skin_key}_battle"
        ph = self.sprite_tk(pose_key, scale=0.86 + math.sin(t * 2.5) * 0.012, angle=math.sin(t * 1.2) * 1.5)
        c.create_image(cx, feet_y, image=ph, anchor="s", tags=("dyn",))
        # 悬浮武器图标在右侧
        wpn = self.stats["wpn"]
        wk = C.weapon_icon(wpn, "icon")
        if wk in self.manifest:
            w_ph = self.sprite_tk(wk, scale=0.62, angle=math.sin(t * 2) * 8)
            c.create_image(cx + 96, 290 + math.sin(t * 2.4) * 8, image=w_ph, anchor="center", tags=("dyn",))

    # ==================================================================
    # 五、属性加点面板（支持手动 + 自动分配 + 全属性条 + 克制速查）
    # ==================================================================
    def show_stats_panel(self):
        self.screen = "stats_panel"
        s = self.st
        st = self.stats
        self.clear_screen()
        self.set_bg("map9")
        self.panel(0, 62, 1280, 738, kind="card", accent="#FFD25E", alpha=238, tags=("bg",))
        self.top_bar("属性面板与加点 · 主角升级全属性成长 · 技能随等级自动变强", self.show_home)

        self.panel(24, 80, 600, 700, kind="banner", accent="#E8C77B", alpha=235)
        self.ptext(44, 94, f"{s['name']}  ·  Lv.{s['level']} 属性总览", size=22, color="#FFE8A8", style="serif")
        rows = [
            ("生命值上限", f"{st['max_hp']}", "#FF8E9E"),
            ("法力值上限 MP", f"{st['max_mp']}", "#78CFFF"),
            ("攻击力 ATK", f"{st['atk']}", "#FFD25E"),
            ("防御力 DEF", f"{st['df']}", "#8FD8FF"),
            ("攻击速度 SPD", f"{st['speed']}（每 100 速额外连击 +1）", "#7EF9E1"),
            ("暴击率 / 暴击伤害", f"{st['crit']}%  /  {st['crit_dmg']}%", "#FF9C6B"),
            ("攻击附魔伤害", f"+{st['enchant']} 元素附伤（普攻触发）", "#B5FF3D"),
            ("偷取 / 每回合回复", f"{int(st['lifesteal']*100)}%  /  {st['regen']} 生命", "#C88BFF"),
            ("技能等级加成", f"×{st['level_skill_mult']:.2f}（随等级自动成长）", "#FFD25E"),
        ]
        for i, (k, v, col) in enumerate(rows):
            yy = 144 + i * 44
            self.text(46, yy, k, size=12, color="#C9D8F5", bold=True)
            self.text(214, yy, str(v), size=12, color=col, bold=True)
            # 小进度装饰条
            if i < 4:
                self._bar(46, yy + 29, 530, 5, min(1.0, (st["max_hp"] / 2500 if i == 0 else (st["max_mp"] / 900 if i == 1 else (st["atk"] / 900 if i == 2 else st["df"] / 500)))), "#172236", col)

        # 属性点分配
        self.panel(46, 548, 556, 218, kind="gold", accent="#FFD25E", alpha=240)
        self.text(62, 564, f"可用属性点：{s.get('stat_points', 0)} 点", size=12, color="#FFE8A8", bold=True)
        self.pbtn(46 + 236, 558, 306, 38, f"当前分配：{C.AUTO_ALLOC_MODES.get(s.get('auto_alloc'), '')}（点击切换）", self.cycle_auto_alloc, size=10)
        manual_btns = [
            ("力量 +攻击", "bonus_atk", "+4.5 攻/点"),
            ("体魄 +生命", "bonus_hp", "+18 血/点"),
            ("坚韧 +防御", "bonus_df", "+4.5 防/点"),
            ("疾风 +攻速", "bonus_speed", "+6 速/点"),
        ]
        for i, (lbl, key, sub) in enumerate(manual_btns):
            self.pbtn(58 + (i % 2) * 270, 612 + (i // 2) * 66, 256, 54, lbl, lambda k=key: self.manual_add_point(k),
                      sub=sub + "（每次 +1 点）", size=12, disabled=(s.get("stat_points", 0) <= 0), accent="#FFD25E")

        # 右侧十系克制与神格状态一览
        self.panel(640, 80, 616, 700, kind="card", accent="#8FD8FF", alpha=235)
        self.ptext(660, 94, "十系元素克制矩阵速查 & 神格觉醒状态", size=20, color="#D8F0FF", style="serif")
        self.text(660, 132, "规则：克制伤害 ×1.38 倍，被克伤害 ×0.78 倍；光与恶魔双向互克", size=10, color="#FFE3A3")
        for i, sk in enumerate(C.SCHOOL_ORDER_V3):
            info = C.SCHOOLS_V3[sk]
            col, row = i % 2, i // 2
            x, y = 660 + col * 296, 168 + row * 116
            evo = s["school_evo"].get(sk, False)
            self.panel(x, y, 286, 104, kind="banner", accent=info["color"], alpha=220)
            self.text(x + 12, y + 11, f"{info['short']}系 → {info['evo_name']}", size=10, color=info["light"], bold=True)
            st_s = "已觉醒" if evo else "未神格"
            self.text(x + 272, y + 10, st_s, size=10, color="#7CE8A8" if evo else "#B8C5E2", anchor="ne", bold=True)
            strong_n = "、".join(C.SCHOOLS_V3[k]["short"] for k in C.STRONG.get(sk, []))
            self.text(x + 12, y + 40, f"克制目标：{strong_n or '无'}（+38%）", size=10, color="#9FE8C8")
            weak_n = "、".join(C.SCHOOLS_V3[k]["short"] for k in C.SCHOOL_ORDER_V3 if sk in C.STRONG.get(k, []))
            self.text(x + 12, y + 64, f"被谁克制：{weak_n or '无'}", size=10, color="#FFB4A8")

    def manual_add_point(self, key):
        s = self.st
        if s.get("stat_points", 0) <= 0:
            return
        s["stat_points"] -= 1
        if key == "bonus_speed":
            s["bonus_speed"] += 6
        else:
            s[key] = s.get(key, 0) + 1
        self.stats = C.player_stats_v3(s)
        self.save_state()
        self.show_stats_panel()

    # ==================================================================
    # 六、冒险帮助与重开存档
    # ==================================================================
    def show_help_v3(self):
        self.screen = "help"
        self.clear_screen()
        self.set_bg("map1")
        self.top_bar("冒险指南 · V3 神格觉醒版玩法速览", self.show_home)
        self.panel(40, 84, 1200, 696, kind="card", accent="#E8C77B", alpha=238)
        lines = [
            "1. 【题库扩容】题库已从 1 万扩充至 21,500 题（文件异常与面向对象由 42 题扩充到 1542 题），全部题目答案经 Python 实机验证。",
            "2. 【十系神格】金→钻石系、草(木)→藤蔓系、水→海洋系、火→岩浆系、土→山岳系、光→太阳神阿波罗、恶魔→路西法，",
            "    并新增【精灵系】【毒系】【动物系（恶魔果实动物变身流）】。十系互相克制，战斗前看属性提示可打 1.38 倍伤害！",
            "3. 【技能丰富】每系 5 个主动技能（近战 / 远攻 / 召唤 / 附魔 / 奥义），学派神格进化后可突破【神阶 Lv4】专属神名大招。",
            "    召唤系会把召唤神立绘留在场上 3~4 回合自动助战；附魔系给武器缠绕元素持续附加伤害并增强攻速；攻速决定普攻连击段数！",
            "4. 【四槽装备与皮肤】武器/帽子/衣服/裤子都有独立 3D 模型图标与不同属性皮肤，另有 5 套主角时装立绘皮肤可切换。",
            "    所有装备必须【做题试炼】获取，绝不用纯金币直接买神装；穿齐同套 3 件自动解锁专属时装立绘！",
            "5. 【动态战斗】主角有攻击/施法/受击动作姿态、贝塞尔弧线突进残影、受击闪白红闪、大招 Cut-in 横幅、震屏顿帧与专属属性特效。",
            "    鼠标悬停或点击主角可互动对话；43 只七档怪物（普通D/C/B/A、鬼级、半神级、灭世级）各有 3 个专属招式、蓄力大招与半血狂暴！",
            "6. 【属性自动成长】主角升级生命/攻击/防御自动提升，所有技能威力随等级额外增加；属性点支持 5 种自动加点模式或手动分配。",
            "7. 【备考闭环】战斗答对出招、答错给怪物反扑机会并记入错题本；解析页附带【相关知识点 + 易混概念 + 配套代码例子】，二级稳过！",
        ]
        for i, ln in enumerate(lines):
            self.text(68, 108 + i * 38, ln, size=12, color="#E6EEFF" if i % 2 == 0 else "#C9D8F5")

        # 二级获证规则提醒
        self.panel(68, 536, 700, 150, kind="gold", accent="#FFD25E", alpha=240)
        self.ptext(86, 548, "全国计算机二级 Python 获证硬指标", size=18, color="#FFE8A8", style="serif")
        self.text(86, 590, "科目代码 66，120 分钟，满分 100 分：选择题 40 题 40 分（公共基础 10 + Python 30）。", size=11, color="#FFF2CC")
        self.text(86, 616, "【必须总分 ≥ 60 分 且 选择题得分 ≥ 20 分】双达标才能拿证，所以刷题既涨战力又直接决定证书！",
                  size=11, color="#FFB88A", bold=True)

        self.pbtn(910, 556, 290, 54, "重置存档重新开始（慎点）", self.confirm_reset_save, size=12, accent="#FF6B6B", bg=(70, 28, 36), bg2=(38, 14, 20))
        self.pbtn(910, 628, 290, 54, "返回主页继续冒险", self.show_home, size=13, accent="#7CE8A8")

    def confirm_reset_save(self):
        top = self.open_dialog("确认重置存档", 560, 250)
        self.dlg_label(top, "确定要清空所有等级、装备、时装、宠物与通关进度吗？\n（题库与错题本文件不受影响，此操作不可撤销）", 34, 40, 13, "#FFD2D2")
        self.dlg_button(top, "取消", 80, 170, 170, 48, lambda: self.close_dialog(top), "#2E4A7A")
        def do_reset():
            self.st = C.default_state_v3(self.st)
            self.stats = C.player_stats_v3(self.st)
            self.save_state()
            self.close_dialog(top)
            self.show_home()
        self.dlg_button(top, "我确定清空重来", 310, 170, 190, 48, do_reset, "#8C2F3E")

    # ---------------- 工具方法 ----------------
    def _bar(self, x, y, w, h, ratio, bg_hex, fg_hex, tags=("ui",)):
        c = self.canvas
        ratio = max(0.0, min(1.0, ratio))
        c.create_rectangle(x, y, x + w, y + h, fill=bg_hex, outline="#263654", tags=tags)
        if ratio > 0:
            c.create_rectangle(x, y, x + w * ratio, y + h, fill=fg_hex, outline="", tags=tags)


def C_SCHOOL_DARK(info):
    return C_HEX_DARK(info["color"])


def C_HEX_DARK(hex_col):
    r, g, b = rgb(hex_col)
    return f"#{int(r*0.28):02x}{int(g*0.28):02x}{int(b*0.32):02x}"


def rgb_tuple(hex_col, dark=1.0):
    r, g, b = rgb(hex_col)
    return f"#{int(r*dark):02x}{int(g*dark):02x}{int(b*dark):02x}"


def skill_fx_desc(sk):
    """把技能特效参数转成中文战斗说明。"""
    k = sk["kind"]
    fx = sk.get("fx", {})
    parts = []
    if k == "melee":
        parts.append("近战突刺斩击")
    elif k == "ranged":
        hits = fx.get("hits", 1)
        parts.append(f"远程属性弹道连射×{hits}" if hits > 1 else "远程属性能量弹")
    elif k == "summon":
        parts.append(f"召唤神祇登场，驻场 {fx.get('summon_turns', 3)} 回合每回合助战")
    elif k == "enchant":
        parts.append(f"武器附魔持续 {fx.get('enchant_turns', 4)} 回合，普攻追加元素附伤")
    else:
        parts.append("终极奥义，全屏毁灭打击")
    names = {"burn": "灼烧", "poison": "剧毒", "freeze": "冰冻", "stun": "眩晕", "bleed": "流血",
             "curse": "诅咒降防", "shield": "护盾", "lifesteal": "吸血", "heal_ratio": "生命汲取", "haste": "提速"}
    for key, cn in names.items():
        if key in fx and fx[key]:
            if key == "shield":
                parts.append(f"护盾+{int(fx[key]*100)}%")
            elif key in ("heal_ratio", "lifesteal"):
                parts.append(f"{cn}{int(fx[key]*100)}%")
            elif key == "haste":
                parts.append(f"攻速+{fx[key]}")
            else:
                parts.append(f"{cn}{fx[key]}回合")
    if fx.get("pierce"):
        parts.append(f"无视{int(fx['pierce']*100)}%防御")
    return "、".join(parts)


def bind_screens(cls):
    for name, val in list(ScreensMixin.__dict__.items()):
        if not name.startswith("__") and callable(val):
            setattr(cls, name, val)
