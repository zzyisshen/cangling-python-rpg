"""《元素神域 · Python 试炼传说》游戏内容配置表。
纯数据模块：学派、技能树、地区、宠物、坐骑、神兵、补给、考点拓展知识库。
"""

# ---------- 七大学派（技能分派 + 刷题涨修为） ----------
SCHOOL_ORDER = ["metal", "wood", "water", "fire", "earth", "light", "dark"]

SCHOOLS = {
    "metal": {
        "name": "金", "title": "庚金剑域", "color": "#F5C542", "light": "#FFF0A8", "dark": "#7A5A10",
        "weapon": "metal", "categories": ["字典与集合"],
        "gain_text": "做【字典与集合】答对积累金系修为",
        "lore": "主杀伐与破甲，剑气无坚不摧。",
        "passives": [
            {"name": "锋锐剑意", "desc": "每级永久攻击力 +5", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "破甲金瞳", "desc": "每级暴击率 +3%，对高防怪增伤", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["金刃斩", "万刃风墙", "天罚神剑落"], "mp": 25, "mult": [1.65, 2.35, 3.3],
             "effect": "pierce", "desc": "无视敌方 40% 防御的锋锐剑斩"},
            {"names": ["飞剑诀", "千剑流光", "万剑归宗"], "mp": 35, "mult": [1.9, 2.7, 3.8],
             "effect": "multi", "desc": "剑气连斩，附带额外段数冲击"},
            {"names": ["金钟剑气", "庚金剑狱", "太白金神斩"], "mp": 50, "mult": [2.3, 3.2, 4.5],
             "effect": "pierce", "desc": "金系奥义：重击并破甲，伤害极高"},
        ],
    },
    "wood": {
        "name": "木", "title": "青木长生殿", "color": "#5CE67A", "light": "#C8FFD2", "dark": "#1E5E30",
        "weapon": "wood", "categories": ["列表与元组"],
        "gain_text": "做【列表与元组】答对积累木系修为",
        "lore": "生生不息，以藤萝困敌，以青木回春。",
        "passives": [
            {"name": "木灵体魄", "desc": "每级生命上限 +25", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "光合回复", "desc": "每级战斗中每回合回复 +8 生命", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["荆棘鞭", "盘根错节", "森罗万象困"], "mp": 25, "mult": [1.45, 2.05, 2.85],
             "effect": "bind", "desc": "藤曼缠绕，高概率削弱怪物下次反击"},
            {"names": ["青木回春", "古木逢春", "生命古树祝福"], "mp": 30, "mult": [1.1, 1.5, 2.0],
             "effect": "heal", "desc": "攻击同时恢复自身 18% 最大生命"},
            {"names": ["飞叶快刀", "百花杀阵", "青帝长生诀"], "mp": 45, "mult": [2.2, 3.0, 4.2],
             "effect": "lifesteal", "desc": "木系奥义：吸取伤害 35% 恢复生命"},
        ],
    },
    "water": {
        "name": "水", "title": "沧海玄冰阁", "color": "#4CC9FF", "light": "#C4F1FF", "dark": "#164E73",
        "weapon": "water", "categories": ["字符串"],
        "gain_text": "做【字符串】答对积累水系修为",
        "lore": "上善若水，柔能克刚，寒冰封绝万物。",
        "passives": [
            {"name": "玄冰护体", "desc": "每级防御力 +4", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "流水不腐", "desc": "每级法力回复效率提升，普攻多回 5 蓝", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["寒霜箭", "冰魄神针", "极寒零度枪"], "mp": 25, "mult": [1.55, 2.2, 3.1],
             "effect": "freeze", "desc": "寒冰之气：55% 概率冻结怪物使其无法反击"},
            {"names": ["水幕天华", "沧海屏障", "瀚海无尘盾"], "mp": 30, "mult": [1.4, 1.9, 2.6],
             "effect": "shield", "desc": "凝水成盾：获得 35 点护盾并反击伤害"},
            {"names": ["怒海狂涛", "海啸吞天", "四海归一"], "mp": 45, "mult": [2.3, 3.15, 4.3],
             "effect": "freeze", "desc": "水系奥义：滔天海啸重创并大概率冰冻"},
        ],
    },
    "fire": {
        "name": "火", "title": "烈阳焚天谷", "color": "#FF6B3D", "light": "#FFC59E", "dark": "#7A220C",
        "weapon": "fire", "categories": ["基础语法与运算"],
        "gain_text": "做【基础语法与运算】答对积累火系修为",
        "lore": "燎原星火，爆裂无匹，暴击与灼烧的代名词。",
        "passives": [
            {"name": "烈焰之心", "desc": "每级暴击伤害 +12%", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "余烬复燃", "desc": "每级攻击力 +4、生命值 +12", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["烈焰弹", "爆裂火球", "陨星火雨"], "mp": 25, "mult": [1.6, 2.3, 3.2],
             "effect": "burn", "desc": "引燃目标，附加 2 回合灼烧伤害"},
            {"names": ["赤炎爆", "地心熔火", "焚天烈焰柱"], "mp": 35, "mult": [1.85, 2.65, 3.7],
             "effect": "crit", "desc": "火系猛击：本次技能暴击率额外 +20%"},
            {"names": ["业火红莲", "九幽炎狱", "大日焚天"], "mp": 50, "mult": [2.5, 3.5, 4.8],
             "effect": "burn", "desc": "火系终极奥义：毁灭红莲并附加高额灼烧"},
        ],
    },
    "earth": {
        "name": "土", "title": "厚土镇岳宗", "color": "#E0B356", "light": "#FFE3A3", "dark": "#6B4C1C",
        "weapon": "earth", "categories": ["文件异常与面向对象", "列表与元组"],
        "gain_text": "做【文件异常与面向对象 / 列表与元组】答对积累土系修为",
        "lore": "不动如山，厚土载物，以绝对防御碾压对手。",
        "passives": [
            {"name": "磐石之躯", "desc": "每级防御 +3、生命上限 +20", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "大地反震", "desc": "每级反击反伤概率 +12%", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["落岩术", "陨石天降", "天外陨星坠"], "mp": 25, "mult": [1.5, 2.15, 2.95],
             "effect": "shield", "desc": "落岩击敌并为自己附加 30 点岩盾"},
            {"names": ["石化凝视", "花岗岩肤", "山岳金刚身"], "mp": 30, "mult": [1.35, 1.85, 2.5],
             "effect": "fortify", "desc": "2 回合内防御大幅提升并震退怪物"},
            {"names": ["地裂山崩", "五岳镇压", "厚土镇世"], "mp": 48, "mult": [2.2, 3.1, 4.3],
             "effect": "stun", "desc": "土系奥义：崩裂大地，高概率眩晕怪物一回合"},
        ],
    },
    "light": {
        "name": "光明", "title": "圣辉裁决庭", "color": "#FFF4B8", "light": "#FFFFFF", "dark": "#9C8432",
        "weapon": "light", "categories": ["公共基础知识", "流程控制与函数"],
        "gain_text": "做【公共基础知识 / 流程控制与函数】答对积累光明修为",
        "lore": "圣光审判邪恶，治愈伤痛，驱散一切阴霾。",
        "passives": [
            {"name": "圣光护佑", "desc": "每级生命上限 +30、防御 +2", "max": 3, "qi": [40, 120, 260], "gold": [200, 500, 1100]},
            {"name": "神恩眷顾", "desc": "每级暴击率 +2%、金币获取 +8%", "max": 3, "qi": [80, 200, 420], "gold": [350, 800, 1800]},
        ],
        "skills": [
            {"names": ["圣光弹", "光辉制裁", "神圣审判之光"], "mp": 25, "mult": [1.6, 2.25, 3.15],
             "effect": "pierce", "desc": "纯粹圣光穿透黑暗，对恶魔系额外增伤"},
            {"names": ["治愈术", "圣光普照", "天使之泪"], "mp": 32, "mult": [0.9, 1.3, 1.8],
             "effect": "heal_big", "desc": "回复 28% 最大生命并造成圣光伤害"},
            {"names": ["天罚之剑", "末日审判", "神国降临"], "mp": 50, "mult": [2.4, 3.3, 4.6],
             "effect": "crit", "desc": "光明终极奥义：神圣裁决，高暴击神罚"},
        ],
    },
    "dark": {
        "name": "恶魔", "title": "深渊堕神渊", "color": "#C26BFF", "light": "#ECC8FF", "dark": "#3F1566",
        "weapon": "dark", "categories": ["字典与集合", "文件异常与面向对象"],
        "gain_text": "做【字典与集合 / 面向对象】或在错题本答对积累恶魔修为",
        "lore": "以战养战，吞噬灵魂，在毁灭中汲取无上力量。",
        "passives": [
            {"name": "噬魂血脉", "desc": "每级造成伤害 3% 转化为生命", "max": 3, "qi": [50, 150, 320], "gold": [250, 600, 1300]},
            {"name": "狂乱魔瞳", "desc": "每级攻击力 +6、暴击率 +2%", "max": 3, "qi": [100, 240, 480], "gold": [400, 900, 2000]},
        ],
        "skills": [
            {"names": ["暗影箭", "幽魂夺魄", "深渊噬魂箭"], "mp": 25, "mult": [1.65, 2.3, 3.2],
             "effect": "lifesteal", "desc": "暗能侵袭，吸取伤害 30% 恢复生命"},
            {"names": ["痛苦诅咒", "虚弱深渊", "魔王低语"], "mp": 35, "mult": [1.85, 2.6, 3.6],
             "effect": "weaken", "desc": "诅咒怪物：其攻击与防御降低 2 回合"},
            {"names": ["深渊咆哮", "堕神灭世", "永恒暗夜降临"], "mp": 50, "mult": [2.55, 3.6, 5.0],
             "effect": "lifesteal", "desc": "恶魔终极奥义：巨额暗影爆发并强力吸血"},
        ],
    },
}

