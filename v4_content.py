# -*- coding: utf-8 -*-
"""
V4 数据装配层（纯数据与属性公式，不依赖窗口实例）。
由 v3_patch.install 在 LegendGame 实例化之前调用 apply(g)。

扩容目标：
- 10 系 × 40 = 400 技能（近战/远攻/召唤/附魔/奥义多类型，绑定 AI 特效原图）
- 10 系 × 8 = 80 被动天赋（后 6 枚由 stats_v4 统一加成）
- 90 武器（18 旧 + 72 新，新武器支持神铸觉醒形态）
- 60 防具（帽/衣/裤各 20 件 = 15 旧 + 45 新，新套装 15 套带 3 件特效）
- 17 时装（5 旧 + 12 新）、9 主角形态、15 灵宠×4 阶进化、16 坐骑
- 140+ 怪物与 Boss（43 旧 + 80 新怪 + 10 学派守护 + 7 位阶世界 Boss，16 旧 Boss 配二阶真身）
- 48 地图区域（15 旧 + 33 新）与 17 座专属 Boss 决战舞台（id 9001..9017，背景用 map_boss_*）
- 41 种秘药/珍宝图标与背包道具数据
"""
import copy
import json
from pathlib import Path

import rpg_data as D
import v3_content as C
import v4_catalog as VC

PROJ = Path(__file__).resolve().parent
MANIFEST_PATH = PROJ / "assets" / "manifest.json"

SCHOOLS = list(C.SCHOOL_ORDER_V3)

# 所有 33 个新区域的原创风景意境文案
MAP_POEMS = {
    16: "朱樱纷飞落满千级石阶，古社铜铃在暮色神风里轻响。",
    17: "浮空群岛悬于云海之上，瀑布坠入万丈晴空化作星雾。",
    18: "地心熔火喷薄而出，黑曜石峡谷流淌着赤金岩浆河。",
    19: "亿万紫晶簇折射幽光，每一次回响都像星辰的低语。",
    20: "荧光孢子在浓雾间漂浮，古老沉木下潜伏着剧毒生灵。",
    21: "被黄沙半埋的诸神神殿，黄金柱廊仍映照着千年烈日。",
    22: "深海万米之下的珊瑚龙宫，流光水母照亮琉璃穹顶。",
    23: "极光如碧色绸缎垂落冰原，冻湖镜面封存远古星尘。",
    24: "巨型齿轮昼夜轰鸣，蒸汽管道间流动着青铜与火花。",
    25: "烟雨朦胧的水乡竹林，乌篷船划过翡翠色溪面。",
    26: "无边金色麦浪随风起伏，蓝色风铃花缀满原野。",
    27: "猩红满月悬于尖顶古堡之上，石像鬼俯瞰枯萎玫瑰园。",
    28: "悬浮书库与奥术星环交织，年轻魔导师在此研习禁咒。",
    29: "七色虹桥横贯星界虚空，两侧漂浮着远古水晶星球。",
    30: "传说世界树的树冠直抵云海，每一片叶子都承载一个梦境。",
    31: "远古巨龙的白骨绵延百里，骸骨间开出幽蓝魂火之花。",
    32: "紫电常年撕裂天际，雷暴峡谷中的岩石皆带磁性。",
    33: "夕阳将风蚀雅丹染成赤霞，风蚀城堡如烈焰般燃烧。",
    34: "冰晶巨龙盘踞的万年寒窟，冰棱柱内封存着永恒霜火。",
    35: "白玉九重宫阙漂浮于九天之上，仙鹤穿梭于金顶流云。",
    36: "琉璃仙山七彩斑斓，灵泉如彩虹瀑布倾泻入玉池。",
    37: "千年幽篁深处琴音回荡，青玉古案上落满竹叶。",
    38: "金色沙海环抱一弯碧绿月牙泉，胡杨千年不倒。",
    39: "不见天日的地下王城，紫黑魔晶路灯照亮暗影砖石。",
    40: "白夜极光下永不结冰的海港，巨鲸喷出水柱映出虹光。",
    41: "沙漏状的峡谷中时光流速扭曲，上下颠倒的浮沙如星河。",
    42: "浩瀚星盘铺展成宇宙棋盘，银河棋子悬于虚空格线。",
    43: "无边无际的彩色花海随呼吸明灭，梦境泡泡飘向天空。",
    44: "深渊裂谷尽头的黑曜魔座，暗红魔焰与锁链环绕。",
    45: "纯白大理石与黄金圣纹筑成的圣殿，光之羽翼雕塑遍立。",
    46: "青丘九尾仙山灵狐出没，碧色云瀑绕着青峦流淌。",
    47: "赤铜巨炉中龙火不熄，矮人工匠锻造太古神兵。",
    48: "所有时空交汇的远古遗迹，巨大的时空之环缓缓旋转。",
}

# 每个学派天赋扩展的 6 枚新天赋（索引 2..7）：(名字, 属性字段, 每级数值)
NEW_TALENT_DEFS = {
    "metal": [("金刚不坏体", "df", 7), ("剑心通明", "crit", 3), ("庚金重锋", "atk", 8),
              ("百炼神躯", "max_hp", 55), ("裂金之势", "crit_dmg", 14), ("神剑御雷", "speed", 5)],
    "wood": [("藤甲护身", "df", 6), ("青帝赐福", "max_hp", 60), ("灵木回春", "regen", 14),
             ("破甲棘刺", "atk", 7), ("森林之怒", "crit_dmg", 12), ("风息步履", "speed", 6)],
    "water": [("深海龙甲", "df", 6), ("沧海无量", "max_hp", 55), ("潮汐灵泉", "mana_bonus", 5),
              ("寒潮刺骨", "crit", 3), ("怒涛贯击", "atk", 8), ("流波瞬影", "speed", 6)],
    "fire": [("赤莲不灭身", "max_hp", 50), ("烬灭神瞳", "crit", 3), ("祝融神威", "atk", 9),
             ("熔核战甲", "df", 6), ("焚天战意", "crit_dmg", 16), ("流星火步", "speed", 6)],
    "earth": [("山岳意志", "df", 8), ("大地龙脉", "max_hp", 70), ("磐石巨力", "atk", 8),
              ("厚土载物", "gold_pct", 5), ("崩山震击", "crit_dmg", 13), ("地脉回元", "regen", 12)],
    "light": [("圣辉加护", "df", 6), ("阿波罗神辉", "atk", 8), ("天使祝福", "regen", 14),
              ("日冕耀斑", "crit", 3), ("天启金库", "gold_pct", 6), ("太阳神火核", "crit_dmg", 15)],
    "dark": [("堕天使之翼", "speed", 7), ("路西法神威", "atk", 9), ("深渊吞噬", "lifesteal", 0.012),
             ("魔神骨甲", "df", 6), ("灭世黑莲", "crit_dmg", 16), ("魔王之魂", "max_hp", 60)],
    "spirit": [("星灵共鸣", "mana_bonus", 6), ("月华灵刃", "atk", 7), ("幻灵闪避步", "speed", 8),
               ("灵蝶守护", "max_hp", 50), ("星轨校准", "crit", 3), ("仙灵馈赠", "gold_pct", 5)],
    "poison": [("万毒不侵", "df", 6), ("蛊王噬心", "atk", 8), ("毒血重生", "regen", 13),
               ("剧毒淬刃", "ench", 8), ("碧鳞毒鳞甲", "max_hp", 55), ("蚀骨寒毒", "crit_dmg", 14)],
    "beast": [("龙鳞兽甲", "df", 7), ("蛮荒咆哮", "atk", 9), ("灵兽疾影", "speed", 7),
              ("巨兽血统", "max_hp", 65), ("猛兽撕咬", "lifesteal", 0.012), ("兽王残暴", "crit", 3)],
}

TALENT_STAT_TEXT = {
    "df": "防御力", "crit": "暴击率(%)", "atk": "攻击力", "max_hp": "最大生命",
    "crit_dmg": "暴击伤害(%)", "speed": "攻击速度", "regen": "每回合回复",
    "mana_bonus": "灵力上限加成", "gold_pct": "金币获取加成(%)", "lifesteal": "生命偷取",
    "ench": "攻击附魔强度",
}

