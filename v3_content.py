# -*- coding: utf-8 -*-
"""
《Python 试炼录》V3 数据层（纯数据与纯函数，方便初学者阅读与修改）
包含：十系学派与神格进化、技能树（近战/远攻/召唤/附魔/奥义）、元素克制矩阵、
四槽装备（武器/帽子/衣服/裤子）与时装皮肤、七档 43 只怪物、15 张精美地图。
"""
import math

# ======================================================================
# 一、十系学派定义（进化方向按玩家设定）
# ======================================================================
SCHOOL_ORDER_V3 = ["metal", "wood", "water", "fire", "earth", "light", "dark", "spirit", "poison", "beast"]

# 克制关系：键为攻击方，列表为被它克制的目标属性（伤害 ×1.38；反过来被抵抗 ×0.78）
STRONG = {
    "metal": ["wood", "beast"],
    "wood": ["earth", "water"],
    "water": ["fire", "poison"],
    "fire": ["metal", "wood", "beast"],
    "earth": ["water", "fire", "poison"],
    "light": ["dark", "poison"],
    "dark": ["light", "spirit", "beast"],
    "spirit": ["poison"],
    "poison": ["beast"],
    "beast": ["spirit"],
}


def element_mult(atk_school, def_school):
    """计算攻击方属性对防守方属性的克制倍率。"""
    if not atk_school or not def_school:
        return 1.0
    if def_school in STRONG.get(atk_school, []):
        return 1.38
    if atk_school in STRONG.get(def_school, []):
        return 0.78
    return 1.0


# 每个技能字段说明：
# kind: melee 近战突斩 / ranged 远程弹攻 / summon 召唤神祇助战 / enchant 武器附魔 / ult 终极奥义
# mult: 三个基础等级倍率；evo_mult: 学派神格进化后的「神阶 Lv4」倍率
# unlock: 各等级解锁条件元数据（qi 学派修为、lv 人物等级、cat_n 主修分类累计答对、gold 金币、trial 试炼连对题数）

