# -*- coding: utf-8 -*-
"""
V3 核心界面与动画基础设施：挂到 LegendGame 类上的通用方法。
提供：美术字/美术按钮/面板绘制、PIL 立绘变换缓存、鼠标互动追踪、全局主循环 tick。
"""
import json
import math
import pathlib
import random
import time
import tkinter as tk
from PIL import Image, ImageEnhance, ImageTk

import v3_content as C
from v3_render import UIRenderer, rgb

PROJ_DIR = pathlib.Path(__file__).resolve().parent
FONT_UI = "Noto Sans SC"
FONT_MONO = "Consolas"


def _bind_helpers(g, app):
    """将通用方法绑定到 LegendGame 实例所属的类上。g 为 game_gui 模块。"""
    cls = app

    # ---------------- PIL 立绘加载与动态变换 ----------------
    def pil_src(self, key):
        cache = self._pil_cache
        if key not in cache:
            rel = self.manifest.get(key)
            if not rel:
                return None
            p = PROJ_DIR / rel
            if not p.exists():
                return None
            cache[key] = Image.open(p).convert("RGBA")
        return cache[key]

    def sprite_tk(self, key, scale=1.0, angle=0.0, alpha=1.0, flip=False, bright=1.0, max_px=None):
        """返回缓存的 PhotoImage（直接缓存最终 Tk PhotoImage，避免每帧重建导致的 CPU 满载）。
        缓存强引用保证 Tk 图片句柄存活，上限约 360 张自动淘汰最早项。"""
        src = self.pil_src(key)
        if src is None:
            src = self._fallback_orb()
        if max_px is not None:
            fb = getattr(self, "_fit_base_cache", None)
            if fb is None:
                fb = self._fit_base_cache = {}
            fkey = (key, int(max_px))
            if fkey not in fb:
                base = src.copy()
                base.thumbnail((int(max_px), int(max_px)), Image.LANCZOS)
                fb[fkey] = base
                if len(fb) > 600:
                    for ok in list(fb.keys())[:200]:
                        fb.pop(ok, None)
            src = fb[fkey]
        # 适度量化步长，使正弦微摆动稳定命中缓存
        qs = round(max(0.1, scale) / 0.04)
        qa = int(round(angle / 4.0) * 4)
        qalpha = round(max(0.0, min(1.0, alpha)) * 20)
        qb = round(bright * 10)
        tkey = ("sp", key, qs, qa, qalpha, flip, qb, int(max_px or 0))
        ph = self._sprite_cache.get(tkey)
        if ph is None:
            ratio = qs * 0.04
            nw, nh = max(2, int(src.width * ratio)), max(2, int(src.height * ratio))
            if (nw, nh) == (src.width, src.height) and qa == 0 and qalpha == 20 and qb == 10 and not flip:
                work = src
            else:
                work = src.resize((nw, nh), Image.BILINEAR) if (nw, nh) != (src.width, src.height) else src.copy()
                if flip:
                    work = work.transpose(Image.FLIP_LEFT_RIGHT)
                if qa != 0:
                    work = work.rotate(qa, resample=Image.BILINEAR, expand=True)
                if qb != 10:
                    work = ImageEnhance.Brightness(work).enhance(qb / 10.0)
                if qalpha < 20:
                    a = work.getchannel("A").point(lambda v, f=qalpha / 20.0: int(v * f))
                    work.putalpha(a)
            ph = ImageTk.PhotoImage(work)
            self._sprite_cache[tkey] = ph
            if len(self._sprite_cache) > 360:
                for k in list(self._sprite_cache.keys())[:120]:
                    self._sprite_cache.pop(k, None)
        return ph

    def _fallback_orb(self):
        im = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
        from PIL import ImageDraw
        d = ImageDraw.Draw(im)
        d.ellipse([5, 5, 55, 55], fill=(120, 200, 255, 220), outline=(255, 255, 255, 255), width=3)
        return im

    # ---------------- 美术文字 / 面板 / 按钮 ----------------
    def ptext(self, x, y, s, size=14, color="#FFFFFF", style="sans", anchor="nw",
              stroke=0, stroke_color="#141C2C", glow=None, grad=None, tags=("ui",)):
        im = self.ui.text_pil(s, size=size, color=color, style=style, stroke=stroke,
                              stroke_color=stroke_color, glow=glow, grad=grad)
        ph = self.ui.button_photo(im)  # PhotoImage 缓存复用
        w, h = im.width, im.height
        ax = {"nw": 0, "w": 0, "sw": 0, "n": -w / 2, "center": -w / 2, "s": -w / 2,
              "ne": -w, "e": -w, "se": -w}.get(anchor, 0)
        ay = {"nw": 0, "n": 0, "ne": 0, "w": -h / 2, "center": -h / 2, "e": -h / 2,
              "sw": -h, "s": -h, "se": -h}.get(anchor, 0)
        return self.canvas.create_image(x + ax, y + ay, image=ph, anchor="nw", tags=tags)

    def panel(self, x, y, w, h, kind="card", accent="#C9A45C", alpha=228, cut=0, tags=("ui",),
              fill=None, outline=None, width=2, **kw):
        # 双签名兼容：旧界面传四角坐标与 fill/outline 时，走原平滑圆角矩形
        if fill is not None or outline is not None:
            if not isinstance(tags, tuple):
                tags = ("ui", tags) if tags else ("ui",)
            elif "ui" not in tags:
                tags = tags + ("ui",)
            tlist = list(tags)
            tlist.append("ui") if "ui" not in tlist else None
            return _round_rect_legacy(self.canvas, x, y, w, h, min(16, max(0, int(min(abs(w-x), abs(h-y)) * 0.08))),
                                      fill=fill or "#16233C", outline=outline or "#5E82C9", width=width, tags=tuple(dict.fromkeys(tlist)))
        ph, pad = self.ui.panel_photo(w, h, kind, accent, alpha, cut)
        return self.canvas.create_image(x - pad, y - pad, image=ph, anchor="nw", tags=tags)

    def thumb_tk(self, key, max_w, max_h):
        """把任意尺寸素材等比缩进 (max_w, max_h) 框内并缓存 PhotoImage，防止原画尺寸撑爆 UI。"""
        if key not in self.manifest:
            return None
        ck = ("thumb", key, int(max_w), int(max_h))
        if ck in self.ui.tk_cache:
            return self.ui.tk_cache[ck]
        src = self.pil_src(key)
        if src is None:
            return None
        im = src.copy()
        im.thumbnail((int(max_w), int(max_h)), Image.LANCZOS)
        ph = tk.PhotoImage(data=_png_bytes_local(im))
        self.ui.tk_cache[ck] = ph
        return ph

    def pbtn(self, x, y, w, h, label, cmd, sub=None, accent="#E8C77B", bg=(34, 52, 86), bg2=(18, 30, 54),
             size=13, icon_key=None, selected=False, disabled=False, align="center", tags=("ui",)):
        icon_pil = self.pil_src(icon_key) if icon_key else None
        im = self.ui.button_pil(w, h, label, sub=sub, accent=accent, bg=bg, bg2=bg2, icon_pil=icon_pil,
                                size=size, selected=selected, disabled=disabled, align=align)
        ph = self.ui.button_photo(im)
        c = self.canvas
        item = c.create_image(x, y, image=ph, anchor="nw", tags=tags)
        c.tag_bind(item, "<Enter>", self._btn_enter_bind(item, icon_pil, (x, y, w, h, label, sub, accent, bg, bg2, size, selected, disabled, align, tags), cmd, disabled))
        c.tag_bind(item, "<Leave>", self._btn_leave_bind(item, ph))
        if not disabled and cmd is not None:
            c.tag_bind(item, "<Button-1>", lambda e, fn=cmd: (self.sound.play("click"), fn()))
        return item

    def _btn_enter_bind(self, item, icon_pil, params, cmd, disabled):
        def _enter(e):
            self.canvas.configure(cursor="hand2" if not disabled else "arrow")
            if not disabled:
                (x, y, w, h, label, sub, accent, bg, bg2, size, selected, disabled_v, align, tags) = params
                b1 = tuple(min(255, int(v * 1.38 + 8)) for v in bg)
                im2 = self.ui.button_pil(w, h, label, sub=sub, accent=accent, bg=b1, bg2=bg2, icon_pil=icon_pil,
                                         size=size, selected=selected, disabled=False, align=align, hover=True)
                ph2 = self.ui.button_photo(im2)
                self._hover_refs[item] = ph2
                self.canvas.itemconfig(item, image=ph2)
        return _enter

    def _btn_leave_bind(self, item, ph):
        def _leave(e):
            self.canvas.configure(cursor="arrow")
            self._hover_refs.pop(item, None)
            try:
                self.canvas.itemconfig(item, image=ph)
            except Exception:
                pass
        return _leave

    # 兼容旧代码的 self.button(...) 与 self.text(...)：所有旧界面也自动升级为美术按钮和 Noto 字体
    def button_compat(self, x, y, w, h, label, cmd, bg="#1C2F52", outline="#5E82C9", fg="#F2F6FF",
                      size=12, icon=None, accent=None, sub=None, disabled=False, small_bg=None, extra_tag=None):
        tags = ("ui", extra_tag) if extra_tag else ("ui",)
        acc_hex = accent if isinstance(accent, str) else (outline if outline else "#C9A45C")
        # 将旧按钮背景 hex 转为 RGB 元组
        b_rgb = rgb(bg, (28, 47, 82))
        b2_rgb = rgb(small_bg, tuple(max(0, int(v * 0.62)) for v in b_rgb))
        icon_key = icon if icon in self.manifest else None
        # 限制过小的字号保证 Noto 清晰度
        return self.pbtn(x, y, w, h, label, cmd if not disabled else None, sub=sub, accent=acc_hex or "#C9A45C",
                         bg=b_rgb, bg2=b2_rgb, size=max(10, size), icon_key=icon_key, disabled=disabled, tags=tags)

    def text_compat(self, x, y, s, size=13, color="#EDF2FF", anchor="nw", bold=False, width=0, tag="ui", mono=False):
        family = "Consolas" if mono else FONT_UI
        font = (family, size, "bold") if bold else (family, size)
        # 已手动折行（含换行符）的文本不再触发 Tk 二次宽度折行；未手动折行的适当放宽宽度
        use_w = int(width) if width else 0
        return self.canvas.create_text(x, y, text=s, fill=color, anchor=anchor, font=font, width=use_w, tags=(tag,))

    def top_bar_v3(self, title, back_cmd=None, subtitle=None):
        c = self.canvas
        self.panel(0, -6, 1280, 68, kind="banner", accent="#E5C37E", alpha=248, tags=("ui",))
        c.create_rectangle(0, 60, 1280, 62, fill="#C9A45C", outline="", tags=("ui",))
        t_size = 20 if len(title) <= 16 else (17 if len(title) <= 24 else 15)
        self.ptext(20, 16, title, size=t_size, color="#FFE5A3", style="serif", grad=("#FFF4CF", "#E8B85A"))
        s = self.st
        info = f"Lv.{s['level']} {s.get('name', '')}   金币 {s['gold']}   晶石 {s['crystals']}   答对 {s.get('total_correct', 0)}"
        self.ptext(844, 22, info, size=11, style="sans", color="#DCE7FF", anchor="ne")
        if back_cmd:
            self.pbtn(862, 11, 124, 38, "返回主页", back_cmd, size=11, accent="#E8C77B")
        self.pbtn(994, 11, 128, 38, "音效:" + ("开" if self.sound.enabled else "关"), self.toggle_sound,
                  size=11, accent="#7FD8FF", bg=(24, 46, 72), bg2=(14, 26, 46))
        self.pbtn(1130, 11, 134, 38, "冒险帮助", self.show_help_v3 if hasattr(self, "show_help_v3") else back_cmd,
                  size=11, accent="#8FD8FF")

    def set_bg_v3(self, map_key):
        """设置全屏底图（支持传 'map8' 或 'map8_bg'）。"""
        key = map_key if map_key.endswith("_bg") else f"{map_key}_bg"
        if key not in self.manifest:
            key = "map1_bg"
        self.canvas.create_image(0, 0, image=self.img(key), anchor="nw", tags=("bg",))

    # ---------------- 鼠标互动 ----------------
    def on_mouse_motion_v3(self, event):
        self.mouse_pos = (event.x, event.y)

    def on_canvas_click_v3(self, event):
        """点击舞台角色触发专属互动动作（非按钮区域）。"""
        x, y = event.x, event.y
        if self.screen == "home":
            # 主角区域（舞台中心约 x=230, y=430）
            if 90 <= x <= 370 and 180 <= y <= 640:
                self.hero_boop("home", x, y)
        elif self.screen == "battle" and self.battle and 270 <= x <= 510 and 150 <= y <= 465:
            self.hero_boop("battle", x, y)

    def hero_boop(self, where, x, y):
        now = time.monotonic()
        if now - getattr(self, "_last_boop", 0) < 0.7:
            return
        self._last_boop = now
        self.boop_until = now + 0.65
        lines = [
            "逻辑清晰，剑锋所指皆为真理！",
            "Python 二级，我们稳拿优秀！",
            "多敲代码多总结，手感自然来！",
            "列表字典玩得转，天底下没有难题！",
            "别怕错题，错题本是登神长阶！",
        ]
        self.boop_text = random.choice(lines)
        self.burst_particles(235 if where == "home" else x, 360 if where == "home" else y,
                             "#FFE08A", 36, 240)
        self.sound.play("ok")
        if where == "battle" and self.battle and not self.battle.get("over"):
            self.push_battle_log(f"【互动】{self.st['name']}：{self.boop_text}", "#FFE08A")

    # ---------------- 全局主循环 ----------------
    def tick_v3(self):
        now = time.monotonic()
        dt = min(0.06, now - self.last_tick)
        self.last_tick = now
        t = now - self.start_time
        c = self.canvas

        # 1. 执行时间轴动作（战斗与升级等非阻塞编排）
        tl = getattr(self, "timeline", None)
        if tl is not None:
            due = [it for it in tl if it["at"] <= now]
            if due:
                self.timeline = [it for it in tl if it["at"] > now]
                for it in due:
                    try:
                        it["fn"]()
                    except Exception as exc:
                        print("[timeline 动作异常]", exc)

        # 2. 清理上一帧动态画布对象后更新引用池（先删画布项再释放图片引用，安全无悬空）
        c.delete("dyn")
        c.delete("cutin")
        self._frame_photos.clear()

        try:
            if self.screen == "home":
                self.draw_home_stage_dynamic(t)
            elif self.screen == "battle" and self.battle:
                self.draw_battle_dynamic(t, dt)
            elif self.screen == "weapons":  # 装备工坊（新版）
                self.draw_workshop_stage_dynamic(t)
            elif self.screen == "stats_panel":
                pass
            elif self.screen == "cinema_play":
                if hasattr(self, "tick_cinema"):
                    self.tick_cinema(dt, t)
            # 粒子与光环（旧界面也继续使用）
            self._update_fx_lists(dt, c)

            # 旧考试计时器
            if self.screen == "exam" and self.exam and not self.exam.get("submitted"):
                self.update_exam_timer()
        except Exception as exc:
            print("[tick_v3 绘制异常]", exc)

        # 保证层级：背景 < 动态角色与特效 < 固定 UI < 大招特写横幅
        c.tag_lower("bg")
        c.tag_lower("dyn", "ui")
        c.tag_raise("ui")
        c.tag_raise("cutin")

        self.root.after(33, self.tick)

    def _update_fx_lists(self, dt, c):
        """兼容旧版粒子/光环列表的轻量更新（不干扰新特效）。"""
        # 新版自管理粒子列表 self.particles_v3（元素色拖尾光点）
        pv = getattr(self, "particles_v3", None)
        if pv is not None:
            alive = []
            for p in pv:
                p["life"] += dt
                if p["life"] < p["max"]:
                    p["x"] += p["vx"] * dt
                    p["y"] += p["vy"] * dt
                    p["vy"] += p.get("grav", 160) * dt
                    r = max(1.5, p["r"] * (1 - p["life"] / p["max"]))
                    c.create_oval(p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r,
                                  fill=p["color"], outline="", tags=("dyn",))
                    alive.append(p)
            self.particles_v3 = alive
        # 旧版 self.particles 若存在仍绘制（旧界面兼容）
        if getattr(self, "particles", None):
            alive_old = []
            for p in self.particles:
                p["life"] = p.get("life", 0) + dt
                if p["life"] < p.get("max", 0.8):
                    p["x"] += p.get("vx", 0) * dt
                    p["y"] += p.get("vy", 0) * dt
                    p["vy"] = p.get("vy", 0) + 120 * dt
                    r = max(1.5, p.get("r", 4) * (1 - p["life"] / p.get("max", 0.8)))
                    c.create_oval(p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r,
                                  fill=p.get("color", "#FFD66E"), outline="", tags=("dyn",))
                    alive_old.append(p)
            self.particles = alive_old
        # 旧版飘字 self.floats 与光环 self.rings（宠物/天赋/试炼等界面反馈仍需要）
        if getattr(self, "floats", None):
            alive_fl = []
            for f in self.floats:
                f["life"] = f.get("life", 0) + dt
                if f["life"] < f.get("max", 1.15):
                    f["y"] -= 28 * dt
                    self.text(f["x"], f["y"], f.get("text", ""), size=f.get("size", 18), color=f.get("color", "#FFE066"), bold=True, anchor="center", tag="dyn")
                    alive_fl.append(f)
            self.floats = alive_fl
        self.slashes = []
        self.projectiles = []

    # ---------------- 精确 Tk 文字测量与居中裁切封面图 ----------------
    def _tk_font_obj(self, size=10, bold=False):
        import tkinter.font as tkfont
        ck = (int(size), bool(bold))
        cache = getattr(self, "_tkf_cache", None)
        if cache is None:
            cache = self._tkf_cache = {}
        if ck not in cache:
            cache[ck] = tkfont.Font(family=FONT_UI, size=int(size), weight="bold" if bold else "normal")
        return cache[ck]

    def tk_wrap(self, text, size=10, max_w=220, bold=False, max_lines=4):
        """用 Tk 字体对象的 measure 做像素级折行，测量与最终渲染 100% 同源，绝不超宽。"""
        f = self._tk_font_obj(size, bold)
        lines = []
        for para in str(text).split("\n"):
            cur = ""
            for ch in para:
                if cur and f.measure(cur + ch) > max_w:
                    if ch in "，。！？；：、）】》”’％":
                        lines.append(cur + ch)
                        cur = ""
                        continue
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
            lines.append(cur)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and f.measure(last + "…") > max_w:
                last = last[:-1]
            lines[-1] = (last or "") + "…"
        return lines

    def tk_lines(self, x, y, text, size=10, color="#EDF2FF", bold=False, max_w=220, max_lines=4, gap=None, tag="ui"):
        """逐行 create_text 绘制，行距与每行位置完全可控，不会被 Tk 内部二次折行打乱。"""
        lines = self.tk_wrap(text, size, max_w, bold, max_lines)
        f = self._tk_font_obj(size, bold)
        lh = gap if gap is not None else (f.metrics("linespace") + 2)
        font_t = (FONT_UI, int(size), "bold") if bold else (FONT_UI, int(size))
        ids = []
        for i, ln in enumerate(lines):
            ids.append(self.canvas.create_text(x, y + i * lh, text=ln, fill=color, anchor="nw", font=font_t, tags=(tag,)))
        return ids

    def cover_photo(self, key, w, h):
        """按目标宽高比居中偏上裁切整幅风景并缩放，缓存 PhotoImage，避免只露出左上角黑天。"""
        ck = ("cover", key, int(w), int(h))
        if ck in self.ui.tk_cache:
            return self.ui.tk_cache[ck]
        src = self.pil_src(key) or self.pil_src(key + "_bg")
        if src is None:
            return None
        sw, sh = src.size
        tr = w / h
        if sw / sh > tr:
            nw = int(sh * tr)
            x0 = max(0, (sw - nw) // 2)
            box = (x0, 0, x0 + nw, sh)
        else:
            nh = int(sw / tr)
            y0 = max(0, int((sh - nh) * 0.30))
            box = (0, y0, sw, min(sh, y0 + nh))
        im = src.crop(box).convert("RGBA").resize((int(w), int(h)), Image.LANCZOS)
        ph = ImageTk.PhotoImage(im)
        self.ui.tk_cache[ck] = ph
        return ph

    # 挂在类上的方法名映射表
    cls.pil_src = pil_src
    cls.sprite_tk = sprite_tk
    cls.thumb_tk = thumb_tk
    cls.ptext = ptext
    cls.panel = panel
    cls.pbtn = pbtn
    cls._btn_enter_bind = _btn_enter_bind
    cls._btn_leave_bind = _btn_leave_bind
    cls._fallback_orb = _fallback_orb
    cls.button = button_compat
    cls.text = text_compat
    cls.top_bar = top_bar_v3
    cls.set_bg = set_bg_v3
    cls.tick = tick_v3
    cls.on_mouse_motion_v3 = on_mouse_motion_v3
    cls.on_canvas_click_v3 = on_canvas_click_v3
    cls.hero_boop = hero_boop
    cls.tick_v3 = tick_v3
    cls._update_fx_lists = _update_fx_lists
    cls._tk_font_obj = _tk_font_obj
    cls.tk_wrap = tk_wrap
    cls.tk_lines = tk_lines
    cls.cover_photo = cover_photo


def _png_bytes_local(im):
    import base64
    import io
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue())


def _round_rect_legacy(c, x1, y1, x2, y2, r, **kwargs):
    """复刻旧版 round_rect 多边形圆角矩形，兼容旧版 self.panel 四角坐标调用。"""
    pts = [x1+r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y2-r, x2, y2,
           x2-r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y1+r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kwargs)