# 技能扩展题材库：每系 4 阶前缀 + 专属核心意象 + 恶魔果实式动物技能
TIER_PRE = {
    "metal": ["庚金·", "剑心·", "星锋·", "钻石·"], "wood": ["青木·", "千藤·", "森罗·", "世界树·"],
    "water": ["寒泉·", "冰澜·", "沧澜·", "深海·"], "fire": ["赤炎·", "烈焰·", "熔核·", "业火·"],
    "earth": ["厚土·", "山岳·", "地脉·", "太古·"], "light": ["圣辉·", "晨曦·", "日冕·", "太阳神·"],
    "dark": ["暗渊·", "冥月·", "堕天·", "路西法·"], "spirit": ["灵辉·", "月汐·", "星灵·", "幻梦·"],
    "poison": ["瘴气·", "蛊灵·", "万毒·", "瘟神·"], "beast": ["兽魂·", "猛兽·", "幻兽·", "荒古·"],
}
CORE_NOUNS = {
    "metal": ["万剑归宗", "金刚断岳", "破军剑轮", "白金十字斩", "碎星飞刃", "金戈铁马", "剑鸣九霄", "金甲震击",
              "流光追魂刺", "神锋裂空斩", "千刃风暴", "庚金锁天阵", "巨阙重斩", "玄铁崩山击", "天剑悬顶"],
    "wood": ["千藤穿心", "万木回春", "翠叶飞刃", "树界降诞", "魔藤绞杀狱", "花神葬月", "森罗万象阵", "古木镇压",
             "青帝长生诀", "藤蔓缠绕牢笼", "灵蝶花雨", "枯木逢春诀", "神木穿云枪", "荆棘反甲阵", "森之怒巨掌"],
    "water": ["沧海怒涛", "冰晶千枪", "漩涡水牢", "极寒冰封", "苍龙吸水诀", "天河倒灌", "深海漩涡葬", "冰霜女皇冠",
              "碧波护心镜", "冰龙咆哮", "水镜千重影", "海啸吞天", "雾雨迷踪阵", "玄冥重水弹", "海皇三叉戟"],
    "fire": ["焚天红莲", "炎龙咆哮", "熔岩炼狱", "三昧真火诀", "火鸟涅槃", "赤霄流星落", "业火焚心掌", "火山爆发",
             "火神祝融斩", "紫焰莲台", "烈焰风暴", "火蛇狂舞", "金乌神火轮", "红莲业火阵", "炼狱焦土斩"],
    "earth": ["山崩地裂", "巨岩陨石落", "厚土神盾", "五岳镇山印", "沙暴吞噬", "大地裂缝", "玄岩飞枪", "泰山压顶",
              "地脉龙吟", "晶石突刺林", "泥流吞没", "不动明王盾", "岩魔巨拳", "琥珀永封印", "天崩坠星"],
    "light": ["日冕圣光矛", "六翼审判", "圣歌净化雨", "神圣十字光柱", "太阳神车轮", "极光爆破", "天罚金雷柱", "破晓之光",
              "天使圣剑落", "神环辉耀盾", "日珥耀斑", "白羽圣风刃", "圣辉棱镜阵", "光明神谕剑", "阿波罗金箭"],
    "dark": ["深渊黑莲", "万魔噬魂雾", "堕天魔剑斩", "暗影千影袭", "死神镰刀", "血月蚀光", "魔神锁链狱", "幽冥鬼火海",
             "永夜降临", "魔龙灭世息", "暗影触手林", "冥河引渡", "暗蚀黑洞", "天魔解体诀", "魔王怒吼波"],
    "spirit": ["星尘灵蝶暴", "月华银辉斩", "精灵花藤界", "星光箭雨", "梦境幻境", "仙灵祝祷球", "星轨引力波", "月影千分身",
               "星灵祈愿星", "万象星璇涡", "仙乐镇魂曲", "翠星飞弹群", "梦貘食梦术", "精灵王加护", "银河星尘落"],
    "poison": ["万蛊噬心雾", "剧毒酸液瀑", "紫晶毒刺雨", "碧鳞蛇毒息", "腐蚀毒池爆", "蛊虫噬骨潮", "迷魂瘴气环", "五毒神掌",
               "蛛网剧毒域", "枯骨瘟毒雾", "蚀骨毒链鞭", "灵蛇狂舞杀", "孔雀胆碎魂", "鸩羽千夜毒", "毒龙钻心刺"],
    "beast": ["蛇蛇果实·绞杀", "龙龙果实·炎吐", "猫猫果实·裂空", "鸟鸟果实·焚天", "牛牛果实·崩山", "犬犬果实·群牙",
              "猿猿果实·金刚棍", "熊熊果实·撼地掌", "鹰鹰果实·碎星喙", "蛇蛇果实·毒牙", "狼狼果实·啸月爪", "象象果实·重鼻",
              "麒麟果实·雷火蹄", "白泽果实·圣光角", "九尾果实·妖火尾", "饕餮果实·吞噬口", "穷奇果实·恶风翼", "玄武果实·玄甲甲",
              "朱厌果实·战血拳", "独角兽果实·圣角冲", "犀角果实·破甲顶", "猎豹果实·神速袭", "毒蝎果实·尾针钩"],
}
SKILL_KIND_CYCLE = ["melee", "ranged", "enchant", "summon", "ranged", "melee", "ult"]
KIND_TEMPLATE_IDX = {"melee": 0, "ranged": 1, "summon": 2, "enchant": 3, "ult": 4}
KIND_LABEL = {"melee": "近战", "ranged": "远攻", "summon": "召唤", "enchant": "附魔", "ult": "奥义"}

# 72 件新武器的基础命名与定位来自 v4_catalog.WEAPON_72
RANGED_KIND_WORDS = {"弓", "弓箭", "弩", "枪", "手枪", "步枪", "双枪", "魔法书", "魔杖", "法杖", "琴", "琵琶",
                     "笛", "竖琴", "法器", "棱镜", "飞鸦", "木鸢", "纸伞", "宝瓶", "瓶", "书", "扇子", "扇"}

SKIN_NEW_DEFS = [
    ("beast", "荒古兽神时装", "融合百兽图腾与巨兽骨甲的野性神装，近身搏杀如洪荒猛兽。", {"atk": 58, "crit": 10, "hp": 150, "school_bonus": ("beast", 0.25)}, 18, "beast"),
    ("crimson", "赤霄血月时装", "猩红披风映血月，剑锋所指寸草不生。", {"atk": 65, "crit": 12, "lifesteal": 0.06, "school_bonus": ("fire", 0.25)}, 22, "fire"),
    ("diamond", "钻石星神时装", "全身金刚石晶甲折射七彩星芒，坚不可摧。", {"df": 65, "hp": 320, "atk": 35, "school_bonus": ("metal", 0.28)}, 28, "metal"),
    ("frost", "极寒冰皇时装", "冰晶皇冠与永冻冰翼，万物触之成冰。", {"df": 45, "speed": 25, "mana_bonus": 30, "school_bonus": ("water", 0.28)}, 26, "water"),
    ("magma", "熔核火山神时装", "流淌着赤红岩浆的神岩重铠，怒吼震裂大地。", {"atk": 75, "crit_dmg": 30, "hp": 220, "school_bonus": ("fire", 0.3)}, 36, "fire"),
    ("moon", "月神霜华时装", "银月长纱与月华光剑，清冷而致命。", {"crit": 16, "speed": 30, "atk": 50, "school_bonus": ("spirit", 0.28)}, 32, "spirit"),
    ("nature", "森罗藤蔓神装", "世界树枝条编织的神冠与藤蔓长袍，草木皆兵。", {"hp": 420, "regen": 40, "df": 35, "school_bonus": ("wood", 0.3)}, 38, "wood"),
    ("ocean", "海洋龙神时装", "沧澜龙鳞战甲与潮汐三叉戟，统领四海之水。", {"hp": 300, "df": 50, "atk": 45, "school_bonus": ("water", 0.3)}, 40, "water"),
    ("poison", "万毒蛊神时装", "碧绿毒纹黑袍，步步生瘴、寸草不生。", {"atk": 55, "ench": 40, "crit": 12, "school_bonus": ("poison", 0.3)}, 34, "poison"),
    ("spirit", "星灵幻梦仙装", "星光薄纱与梦境灵翼，行于现实与幻梦边界。", {"speed": 40, "mana_bonus": 50, "crit": 12, "school_bonus": ("spirit", 0.32)}, 44, "spirit"),
    ("star", "星穹宇宙帝君", "星河披风与星辰王冠，举手投足间引动星系之力。", {"atk": 95, "df": 70, "hp": 420, "crit": 15, "school_bonus": ("light", 0.32)}, 56, "light"),
    ("thunder", "紫霄雷神战甲", "缠绕紫色神雷的暴君战甲，一击震碎山河。", {"atk": 88, "speed": 45, "crit": 14, "school_bonus": ("metal", 0.3)}, 52, "metal"),
]