# 学习/进化门槛：costs[level_idx] 对应升到 Lv1 / Lv2 / Lv3
# 条件字段：qi(修为)、gold(金币)、crystal(神魂晶石)、prev_lv(同技能前置等级)、need_cat(指定分类累计答对题数)、need_clear(需通关的地区号，通关该地区第3关)
SKILL_TIER_COSTS = [
    {"qi": 50, "gold": 200, "crystal": 0, "prev_lv": 0, "need_cat": 0, "need_clear": 0},
    {"qi": 160, "gold": 600, "crystal": 3, "prev_lv": 1, "need_cat": 30, "need_clear": 0},
    {"qi": 380, "gold": 1500, "crystal": 10, "prev_lv": 2, "need_cat": 80, "need_clear": 2},
]
# 第2、第3个技能槽位额外加成倍率（让后面的高阶奥义解锁更难）
SKILL_SLOT_MULT = [1.0, 1.55, 2.3]

# ---------- 七大地区（原画地图 + 地区残卷特产） ----------
REGIONS = [
    {
        "id": 1, "key": "map1", "name": "翡翠幽林", "en": "Emerald Forest", "rec_lv": 1,
        "elem": "wood", "boss_img": "boss1", "boss": "翡翠树妖皇",
        "stage_names": ["幽林树精守卫", "腐藤古树领主", "翡翠树妖皇"],
        "shard_school": "wood", "shard_name": "青木残卷",
        "unlock": {"clear": 0, "lv": 1, "pet": 0, "skills": 0, "crystal_total": 0, "qi": 0, "weapon": 0},
        "unlock_text": "初始开放，踏上试炼之路",
        "scenery_desc": "古木参天、溪流潺潺、荧光蘑菇与飞瀑交织的秘境。",
        "boss_skill": "根须绞杀", "reward_gold": 90, "reward_exp": 70, "crystal_drop": [1, 2, 4],
    },
    {
        "id": 2, "key": "map2", "name": "熔岩赤谷", "en": "Crimson Magma Valley", "rec_lv": 4,
        "elem": "fire", "boss_img": "boss2", "boss": "熔岩炼狱魔神",
        "stage_names": ["熔火小鬼统领", "赤岩熔核魔将", "熔岩炼狱魔神"],
        "shard_school": "fire", "shard_name": "赤炎残卷",
        "unlock": {"clear": 1, "lv": 4, "pet": 0, "skills": 0, "crystal_total": 0, "qi": 0, "weapon": 0},
        "unlock_text": "通关翡翠幽林第3关，且等级 ≥ 4",
        "scenery_desc": "活火山喷涌、岩浆河纵横、铁索吊桥横跨赤红深渊。",
        "boss_skill": "熔岩喷发", "reward_gold": 150, "reward_exp": 115, "crystal_drop": [2, 3, 6],
    },
    {
        "id": 3, "key": "map3", "name": "霜语冰原", "en": "Frostwhisper Glacier", "rec_lv": 9,
        "elem": "water", "boss_img": "boss3", "boss": "寒霜冰晶巨龙",
        "stage_names": ["冰晶狼王", "凛冬霜甲巨像", "寒霜冰晶巨龙"],
        "shard_school": "water", "shard_name": "沧海残卷",
        "unlock": {"clear": 2, "lv": 9, "pet": 1, "skills": 0, "crystal_total": 0, "qi": 0, "weapon": 0},
        "unlock_text": "通关熔岩赤谷第3关、等级 ≥ 9，且拥有至少 1 只宠物",
        "scenery_desc": "极光垂落的冰雪荒原，蓝水晶簇与冰晶宫殿辉映极光。",
        "boss_skill": "极寒吐息", "reward_gold": 230, "reward_exp": 175, "crystal_drop": [3, 5, 9],
    },
    {
        "id": 4, "key": "map4", "name": "雷霆荒漠", "en": "Thunderstorm Wastes", "rec_lv": 15,
        "elem": "metal", "boss_img": "boss4", "boss": "雷霆狮鹫王",
        "stage_names": ["荒雷石灵", "紫电鹫鹰统领", "雷霆狮鹫王"],
        "shard_school": "metal", "shard_name": "庚金残卷",
        "unlock": {"clear": 3, "lv": 15, "pet": 0, "skills": 3, "crystal_total": 0, "qi": 0, "weapon": 0},
        "unlock_text": "通关霜语冰原第3关、等级 ≥ 15，且学会 ≥ 3 个主动技能",
        "scenery_desc": "雷暴云层压顶，金色闪电劈落在古老符文巨石阵之上。",
        "boss_skill": "雷霆万钧", "reward_gold": 340, "reward_exp": 250, "crystal_drop": [4, 7, 12],
    },
    {
        "id": 5, "key": "map5", "name": "幽冥暗渊", "en": "Nether Abyss", "rec_lv": 22,
        "elem": "dark", "boss_img": "boss5", "boss": "幽冥死灵骑士",
        "stage_names": ["冥河怨灵", "黑铠死亡骑士", "幽冥死灵骑士"],
        "shard_school": "dark", "shard_name": "深渊残卷",
        "unlock": {"clear": 4, "lv": 22, "pet": 0, "skills": 0, "crystal_total": 40, "qi": 0, "weapon": 0},
        "unlock_text": "通关雷霆荒漠第3关、等级 ≥ 22，且累计获得过 40 神魂晶石",
        "scenery_desc": "紫黑冥河奔涌，枯骨森林尽头矗立着幽魂缭绕的黑暗城堡。",
        "boss_skill": "灵魂汲取", "reward_gold": 480, "reward_exp": 350, "crystal_drop": [6, 10, 18],
    },
    {
        "id": 6, "key": "map6", "name": "圣辉天境", "en": "Celestial Sanctum", "rec_lv": 30,
        "elem": "light", "boss_img": "boss6", "boss": "圣辉堕天使",
        "stage_names": ["圣堂巡天使", "双翼炽天使长", "圣辉堕天使"],
        "shard_school": "light", "shard_name": "圣光残卷",
        "unlock": {"clear": 5, "lv": 30, "pet": 0, "skills": 0, "crystal_total": 0, "qi": 350, "weapon": 0},
        "unlock_text": "通关幽冥暗渊第3关、等级 ≥ 30，且任意一系修为 ≥ 350",
        "scenery_desc": "云海之上的黄金圣殿浮岛，圣光瀑布与天使翼像环绕。",
        "boss_skill": "圣枪天罚", "reward_gold": 680, "reward_exp": 480, "crystal_drop": [8, 14, 24],
    },
    {
        "id": 7, "key": "map7", "name": "混沌终焉", "en": "Chaos Terminus", "rec_lv": 40,
        "elem": "dark", "boss_img": "boss7", "boss": "混沌终焉魔龙",
        "stage_names": ["虚空噬界兽", "混沌双生魔君", "混沌终焉魔龙"],
        "shard_school": "earth", "shard_name": "玄黄残卷",
        "unlock": {"clear": 6, "lv": 40, "pet": 0, "skills": 0, "crystal_total": 0, "qi": 0, "weapon": 1},
        "unlock_text": "通关圣辉天境第3关、等级 ≥ 40，且已装备任意一把传说神兵",
        "scenery_desc": "宇宙黑洞星云漩涡之下，黑曜石祭坛悬浮于虚空裂隙中。",
        "boss_skill": "混沌湮灭", "reward_gold": 950, "reward_exp": 680, "crystal_drop": [12, 20, 35],
    },
]

