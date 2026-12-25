# -*- coding: utf-8 -*-
"""
美术渲染引擎（V4 · 原神风重构）：
- 字体：标题使用 Noto Serif SC 中等偏细字重（500~600），正文/按钮统一 Noto Sans SC Medium；
  不再使用商业书法体/重黑粗体，去掉粗黑描边（stroke 默认 0），阴影改为 1px 低透明度轻投影。
- 配色：低饱和象牙白 #ECE5D8、淡金 #D3BC8E、石板蓝灰半透明底 (28,35,48)；
  面板为 1px 细金边 + 极小菱形角点缀（去掉外发光与粗四角 L 标）；
  按钮选中态为原神标志性米白底 (#EAE0C8) 深棕字，未选中为深石板蓝底象牙白字。
所有绘制均通过独立 RGBA 图层 alpha_composite 合成，绝不破坏底层透明度。
"""
import pathlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

import os
PROJ_DIR = pathlib.Path(__file__).resolve().parent
FONT_DIR = pathlib.Path(r"C:\Windows\Fonts")
_NOTO_SERIF_VF = FONT_DIR / "NotoSerifSC-VF.ttf"
_NOTO_SANS_VF = FONT_DIR / "NotoSansSC-VF.ttf"
_NOTO_SANS_MED = FONT_DIR / "Noto Sans SC Medium (TrueType).otf"
_NOTO_SANS_BOLD = FONT_DIR / "Noto Sans SC Bold (TrueType).otf"
_NOTO_SANS_REG = FONT_DIR / "Noto Sans SC (TrueType).otf"
_MSYH = FONT_DIR / "msyh.ttc"

# 原神风调色板
GENSHIN_IVORY = "#ECE5D8"
GENSHIN_GOLD = "#D3BC8E"
GENSHIN_DARK_GOLD = "#A89673"
GENSHIN_PANEL_BG = (26, 33, 46)
GENSHIN_TEXT_DARK = "#4E4037"

_FONT_CACHE = {}


def lerp(a, b, t):
    """线性插值：支持标量与 RGB 元组/列表，返回 a + (b - a) * t。"""
    if isinstance(a, (tuple, list)) or isinstance(b, (tuple, list)):
        return tuple(int(round(lerp(x, y, t))) if isinstance(x, int) and isinstance(y, int) else lerp(x, y, t)
                     for x, y in zip(a, b))
    return a + (b - a) * t


def rgb(h, default=(201, 164, 92)):
    if isinstance(h, (tuple, list)):
        return tuple(h[:3])
    h = str(h or "").lstrip("#")
    if len(h) != 6:
        return default
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return default


def _load_vf(path, size, axes):
    f = ImageFont.truetype(str(path), int(size))
    try:
        f.set_variation_by_axes(axes)
    except Exception:
        pass
    return f


def get_font(size, style="sans"):
    size = max(8, int(size))
    ck = (size, style)
    if ck in _FONT_CACHE:
        return _FONT_CACHE[ck]
    f = None
    try:
        if style in ("serif", "title", "wei"):
            # 原神式衬线标题：中字重、字形清秀不臃肿
            local_serif = PROJ_DIR / "assets" / "fonts" / "NotoSerifSC-VF.ttf"
            for cand in (local_serif, _NOTO_SERIF_VF):
                if cand.exists():
                    f = _load_vf(cand, size, [540 if style != "wei" else 600])
                    break
            if f is None:
                for mac_p in ("/System/Library/Fonts/Supplemental/Songti.ttc", "/System/Library/Fonts/STSong.ttf"):
                    if pathlib.Path(mac_p).exists():
                        f = ImageFont.truetype(mac_p, size)
                        break
        if f is None and style in ("bold", "heavy_num"):
            if _NOTO_SANS_BOLD.exists():
                f = ImageFont.truetype(str(_NOTO_SANS_BOLD), size)
            elif _NOTO_SANS_VF.exists():
                f = _load_vf(_NOTO_SANS_VF, size, [700])
        if f is None:
            local_sans = PROJ_DIR / "assets" / "fonts" / "NotoSansSC-VF.ttf"
            if local_sans.exists():
                f = _load_vf(local_sans, size, [480])
            elif _NOTO_SANS_MED.exists():
                f = ImageFont.truetype(str(_NOTO_SANS_MED), size)
            elif _NOTO_SANS_VF.exists():
                f = _load_vf(_NOTO_SANS_VF, size, [450])
            elif _NOTO_SANS_REG.exists():
                f = ImageFont.truetype(str(_NOTO_SANS_REG), size)
            elif _MSYH.exists():
                f = ImageFont.truetype(str(_MSYH), size)
    except Exception:
        pass
    if f is None:
        f = ImageFont.load_default()
    _FONT_CACHE[ck] = f
    return f