# 9 主角形态（同一银发红披风脸模，实力与外观微递进）
HERO_FORM_V4 = [
    {"id": 1, "name": "银甲少年勇者", "key": "hero1", "bonus_atk": 0, "bonus_df": 0, "bonus_hp": 0, "need_lv": 1, "need_correct": 0, "desc": "初入森林的银发红披风少年，纯粹而坚定。"},
    {"id": 2, "name": "晨曦骑士", "key": "hero2", "bonus_atk": 12, "bonus_df": 6, "bonus_hp": 60, "need_lv": 8, "need_correct": 120, "desc": "褪去青涩的见习骑士长，剑盾更加沉稳。"},
    {"id": 3, "name": "苍风游侠", "key": "hero3", "bonus_atk": 24, "bonus_df": 12, "bonus_hp": 140, "need_lv": 16, "need_correct": 350, "desc": "风行林地、剑弓双绝的森林游侠姿态。"},
    {"id": 4, "name": "元素魔剑士", "key": "hero4", "bonus_atk": 40, "bonus_df": 20, "bonus_hp": 260, "need_lv": 25, "need_correct": 700, "desc": "十系元素之力初次在体内交汇的魔剑士。"},
    {"id": 5, "name": "圣殿裁决者", "key": "hero5", "bonus_atk": 60, "bonus_df": 30, "bonus_hp": 420, "need_lv": 36, "need_correct": 1300, "desc": "执掌光与剑之裁决的圣殿高阶战职。"},
    {"id": 6, "name": "暗夜魔尊", "key": "hero6", "bonus_atk": 85, "bonus_df": 42, "bonus_hp": 620, "need_lv": 48, "need_correct": 2100, "desc": "魔神血脉苏醒，黑紫魔焰缭绕周身。"},
    {"id": 7, "name": "钻石圣剑皇", "key": "hero7", "bonus_atk": 115, "bonus_df": 58, "bonus_hp": 880, "need_lv": 62, "need_correct": 3200, "desc": "剑心通明、坚如钻石的剑道皇者。"},
    {"id": 8, "name": "太阳神神王", "key": "hero8", "bonus_atk": 155, "bonus_df": 78, "bonus_hp": 1250, "need_lv": 80, "need_correct": 4800, "desc": "日冕加身、神光普照的阿波罗神王形态。"},
    {"id": 9, "name": "太初终焉创世神", "key": "hero9", "bonus_atk": 210, "bonus_df": 105, "bonus_hp": 1800, "need_lv": 100, "need_correct": 7000, "desc": "超越位阶、统御十系与生死时空的至高神姿。"},
]

# 12 新灵宠的 4 阶名称与种族设定（sp 直接作为 D.PETS 的 key，与旧 fire/light/dark 不冲突）
PET_SP_EXTRA = {
    "metal": ("金铁小灵猴", "金刚灵猴王", "赤金斗战神猿", "赤金泰坦猿神"),
    "wood": ("青芽灵鹿崽", "森语灵角白鹿", "翡翠月冠鹿王", "森之王冠白鹿神"),
    "water": ("琉璃小螭龙", "碧渊覆海蛟龙", "沧浪冰晶龙尊", "沧海琉璃真龙神"),
    "earth": ("岩甲小玄龟", "厚土镇岳灵龟", "玄武驮山圣兽", "太古玄武镇世神"),
    "vine": ("碧藤小灵狐", "青萝蔓藤妖狐", "万藤森罗狐仙", "千藤世界树狐神"),
    "poison": ("碧鳞小毒蛟", "紫晶蛊毒灵蛇", "万蛊蚀骨毒蛟王", "九幽万毒灭世蛟"),
    "spirit": ("星尘小精灵", "月华灵羽仙灵", "星穹幻梦精灵王", "太初星河精灵女神"),
    "ice": ("冰晶小雪狐", "霜华冰晶妖狐", "极寒永冻狐帝", "冰河世纪九尾冰神"),
    "thunder": ("电光小雷貂", "雷霆紫电灵豹", "万钧雷罚兽尊", "紫霄雷霆麒麟神兽"),
    "diamond": ("晶石小巨蜥", "金刚石晶甲兽", "璀璨星钻晶龙王", "永恒钻石神晶圣兽"),
    "sun": ("金乌小神鸟", "赤阳三足金乌", "大日焚天金乌王", "阿波罗太阳神金乌"),
    "fallen": ("暗羽小堕天使", "夜翼堕天魔天使", "深渊路西法六翼魔", "堕天魔神路西法真身"),
}

# 41 种背包秘药与珍宝效果定义
ITEM_41_EFFECTS = []
def _build_items():
    names_full = {x["key"]: x for x in VC.ITEM_ICONS}
    out = []
    for i, info in enumerate(VC.ITEM_ICONS, 1):
        key = info["key"]
        nm = info.get("name") or info.get("full", key).split("——")[0]
        full = info.get("full", nm)
        idx = (i - 1) % 7
        if idx == 0:
            eff, val = "hp", 60 + (i % 5) * 25
            txt = f"永久最大生命 +{val}，并立即回满生命"
        elif idx == 1:
            eff, val = "atk", 4 + (i % 4) * 2
            txt = f"永久攻击力 +{val}"
        elif idx == 2:
            eff, val = "df", 3 + (i % 3) * 2
            txt = f"永久防御力 +{val}"
        elif idx == 3:
            eff, val = "exp", 120 + i * 18
            txt = f"立即获得经验值 +{val}"
        elif idx == 4:
            eff, val = "gold", 400 + i * 35
            txt = f"立即获得金币 +{val}"
        elif idx == 5:
            eff, val = "crystal", 4 + (i % 4) * 2
            txt = f"立即获得神魂晶石 +{val}"
        else:
            eff, val = "crit_speed", 1
            txt = "永久暴击率 +1%、攻速 +3"
        out.append({
            "key": key, "name": nm, "full": full, "icon": f"{key}_lg" if f"{key}_lg" else key,
            "effect": eff, "val": val, "desc": txt,
            "price": 280 + (i % 6) * 140,  # 商店金币价
        })
    return out


def load_manifest_keys():
    try:
        return set(json.loads(MANIFEST_PATH.read_text(encoding="utf-8")).keys())
    except Exception:
        return set()


def has_cleared_str(st, clear_str):
    try:
        cr, cs = map(int, str(clear_str).split("-"))
        return f"{cr}-{cs}" in st.get("cleared", [])
    except Exception:
        return False


def region_name_v4(rid):
    rid = int(rid)
    if rid in C.REGION_V3_MAP:
        return C.REGION_V3_MAP[rid]["name"]
    return f"秘境 {rid}"


def ensure_state_v4(st):
    """存档兜底：为所有新旧玩法字段补默认值，幂等无副作用。"""
    st.setdefault("pets", {})
    for k in D.PETS:
        st["pets"].setdefault(k, {"owned": False, "stage": 1, "lv": 1, "exp": 0, "bond": 0})
    st.setdefault("mounts", {})
    st.setdefault("cleared", [])
    st.setdefault("qi", {})
    st.setdefault("skills", {})
    st.setdefault("passives", {})
    st.setdefault("equip", {"hat": None, "armor": None, "pants": None})
    st.setdefault("skins", ["default"])
    st.setdefault("school_evo", {k: False for k in SCHOOLS})
    for sk in SCHOOLS:
        st["qi"].setdefault(sk, 0)
        st["school_evo"].setdefault(sk, False)
    st.setdefault("weapon_awaken", [])
    st.setdefault("auto_alloc", False)
    st.setdefault("bonus_atk", 0)
    st.setdefault("bonus_hp", 0)
    st.setdefault("bonus_df", 0)
    st.setdefault("stat_points", 0)
    st.setdefault("form_v4_unlocked", [1])
    st.setdefault("potion_bag", {})
    st.setdefault("elixir_perma", {"hp": 0, "atk": 0, "df": 0, "crit": 0, "speed": 0})
    st.setdefault("boss_v4_clears", {})
    st.setdefault("cat_correct", {})
    st.setdefault("total_correct", 0)
    st.setdefault("crystals", 0)
    st.setdefault("gold", 0)
    st.setdefault("level", 1)
    st.setdefault("hero_form", 1)
    st.setdefault("active_skin", "default")
    st.setdefault("qi", {})
    return st


def _vfx_pair(mkeys, school_key, sinfo, idx):
    """优先选已入库的该系 vfx4 原图键（1..16），高阶混入通用特效，全部回退学派默认特效。"""
    cands = [f"vfx4_{school_key}_{n}" for n in range(1, 17) if f"vfx4_{school_key}_{n}" in mkeys]
    gens = [k for k in sorted(mkeys) if k.startswith("vfx4_gen_")]
    fallback = sinfo.get("vfx")
    if not cands:
        return fallback, fallback
    k1 = cands[(idx * 7 + 3) % len(cands)]
    if gens and idx >= 8 and idx % 2 == 0:
        k2 = gens[(idx * 7 + SCHOOLS.index(school_key) * 11) % len(gens)]
    else:
        k2 = cands[(idx + 5) % len(cands)]
    return k1, k2


