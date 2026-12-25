# -*- coding: utf-8 -*-
"""
V3 动态战斗引擎（非阻塞时间轴编排 + PIL 精灵变换 + 专属属性特效贴图 + 大招 Cut-in）
核心机制：
- 近战突进弧线残影 / 远攻元素弹 / 召唤神祇驻场助战 / 武器元素附魔 / 奥义全屏 Cut-in
- 攻速决定普攻多段连击；武器元素与学派技能共享十系克制矩阵
- 43 只怪物各有 3 个专属招式，具备蓄力大招、半血狂暴与属性异常状态
"""
import math
import random
import time
import tkinter as tk
from PIL import Image, ImageDraw

import v3_content as C
from v3_render import get_font, lerp, rgb
from v3_screens import fit_lines, photo_from_pil

# 位阶体型倍率
RANK_SCALE = {"D": 0.76, "C": 0.88, "B": 1.0, "A": 1.08, "G": 1.18, "S": 1.26, "X": 1.34}

# 怪物属性对应的异常状态与招式效果倾向
SCHOOL_STATUS = {
    "fire": ("burn", "灼烧"), "water": ("weak_slow", "寒蚀减速"), "wood": ("drain", "汲取生命"),
    "metal": ("pierce", "破甲重击"), "earth": ("stun", "眩晕震慑"), "light": ("purge", "圣光净化"),
    "dark": ("curse", "暗蚀虚弱"), "spirit": ("charm", "星灵迷惑"), "poison": ("poison", "剧毒侵蚀"),
    "beast": ("bleed", "撕裂流血"),
}

FONT_UI_NAME = "Noto Sans SC"
STAGE_X0, STAGE_Y_FLOOR = 392, 452
MON_X0, MON_Y_FLOOR = 838, 452


def wrap_px(text, font_size, max_w, max_lines=4, style="sans"):
    # Tk 字号单位是磅(point ≈ 1.33px)，PIL get_font 按像素计，这里换算后再测量以保证折行后绝不超框
    f = get_font(int(round(font_size * 4 / 3)), "bold" if style == "bold" else "sans")
    # 使用无画布测量器
    from PIL import ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    lines, cur = [], ""
    for ch in str(text):
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if d.textlength(cur + ch, font=f) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        cut = lines[:max_lines]
        cut[-1] = cut[-1][:-1] + "…"
        return cut
    return lines