SCHOOLS_V3 = {
    "metal": {
        "key": "metal", "name": "金系", "short": "金", "title": "庚金剑域", "evo_name": "钻石系",
        "color": "#F5C84C", "light": "#FFF2B2", "dark": "#5C430C", "vfx": "vfx_metal_fx",
        "summon": "summon_metal", "summon_name": "钻石晶龙",
        "categories": ["字典与集合", "基础语法与运算"],
        "lore": "剑气无坚不摧，主杀伐、破甲与暴击。神格觉醒后凝练为无坚不摧的【钻石系】。",
        "evo_desc": "金之极致，万物结晶。觉醒后普攻附带晶化破甲，召唤钻石晶龙并肩作战。",
        "evo_need": {"level": 12, "qi": 240, "correct": 160, "trial": 7, "time": 40},
        "passives": [
            {"name": "锋芒毕露", "desc": "每级永久提升攻击力 +6", "max": 4, "stat": "atk", "val": 6},
            {"name": "会心剑意", "desc": "每级永久提升暴击率 +3%", "max": 4, "stat": "crit", "val": 3},
        ],
        "skills": [
            {"kind": "melee", "names": ["斩铁·一闪", "万剑归宗斩", "庚金·破军断空"], "evo_name": "神阶·钻石星尘剑",
             "mp": 18, "mult": [1.75, 2.55, 3.45], "evo_mult": 4.9, "fx": {"pierce": 0.35}},
            {"kind": "ranged", "names": ["飞剑·流光", "庚金剑雨", "千刃·风暴漩涡"], "evo_name": "神阶·钻石星陨剑雨",
             "mp": 24, "mult": [1.95, 2.8, 3.8], "evo_mult": 5.2, "fx": {"hits": 3}},
            {"kind": "summon", "names": ["召唤·晶甲卫士", "御剑·天剑降临", "神铸·晶龙啸天"], "evo_name": "神阶·晶龙本体降临",
             "mp": 34, "mult": [2.1, 3.0, 4.0], "evo_mult": 5.6, "fx": {"summon_turns": 3, "summon_ratio": 0.28}},
            {"kind": "enchant", "names": ["锐金附魔", "剑气缠绕", "庚金神锋祝福"], "evo_name": "神阶·不灭金刚刃",
             "mp": 22, "mult": [1.3, 1.75, 2.3], "evo_mult": 3.0, "fx": {"enchant_turns": 5, "enchant_ratio": 0.42, "haste": 25}},
            {"kind": "ult", "names": ["奥义·万刃归一", "绝剑·虚空断界", "灭斩·天地一线"], "evo_name": "终焉·永恒钻石星域",
             "mp": 48, "mult": [3.2, 4.4, 6.0], "evo_mult": 8.5, "fx": {"pierce": 0.5, "bleed": 3}},
        ],
    },
    "wood": {
        "key": "wood", "name": "草系", "short": "草", "title": "青木长生殿", "evo_name": "藤蔓系",
        "color": "#58E57E", "light": "#C6FFD2", "dark": "#1B5A2C", "vfx": "vfx_wood_fx",
        "summon": "summon_wood", "summon_name": "魔藤古树王",
        "categories": ["列表与元组", "字符串"],
        "lore": "生生不息，藤蔓囚敌、青木回春。神格进化后蜕变为漫天囚天的【藤蔓系】。",
        "evo_desc": "草木疯长、万藤噬天。敌人将被无穷魔藤缠绕束缚，回复能力大幅强化。",
        "evo_need": {"level": 12, "qi": 240, "correct": 160, "trial": 7, "time": 40},
        "passives": [
            {"name": "青木生机", "desc": "每级永久提升最大生命 +35", "max": 4, "stat": "hp", "val": 35},
            {"name": "自然愈合", "desc": "每级战斗内每回合回复 +12 生命", "max": 4, "stat": "regen", "val": 12},
        ],
        "skills": [
            {"kind": "melee", "names": ["藤鞭·破空击", "森罗·叶刃连舞", "古树·千枝裂地"], "evo_name": "神阶·世界树之鞭",
             "mp": 18, "mult": [1.65, 2.4, 3.3], "evo_mult": 4.7, "fx": {"heal_ratio": 0.18}},
            {"kind": "ranged", "names": ["飞叶快刀", "种籽爆弹·连射", "翠玉·花叶风暴"], "evo_name": "神阶·花叶陨星",
             "mp": 22, "mult": [1.8, 2.65, 3.6], "evo_mult": 5.0, "fx": {"hits": 3}},
            {"kind": "summon", "names": ["召唤·青藤精怪", "树界降临·藤海", "古树王·大地缠绕"], "evo_name": "神阶·魔藤王囚天",
             "mp": 34, "mult": [2.0, 2.9, 3.9], "evo_mult": 5.5, "fx": {"summon_turns": 3, "summon_ratio": 0.3, "stun": 1}},
            {"kind": "enchant", "names": ["青木附魔·回春", "木灵叶刃", "森罗万象护体"], "evo_name": "神阶·世界树圣衣",
             "mp": 20, "mult": [1.25, 1.7, 2.2], "evo_mult": 2.9, "fx": {"enchant_turns": 4, "enchant_ratio": 0.36, "shield": 0.22, "regen_buff": 35}},
            {"kind": "ult", "names": ["奥义·森林狂暴", "花开·百花缭乱", "神木·万象森罗"], "evo_name": "终焉·森罗大帝·万界同春",
             "mp": 46, "mult": [3.0, 4.2, 5.7], "evo_mult": 8.0, "fx": {"stun": 1, "heal_ratio": 0.35}},
        ],
    },
    "water": {
        "key": "water", "name": "水系", "short": "水", "title": "沧海玄冰阁", "evo_name": "海洋系",
        "color": "#4CC9FF", "light": "#C4F1FF", "dark": "#124B70", "vfx": "vfx_water_fx",
        "summon": "summon_water", "summon_name": "沧海蛟龙",
        "categories": ["字符串", "流程控制与函数"],
        "lore": "上善若水，柔能克刚，寒潮冰封万物。神格进化后化为浩瀚无边的【海洋系】。",
        "evo_desc": "万川归海、海啸覆世。拥有极强的冰冻控制与法力续航。",
        "evo_need": {"level": 12, "qi": 240, "correct": 160, "trial": 7, "time": 40},
        "passives": [
            {"name": "上善若水", "desc": "每级永久提升防御力 +5", "max": 4, "stat": "df", "val": 5},
            {"name": "灵泉涌动", "desc": "每级战斗中回蓝 +4 / 回合", "max": 4, "stat": "mana_regen", "val": 4},
        ],
        "skills": [
            {"kind": "melee", "names": ["流水·碎岩击", "惊涛·水龙斩", "沧澜·千重浪刃"], "evo_name": "神阶·海神三叉戟",
             "mp": 18, "mult": [1.7, 2.45, 3.35], "evo_mult": 4.8, "fx": {"freeze": 1}},
            {"kind": "ranged", "names": ["水龙弹", "高压水刃·破空", "寒流·冰晶咆哮"], "evo_name": "神阶·深海龙王吐息",
             "mp": 22, "mult": [1.85, 2.7, 3.65], "evo_mult": 5.1, "fx": {"freeze": 1}},
            {"kind": "summon", "names": ["召唤·潮汐灵蛟", "浪潮·海兽侵袭", "怒海·蛟龙出海"], "evo_name": "神阶·沧海蛟龙覆世",
             "mp": 34, "mult": [2.05, 2.95, 3.95], "evo_mult": 5.5, "fx": {"summon_turns": 3, "summon_ratio": 0.3, "freeze": 1}},
            {"kind": "enchant", "names": ["流水附魔·柔劲", "寒霜覆刃", "玄冰甲·冰心诀"], "evo_name": "神阶·四海之源圣衣",
             "mp": 20, "mult": [1.25, 1.7, 2.2], "evo_mult": 2.9, "fx": {"enchant_turns": 5, "enchant_ratio": 0.38, "shield": 0.28}},
            {"kind": "ult", "names": ["奥义·怒涛吞天", "冰河世纪", "沧海·归零洪流"], "evo_name": "终焉·海皇大漩涡",
             "mp": 46, "mult": [3.05, 4.25, 5.8], "evo_mult": 8.2, "fx": {"freeze": 2, "shield": 0.3}},
        ],
    },
    "fire": {
        "key": "fire", "name": "火系", "short": "火", "title": "烈阳焚天谷", "evo_name": "岩浆系",
        "color": "#FF6B3D", "light": "#FFC59E", "dark": "#6E1D08", "vfx": "vfx_fire_fx",
        "summon": "summon_fire", "summon_name": "熔核巨兽",
        "categories": ["基础语法与运算", "字符串"],
        "lore": "燎原星火，爆裂无匹，暴击与灼烧的代名词。神格进化后喷薄为灭世的【岩浆系】。",
        "evo_desc": "地心熔核觉醒，赤莲焚天。火系伤害与暴击率凌驾一切，灼烧持续吞噬敌人生命。",
        "evo_need": {"level": 12, "qi": 240, "correct": 160, "trial": 7, "time": 40},
        "passives": [
            {"name": "炽热之心", "desc": "每级永久提升暴击伤害 +12%", "max": 4, "stat": "crit_dmg", "val": 12},
            {"name": "火神血统", "desc": "每级永久提升攻击力 +5", "max": 4, "stat": "atk", "val": 5},
        ],
        "skills": [
            {"kind": "melee", "names": ["火之呼吸·炎斩", "爆炎·红莲连拳", "炼狱·炎魔碎星拳"], "evo_name": "神阶·祝融开天火拳",
             "mp": 18, "mult": [1.85, 2.65, 3.6], "evo_mult": 5.1, "fx": {"burn": 2}},
            {"kind": "ranged", "names": ["豪火·赤焰弹", "炎龙·双龙戏珠", "赤霄·朱雀火雨"], "evo_name": "神阶·金乌十日焚天",
             "mp": 23, "mult": [2.0, 2.85, 3.85], "evo_mult": 5.3, "fx": {"burn": 2, "hits": 2}},
            {"kind": "summon", "names": ["召唤·烈焰灵狐", "炎狱·魔像降临", "红莲·火神祭坛"], "evo_name": "神阶·熔核巨兽灭世",
             "mp": 35, "mult": [2.2, 3.1, 4.2], "evo_mult": 5.8, "fx": {"summon_turns": 3, "summon_ratio": 0.34, "burn": 2}},
            {"kind": "enchant", "names": ["烈焰附魔·灼烧", "爆炎刀魂", "不灭神炎淬刃"], "evo_name": "神阶·红莲业火之刃",
             "mp": 20, "mult": [1.3, 1.8, 2.35], "evo_mult": 3.0, "fx": {"enchant_turns": 5, "enchant_ratio": 0.5, "burn": 2}},
            {"kind": "ult", "names": ["奥义·红莲炼狱", "焚天·大火球奥义", "灭世·黑子爆炎"], "evo_name": "终焉·日冕大审判",
             "mp": 50, "mult": [3.5, 4.7, 6.4], "evo_mult": 9.0, "fx": {"burn": 3, "crit_up": 20}},
        ],
    },
    "earth": {
        "key": "earth", "name": "土系", "short": "土", "title": "厚土镇岳宗", "evo_name": "山岳系",
        "color": "#E5B85B", "light": "#FFE7AE", "dark": "#5C3F12", "vfx": "vfx_earth_fx",
        "summon": "summon_earth", "summon_name": "山岳巨灵神",
        "categories": ["文件异常与面向对象", "列表与元组"],
        "lore": "不动如山，厚土载物，以绝对防御碾压对手。神格进化后拔升为巍峨【山岳系】。",
        "evo_desc": "群山为骨、大地为拳。护盾与反震坚不可摧，令敌人攻击如蜉蝣撼树。",
        "evo_need": {"level": 12, "qi": 240, "correct": 160, "trial": 7, "time": 40},
        "passives": [
            {"name": "厚土之躯", "desc": "每级永久提升最大生命 +40", "max": 4, "stat": "hp", "val": 40},
            {"name": "磐石壁垒", "desc": "每级永久提升防御力 +6", "max": 4, "stat": "df", "val": 6},
        ],
        "skills": [
            {"kind": "melee", "names": ["岩拳·崩山", "地裂·碎石冲拳", "不动明王·镇岳击"], "evo_name": "神阶·山神崩岳神拳",
             "mp": 18, "mult": [1.7, 2.5, 3.35], "evo_mult": 4.8, "fx": {"shield": 0.12}},
            {"kind": "ranged", "names": ["飞石·流星", "岩刺·地突枪阵", "陨星·天外飞石"], "evo_name": "神阶·天外陨星灭城",
             "mp": 23, "mult": [1.85, 2.7, 3.7], "evo_mult": 5.2, "fx": {"stun": 1}},
            {"kind": "summon", "names": ["召唤·岩壳巨像", "黄土·石卫军团", "大地·山神法相"], "evo_name": "神阶·山岳巨灵神降临",
             "mp": 33, "mult": [1.95, 2.85, 3.85], "evo_mult": 5.4, "fx": {"summon_turns": 3, "summon_ratio": 0.28, "shield": 0.25}},
            {"kind": "enchant", "names": ["岩甲附魔", "地脉·金刚不坏", "厚土·不动金身"], "evo_name": "神阶·五岳神甲",
             "mp": 20, "mult": [1.2, 1.65, 2.15], "evo_mult": 2.8, "fx": {"enchant_turns": 4, "enchant_ratio": 0.34, "shield": 0.4, "haste": -10}},
            {"kind": "ult", "names": ["奥义·山崩地裂", "大地怒吼", "五岳压顶·镇乾坤"], "evo_name": "终焉·不周山倾覆",
             "mp": 46, "mult": [3.1, 4.3, 5.85], "evo_mult": 8.3, "fx": {"stun": 1, "shield": 0.45}},
        ],
    },
    "light": {
        "key": "light", "name": "光明系", "short": "光", "title": "圣辉裁决庭", "evo_name": "太阳神·阿波罗",
        "color": "#FFE97A", "light": "#FFFFFF", "dark": "#8C701E", "vfx": "vfx_light_fx",
        "summon": "summon_light", "summon_name": "太阳神·阿波罗",
        "categories": ["公共基础知识", "流程控制与函数"],
        "lore": "圣光审判邪恶，治愈伤痛。信仰登神后直指【太阳神·阿波罗】的无上神座。",
        "evo_desc": "登临太阳神座！金弓银箭之下万邪俱灭，每回合圣光治愈并净除负面状态。",
        "evo_need": {"level": 14, "qi": 280, "correct": 200, "trial": 8, "time": 38},
        "passives": [
            {"name": "圣辉祝福", "desc": "每级永久提升生命与金币获取", "max": 4, "stat": "gold_hp", "val": 5},
            {"name": "神圣裁决", "desc": "每级永久提升暴击率 +3%、攻击力 +3", "max": 4, "stat": "light_holy", "val": 3},
        ],
        "skills": [
            {"kind": "melee", "names": ["圣光斩", "光神速斩", "神裁·辉耀之剑"], "evo_name": "神阶·阿波罗日轮圣剑",
             "mp": 18, "mult": [1.75, 2.55, 3.45], "evo_mult": 5.0, "fx": {"heal_ratio": 0.2, "dispel": 1}},
            {"kind": "ranged", "names": ["光弹·晨曦", "圣言·光雨降临", "神罚·太阳光束"], "evo_name": "神阶·阿波罗射日神箭",
             "mp": 23, "mult": [1.95, 2.8, 3.8], "evo_mult": 5.4, "fx": {"heal_ratio": 0.18}},
            {"kind": "summon", "names": ["召唤·圣光独角兽", "天界·圣骑士降临", "神谕·太阳战车"], "evo_name": "神阶·太阳神阿波罗亲临",
             "mp": 35, "mult": [2.15, 3.05, 4.1], "evo_mult": 5.8, "fx": {"summon_turns": 3, "summon_ratio": 0.32, "heal_ratio": 0.3}},
            {"kind": "enchant", "names": ["圣光附魔·净化", "辉耀祝福", "神圣庇护之光"], "evo_name": "神阶·永恒日冕神甲",
             "mp": 22, "mult": [1.25, 1.75, 2.3], "evo_mult": 2.95, "fx": {"enchant_turns": 5, "enchant_ratio": 0.4, "shield": 0.3, "heal_ratio": 0.35}},
            {"kind": "ult", "names": ["奥义·圣辉裁决", "大光明审判", "神怒·天启圣光"], "evo_name": "终焉·全视者之烈阳",
             "mp": 48, "mult": [3.3, 4.5, 6.1], "evo_mult": 8.7, "fx": {"heal_ratio": 0.45, "dispel": 1}},
        ],
    },
    "dark": {
        "key": "dark", "name": "恶魔系", "short": "魔", "title": "深渊堕神渊", "evo_name": "堕天使·路西法",
        "color": "#C26BFF", "light": "#ECC8FF", "dark": "#37105C", "vfx": "vfx_dark_fx",
        "summon": "summon_dark", "summon_name": "堕天使·路西法",
        "categories": ["字典与集合", "文件异常与面向对象"],
        "lore": "以战养战，吞噬灵魂。深渊契约的尽头，是堕天使【路西法】的永夜王座。",
        "evo_desc": "晨星坠落、黑翼蔽日。高额吸血续航与深渊腐蚀之力，越战越狂。",
        "evo_need": {"level": 14, "qi": 280, "correct": 200, "trial": 8, "time": 38},
        "passives": [
            {"name": "噬魂者", "desc": "每级永久提升 3% 生命偷取", "max": 4, "stat": "lifesteal", "val": 0.03},
            {"name": "深渊魔血", "desc": "每级永久提升攻击力 +6", "max": 4, "stat": "atk", "val": 6},
        ],
        "skills": [
            {"kind": "melee", "names": ["暗影斩", "噬魂·黑镰收割", "堕天·魔剑碎魂"], "evo_name": "神阶·晨星堕天魔剑",
             "mp": 18, "mult": [1.8, 2.6, 3.5], "evo_mult": 5.0, "fx": {"lifesteal": 0.3}},
            {"kind": "ranged", "names": ["暗蚀弹", "深渊·影魔箭雨", "地狱·业火黑莲"], "evo_name": "神阶·晨星陨落魔弹",
             "mp": 23, "mult": [1.95, 2.8, 3.8], "evo_mult": 5.3, "fx": {"curse": 2, "lifesteal": 0.18}},
            {"kind": "summon", "names": ["召唤·暗影魔狼", "深渊之门·魔物潮", "地狱契约·恶魔降临"], "evo_name": "神阶·堕天使路西法降临",
             "mp": 35, "mult": [2.15, 3.05, 4.15], "evo_mult": 5.85, "fx": {"summon_turns": 3, "summon_ratio": 0.32, "lifesteal": 0.25}},
            {"kind": "enchant", "names": ["暗影附魔·吸血", "暗蚀武器", "魔神之血淬刃"], "evo_name": "神阶·堕落黑翼圣痕",
             "mp": 20, "mult": [1.3, 1.8, 2.4], "evo_mult": 3.1, "fx": {"enchant_turns": 5, "enchant_ratio": 0.44, "lifesteal": 0.35}},
            {"kind": "ult", "names": ["奥义·深渊吞噬", "万魔夜行", "地狱颂歌·末日"], "evo_name": "终焉·路西法·永夜神国",
             "mp": 48, "mult": [3.35, 4.55, 6.2], "evo_mult": 8.8, "fx": {"lifesteal": 0.45, "curse": 2}},
        ],
    },
    "spirit": {
        "key": "spirit", "name": "精灵系", "short": "灵", "title": "星灵妖精秘境", "evo_name": "星灵仙庭系",
        "color": "#7EF9E1", "light": "#DCFFF8", "dark": "#135E52", "vfx": "vfx_spirit_fx",
        "summon": "summon_spirit", "summon_name": "星灵女神",
        "categories": ["字符串", "公共基础知识"],
        "lore": "星辉与花草精灵的契约之力，轻盈迅捷。进化后晋入璀璨的【星灵仙庭系】。",
        "evo_desc": "星辰蝴蝶与仙灵少女共舞，攻速与闪避灵动无双，妖精领域令敌人防不胜防。",
        "evo_need": {"level": 11, "qi": 220, "correct": 150, "trial": 7, "time": 40},
        "passives": [
            {"name": "风灵迅捷", "desc": "每级永久提升攻速 +10", "max": 4, "stat": "speed", "val": 10},
            {"name": "星灵眷顾", "desc": "每级永久提升暴击率 +2%、回蓝 +2", "max": 4, "stat": "spirit_star", "val": 2},
        ],
        "skills": [
            {"kind": "melee", "names": ["精灵·风叶舞", "星辉·灵剑连刺", "仙灵·幻彩流光剑"], "evo_name": "神阶·星灵王座斩",
             "mp": 16, "mult": [1.6, 2.35, 3.2], "evo_mult": 4.6, "fx": {"hits": 2, "haste": 25}},
            {"kind": "ranged", "names": ["星光箭", "妖精·花粉尘星", "星轨·流星火雨"], "evo_name": "神阶·银河星屑洪流",
             "mp": 22, "mult": [1.85, 2.7, 3.7], "evo_mult": 5.2, "fx": {"hits": 3}},
            {"kind": "summon", "names": ["召唤·星灵小精灵", "森灵·仙灵合唱团", "星界之门·仙灵降临"], "evo_name": "神阶·星灵女神赐福",
             "mp": 32, "mult": [2.0, 2.9, 3.95], "evo_mult": 5.5, "fx": {"summon_turns": 3, "summon_ratio": 0.3, "heal_ratio": 0.2}},
            {"kind": "enchant", "names": ["精灵祝福·附魔", "星辉护盾", "仙灵之力加护"], "evo_name": "神阶·星灵神域赐福",
             "mp": 19, "mult": [1.25, 1.7, 2.25], "evo_mult": 2.85, "fx": {"enchant_turns": 5, "enchant_ratio": 0.38, "haste": 45}},
            {"kind": "ult", "names": ["奥义·妖精领域", "星光闪耀·万象更新", "秘境·精灵王之怒"], "evo_name": "终焉·星灵仙庭降世",
             "mp": 45, "mult": [3.1, 4.3, 5.9], "evo_mult": 8.3, "fx": {"haste": 50, "heal_ratio": 0.3, "stun": 1}},
        ],
    },
    "poison": {
        "key": "poison", "name": "毒系", "short": "毒", "title": "万蛊毒瘴谷", "evo_name": "万蛊毒神系",
        "color": "#B5FF3D", "light": "#E8FFB5", "dark": "#3E5C0B", "vfx": "vfx_poison_fx",
        "summon": "summon_poison", "summon_name": "碧鳞毒蛟",
        "categories": ["流程控制与函数", "文件异常与面向对象"],
        "lore": "无形瘴气、蚀骨蛊毒，杀人于无形。万蛊归宗后执掌【万蛊毒神系】。",
        "evo_desc": "七步断肠、毒瘴遮天。多层中毒叠加持续扣血，越拖越绝望。",
        "evo_need": {"level": 11, "qi": 220, "correct": 150, "trial": 7, "time": 40},
        "passives": [
            {"name": "百毒不侵", "desc": "每级永久提升防御力 +4、生命 +25", "max": 4, "stat": "poison_body", "val": 4},
            {"name": "剧毒大师", "desc": "每级提升攻击附魔伤害 +6 点", "max": 4, "stat": "enchant", "val": 6},
        ],
        "skills": [
            {"kind": "melee", "names": ["毒牙·剧毒刺", "蛇影·蚀骨连刺", "万毒·腐骨魔爪"], "evo_name": "神阶·万蛊噬魂手",
             "mp": 17, "mult": [1.65, 2.4, 3.3], "evo_mult": 4.7, "fx": {"poison": 3, "pierce": 0.25}},
            {"kind": "ranged", "names": ["毒液飞镖", "瘴气·蚀骨毒雾", "蛊毒·万箭穿心"], "evo_name": "神阶·碧鳞毒蛟吐息",
             "mp": 22, "mult": [1.8, 2.65, 3.6], "evo_mult": 5.0, "fx": {"poison": 3, "hits": 2}},
            {"kind": "summon", "names": ["召唤·小毒菇精", "毒沼·蛊虫来袭", "万蛊坛·蛇群降临"], "evo_name": "神阶·碧鳞毒蛟出海",
             "mp": 33, "mult": [2.0, 2.9, 3.95], "evo_mult": 5.5, "fx": {"summon_turns": 3, "summon_ratio": 0.28, "poison": 3}},
            {"kind": "enchant", "names": ["剧毒附魔", "蚀骨毒刃淬炼", "七步断肠毒甲"], "evo_name": "神阶·万毒神躯",
             "mp": 20, "mult": [1.2, 1.65, 2.2], "evo_mult": 2.85, "fx": {"enchant_turns": 5, "enchant_ratio": 0.48, "poison": 3}},
            {"kind": "ult", "names": ["奥义·万毒蚀天", "瘟疫·末日降临", "紫府·天绝毒阵"], "evo_name": "终焉·剧毒神国",
             "mp": 46, "mult": [2.95, 4.1, 5.6], "evo_mult": 8.0, "fx": {"poison": 5, "curse": 3}},
        ],
    },
    "beast": {
        "key": "beast", "name": "动物系", "short": "兽", "title": "幻兽果实道场", "evo_name": "幻兽种·觉醒",
        "color": "#FFAD5A", "light": "#FFE2B8", "dark": "#6E3810", "vfx": "vfx_beast_fx",
        "summon": "summon_beast", "summon_name": "上古霸王龙",
        "categories": ["公共基础知识", "基础语法与运算"],
        "lore": "参考恶魔果实动物系的变身奥义：人兽形态、全兽形态、幻兽觉醒，肉身即是终极武器！",
        "evo_desc": "幻兽种觉醒！化身远古顶级掠食者，攻速、生命、力量全面暴涨，恢复力惊人。",
        "evo_need": {"level": 11, "qi": 220, "correct": 150, "trial": 7, "time": 40},
        "passives": [
            {"name": "野兽体魄", "desc": "每级永久提升最大生命 +35、攻击 +4", "max": 4, "stat": "beast_body", "val": 1},
            {"name": "战斗本能", "desc": "每级永久提升攻速 +8、暴击 +2%", "max": 4, "stat": "beast_instinct", "val": 1},
        ],
        "skills": [
            {"kind": "melee", "names": ["兽化·利爪猛击", "犬齿·裂地扑咬", "觉醒·猛兽乱牙"], "evo_name": "神阶·霸王龙灭世颚击",
             "mp": 16, "mult": [1.7, 2.5, 3.4], "evo_mult": 4.85, "fx": {"lifesteal": 0.15}},
            {"kind": "ranged", "names": ["兽王·咆哮冲击波", "飞鹰·翎羽千刃", "声呐·震天兽吼"], "evo_name": "神阶·狮吼功·百兽震天",
             "mp": 22, "mult": [1.85, 2.7, 3.7], "evo_mult": 5.15, "fx": {"stun": 1, "hits": 2}},
            {"kind": "summon", "names": ["召唤·兽群伙伴", "狼群战术", "荒野·万兽奔腾"], "evo_name": "神阶·上古霸王龙现世",
             "mp": 33, "mult": [2.05, 2.95, 4.0], "evo_mult": 5.6, "fx": {"summon_turns": 4, "summon_ratio": 0.32}},
            {"kind": "enchant", "names": ["兽血沸腾·强化", "肉食系·野性本能", "古代种·恐龙皮肤"], "evo_name": "神阶·幻兽完美觉醒形态",
             "mp": 20, "mult": [1.25, 1.75, 2.3], "evo_mult": 3.0, "fx": {"enchant_turns": 4, "enchant_ratio": 0.45, "haste": 40, "shield": 0.18}},
            {"kind": "ult", "names": ["奥义·兽王降临", "百兽齐啸·荒野灭绝", "极限兽化·狂怒"], "evo_name": "终焉·幻兽种远古兽神",
             "mp": 46, "mult": [3.2, 4.4, 6.0], "evo_mult": 8.5, "fx": {"lifesteal": 0.25, "heal_ratio": 0.3, "bleed": 3}},
        ],
    },
}