# ---------- 宠物（3 系 × 3 阶进化，获取需试炼与刷题积累） ----------
PETS = {
    "fire": {
        "name": "赤焰灵狐", "school": "fire",
        "stage_names": ["火焰小狐崽", "三尾赤焰灵狐", "九尾天火狐神"],
        "assist_name": "赤焰吐息", "assist_cd": 3,
        "assist_desc": "喷吐神火造成 230% 攻击伤害并灼烧 2 回合",
        "passive_desc": ["出战加攻击 +8、暴击 +4%", "出战加攻击 +18、暴击 +8%", "出战加攻击 +36、暴击 +14%"],
        "passive_atk": [8, 18, 36], "passive_crit": [4, 8, 14],
        "need": {"clear_r": 2, "clear_s": 2, "qi": ("fire", 90), "cat": ("基础语法与运算", 25), "gold": 350, "crystal": 0},
        "trial": {"cats": ["基础语法与运算"], "count": 3, "time": 35},
        "evo_cost": [
            None,
            {"lv": 8, "bond": 30, "crystal": 8, "gold": 800, "clear": "2-3"},
            {"lv": 20, "bond": 90, "crystal": 25, "gold": 2400, "clear": "4-3"},
        ],
        "evo_clear_text": {1: "通关熔岩赤谷第3关", 2: "通关雷霆荒漠第3关"},
    },
    "light": {
        "name": "圣辉灵兽", "school": "light",
        "stage_names": ["星光小精灵", "圣光独角兽", "六翼圣辉天马"],
        "assist_name": "圣光祝福", "assist_cd": 4,
        "assist_desc": "恢复自身 28% 最大生命、净化负面状态并获得 40 点圣盾",
        "passive_desc": ["每回合回复 6 生命、防御 +4", "每回合回复 14 生命、防御 +10", "每回合回复 28 生命、防御 +20"],
        "passive_regen": [6, 14, 28], "passive_def": [4, 10, 20],
        "need": {"clear_r": 0, "clear_s": 0, "qi": ("light", 120), "cat": ("公共基础知识", 35), "gold": 600, "crystal": 4},
        "trial": {"cats": ["公共基础知识", "流程控制与函数"], "count": 4, "time": 40},
        "evo_cost": [
            None,
            {"lv": 10, "bond": 40, "crystal": 10, "gold": 1000, "clear": "3-3"},
            {"lv": 24, "bond": 110, "crystal": 30, "gold": 3000, "clear": "6-1"},
        ],
        "evo_clear_text": {1: "通关霜语冰原第3关", 2: "通关圣辉天境第1关"},
    },
    "dark": {
        "name": "深渊魔灵", "school": "dark",
        "stage_names": ["暗影小魔猫", "深渊影狼", "灭世暗魔龙"],
        "assist_name": "暗影噬魂", "assist_cd": 4,
        "assist_desc": "噬魂利爪造成 290% 攻击伤害，并将 60% 伤害转化为自身生命",
        "passive_desc": ["出战暴击伤害 +20%、击杀金币 +10%", "暴击伤害 +35%、击杀金币 +20%", "暴击伤害 +60%、击杀金币 +35%"],
        "passive_critdmg": [20, 35, 60],
        "need": {"clear_r": 5, "clear_s": 1, "qi": ("dark", 150), "wrong": 20, "gold": 800, "crystal": 6},
        "trial": {"cats": ["字典与集合", "文件异常与面向对象"], "count": 4, "time": 40},
        "evo_cost": [
            None,
            {"lv": 10, "bond": 40, "crystal": 12, "gold": 1200, "clear": "5-3"},
            {"lv": 26, "bond": 120, "crystal": 32, "gold": 3600, "clear": "7-2"},
        ],
        "evo_clear_text": {1: "通关幽冥暗渊第3关", 2: "通关混沌终焉第2关"},
    },
}