class BattleMixin:
    # ==================================================================
    # 一、进入战斗与界面搭建
    # ==================================================================
    def start_battle(self, rid, stage=1):
        rg = C.REGION_V3_MAP.get(rid)
        if rg is None:
            return
        # 随机抽选本关怪物（普通 D~A 与位阶池随机，第 3 关镇关 Boss 固定或高概率 Boss）
        pool = [C.MONSTER_MAP[k] for k in rg["pool"] if k in C.MONSTER_MAP]
        rank_order = ["D", "C", "B", "A", "G", "S", "X"]
        rmin_idx = min(rank_order.index(rk) for rk in rg["ranks"])

        if stage == "hunt":
            # 野外猎场：按地图属性权重随机刷怪，位阶略高于最低位阶，支持无限刷
            mon_base = random.choice(pool)
            mode_label = "野外猎场"
        elif stage == 1:
            cands = [m for m in pool if rank_order.index(m["rank"]) <= rmin_idx + 1]
            mon_base = random.choice(cands or pool)
            mode_label = "第 1 关 · 巡猎探索"
        elif stage == 2:
            cands = [m for m in pool if rank_order.index(m["rank"]) >= rmin_idx]
            mon_base = random.choice(cands or pool)
            mode_label = "第 2 关 · 强敌讨伐"
        else:
            # 第 3 关优先用本图领主 Boss，地区越高越出现半神/灭世
            boss = C.MONSTER_MAP.get(rg["boss"], pool[-1])
            mon_base = boss if random.random() < 0.8 else random.choice(pool)
            mode_label = "第 3 关 · 领主决战"

        # 随区域推荐等级与怪物自身位阶强度缩放血量与攻击，保证推图曲线平滑
        st_lv = self.st["level"]
        lv_scale = max(0.85, 1.0 + (st_lv - rg["rec_lv"]) * 0.028)
        if stage == "hunt":
            lv_scale *= 0.95
        elif stage == 3:
            lv_scale *= 1.08
        rank_m = C.RANKS[mon_base["rank"]]
        m_hp = int(mon_base["hp"] * rank_m["hp_m"] * lv_scale * (0.85 if stage == 1 else 1.0))
        m_atk = int(mon_base["atk"] * rank_m["atk_m"] * lv_scale * 0.62)
        m_df = int(mon_base["df"] * (0.9 + rank_order.index(mon_base["rank"]) * 0.12))

        stats = C.player_stats_v3(self.st)
        self.stats = stats
        sk_slots = [self.st.get("slot_a"), self.st.get("slot_b"), self.st.get("slot_c"), self.st.get("slot_d")]

        self.battle = {
            "rid": rid, "stage": stage, "mode_label": mode_label,
            "mon_key": mon_base["key"], "mon_name": mon_base["name"], "mon_rank": mon_base["rank"],
            "mon_school": mon_base["school"], "mon_moves": mon_base["moves"],
            "mon_base": mon_base,
            "mon_hp": m_hp, "mon_max_hp": m_hp, "mon_atk": m_atk, "mon_df": m_df,
            "mon_hp_disp": float(m_hp),
            "hp": stats["max_hp"], "max_hp": stats["max_hp"],
            "mp": stats["max_mp"], "max_mp": stats["max_mp"],
            "shield": stats.get("shield_start", 0),
            "round_no": 1, "turn_active": True,
            "q": None, "picked": None, "locked": False, "pending_action": ("basic",),
            "slots": sk_slots,
            "hero_status": {"poison": 0, "burn": 0, "curse": 0},
            "mon_status": {"poison": 0, "burn": 0, "bleed": 0, "stun": 0, "freeze": 0, "curse": 0, "bleed_dmg": 0},
            "enchant": None, "haste_buff": 0, "regen_buff": 0,
            "summons": [], "pet_cd": 0, "potions_used": 0,
            "boss_move_idx": 0, "boss_enrage": False, "boss_charge_next": False,
            "boss_attack_mult": 1.0,
            "log": [f"遭遇【{mon_base['name']}】（{rank_m['name']} · {C.SCHOOLS_V3[mon_base['school']]['name']}）！"],
            "over": False, "result": None,
            "hero_pose": "idle", "hero_pose_until": 0.0, "hero_flash_until": 0.0,
            "mon_flash_until": 0.0, "mon_red_until": 0.0, "mon_hurt_until": 0.0,
            "hero_tween": None, "mon_tween": None,
            "dmg_dealt": 0, "max_hit": 0, "cutin": None,
            "hp_disp": float(stats["max_hp"]), "mp_disp": float(stats["max_mp"]),
        }
        # 切换页面时清空旧时间轴与特效缓存
        self.timeline = []
        self.vfx_anims = []
        self.dmg_floats = []
        self.afterimages = []
        self.proj_v3 = []
        self.shake_until = 0.0
        self.shake_mag = 0
        self.screen = "battle"
        self.battle_bg_key = rg["map_key"]
        self.build_battle_screen()

    def build_battle_screen(self):
        b = self.battle
        rg = C.REGION_V3_MAP[b["rid"]]
        self.clear_screen()
        self.set_bg(rg["map_key"])
        c = self.canvas

        # 左右与底部深色玻璃托板（放在 bg 层，确保角色立绘在动态层不被遮挡）
        self.panel(12, 58, 236, 730, kind="card", accent="#E5C37E", alpha=232, tags=("bg",))
        self.panel(1012, 58, 256, 430, kind="card", accent="#FF8E7A", alpha=228, tags=("bg",))
        self.panel(1012, 494, 256, 294, kind="card", accent="#8FD8FF", alpha=234, tags=("bg",))
        self.panel(250, 496, 760, 292, kind="banner", accent="#C9A45C", alpha=238, tags=("bg",))

        # 顶部细条
        c.create_rectangle(0, 0, 1280, 50, fill="#0D1628", outline="", tags=("ui",))
        c.create_rectangle(0, 49, 1280, 50, fill="#C9A45C", outline="", tags=("ui",))
        rk = C.RANKS[b["mon_rank"]]
        self.ptext(18, 11, f"{rg['name']}  ·  {b['mode_label']}", size=16, color="#FFE8A8", style="serif")
        b["top_round_id"] = self.text(430, 16, f"回合 {b['round_no']}  |  怪物位阶：{rk['name']}", size=11, color=rk["color"], bold=True)
        self.pbtn(1080, 7, 92, 36, "撤退", self.retreat_battle, size=11, accent="#FF8E8E", bg=(66, 26, 34), bg2=(40, 16, 22))
        self.pbtn(1180, 7, 86, 36, "主页", self.confirm_leave_battle, size=11)

        # 左栏玩家静态标签 + 血蓝经验条（条体与数字由动态层平滑更新）
        self.text(24, 68, f"{self.st['name']}  Lv.{self.st['level']}", size=13, color="#FFE8A8", bold=True)
        self.text(24, 96, "生命", size=10, color="#FFB4B4", bold=True)
        self.text(24, 124, "法力", size=10, color="#8FD8FF", bold=True)
        self.text(24, 152, "经验", size=10, color="#FFE3A3", bold=True)
        c.create_rectangle(58, 97, 236, 112, fill="#251822", outline="#3C2840", tags=("ui",))
        c.create_rectangle(58, 125, 236, 140, fill="#142033", outline="#263B5E", tags=("ui",))
        c.create_rectangle(58, 153, 236, 165, fill="#262114", outline="#473B22", tags=("ui",))
        b["hp_bar_id"] = c.create_rectangle(58, 97, 236, 112, fill="#FF5D73", outline="", tags=("ui",))
        b["mp_bar_id"] = c.create_rectangle(58, 125, 236, 140, fill="#4CC9FF", outline="", tags=("ui",))
        b["exp_bar_id"] = c.create_rectangle(58, 153, 236, 165, fill="#F5C84C", outline="", tags=("ui",))
        b["hp_txt_id"] = self.text(150, 104, "", size=9, color="#FFFFFF", bold=True, anchor="center")
        b["mp_txt_id"] = self.text(150, 132, "", size=9, color="#FFFFFF", bold=True, anchor="center")
        b["info_lbl_id"] = self.text(24, 174, "", size=10, color="#D5E3FF")

        # 右栏怪物静态标签与血条
        self.ptext(1024, 68, b["mon_name"], size=18, color=rk["color"], style="serif", glow=rk["color"] if b["mon_rank"] in ("G", "S", "X") else None)
        self.text(1024, 100, f"{rk['name']} · {C.SCHOOLS_V3[b['mon_school']]['name']} · 攻 {b['mon_atk']}", size=10, color="#FFD5C8")
        c.create_rectangle(1024, 122, 1256, 140, fill="#2B1420", outline="#5E2A3A", tags=("ui",))
        b["e_hp_bar_id"] = c.create_rectangle(1024, 122, 1256, 140, fill="#FF4B5E", outline="", tags=("ui",))
        b["e_hp_txt_id"] = self.text(1140, 131, "", size=10, color="#FFFFFF", bold=True, anchor="center")
        mvs_all = list(b.get("mon_moves") or ["普攻"])
        self.text(1024, 152, f"防御 {b['mon_df']}  |  专属招式 {len(mvs_all)} 种", size=10, color="#C9D8F5")
        _mtags = ["普攻技", "技能 II", "重击奥义", "奥义 IV"]
        _disp_mvs = mvs_all[:4]
        _row_h = 34 if len(_disp_mvs) <= 3 else 27
        _card_h = 28 if len(_disp_mvs) <= 3 else 23
        for i, mv in enumerate(_disp_mvs):
            tag = _mtags[i] if i < len(_mtags) else f"招式{i+1}"
            self.panel(1022, 174 + i * _row_h, 236, _card_h, kind="banner", accent=rk["color"], alpha=210)
            self.text(1028, 179 + i * _row_h, (f"{tag} · {mv}")[:19], size=10, color="#FFE8D8", bold=True)

        # 怪物机制与克制说明（按面板内宽自动折行）
        mech_lines = ["机制：半血狂暴强化 + 第3回合蓄力大招"]
        w_elem = self.stats["wpn"].get("elem")
        if w_elem:
            m1 = C.element_mult(w_elem, b["mon_school"])
            m2 = C.element_mult(b["mon_school"], w_elem)
            if m1 > 1:
                mech_lines.append(f"你的【{C.SCHOOLS_V3[w_elem]['name']}】武器克制它：+38% 伤害！")
            elif m2 > 1:
                mech_lines.append("小心：你的武器属性被它克制！")
            else:
                mech_lines.append("武器互无克制，换克制学派技能打 1.38 倍伤害！")
        else:
            mech_lines.append("提示：装备不同系武器或用克制技能可打 1.38 倍伤害")
        my = 290
        for ln in mech_lines:
            sub_ls = self.tk_wrap(ln, 10, 210, False, 2)
            for sl in sub_ls:
                self.text(1024, my, sl, size=10, color="#9FE8C8" if "克制它" in ln and "+" in ln else "#CFE2FF")
                my += 18
            my += 4

        # 底部日志面板标题
        self.text(1026, 502, "战报 & 错题解析", size=12, color="#8FD8FF", bold=True)
        b["log_line_ids"] = []
        b["_last_log_key"] = None
        # 点击主角互动热区（透明的，不挡视线）
        hot = c.create_oval(300, 180, 490, 470, fill="", outline="", tags=("ui",))
        c.tag_bind(hot, "<Button-1>", lambda e: self.hero_boop("battle", e.x, e.y))

        # 构建出招按钮与题目区
        self.rebuild_battle_buttons()
        self.next_battle_question(initial=True)

    def confirm_leave_battle(self):
        top = self.open_dialog("返回主页", 480, 210)
        self.dlg_label(top, "返回主页将中止本场战斗（已获得的答题计数保留），确定离开吗？", 30, 34, 12, "#FFE3A3")
        self.dlg_button(top, "继续战斗", 60, 140, 160, 44, lambda: self.close_dialog(top), "#2D4E84")
        self.dlg_button(top, "确定离开", 260, 140, 160, 44, lambda: (self.close_dialog(top), self.go_home_clean()), "#7A2C3B")

    def go_home_clean(self):
        self.timeline = []
        self.battle = None
        self.show_home()

    def retreat_battle(self):
        if self.battle and self.battle.get("over"):
            self.show_battle_result_screen()
            return
        rid = self.battle["rid"] if self.battle else 8
        self.timeline = []
        self.battle = None
        self.selected_region = rid
        self.show_map()

    # ==================================================================
    # 二、题目抽取、选项绘制与技能出招按钮
    # ==================================================================
    def battle_action_label(self, action):
        if action[0] == "basic":
            return f"普攻·{self.stats['wpn']['name']}（回蓝25）"
        if action[0] == "skill":
            _, sk, idx, lv = action
            return C.skill_name(sk, idx, lv, self.st["school_evo"].get(sk, False))
        if action[0] == "pet":
            ap = self.st.get("active_pet")
            return "宠物助战·" + (C_SCHOOL_PET_NAME(ap))
        return "普通攻击"

    def rebuild_battle_buttons(self):
        self._draw_action_buttons()

    def slots_fix(self, b):
        b["slots"] = [self.st.get("slot_a"), self.st.get("slot_b"), self.st.get("slot_c"), self.st.get("slot_d")]

    def select_battle_action(self, act):
        b = self.battle
        if not b or b["locked"] or b["over"]:
            return
        if act[0] == "potion":
            self.use_battle_potion()
            return
        if act[0] == "empty":
            return
        b["pending_action"] = act
        self.sound.play("click")
        self.render_battle_question_text()
        self.rebuild_battle_buttons()

    def rebuild_battle_buttons_clean(self):
        self._draw_action_buttons()

    # 重写一个干净的重建函数，直接收集 pbtn 返回值
    def open_full_question_dialog(self):
        b = self.battle
        if not b or not b.get("q"):
            return
        q = b["q"]
        try:
            top = self.open_dialog("完整题目与代码预览", 820, 560)
            self.dlg_label(top, f"[{q['category']} · 难度 {q['difficulty']}] {q.get('knowledge_point', '')}", 28, 22, 13, "#FFD98A", True, wrap=760)
            self.dlg_label(top, q["question"], 28, 62, 13, "#F2F6FF", False, wrap=760)
            opts_txt = "\n".join(f"{ 'ABCD'[i] }. {q['options'][i]}" for i in range(min(4, len(q["options"]))))
            self.dlg_label(top, opts_txt, 28, 320, 12, "#B8D0FF", False, wrap=760)
            self.dlg_button(top, "继续作答", 320, 498, 180, 42, lambda: self.close_dialog(top), "#2B528F")
        except Exception as exc:
            print("[完整题目弹窗异常]", exc)

    def _draw_action_buttons(self):
        for it_id in getattr(self, "_act_item_ids", []):
            self.canvas.delete(it_id)
        self._act_item_ids = []
        b = self.battle
        if not b or b.get("over") or self.screen != "battle":
            return
        st = self.stats
        wpn_lbl = "近战挥砍" if st["wpn"]["style"] == "melee" else "远程射击"
        buttons = [
            ("普攻 · 回蓝25", f"{wpn_lbl} · 攻速{st['speed']} · 附魔+{st['enchant']}", ("basic",), "#FFD25E", False),
        ]
        for slot_i, sk_id in enumerate(b["slots"]):
            tag = "ABCD"[slot_i]
            if sk_id and "_" in sk_id:
                sc, si = sk_id.rsplit("_", 1)
                si = int(si)
                if sc in C.SCHOOLS_V3 and 0 <= si < len(C.SCHOOLS_V3[sc]["skills"]):
                    sk = C.SCHOOLS_V3[sc]["skills"][si]
                    lv = self.st["skills"].get(sk_id, 1)
                    nm = C.skill_name(sc, si, lv, self.st["school_evo"].get(sc, False))
                    mp = sk["mp"]
                    dis = b["mp"] < mp or not b["turn_active"]
                    short_nm = nm if len(nm) <= 8 else nm[:7] + "…"
                    buttons.append((f"技{slot_i+1}·{short_nm}", f"MP {mp} · {C.skill_kind_label(sk['kind'])} · Lv.{lv}",
                                    ("skill", sc, si, lv), C.SCHOOLS_V3[sc]["color"], dis))
                    continue
            buttons.append((f"技{slot_i+1}·空技能槽", "去技能树装配", ("empty",), "#6B7A96", True))

        ap = self.st.get("active_pet")
        has_pet = bool(ap and self.st.get("pets", {}).get(ap, {}).get("owned"))
        if has_pet:
            pet_dis = b["pet_cd"] > 0 or b["mp"] < 15 or not b["turn_active"]
            buttons.append(("宠物助战", f"{C_SCHOOL_PET_NAME(ap)} · MP 15" + (f" · 冷却{b['pet_cd']}" if b["pet_cd"] > 0 else ""),
                            ("pet",), "#FF9BC4", pet_dis))
        else:
            buttons.append(("宠物助战", "未契约宠物", ("pet",), "#6B7A96", True))

        pot_left = max(0, min(self.st.get("potions", 0), 4 - b["potions_used"]))
        buttons.append((f"生命药水×{self.st.get('potions',0)}", f"立即回 38% 血（剩 {pot_left} 次）",
                        ("potion",), "#7CE8A8", pot_left <= 0 or b["hp"] >= b["max_hp"]))

        y0 = 310
        for i, (lbl, sub, act, acc, dis) in enumerate(buttons):
            yy = y0 + i * 58
            sel = (b["pending_action"] == act)
            item = self.pbtn(20, yy, 222, 52, lbl, lambda a=act: self.select_battle_action(a),
                             sub=sub, size=11, accent=acc, selected=sel, disabled=dis)
            self._act_item_ids.append(item)
            # 注意 pbtn 的 Enter/Leave 只修改该 item，item 被删除后绑定失效无影响

    def next_battle_question(self, initial=False):
        b = self.battle
        if not b or b["over"] or self.screen != "battle":
            return
        # 当前出招意图若蓝不够则回退普攻
        act = b["pending_action"]
        if act[0] == "skill":
            sk = C.SCHOOLS_V3[act[1]]["skills"][act[2]]
            if b["mp"] < sk["mp"]:
                b["pending_action"] = ("basic",)
        elif act[0] == "pet" and (b["mp"] < 15 or b["pet_cd"] > 0):
            b["pending_action"] = ("basic",)

        # 抽题：高级地区倾向高难度题，普通区域均衡抽取
        cats = None
        q = self.deck.draw(cats)
        b["q"] = q
        b["picked"] = None
        b["locked"] = False
        b["turn_active"] = True
        self.render_battle_question_text()
        self._draw_action_buttons()

    def render_battle_question_text(self):
        for it in getattr(self, "_q_item_ids", []):
            self.canvas.delete(it)
        self._q_item_ids = []
        b = self.battle
        if not b or not b["q"] or b.get("over") or self.screen != "battle":
            return
        c = self.canvas
        q = b["q"]
        stars = "★" * q["difficulty"] + "☆" * (3 - q["difficulty"])
        self._q_item_ids.append(self.text(264, 504, f"[{q['category']} · {stars}]  第 {b['round_no']} 回合", size=10, color="#FFD98A", bold=True))
        arm_txt = "本次答对释放 → " + self.battle_action_label(b["pending_action"])
        arm_txt = self.tk_wrap(arm_txt, 10, 300, True, 1)[0]
        self._q_item_ids.append(self.text(1000, 504, arm_txt, size=10, color="#7EF9E1", bold=True, anchor="ne"))

        # 题干（压缩代码缩进空白，4 行显示更多代码上下文，不碰下方选项卡；点击题干弹完整题目）
        import re as _re_q
        _qls = []
        for _src_ln in str(q["question"]).split("\n"):
            _s_ln = _src_ln.strip()
            if not _s_ln:
                continue
            _qls.extend(self.tk_wrap(_s_ln, 10, 718, True, 2))
        if not _qls:
            _qls = self.tk_wrap(str(q["question"]), 10, 718, True, 4)
        _trunc = len(_qls) > 4
        lines = _qls[:4]
        if _trunc and lines:
            lines[-1] = lines[-1][:36] + "…"
        fsz = 10
        lh = 17
        y0 = 523
        font_t = (FONT_UI_NAME, fsz, "bold")
        for li, ln in enumerate(lines):
            iid = c.create_text(264, y0 + li * lh, text=ln, fill="#F2F6FF", anchor="nw", font=font_t, tags=("ui",))
            self._q_item_ids.append(iid)
            c.tag_bind(iid, "<Button-1>", lambda e: self.open_full_question_dialog())

        # 4 张选项卡（2×2 美术卡）
        picked = b["picked"]
        for i in range(4):
            letter = "ABCD"[i]
            opt_text = q["options"][i]
            col, row = i % 2, i // 2
            x, y = 262 + col * 380, 596 + row * 92
            state = "normal"
            if picked is not None:
                if letter == q["answer"]:
                    state = "right"
                elif letter == picked:
                    state = "wrong"
            it_id = self._option_card(x, y, 368, 84, letter, opt_text, state, picked is None)
            self._q_item_ids.append(it_id)

    def _option_card(self, x, y, w, h, letter, text, state, clickable):
        key = ("opt", w, h, letter, text, state)
        im = self.ui.pil_cache.get(key)
        if im is None:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            if state == "right":
                bg_c, bd_c, badge_c = (28, 78, 54, 255), (110, 245, 165, 255), (46, 170, 100, 255)
            elif state == "wrong":
                bg_c, bd_c, badge_c = (88, 26, 38, 255), (255, 100, 115, 255), (210, 58, 74, 255)
            else:
                bg_c, bd_c, badge_c = (26, 38, 62, 248), (110, 140, 195, 210), (52, 78, 128, 255)
            d.rounded_rectangle([1, 1, w - 2, h - 2], radius=12, fill=bg_c, outline=bd_c, width=2)
            d.ellipse([10, h / 2 - 17, 44, h / 2 + 17], fill=badge_c, outline=bd_c, width=2)
            f_l = get_font(17, "bold")
            d.text((27, h / 2), letter, font=f_l, fill=(255, 255, 255, 255), anchor="mm")

            # 选项文字像素折行（最多 3 行）
            fsz = 12 if len(text) > 45 else 13
            f_opt = get_font(fsz, "bold")
            lines, cur = [], ""
            for ch in str(text):
                test = cur + ch
                if d.textlength(test, font=f_opt) > (w - 64) and cur:
                    lines.append(cur)
                    cur = ch
                else:
                    cur = test
            if cur:
                lines.append(cur)
            if len(lines) > 3:
                lines = lines[:3]
                lines[-1] = lines[-1][:-1] + "…"
            lh = fsz + 5
            ty = (h - len(lines) * lh) / 2
            for ln in lines:
                d.text((54, ty), ln, font=f_opt, fill=(242, 246, 255, 255), stroke_width=1, stroke_fill=(8, 12, 24, 160))
                ty += lh
            self.ui.pil_cache[key] = im

        ph = photo_from_pil(im)
        c = self.canvas
        item = c.create_image(x, y, image=ph, anchor="nw", tags=("ui",))
        self._ui_hold_photos.append(ph)
        idx_map = {"A": 0, "B": 1, "C": 2, "D": 3}
        oi = idx_map[letter]
        if clickable:
            c.tag_bind(item, "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
            c.tag_bind(item, "<Leave>", lambda e: self.canvas.configure(cursor="arrow"))
            c.tag_bind(item, "<Button-1>", lambda e, i=oi: self.answer_battle(i))
        return item

    def answer_battle(self, choice_idx):
        b = self.battle
        if not b or b["locked"] or b["over"] or not b["q"]:
            return
        b["locked"] = True
        b["turn_active"] = False
        letter = "ABCD"[choice_idx]
        b["picked"] = letter
        q = b["q"]
        right = letter == q["answer"]
        s = self.st
        s["total_answered"] += 1

        # 知识点/易混/例子解析（答题反馈）
        try:
            import rpg_data as _rd
            kp, confuse, ex_code = _rd.get_knowledge_tip(q)
        except Exception:
            kp, confuse, ex_code = q.get("knowledge_point", "Python 语法应用"), "注意条件边界与数据类型", ""

        if right:
            s["total_correct"] += 1
            cat = q["category"]
            s["cat_correct"][cat] = s.get("cat_correct", {}).get(cat, 0) + 1
            # 学派修为按题分类加成
            for sk_key, sk_info in C.SCHOOLS_V3.items():
                if cat in sk_info["categories"]:
                    gain = 8 + q["difficulty"] * 2
                    s["qi"][sk_key] = s["qi"].get(sk_key, 0) + gain
                    # 主修分类给满修为，辅修分类也给，十系都能稳步成长
            # 全学派保底少量修为，避免新系学不到
            self.push_battle_log(f"回答正确！释放【{self.battle_action_label(b['pending_action'])}】！", "#7CE8A8")
            self.sound.play("ok")
            self.feed_pet_by_question(quiet=True)
        else:
            cat = q["category"]
            s["cat_wrong"] = s.get("cat_wrong", {})
            s["cat_wrong"][cat] = s.get("cat_wrong", {}).get(cat, 0) + 1
            import game as core
            core.add_wrong(self.wrong_book, q)
            core.save_wrong_book(self.wrong_book)
            self.push_battle_log(f"答错（正解 {q['answer']}）：{q['explanation'][:32]}", "#FF8E9E")

        # 解析知识点与易混概念（写进战报区）
        self.push_battle_log(f"考点：{str(kp)[:26]}", "#8FD8FF")
        self.push_battle_log(f"易混：{str(confuse)[:28]}", "#FFE08A")
        self.save_state()
        self.render_battle_question_text()

        # 答对 → 时间轴执行玩家出招；答错 → 主角短暂破绽，直接进入怪物回合
        t0 = time.monotonic()
        if right:
            self.schedule(0.12, lambda: self.exec_player_action(t0 + 0.12))
        else:
            b["hero_flash_until"] = t0 + 0.5
            self.float_dmg("破绽！", 390, 300, "#FF7A88", size=26)
            self.schedule(0.65, lambda: self.start_enemy_turn())

    def push_battle_log(self, msg, color=None):
        b = self.battle
        if not b:
            return
        b["log"].append(msg)
        if len(b["log"]) > 40:
            b["log"] = b["log"][-40:]

    def float_dmg(self, text, x, y, color="#FFFFFF", size=28, dur=1.05):
        self.dmg_floats.append({"text": str(text), "x": x, "y": y, "color": color, "size": size, "start": time.monotonic(), "dur": dur})

    def spawn_vfx(self, key, x, y, scale0=0.4, scale1=1.25, dur=0.55, rot0=0, rot1=35, alpha=1.0):
        if key not in self.manifest:
            return
        self.vfx_anims.append({"key": key, "x": x, "y": y, "s0": scale0, "s1": scale1, "start": time.monotonic(),
                               "dur": dur, "r0": rot0, "r1": rot1, "alpha": alpha})

    def spawn_particles(self, x, y, color, count=26, speed=260):
        for _ in range(count):
            ang = random.uniform(0, math.pi * 2)
            sp = random.uniform(0.25, 1.0) * speed
            self.particles_v3.append({
                "x": x, "y": y, "vx": math.cos(ang) * sp, "vy": math.sin(ang) * sp - 40, "grav": 240,
                "r": random.uniform(2.5, 6.0), "life": 0, "max": random.uniform(0.45, 0.95), "color": color,
            })

    def shake(self, mag=12, dur=0.28):
        self.shake_until = time.monotonic() + dur
        self.shake_mag = mag

    def schedule(self, delay, fn):
        self.timeline.append({"at": time.monotonic() + max(0.0, delay), "fn": fn})
        self.timeline.sort(key=lambda it: it["at"])

    def set_hero_tween(self, x0, y0, x1, y1, dur, arc=50):
        self.battle["hero_tween"] = {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "dur": dur, "arc": arc, "start": time.monotonic()}

    # ==================================================================
    # 三、玩家出招编排（近战/远攻/召唤/附魔/奥义 + 攻速连击 + 克制）
    # ==================================================================
    def exec_player_action(self, t_start):
        b = self.battle
        if not b or b["over"]:
            return
        now = time.monotonic()
        act = b["pending_action"]
        stats = self.stats

        # 计算普攻段数（攻速机制：每 100 点 1 段，余数概率追加，上限 4 段）
        eff_speed = stats["speed"] + b.get("haste_buff", 0) + (40 if b.get("enchant") else 0)
        base_hits = max(1, min(4, int(eff_speed // 100)))
        rem = eff_speed % 100
        if random.randint(1, 100) <= rem and base_hits < 4:
            base_hits += 1

        if act[0] == "skill":
            _, sc, si, lv = act
            sk_info = C.SCHOOLS_V3[sc]
            sk = sk_info["skills"][si]
            mp = sk["mp"]
            if b["mp"] < mp:
                act = ("basic",)
            else:
                b["mp"] -= mp
                self.exec_skill(sc, si, lv, sk)
                # 玩家技能后由召唤兽/宠物补刀，再进入敌方回合
                self.schedule(1.45 if sk["kind"] != "ult" else 2.05, self.after_player_phase)
                return

        if act[0] == "pet":
            self.exec_pet_assist()
            self.schedule(0.95, self.after_player_phase)
            return

        # ---------------- 普通攻击（武器风格决定近战/远攻，攻速决定连击段数） ----------------
        wpn = stats["wpn"]
        style = wpn["style"]
        b["hero_pose"] = "attack" if style == "melee" else "cast"
        b["hero_pose_until"] = now + 0.85
        hero_school = wpn.get("elem")  # 武器自带元素属性

        # 武器附魔效果存在时普攻追加元素伤害与特效
        ench = b.get("enchant")
        ench_extra_ratio = ench["ratio"] if ench else 0.0
        if ench:
            hero_school = ench["school"]

        for h in range(base_hits):
            delay = h * 0.16
            def strike(dd=delay, hh=h):
                if not self.battle or self.battle["over"]:
                    return
                self.battle_strike_damage(sc=hero_school, mult=1.0 * stats["level_skill_mult"], is_basic=True,
                                          ench_ratio=ench_extra_ratio, label=("连击×%d" % (hh + 1)) if base_hits > 1 else None)
            self.schedule(0.22 + delay, strike)

        if style == "melee":
            # 突进到怪物跟前斩击后返回，带残影
            self.set_hero_tween(STAGE_X0, STAGE_Y_FLOOR, MON_X0 - 135, MON_Y_FLOOR - 6, 0.22, arc=42)
            self.schedule(0.25 + base_hits * 0.15, lambda: self.set_hero_tween(self.current_hero_x(), STAGE_Y_FLOOR, STAGE_X0, STAGE_Y_FLOOR, 0.30, arc=38))
            total_dur = 0.25 + base_hits * 0.15 + 0.5
        else:
            # 远程射击：每段发射一枚武器/元素弹
            for h in range(base_hits):
                self.schedule(h * 0.16 + 0.05, lambda: self.spawn_projectile(STAGE_X0 + 20, 320, MON_X0 - 30, 340, hero_school, wpn["icon_kind"], wpn.get("icon")))
            self.battle["hero_pose_until"] = time.monotonic() + 0.3 + base_hits * 0.16
            total_dur = 0.3 + base_hits * 0.16 + 0.35

        self.schedule(total_dur, self.after_player_phase)

    def current_hero_x(self):
        b = self.battle
        tw = b.get("hero_tween")
        if tw:
            p = min(1.0, (time.monotonic() - tw["start"]) / max(0.01, tw["dur"]))
            return tw["x0"] + (tw["x1"] - tw["x0"]) * p
        return STAGE_X0

    def exec_skill(self, sc, si, lv, sk):
        b = self.battle
        sinfo = C.SCHOOLS_V3[sc]
        now = time.monotonic()
        mult = sk["evo_mult"] if lv >= 4 else sk["mult"][min(2, lv - 1)]
        fx = sk.get("fx", {})
        kind = sk["kind"]
        nm = C.skill_name(sc, si, lv, self.st["school_evo"].get(sc, False))

        # 大招 / 神阶触发 Cut-in 特写横幅
        if kind == "ult" or lv >= 4:
            b["cutin"] = {"school": sc, "name": nm, "start": now, "dur": 0.95}
        # AI 原画专属技能特效：近战斩击与远攻/召唤/附魔均在怪物/主角周围绽放
        _k1 = fx.get("_vfx_img")
        _k2 = fx.get("_vfx_img2")
        if _k1 and _k1 in self.manifest:
            self.spawn_vfx(_k1, MON_X0 - 15, 325, scale0=0.95, scale1=1.95, dur=0.88, rot0=0, rot1=(30 if kind == "melee" else 0), alpha=1.0)
        if _k2 and _k2 in self.manifest and kind in ("ult", "summon", "ranged"):
            self.spawn_vfx(_k2, MON_X0 + 35, 305, scale0=0.9, scale1=1.85, dur=1.05, rot0=15, rot1=75, alpha=1.0)
        try:
            self.spawn_particles(MON_X0, 330, sinfo.get("color", "#FFD25E"), 34, 330)
            self.shake_until = now + 0.28
            self.shake_mag = 7 if kind in ("ult", "melee") else 4
        except Exception:
            pass

        # 施加护盾、回血、回蓝、净化等自身增益
        def self_benefits():
            st = self.stats
            if "shield" in fx:
                val = int(b["max_hp"] * fx["shield"])
                b["shield"] += val
                self.float_dmg(f"护盾 +{val}", STAGE_X0, 280, "#8FD8FF", size=22)
            if "regen_buff" in fx:
                b["regen_buff"] = b.get("regen_buff", 0) + fx["regen_buff"]
            if kind == "enchant":
                b["enchant"] = {"school": sc, "turns": fx.get("enchant_turns", 4), "ratio": fx.get("enchant_ratio", 0.38)}
                b["haste_buff"] = max(b.get("haste_buff", 0), fx.get("haste", 0))
                self.spawn_vfx("vfx_enchant_fx", STAGE_X0, 330, scale0=0.5, scale1=1.15, dur=0.85, rot0=0, rot1=90)
                self.spawn_vfx("vfx_magic_circle_ring", STAGE_X0, STAGE_Y_FLOOR - 14, scale0=0.3, scale1=0.85, dur=0.8, rot0=0, rot1=180)
                self.float_dmg("武器附魔!", STAGE_X0, 240, sinfo["light"], size=26)
                self.push_battle_log(f"武器缠绕【{sinfo['name']}】附魔，普攻附加元素伤害并提升攻速！", sinfo["light"])

        if kind == "enchant":
            b["hero_pose"] = "cast"
            b["hero_pose_until"] = now + 0.8
            self.schedule(0.12, self_benefits)
            self.schedule(0.22, lambda: self.deal_skill_damage_to_mon(sc, mult * 0.7, fx, nm))

        elif kind == "melee":
            b["hero_pose"] = "attack"
            b["hero_pose_until"] = now + 1.0
            self.schedule(0.18, self_benefits)
            self.set_hero_tween(STAGE_X0, STAGE_Y_FLOOR, MON_X0 - 125, MON_Y_FLOOR - 8, 0.24, arc=76)
            self.schedule(0.40, lambda: self.deal_skill_damage_to_mon(sc, mult, fx, nm))
            self.schedule(0.62, lambda: self.set_hero_tween(MON_X0 - 125, MON_Y_FLOOR - 8, STAGE_X0, STAGE_Y_FLOOR, 0.32, arc=48))

        elif kind == "ranged":
            b["hero_pose"] = "cast"
            b["hero_pose_until"] = now + 0.85
            self.schedule(0.14, self_benefits)
            hits = fx.get("hits", 1)
            for k in range(min(4, hits)):
                def fire_ranged(kk=k):
                    self.spawn_projectile(STAGE_X0 + 25, 305, MON_X0 - 20 + random.randint(-30, 30), 335 + random.randint(-35, 25), sc, "orb", None)
                self.schedule(0.16 + k * 0.12, fire_ranged)
            # 弹道飞行 0.30s 后落点爆炸（多颗弹道由多段伤害分担，避免同一特效叠太密）
            self.schedule(0.48, lambda: self.deal_skill_damage_to_mon(sc, mult, fx, nm, vfx_scale=1.15 if hits > 1 else 1.0))

        elif kind == "summon":
            b["hero_pose"] = "cast"
            b["hero_pose_until"] = now + 1.3
            self.schedule(0.12, self_benefits)
            sx, sy = 492, STAGE_Y_FLOOR - 6
            # 先亮法阵再召唤神祇本尊立绘登场
            self.spawn_vfx("vfx_magic_circle_ring", sx, sy - 8, scale0=0.3, scale1=0.72, dur=0.9, rot0=0, rot1=240)
            def summon_arrive():
                # 场上最多同时驻留 2 位召唤神，超出则替换最早的
                b["summons"].append({"school": sc, "turns": fx.get("summon_turns", 3), "ratio": fx.get("summon_ratio", 0.3), "born": time.monotonic(), "lunge": 0})
                if len(b["summons"]) > 2:
                    b["summons"].pop(0)
                self.float_dmg(f"{sinfo['summon_name']}·降临!", sx, 220, sinfo["light"], size=21)
                self.push_battle_log(f"召唤【{sinfo['summon_name']}】登场，将在接下来 {fx.get('summon_turns', 3)} 回合助战！", sinfo["light"])
                self.sound.play("skill")
            self.schedule(0.35, summon_arrive)
            self.schedule(0.62, lambda: self.deal_skill_damage_to_mon(sc, mult, fx, nm, vfx_scale=1.2))

        else:  # ult 奥义：Cut-in 后全屏爆炸
            b["hero_pose"] = "attack"
            b["hero_pose_until"] = now + 1.6
            self.schedule(0.85, self_benefits)
            def ult_impact():
                # 全屏级大招：多个巨型特效叠爆 + 强震屏
                vk_u = fx.get("_vfx_img") if fx.get("_vfx_img") in self.manifest else sinfo["vfx"]
                self.spawn_vfx(vk_u, MON_X0 - 20, 330, scale0=0.6, scale1=2.5, dur=1.15, rot0=-20, rot1=45)
                vk_u2 = fx.get("_vfx_img2")
                self.spawn_vfx(vk_u2 if (vk_u2 and vk_u2 in self.manifest) else ("vfx_boss_ult_fx" if "vfx_boss_ult_fx" in self.manifest else sinfo["vfx"]),
                               MON_X0 - 80, 300, scale0=0.4, scale1=2.0, dur=0.95, rot0=40, rot1=-50, alpha=0.85)
                if vk_u and vk_u in self.manifest:
                    self.schedule(0.16, lambda: self.spawn_vfx(vk_u, MON_X0 + 35, 350, scale0=0.5, scale1=2.1, dur=0.9, rot0=25, rot1=-30, alpha=0.9))
                self.spawn_vfx("vfx_magic_circle_ring", MON_X0, STAGE_Y_FLOOR - 10, scale0=0.5, scale1=1.5, dur=0.8, rot0=0, rot1=120)
                self.deal_skill_damage_to_mon(sc, mult, fx, nm, vfx_scale=1.5, skip_spawn=True)
            self.schedule(0.88, ult_impact)

    def spawn_projectile(self, x0, y0, x1, y1, school_key, kind="orb", wpn_icon=None):
        col = C.SCHOOLS_V3[school_key]["color"] if school_key in C.SCHOOLS_V3 else "#FFD66E"
        self.proj_v3.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "start": time.monotonic(), "dur": 0.30,
                             "color": col, "icon": wpn_icon if kind != "orb" else None})

    def battle_strike_damage(self, sc=None, mult=1.0, is_basic=True, ench_ratio=0.0, label=None):
        """单次攻击命中结算（含克制、暴击、附魔、防御削减、特效与闪白）。"""
        b = self.battle
        if not b or b["over"]:
            return
        st = self.stats
        school = sc or st["wpn"].get("elem") or "fire"
        rel = C.element_mult(school, b["mon_school"])
        wpn = st["wpn"]
        raw = st["atk"] * mult
        if is_basic and wpn.get("elem") and wpn["elem"] == b["mon_school"]:
            pass
        # 命中结算：攻 - 防 * (1 - 穿透) 折算，避免高防怪物完全不掉血
        def_per = wpn.get("df", 0) * 0 + st["df"] * 0  # 防御不计入普攻减伤来源，保持攻击主导
        eff_df = b["mon_df"] * (0.75 if is_basic else 0.85)
        dmg = max(4, (raw * 0.95 - eff_df * 0.65)) * rel
        if b["mon_status"].get("curse", 0) > 0:
            dmg *= 1.15

        # 武器/附魔元素附加伤害
        bonus_e = 0
        if is_basic:
            bonus_e = st.get("enchant", 0) * 0.55
            if ench_ratio > 0 and b.get("enchant"):
                bonus_e += st["atk"] * ench_ratio * 0.45
        crit = random.randint(1, 100) <= st["crit"]
        if crit:
            dmg *= st["crit_dmg"] / 100.0
        total = int(max(3, (dmg + bonus_e) * random.uniform(0.92, 1.08)))

        self.apply_damage_to_mon(total, school, crit=crit, extra_tag=label, extra_rel=rel)
        # 吸血与武器特效
        ls = st.get("lifesteal", 0)
        if ls > 0:
            heal = int(total * ls)
            if heal > 0:
                b["hp"] = min(b["max_hp"], b["hp"] + heal)
        if is_basic and st["wpn"].get("shield_hit"):
            b["shield"] += st["wpn"]["shield_hit"]
        # 挥斩斩击特效（近战）或命中十字光
        if self.battle["pending_action"][0] == "basic" and st["wpn"]["style"] == "melee":
            self.spawn_vfx("vfx_slash_fx", MON_X0 - 40 + random.randint(-20, 30), 325 + random.randint(-20, 20),
                           scale0=0.75, scale1=0.45, dur=0.28, rot0=random.choice([-25, 25]), rot1=0, alpha=0.95)

    def deal_skill_damage_to_mon(self, sc, mult, fx, name, vfx_scale=1.0, skip_spawn=False):
        b = self.battle
        if not b or b["over"]:
            return
        st = self.stats
        sinfo = C.SCHOOLS_V3[sc]
        rel = C.element_mult(sc, b["mon_school"])
        # 学派伤害加成
        sb = st.get("school_bonus", {}).get(sc, 0)
        bonus_skill = st.get("bonus_skill", 0)
        pierce = fx.get("pierce", 0)
        eff_df = b["mon_df"] * (1 - pierce)
        base = (st["atk"] * mult * st["level_skill_mult"] * (1 + sb + bonus_skill) - eff_df * 0.6) * rel
        crit_chance = st["crit"] + fx.get("crit_up", 0)
        crit = random.randint(1, 100) <= crit_chance
        if crit:
            base *= st["crit_dmg"] / 100.0
        total = int(max(5, base * random.uniform(0.95, 1.08)))

        if not skip_spawn:
            vk1 = fx.get("_vfx_img") if fx.get("_vfx_img") in self.manifest else sinfo["vfx"]
            self.spawn_vfx(vk1, MON_X0 - 10, 330, scale0=0.45, scale1=1.45 * vfx_scale, dur=0.80, rot0=-18, rot1=22)
            vk2 = fx.get("_vfx_img2")
            if vk2 and vk2 in self.manifest:
                self.spawn_vfx(vk2, MON_X0 - 45, 305, scale0=0.3, scale1=1.15 * vfx_scale, dur=0.68, rot0=30, rot1=-35, alpha=0.85)
        self.deal_final_damage(total, school=sc, crit=crit, rel=rel, name=name)

        # 异常状态附加
        ms = b["mon_status"]
        for stat_key in ("burn", "poison", "stun", "freeze", "bleed", "curse"):
            val = fx.get(stat_key)
            if val:
                if stat_key in ("stun", "freeze"):
                    # 高阶 Boss 有抗性，眩晕概率触发
                    chance = 55 if b["mon_rank"] in ("D", "C", "B") else 30
                    if random.randint(1, 100) <= chance:
                        ms[stat_key] = max(ms.get(stat_key, 0), val)
                        self.float_dmg("眩晕!" if stat_key == "stun" else "冰冻!", MON_X0, 230, "#9FE8FF", size=22)
                else:
                    ms[stat_key] = min(6, ms.get(stat_key, 0) + val)
                    cn = {"burn": "灼烧", "poison": "中毒", "bleed": "流血", "curse": "诅咒"}[stat_key]
                    self.push_battle_log(f"{b['mon_name']} 陷入【{cn}】状态（{ms[stat_key]} 层）！", sinfo["color"])

        # 生命汲取与治愈
        ls = fx.get("lifesteal", 0)
        heal_r = fx.get("heal_ratio", 0)
        heal = int(total * (ls + heal_r * 0.6))
        if fx.get("dispel"):
            b["hero_status"]["curse"] = 0
            b["hero_status"]["poison"] = max(0, b["hero_status"]["poison"] - 2)
        if heal > 0:
            b["hp"] = min(b["max_hp"], b["hp"] + heal)
            self.float_dmg(f"回复 +{heal}", STAGE_X0, 260, "#7CE8A8", size=22)
            self.spawn_vfx("vfx_heal_fx", STAGE_X0, 320, scale0=0.4, scale1=0.8, dur=0.75, rot0=0, rot1=0)
        if fx.get("dispel"):
            b["hero_status"] = {k: 0 for k in b["hero_status"]}

    def apply_damage_to_mon(self, total, school, crit=False, extra_tag=None, extra_rel=1.0):
        self.deal_final_damage(total, school, crit, extra_rel, extra_tag)

    def deal_final_damage(self, total, school="fire", crit=False, rel=1.0, name=None):
        b = self.battle
        if not b or b["over"]:
            return
        now = time.monotonic()
        b["mon_hp"] = max(0, b["mon_hp"] - total)
        b["dmg_dealt"] = b.get("dmg_dealt", 0) + total
        b["max_hit"] = max(b.get("max_hit", 0), total)
        b["mon_flash_until"] = now + 0.15
        b["mon_red_until"] = now + 0.22
        b["mon_hurt_until"] = now + 0.30
        self.shake(16 if crit else 10, 0.24 if crit else 0.18)
        self.spawn_particles(MON_X0 - 20, 330, C.SCHOOLS_V3[school]["color"] if school in C.SCHOOLS_V3 else "#FFD25E", 34 if crit else 20)

        col = "#FFE14D" if crit else ("#FF7B9C" if rel > 1 else "#FFFFFF")
        txt = f"-{total}" + (" 暴击!" if crit else "")
        self.float_dmg(txt, MON_X0 - 20 + random.randint(-30, 30), 245 + random.randint(-15, 10), col, size=34 if crit else 27)
        if rel > 1:
            self.float_dmg("WEAK 克制!", MON_X0, 205, "#7CE8A8", size=18)
        elif rel < 1:
            self.float_dmg("抵抗", MON_X0, 205, "#AAB8D0", size=16)
        if name:
            self.push_battle_log(f"{name} 命中，造成 {total} 伤害" + ("（暴击！）" if crit else "。"), "#FFE08A")
        self.sound.play("hit")

        if b["mon_hp"] <= 0:
            self.monster_die_sequence()

    def monster_die_sequence(self):
        b = self.battle
        if not b or b.get("dying"):
            return
        b["dying"] = True
        now = time.monotonic()
        self.spawn_vfx(b["mon_school"] and C.SCHOOLS_V3[b["mon_school"]]["vfx"] or "vfx_fire_fx", MON_X0, 330, scale0=0.4, scale1=1.9, dur=0.85)
        self.spawn_vfx("vfx_boss_ult_fx", MON_X0, 330, scale0=0.3, scale1=1.5, dur=0.8)
        self.spawn_particles(MON_X0, 330, "#FFE08A", 60, 340)
        self.shake(18, 0.4)
        self.push_battle_log(f"击败【{b['mon_name']}】！", "#7CE8A8")
        # 清掉后续未执行的攻击动作，只保留结算跳转
        self.timeline = [it for it in self.timeline if it.get("keep_on_death")]
        self.schedule(1.05, lambda: self.finish_battle(True))

    def after_player_phase(self):
        b = self.battle
        if not b or b["over"] or b.get("dying"):
            return
        # 驻场召唤兽轮流发动助战攻击！
        for i, sm in enumerate(list(b["summons"])):
            def summon_strike(sinfo_sm=sm):
                if not self.battle or self.battle["over"] or self.battle["mon_hp"] <= 0:
                    return
                sc = sinfo_sm["school"]
                sinfo = C.SCHOOLS_V3[sc]
                # 召唤兽前冲动画标记
                sinfo_sm["lunge_until"] = time.monotonic() + 0.35
                self.spawn_projectile(505, 330, MON_X0 - 30, 340, sc, "orb", None)
                self.spawn_vfx(sinfo["vfx"], MON_X0 - 10, 335, scale0=0.25, scale1=0.85, dur=0.48, rot0=0, rot1=30)
                dmg = int(self.stats["atk"] * sinfo_sm["ratio"] * self.stats["level_skill_mult"] * C.element_mult(sc, self.battle["mon_school"]))
                self.deal_final_damage(max(4, dmg), school=sc, name=f"{sinfo['summon_name']}助战")
            self.schedule(i * 0.28, summon_strike)

        last_delay = 0.35 + len(b["summons"]) * 0.28
        self.schedule(last_delay, self.start_enemy_turn)

    # ==================================================================
    # 四、宠物助战与药剂
    # ==================================================================
    def exec_pet_assist(self):
        b = self.battle
        ap = self.st.get("active_pet")
        if not ap or b["mp"] < 15:
            self.battle_strike_damage()
            return
        b["mp"] -= 15
        b["pet_cd"] = 2
        pinfo_school = ap  # fire/light/dark
        sinfo = C.SCHOOLS_V3.get(pinfo_school, C.SCHOOLS_V3["fire"])
        self.spawn_projectile(315, 420, MON_X0 - 30, 345, pinfo_school, "orb", None)
        self.schedule(0.32, lambda: self.spawn_vfx(sinfo["vfx"], MON_X0 - 20, 330, scale0=0.35, scale1=1.0, dur=0.55))
        mult = 1.5 + self.st["pets"][ap]["stage"] * 0.45 + self.st["pets"][ap]["lv"] * 0.06
        self.schedule(0.32, lambda: self.deal_final_damage(int(self.stats["atk"] * mult), school=pinfo_school, name="宠物助战"))
        self.push_battle_log("出战宠物奋力扑击，释放专属灵技！", "#FF9BC4")

    def use_battle_potion(self):
        b = self.battle
        s = self.st
        if not b or b["over"]:
            return
        if s.get("potions", 0) <= 0 or b["potions_used"] >= 4:
            self.show_toast("本局药水次数已用完或药水不足！通关怪物与战斗有概率掉落药水。", 520, 200)
            return
        s["potions"] -= 1
        b["potions_used"] += 1
        heal = int(b["max_hp"] * 0.38)
        b["hp"] = min(b["max_hp"], b["hp"] + heal)
        self.spawn_vfx("vfx_heal_fx", STAGE_X0, 320, scale0=0.4, scale1=0.8, dur=0.8)
        self.float_dmg(f"生命 +{heal}", STAGE_X0, 260, "#7CE8A8", size=26)
        self.push_battle_log(f"饮用生命药水，恢复 {heal} 点生命。", "#7CE8A8")
        self.save_state()
        self._draw_action_buttons()

    # ==================================================================
    # 五、敌方回合：专属 3 招式轮换 + 蓄力奥义 + 半血狂暴 + 状态 DOT
    # ==================================================================
    def start_enemy_turn(self):
        b = self.battle
        if not b or b["over"] or b.get("dying") or b["mon_hp"] <= 0:
            return
        now = time.monotonic()
        ms = b["mon_status"]
        hs = b["hero_status"]

        # 1. 怪物身上的 DOT 结算
        dot_total = 0
        dot_desc = []
        if ms.get("burn", 0) > 0:
            d = int(self.stats["atk"] * 0.16 * ms["burn"])
            dot_total += d
            dot_desc.append(f"灼烧 {d}")
            ms["burn"] = max(0, ms["burn"] - 1)
        if ms.get("poison", 0) > 0:
            d = int(self.stats["atk"] * 0.15 * ms["poison"])
            dot_total += d
            dot_desc.append(f"剧毒 {d}")
            ms["poison"] = max(0, ms["poison"] - 1)
        if dot_total > 0:
            self.spawn_vfx(C.SCHOOLS_V3["poison"]["vfx"], MON_X0, 340, scale0=0.25, scale1=0.75, dur=0.5)
            self.deal_final_damage(dot_total, school="poison")
            self.push_battle_log(f"{b['mon_name']} 受到持续伤害：{'、'.join(dot_desc)}", "#B5FF3D")
            if b["mon_hp"] <= 0:
                return

        # 2. 眩晕/冰冻跳过怪物行动
        if ms.get("stun", 0) > 0 or ms.get("freeze", 0) > 0:
            key_s = "stun" if ms.get("stun", 0) > 0 else "freeze"
            ms[key_s] -= 1
            self.float_dmg("无法行动！", MON_X0, 250, "#9FE8FF", size=24)
            self.push_battle_log(f"{b['mon_name']} 被控制，本回合无法反击！", "#9FE8FF")
            self.schedule(0.6, self.end_round)
            return

        # 3. 蓄力大招节奏：每第 3 回合先聚气下一回合爆发，或直接每 3 回合放重击奥义
        mv_idx = b["boss_move_idx"] % 3
        mv_name = b["mon_moves"][mv_idx]
        b["boss_move_idx"] += 1

        if b["boss_charge_next"]:
            # 释放蓄力完毕的大绝招！
            mv_name = "奥义·" + b["mon_moves"][2]
            mult = 1.85 if b["mon_rank"] in ("D", "C") else 2.15
            b["boss_charge_next"] = False
            is_ult = True
        else:
            # 第 2 回合蓄力，第 3 回合爆发（高阶怪更频繁）
            if b["round_no"] % 3 == 2 and b["mon_rank"] in ("B", "A", "G", "S", "X"):
                b["boss_charge_next"] = True
                self.float_dmg("首领蓄力中…", MON_X0, 220, "#FFD25E", size=24)
                self.push_battle_log(f"{b['mon_name']} 正在蓄力【{b['mon_moves'][2]}】，下回合将释放恐怖大招！（可用药水或护盾应对）", "#FFD25E")
                self.spawn_vfx("vfx_magic_circle_ring", MON_X0, MON_Y_FLOOR - 8, scale0=0.3, scale1=1.1, dur=0.9, rot0=0, rot1=-240)
                self.schedule(0.7, self.end_round)
                return
            is_ult = (mv_idx == 2)
            mult = [0.88, 1.05, 1.28][mv_idx]

        # 4. 怪物出手动作（突进扑击或释放属性魔法）
        mon_tween_dur = 0.26
        b["mon_tween"] = {"x0": MON_X0, "x1": STAGE_X0 + 170, "dur": mon_tween_dur, "start": now, "back": False}
        is_ranged_mon = b["mon_school"] in ("water", "poison", "light", "spirit", "dark") and mv_idx != 0

        impact_delay = 0.36 if is_ranged_mon else 0.28
        if is_ranged_mon:
            b["mon_tween"] = None
            self.schedule(0.08, lambda: self.spawn_projectile(MON_X0 - 60, 320, STAGE_X0, 335, b["mon_school"], "orb", None))
            # 用属性弹道射向玩家，主角受击切换护盾格挡立绘
            def mon_ranged_fire():
                pass
        else:
            self.schedule(impact_delay + 0.12, lambda: self.reset_mon_tween())

        def impact_on_hero():
            self.reset_mon_tween()
            self.hero_take_damage(mult, mv_name, is_ult)
        self.schedule(impact_delay, impact_on_hero)
        self.schedule(impact_delay + 0.72, self.end_round)

    def reset_mon_tween(self):
        if self.battle:
            self.battle["mon_tween"] = None

    def hero_take_damage(self, mult, mv_name, is_ult=False):
        b = self.battle
        if not b or b["over"]:
            return
        st = self.stats
        now = time.monotonic()
        school = b["mon_school"]

        # 狂暴化增伤
        atk_mult = (1.22 if b["boss_enrage"] else 1.0) * b.get("boss_attack_mult", 1.0)
        curse_pen = 0.88 if b["hero_status"].get("curse", 0) > 0 else 1.0
        raw = b["mon_atk"] * mult * atk_mult
        # 玩家防御减伤
        dmg = max(3, raw * (110.0 / (110.0 + st["df"] * 1.6))) * curse_pen

        # 护盾优先吸收
        absorbed = 0
        if b["shield"] > 0:
            absorbed = min(b["shield"], int(dmg))
            b["shield"] -= absorbed
            dmg -= absorbed
        dealt = int(max(0, dmg))

        # 更新主角视觉受击状态
        b["hero_pose"] = "hurt"
        b["hero_pose_until"] = now + 0.55
        b["hero_flash_until"] = now + 0.45
        self.shake(14 if is_ult else 8, 0.25)

        vfx_key = "vfx_boss_ult_fx" if is_ult else C.SCHOOLS_V3[school]["vfx"]
        self.spawn_vfx(vfx_key, STAGE_X0, 330, scale0=0.4, scale1=1.35 if is_ult else 1.05, dur=0.65)
        self.spawn_particles(STAGE_X0, 335, C.SCHOOLS_V3[school]["color"], 28 if is_ult else 16)

        b["hp"] = max(0, b["hp"] - dealt)
        self.float_dmg(f"-{dealt}" + (f" (盾吸{absorbed})" if absorbed else ""), STAGE_X0, 245, "#FF6B7E", size=30 if is_ult else 24)
        self.push_battle_log(f"{b['mon_name']} 使出【{mv_name}】，对你造成 {dealt} 伤害" + (f"（护盾抵消 {absorbed}）" if absorbed else "") + "！", "#FF9AA8")

        # 按属性与招式附加异常状态
        st_key, st_cn = SCHOOL_STATUS.get(school, ("burn", "灼烧"))
        if st_key in ("burn", "poison", "curse") and random.randint(1, 100) <= (45 if is_ult else 22):
            b["hero_status"][st_key] = min(4, b["hero_status"].get(st_key, 0) + (2 if is_ult else 1))
            self.push_battle_log(f"你不慎陷入【{st_cn}】状态！", "#B5FF3D")
        elif st_key in ("stun",) and is_ult and random.randint(1, 100) <= 30:
            # 眩晕惩罚：额外损失少量生命表现冲击，不剥夺玩家答题权（答题权是核心玩法）
            extra = int(b["max_hp"] * 0.04)
            b["hp"] = max(1, b["hp"] - extra)
        if school == "wood" and dealt > 0:
            mheal = int(dealt * 0.25)
            b["mon_hp"] = min(b["mon_max_hp"], b["mon_hp"] + mheal)
            if mheal > 0:
                self.float_dmg(f"+{mheal}", MON_X0, 250, "#7CE8A8", size=20)

        if b["hp"] <= 0:
            self.timeline = [it for it in self.timeline if it.get("keep_on_death")]
            self.schedule(0.85, lambda: self.finish_battle(False))

    def end_round(self):
        b = self.battle
        if not b or b["over"] or b.get("dying") or self.screen != "battle":
            return
        # 主角每回合回复与 DOT
        regen = self.stats.get("regen", 0) + b.get("regen_buff", 0)
        if regen > 0:
            b["hp"] = min(b["max_hp"], b["hp"] + regen)
        if b["hero_status"].get("poison", 0) > 0:
            d = int(b["max_hp"] * 0.03 * b["hero_status"]["poison"])
            b["hp"] = max(1, b["hp"] - d)
            b["hero_status"]["poison"] -= 1
            self.float_dmg(f"毒 -{d}", STAGE_X0, 265, "#B5FF3D", size=18)
        if b["hero_status"].get("burn", 0) > 0:
            d = int(b["max_hp"] * 0.025 * b["hero_status"]["burn"])
            b["hp"] = max(1, b["hp"] - d)
            b["hero_status"]["burn"] -= 1

        # 蓝量自然恢复
        b["mp"] = min(b["max_mp"], b["mp"] + 14 + self.stats.get("mana_bonus", 0))

        # 持续时间递减
        if b.get("enchant"):
            b["enchant"]["turns"] -= 1
            if b["enchant"]["turns"] <= 0:
                b["enchant"] = None
                b["haste_buff"] = 0
                self.push_battle_log("武器附魔持续时间结束。", "#C9D8F5")
        if b.get("haste_buff"):
            b["haste_buff"] = max(0, b["haste_buff"] - 15)
        for sm in list(b["summons"]):
            sm["turns"] -= 1
            if sm["turns"] <= 0:
                b["summons"].remove(sm)
                self.push_battle_log(f"【{C.SCHOOLS_V3[sm['school']]['summon_name']}】完成使命返回神域。", "#C9D8F5")
        if b["pet_cd"] > 0:
            b["pet_cd"] -= 1

        # 半血狂暴检测
        if not b["boss_enrage"] and b["mon_hp"] <= b["mon_max_hp"] * 0.5:
            b["boss_enrage"] = True
            self.float_dmg("BOSS 狂暴化！", MON_X0, 200, "#FF3B5E", size=30)
            self.push_battle_log(f"{b['mon_name']} 进入半血【狂暴】状态，攻击力提升、周身杀气沸腾！", "#FF6B7E")
            self.shake(15, 0.4)
            self.spawn_vfx("vfx_dark_fx", MON_X0, 335, scale0=0.4, scale1=1.5, dur=0.8)

        b["round_no"] += 1
        b["hero_pose"] = "idle"
        self.next_battle_question()

    # ==================================================================
    # 五、胜负与结算页面（显示等级、击败数、剩余血量、金币与胜负结果）
    # ==================================================================
    def finish_battle(self, win):
        b = self.battle
        if not b or b["over"]:
            return
        b["over"] = True
        b["win"] = win
        self.timeline = []
        s = self.st
        stats = self.stats

        rk = C.RANKS[b["mon_rank"]]
        exp_gain = int(b["mon_base"]["exp"] * (0.95 if b["stage"] == "hunt" else 1.15))
        gold_gain = int(b["mon_base"]["gold"] * rk["rew_m"] * 0.42 * (1 + stats.get("gold_pct", 0) / 100.0))
        qi_gain = 18 + int(rk["rew_m"] * 8)
        shard_gain = 1 if b["mon_rank"] in ("B", "A") else (2 if b["mon_rank"] in ("G", "S") else (3 if b["mon_rank"] == "X" else 0))

        s["gold"] += gold_gain
        old_lv = s["level"]
        leveled = self.gain_exp(exp_gain, quiet=True)
        shard_sk = C.REGION_V3_MAP[b["rid"]]["shard_school"]
        s["shards"][shard_sk] = s["shards"].get(shard_sk, 0) + shard_gain
        # 为遭遇怪物的属性学派也涨一些修为
        s["qi"][b["mon_school"]] = s["qi"].get(b["mon_school"], 0) + qi_gain

        if win:
            s["boss_kills"] = s.get("boss_kills", 0) + (1 if b["stage"] == 3 else 0)
            s.setdefault("boss_kills_by_rank", {r: 0 for r in C.RANKS})[b["mon_rank"]] = s["boss_kills_by_rank"].get(b["mon_rank"], 0) + 1
            if b["stage"] == "hunt":
                s["hunt_kills"] = s.get("hunt_kills", 0) + 1
            else:
                key_c = f"{b['rid']}-{b['stage']}"
                if key_c not in s["cleared"]:
                    s["cleared"].append(key_c)
            # 概率掉落药水与晶石
            if random.random() < 0.35:
                s["potions"] += 1
            if b["mon_rank"] in ("A", "G", "S", "X") and random.random() < 0.6:
                s["crystals"] += 1
            # 胜利后恢复部分生命，让推图连贯
            b["hp"] = max(1, min(b["max_hp"], b["hp"] + int(b["max_hp"] * 0.35)))
        else:
            # 失败也给予少量安慰经验且保留生命 1 点便于结算显示
            b["hp"] = 0

        # 主角形态进阶检查
        self.check_hero_form_v3()
        self.stats = C.player_stats_v3(s)
        s["region_best"] = s.get("region_best", {})
        b["rewards"] = {"exp": exp_gain, "gold": gold_gain, "qi": qi_gain, "shard": shard_gain, "leveled": leveled, "old_lv": old_lv}
        self.save_state()
        self.sound.play("win" if win else "wrong")
        self.schedule(0.55, self.show_battle_result_screen)

    def check_hero_form_v3(self):
        s = self.st
        form = s.get("hero_form", 1)
        if form < 2 and (s["level"] >= 8 or f"{2}-3" in s["cleared"]) and sum(1 for v in s["skills"].values() if v > 0) >= 2:
            s["hero_form"] = 2
            self.show_toast("形态进阶！你的主角已从【银甲勇者】进阶为【元素魔剑士】（本体战甲立绘升级）！", 560, 220)
        elif s["hero_form"] == 2 and (s["level"] >= 22 or f"{5}-3" in s["cleared"]) and any(v >= 3 for v in s["skills"].values()):
            s["hero_form"] = 3
            self.show_toast("终极形态进阶！你的主角已觉醒为【圣魔神王】，生双翼执神剑！", 560, 220)

    def show_battle_result_screen(self):
        b = self.battle
        if not b or b.get("result_shown"):
            return
        b["result_shown"] = True
        self.timeline = []
        win = b.get("win", False)
        rg = C.REGION_V3_MAP[b["rid"]]
        rw = b.get("rewards", {"exp": 0, "gold": 0, "qi": 0, "shard": 0})
        s = self.st
        self.screen = "battle_result"
        self.clear_screen()
        self.set_bg(rg["map_key"])
        c = self.canvas
        # 全屏压暗
        self.panel(180, 70, 920, 660, kind="gold" if win else "card", accent="#FFD25E" if win else "#FF6B7E", alpha=246)

        title = "胜  利" if win else "力竭败北"
        sub_title = f"成功击败【{b['mon_name']}】（{C.RANKS[b['mon_rank']]['name']}）！" if win else f"被【{b['mon_name']}】击败，回去修炼再来挑战！"
        self.ptext(640, 106, title, size=48, color="#FFE8A8" if win else "#FF8E9E", style="serif",
                   anchor="n", grad=("#FFF8DC", "#E8B24C") if win else ("#FFD0D6", "#E14B62"), stroke=2, glow="#FFD25E" if win else "#FF4B5E")
        self.text(640, 190, sub_title, size=14, color="#E8EEFF", bold=True, anchor="n")

        # 左侧怪物立绘（等比缩略进左半区，绝不遮挡右侧战绩数字）
        ik = C.mon_asset_key(b["mon_key"])
        if ik in self.manifest:
            m_ph = self.thumb_tk(ik, 330, 335)
            if m_ph is not None:
                self.canvas.create_image(330, 415, image=m_ph, anchor="center", tags=("ui",))
        self.text(330, 596, f"最高单次伤害：{b.get('max_hit', 0)}", size=11, color="#FFD98A", bold=True, anchor="n")
        self.text(330, 618, f"总造成伤害：{b.get('dmg_dealt', 0)}", size=10, color="#FFE8A8", anchor="n")

        # 右侧战绩结算数值（用户要求的结算字段齐全）
        rx = 650
        self.text(rx, 236, "—— 战绩结算 ——", size=15, color="#8FD8FF", bold=True)
        rows = [
            ("当前等级 / 经验", f"Lv.{s['level']}" + (f"（战前 Lv.{rw.get('old_lv', s['level'])}）" if rw.get("leveled") else "")),
            ("累计击败怪物", f"{sum(s.get('boss_kills_by_rank', {}).values()) + s.get('hunt_kills', 0)} 只（野外击杀 {s.get('hunt_kills', 0)}）"),
            ("剩余生命值", f"{int(b['hp'])} / {b['max_hp']}"),
            ("当前金币", f"{s['gold']} 金币（本场 +{rw.get('gold', 0)}）"),
            ("获得经验值", f"+{rw.get('exp', 0)} EXP"),
            ("学派修为 / 残卷", f"修为 +{rw.get('qi', 0)}  |  残卷 +{rw.get('shard', 0)}"),
            ("通关进度", f"通关 {len(s['cleared'])} 关  |  晶石 {s['crystals']} 颗"),
        ]
        for i, (k, v) in enumerate(rows):
            yy = 276 + i * 46
            self.text(rx, yy, k, size=11, color="#C9D8F5")
            self.text(rx + 428, yy - 2, v, size=12, color="#FFE8A8", anchor="ne", bold=True)

        # 操作按钮
        if win:
            if b["stage"] != "hunt" and b["stage"] < 3:
                nxt = lambda: self.start_battle(b["rid"], b["stage"] + 1)
                lbl_n = f"乘胜追击：挑战第 {b['stage'] + 1} 关"
            else:
                nxt = lambda: self.start_battle(b["rid"], b["stage"])
                lbl_n = "继续野外猎杀" if b["stage"] == "hunt" else "再次挑战本区域"
            self.pbtn(620, 620, 450, 48, lbl_n, nxt, size=13, accent="#7CE8A8")
            self.pbtn(620, 676, 218, 42, "返回世界地图", lambda: self.back_to_map(b["rid"]), size=12)
            self.pbtn(852, 676, 218, 42, "回主页", self.go_home_clean, size=12)
        else:
            self.pbtn(620, 620, 450, 48, "原地满状态重新挑战本关", lambda: self.start_battle(b["rid"], b["stage"]), size=13, accent="#FF9C6B")
            self.pbtn(620, 676, 218, 42, "去刷题提升修为", self.go_practice_from_battle, size=12, accent="#8FD8FF")
            self.pbtn(852, 676, 218, 42, "回世界地图", lambda: self.back_to_map(b["rid"]), size=12)
        # 战前即画好静态，确保立绘立刻显示

    def go_practice_from_battle(self):
        self.battle = None
        self.timeline = []
        self.show_practice_menu()

    def back_to_map(self, rid):
        self.battle = None
        self.timeline = []
        self.selected_region = rid
        self.show_map()

    # ==================================================================
    # 六、每帧动态渲染（立绘动作、闪白红闪、残影、VFX、Cut-in、血条平滑）
    # ==================================================================
    def draw_battle_dynamic(self, t, dt):
        b = self.battle
        if not b:
            return
        c = self.canvas
        now = time.monotonic()

        # 屏幕震动偏移
        sx = sy = 0
        if now < getattr(self, "shake_until", 0):
            m = self.shake_mag
            sx, sy = random.uniform(-m, m), random.uniform(-m * 0.7, m * 0.7)

        # 1. 平滑血蓝条更新
        b["hp_disp"] += (b["hp"] - b["hp_disp"]) * min(1.0, dt * 12)
        b["mp_disp"] += (b["mp"] - b["mp_disp"]) * min(1.0, dt * 12)
        b["mon_hp_disp"] += (b["mon_hp"] - b["mon_hp_disp"]) * min(1.0, dt * 12)

        if "hp_bar_id" in b:
            c.coords(b["hp_bar_id"], 58, 97, 58 + max(0, min(1.0, b["hp_disp"] / b["max_hp"])) * 178, 112)
            c.itemconfig(b["hp_txt_id"], text=f"{int(b['hp_disp'])}/{b['max_hp']}" + (f" 盾{b['shield']}" if b["shield"] > 0 else ""))
            c.coords(b["mp_bar_id"], 58, 125, 58 + max(0, min(1.0, b["mp_disp"] / b["max_mp"])) * 178, 140)
            c.itemconfig(b["mp_txt_id"], text=f"{int(b['mp'])}/{b['max_mp']}")
            exp_ratio = self.st["exp"] / max(1, C.exp_needed_v3(self.st["level"]))
            c.coords(b["exp_bar_id"], 58, 153, 58 + min(1.0, exp_ratio) * 178, 165)
            c.itemconfig(b["info_lbl_id"], text=f"攻速 {self.stats['speed']+b.get('haste_buff',0)}  |  附魔 {self.stats['enchant']}  |  暴击 {self.stats['crit']}%\n回合 {b['round_no']}  |  药水 {self.st.get('potions',0)}  |  晶石 {self.st.get('crystals',0)}")
            c.coords(b["e_hp_bar_id"], 1024, 122, 1024 + max(0, b["mon_hp_disp"] / b["mon_max_hp"]) * 232, 140)
            c.itemconfig(b["e_hp_txt_id"], text=f"{int(b['mon_hp_disp'])} / {b['mon_max_hp']}")
            if "top_round_id" in b:
                c.itemconfig(b["top_round_id"], text=f"回合 {b['round_no']}  |  怪物位阶：{C.RANKS[b['mon_rank']]['name']}")
            # 战报逐行独立绘制（每条最多一行，颜色区分语义，内容不变不重画）
            log_tail = b["log"][-11:]
            lkey = (tuple(log_tail), b["round_no"])
            if lkey != b.get("_last_log_key"):
                for iid in b.get("log_line_ids", []):
                    c.delete(iid)
                b["log_line_ids"] = []
                for li, lg in enumerate(log_tail):
                    wl = self.tk_wrap(lg, 10, 224, False, 1)[0]
                    col = "#D8E4FA"
                    if "正确" in lg or "击败" in lg or "恢复" in lg or "习得" in lg:
                        col = "#8CF0B2"
                    elif "答错" in lg or "使出" in lg or "狂暴" in lg or "陷入" in lg:
                        col = "#FF9AA8"
                    elif "考点" in lg:
                        col = "#8FD8FF"
                    elif "易混" in lg or "蓄力" in lg or "附魔" in lg:
                        col = "#FFE08A"
                    b["log_line_ids"].append(self.text(1026, 525 + li * 22, wl, size=10, color=col))
                b["_last_log_key"] = lkey

        # 2. 地面法阵与场地光环（不震屏或轻震）
        if "vfx_magic_circle_ring" in self.manifest:
            ph_ring = self.sprite_tk("vfx_magic_circle_ring", scale=0.42, angle=t * 10, alpha=0.32)
            c.create_image(STAGE_X0 + sx, STAGE_Y_FLOOR - 8 + sy, image=ph_ring, anchor="center", tags=("dyn",))
            ph_ring2 = self.sprite_tk("vfx_magic_circle_ring", scale=0.52 * RANK_SCALE.get(b["mon_rank"], 1.0), angle=-t * 14, alpha=0.42)
            c.create_image(MON_X0 + sx, MON_Y_FLOOR - 8 + sy, image=ph_ring2, anchor="center", tags=("dyn",))


        # 4. 主角立绘（本体三动作姿态切换 / 时装皮肤变换舞动 + 呼吸 + 鼠标注视）
        skin_key = C.hero_base_asset_key(self.st)
        is_skin = skin_key.startswith("hero_skin")
        pose = b.get("hero_pose", "idle")
        if b.get("hero_pose_until", 0) < now:
            pose = "idle"
            b["hero_pose"] = "idle"

        h_tw = b.get("hero_tween")
        hx, hy = STAGE_X0, STAGE_Y_FLOOR
        h_ang = math.sin(t * 2.2) * 1.2
        h_squash = 1.0 + math.sin(t * 2.6) * 0.014
        if h_tw:
            p = min(1.0, (now - h_tw["start"]) / max(0.01, h_tw["dur"]))
            # 平滑插值（ease-out 突进更有力）
            pe = 1 - (1 - p) ** 2 if p < 0.6 else (1 + (1 - p) * (-2.4)) if False else p
            hx = h_tw["x0"] + (h_tw["x1"] - h_tw["x0"]) * pe
            hy = h_tw["y0"] + (h_tw["y1"] - h_tw["y0"]) * pe - math.sin(p * math.pi) * h_tw.get("arc", 40)
            h_ang = -12 * (1 if h_tw["x1"] > h_tw["x0"] else -1) * math.sin(p * math.pi)
            # 突进途中留下残影
            if random.random() < 0.8:
                self.afterimages.append({"key": b.get("_last_h_key", "hero1_battle"), "x": hx, "y": hy, "start": now})

        mx, my = getattr(self, "mouse_pos", (hx, hy))
        if pose == "idle" and abs(mx - hx) < 170 and 140 < my < 470:
            h_ang += (mx - hx) / 170 * 3.0

        # 互动点击跳一下
        if getattr(self, "boop_until", 0) > now:
            bp = 1 - (self.boop_until - now) / 0.65
            hy -= abs(math.sin(bp * math.pi)) * 28
            h_ang += math.sin(bp * math.pi * 4) * 10

        if pose in ("attack", "cast", "hurt"):
            cand = f"{skin_key}_{pose}_battle"
            h_key = cand if cand in self.manifest else f"{skin_key}_battle"
            if h_key not in self.manifest:
                h_key = "hero1_battle"
            if pose == "hurt":
                h_ang -= 10
        else:
            idle_cands = [f"{skin_key}_battle", f"{skin_key}_idle2_battle", f"{skin_key}_idle3_battle"]
            idle_frames = [k for k in idle_cands if k in self.manifest]
            h_key = idle_frames[int(t * 1.15) % len(idle_frames)] if idle_frames else (f"{skin_key}_battle" if f"{skin_key}_battle" in self.manifest else "hero1_battle")
            # 站姿脚踏实地：取消上下浮动与挤压拉伸，只做三姿态站姿轮换与极轻微重心摆动
            h_ang = math.sin(t * 1.6) * 0.55
            h_squash = 1.0
        b["_last_h_key"] = h_key

        # 残影绘制（放在主角身后）
        alive_ai = []
        for ai in self.afterimages:
            age = now - ai["start"]
            if age < 0.32:
                a = 0.38 * (1 - age / 0.32)
                ph_ai = self.sprite_tk(ai["key"], scale=1.0, angle=-10, alpha=a, max_px=320)
                c.create_image(ai["x"] + sx, ai["y"] + sy, image=ph_ai, anchor="s", tags=("dyn",))
                alive_ai.append(ai)
        self.afterimages = alive_ai

        # 主角闪白/红受击光罩
        h_alpha = 1.0
        ph_h = self.sprite_tk(h_key, scale=h_squash, angle=h_ang, alpha=h_alpha, max_px=322)
        c.create_image(hx + sx, hy + sy, image=ph_h, anchor="s", tags=("dyn",))

        # 4.5 驻场召唤兽绘制（置于主角之后的前景右侧空隙，保证清晰完整可见）
        for idx, sm in enumerate(b.get("summons", [])):
            sc = sm["school"]
            sinfo = C.SCHOOLS_V3[sc]
            key = sinfo["summon"] + "_show" if sinfo["summon"] + "_show" in self.manifest else sinfo["summon"]
            if key not in self.manifest:
                continue
            age = now - sm.get("born", now)
            appear = min(1.0, age / 0.28)
            sm_scale = (1.06 + math.sin(t * 2.4 + idx) * 0.03) * (0.45 + 0.55 * appear)
            lx = (42 if sm.get("lunge_until", 0) > now else 0) + idx * 38
            sx_pos = 598 + lx + sx
            sy_pos = (STAGE_Y_FLOOR - 2 + math.sin(t * 3.0 + idx) * 4) + sy
            c.create_oval(sx_pos - 62, sy_pos - 136, sx_pos + 62, sy_pos - 8, outline=sinfo["color"], width=2, tags=("dyn",))
            ph_s = self.sprite_tk(key, scale=sm_scale, angle=math.sin(t * 2) * 2, alpha=1.0, max_px=232)
            c.create_image(sx_pos, sy_pos, image=ph_s, anchor="s", tags=("dyn",))
            c.create_rectangle(sx_pos - 64, sy_pos + 2, sx_pos + 64, sy_pos + 23, fill="#0D1C34", outline=sinfo["color"], tags=("dyn",))
            self.text(sx_pos, sy_pos + 4, f"{sinfo['short']} · 驻场{sm['turns']}回合", size=9, color="#FFFFFF", anchor="n", tag="dyn", bold=True)

        # 4.6 出战宠物（前景左下方可爱伴生位，置于主角与翅膀之前）
        ap = self.st.get("active_pet")
        if ap and self.st.get("pets", {}).get(ap, {}).get("owned"):
            pst = min(4, self.st['pets'][ap]['stage'])
            p_lunging = b.get("pet_lunge_until", 0) > now
            cands = ([f"pet_{ap}_{pst}_atk"] if p_lunging else []) + [f"pet_{ap}_{pst}_show", f"pet_{ap}_{pst}", f"pet_{ap}_1"]
            for cand in cands:
                if cand in self.manifest:
                    px_off = 48 if p_lunging else 0
                    ph_p = self.sprite_tk(cand, scale=1.0, angle=(-8 if p_lunging else math.sin(t * 3) * 2.5), max_px=108)
                    c.create_image(296 + px_off + sx, 446 + sy, image=ph_p, anchor="s", tags=("dyn",))
                    break


        # 武器附魔环绕光效（持续附魔状态时角色身边有元素法阵流光）
        if b.get("enchant"):
            en_sc = b["enchant"]["school"]
            ecol = C.SCHOOLS_V3[en_sc]["color"]
            r_ring = 54 + math.sin(t * 5) * 5
            c.create_oval(hx - r_ring + sx, hy - 110 + sy, hx + r_ring + sx, hy - 15 + sy, outline=ecol, width=2, tags=("dyn",))
            if random.random() < 0.5:
                self.particles_v3.append({"x": hx + random.uniform(-40, 40), "y": hy - random.uniform(10, 110),
                                          "vx": random.uniform(-10, 10), "vy": -40, "grav": -20,
                                          "r": 3, "life": 0, "max": 0.7, "color": ecol})

        # 主角受击红屏晕（当主角刚被打中时的四角红光提示）
        if now < b.get("hero_flash_until", 0):
            c.create_rectangle(250, 56, 1010, 490, outline="#FF3B5E", width=8, tags=("dyn",))

        # 5. 怪物立绘（呼吸、狂暴红气场、闪白红闪切换、突进/受击后撤）
        rk_scale = RANK_SCALE.get(b["mon_rank"], 1.0)
        m_tw = b.get("mon_tween")
        mx_pos, my_pos = MON_X0, MON_Y_FLOOR
        m_ang = math.sin(t * 1.9) * 2.2
        if m_tw:
            p = min(1.0, (now - m_tw["start"]) / max(0.01, m_tw["dur"]))
            if m_tw.get("back") or p >= 1.0:
                pass
            mx_pos = m_tw["x0"] + (m_tw["x1"] - m_tw["x0"]) * math.sin(min(1.0, p) * math.pi)
            m_ang += 12 * math.sin(p * math.pi)
        if now < b.get("mon_hurt_until", 0):
            mx_pos += 26  # 被打得后仰退步
            m_ang += 9

        mon_key = b["mon_key"]
        base_mk = C.mon_asset_key(mon_key)
        if base_mk not in self.manifest:
            base_mk = "boss1_s3" if "boss1_s3" in self.manifest else "mon_d1_battle"

        p2_mk = C.MONSTER_MAP.get(mon_key, {}).get("p2_sprite") or (mon_key + "_p2_battle")
        is_p2 = (b.get("boss_enrage") or b["mon_hp"] <= b.get("mon_max_hp", b["max_hp"]) * 0.5) and p2_mk in self.manifest
        if is_p2 and not b.get("_p2_burst_done"):
            b["_p2_burst_done"] = True
            self.spawn_vfx("vfx4_gen_05" if "vfx4_gen_05" in self.manifest else "vfx_boss_ult_fx", MON_X0, 320, scale0=0.4, scale1=1.8, dur=0.9, rot0=0, rot1=60)
            self.float_dmg("二阶真身解放!", MON_X0, 210, "#FF6B8B", size=24)
        flash_kind = "wht" if now < b.get("mon_flash_until", 0) else None
        draw_key = p2_mk if is_p2 else base_mk
        mon_lunging = bool(m_tw) or now < b.get("mon_lunge_until", 0)
        if mon_lunging and not is_p2:
            atk_mk = mon_key + "_atk_battle"
            if atk_mk in self.manifest:
                draw_key = atk_mk
        if flash_kind:
            cand = (p2_mk.replace("_battle", "_wht") if is_p2 else C.mon_flash_key(mon_key, "wht"))
            if cand in self.manifest:
                draw_key = cand

        # 狂暴气场红环
        if b.get("boss_enrage"):
            r_b = 115 * rk_scale + math.sin(t * 8) * 8
            c.create_oval(MON_X0 - r_b + sx, MON_Y_FLOOR - r_b - 20 + sy, MON_X0 + r_b + sx, MON_Y_FLOOR + 20 + sy,
                          outline="#FF2A4B", width=3, tags=("dyn",))

        ph_m = self.sprite_tk(draw_key, scale=rk_scale * (1 + math.sin(t * 2.2) * 0.012), angle=m_ang, alpha=1.0, max_px=265)
        c.create_image(mx_pos + sx, my_pos + sy, image=ph_m, anchor="s", tags=("dyn",))
        # 蓄力金色警告圈
        if b.get("boss_charge_next"):
            r_c = 95 + math.sin(t * 12) * 10
            c.create_oval(MON_X0 - r_c + sx, MON_Y_FLOOR - 60 - r_c + sy, MON_X0 + r_c + sx, MON_Y_FLOOR - 60 + r_c + sy,
                          outline="#FFD25E", width=3, tags=("dyn",))
            self.text(MON_X0 + sx, 150 + sy, "【警报】蓄力大招预警", size=13, color="#FFD25E", bold=True, anchor="n", tag="dyn")


        # 6. 投射物飞行
        alive_pr = []
        for pr in self.proj_v3:
            p = (now - pr["start"]) / pr["dur"]
            if p >= 1.0:
                continue
            px = pr["x0"] + (pr["x1"] - pr["x0"]) * p
            py = pr["y0"] + (pr["y1"] - pr["y0"]) * p - math.sin(p * math.pi) * 45
            # 发光尾迹
            for k in range(1, 5):
                tp = max(0, p - k * 0.05)
                tx = pr["x0"] + (pr["x1"] - pr["x0"]) * tp
                ty = pr["y0"] + (pr["y1"] - pr["y0"]) * tp - math.sin(tp * math.pi) * 45
                rr = max(2, 14 - k * 3)
                c.create_oval(tx - rr + sx, ty - rr + sy, tx + rr + sx, ty + rr + sy, fill=pr["color"], outline="", tags=("dyn",))
            if pr.get("icon") and C.weapon_icon({"icon_kind": "itm", "icon": pr["icon"]}, "icon") in self.manifest:
                wk = C.weapon_icon({"icon_kind": "itm", "icon": pr["icon"]}, "icon")
                ph_pr = self.sprite_tk(wk, scale=0.62, angle=p * 360)
            else:
                ph_pr = None
            if ph_pr:
                c.create_image(px + sx, py + sy, image=ph_pr, anchor="center", tags=("dyn",))
            else:
                c.create_oval(px - 14 + sx, py - 14 + sy, px + 14 + sy, py + 14 + sy, fill=pr["color"], outline="#FFFFFF", width=2, tags=("dyn",))
            alive_pr.append(pr)
        self.proj_v3 = alive_pr

        # 7. 专属 VFX 技能贴图动画（缩放+旋转+淡出）
        alive_fx = []
        for fx in self.vfx_anims:
            p = (now - fx["start"]) / fx["dur"]
            if p >= 1.0:
                continue
            sc_f = fx["s0"] + (fx["s1"] - fx["s0"]) * min(1.0, p * 1.4)
            alpha_f = fx["alpha"] * (min(1.0, p / 0.08) if p < 0.08 else (1.0 if p < 0.62 else max(0.0, 1 - (p - 0.62) / 0.38)))
            angle_f = fx["r0"] + (fx["r1"] - fx["r0"]) * p
            ph_f = self.sprite_tk(fx["key"], scale=sc_f, angle=angle_f, alpha=max(0.0, alpha_f), max_px=420)
            c.create_image(fx["x"] + sx, fx["y"] + sy, image=ph_f, anchor="center", tags=("dyn",))
            alive_fx.append(fx)
        self.vfx_anims = alive_fx

        # 8. 美术伤害飘字（带描边发光）
        alive_fl = []
        for fl in self.dmg_floats:
            age = now - fl["start"]
            if age < fl["dur"]:
                t_prog = age / fl["dur"]
                yy = fl["y"] - age * 52 - math.sin(min(1, t_prog * 4) * math.pi * 0.5) * 14
                im_t = self.ui.text_pil(fl["text"], size=fl["size"], color=fl["color"], style="bold",
                                        stroke=2, stroke_color="#0A0E1A", glow=fl["color"] if fl["size"] >= 26 else None)
                ph_flt = self.ui.button_photo(im_t)
                c.create_image(fl["x"] + sx - im_t.width / 2, yy + sy - im_t.height / 2, image=ph_flt, anchor="nw", tags=("dyn",))
                alive_fl.append(fl)
        self.dmg_floats = alive_fl

        # 9. 大招 Cut-in 特写横幅（tag="cutin"，位于所有 UI 最上方）
        cut = b.get("cutin")
        if cut and now - cut["start"] < cut["dur"]:
            self.draw_cutin_banner(cut, now)
        else:
            b["cutin"] = None

    def draw_cutin_banner(self, cut, now):
        c = self.canvas
        sc = cut["school"]
        sinfo = C.SCHOOLS_V3[sc]
        age = now - cut["start"]
        dur = cut["dur"]
        p = min(1.0, age / dur)

        # 全屏压暗 + 斜切速度线背景（用缓存好的整幅 PIL 图，避免半透明矩形限制）
        bg_key = ("cutin_bg", sc)
        bg_ph = self.ui.tk_cache.get(bg_key)
        if bg_ph is None:
            im = Image.new("RGBA", (1280, 800), (4, 6, 14, 214))
            d = ImageDraw.Draw(im)
            acc = rgb(sinfo["color"])
            # 中央斜切实色亮带 + 上下全屏暗场
            d.polygon([(0, 190), (1280, 90), (1280, 610), (0, 710)], fill=(10, 14, 26, 252))
            d.polygon([(0, 205), (1280, 105), (1280, 595), (0, 695)], outline=acc + (255,), width=6)
            d.polygon([(0, 216), (1280, 116), (1280, 584), (0, 684)], outline=(255, 240, 200, 180), width=2)
            # 斜向速度线
            for k in range(38):
                xx = (k * 97) % 1280
                d.line([(xx, 110 + (k % 5) * 90), (xx + 380, 92 + (k % 5) * 90)], fill=acc + (65,), width=3)
            bg_ph = photo_from_pil(im)
            self.ui.tk_cache[bg_key] = bg_ph
        c.create_image(0, 0, image=bg_ph, anchor="nw", tags=("cutin",))

        # 主角大招特写大图从左侧滑入
        skin_key = C.hero_base_asset_key(self.st)
        if skin_key.startswith("hero_skin"):
            hero_cut_key = f"{skin_key}_cutin"
        else:
            hero_cut_key = f"hero{self.st.get('hero_form',1)}_attack_cutin"
            if hero_cut_key not in self.manifest:
                hero_cut_key = f"hero{self.st.get('hero_form',1)}_cast_cutin"
        if hero_cut_key in self.manifest:
            slide = 0 if age > 0.12 else int((0.12 - age) / 0.12 * -260)
            ph2 = self.sprite_tk(hero_cut_key, scale=1.0, angle=math.sin(age * 14) * 1.2, alpha=1.0, max_px=486)
            c.create_oval(143 + slide, 190, 533 + slide, 580, outline=sinfo["color"], width=3, tags=("cutin",))
            ph_em = self.sprite_tk(sinfo["vfx"], scale=1.0, angle=age * 18, alpha=0.24, max_px=480)
            c.create_image(975, 355, image=ph_em, anchor="center", tags=("cutin",))
            c.create_image(338 + slide, 392, image=ph2, anchor="center", tags=("cutin",))

        # 右侧招式名横幅（华文新魏大字发光）
        self.ptext(1210, 250, sinfo["name"] + (" · 神阶觉醒" if self.st["school_evo"].get(sc) else " · 奥义"), size=22,
                   color=sinfo["light"], style="serif", anchor="ne", glow=sinfo["color"], tags=("cutin",))
        self.ptext(1200, 322, cut["name"], size=48 if len(cut["name"]) <= 11 else 38, color="#FFE9A8", style="wei",
                   anchor="ne", grad=("#FFFBE0", "#FFC857") if sc != "dark" else ("#F5D6FF", "#C46BFF"),
                   stroke=3, stroke_color="#14081F", glow=sinfo["color"], tags=("cutin",))
        self.ptext(1200, 418, f"学派神力觉醒  |  当前攻击力 {self.stats['atk']} · 神威镇压全场", size=17,
                   color="#FFE8A8", style="serif", anchor="ne", tags=("cutin",))


def C_SCHOOL_PET_NAME(k):
    return {"fire": "烈焰灵狐", "light": "圣光灵兽", "dark": "暗影魔宠"}.get(k, "契约灵宠")


def bind_battle(cls):
    for name in dir(BattleMixin):
        if name.startswith("__"):
            continue
        setattr(cls, name, getattr(BattleMixin, name))