# 技能解锁条件表（Lv1~Lv3 基础三阶，Lv4 神阶需学派完成神格进化）
SKILL_UNLOCKS = [
    {"qi": 25, "lv": 2, "cat_n": 6, "gold": 120, "trial": 0, "trial_time": 30},
    {"qi": 80, "lv": 5, "cat_n": 25, "gold": 360, "trial": 4, "trial_time": 32},
    {"qi": 180, "lv": 10, "cat_n": 65, "gold": 900, "trial": 6, "trial_time": 34},
    {"qi": 320, "lv": 15, "cat_n": 120, "gold": 1800, "trial": 8, "trial_time": 35},
]


def skill_name(school_key, skill_idx, lv, evo=False):
    """根据技能等级（1~4）与是否已学派进化返回招式名。"""
    sk = SCHOOLS_V3[school_key]["skills"][skill_idx]
    if lv >= 4 or (evo and lv >= 4):
        return sk["evo_name"]
    lv = max(1, min(3, lv))
    return sk["names"][lv - 1]


def skill_kind_label(kind):
    return {"melee": "近战", "ranged": "远攻", "summon": "召唤", "enchant": "附魔", "ult": "奥义"}.get(kind, kind)


# ======================================================================
# 二、武器库（18 把：剑/弓/枪/手枪/魔书/大刀/匕首/魔杖/锤/镰 + 7 传说剑）
# 全部通过做题试炼锻造解锁，稀有度与获取难度层层递增
# ======================================================================
WEAPONS_V3 = [
    {"id": "iron_sword", "name": "精铁长剑", "wtype": "剑", "style": "melee", "icon_kind": "itm", "icon": "itm_sword",
     "atk": 8, "df": 0, "crit": 2, "speed": 110, "elem": None, "ench": 0, "lifesteal": 0, "regen": 0, "special": "新手铁剑，做工朴素", "unlock": None},
    {"id": "iron_bow", "name": "猎户短弓", "wtype": "弓", "style": "ranged", "icon_kind": "itm", "icon": "itm_bow",
     "atk": 18, "df": 0, "crit": 8, "speed": 135, "elem": "wood", "ench": 6, "lifesteal": 0, "regen": 0, "special": "远程射击，普攻发射箭矢，附带木灵之力", "unlock": {"lv": 2, "correct": 20, "cats": ["列表与元组"], "trial": 4, "time": 32, "gold": 200}},
    {"id": "itm_bow", "name": "苍穹陨星神弓", "wtype": "弓", "style": "ranged", "icon_kind": "itm", "icon": "itm_bow",
     "atk": 58, "df": 2, "crit": 18, "speed": 145, "elem": "light", "ench": 18, "lifesteal": 0, "regen": 0, "special": "远程圣光箭雨，高攻速高暴击，克制黑暗与毒系", "unlock": {"lv": 8, "correct": 160, "cats": ["字符串", "公共基础知识"], "trial": 7, "time": 34, "gold": 900}},
    {"id": "itm_spear", "name": "龙胆亮银长枪", "wtype": "长枪", "style": "melee", "icon_kind": "itm", "icon": "itm_spear",
     "atk": 66, "df": 8, "crit": 14, "speed": 125, "elem": "water", "ench": 14, "lifesteal": 0, "regen": 0, "special": "一寸长一寸强，疾风突刺，附带寒水附伤", "unlock": {"lv": 10, "correct": 240, "cats": ["字符串"], "trial": 7, "time": 32, "gold": 1200}},
    {"id": "itm_gun", "name": "炼金魔导手枪", "wtype": "手枪", "style": "ranged", "icon_kind": "itm", "icon": "itm_gun",
     "atk": 54, "df": 0, "crit": 16, "speed": 175, "elem": "fire", "ench": 22, "lifesteal": 0, "regen": 0, "special": "超快射速，高攻速打出多段连射！附带火药灼烧", "unlock": {"lv": 12, "correct": 340, "cats": ["基础语法与运算"], "trial": 8, "time": 32, "gold": 1600}},
    {"id": "itm_tome", "name": "贤者魔法书", "wtype": "魔法书", "style": "ranged", "icon_kind": "itm", "icon": "itm_tome",
     "atk": 76, "df": 6, "crit": 10, "speed": 118, "elem": "spirit", "ench": 26, "lifesteal": 0, "regen": 10, "special": "魔力涌动，战斗中额外回蓝 +18/回合，法术附魔极强", "unlock": {"lv": 14, "correct": 460, "cats": ["公共基础知识", "字符串"], "trial": 8, "time": 32, "gold": 2200, "tome_mp": 1}},
    {"id": "itm_wand", "name": "星轨秘能魔杖", "wtype": "魔杖", "style": "ranged", "icon_kind": "itm", "icon": "itm_wand",
     "atk": 90, "df": 4, "crit": 16, "speed": 130, "elem": "spirit", "ench": 34, "lifesteal": 0, "regen": 8, "special": "星轨秘能牵引，附魔伤害增幅 30%，精灵星光庇护", "unlock": {"lv": 18, "correct": 700, "cats": ["公共基础知识", "字典与集合"], "trial": 9, "time": 34, "gold": 3200}},
    {"id": "itm_blade", "name": "九环狂战大刀", "wtype": "大刀", "style": "melee", "icon_kind": "itm", "icon": "itm_blade",
     "atk": 118, "df": 6, "crit": 12, "speed": 84, "elem": "fire", "ench": 26, "lifesteal": 0.06, "regen": 0, "special": "重刃劈山裂海！极高面板攻击，攻速较慢但刀刀烈火", "unlock": {"lv": 16, "correct": 620, "cats": ["基础语法与运算", "列表与元组"], "trial": 8, "time": 34, "gold": 2800}},
    {"id": "itm_dagger", "name": "暗影毒牙匕首", "wtype": "匕首", "style": "melee", "icon_kind": "itm", "icon": "itm_dagger",
     "atk": 72, "df": 0, "crit": 24, "speed": 200, "elem": "poison", "ench": 24, "lifesteal": 0.05, "regen": 0, "special": "极致攻速（200）！普攻经常触发三连刺，刀刀剧毒", "unlock": {"lv": 18, "correct": 820, "cats": ["文件异常与面向对象"], "trial": 9, "time": 32, "gold": 3400}},
    {"id": "itm_hammer", "name": "雷神战锤", "wtype": "重锤", "style": "melee", "icon_kind": "itm", "icon": "itm_hammer",
     "atk": 142, "df": 14, "crit": 8, "speed": 90, "elem": "earth", "ench": 30, "lifesteal": 0, "regen": 0, "special": "雷霆万钧，重击眩晕震地，附带厚土护身护盾", "unlock": {"lv": 24, "correct": 1150, "cats": ["列表与元组", "流程控制与函数"], "trial": 10, "time": 34, "gold": 4800}},
    {"id": "itm_scythe", "name": "死神魔镰", "wtype": "魔镰", "style": "melee", "icon_kind": "itm", "icon": "itm_scythe",
     "atk": 158, "df": 4, "crit": 22, "speed": 112, "elem": "dark", "ench": 38, "lifesteal": 0.14, "regen": 0, "special": "死神收割，14% 生命偷取，深渊暗蚀附魔重创圣光之敌", "unlock": {"lv": 28, "correct": 1500, "cats": ["字典与集合", "文件异常与面向对象"], "trial": 11, "time": 36, "gold": 6500}},
    # 七把传说神兵（沿用已有原画，通过高阶试炼锻造）
    {"id": "metal", "name": "神雷裁决剑", "wtype": "传说剑", "style": "melee", "icon_kind": "wpn", "icon": "wpn_metal",
     "atk": 40, "df": 5, "crit": 14, "speed": 122, "elem": "metal", "ench": 20, "lifesteal": 0, "regen": 0, "bonus_skill": 0.22, "special": "金系技能伤害 +22%，雷剑破甲穿透", "unlock": {"lv": 15, "correct": 400, "cats": ["字典与集合"], "trial": 8, "time": 34, "gold": 2000, "qi": 120}},
    {"id": "wood", "name": "青藤生命神剑", "wtype": "传说剑", "style": "melee", "icon_kind": "wpn", "icon": "wpn_wood",
     "atk": 36, "df": 10, "crit": 8, "speed": 118, "elem": "wood", "ench": 18, "lifesteal": 0, "regen": 24, "bonus_skill": 0.22, "special": "草/藤蔓系技能伤害 +22%，每回合圣木回血 24", "unlock": {"lv": 15, "correct": 380, "cats": ["列表与元组"], "trial": 8, "time": 34, "gold": 1800, "qi": 120}},
    {"id": "water", "name": "沧海冰魄神枪", "wtype": "传说枪", "style": "melee", "icon_kind": "wpn", "icon": "wpn_water",
     "atk": 38, "df": 12, "crit": 10, "speed": 124, "elem": "water", "ench": 20, "lifesteal": 0, "regen": 0, "shield_hit": 18, "bonus_skill": 0.22, "special": "水系技能伤害 +22%，攻击附加护盾与冰晶附伤", "unlock": {"lv": 16, "correct": 440, "cats": ["字符串"], "trial": 8, "time": 34, "gold": 2000, "qi": 120}},
    {"id": "fire", "name": "烈炎赤霄魔刀", "wtype": "传说刀", "style": "melee", "icon_kind": "wpn", "icon": "wpn_fire",
     "atk": 46, "df": 3, "crit": 18, "speed": 108, "elem": "fire", "ench": 24, "lifesteal": 0, "regen": 0, "bonus_skill": 0.24, "special": "火/岩浆系技能伤害 +24%，赤霄魔焰焚烧一切", "unlock": {"lv": 17, "correct": 480, "cats": ["基础语法与运算"], "trial": 8, "time": 34, "gold": 2200, "qi": 120}},
    {"id": "earth", "name": "厚土玄黄巨剑", "wtype": "传说剑", "style": "melee", "icon_kind": "wpn", "icon": "wpn_earth",
     "atk": 50, "df": 24, "crit": 8, "speed": 100, "elem": "earth", "ench": 20, "lifesteal": 0, "regen": 0, "bonus_skill": 0.22, "special": "土/山岳系技能伤害 +22%，巨额防御稳如泰山", "unlock": {"lv": 18, "correct": 520, "cats": ["文件异常与面向对象"], "trial": 8, "time": 34, "gold": 2400, "qi": 120}},
    {"id": "light", "name": "圣光裁决神剑", "wtype": "传说剑", "style": "ranged", "icon_kind": "wpn", "icon": "wpn_light",
     "atk": 62, "df": 14, "crit": 15, "speed": 126, "elem": "light", "ench": 28, "lifesteal": 0, "regen": 28, "bonus_skill": 0.24, "special": "光明系技能伤害 +24%，挥剑斩出金色剑气，圣光治愈自身", "unlock": {"lv": 24, "correct": 950, "cats": ["公共基础知识", "流程控制与函数"], "trial": 10, "time": 34, "gold": 4800, "qi": 260}},
    {"id": "dark", "name": "深渊噬魂魔镰", "wtype": "传说镰", "style": "melee", "icon_kind": "wpn", "icon": "wpn_dark",
     "atk": 68, "df": 6, "crit": 16, "speed": 118, "elem": "dark", "ench": 32, "lifesteal": 0.18, "regen": 0, "bonus_skill": 0.25, "special": "恶魔系技能伤害 +25%，18% 生命偷取，噬魂夺魄", "unlock": {"lv": 26, "correct": 1100, "cats": ["字典与集合", "文件异常与面向对象"], "trial": 10, "time": 34, "gold": 5200, "qi": 260}},
]