# ---------- 坐骑（获取困难，高额属性 + 特殊被动） ----------
MOUNTS = [
    {
        "id": 1, "key": "mount1", "name": "烈焰战马", "sub": "赤谷火焰神驹",
        "bonus_text": "生命 +80、攻击 +12；每场战斗开场获得 35 点烈焰护盾",
        "hp": 80, "atk": 12, "df": 0, "shield": 35, "block": 0, "crit": 0, "gold_pct": 0,
        "unlock": {"clear": "2-3", "clear_text": "击败熔岩赤谷之王（第3关）", "lv": 8, "max_combo": 8, "gold": 1000, "crystal": 6},
        "trial": {"cats": ["基础语法与运算", "流程控制与函数"], "count": 4, "time": 35},
    },
    {
        "id": 2, "key": "mount2", "name": "霜狼王", "sub": "冰原极地狼神",
        "bonus_text": "生命 +140、防御 +14；受击有 30% 概率触发冰甲格挡，减免 45% 伤害",
        "hp": 140, "atk": 8, "df": 14, "shield": 0, "block": 30, "crit": 0, "gold_pct": 0,
        "unlock": {"clear": "3-3", "clear_text": "击败霜语冰原之王（第3关）", "lv": 15, "max_combo": 12, "gold": 1800, "crystal": 12},
        "trial": {"cats": ["字符串", "列表与元组"], "count": 4, "time": 35},
    },
    {
        "id": 3, "key": "mount3", "name": "圣光翡翠飞龙", "sub": "天境远古龙皇",
        "bonus_text": "生命 +260、攻击 +30、防御 +22、暴击 +10%；战斗开场对 Boss 降下圣光龙炎",
        "hp": 260, "atk": 30, "df": 22, "shield": 50, "block": 0, "crit": 10, "gold_pct": 20,
        "unlock": {"clear": "6-2", "clear_text": "击败圣辉天境第2关领主", "lv": 28, "max_combo": 15, "gold": 3200, "crystal": 22},
        "trial": {"cats": ["公共基础知识", "字典与集合"], "count": 5, "time": 35},
    },
]

