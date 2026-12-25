# -*- coding: utf-8 -*-
"""将 V4 完整装配数据与优化后的 WebP 美术导出到 docs/，供 GitHub Pages 网页版运行。"""
import copy
import json
import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ))

import rpg_data as D
import v3_content as C
import v4_bank
import v4_content as V4

DOCS = PROJ / "docs"
OUT_ASSETS = DOCS / "assets"
OUT_DATA = DOCS / "data"
OUT_ASSETS.mkdir(parents=True, exist_ok=True)
OUT_DATA.mkdir(parents=True, exist_ok=True)

MANIFEST = json.loads((PROJ / "assets" / "manifest.json").read_text(encoding="utf-8"))

# 触发纯数据层 V4 装配（不创建 Tk 窗口）
_g = types.ModuleType("web_export_g")
_g.BASE_DIR = PROJ
_g.data = D
V4.apply(_g)

used = {}          # out_key -> (src_path, kind)
kind_cache = {}    # out_key -> kind


def src_path_of(key):
    rel = MANIFEST.get(key)
    if not rel:
        return None
    p = PROJ / rel
    return p if p.exists() else None


def reg(cands, kind):
    """按候选优先级挑一个存在于 manifest 且文件存在的键，登记转换为 WebP，返回文件名键。"""
    if isinstance(cands, str):
        cands = [cands]
    for c in cands:
        if not c:
            continue
        p = src_path_of(c)
        if p is None:
            continue
        key = str(c)
        if not key.replace("_", "").isalnum():
            continue
        if key in kind_cache:
            # 已按更高优先级登记过，沿用已有压缩参数
            return key
        used[key] = (p, kind)
        kind_cache[key] = kind
        return key
    return None


PRESETS = {
    "bg":     {"max_size": (1280, 960), "q": 78, "alpha": False},
    "card":   {"max_size": (360, 360),  "q": 78, "alpha": True},
    "battle": {"max_size": (520, 520),  "q": 82, "alpha": True},
    "cutin":  {"max_size": (640, 640),  "q": 80, "alpha": True},
    "show":   {"max_size": (460, 460),  "q": 84, "alpha": True},
    "flash":  {"max_size": (480, 480),  "q": 75, "alpha": True},
    "vfx":    {"max_size": (500, 500),  "q": 80, "alpha": True},
    "icon":   {"max_size": (128, 128),  "q": 80, "alpha": True},
    "lg":     {"max_size": (240, 240),  "q": 84, "alpha": True},
}


def convert_one(item):
    key, (src, kind) = item
    out = OUT_ASSETS / f"{key}.webp"
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return key, out.stat().st_size, True
    pre = PRESETS[kind]
    im = Image.open(src)
    im.load()
    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    if pre["alpha"] and has_alpha:
        im = im.convert("RGBA")
    else:
        if im.mode == "RGBA":
            bg = Image.new("RGBA", im.size, (11, 18, 34, 255))
            bg.alpha_composite(im)
            im = bg.convert("RGB")
        else:
            im = im.convert("RGB")
    im.thumbnail(pre["max_size"], Image.Resampling.LANCZOS)
    im.save(out, "WEBP", quality=pre["q"], method=4)
    return key, out.stat().st_size, False


def hero_art_pack(base):
    b1 = reg([f"{base}_battle", f"{base}_show"], "battle")
    idle2 = reg([f"{base}_idle2_battle", f"{base}_battle", f"{base}_show"], "battle")
    idle3 = reg([f"{base}_idle3_battle", f"{base}_idle2_battle", f"{base}_battle"], "battle")
    atk = reg([f"{base}_attack_battle", f"{base}_battle"], "battle")
    cast = reg([f"{base}_cast_battle", f"{base}_attack_battle", f"{base}_battle"], "battle")
    hurt = reg([f"{base}_hurt_battle", f"{base}_battle"], "battle")
    cut_a = reg([f"{base}_attack_cutin", f"{base}_cutin", f"{base}_show"], "cutin")
    cut_c = reg([f"{base}_cast_cutin", f"{base}_cutin", f"{base}_show"], "cutin")
    show = reg([f"{base}_show", f"{base}_battle"], "show")
    return {"idle1": b1, "idle2": idle2, "idle3": idle3, "attack": atk, "cast": cast,
            "hurt": hurt, "cutinAtk": cut_a, "cutinCast": cut_c, "show": show}