WEAPON_MAP = {w["id"]: w for w in WEAPONS_V3}
for _w in WEAPONS_V3:
    _w["school"] = _w.get("elem") or "metal"
    _w["bonus"] = {"atk": _w.get("atk", 0), "crit": _w.get("crit", 0)}


def weapon_icon(w, size="icon"):
    """返回武器在 manifest 中对应的图片键名（wpn_* 原画无 _sm 变体，统一回退原图）。"""
    if w.get("icon_kind") == "wpn":
        return w["icon"]
    return f"{w['icon']}_{size}"


# ======================================================================
# 三、帽子 / 衣服 / 裤子 三槽防具（各 5 款独立皮肤模型）+ 套装羁绊
# ======================================================================
ARMOR_SETS = {
    "traveler": {"name": "旅者轻装", "bonus_text": "3件套：生命 +80、探索金币 +15%"},
    "wood": {"name": "森语游侠套", "bonus_text": "3件套：解锁【森语游侠】时装，生命 +100、回春 +18"},
    "fire": {"name": "熔核龙骑套", "bonus_text": "3件套：解锁【熔核魔铠】时装，攻击 +35、暴击 +8%"},
    "ice": {"name": "霜语冰晶套", "bonus_text": "3件套：激活极寒霜蓝气场，防御 +25、攻速 +20"},
    "divine": {"name": "神魔圣冕套", "bonus_text": "3件套：任选【深渊魔神】或【圣辉太阳神】时装，全属性大幅提升"},
}