def _apply_skills(mkeys):
    for sk in SCHOOLS:
        sinfo = C.SCHOOLS_V3[sk]
        skl = sinfo["skills"]
        if len(skl) >= 40:
            # 已扩展则仅刷新特效键引用（全 40 技独立配色 VFX 图，避免前 5 技同一张火球）
            for idx in range(min(40, len(skl))):
                k1, k2 = _vfx_pair(mkeys, sk, sinfo, idx)
                skl[idx]["fx"]["_vfx_img"] = k1
                skl[idx]["fx"]["_vfx_img2"] = k2
            continue
        used_names = set()
        for existing in skl:
            for n in existing["names"]:
                used_names.add(n)
            used_names.add(existing["evo_name"])
        ULT_SUFFIX = ["天诛", "神罚", "终焉", "灭世", "天劫", "裁决", "煌灭", "断空", "星陨", "破晓", "永夜", "炽日"]
        orig_len = len(skl)
        for idx in range(orig_len, 40):
            tier = idx // 10
            pos = idx % 10
            # 组合 4 个互不相同且全局唯一的进阶名（全中文、帅气炫酷）
            picked = None
            pool_a = TIER_PRE[sk][tier] + TIER_PRE[sk][(tier + 1) % 4]
            pool_b = TIER_PRE[sk][(tier + 2) % 4] + TIER_PRE[sk][(tier + 3) % 4]
            for cn in CORE_NOUNS[sk]:
                for p1 in pool_a:
                    for p2 in pool_b:
                        def fmt(p, core):
                            return (p + "·" + core) if len(p) >= 3 else (p + core)
                        suf = ULT_SUFFIX[(idx * 3 + pos) % len(ULT_SUFFIX)]
                        c1 = fmt(p1, cn)
                        c2 = fmt(p2, cn)
                        c3 = f"{suf}·{cn}"
                        evo_c = f"神阶·{p1}{cn}"
                        quad = (c1, c2, c3, evo_c)
                        if len(set(quad)) == 4 and not any(q in used_names for q in quad):
                            picked = (list(quad[:3]), evo_c)
                            break
                    if picked:
                        break
                if picked:
                    break
            if picked is None:
                cn = CORE_NOUNS[sk][idx % len(CORE_NOUNS[sk])]
                names = [f"秘传·{ULT_SUFFIX[idx % 12]}{cn}", f"奥义·{cn}", f"终焉·{cn}"]
                evo_nm = f"神阶秘传·{cn}"
            else:
                names, evo_nm = picked
            used_names.update(names)
            used_names.add(evo_nm)

            kind = SKILL_KIND_CYCLE[(idx + pos) % len(SKILL_KIND_CYCLE)]
            tmpl = skl[KIND_TEMPLATE_IDX[kind]]
            fx = copy.deepcopy(tmpl.get("fx", {}))
            k1, k2 = _vfx_pair(mkeys, sk, sinfo, idx)
            fx["_vfx_img"] = k1
            fx["_vfx_img2"] = k2

            mp = 14 + tier * 9 + (pos % 5) * 3 + (6 if kind == "ult" else 0)
            m1 = round(1.55 + tier * 0.42 + pos * 0.08 + (0.2 if kind == "ult" else 0), 2)
            m2 = round(2.25 + tier * 0.60 + pos * 0.10 + (0.3 if kind == "ult" else 0), 2)
            m3 = round(3.15 + tier * 0.85 + pos * 0.14 + (0.4 if kind == "ult" else 0), 2)
            evo_m = round(m3 + 1.8 + tier * 0.35, 2)
            skl.append({
                "kind": kind,
                "names": names,
                "evo_name": evo_nm,
                "mp": mp,
                "mult": [m1, m2, m3],
                "evo_mult": evo_m,
                "fx": fx,
                "tier": tier,
                "v4": True,
                "kind_label": KIND_LABEL[kind],
            })


def _apply_passives():
    for sk in SCHOOLS:
        pl = C.SCHOOLS_V3[sk]["passives"]
        defs = NEW_TALENT_DEFS[sk]
        if len(pl) < 8:
            for name, stat, val in defs:
                lbl = TALENT_STAT_TEXT[stat]
                suffix = "" if stat in ("atk", "max_hp", "df", "speed", "regen", "mana_bonus", "ench") else ("%" if stat in ("lifesteal",) else "")
                if stat == "lifesteal":
                    desc = f"每级永久提升生命偷取 +{val*100:.1f}%"
                else:
                    desc = f"每级永久提升{lbl} +{val:g}"
                pl.append({"name": name, "desc": desc, "max": 4, "stat": stat, "val": val, "v4": True, "icon": f"tal_ico_{sk}_{len(pl)}"})