# ---------- 神兵系统（7 把传说武器，残卷 + 修为 + 试炼高门槛） ----------
WEAPONS = [
    {"id": "iron_sword", "name": "精铁长剑", "school": None, "tier": "普通", "icon": None,
     "price": 120, "need_clear": None, "atk": 8, "df": 0, "crit": 0, "special": "基础铁剑，前期过渡", "shop_only": True},
    {"id": "steel_sword", "name": "百炼精钢剑", "school": None, "tier": "精良", "icon": None,
     "price": 360, "need_clear": "1-3", "atk": 20, "df": 4, "crit": 3, "special": "通关翡翠幽林后可在营地购买", "shop_only": True},
    {"id": "metal", "name": "神雷裁决剑", "school": "metal", "tier": "传说·金", "icon": "wpn_metal",
     "atk": 34, "df": 4, "crit": 10, "gold": 800, "qi": 150, "shards": 6, "crystal": 8, "trial_n": 3,
     "special": "金系技能伤害 +18%，攻击穿透力极强", "bonus_skill": 0.18},
    {"id": "wood", "name": "青藤生命神剑", "school": "wood", "tier": "传说·木", "icon": "wpn_wood",
     "atk": 26, "df": 6, "crit": 6, "gold": 700, "qi": 120, "shards": 5, "crystal": 6, "trial_n": 3,
     "special": "木系技能伤害 +18%，每回合回复 12 点生命", "bonus_skill": 0.18, "regen": 12},
    {"id": "water", "name": "沧海冰魄神枪", "school": "water", "tier": "传说·水", "icon": "wpn_water",
     "atk": 32, "df": 8, "crit": 8, "gold": 800, "qi": 140, "shards": 5, "crystal": 7, "trial_n": 3,
     "special": "水系技能伤害 +18%，每次攻击额外获得 12 点护盾", "bonus_skill": 0.18, "shield_hit": 12},
    {"id": "fire", "name": "烈炎赤霄魔刀", "school": "fire", "tier": "传说·火", "icon": "wpn_fire",
     "atk": 38, "df": 2, "crit": 14, "gold": 850, "qi": 150, "shards": 6, "crystal": 8, "trial_n": 3,
     "special": "火系技能伤害 +18%，暴击率 +14%", "bonus_skill": 0.18},
    {"id": "dark", "name": "深渊噬魂魔镰", "school": "dark", "tier": "传说·恶魔", "icon": "wpn_dark",
     "atk": 52, "df": 4, "crit": 12, "gold": 1800, "qi": 320, "shards": 6, "crystal": 16, "trial_n": 4,
     "special": "恶魔系技能伤害 +20%，伤害的 16% 转化为自身生命", "bonus_skill": 0.2, "lifesteal": 0.16},
    {"id": "light", "name": "圣光裁决神剑", "school": "light", "tier": "传说·光明", "icon": "wpn_light",
     "atk": 50, "df": 14, "crit": 12, "gold": 1800, "qi": 320, "shards": 6, "crystal": 16, "trial_n": 4,
     "special": "光明系技能伤害 +20%，每回合圣光恢复 20 点生命", "bonus_skill": 0.2, "regen": 20},
    {"id": "earth", "name": "厚土玄黄巨剑", "school": "earth", "tier": "传说·土", "icon": "wpn_earth",
     "atk": 46, "df": 22, "crit": 6, "gold": 2000, "qi": 360, "shards": 5, "crystal": 18, "trial_n": 4,
     "special": "土系技能伤害 +20%，坚不可摧的高额双防", "bonus_skill": 0.2},
]