def fx_desc(sk):
    kind = sk.get("kind")
    fx = sk.get("fx") or {}
    parts = []
    label = C.skill_kind_label(kind)
    parts.append(f"【{label}】")
    if kind == "melee":
        parts.append("近战突进斩击，")
    elif kind == "ranged":
        parts.append("远程弹幕射击，")
    elif kind == "summon":
        parts.append("召唤学派守护灵并肩作战，")
    elif kind == "enchant":
        parts.append("为武器注入元素附魔并攻击，")
    else:
        parts.append("学派终极奥义，全屏爆发")
    if fx.get("hits"):
        parts.append(f"连续攻击 {fx['hits']} 段；")
    if fx.get("pierce"):
        parts.append(f"无视敌方 {int(fx['pierce']*100)}% 防御；")
    if fx.get("crit_up"):
        parts.append(f"暴击率提升 {fx['crit_up']}%；")
    for k, cn in (("burn", "灼烧"), ("poison", "中毒"), ("bleed", "流血"), ("curse", "诅咒")):
        if fx.get(k):
            parts.append(f"附加 {fx[k]} 层{cn}；")
    if fx.get("freeze") or fx.get("stun"):
        parts.append("概率冰冻/眩晕对手使其无法反击；")
    if fx.get("shield") or fx.get("shield_val"):
        parts.append("生成元素护盾抵挡伤害；")
    if fx.get("summon_turns"):
        parts.append(f"召唤物持续 {fx['summon_turns']} 回合协战；")
    if fx.get("enchant_turns"):
        parts.append(f"武器附魔持续 {fx['enchant_turns']} 回合（附伤 + 攻速提升）；")
    ls = fx.get("lifesteal", 0) or 0
    hr = fx.get("heal_ratio", 0) or 0
    if ls or hr:
        parts.append(f"按伤害回复生命（约 {int((ls + hr*0.6)*100)}% 吸血/治愈）；")
    if fx.get("dispel"):
        parts.append("净化自身负面状态；")
    return "".join(parts).strip("；")