ARMOR_ITEMS = [
    # 帽子
    {"id": "hat_1", "slot": "hat", "set": "traveler", "name": "旅者皮帽", "icon": "itm_hat_1", "df": 3, "hp": 20, "atk": 0, "speed": 4, "crit": 0, "unlock": {"lv": 2, "correct": 15, "cats": ["基础语法与运算"], "trial": 4, "time": 32, "gold": 180}},
    {"id": "hat_2", "slot": "hat", "set": "wood", "name": "森语游侠兜帽", "icon": "itm_hat_2", "df": 6, "hp": 55, "atk": 10, "speed": 10, "crit": 3, "unlock": {"lv": 6, "correct": 110, "cats": ["列表与元组"], "trial": 6, "time": 32, "gold": 700}},
    {"id": "hat_3", "slot": "hat", "set": "fire", "name": "烈焰龙鳞战盔", "icon": "itm_hat_3", "df": 12, "hp": 80, "atk": 24, "speed": 0, "crit": 6, "unlock": {"lv": 12, "correct": 320, "cats": ["基础语法与运算"], "trial": 8, "time": 32, "gold": 1800}},
    {"id": "hat_4", "slot": "hat", "set": "ice", "name": "霜语冰晶皇冠", "icon": "itm_hat_4", "df": 16, "hp": 100, "atk": 16, "speed": 14, "crit": 5, "unlock": {"lv": 18, "correct": 580, "cats": ["字符串"], "trial": 8, "time": 32, "gold": 3200}},
    {"id": "hat_5", "slot": "hat", "set": "divine", "name": "恶魔暗金角冕", "icon": "itm_hat_5", "df": 24, "hp": 160, "atk": 38, "speed": 10, "crit": 10, "unlock": {"lv": 28, "correct": 1300, "cats": ["字典与集合"], "trial": 11, "time": 34, "gold": 6500}},
    # 衣服
    {"id": "armor_1", "slot": "armor", "set": "traveler", "name": "新手旅者布衣", "icon": "itm_armor_1", "df": 6, "hp": 40, "atk": 0, "speed": 2, "crit": 0, "unlock": {"lv": 1, "correct": 8, "cats": ["基础语法与运算"], "trial": 3, "time": 32, "gold": 120}},
    {"id": "armor_2", "slot": "armor", "set": "wood", "name": "森绿游侠皮甲", "icon": "itm_armor_2", "df": 13, "hp": 95, "atk": 14, "speed": 8, "crit": 3, "unlock": {"lv": 7, "correct": 150, "cats": ["列表与元组"], "trial": 6, "time": 32, "gold": 800}},
    {"id": "armor_3", "slot": "armor", "set": "fire", "name": "赤炎龙鳞重铠", "icon": "itm_armor_3", "df": 26, "hp": 160, "atk": 32, "speed": -4, "crit": 5, "unlock": {"lv": 13, "correct": 420, "cats": ["基础语法与运算"], "trial": 8, "time": 32, "gold": 2100}},
    {"id": "armor_4", "slot": "armor", "set": "ice", "name": "霜狼银辉战甲", "icon": "itm_armor_4", "df": 36, "hp": 210, "atk": 24, "speed": 6, "crit": 4, "unlock": {"lv": 19, "correct": 680, "cats": ["流程控制与函数"], "trial": 8, "time": 32, "gold": 3600}},
    {"id": "armor_5", "slot": "armor", "set": "divine", "name": "圣辉白金神甲", "icon": "itm_armor_5", "df": 52, "hp": 320, "atk": 48, "speed": 12, "crit": 12, "unlock": {"lv": 30, "correct": 1500, "cats": ["公共基础知识"], "trial": 11, "time": 34, "gold": 7200}},
    # 裤子
    {"id": "pants_1", "slot": "pants", "set": "traveler", "name": "旅者束脚护腿", "icon": "itm_pants_1", "df": 3, "hp": 25, "atk": 0, "speed": 6, "crit": 0, "unlock": {"lv": 3, "correct": 30, "cats": ["字符串"], "trial": 4, "time": 32, "gold": 220}},
    {"id": "pants_2", "slot": "pants", "set": "wood", "name": "森语翡翠护腿", "icon": "itm_pants_2", "df": 8, "hp": 65, "atk": 8, "speed": 12, "crit": 2, "unlock": {"lv": 8, "correct": 180, "cats": ["字符串"], "trial": 6, "time": 32, "gold": 780}},
    {"id": "pants_3", "slot": "pants", "set": "fire", "name": "熔铁黑铁胫甲", "icon": "itm_pants_3", "df": 16, "hp": 110, "atk": 20, "speed": 4, "crit": 4, "unlock": {"lv": 14, "correct": 470, "cats": ["列表与元组"], "trial": 8, "time": 32, "gold": 1900}},
    {"id": "pants_4", "slot": "pants", "set": "ice", "name": "霜鳞冰蓝护腿", "icon": "itm_pants_4", "df": 22, "hp": 130, "atk": 14, "speed": 16, "crit": 4, "unlock": {"lv": 20, "correct": 740, "cats": ["文件异常与面向对象"], "trial": 8, "time": 32, "gold": 3300}},
    {"id": "pants_5", "slot": "pants", "set": "divine", "name": "圣辉白金战裙", "icon": "itm_pants_5", "df": 34, "hp": 210, "atk": 32, "speed": 16, "crit": 8, "unlock": {"lv": 30, "correct": 1450, "cats": ["流程控制与函数"], "trial": 11, "time": 34, "gold": 6800}},
]
ARMOR_MAP = {a["id"]: a for a in ARMOR_ITEMS}


def armor_icon(a, size="icon"):
    return f"{a['icon']}_{size}"


# ======================================================================
# 四、主角时装皮肤（立绘直接切换！通过试炼解锁或穿齐套装激活）
# ======================================================================
SKINS_V3 = {
    "default": {"key": "default", "name": "本体战甲（三形态）", "desc": "随等级与主线进阶的银甲勇者 → 元素魔剑士 → 圣魔神王形态。", "bonus": {}, "unlock": None},
    "wood": {"key": "wood", "name": "森语游侠时装", "desc": "翡翠斗篷、精灵长弓与自然藤甲。穿戴后生命 +90、回复 +15、草/精灵系技能伤害 +15%。", "bonus": {"hp": 90, "regen": 15, "school_bonus": ("wood", 0.15)}, "unlock": {"lv": 5, "cats": ["列表与元组", "字符串"], "trial": 6, "time": 34, "gold": 500}},
    "fire": {"key": "fire", "name": "熔核魔铠时装", "desc": "黑红龙角重铠与魔焰大刀。穿戴后攻击 +45、暴击 +8%、火系技能伤害 +18%。", "bonus": {"atk": 45, "crit": 8, "school_bonus": ("fire", 0.18)}, "unlock": {"lv": 10, "cats": ["基础语法与运算"], "trial": 8, "time": 34, "gold": 1200}},
    "dark": {"key": "dark", "name": "深渊魔神时装", "desc": "魔神黑甲、暗紫羽翼与死神巨镰。穿戴后攻击 +65、吸血 8%、恶魔系伤害 +20%。", "bonus": {"atk": 65, "lifesteal": 0.08, "school_bonus": ("dark", 0.2)}, "unlock": {"lv": 15, "cats": ["字典与集合", "文件异常与面向对象"], "trial": 9, "time": 34, "gold": 2400}},
    "light": {"key": "light", "name": "圣辉太阳神时装", "desc": "白金日冕神甲与圣光巨剑。穿戴后全属性大幅强化，光明系伤害 +22%，每回合恢复 30 生命。", "bonus": {"atk": 70, "hp": 180, "df": 35, "regen": 30, "school_bonus": ("light", 0.22)}, "unlock": {"lv": 20, "cats": ["公共基础知识", "流程控制与函数"], "trial": 10, "time": 34, "gold": 4500}},
}

# 套装穿戴满 3 件时自动激活对应时装
SET_AUTO_SKIN = {"wood": "wood", "fire": "fire", "divine": "dark"}


# ======================================================================
# 五、怪物七档等级 + 43 只原创立绘怪物（各 3 个专属招式）
# ======================================================================
RANKS = {
    "D": {"name": "普通 D 级", "short": "D", "color": "#A9B7C6", "hp_m": 0.72, "atk_m": 0.72, "rew_m": 1.0},
    "C": {"name": "普通 C 级", "short": "C", "color": "#6FE89B", "hp_m": 1.0, "atk_m": 0.9, "rew_m": 1.35},
    "B": {"name": "普通 B 级", "short": "B", "color": "#5CC8FF", "hp_m": 1.45, "atk_m": 1.12, "rew_m": 1.8},
    "A": {"name": "普通 A 级", "short": "A", "color": "#C88BFF", "hp_m": 2.0, "atk_m": 1.35, "rew_m": 2.4},
    "G": {"name": "鬼级", "short": "鬼", "color": "#FF6262", "hp_m": 2.9, "atk_m": 1.72, "rew_m": 3.6},
    "S": {"name": "半神级", "short": "半神", "color": "#FFD25E", "hp_m": 4.3, "atk_m": 2.2, "rew_m": 5.8},
    "X": {"name": "灭世级", "short": "灭世", "color": "#FF3B8D", "hp_m": 6.8, "atk_m": 2.95, "rew_m": 9.5},
}