def _draw_tracked(draw, x, y, s, font, fill, anchor="la", stroke_width=0, stroke_fill=None, tracking=0):
    """支持字距 tracking 与 PIL 锚点的文字绘制（在临时图层上调用）。"""
    if tracking and tracking != 0 and "\n" not in s:
        # 计算总宽以支持居中/右对齐锚点
        widths = []
        for ch in s:
            bb = draw.textbbox((0, 0), ch, font=font, stroke_width=stroke_width)
            widths.append(bb[2] - bb[0] if bb[2] > bb[0] else font.size // 2)
        total_w = sum(draw.textlength(ch, font=font) for ch in s) + tracking * max(0, len(s) - 1)
        ox, oy = x, y
        if anchor.startswith("m") or anchor in ("center", "mt", "mm", "ms"):
            ox = x - total_w / 2
        elif anchor.startswith("r"):
            ox = x - total_w
        # 逐字绘制保持垂直基线一致
        cx = ox
        va = anchor[1] if len(anchor) == 2 and anchor[0] in ("l", "m", "r") else ("m" if anchor == "center" else "a")
        sub_anchor = "l" + va
        for ch, w in zip(s, widths):
            draw.text((cx, y), ch, font=font, fill=fill, anchor=sub_anchor,
                      stroke_width=stroke_width, stroke_fill=stroke_fill)
            cx += draw.textlength(ch, font=font) + tracking
        return
    draw.text((x, y), s, font=font, fill=fill, anchor=anchor,
              stroke_width=stroke_width, stroke_fill=stroke_fill)


def text_pil(s, size=14, color="#ECE5D8", style="sans", stroke=0, stroke_color="#0A101C",
             glow=None, grad=None, tracking=None):
    """高质量文字贴图（RGBA）：默认零描边、柔和 1px 轻投影，支持渐变与字距。"""
    s = str(s)
    font = get_font(size, style)
    lines = s.split("\n")
    tr = tracking if tracking is not None else (2 if style in ("serif", "wei") and size >= 26 else 0)

    # 测量边界
    tmp = Image.new("RGBA", (8, 8))
    td = ImageDraw.Draw(tmp)
    line_h = int(size * 1.32)
    max_w = 1
    for ln in lines:
        w = sum(td.textlength(ch, font=font) for ch in ln) + tr * max(0, len(ln) - 1)
        max_w = max(max_w, int(w))
    pad = int(max(4, size * 0.35)) + (stroke + (3 if glow else 0))
    W = max_w + pad * 2
    H = line_h * len(lines) + pad * 2

    # 文字蒙版层
    mask_im = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask_im)
    for i, ln in enumerate(lines):
        _draw_tracked(md, pad, pad + i * line_h, ln, font, 255, anchor="la",
                      stroke_width=max(0, int(stroke)), stroke_fill=255, tracking=tr)

    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # 极轻柔和投影（仅 1~2px 偏移、低 alpha 模糊，绝不形成厚黑框）
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh_col = (10, 14, 22, 110 if stroke == 0 else 170)
    sh.paste(sh_col, (1, 2), mask_im)
    if size >= 24 or glow:
        sh = sh.filter(ImageFilter.GaussianBlur(1.6))
    out.alpha_composite(sh)

    if glow:
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gc = rgb(glow, (212, 188, 142))
        # 极克制的柔光
        alpha_glow = mask_im.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * 0.38))
        gl.paste(gc + (255,), (0, 0), alpha_glow)
        out.alpha_composite(gl)

    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if grad:
        top_c = rgb(grad[0])
        bot_c = rgb(grad[1]) if len(grad) > 1 else top_c
        gim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gim)
        gh = max(1, line_h * len(lines))
        for yy in range(gh):
            t = yy / gh
            c = tuple(int(top_c[k] * (1 - t) + bot_c[k] * t) for k in range(3))
            gd.line([(0, pad + yy), (W, pad + yy)], fill=c + (255,))
        body.paste(gim, (0, 0), mask_im)
    else:
        c = rgb(color, (236, 229, 216))
        body.paste(c + (255,), (0, 0), mask_im)

    # 仅当显式要求描边时才加描边层（用于伤害数字等可读性场景）
    if stroke and int(stroke) > 0:
        st_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st_layer)
        sc = rgb(stroke_color, (20, 16, 12))
        for i, ln in enumerate(lines):
            _draw_tracked(sd, pad, pad + i * line_h, ln, font, sc + (235,), anchor="la",
                          stroke_width=int(stroke), stroke_fill=sc + (235,), tracking=tr)
        # 再叠正文填充，保证描边在字外侧
        out.alpha_composite(st_layer)
    out.alpha_composite(body)
    return out


def _diamond(d, cx, cy, r, color):
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=color)