def _apply_weapons():
    cats_pool = ["基础语法与运算", "字符串", "列表与元组", "字典与集合", "流程控制与函数", "文件异常与面向对象", "公共基础知识"]
    for n, (name, kind_label) in enumerate(VC.WEAPON_72, 1):
        wid = f"wpn4_{n:02d}"
        if wid in C.WEAPON_MAP:
            continue
        t = (n - 1) // 18  # 0..3 四档强度
        kl = str(kind_label)
        is_ranged = any(w in kl for w in RANGED_KIND_WORDS) or ("枪" in kl and "长枪" not in kl and "枪戟" not in kl and "花枪" not in kl and "银枪" not in kl)
        style = "ranged" if is_ranged else "melee"
        # 按名称意象配十系元素
        elem = SCHOOLS[(n * 7 + 3) % 10]
        for kw, sk_e in (("火", "fire"), ("炎", "fire"), ("熔", "fire"), ("冰", "water"), ("霜", "water"), ("水", "water"),
                         ("雷", "metal"), ("电", "metal"), ("金", "metal"), ("钢", "metal"), ("铁", "metal"), ("钻", "metal"),
                         ("木", "wood"), ("竹", "wood"), ("藤", "wood"), ("花", "wood"), ("青", "wood"),
                         ("圣", "light"), ("光", "light"), ("日", "light"), ("天师", "light"),
                         ("魔", "dark"), ("冥", "dark"), ("暗", "dark"), ("血", "dark"), ("邪", "dark"),
                         ("毒", "poison"), ("蛊", "poison"), ("灵", "spirit"), ("星", "spirit"), ("梦", "spirit"),
                         ("山", "earth"), ("岩", "earth"), ("土", "earth"), ("兽", "beast"), ("龙", "beast"), ("骨", "beast")):
            if kw in name:
                elem = sk_e
                break
        atk = 28 + t * 34 + (n % 18) * 2
        df = 2 + t * 6 + (n % 4)
        crit = 5 + t * 4 + (n % 5) * 2
        speed = 100 + (n % 9) * 5
        ench = 12 + t * 14 + (n % 6) * 3
        lifesteal = round(0.01 + t * 0.012 + (n % 4) * 0.005, 3)
        regen = 3 + t * 5
        lv_req = 5 + n // 2
        # 找与 lv_req 接近的旧地图第 3 关通关条件（前期）或高难秘境
        clear_rid = max(1, min(48, (lv_req // 3) + 6))
        u = {
            "lv": lv_req,
            "correct": 40 + n * 11,
            "cats": [cats_pool[(n + k) % 7] for k in range(2)],
            "trial": min(10, 5 + t + (n % 3) // 2),
            "time": 30,
            "gold": 650 + n * 105,
            "clear": f"{clear_rid}-3",
        }
        w = {
            "id": wid, "name": name, "wtype": kl, "style": style,
            "icon_kind": "itm", "icon": f"wpn4_{n:02d}",
            "atk": atk, "df": df, "crit": crit, "speed": speed, "elem": elem,
            "ench": ench, "lifesteal": lifesteal, "regen": regen,
            "special": f"【{kl}专精】攻击力+{atk}、附魔强度+{ench}、暴击+{crit}%。可在【神铸觉醒】中锻造发光神铸形态，觉醒后额外提升 45% 攻附魔与吸血！",
            "unlock": u, "school": elem, "bonus": {"atk": atk, "crit": crit},
            "awaken_cost": {"gold": 1800 + n * 220, "crystal": 12 + t * 10, "trial": 6 + t},
            "v4": True, "num": n,
        }
        C.WEAPONS_V3.append(w)
        C.WEAPON_MAP[wid] = w


def _apply_armor():
    theme_names = [
        (6, "竹影", "青竹"), (7, "赤霞", "赤霞"), (8, "金鹏", "金鹏"), (9, "玄冥", "玄冥"), (10, "珊瑚", "珊瑚"),
        (11, "雷霆", "雷霆"), (12, "星月", "星月"), (13, "蛮荒", "兽骨"), (14, "莲华", "莲花"), (15, "血月", "血月"),
        (16, "风行", "轻羽"), (17, "琉璃", "琉璃"), (18, "幽冥", "黑铁"), (19, "天师", "八卦"), (20, "星河", "巫师"),
    ]
    slot_parts = {
        "hat": [("青竹斗笠", "赤霞巾冠", "金鹰面盔", "玄冥兜帽", "珊瑚珠冠"), ("雷霆角盔", "星月天师冠", "兽骨战盔", "莲花道冠", "血月鬼面盔"),
                ("风行羽冠", "琉璃金冠", "幽冥铁盔", "天师八卦冠", "星河巫师帽")],
        "armor": [("竹影轻衫", "赤霞云纹袍", "金鹏锁子甲", "玄冥夜行衣", "珊瑚鲛绡甲"), ("雷霆雷纹铠", "星月天师袍", "蛮荒兽皮甲", "莲花玉扣袍", "血月板甲"),
                  ("风行轻羽甲", "琉璃彩衣", "幽冥黑铁甲", "天师八卦道袍", "星河魔法师袍")],
        "pants": [("青竹绑腿", "赤霞火纹裤", "金鹏鹰羽护腿", "玄冥暗影裤", "珊瑚海纹裙裤"), ("雷霆电纹胫甲", "星月纹长裤", "兽骨镶皮护腿", "莲花玉扣长裤", "血月板甲护腿"),
                  ("风行轻羽护腿", "琉璃金镶护腿", "幽冥黑铁战裤", "天师云纹裤", "星河法裤")],
    }
    # 整理为 dict[slot][k-6]
    slot_idx_map = {s: {k: slot_parts[s][(k - 6) // 5][(k - 6) % 5] for k in range(6, 21)} for s in slot_parts}
    # 上面命名按分组微调：用固定好看的 15 套命名列表直接映射 k=6..20
    hat_names = ["青竹斗笠", "赤霞巾冠", "金鹰面盔", "玄冥兜帽", "珊瑚珠冠", "雷霆角盔", "星月发冠", "兽骨战盔", "莲花道冠", "鬼面面具",
                 "青鸾羽冠", "夜行面罩", "风行天翼冠", "琉璃宝光冠", "星河神辉冠"]
    armor_names = ["竹影轻衫", "赤霞云纹袍", "金鹏锁子甲", "玄冥夜行衣", "珊瑚鲛绡甲", "雷霆雷纹铠", "星月天师袍", "蛮荒兽皮甲", "莲花道心袍", "血月暗龙甲",
                   "青鸾风羽衣", "琉璃七彩仙衣", "幽冥鬼面重铠", "天师八卦道袍", "星河星云法袍"]
    pant_names = ["青竹绑腿", "赤霞火纹战裤", "金鹏鹰羽护腿", "玄冥暗影护腿", "珊瑚海纹裙裤", "雷霆电纹胫甲", "星月纹长裤", "兽骨镶皮护腿", "莲花玉扣长裤", "血月板甲护腿",
                  "风行轻羽护腿", "琉璃金镶护腿", "幽冥黑铁战裤", "天师云纹长裤", "星河流光护腿"]
    cats_pool = ["基础语法与运算", "字符串", "列表与元组", "字典与集合", "流程控制与函数", "文件异常与面向对象", "公共基础知识"]

    for k in range(6, 21):
        set_key = f"v4_set_{k}"
        theme = theme_names[k - 6][0]
        set_bonus = {
            "max_hp": 90 + (k - 6) * 16,
            "atk": 22 + (k - 6) * 4,
            "df": 16 + (k - 6) * 3,
            "speed": 12 + (k - 6),
            "crit": 4 + (k - 6) // 3,
        }
        C.ARMOR_SETS[set_key] = {
            "name": f"{theme}神装套",
            "bonus_text": f"3件套：生命 +{set_bonus['max_hp']}、攻击 +{set_bonus['atk']}、防御 +{set_bonus['df']}、攻速 +{set_bonus['speed']}",
            "stats": set_bonus,
        }
        base_lv = 6 + (k - 6) * 4
        clear_rid = max(8, min(45, k + 6))
        for slot, nm_list in (("hat", hat_names), ("armor", armor_names), ("pants", pant_names)):
            aid = f"{slot}_{k}"
            if aid in C.ARMOR_MAP:
                continue
            mult = {"hat": 1.0, "armor": 1.7, "pants": 1.25}[slot]
            u = {
                "lv": base_lv,
                "correct": 50 + (k - 6) * 30,
                "cats": [cats_pool[(k + (0 if slot == 'hat' else (1 if slot == 'armor' else 2))) % 7]],
                "trial": min(10, 5 + (k - 6) // 3),
                "time": 30,
                "gold": 700 + (k - 6) * 210 + int(mult * 100),
                "clear": f"{clear_rid}-3",
            }
            item = {
                "id": aid, "slot": slot, "set": set_key, "name": nm_list[k - 6],
                "icon": f"itm_{slot}_{k}",
                "df": int((6 + (k - 6) * 3) * mult),
                "hp": int((32 + (k - 6) * 12) * mult),
                "atk": 3 + (k - 6) // 2 + (2 if slot == "armor" else 0),
                "speed": 2 + (k - 6) // 3,
                "crit": 1 + (k - 6) // 5,
                "unlock": u, "v4": True,
            }
            C.ARMOR_ITEMS.append(item)
            C.ARMOR_MAP[aid] = item


def _apply_skins():
    for k, name, desc, bonus, lv_req, sk_elem in SKIN_NEW_DEFS:
        if k in C.SKINS_V3:
            continue
        clear_rid = max(9, min(46, lv_req // 2 + 8))
        C.SKINS_V3[k] = {
            "key": k, "id": k, "name": name, "desc": desc, "bonus": bonus,
            "art": f"hero_skin_{k}",
            "unlock": {
                "lv": lv_req, "cats": [C.SCHOOLS_V3[sk_elem]["categories"][0], "公共基础知识"],
                "trial": min(11, 6 + lv_req // 12), "time": 28, "gold": 2200 + lv_req * 130,
                "clear": f"{clear_rid}-3",
            },
            "v4": True,
        }
    # 保证所有皮肤都有 id 字段
    for k, v in C.SKINS_V3.items():
        v.setdefault("id", k)
        v.setdefault("art", f"hero_skin_{k}" if k != "default" else None)


def _apply_forms(g):
    # 原地替换列表内容，保证所有引用 data.HERO_FORMS 的模块同步看到 9 项
    D.HERO_FORMS[:] = [
        {"id": f["id"], "name": f["name"], "key": f["key"], "need_text": f"Lv.{f['need_lv']} · 累计答对 {f['need_correct']} 题",
         "bonus_atk": f["bonus_atk"], "bonus_df": f["bonus_df"]}
        for f in HERO_FORM_V4
    ]
    D.HERO_FORMS = D.HERO_FORMS
    g.HERO_FORMS = D.HERO_FORMS

    def hero_form_unlocked_v4(st, form_id):
        try:
            fid = int(form_id)
        except Exception:
            return False
        if fid <= 1:
            return True
        if fid in st.get("form_v4_unlocked", []):
            return True
        f = HERO_FORM_V4[fid - 1] if 1 <= fid <= len(HERO_FORM_V4) else None
        if not f:
            return False
        return st.get("level", 1) >= f["need_lv"] and st.get("total_correct", 0) >= f["need_correct"]

    g.hero_form_unlocked = hero_form_unlocked_v4
    g.__dict__["hero_form_unlocked"] = hero_form_unlocked_v4


def _apply_pets():
    old_keys = list(D.PETS.keys())  # 原 3 只 fire/light/dark
    # 1) 旧 3 只扩展第 4 阶
    fourth_names = {"fire": "九尾焚天狐神", "light": "炽天六翼神皇", "dark": "灭世太古魔龙皇"}
    for k in old_keys:
        p = D.PETS[k]
        if len(p["stage_names"]) < 4:
            p["stage_names"].append(fourth_names.get(k, p["stage_names"][-1] + "·极"))
        for field, extra in (
            ("passive_atk", 58), ("passive_crit", 22), ("passive_def", 30),
            ("passive_regen", 36), ("passive_critdmg", 55),
        ):
            arr = p.get(field)
            if isinstance(arr, list) and len(arr) < 4:
                arr.append(extra if field not in ("passive_critdmg",) else 50)
        if isinstance(p.get("passive_desc"), list) and len(p["passive_desc"]) < 4:
            p["passive_desc"].append("四阶神临：出战攻防暴大幅跃升，专属灵技毁天灭地！")
        ec = p.get("evo_cost", [])
        while len(ec) < 4:
            ec.append({"lv": 46, "bond": 220, "crystal": 60, "gold": 22000, "clear": "22-3"})
        p.setdefault("pet_sp", k if k in ("fire", "light", "dark") else "fire")
        p["school_v3"] = p.get("school", "fire") if p.get("school") in SCHOOLS else "fire"
        p.setdefault("assist_names", [p["assist_name"]] * 4)
        p.setdefault("v4", False)

    # 2) 12 新灵宠：sp 作为 key
    old_school_map = {
        "metal": "metal", "wood": "wood", "water": "water", "earth": "earth",
        "vine": "wood", "poison": "wood", "spirit": "spirit", "ice": "water",
        "thunder": "metal", "diamond": "metal", "sun": "light", "fallen": "dark",
    }
    old_school_fallback = {"spirit": "light", "poison": "wood"}  # data.SCHOOLS 仅前 7 系，old 粒子色用前 7 合法 key
    v3_school_map = {
        "metal": "metal", "wood": "wood", "water": "water", "earth": "earth",
        "vine": "wood", "poison": "poison", "spirit": "spirit", "ice": "water",
        "thunder": "metal", "diamond": "metal", "sun": "light", "fallen": "dark",
    }
    cats_pool = ["基础语法与运算", "字符串", "列表与元组", "字典与集合", "流程控制与函数", "文件异常与面向对象", "公共基础知识"]

    for sp_idx, item in enumerate(VC.PET_SPECIES):
        sp = item["sp"]
        if sp not in PET_SP_EXTRA:
            continue
        names4 = list(PET_SP_EXTRA[sp])
        old_sk = old_school_map.get(sp, "fire")
        # D.PETS 的 school 用于老 UI 颜色/字段，确保存在于 rpg_data.SCHOOLS 中
        d_school = old_sk if old_sk in D.SCHOOLS else old_school_fallback.get(sp, "fire")
        v3_sk = v3_school_map.get(sp, "fire")
        need_cat = cats_pool[sp_idx % len(cats_pool)]
        rid_clear = 10 + (sp_idx % 12)
        need = {
            "clear_r": rid_clear, "clear_s": 3, "clear": f"{rid_clear}-3",
            "qi": (d_school, 100 + sp_idx * 15), "qi_v3": (v3_sk, 140 + sp_idx * 18),
            "cat": (need_cat, 30 + sp_idx * 6), "gold": 1400 + sp_idx * 260, "crystal": 4 + sp_idx // 2,
        }
        evo_cost = [
            None,
            {"lv": 10, "bond": 40, "crystal": 14, "gold": 2200, "clear": f"{min(48, rid_clear + 5)}-3"},
            {"lv": 26, "bond": 110, "crystal": 36, "gold": 7200, "clear": f"{min(48, rid_clear + 13)}-3"},
            {"lv": 48, "bond": 240, "crystal": 80, "gold": 24000, "clear": f"{min(48, rid_clear + 22)}-3"},
        ]
        pinfo = {
            "name": item["base"], "pet_sp": sp, "school": d_school, "school_v3": v3_sk,
            "stage_names": names4,
            "assist_name": f"{item['feat']}·灵兽冲击",
            "assist_names": [f"{names4[i]}·灵兽冲击" for i in range(4)],
            "assist_cd": 2,
            "assist_desc": "扑向敌人释放种族灵技，造成高额元素伤害并附带学派压制",
            "passive_desc": [f"出战加攻击 +{8 + stg * 9}、暴击 +{3 + stg * 4}%" for stg in range(4)],
            "passive_atk": [10 + sp_idx, 24 + sp_idx * 2, 48 + sp_idx * 3, 88 + sp_idx * 5],
            "passive_crit": [3, 7, 13, 22],
            "passive_def": [4, 10, 20, 36],
            "passive_regen": [6, 14, 26, 48],
            "passive_critdmg": [0, 10, 25, 50],
            "need": need, "evo_cost": evo_cost,
            "evo_clear_text": {i: f"通关对应区域第3关" for i in (1, 2, 3)},
            "trial": {"cats": [need_cat, "公共基础知识"], "count": 5 + sp_idx % 3, "time": 30},
            "v4": True,
        }
        D.PETS[sp] = pinfo


def _apply_mounts():
    # 已有 id 1..3，补充 4..16
    cats_pool = ["基础语法与运算", "字符串", "列表与元组", "字典与集合", "流程控制与函数", "文件异常与面向对象", "公共基础知识"]
    existing_ids = {m["id"] for m in D.MOUNTS}
    entries = list(VC.NEW_MOUNTS)
    if not any(e.get("id") == 16 for e in entries):
        entries.append({"id": 16, "name": "混沌时空麒麟", "desc_seg": "踏碎虚空、吞吐星辰的太古时空麒麟，万骑之尊"})
    for e in entries:
        mid = int(e["id"])
        if mid in existing_ids:
            continue
        t = (mid - 1) // 4
        desc_seg = e.get("desc_seg", "神秘灵兽坐骑")
        u_clear_rid = min(46, 6 + mid * 2)
        m = {
            "id": mid, "key": f"mount{mid}", "art_key": f"mountv_{mid}",
            "name": e["name"], "sub": desc_seg[:22],
            "bonus_text": f"生命 +{110 + mid*22}、攻击 +{16 + mid*4}、防御 +{8 + mid*2}；坐骑护盾 +{25 + mid*5}",
            "hp": 110 + mid * 22, "atk": 16 + mid * 4, "df": 8 + mid * 2,
            "shield": 25 + mid * 5, "block": 0, "crit": min(18, mid // 2), "gold_pct": 5 + mid,
            "unlock": {
                "clear": f"{u_clear_rid}-3", "clear_text": f"通关【{region_name_v4(u_clear_rid)}】第 3 关",
                "lv": 8 + mid * 4, "max_combo": 5 + mid // 3, "gold": 1600 + mid * 450, "crystal": 6 + mid * 2,
            },
            "trial": {"cats": [cats_pool[mid % 7], cats_pool[(mid + 3) % 7]], "count": min(10, 4 + mid // 3), "time": 30},
            "v4": True,
        }
        D.MOUNTS.append(m)


def _apply_monsters():
    # 位阶基础数值与奖励
    rank_base = {
        "D": (150, 20, 8, 40, 35), "C": (220, 35, 13, 70, 60), "B": (330, 48, 20, 115, 100),
        "A": (450, 70, 30, 180, 165), "G": (620, 95, 40, 280, 260), "S": (940, 120, 58, 450, 420),
        "X": (1450, 180, 75, 800, 760),
    }
    move_prefix = {
        "metal": ["庚金", "剑气", "碎甲", "金锋"], "wood": ["青木", "藤蔓", "落叶", "森罗"],
        "water": ["寒水", "冰魄", "怒涛", "玄冥"], "fire": ["烈焰", "红莲", "熔岩", "赤炎"],
        "earth": ["厚土", "崩山", "岩枪", "地脉"], "light": ["圣光", "日冕", "天罚", "辉耀"],
        "dark": ["暗影", "噬魂", "堕天", "冥府"], "spirit": ["星灵", "月华", "幻梦", "仙灵"],
        "poison": ["剧毒", "蛊毒", "蚀骨", "瘴气"], "beast": ["巨兽", "龙爪", "狂兽", "撕裂"],
    }
    move_suffix = ["冲撞", "吐息", "神爪", "灭杀", "咆哮", "风暴", "连斩", "重压"]

    # 1) 80 个新怪
    for i, info in enumerate(VC.NEW_MONSTERS):
        key = info["key"]
        if key in C.MONSTER_MAP:
            continue
        rk = info["rk"].upper()
        if rk not in rank_base:
            rk = "C"
        hp, atk, df, exp, gold = rank_base[rk]
        var = 1.0 + ((i * 13) % 9 - 4) * 0.03
        sk = info.get("school") or "fire"
        if sk not in SCHOOLS:
            sk = "fire"
        mv = [move_prefix.get(sk, move_prefix["fire"])[j] + move_suffix[(i + j) % len(move_suffix)] for j in range(4)]
        m = {
            "key": key, "name": info["name"], "rank": rk, "school": sk,
            "hp": int(hp * var), "atk": int(atk * var), "df": int(df * var),
            "exp": exp, "gold": gold, "moves": mv, "v4": True,
        }
        if info.get("has_p2"):
            m["p2_sprite"] = f"{key}_p2_battle"
            m["name_p2"] = info["name"] + "·真身"
        C.MONSTERS_V3.append(m)
        C.MONSTER_MAP[key] = m

    # 2) 10 学派守护 Boss（A~S 强位阶，配专属决战背景）
    sch_ranks = ["A", "G", "G", "A", "G", "S", "S", "G", "A", "S"]
    for i, b in enumerate(VC.BOSS_SCHOOLS):
        key = b["key"]
        sk = b["school"]
        rk = sch_ranks[i % len(sch_ranks)]
        hp, atk, df, exp, gold = rank_base[rk]
        mv = [
            move_prefix.get(sk, move_prefix["metal"])[0] + "神罚斩",
            move_prefix.get(sk, move_prefix["metal"])[1] + "灭界域",
            move_prefix.get(sk, move_prefix["metal"])[2] + "天劫破",
            move_prefix.get(sk, move_prefix["metal"])[3] + "终焉审判",
        ]
        m = {
            "key": key, "name": b["name"], "rank": rk, "school": sk,
            "hp": int(hp * 1.35), "atk": int(atk * 1.2), "df": int(df * 1.3),
            "exp": exp * 3, "gold": gold * 3, "moves": mv, "is_v4_boss": True, "v4": True,
        }
        C.MONSTERS_V3.append(m)
        C.MONSTER_MAP[key] = m

    # 3) 7 位阶世界 Boss（高血量+二阶真身）
    for i, b in enumerate(VC.WORLD_BOSSES):
        key = b["key"]
        rk = b["rk"].upper()
        if rk not in rank_base:
            rk = "G"
        sk = b["school"] if b.get("school") in SCHOOLS else SCHOOLS[i % 10]
        hp, atk, df, exp, gold = rank_base[rk]
        mult = 2.6 + i * 0.25
        mv = ["灭世神威波", "太古星陨落", "万灵崩灭击", "神格审判光"]
        m = {
            "key": key, "name": b["name"], "rank": rk, "school": sk,
            "hp": int(hp * mult), "atk": int(atk * 1.55), "df": int(df * 1.5),
            "exp": exp * 6, "gold": gold * 6, "moves": mv,
            "is_v4_boss": True, "is_world_boss": True, "v4": True,
        }
        m["p2_sprite"] = f"{key}_p2_battle"
        C.MONSTERS_V3.append(m)
        C.MONSTER_MAP[key] = m

    # 4) 16 旧 Boss 二阶真身映射（模糊名称匹配）
    old_boss_list = [m for m in C.MONSTERS_V3 if m["key"].startswith("boss") and m["rank"] in ("A", "G", "S", "X")]

    def norm_name(s):
        for ch in ("·", "的", " ", "之"):
            s = s.replace(ch, "")
        return s

    def score_match(nm, target):
        a, b = norm_name(nm), norm_name(target)
        if a == b:
            return 100
        # 最长公共子串长度
        best = 0
        for i in range(len(a)):
            for j in range(i + 1, min(len(a), i + 8) + 1):
                if a[i:j] in b and j - i > best:
                    best = j - i
        return best

    for bname, sprite_key in VC.OLD_BOSS_P2.items():
        best_m, best_s = None, 0
        for m in old_boss_list:
            sc = score_match(m["name"], bname)
            if sc > best_s:
                best_s, best_m = sc, m
        # 与旧 boss1_s1..boss7 共 7 个 + mon_boss? 若旧 7 Boss 已配满则也允许其它高阶 Boss 匹配
        if best_m is not None and best_s >= 3:
            # 避免多个 P2 立绘重复绑同一个旧怪：若已绑定则找次优未绑定者
            if "p2_sprite" in best_m:
                used_ids = {id(x) for x in old_boss_list if "p2_sprite" in x and x.get("_p2_from_old")}
                for m in old_boss_list:
                    sc = score_match(m["name"], bname)
                    if m not in used_ids and sc >= best_s - 2:
                        best_m = m
                        break
            best_m["p2_sprite"] = sprite_key
            best_m["_p2_from_old"] = True


# 33 张新地图的属性主题映射（手工微调，贴合原画意境）
MAP_SCHOOL_THEMES = {
    16: ["wood", "spirit", "light"], 17: ["light", "spirit", "water"], 18: ["fire", "earth", "metal"],
    19: ["metal", "spirit", "earth"], 20: ["poison", "wood", "dark"], 21: ["earth", "metal", "light"],
    22: ["water", "spirit", "light"], 23: ["water", "light", "spirit"], 24: ["metal", "fire", "earth"],
    25: ["wood", "water", "spirit"], 26: ["wood", "light", "earth"], 27: ["dark", "poison", "spirit"],
    28: ["spirit", "light", "dark"], 29: ["spirit", "light", "water"], 30: ["wood", "light", "spirit"],
    31: ["dark", "earth", "beast"], 32: ["metal", "spirit", "dark"], 33: ["fire", "earth", "metal"],
    34: ["water", "earth", "metal"], 35: ["light", "metal", "spirit"], 36: ["light", "spirit", "wood"],
    37: ["wood", "spirit", "water"], 38: ["earth", "water", "fire"], 39: ["dark", "poison", "metal"],
    40: ["water", "light", "spirit"], 41: ["spirit", "earth", "dark"], 42: ["spirit", "light", "metal"],
    43: ["wood", "spirit", "light"], 44: ["dark", "fire", "beast"], 45: ["light", "spirit", "metal"],
    46: ["wood", "spirit", "beast"], 47: ["fire", "metal", "beast"], 48: ["dark", "light", "spirit"],
}


def _apply_maps():
    # 建专属 Boss 决战舞台（不进入普通推图 MAP_ORDER，id 9001..9017 防冲突）
    # 10 学派守护 Boss 在前 10 座，7 位阶世界 Boss 在后 7 座
    sch_keys = [b["key"] for b in VC.BOSS_SCHOOLS]
    wb_keys = [b["key"] for b in VC.WORLD_BOSSES]
    boss_seq = sch_keys + wb_keys
    for i, bkey in enumerate(boss_seq):
        arena_id = 9001 + i
        bm = C.MONSTER_MAP.get(bkey)
        if not bm:
            continue
        bg_key = f"map_boss_{(i % 15) + 1}"
        C.REGION_V3_MAP[arena_id] = {
            "id": arena_id, "map_key": bg_key, "name": bm["name"] + "·领域",
            "en_name": f"BOSS ARENA {i + 1}", "theme": "专属领主领域 · 生死决战",
            "rec_lv": max(12, (i + 1) * 9), "schools": [bm["school"]],
            "ranks": [bm["rank"]], "pool": [bkey], "boss": bkey,
            "shard_school": bm["school"], "desc": f"踏入【{bm['name']}】的专属领域，唯有击败真神本体方可离开！",
            "is_arena": True, "arena_mon": bkey,
        }

    # 33 张新地图 id 16..48
    for nm in VC.NEW_MAPS:
        rid = int(nm["id"])
        if rid in C.REGION_V3_MAP:
            continue
        name = nm["name"]
        rec_lv = 64 + (rid - 16) * 2
        schools = MAP_SCHOOL_THEMES.get(rid, ["fire", "water", "earth"])
        if rec_lv < 72:
            ranks = ["B", "A"]
        elif rec_lv < 88:
            ranks = ["A", "G"]
        elif rec_lv < 108:
            ranks = ["G", "S"]
        else:
            ranks = ["S", "X"]

        # 从全部怪物池里挑选与位阶、学派契合的怪物（保证足够候选）
        pool_cands = [m["key"] for m in C.MONSTERS_V3 if m["rank"] in ranks and m["school"] in schools and not m.get("is_world_boss")]
        if len(pool_cands) < 5:
            pool_cands = [m["key"] for m in C.MONSTERS_V3 if m["rank"] in ranks and not m.get("is_world_boss")]
        if len(pool_cands) < 5:
            pool_cands = [m["key"] for m in C.MONSTERS_V3 if not m.get("is_v4_boss")]
        pool = pool_cands[:8]

        # 领主 Boss：优先选该区域最高位阶的本学派守护 Boss 或高阶新怪/位阶 Boss
        boss_key = None
        for b in VC.BOSS_SCHOOLS:
            bm = C.MONSTER_MAP.get(b["key"])
            if bm and bm["school"] in schools and bm["rank"] in ranks:
                boss_key = b["key"]
                break
        if boss_key is None:
            # 选最高位阶的新怪 Boss（取 G/S/X 的新怪）
            high_new = [m["key"] for m in C.MONSTERS_V3 if m["rank"] == ranks[-1] and m["key"].startswith("monv_")]
            boss_key = high_new[rid % len(high_new)] if high_new else pool[0]

        r = {
            "id": rid, "map_key": f"map{rid}", "name": name,
            "en_name": f"REALM {rid - 15:02d}", "theme": f"{name} · 秘境",
            "rec_lv": rec_lv, "schools": schools, "ranks": ranks,
            "pool": pool, "boss": boss_key, "shard_school": schools[0],
            "desc": MAP_POEMS.get(rid, f"神秘壮美的{name}，强敌环伺。"),
        }
        C.REGIONS_V3.append(r)
        C.REGION_V3_MAP[rid] = r

    # 按推荐等级排序更新 MAP_ORDER（保留旧 15 顺序在前，新 33 张按 rec_lv 接后）
    new_ids = [rid for rid in range(16, 49) if rid in C.REGION_V3_MAP]
    for rid in new_ids:
        if rid not in C.MAP_ORDER:
            C.MAP_ORDER.append(rid)
    # 重建 REGION_V3_MAP 中普通区域（防外部有 stale 引用，这里原地修改已足够）


def _apply_items():
    global ITEM_41_EFFECTS
    ITEM_41_EFFECTS = _build_items()


def make_stats_v4(orig_stats_v3):
    """包装 player_stats_v3：叠加新增被动、新套装、神铸觉醒武器、形态加成、秘药永久属性。"""
    ench_key_cache = {}

    def stats_v4(st):
        ensure_state_v4(st)
        # 自动属性分配（属性条自动选择）：升级获得 stat_points 时按武器近战/远攻倾向分配
        if st.get("auto_alloc") and st.get("stat_points", 0) > 0:
            pts = int(st["stat_points"])
            w0 = C.WEAPON_MAP.get(st.get("equipped_weapon"), {})
            if w0.get("style") == "ranged":
                wa, wh, wd = 0.5, 0.3, 0.2
            else:
                wa, wh, wd = 0.45, 0.3, 0.25
            ba = max(1, int(round(pts * wa)))
            bh = max(1, int(round(pts * wh)))
            bd = max(0, pts - ba - bh)
            st["bonus_atk"] = st.get("bonus_atk", 0) + ba
            st["bonus_hp"] = st.get("bonus_hp", 0) + bh
            st["bonus_df"] = st.get("bonus_df", 0) + bd
            st["stat_points"] = 0
        # 同步武器觉醒外观标记（供 weapon_icon 使用）
        aw_set = set(st.get("weapon_awaken", []))
        for w in C.WEAPONS_V3:
            if w.get("v4"):
                w["awakened"] = (w["id"] in aw_set)

        res = orig_stats_v3(st)
        # 保证血蓝不低于当前基础（升级/换装后由界面自行回满）
        # 1) 新被动 idx 2..7
        delta = {}
        def add(k, v):
            if not v:
                return
            real_k = k
            if k not in res:
                if k == "ench" and "enchant" in res:
                    real_k = "enchant"
                elif k == "enchant" and "ench" in res:
                    real_k = "ench"
            if real_k in res and isinstance(res[real_k], (int, float)):
                delta[real_k] = delta.get(real_k, 0) + v

        pas = st.get("passives", {})
        for sk in SCHOOLS:
            pl = C.SCHOOLS_V3[sk]["passives"]
            for i in range(2, min(len(pl), 8)):
                lv = pas.get(f"{sk}_{i}", 0)
                if lv > 0:
                    add(pl[i]["stat"], pl[i]["val"] * lv)

        # 2) 新套装 3 件效果（旧 5 套已由原公式算过）
        set_counts = {}
        eq = st.get("equip", {})
        for slot in ("hat", "armor", "pants"):
            a = C.ARMOR_MAP.get(eq.get(slot))
            if a:
                set_counts[a["set"]] = set_counts.get(a["set"], 0) + 1
        for s_key, cnt in set_counts.items():
            if cnt >= 3 and s_key in C.ARMOR_SETS and C.ARMOR_SETS[s_key].get("stats"):
                for k, v in C.ARMOR_SETS[s_key]["stats"].items():
                    add(k, v)

        # 3) 神铸觉醒武器加成（基础武器属性已在原公式加过，这里加额外觉醒增幅）
        wpn = res.get("wpn") or C.WEAPON_MAP.get(st.get("equipped_weapon"))
        if wpn and wpn.get("id") in aw_set:
            add("atk", int(wpn.get("atk", 0) * 0.45))
            add("df", int(wpn.get("df", 0) * 0.35))
            add("crit", 7)
            add("crit_dmg", 28)
            add("lifesteal", 0.03)
            add("ench", int(wpn.get("ench", 0) * 0.4))
            add("regen", 25)

        # 4) 9 主角形态加成（形态进阶永久叠加）
        fid = max(1, min(9, int(st.get("hero_form", 1) or 1)))
        hf = HERO_FORM_V4[fid - 1]
        add("atk", hf["bonus_atk"])
        add("df", hf["bonus_df"])
        add("max_hp", hf["bonus_hp"])

        # 5) 背包秘药服用的永久强化
        ep = st.get("elixir_perma", {})
        add("max_hp", ep.get("hp", 0))
        add("atk", ep.get("atk", 0))
        add("df", ep.get("df", 0))
        add("crit", ep.get("crit", 0))
        add("speed", ep.get("speed", 0))

        # 学派神格二次强化（新增部分享受 20% 学派进化收益）
        for k, v in delta.items():
            if isinstance(res.get(k), float) or isinstance(v, float):
                res[k] = round(res[k] + v, 4)
            else:
                res[k] = int(res[k] + v)
        # 上限保护
        res["crit"] = min(88, res["crit"])
        res["crit_dmg"] = min(420, res["crit_dmg"])
        res["lifesteal"] = min(0.45, round(res.get("lifesteal", 0), 4))
        res["max_hp"] = max(50, int(res["max_hp"]))
        res["atk"] = max(1, int(res["atk"]))
        res["df"] = max(0, int(res["df"]))
        return res

    return stats_v4


def apply(g):
    if getattr(g, "_v4_content_applied", False):
        return
    g._v4_content_applied = True

    mkeys = load_manifest_keys()
    _apply_skills(mkeys)
    # 对全部 10 系 400 技统一写入差异化 AI VFX 图键（idx 0..39 全覆�盖，相邻不撞图）
    for _sk in SCHOOLS:
        _sinfo = C.SCHOOLS_V3[_sk]
        for _i, _skd in enumerate(_sinfo["skills"][:40]):
            _k1, _k2 = _vfx_pair(mkeys, _sk, _sinfo, _i)
            _skd.setdefault("fx", {})["_vfx_img"] = _k1
            _skd["fx"]["_vfx_img2"] = _k2
    _apply_passives()
    _apply_weapons()
    _apply_armor()
    _apply_skins()
    _apply_forms(g)
    _apply_pets()
    _apply_mounts()
    _apply_monsters()
    _apply_maps()
    _apply_items()

    # 修复受击闪白键支持 boss_sch_/wboss_ 前缀
    import v3_battle

    def mon_flash_key_v4(mon_key, kind="wht"):
        return f"{mon_key}_{kind}" if str(mon_key).startswith(("mon_", "monv_", "boss_sch_", "wboss_")) else f"{mon_key}_{kind}"

    C.mon_flash_key = mon_flash_key_v4
    if hasattr(v3_battle, "mon_flash_key"):
        v3_battle.mon_flash_key = mon_flash_key_v4
    if hasattr(v3_battle.BattleMixin, "mon_flash_key"):
        v3_battle.BattleMixin.mon_flash_key = staticmethod(mon_flash_key_v4)

    # 包装武器图标：觉醒武器返回觉醒发光形态键
    orig_weapon_icon = C.weapon_icon

    def weapon_icon_v4(w, size="lg"):
        icon_base = w.get("icon", "")
        if icon_base.startswith("wpn4_") and (w.get("awakened") or icon_base.endswith("_aw")):
            base = icon_base if icon_base.endswith("_aw") else icon_base + "_aw"
            if size == "lg" and (base + "_lg") in mkeys:
                return base + "_lg"
            if base in mkeys:
                return base
            return base + "_lg"
        return orig_weapon_icon(w, size)

    C.weapon_icon = weapon_icon_v4
    if hasattr(g, "weapon_icon"):
        g.weapon_icon = weapon_icon_v4

    # 包装统一属性公式并绑定到所有引用点
    stats_v4 = make_stats_v4(C.player_stats_v3)
    C.player_stats_v3 = stats_v4
    g.player_stats = stats_v4
    if hasattr(g, "player_stats_v3"):
        g.player_stats_v3 = stats_v4

    # 包装 ensure_v3_state 使老调用点也补全 V4 字段
    orig_ensure_v3 = C.ensure_v3_state

    def ensure_v3_state_v4(st):
        orig_ensure_v3(st)
        return ensure_state_v4(st)

    C.ensure_v3_state = ensure_v3_state_v4
    if hasattr(g, "ensure_v3_state"):
        g.ensure_v3_state = ensure_v3_state_v4

    # 刷新 V3 state 清洗器（v3_patch 用 _clean_st_v3 清洗读档数据）
    if hasattr(g, "_clean_st_v3"):
        pass

    g.ITEM_41_V4 = ITEM_41_EFFECTS
    g.HERO_FORM_V4 = HERO_FORM_V4