# 每只怪物定义：asset key, 名称, 位阶, 属性系, 基础血量/攻击/防御, 经验/金币基准, 三个专属招式名
_MON_SPECS = [
    # 普通 D（6 只）
    ("mon_d1", "青藤精怪", "D", "wood", 150, 20, 8, 28, 35, ["藤蔓缠绕", "飞叶毒刺", "春藤自愈"]),
    ("mon_d2", "赤炭小蜥", "D", "fire", 140, 23, 6, 30, 38, ["火星喷射", "赤炭尾鞭", "怒火升温"]),
    ("mon_d3", "溪蓝史莱姆", "D", "water", 170, 19, 10, 26, 40, ["黏液弹", "水球冲击", "分裂再生"]),
    ("mon_d4", "岩壳甲虫", "D", "earth", 190, 22, 14, 28, 42, ["甲虫冲撞", "落石砸击", "铁壁缩壳"]),
    ("mon_d5", "暗影蝠灵", "D", "dark", 135, 25, 7, 34, 44, ["音波尖啸", "暗影獠牙", "夜幕潜袭"]),
    ("mon_d6", "小毒菇精", "D", "poison", 155, 24, 9, 36, 45, ["孢子毒粉", "菌丝鞭挞", "剧毒瘴气"]),
    # 普通 C（6 只）
    ("mon_c1", "雷羽战鹰", "C", "metal", 210, 34, 12, 52, 72, ["雷羽千刃", "电弧俯冲", "雷霆万钧"]),
    ("mon_c2", "霜牙白狼", "C", "water", 225, 36, 13, 55, 75, ["寒霜撕咬", "冰风吐息", "狼群嚎啸"]),
    ("mon_c3", "腐毒巨蛛", "C", "poison", 240, 35, 14, 58, 78, ["剧毒蛛网", "毒牙穿刺", "万虫噬骨"]),
    ("mon_c4", "灵竹武熊", "C", "wood", 280, 32, 18, 56, 80, ["裂竹拳", "扫堂旋风", "竹海狂澜"]),
    ("mon_c5", "磁石守卫", "C", "metal", 270, 33, 22, 60, 85, ["磁力飞弹", "铁砂风暴", "重力镇压"]),
    ("mon_c6", "沼泽泥鳄", "C", "water", 300, 35, 20, 62, 88, ["泥沼死亡翻滚", "浊浪冲击", "深渊巨口"]),
    # 普通 B（6 只）
    ("mon_b1", "赤炎双头犬", "B", "fire", 330, 48, 20, 92, 135, ["双头烈火弹", "炼狱撕咬", "红莲咆哮"]),
    ("mon_b2", "风刃迅猛龙", "B", "beast", 315, 54, 18, 96, 140, ["风刃连爪", "疾风突袭", "狂风猎杀"]),
    ("mon_b3", "幽森白鹿灵", "B", "spirit", 340, 46, 24, 90, 138, ["灵角星光", "幻森迷雾", "翡翠鹿鸣"]),
    ("mon_b4", "紫晶蝎王", "B", "poison", 350, 52, 28, 98, 148, ["紫晶尾刺", "蝎影连钳", "剧毒晶爆"]),
    ("mon_b5", "潮汐蛇颈蛟", "B", "water", 360, 50, 24, 102, 150, ["沧海水柱", "龙尾翻江", "怒潮漩涡"]),
    ("mon_b6", "圣言狮鹫", "B", "light", 355, 49, 26, 105, 155, ["圣光羽刃", "狮鹫俯冲", "神鹰审判"]),
    # 普通 A（6 只）
    ("mon_a1", "雷狱麒麟", "A", "metal", 460, 68, 32, 165, 240, ["麒麟雷踏", "万雷天引", "紫霄神罚"]),
    ("mon_a2", "冰晶凤凰", "A", "water", 430, 72, 28, 172, 250, ["霜羽乱舞", "极寒凤鸣", "冰河涅槃"]),
    ("mon_a3", "般若鬼妖", "A", "dark", 450, 76, 26, 180, 265, ["怨念鬼爪", "血色般若面", "百鬼夜行"]),
    ("mon_a4", "熔核巨像", "A", "fire", 520, 66, 42, 170, 255, ["熔岩重拳", "火山喷发", "赤星陨落"]),
    ("mon_a5", "腐沼毒龙蜥", "A", "poison", 480, 70, 34, 176, 260, ["蚀骨龙息", "剧毒尾扫", "腐沼吞噬"]),
    ("mon_a6", "圣辉独角兽骑士", "A", "light", 455, 68, 36, 182, 270, ["圣枪冲阵", "辉光护盾", "天启圣裁"]),
    # 鬼级（4 只）
    ("mon_g1", "百目咒鬼", "G", "dark", 620, 92, 40, 280, 410, ["百目凝视", "诅咒弹幕", "咒怨领域·百眼"]),
    ("mon_g2", "血镰夜叉", "G", "dark", 590, 102, 34, 295, 430, ["夜叉血斩", "修罗鬼步", "奥义·血月千刃"]),
    ("mon_g3", "万蛊毒母", "G", "poison", 640, 88, 42, 290, 425, ["蛊虫风暴", "蚀心毒瘴", "母蛊巢穴"]),
    ("mon_g4", "九幽骨龙", "G", "dark", 680, 96, 45, 320, 460, ["幽冥龙息", "骸骨牢笼", "九幽·黄泉死光"]),
    # 半神级（4 只）
    ("mon_s1", "雷霆泰坦神", "S", "metal", 900, 128, 55, 520, 760, ["雷神之锤", "泰坦践踏", "神罚·诸神黄昏雷"]),
    ("mon_s2", "深渊克拉肯海神", "S", "water", 980, 118, 60, 540, 790, ["触手乱舞", "深海暗流", "海皇·灭世漩涡"]),
    ("mon_s3", "翡翠祖灵神鹿", "S", "spirit", 940, 116, 58, 560, 820, ["翡翠灵矢", "祖灵祝福", "森罗·生命古树界"]),
    ("mon_s4", "炼狱堕落炽天使", "S", "fire", 960, 126, 54, 580, 850, ["暗炎圣剑", "堕落黑羽雨", "炼狱·七重天火"]),
    # 灭世级（4 只）
    ("mon_x1", "混沌吞星魔龙", "X", "dark", 1450, 175, 75, 1050, 1600, ["混沌龙息", "引力黑洞", "灭世·星核坍缩"]),
    ("mon_x2", "日蚀焚天神鸟", "X", "fire", 1380, 188, 66, 1080, 1650, ["日蚀神火", "金乌焚翼", "灭世·太阳熄灭"]),
    ("mon_x3", "终焉虚空魔神", "X", "dark", 1500, 182, 80, 1150, 1750, ["虚空裂隙", "维度抹除", "终焉·万象归零"]),
    ("mon_x4", "圣裁十二翼大天使", "X", "light", 1520, 178, 82, 1200, 1800, ["十二翼圣光剑", "天国之扉", "神谕·终末大审判"]),
]


def _build_monsters():
    out = []
    for row in _MON_SPECS:
        key, name, rank, school, hp, atk, df, exp, gold, moves = row
        out.append({
            "key": key, "name": name, "rank": rank, "school": school,
            "hp": hp, "atk": atk, "df": df, "exp": exp, "gold": gold, "moves": moves,
        })
    # 追加旧版七张精美 Boss 立绘作为半神/灭世级稀有首领（可色相变化）
    boss_extra = [
        ("boss1_s1", "翡翠树妖皇", "A", "wood", 440, 66, 32, 160, 235, ["古藤牢笼", "生命汲取", "树界降临"]),
        ("boss2_s2", "熔岩炼狱魔神", "S", "fire", 960, 124, 56, 555, 830, ["熔核重拳", "地狱火雨", "炼狱·魔神灭世炎"]),
        ("boss3_s2", "寒霜冰晶巨龙", "S", "water", 1020, 114, 62, 545, 820, ["霜寒龙爪", "极寒龙息", "龙语·绝对零度"]),
        ("boss4_s3", "雷霆狮鹫王", "A", "metal", 470, 72, 30, 170, 248, ["雷刃俯冲", "鹰王尖啸", "天雷狮吼"]),
        ("boss5_s1", "幽冥死灵骑士", "G", "dark", 640, 95, 44, 305, 445, ["冥火枪刺", "亡魂冲击", "死灵骑士·黑潮冲锋"]),
        ("boss6_s2", "圣辉堕天使", "S", "light", 920, 122, 56, 535, 810, ["圣光羽剑", "堕天裁决", "六翼·神之光轮"]),
        ("boss7_s3", "混沌终焉魔龙", "X", "dark", 1650, 195, 85, 1300, 1980, ["混沌吐息", "灭世龙爪", "终焉·宇宙大爆炸"]),
    ]
    for key, name, rank, school, hp, atk, df, exp, gold, moves in boss_extra:
        out.append({
            "key": key, "name": name, "rank": rank, "school": school,
            "hp": hp, "atk": atk, "df": df, "exp": exp, "gold": gold, "moves": moves,
        })
    return out


MONSTERS_V3 = _build_monsters()
MONSTER_MAP = {m["key"]: m for m in MONSTERS_V3}

# 为 7 只旧 Boss 色相变体立绘准备对应的闪白键
BOSS_VARIANT_SCHOOL = {}


# ======================================================================
# 六、十五张世界地图（青禾新村 → 终焉之渊）
# ======================================================================
# 顺序数组用于推图解锁与界面展示；id 保持 map 数字（1~15），兼容旧存档
MAP_ORDER = [8, 9, 1, 15, 13, 10, 11, 2, 12, 3, 4, 5, 14, 6, 7]