def panel_pil(w, h, kind="card", accent="#D3BC8E", alpha=226, cut=0):
    """原神风面板：低饱和石板蓝半透明底 + 1px 淡金细边 + 四角微型菱形点缀。"""
    w, h = max(12, int(w)), max(12, int(h))
    pad = 6
    W, H = w + pad * 2, h + pad * 2
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    r = min(12 if not cut else max(6, min(12, cut)), max(4, min(w, h) // 5))

    # 填充层（alpha_composite 合成，不破坏外部像素 alpha）
    fill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fill_layer)
    base = (23, 29, 40) if kind == "banner" else GENSHIN_PANEL_BG
    a_eff = min(245, int(alpha * 1.02))
    fd.rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=r,
                         fill=base + (a_eff,), outline=None)
    im.alpha_composite(fill_layer)

    # 顶部极淡高光渐变（提升通透高级感）
    sheen = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad, pad, pad + w - 1, pad + h - 1], radius=r, fill=255)
    for yy in range(min(h, max(40, h // 3))):
        t = yy / max(1, min(h, max(40, h // 3)))
        a = int((1 - t) * 13)
        sd.line([(pad, pad + yy), (pad + w, pad + yy)], fill=(235, 225, 200, a))
    sheen.putalpha(Image.composite(sheen.getchannel("A"), Image.new("L", (W, H), 0), mask))
    im.alpha_composite(sheen)

    # 细边框层
    bd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(bd)
    ac = rgb(accent, (211, 188, 142))
    bd_alpha = 135 if kind != "inner" else 85
    d.rounded_rectangle([pad + 0.5, pad + 0.5, pad + w - 1.5, pad + h - 1.5], radius=r,
                        outline=ac + (bd_alpha,), width=1)
    # 大面板加一圈极淡的内侧细线（原神双线框质感）
    if w >= 200 and h >= 120 and kind in ("card", "panel"):
        d.rounded_rectangle([pad + 5.5, pad + 5.5, pad + w - 6.5, pad + h - 6.5], radius=max(4, r - 3),
                            outline=ac + (32,), width=1)
        # 四角小菱形点缀（克制而精致）
        for cx, cy in ((pad + 6, pad + 6), (pad + w - 7, pad + 6), (pad + 6, pad + h - 7), (pad + w - 7, pad + h - 7)):
            _diamond(d, cx, cy, 2.6, ac + (165,))
    im.alpha_composite(bd)
    return im, pad


def button_pil(w, h, label, sub=None, accent="#D3BC8E", bg=(34, 52, 86), bg2=(18, 30, 54),
               icon_pil=None, size=13, selected=False, disabled=False, align="center",
               hover=False, kind=None):
    """原神风按钮：未选中深石板蓝底象牙白字；选中为米白底深棕字；悬停提亮为浅蓝灰金边。"""
    w, h = max(24, int(w)), max(18, int(h))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ac = rgb(accent, (211, 188, 142))
    cream_selected = bool(selected or kind == "primary")
    is_disabled = bool(disabled)

    if is_disabled:
        fill = (46, 50, 58, 185)
        border_c = (150, 150, 150, 80)
        text_c = (158, 160, 168, 220)
    elif cream_selected:
        # 原神经典米白 parchment 选中态
        fill = (234, 224, 200, 246)
        border_c = (164, 136, 86, 230)
        text_c = (70, 55, 42, 255)
    elif hover:
        # 悬停：石板蓝微微提亮、金边变亮
        fill = (58, 70, 90, 242)
        border_c = ac + (235,)
        text_c = (255, 246, 224, 255)
    else:
        # 未选中：把调用方传入的彩色背景收敛为低饱和石板蓝，保留一丝色彩倾向
        base = (38, 48, 64)
        blend = tuple(int(bg[i] * 0.30 + base[i] * 0.70) for i in range(3))
        fill = blend + (232,)
        border_c = ac + (135,)
        text_c = (236, 229, 216, 255)

    r = min(8, h // 3)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([0.5, 0.5, w - 1.5, h - 1.5], radius=r, fill=fill, outline=border_c, width=1)
    # 选中态底部细金条或左端小菱形点缀
    if cream_selected and not is_disabled:
        _diamond(d, 11, h // 2, 3.0, (148, 116, 64, 220)) if align != "center" or True else None
        _diamond(d, w - 11, h // 2, 3.0, (148, 116, 64, 220))
    im.alpha_composite(lay)

    # 图标
    left_offset = 0
    if icon_pil is not None:
        try:
            max_ih = min(h - 8, 44)
            ic = icon_pil.copy().convert("RGBA")
            ic.thumbnail((max_ih, max_ih), Image.LANCZOS)
            # 合成到临时层再贴入
            ix = 10 if align == "left" else (w - ic.width) // 2
            if align != "center" or label:
                ix = 12 if (align == "left" or label) else (w - ic.width) // 2
            im.paste(ic, (ix, (h - ic.height) // 2), ic)
            left_offset = ix + ic.width + 8
        except Exception:
            pass

    # 文本：Medium 字重、无粗描边、居中对齐
    fs = max(10, min(int(size), int(h - 8) if not sub else int(h - 14)))
    f = get_font(fs, "sans")
    text = str(label or "")
    if not text and icon_pil is not None and left_offset == 0:
        return im

    draw_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(draw_layer)

    # 轻投影
    sh_col = (20, 18, 16, 70)
    if sub:
        ty_main = int(h * 0.22)
        f_sub = get_font(max(9, fs - 3), "sans")
        if align == "left" and left_offset:
            tx = left_offset
            anch = "lm"
            ty_main = h // 2 - (7 if sub else 0)
            dd.text((tx, h // 2 + 10), str(sub), font=f_sub, fill=(text_c[0], text_c[1], text_c[2], 190), anchor="lm")
        else:
            tx = w // 2
            anch = "mm"
            ty_main = h // 2 - 8
            dd.text((tx, h // 2 + 11), str(sub), font=f_sub,
                    fill=(90, 74, 56, 220) if cream_selected else (196, 205, 222, 220), anchor="mm")
    else:
        tx = left_offset if (align == "left" and left_offset) else w // 2
        anch = "lm" if (align == "left" and left_offset) else "mm"
        ty_main = h // 2

    # 自动缩字防止超框
    max_tw = w - (left_offset + 12 if left_offset else 18)
    cur_f = f
    cur_fs = fs
    while dd.textlength(text, font=cur_f) > max_tw and cur_fs > 9:
        cur_fs -= 1
        cur_f = get_font(cur_fs, "sans")
    dd.text((tx + (3 if cream_selected and align != "left" and w > 90 else 0), ty_main), text,
            font=cur_f, fill=text_c, anchor=anch)
    im.alpha_composite(draw_layer)
    return im


class UIRenderer:
    """统一管理 PIL 烘焙图与 Tk PhotoImage 缓存。"""

    def __init__(self):
        self.pil_cache = {}
        self.tk_cache = {}

    def text_pil(self, s, **kw):
        ck = ("t", str(s), tuple(sorted(kw.items())))
        if ck not in self.pil_cache:
            self.pil_cache[ck] = text_pil(str(s), **kw)
        return self.pil_cache[ck]

    def button_pil(self, w, h, label, sub=None, accent="#D3BC8E", bg=(34, 52, 86), bg2=(18, 30, 54),
                   icon_pil=None, size=13, selected=False, disabled=False, align="center", hover=False, kind=None):
        ck = ("btn", int(w), int(h), str(label), str(sub), str(accent), tuple(bg), tuple(bg2),
              id(icon_pil) if icon_pil is not None else 0, int(size), bool(selected), bool(disabled),
              str(align), bool(hover), kind)
        if ck not in self.pil_cache:
            im = button_pil(w, h, label, sub=sub, accent=accent, bg=bg, bg2=bg2, icon_pil=icon_pil,
                            size=size, selected=selected, disabled=disabled, align=align, hover=hover, kind=kind)
            if len(self.pil_cache) > 6000:
                for old_k in list(self.pil_cache.keys())[:1500]:
                    self.pil_cache.pop(old_k, None)
            self.pil_cache[ck] = im
        return self.pil_cache[ck]

    def panel_photo(self, w, h, kind="card", accent="#D3BC8E", alpha=226, cut=0):
        ck = ("p", int(w), int(h), kind, accent, int(alpha), int(cut))
        if ck not in self.pil_cache:
            im, pad = panel_pil(w, h, kind, accent, alpha, cut)
            self.pil_cache[ck] = (im, pad)
        im, pad = self.pil_cache[ck]
        return self.button_photo(im), pad

    def button_photo(self, im_or_key, w=None, h=None):
        import hashlib
        if not hasattr(self, "_im_hold"):
            self._im_hold = {}
        if isinstance(im_or_key, Image.Image):
            im = im_or_key
            if im.mode != "RGBA":
                im = im.convert("RGBA")
            ck = ("ph_md5", hashlib.md5(im.tobytes()).hexdigest(), im.size)
            ph = self.tk_cache.get(ck)
            if ph is None:
                ph = ImageTk.PhotoImage(im)
                self.tk_cache[ck] = ph
                self._im_hold[ck] = im
                # 缓存上限保护：只清理最早的一批旧按钮缓存（保留最近 2600 个活跃贴图）
                if len(self.tk_cache) > 3400:
                    for k in list(self.tk_cache.keys())[:800]:
                        self.tk_cache.pop(k, None)
                        self._im_hold.pop(k, None)
            return ph
        if im_or_key not in self.tk_cache:
            self.tk_cache[im_or_key] = ImageTk.PhotoImage(im_or_key)
        return self.tk_cache[im_or_key]