def main():
    t0 = time.time()
    # 1. 主角立绘包
    forms = []
    for hf in V4.HERO_FORM_V4:
        f = dict(hf)
        f["art"] = hero_art_pack(f["key"])
        forms.append(f)

    skins = []
    for sk, sv in C.SKINS_V3.items():
        s = copy.deepcopy(sv)
        s["id"] = sk
        if sk == "default":
            s["art"] = None
            s["iconShow"] = forms[0]["art"]["show"]
        else:
            base = s.get("art") or f"hero_skin_{sk}"
            s["artBase"] = base
            s["art"] = hero_art_pack(base)
            s["iconShow"] = s["art"]["show"]
        skins.append(s)

    # 2. 学派与 400 技能 + 80 天赋
    schools = {}
    for sk in C.SCHOOL_ORDER_V3:
        si = C.SCHOOLS_V3[sk]
        school_vfx_key = reg([si.get("vfx"), "vfx_fire_fx"], "vfx")
        summon_key = si.get("summon")
        summon_art = reg([f"{summon_key}_show", summon_key], "show") if summon_key else None
        pas = []
        for i, p in enumerate(si["passives"][:8]):
            p2 = {k: p[k] for k in ("name", "desc", "max", "stat", "val") if k in p}
            p2["icon"] = reg([p.get("icon"), f"tal_ico_{sk}_{i}", f"tal_ico_{sk}_{i}_sm"], "icon")
            pas.append(p2)
        skls = []
        for idx, skd in enumerate(si["skills"][:40]):
            fx = copy.deepcopy(skd.get("fx") or {})
            k1 = fx.get("_vfx_img")
            k2 = fx.get("_vfx_img2")
            v1 = reg([k1, school_vfx_key], "vfx")
            v2 = reg([k2, v1], "vfx")
            fx["_vfx_img"] = v1
            fx["_vfx_img2"] = v2
            skls.append({
                "idx": idx, "kind": skd["kind"], "kindLabel": C.skill_kind_label(skd["kind"]),
                "names": skd["names"], "evoName": skd["evo_name"], "mp": skd["mp"],
                "mult": skd["mult"], "evoMult": skd["evo_mult"], "fx": fx,
                "tier": idx // 10, "fxDesc": fx_desc(skd),
            })
        schools[sk] = {
            "key": sk, "name": si["name"], "short": si["short"], "title": si.get("title", si["name"]),
            "evoName": si.get("evo_name", si["name"] + "·神格"), "color": si["color"],
            "light": si.get("light", si["color"]), "dark": si.get("dark", "#222"),
            "vfx": school_vfx_key, "summonArt": summon_art, "summonName": si.get("summon_name", si["name"] + "召唤兽"),
            "categories": si.get("categories", []), "lore": si.get("lore", ""), "evoDesc": si.get("evo_desc", ""),
            "evoNeed": si.get("evo_need", {}), "passives": pas, "skills": skls,
        }

    # 公共特效贴图
    common_vfx = {}
    for vk in ("vfx_slash_fx", "vfx_heal_fx", "vfx_dark_fx", "vfx_boss_ult_fx", "vfx_magic_circle_ring",
               "vfx_light_fx", "vfx_fire_fx", "vfx_wood_fx", "vfx_water_fx", "vfx_earth_fx",
               "vfx_metal_fx", "vfx_poison_fx", "vfx_spirit_fx", "vfx_beast_fx", "vfx_enchant_fx"):
        rk = reg(vk, "vfx")
        if rk:
            common_vfx[vk] = rk

    # 3. 武器装备
    weapons = []
    for w in C.WEAPONS_V3:
        w2 = {k: v for k, v in w.items() if k not in ("awakened",)}
        ibase = w.get("icon", "")
        w2["iconKey"] = reg([f"{ibase}_icon", ibase, C.weapon_icon(w, "icon"), C.weapon_icon(w, "lg")], "icon")
        w2["iconLg"] = reg([f"{ibase}_lg", C.weapon_icon(w, "lg"), ibase], "lg")
        if ibase.startswith("wpn4_"):
            w2["awIconLg"] = reg([f"{ibase}_aw_lg", f"{ibase}_aw"], "lg")
        else:
            w2["awIconLg"] = w2["iconLg"]
        if w2.get("elem") is None:
            w2["elem"] = w.get("school") or "metal"
        weapons.append(w2)

    armors = []
    for a in C.ARMOR_ITEMS:
        a2 = dict(a)
        ic = a.get("icon", "")
        a2["iconKey"] = reg([f"{ic}_icon", ic, C.armor_icon(a, "icon"), f"{ic}_lg"], "icon")
        armors.append(a2)

    # 4. 宠物与坐骑（按桌面立绘候选规则解析真实键）
    pets = []
    for key, p in D.PETS.items():
        p2 = copy.deepcopy(p)
        school_v3 = p.get("school_v3") if p.get("school_v3") in schools else (p.get("school") if p.get("school") in schools else "fire")
        p2["school_v3"] = school_v3
        p2["school"] = p.get("school") if p.get("school") in schools else school_v3
        stages = []
        for stg in range(1, 5):
            show_k = reg([f"pet_{key}_{stg}_show", f"pet_{key}_{stg}", f"pet_{key}_1_show"], "show")
            atk_k = reg([f"pet_{key}_{stg}_atk", f"pet_{key}_1_atk"], "battle") or show_k
            stages.append({"show": show_k, "atk": atk_k})
        p2["stagesArt"] = stages
        pets.append({"id": key, **p2})

    mounts = []
    for m in D.MOUNTS:
        m2 = copy.deepcopy(m)
        cands = [m.get("art_key"), f"{m['key']}_show", m["key"], f"{m['key']}_card"]
        art_k = reg(cands, "show")
        run_k = reg([f"{art_k}_run", f"{m['key']}_run", f"{m.get('art_key')}_run", art_k], "battle") if art_k else None
        card_k = reg([f"{m['key']}_card", art_k], "card")
        m2["art"] = art_k
        m2["runArt"] = run_k or art_k
        m2["cardArt"] = card_k or art_k
        mounts.append(m2)

    # 5. 怪物与 Boss（含二阶真身与闪白、攻击动作）
    monsters = []
    missing_mon = []
    for m in C.MONSTERS_V3:
        m2 = {k: m.get(k) for k in ("key", "name", "rank", "school", "hp", "atk", "df", "exp", "gold", "moves",
                                    "is_v4_boss", "is_world_boss", "p2_sprite", "name_p2") if m.get(k) is not None}
        art = reg([f"{m['key']}_battle", C.mon_asset_key(m["key"]), m["key"]], "battle")
        if not art:
            missing_mon.append(m["key"])
            continue
        stem = art[:-7] if art.endswith("_battle") else art
        wht = reg([f"{stem}_wht", art], "flash")
        atk_art = reg([f"{stem}_atk_battle", f"{m['key']}_atk_battle", art], "battle")
        thumb = reg([f"{stem}_thumb", f"{stem}_card", art], "icon")
        m2["art"] = art
        m2["wht"] = wht
        m2["atkArt"] = atk_art
        m2["thumb"] = thumb
        if m.get("p2_sprite"):
            p2a = reg([m["p2_sprite"], f"{m['p2_sprite']}_battle"], "battle")
            if p2a:
                p2stem = p2a[:-7] if p2a.endswith("_battle") else p2a
                m2["p2Art"] = p2a
                m2["p2Wht"] = reg([f"{p2stem}_wht", p2a], "flash")
                m2["nameP2"] = m.get("name_p2") or (m["name"] + "·真身")
        monsters.append(m2)
    print(f"怪物总数 {len(C.MONSTERS_V3)}，导出 {len(monsters)}，缺失立绘 {missing_mon}", flush=True)

    # 6. 地图与领主领域
    map_by_id = C.REGION_V3_MAP
    maps_normal = []
    for pos, rid in enumerate(C.MAP_ORDER):
        r = dict(map_by_id[rid])
        bg = reg([f"{r['map_key']}_bg", r["map_key"]], "bg")
        card = reg([f"{r['map_key']}_card", f"{r['map_key']}_thumb", f"{r['map_key']}_bg"], "card")
        r["bg"] = bg
        r["card"] = card
        r["orderIdx"] = pos
        r["prevId"] = C.MAP_ORDER[pos - 1] if pos > 0 else None
        maps_normal.append(r)

    arenas = []
    for rid, r0 in sorted(map_by_id.items()):
        if not r0.get("is_arena"):
            continue
        r = dict(r0)
        r["bg"] = reg([f"{r['map_key']}_bg", r["map_key"]], "bg")
        r["card"] = reg([f"{r['map_key']}_card", f"{r['map_key']}_thumb"], "card")
        r["orderIdx"] = -1
        r["prevId"] = None
        arenas.append(r)

    # 7. 41 种秘药道具
    items = []
    for it in V4.ITEM_41_EFFECTS:
        it2 = {k: it.get(k) for k in ("key", "name", "desc", "effect", "val", "price")}
        it2["iconKey"] = reg([it.get("icon"), it.get("key"), f"{it.get('key')}_lg"], "lg")
        items.append(it2)

    game_data = {
        "author": "张致远",
        "title": "苍灵神域 · 试炼编年史",
        "schoolOrder": C.SCHOOL_ORDER_V3,
        "strong": C.STRONG,
        "ranks": C.RANKS,
        "rankOrder": ["D", "C", "B", "A", "G", "S", "X"],
        "skillUnlocks": C.SKILL_UNLOCKS,
        "kindLabel": {"melee": "近战", "ranged": "远攻", "summon": "召唤", "enchant": "附魔", "ult": "奥义"},
        "autoAllocModes": C.AUTO_ALLOC_MODES,
        "schools": schools,
        "commonVfx": common_vfx,
        "forms": forms,
        "skins": skins,
        "weapons": weapons,
        "weaponMap": {w["id"]: w for w in weapons},
        "armors": armors,
        "armorMap": {a["id"]: a for a in armors},
        "armorSets": C.ARMOR_SETS,
        "pets": pets,
        "petMap": {p["id"]: p for p in pets},
        "mounts": mounts,
        "mountMap": {m["id"]: m for m in mounts},
        "monsters": monsters,
        "monsterMap": {m["key"]: m for m in monsters},
        "maps": maps_normal,
        "mapMap": {str(r["id"]): r for r in maps_normal},
        "arenas": arenas,
        "arenaMap": {str(r["id"]): r for r in arenas},
        "items": items,
        "startRegionId": C.MAP_ORDER[0],
    }

    (OUT_DATA / "game_data.js").write_text(
        "window.GAME_DATA = " + json.dumps(game_data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n",
        encoding="utf-8",
    )
    print(f"game_data.js 大小 {(OUT_DATA / 'game_data.js').stat().st_size/1e6:.2f} MB，登记待转图片 {len(used)} 张", flush=True)

    # 并行转换全部 WebP
    t1 = time.time()
    tot_bytes = 0
    converted = 0
    items_list = list(used.items())
    with ThreadPoolExecutor(max_workers=8) as ex:
        for k, sz, cached in ex.map(convert_one, items_list):
            tot_bytes += sz
            if not cached:
                converted += 1
    print(f"图片转换完成：新转 {converted} 张，共 {len(items_list)} 张，WebP 总大小 {tot_bytes/1e6:.2f} MB，耗时 {time.time()-t1:.1f}s", flush=True)

    # 8. 题库：无损剥离类别模板三段式后缀，压缩为 8 个 JS 分片
    app = types.SimpleNamespace()
    g_bank = types.SimpleNamespace(BASE_DIR=PROJ, core=types.SimpleNamespace(QuestionDeck=lambda m: m))
    n_merged = v4_bank.load_bank(g_bank, app)
    bank = app.bank
    cats = list(v4_bank.CAT_KNOTES.keys())
    cat_idx = {c: i for i, c in enumerate(cats)}

    rows = []
    for q in bank:
        cat = q["category"]
        cidx = cat_idx[cat]
        note, confuse, demo = v4_bank.CAT_KNOTES[cat]
        suffix = f"\n【相关知识点与易混概念】本类核心考点：{note}。易混点：{confuse}。\n【配套小例子（代码片段）】\n{demo}"
        full_e = q.get("explanation", "") or ""
        assert full_e.endswith(suffix), f"题目解析后缀不匹配: {q.get('question','')[:40]}"
        body = full_e[:-len(suffix)]
        prefix = "【本题解析】"
        assert body.startswith(prefix)
        short_e = body[len(prefix):]
        # Python 侧验证无损还原
        rebuilt = f"{prefix}{short_e}{suffix}"
        assert rebuilt == full_e
        ans_idx = "ABCD".index(q["answer"])
        rows.append([q["question"], list(q["options"]), ans_idx, cidx, int(q.get("difficulty", 1)), short_e])

    n_shards = 8
    per = (len(rows) + n_shards - 1) // n_shards
    bank_bytes = 0
    for s in range(n_shards):
        chunk = rows[s * per:(s + 1) * per]
        txt = f"window.BANK_{s+1} = " + json.dumps(chunk, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n"
        p = OUT_DATA / f"bank_{s+1}.js"
        p.write_text(txt, encoding="utf-8")
        bank_bytes += p.stat().st_size

    # 题库元信息（类别与知识点库）合并进 game_data.js 尾部或单独 bank_meta.js
    meta_obj = {"cats": cats, "catNotes": v4_bank.CAT_KNOTES, "count": len(rows), "shards": n_shards}
    (OUT_DATA / "bank_meta.js").write_text(
        "window.BANK_META = " + json.dumps(meta_obj, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    print(f"题库导出完成：{len(rows)} 题（应为 56,423），分 {n_shards} 片共 {bank_bytes/1e6:.2f} MB（原始缓存 66 MB），三段式解析 100% 无损验证通过", flush=True)
    print(f"数据与美术全部导出完成，总耗时 {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