REGIONS_V3 = [
    {"id": 8, "map_key": "map8", "name": "青禾新村", "en_name": "NEW SPRING VILLAGE", "theme": "新手村 · 风车麦田",
     "rec_lv": 1, "schools": ["wood", "water", "earth"], "ranks": ["D", "C"],
     "pool": ["mon_d1", "mon_d3", "mon_d4", "mon_d6", "mon_c4"], "boss": "mon_d1",
     "shard_school": "wood", "desc": "微风拂过金色麦浪与风车小屋，是每一位试炼者梦开始的地方。"},
    {"id": 9, "map_key": "map9", "name": "回音翠谷", "en_name": "ECHOING VALLEY", "theme": "山谷 · 瀑布吊桥",
     "rec_lv": 3, "schools": ["wood", "water", "earth", "beast"], "ranks": ["D", "C", "B"],
     "pool": ["mon_d1", "mon_d4", "mon_c2", "mon_c4", "mon_b3"], "boss": "mon_c4",
     "shard_school": "wood", "desc": "清澈瀑布从悬崖垂落，吊桥横跨云雾，山谷间回荡着精怪的低语。"},
    {"id": 1, "map_key": "map1", "name": "翡翠幽林", "en_name": "EMERALD FOREST", "theme": "古木森林",
     "rec_lv": 6, "schools": ["wood", "poison", "beast"], "ranks": ["C", "B"],
     "pool": ["mon_d1", "mon_d6", "mon_c3", "mon_c4", "mon_b3"], "boss": "mon_b3",
     "shard_school": "wood", "desc": "千年古木遮天蔽日，阳光透过枝叶洒下斑驳光斑，隐藏着神秘的草系与毒系生物。"},
    {"id": 15, "map_key": "map15", "name": "星夜湖村", "en_name": "STARRY LAKE VILLAGE", "theme": "湖畔小村 · 银河",
     "rec_lv": 10, "schools": ["water", "spirit", "light"], "ranks": ["C", "B", "A"],
     "pool": ["mon_d3", "mon_c6", "mon_b5", "mon_b6", "mon_a2"], "boss": "mon_b5",
     "shard_school": "spirit", "desc": "圆月倒映在平静湖面，萤火虫与星光交织，水灵与星灵在此栖息。"},
    {"id": 13, "map_key": "map13", "name": "铁炉工匠城", "en_name": "IRONFORGE TOWN", "theme": "小城市 · 钟楼工坊",
     "rec_lv": 14, "schools": ["metal", "fire", "earth"], "ranks": ["B", "A", "G"],
     "pool": ["mon_c5", "mon_d4", "mon_b4", "mon_a4", "mon_g2"], "boss": "mon_a4",
     "shard_school": "metal", "desc": "齿轮与钟声轰鸣的炼铁之城，高温熔炉吸引着金属与岩石怪物盘踞。"},
    {"id": 10, "map_key": "map10", "name": "珊瑚碧海", "en_name": "CORAL ISLAND", "theme": "海岛 · 碧蓝海湾",
     "rec_lv": 18, "schools": ["water", "light", "beast"], "ranks": ["B", "A", "G"],
     "pool": ["mon_c6", "mon_b5", "mon_b6", "mon_a5", "mon_s2"], "boss": "mon_b5",
     "shard_school": "water", "desc": "白沙滩、灯塔与碧蓝珊瑚礁环绕的海岛，深海巨兽在浅湾中翻腾。"},
    {"id": 11, "map_key": "map11", "name": "毒瘴万木", "en_name": "TOXIC RAINFOREST", "theme": "雨林 · 荧光毒瘴",
     "rec_lv": 22, "schools": ["poison", "wood", "beast"], "ranks": ["B", "A", "G"],
     "pool": ["mon_d6", "mon_c3", "mon_b4", "mon_a5", "mon_g3"], "boss": "mon_g3",
     "shard_school": "poison", "desc": "湿热雨林深处荧光兰花绽放，浓密的紫色毒瘴中潜伏着万蛊毒母。"},
    {"id": 2, "map_key": "map2", "name": "熔岩赤谷", "en_name": "LAVA VALLEY", "theme": "火山熔岩",
     "rec_lv": 26, "schools": ["fire", "metal", "beast"], "ranks": ["B", "A", "G", "S"],
     "pool": ["mon_d2", "mon_b1", "mon_a4", "mon_g1", "boss2_s2"], "boss": "boss2_s2",
     "shard_school": "fire", "desc": "岩浆奔流、黑曜石遍地，空气中弥漫着硫磺与赤焰，火系凶兽肆虐。"},
    {"id": 12, "map_key": "map12", "name": "黄金流沙", "en_name": "GOLDEN DESERT", "theme": "沙漠 · 遗迹金字塔",
     "rec_lv": 30, "schools": ["earth", "fire", "poison", "metal"], "ranks": ["B", "A", "G", "S"],
     "pool": ["mon_d4", "mon_b4", "mon_a3", "mon_a4", "mon_s1"], "boss": "mon_a3",
     "shard_school": "earth", "desc": "烈日下的金色沙海掩埋着古老遗迹，蝎王与魔像在沙丘间游荡。"},
    {"id": 3, "map_key": "map3", "name": "霜语冰原", "en_name": "FROST SNOWFIELD", "theme": "极寒冰原",
     "rec_lv": 35, "schools": ["water", "metal", "light"], "ranks": ["B", "A", "G", "S"],
     "pool": ["mon_c2", "mon_b6", "mon_a2", "mon_s2", "boss3_s2"], "boss": "boss3_s2",
     "shard_school": "water", "desc": "永夜极光下的万里冰封，暴风雪中传来冰晶凤凰的清唳。"},
    {"id": 4, "map_key": "map4", "name": "雷霆荒漠", "en_name": "THUNDER WASTELAND", "theme": "雷暴荒原",
     "rec_lv": 40, "schools": ["metal", "light", "beast"], "ranks": ["A", "G", "S"],
     "pool": ["mon_c1", "mon_b2", "mon_a1", "mon_g1", "mon_s1"], "boss": "mon_s1",
     "shard_school": "metal", "desc": "紫色闪电撕裂苍穹，磁暴荒原上雷狱麒麟与雷霆泰坦巡视领地。"},
    {"id": 5, "map_key": "map5", "name": "幽冥暗渊", "en_name": "ABYSSAL DARKNESS", "theme": "深渊裂隙",
     "rec_lv": 45, "schools": ["dark", "poison"], "ranks": ["A", "G", "S"],
     "pool": ["mon_d5", "mon_a3", "mon_g1", "mon_g2", "mon_g4", "boss5_s1"], "boss": "mon_g4",
     "shard_school": "dark", "desc": "无光之地，紫黑色深渊雾气弥漫，鬼级妖魔与堕天使在此低语。"},
    {"id": 14, "map_key": "map14", "name": "星环魔导都市", "en_name": "ASTRAL MEGAPOLIS", "theme": "大城市 · 摩天魔环",
     "rec_lv": 50, "schools": ["spirit", "metal", "light", "dark"], "ranks": ["A", "G", "S", "X"],
     "pool": ["mon_c5", "mon_a6", "mon_g2", "mon_s1", "mon_x3"], "boss": "mon_s1",
     "shard_school": "spirit", "desc": "高耸入云的魔法摩天楼与浮空魔导环交相辉映，半神在此角力。"},
    {"id": 6, "map_key": "map6", "name": "圣辉天境", "en_name": "CELESTIAL REALM", "theme": "云端神域",
     "rec_lv": 56, "schools": ["light", "spirit", "metal"], "ranks": ["G", "S", "X"],
     "pool": ["mon_b6", "mon_a6", "mon_s3", "mon_x4", "boss6_s2"], "boss": "mon_x4",
     "shard_school": "light", "desc": "悬浮于云海之上的白金神殿，唯有通过神阶试炼者方可踏足。"},
    {"id": 7, "map_key": "map7", "name": "混沌终焉", "en_name": "CHAOS FINALE", "theme": "终焉虚空",
     "rec_lv": 62, "schools": ["dark", "fire", "light", "poison"], "ranks": ["G", "S", "X"],
     "pool": ["mon_x1", "mon_x2", "mon_x3", "mon_x4", "boss7_s3"], "boss": "boss7_s3",
     "shard_school": "dark", "desc": "时间与空间崩坏的终点，灭世级魔龙与终焉魔神等待着最后的挑战者。"},
]
REGION_V3_MAP = {r["id"]: r for r in REGIONS_V3}


def region_unlock_v3(st, region):
    """返回 (是否解锁, 条件说明列表[(文本, 是否达成)])。青禾新村默认开放，其余需等级达标 + 上一地区通关第3关。"""
    rid = region["id"]
    checks = []
    if rid == 8:
        return True, [("初始地区，随时出发", True)]
    checks.append((f"等级 ≥ {region['rec_lv']}（当前 {st['level']}）", st["level"] >= region["rec_lv"]))
    pos = MAP_ORDER.index(rid)
    prev_id = MAP_ORDER[pos - 1]
    prev_name = REGION_V3_MAP[prev_id]["name"]
    prev_ok = f"{prev_id}-3" in st.get("cleared", [])
    checks.append((f"通关【{prev_name}】第 3 关", prev_ok))
    return all(ok for _, ok in checks), checks


# ======================================================================
# 七、存档兼容与玩家属性汇总
# ======================================================================
AUTO_ALLOC_MODES = {
    "off": "手动加点",
    "balance": "自动·均衡全能",
    "atk": "自动·狂暴输出",
    "def": "自动·金刚壁垒",
    "speed": "自动·疾风连击",
}


def ensure_v3_state(st):
    """给旧存档补全所有 V3 新字段，保证不报错。"""
    st.setdefault("equip", {"hat": None, "armor": None, "pants": None})
    for slot in ("hat", "armor", "pants"):
        st["equip"].setdefault(slot, None)
    st.setdefault("owned_armor", [])
    st.setdefault("skins", ["default"])
    st.setdefault("active_skin", "default")
    st.setdefault("school_evo", {k: False for k in SCHOOL_ORDER_V3})
    st.setdefault("auto_alloc", "balance")
    st.setdefault("bonus_speed", 0)
    st.setdefault("bonus_ench", 0)
    st.setdefault("boss_kills_by_rank", {"D": 0, "C": 0, "B": 0, "A": 0, "G": 0, "S": 0, "X": 0})
    st.setdefault("region_best", {})
    st.setdefault("hunt_kills", 0)
    for sk in SCHOOL_ORDER_V3:
        st.setdefault("qi", {}).setdefault(sk, 0)
        st.setdefault("shards", {}).setdefault(sk, 0)
    st.setdefault("slot_c", None)
    st.setdefault("slot_d", None)
    st.setdefault("cat_correct", {})
    return st