# 武器残卷对应的地区编号（用于去哪个地区刷碎片的指引）
SHARD_SOURCE_REGION = {"wood": 1, "fire": 2, "water": 3, "metal": 4, "dark": 5, "light": 6, "earth": 7}

# ---------- 主角形态进化 ----------
HERO_FORMS = [
    {"id": 1, "name": "银甲见习勇者", "key": "hero1", "need_text": "初始形态",
     "bonus_atk": 0, "bonus_df": 0},
    {"id": 2, "name": "元素魔剑士", "key": "hero2", "need_text": "等级 ≥ 8，通关第 2 地区，且学会至少 3 个主动技能",
     "bonus_atk": 15, "bonus_df": 8},
    {"id": 3, "name": "圣魔双翼神王", "key": "hero3", "need_text": "等级 ≥ 22，通关第 5 地区，且至少一个主动技能进化至 Lv3 神阶",
     "bonus_atk": 38, "bonus_df": 20},
]

# ---------- 二级高频考点拓展知识库（用于刷题解析时的易混点与配套例子） ----------
KNOWLEDGE_TIPS = [
    (["切片", "步长", "索引"], "切片左闭右开 [start:stop:step]，负数索引从 -1 开始倒数；步长为负表示逆序取。",
     "易混：s[::-1] 是反转副本，不改原字符串/列表；s.sort() 原地排序返回 None，sorted(s) 返回新列表。",
     "s = [0, 1, 2, 3, 4]\nprint(s[1:4:2])   # [1, 3]\nprint(s[-1::-1])  # [4, 3, 2, 1, 0]"),
    (["字典", "get(", "键"], "字典键必须可哈希（字符串/数字/元组可作键，列表不能作键）；d.get(k, 默认) 键不存在时不报错。",
     "易混：d[k] 不存在会抛 KeyError；d.keys()/values()/items() 在 Python 3 中返回动态视图而非列表。",
     "d = {'a': 1}\nprint(d.get('b', 0))   # 0\nd['a'] += 2\nprint(d)              # {'a': 3}"),
    (["深浅拷贝", "深拷贝", "浅拷贝", "copy"], "赋值只是绑定同一引用；copy.copy 浅拷贝只复制外层；copy.deepcopy 连嵌套对象一起复制。",
     "易混：修改浅拷贝副本中的内层列表，原列表的内层也会变！",
     "import copy\na = [[1, 2], [3]]\nb = copy.copy(a)\nb[0].append(9)\nprint(a)  # [[1, 2, 9], [3]]，内层共享！"),
    (["可变", "默认参数", "参数"], "函数参数默认按值传递引用：不可变对象传值互不影响，可变对象（列表/字典）在函数内原地修改会影响实参。",
     "易混：默认参数 def f(x, lst=[]) 中的 lst 只在函数定义时创建一次，多次调用共享！应写 lst=None。",
     "def f(a, lst=None):\n    if lst is None:\n        lst = []\n    lst.append(a)\n    return lst"),
    (["is", "==", "身份"], "== 比较值是否相等，is 比较是否为同一个内存对象。",
     "易混：小整数（-5~256）有缓存常量池，is 有时碰巧为 True，但比较值永远用 ==。",
     "a = [1, 2]\nb = [1, 2]\nprint(a == b, a is b)  # True False"),
    (["闭包", "nonlocal"], "闭包是内层函数引用了外层函数的局部变量并整体返回；修改外层不可变变量要声明 nonlocal。",
     "易混：global 声明的是模块全局变量，nonlocal 声明的是外层函数（非全局）变量。",
     "def make(n):\n    def add(x):\n        nonlocal n\n        n += x\n        return n\n    return add"),
    (["lambda", "匿名"], "lambda 参数: 表达式 只能写一行表达式，返回值就是表达式结果，不能包含 return 或语句块。",
     "易混：sorted 的 key 参数接收函数，如 key=lambda s: len(s)，不要写成 key=len(s)。",
     "words = ['apple', 'hi', 'cat']\nprint(sorted(words, key=lambda w: len(w)))\n# ['hi', 'cat', 'apple']"),
    (["推导式", "列表推导"], "列表推导 [表达式 for x in 序列 if 条件] 先执行循环再筛选；字典/集合也有对应推导。",
     "易混：生成器表达式 (x*x for x in range(3)) 用小括号，惰性逐个产生值，不能直接 print 出列表。",
     "print([x*x for x in range(6) if x % 2 == 0])\n# [0, 4, 16]"),
    (["try", "except", "finally", "异常"], "异常匹配按 except 从上往下，子类异常要放在父类 Exception 前面；finally 无论是否异常都会执行（包括 return 前）。",
     "易混：else 子句只在 try 块【没有发生异常】时执行。",
     "try:\n    x = 1 / 1\nexcept ZeroDivisionError:\n    print('除零')\nelse:\n    print('正常执行')  # 正常执行\nfinally:\n    print('必执行')"),
    (["文件", "open(", "with"], "open 模式：r 只读(默认，不存在报错)、w 覆盖写(清空原内容)、a 追加写、x 排他创建、b 二进制。with 语句退出自动 close。",
     "易混：'r+' 不会清空文件；Windows 读中文文本建议加 encoding='utf-8' 避免 UnicodeDecodeError。",
     "with open('test.txt', 'w', encoding='utf-8') as f:\n    f.write('hello')  # 退出缩进自动关闭"),
    (["继承", "super", "面向对象", "类"], "类中双下划线 __x 触发名称改写 _类名__x 实现伪私有；子类重写父类方法后用 super().__init__() 调用父类构造。",
     "易混：类属性被所有实例共享；通过 self.x = ... 赋值会创建实例属性遮蔽同名类属性。",
     "class A:\n    def hi(self):\n        return 'A'\nclass B(A):\n    def hi(self):\n        return super().hi() + 'B'\nprint(B().hi())  # AB"),
    (["字符串格式化", "format", "f-string"], "f-string（Python3.6+）用 {表达式:格式}，如 {pi:.2f} 保留两位小数；.format 用 {} 或 {0} 占位。",
     "易混：format 的千分位写 {:,}，百分比写 {:.1%}，中心对齐写 {:^10}。",
     "name, score = '小明', 95.678\nprint(f'{name}: {score:.1f}')  # 小明: 95.7\nprint('{0}-{0}'.format(7))  # 7-7"),
    (["元组", "解包", "序列解包"], "单元素元组必须写逗号 (1,) 或 tuple([1])，括号 (1) 只是普通整数。",
     "易混：a, b = b, a 利用元组打包解包一步交换变量，右边先整体打包成元组。",
     "t = (1,)\nprint(type(t))  # <class 'tuple'>\na, *rest, z = [1, 2, 3, 4]\nprint(a, rest, z)  # 1 [2, 3] 4"),
    (["集合", "并集", "交集", "差集"], "集合元素无序且唯一，常用于去重；& 交集、| 并集、- 差集、^ 对称差集。空集合用 set() 不能写 {}。",
     "易混：{} 创建的是空字典不是空集合；set 去重后不保证原顺序。",
     "a = {1, 2, 3}\nb = {3, 4}\nprint(a & b, a | b)  # {3} {1, 2, 3, 4}"),
    (["公共基础", "二叉树", "遍历", "栈", "队列", "复杂度"], "栈 LIFO 后进先出，队列 FIFO 先进先出；二叉树前序(根左右)、中序(左根右)、后序(左右根)。",
     "易混：完全二叉树第 i 个结点的左孩子下标常为 2i、右孩子 2i+1（从 1 开始编号时）；二分查找要求有序且平均 O(log2 n)。",
     "# 已知中序 + 前序可唯一还原二叉树：\n# 前序第一个 = 根，在中序中切分左右子树\ninorder = ['B', 'A', 'D', 'C']\npreorder = ['A', 'B', 'C', 'D']\nprint('根为 A，左子树 [B]')"),
    (["数据库", "关系", "范式", "主键", "SQL"], "关系模型中二维表一行是一个元组（记录），一列是一个属性；主键唯一标识元组，外键建立表间联系。",
     "易混：SELECT 查询投影的是列，选择 WHERE 筛选的是行；DBMS 是数据库管理系统（系统软件），DBS 包含 DBMS。",
     "SELECT 姓名, 成绩 FROM 学生表\nWHERE 成绩 >= 60\nORDER BY 成绩 DESC;"),
    (["软件工程", "生命周期", "模块", "耦合", "内聚"], "软件生命周期含问题定义、可行性研究、需求分析、总体设计、详细设计、编码、测试、维护。",
     "易混：模块设计追求【高内聚、低耦合】；需求分析阶段产出的是需求规格说明书，而非程序代码。",
     "# 高频选择题口诀：\n# 高内聚低耦合 = 模块独立性强\n# 黑盒测试方法：等价类划分、边界值分析"),
]


def get_knowledge_tip(question):
    """根据题干的考点/解析文本匹配相关知识点、易混概念和配套例子。"""
    text = question.get("knowledge_point", "") + " " + question.get("question", "") + " " + question.get("explanation", "")
    for keys, point, confuse, example in KNOWLEDGE_TIPS:
        if any(k in text for k in keys):
            return point, confuse, example
    kp = question.get("knowledge_point", "本题核心考点")
    return (
        f"核心考点【{kp}】：仔细阅读题干限制条件，先确定数据类型再判断返回值类型。",
        "易混提醒：Python 中除法 / 结果恒为 float，整除 // 向负无穷方向取整（如 -7 // 2 = -4 而不是 -3）。",
        "x = -7\nprint(x / 2, x // 2, int(x / 2))  # -3.5 -4 -3",
    )