def default_state_v3(base_st):
    st = dict(base_st)
    st["gold"] = 600
    st["potions"] = 4
    st["pills"] = 2
    st["qi"] = {k: 0 for k in SCHOOL_ORDER_V3}
    st["shards"] = {k: 0 for k in SCHOOL_ORDER_V3}
    # 新手赠送 2 个初始战技（一近战一远攻）并直接装配到 A / B 槽，进场战斗即有技能可用
    st["slot_a"] = "fire_0"
    st["slot_b"] = "water_1"
    st["slot_c"] = None
    st["slot_d"] = None
    st["skills"] = {"fire_0": 1, "water_1": 1}
    st["passives"] = {}
    # 赠送新手旅者帽与新手布衣（已穿戴，让玩家直观看到帽子/衣服模型与属性加成）
    st["equip"] = {"hat": "hat_1", "armor": "armor_1", "pants": None}
    st["owned_armor"] = ["hat_1", "armor_1"]
    st["weapons"] = ["iron_sword"]
    st["equipped_weapon"] = "iron_sword"
    st["skins"] = ["default"]
    st["active_skin"] = "default"
    st["school_evo"] = {k: False for k in SCHOOL_ORDER_V3}
    st["auto_alloc"] = "balance"
    st["bonus_speed"] = 0
    st["bonus_ench"] = 0
    st["boss_kills_by_rank"] = {r: 0 for r in RANKS}
    st["region_best"] = {}
    st["hunt_kills"] = 0
    st["cleared"] = []
    return ensure_v3_state(st)


def active_set_bonuses(st):
    """计算当前三件套套装羁绊与自动皮肤联动。"""
    eq = st.get("equip", {})
    sets = {}
    for slot in ("hat", "armor", "pants"):
        aid = eq.get(slot)
        if aid and aid in ARMOR_MAP:
            s = ARMOR_MAP[aid]["set"]
            sets[s] = sets.get(s, 0) + 1
    active_sets = {s for s, n in sets.items() if n >= 3}
    skin = st.get("active_skin", "default")
    # 若套装自动联动且用户未手动切回本体，保持当前皮肤（由装备穿戴动作负责自动换装）
    return active_sets, skin


def player_stats_v3(st):
    """汇总等级、四槽装备、套装、时装、被动、宠物与坐骑后的全属性。"""
    lv = st["level"]
    p = st.get("passives", {})
    qi = st.get("qi", {})
    lv_of = lambda s, i: p.get(f"{s}_{i}", 0)
    wpn = WEAPON_MAP.get(st.get("equipped_weapon", "iron_sword"), WEAPONS_V3[0])

    # 技能随人物等级自动成长：等级越高技能威力越强（用户要求）
    max_hp = 150 + (lv - 1) * 28 + st.get("bonus_hp", 0) * 18
    atk = 26 + (lv - 1) * 6.2 + st.get("bonus_atk", 0) * 4.5 + wpn.get("atk", 0)
    df = 10 + (lv - 1) * 3.0 + st.get("bonus_df", 0) * 4.5 + wpn.get("df", 0)
    crit = 6 + wpn.get("crit", 0)
    crit_dmg = 150
    lifesteal = wpn.get("lifesteal", 0.0)
    regen = wpn.get("regen", 0)
    speed = wpn.get("speed", 110) + st.get("bonus_speed", 0) + int((lv - 1) * 1.5)
    ench = wpn.get("ench", 0) + st.get("bonus_ench", 0)
    shield_start = 0
    gold_pct = 0
    mana_bonus = 0
    school_bonus = {}

    # 四槽防具
    for slot in ("hat", "armor", "pants"):
        a = ARMOR_MAP.get(st.get("equip", {}).get(slot))
        if a:
            df += a["df"]
            max_hp += a["hp"]
            atk += a["atk"]
            speed += a["speed"]
            crit += a["crit"]

    active_sets, skin = active_set_bonuses(st)
    if "traveler" in active_sets:
        max_hp += 80
        gold_pct += 15
    if "wood" in active_sets:
        max_hp += 100
        regen += 18
    if "fire" in active_sets:
        atk += 35
        crit += 8
    if "ice" in active_sets:
        df += 25
        speed += 20
    if "divine" in active_sets:
        atk += 40
        df += 30
        max_hp += 180
        speed += 15

    # 时装皮肤加成
    sb = SKINS_V3.get(skin, SKINS_V3["default"]).get("bonus", {})
    atk += sb.get("atk", 0)
    df += sb.get("df", 0)
    max_hp += sb.get("hp", 0)
    regen += sb.get("regen", 0)
    crit += sb.get("crit", 0)
    lifesteal += sb.get("lifesteal", 0)
    if "school_bonus" in sb:
        sk_k, pct = sb["school_bonus"]
        school_bonus[sk_k] = school_bonus.get(sk_k, 0) + pct

    # 十系被动天赋
    atk += lv_of("metal", 0) * 6
    crit += lv_of("metal", 1) * 3
    max_hp += lv_of("wood", 0) * 35
    regen += lv_of("wood", 1) * 12
    df += lv_of("water", 0) * 5
    mana_bonus += lv_of("water", 1) * 4
    crit_dmg += lv_of("fire", 0) * 12
    atk += lv_of("fire", 1) * 5
    max_hp += lv_of("earth", 0) * 40
    df += lv_of("earth", 1) * 6
    gold_pct += lv_of("light", 0) * 5
    atk += lv_of("light", 1) * 3
    crit += lv_of("light", 1) * 3
    lifesteal += lv_of("dark", 0) * 0.03
    atk += lv_of("dark", 1) * 6
    speed += lv_of("spirit", 0) * 10
    crit += lv_of("spirit", 1) * 2
    mana_bonus += lv_of("spirit", 1) * 2
    df += lv_of("poison", 0) * 4
    max_hp += lv_of("poison", 0) * 25
    ench += lv_of("poison", 1) * 6
    max_hp += lv_of("beast", 0) * 35
    atk += lv_of("beast", 0) * 4
    speed += lv_of("beast", 1) * 8
    crit += lv_of("beast", 1) * 2

    # 学派神格进化奖励：全属性百分比增幅
    evo_count = sum(1 for k in SCHOOL_ORDER_V3 if st.get("school_evo", {}).get(k))
    atk = int(atk * (1 + evo_count * 0.04))
    df = int(df * (1 + evo_count * 0.03))
    max_hp = int(max_hp * (1 + evo_count * 0.04))
    crit = min(80, crit)
    crit_dmg = min(350, crit_dmg)

    # 坐骑与宠物（兼容旧宠物和坐骑模块）
    active_pet = st.get("active_pet")
    pets = st.get("pets", {})
    if active_pet and pets.get(active_pet, {}).get("owned"):
        try:
            import rpg_data as _d
            pinfo = _d.PETS[active_pet]
            idx = pets[active_pet]["stage"] - 1
            atk += pinfo.get("passive_atk", [0, 0, 0])[idx]
            crit += pinfo.get("passive_crit", [0, 0, 0])[idx]
            df += pinfo.get("passive_def", [0, 0, 0])[idx]
            regen += pinfo.get("passive_regen", [0, 0, 0])[idx]
            crit_dmg += pinfo.get("passive_critdmg", [0, 0, 0])[idx]
        except Exception:
            pass
    mount_id = st.get("active_mount")
    if mount_id and st.get("mounts", {}).get(str(mount_id)):
        try:
            import rpg_data as _d
            m = next(m for m in _d.MOUNTS if m["id"] == int(mount_id))
            max_hp += m["hp"]
            atk += m["atk"]
            df += m["df"]
            crit += m["crit"]
            gold_pct += m["gold_pct"]
            shield_start += m["shield"]
        except Exception:
            pass

    max_mp = 100 + (lv - 1) * 8 + mana_bonus * 2
    # 技能随人物等级成长的系数（供战斗与界面展示使用）
    level_skill_mult = 1.0 + (lv - 1) * 0.035
    return {
        "max_hp": int(max_hp), "max_mp": int(max_mp), "atk": int(atk), "df": int(df),
        "crit": crit, "crit_dmg": int(crit_dmg), "lifesteal": lifesteal,
        "regen": regen, "shield_start": int(shield_start), "block": 0,
        "gold_pct": gold_pct, "mana_bonus": mana_bonus, "wpn": wpn,
        "speed": int(max(40, speed)), "enchant": int(ench), "ench_dmg": int(ench),
        "bonus_skill": wpn.get("bonus_skill", 0.0), "school_bonus": school_bonus,
        "level_skill_mult": level_skill_mult, "evo_count": evo_count,
        "active_sets": active_sets, "skin": skin,
    }


def skill_display_power(st, stats, school_key, skill_idx, lv):
    """计算某技能在当前等级与属性下的参考伤害（随人物等级自动提升）。"""
    sk = SCHOOLS_V3[school_key]["skills"][skill_idx]
    is_evo = st.get("school_evo", {}).get(school_key, False)
    mult = sk["evo_mult"] if lv >= 4 else sk["mult"][min(2, lv - 1)]
    bonus = 1.0 + stats.get("bonus_skill", 0) + stats.get("school_bonus", {}).get(school_key, 0)
    # 对应学派修为每 100 点额外加成 5% 技能威力
    qi_pct = min(0.6, st.get("qi", {}).get(school_key, 0) * 0.0005)
    raw = stats["atk"] * mult * stats["level_skill_mult"] * bonus * (1 + qi_pct)
    return int(raw), sk["mp"]


def exp_needed_v3(level):
    return int(70 * (level ** 1.32) + 35 * level)


def hero_base_asset_key(st):
    """根据当前穿戴的时装皮肤或三形态，返回主角立绘基础键前缀（如 hero1 或 hero_skin_fire）。"""
    skin = st.get("active_skin", "default")
    if skin != "default" and skin in SKINS_V3:
        return SKINS_V3[skin].get("art") or f"hero_skin_{skin}"
    form = max(1, min(9, int(st.get("hero_form", 1) or 1)))
    return f"hero{form}"


def mon_asset_key(mon_key):
    """根据怪物键返回战斗立绘键（统一用 _battle 后缀）。"""
    if mon_key.startswith(("mon_", "monv_", "boss_sch_", "wboss_")):
        return f"{mon_key}_battle"
    return mon_key  # 旧 boss 变体直接是 ready 键


def mon_flash_key(mon_key, kind="wht"):
    """返回受击闪白/红闪贴图键；不存在则回退到战斗立绘。"""
    return f"{mon_key}_{kind}" if mon_key.startswith(("mon_", "monv_")) else f"{mon_key}_wht"

# 为时装字典补齐通用 id 字段（供装备工坊统一卡片渲染）
for _sk_id, _sk_val in SKINS_V3.items():
    _sk_val["id"] = _sk_id

