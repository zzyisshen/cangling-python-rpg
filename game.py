# -*- coding: utf-8 -*-
"""
Python 二级通关勇者（game.py）
====================================================
一个只用 Python 标准库编写的控制台游戏 + 计算机二级备考工具：
1. 闯关打怪：答对题触发暴击、连击回血，经验升级、商店买装备、战绩结算。
2. 海量题库：程序化生成 10000 道不重复选择题，标准答案由 Python 真实运行得出。
3. 专项刷题、错题本（自动保存）、全真选择题模拟考（10 公共基础 + 30 Python）。
4. 编程上机实操：15 道二级高频编程题，自动调用 Python 解释器限时判题。

运行方式：
    python game.py                 进入游戏主菜单
    python game.py --build-bank    直接生成 10000 道题库文件 question_bank.json
    python game.py --self-test     运行题库与核心逻辑自检
"""

import contextlib
import io
import json
import os
import random
import runpy
import subprocess
import sys
import tempfile
import time

# 所有数据文件都放在 game.py 所在目录，方便查找
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BANK_FILE = os.path.join(BASE_DIR, "question_bank.json")
WRONG_FILE = os.path.join(BASE_DIR, "wrong_book.json")
PRACTICE_DIR = os.path.join(BASE_DIR, "coding_practice")

# 只用 GBK/UTF-8 都能显示的中文符号，避免 Windows 老终端打印 emoji 报错
LINE = "=" * 62
SUBLINE = "-" * 62

CATEGORIES = [
    "公共基础知识",
    "基础语法与运算",
    "字符串",
    "列表与元组",
    "字典与集合",
    "流程控制与函数",
    "文件异常与面向对象",
]


def clear_screen():
    """清屏（Windows 用 cls，macOS/Linux 用 clear；非交互环境忽略失败）。"""
    if not sys.stdout.isatty():
        return
    os.system("cls" if os.name == "nt" else "clear")


def pause():
    """暂停一下，等玩家看完屏幕后按回车。"""
    try:
        input("\n（按回车继续）")
    except EOFError:
        pass


def read_choice(prompt, valid_choices):
    """读取用户输入，只接受 valid_choices 里的选项；输错提示重输，不崩溃。"""
    while True:
        try:
            text = input(prompt).strip().upper()
        except EOFError:
            return valid_choices[0]
        if text in valid_choices:
            return text
        print("  输入无效，请输入：" + " / ".join(valid_choices))


def read_int(prompt, min_value, max_value, default=None):
    """读取指定范围内的整数；直接回车可使用默认值（若提供）。"""
    while True:
        try:
            raw = input(prompt).strip()
        except EOFError:
            return default if default is not None else min_value
        if raw == "" and default is not None:
            return default
        try:
            num = int(raw)
        except ValueError:
            print("  请输入数字！")
            continue
        if min_value <= num <= max_value:
            return num
        print("  数字超出范围，请输入 {} 到 {} 之间的整数。".format(min_value, max_value))


# ---------------------------------------------------------------------------
# 一、安全片段运行器：让 Python 自己算出正确答案，杜绝人工算错题
# ---------------------------------------------------------------------------

# 只开放安全的内置函数：我们的生成器只运行自己拼出来的短代码，不开放文件/系统接口
SAFE_BUILTINS = {
    "print": print, "len": len, "range": range, "sum": sum, "max": max, "min": min,
    "abs": abs, "int": int, "str": str, "float": float, "bool": bool, "list": list,
    "tuple": tuple, "dict": dict, "set": set, "sorted": sorted, "reversed": reversed,
    "enumerate": enumerate, "zip": zip, "ord": ord, "chr": chr, "round": round,
    "type": type, "all": all, "any": any, "map": map, "filter": filter, "pow": pow,
}


def run_print(code):
    """在受限命名空间里执行代码并捕获屏幕输出（标准答案来源）。"""
    namespace = {"__builtins__": SAFE_BUILTINS}
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exec(code, namespace, namespace)
    except Exception:
        return None
    return buffer.getvalue().strip()


def eval_expr(expr, pre_code=""):
    """执行 print(expr) 并返回打印出来的字符串，失败返回 None。"""
    code = pre_code + "\nprint(" + expr + ")\n"
    return run_print(code)


def make_q(category, point, difficulty, stem, correct, wrongs, explanation, rng):
    """
    组装一道四选一单选题：
    - 自动去掉与正确答案重复或彼此重复的干扰项，凑不够 3 个干扰项就放弃本次样本
    - 随机打乱 A/B/C/D 选项顺序，避免正确答案总在 A
    """
    if correct is None:
        return None
    correct = str(correct)
    unique_wrongs = []
    for item in wrongs:
        if item is None:
            continue
        text = str(item)
        if text != correct and text not in unique_wrongs:
            unique_wrongs.append(text)
    if len(unique_wrongs) < 3:
        return None
    chosen = rng.sample(unique_wrongs[:12], 3)
    options = [correct] + chosen
    rng.shuffle(options)
    answer_letter = "ABCD"[options.index(correct)]
    return {
        "category": category,
        "difficulty": difficulty,
        "knowledge_point": point,
        "type": "选择题",
        "question": stem,
        "options": options,
        "answer": answer_letter,
        "explanation": explanation,
    }


def q_from_exprs(rng, category, point, difficulty, stem, pre_code, target_expr,
                 wrong_exprs, explanation):
    """通过真实运行目标表达式和干扰项表达式来出题（答案与运行结果 100% 一致）。"""
    correct = eval_expr(target_expr, pre_code)
    wrongs = [eval_expr(e, pre_code) for e in wrong_exprs]
    return make_q(category, point, difficulty, stem, correct, wrongs, explanation, rng)


def num_wrongs(correct_int, offsets=(-3, -2, -1, 1, 2, 3, 4, -4)):
    """给数值答案生成一批 nearby 的干扰数字（作为补充干扰项）。"""
    if correct_int is None:
        return []
    return [str(correct_int + off) for off in offsets]


# ---------------------------------------------------------------------------
# 二、程序化题目生成器（48 个模板，参数组合空间远大于 10000）
# ---------------------------------------------------------------------------

WORDS = [
    "apple", "banana", "orange", "python", "cherry", "grape", "lemon", "mango",
    "peach", "plum", "student", "teacher", "computer", "keyboard", "monitor",
    "window", "wonder", "mountain", "river", "forest", "castle", "bridge",
    "garden", "flower", "spring", "summer", "autumn", "winter", "planet", "galaxy",
    "program", "function", "variable", "integer", "string", "turtle", "penguin",
    "dolphin", "rabbit", "tiger", "elephant", "giraffe", "kangaroo", "library",
    "notebook", "backpack", "umbrella", "bottle", "mirror", "picture", "music",
]


def gen_arith(rng):
    a, b, c = rng.randint(2, 35), rng.randint(2, 20), rng.randint(2, 15)
    kind = rng.randrange(4)
    if kind == 0:
        expr = "{} + {} * {}".format(a, b, c)
        expl = "先乘后加：{} * {} = {}，再加 {} 得 {}。".format(b, c, b * c, a, a + b * c)
        wrong_exprs = ["({} + {}) * {}".format(a, b, c), "{} * {} + {}".format(a, b, c), "{} + {} + {}".format(a, b, c)]
    elif kind == 1:
        expr = "({} + {}) // {}".format(a, b, c)
        expl = "// 是整除（向下取整）：({}+{})//{} = {}//{} = {}。".format(a, b, c, a + b, c, (a + b) // c)
        wrong_exprs = ["{} + {} // {}".format(a, b, c), "({} + {}) % {}".format(a, b, c), "({} - {}) // {}".format(a + b, b, c)]
    elif kind == 2:
        d = max(2, a % 7 + 2)
        expr = "{} * {} - {} % {}".format(a, b, c, d)
        val = a * b - c % d
        expl = "优先级 * 与 % 高于 -：先算乘法 {}*{}={} 和取余 {}%{}={}，再相减得 {}。".format(a, b, a * b, c, d, c % d, val)
        wrong_exprs = ["({} - {}) * {}".format(a, b, c), "{} * {} + {} % {}".format(a, b, c, d)]
    else:
        expr = "({} - {}) * {} + {}".format(a + c, c, b, a)
        expl = "括号优先算 ({})-({})={}，再乘 {}，最后加 {}。".format(a + c, c, a, b, a)
        wrong_exprs = ["{} - {} * {} + {}".format(a + c, c, b, a), "({} + {}) * {} + {}".format(a, c, b, a)]
    return q_from_exprs(rng, "基础语法与运算", "运算符优先级与算术表达式", 1,
                        "表达式 {} 的计算结果是：".format(expr), "", expr, wrong_exprs, expl)


def gen_floor_mod(rng):
    a = rng.choice([x for x in range(-49, 50) if x != 0])
    b = rng.choice([x for x in range(-11, 12) if x != 0])
    expr = rng.choice(["{} // {}".format(a, b), "{} % {}".format(a, b)])
    correct = eval_expr(expr)
    val = int(correct)
    wrongs = num_wrongs(val, (-2, -1, 1, 2, 3, -3)) + [str(int(a / b)), str(-val)]
    expl = ("Python 的 // 是向下取整（向负无穷方向取整），例如 -7//2 = -4；"
            "% 的余数符号与除数相同。本题 {} = {}。").format(expr, correct)
    return make_q("基础语法与运算", "整除//与取余%（含负数）", 2,
                  "表达式 {} 的值是：".format(expr), correct, wrongs, expl, rng)


def gen_pow_priority(rng):
    a = rng.randint(2, 5)
    b = rng.randint(2, 4)
    expr = rng.choice([
        "2 ** 3 ** {}".format(b),
        "-{} ** {}".format(a, b),
        "(-{}) ** {}".format(a, b),
        "{} * {} ** 2".format(a, b),
        "({} + {}) ** 2 % {}".format(a, b, a + 5),
    ])
    correct = eval_expr(expr)
    val = int(correct)
    wrongs = num_wrongs(val, (-2, -1, 1, 2, 4, -4, 8)) + [str(a * b), str((-a) ** b)]
    expl = "幂运算 ** 优先级高于左侧正负号（-a**b = -(a**b)），且幂运算从右向左结合（a**b**c = a**(b**c)）。"
    return make_q("基础语法与运算", "幂运算**与优先级", 2,
                  "表达式 {} 的值是：".format(expr), correct, wrongs, expl, rng)


def gen_logic_value(rng):
    a, b, c = rng.randint(-5, 12), rng.randint(1, 12), rng.randint(1, 10)
    expr = rng.choice([
        "{} and {}".format(a, b), "{} or {}".format(a, b),
        "({} > {}) and ({} < {})".format(a, b, b, c + 6),
        "{} or {} and {}".format(a, b, c),
        "(not ({} < {})) and {}".format(a, b, c),
        "bool({})".format(a - b),
        "not ({} == {})".format(a, b),
    ])
    wrong_exprs = ["True", "False", "{} and {}".format(b, a), "{} or {}".format(b, a), "not ({})".format(a)]
    return q_from_exprs(
        rng, "基础语法与运算", "逻辑运算与短路返回值", 2,
        "表达式 {} 的值是：".format(expr), "", expr, wrong_exprs,
        "注意：and/or 返回的是操作数本身而非一定是 True/False（如 0 or 5 结果为 5）；"
        "and 有假取假、全真取最后一个值，or 有真取真。本题为 {}。".format(eval_expr(expr)),
    )


def gen_type_cast(rng):
    a, b = rng.randint(1, 99), rng.randint(1, 99)
    f = round(rng.uniform(1.1, 9.9), 2)
    expr = rng.choice([
        "int('{}') + int('{}')".format(a, b),
        "'{}' + '{}'".format(a, b),
        "int({}) + 1".format(f),
        "float('{}') / {}".format(a, b),
        "str({}) * 3".format(b % 5 + 2),
        "type({})".format(rng.choice([str(a), repr(f), "'abc'", "True", "[1]"])),
        "round({}.5)".format(rng.randint(1, 10)),
    ])
    return q_from_exprs(
        rng, "基础语法与运算", "类型转换与round", 2,
        "表达式 {} 的结果（屏幕输出形式）是：".format(expr), "", expr,
        ["'{}'".format(a + b), str(a + b), str(a) + str(b), "int", "float", "<class 'int'>",
         "<class 'str'>", "<class 'float'>", "<class 'bool'>"] + num_wrongs(a + b),
        "int('12') 转成整数，'12'+'34' 是字符串拼接；int(小数) 直接截断小数部分；"
        "round(x.5) 遵循「四舍六入五成双」。type() 输出形如 <class 'int'>。",
    )


def gen_aug_assign(rng):
    a = rng.randint(10, 80)
    b = rng.randint(2, 9)
    op = rng.choice(["+=", "-=", "*=", "//=", "%="])
    correct = run_print("x = {}\nx {} {}\nprint(x)".format(a, op, b))
    val = int(correct)
    stem = "执行以下代码后，x 的值是：\n    x = {}\n    x {} {}".format(a, op, b)
    return make_q("基础语法与运算", "复合赋值运算符", 1, stem, correct,
                  num_wrongs(val, (-1, 1, -2, 2, 3, -3)) + [str(a + b), str(a * b)],
                  "{} 等价于 x = x {} {}，即计算后重新赋给变量 x。".format(op, op, b), rng)


def gen_base_convert(rng):
    n = rng.randint(15, 2048)
    kind = rng.randrange(4)
    if kind == 0:
        expr = "bin({})".format(n)
        stem = "十进制数 {} 用 bin() 转换后的结果是：".format(n)
        wrongs = ["0o{:o}".format(n), "0x{:x}".format(n), format(n, "b"), "0b" + format(n + 1, "b")]
        expl = "bin(n) 返回带 '0b' 前缀的二进制字符串；注意 0b101 是字符串写法而整数 0b101 是字面量。"
    elif kind == 1:
        expr = "hex({})".format(n)
        stem = "十进制数 {} 用 hex() 转换后的结果是：".format(n)
        wrongs = ["0b{:b}".format(n), "0o{:o}".format(n), format(n, "x"), "0o{:x}".format(n)]
        expl = "hex(n) 返回小写、带 '0x' 前缀的十六进制字符串。"
    elif kind == 2:
        bin_str = format(n, "b")
        expr = "int('{}', 2)".format(bin_str)
        stem = "表达式 {} 的值是：".format(expr)
        wrongs = [str(n + 2), str(n - 2), str(int(bin_str)), "0b" + bin_str]
        expl = "int(字符串, 进制) 按指定进制解析字符串，第二个参数 2 表示二进制。"
    else:
        v1, v2 = rng.randint(10, 99), rng.randint(10, 99)
        expr = "0o{:o} + 0x{:x}".format(v1, v2)
        stem = "表达式 {} 的值是：".format(expr)
        wrongs = num_wrongs(int(eval_expr(expr)), (-1, 1, -2, 2, 4, -4, 8))
        expl = "0o 开头是八进制字面量，0x 开头是十六进制字面量，它们会直接按整数值参与运算。"
    return make_q("基础语法与运算", "进制与进制转换", 2, stem, eval_expr(expr), wrongs, expl, rng)


def gen_ascii(rng):
    ch = rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz")
    delta = rng.randint(-5, 5)
    if rng.random() < 0.5:
        expr = "chr(ord('{}') + ({}))".format(ch, delta)
        wrong_exprs = ["chr(ord('{}'))".format(ch), "ord('{}') + ({})".format(ch, delta), "ord('{}')".format(ch)]
        expl = "ord 把字符转编码整数，chr 把编码整数转回字符；大写 A=65，小写 a=97，相邻字母相差 1。"
    else:
        ch2 = chr(ord(ch) + delta) if 33 < ord(ch) + delta < 126 else "z"
        expr = "ord('{}') - ord('{}')".format(ch, ch2)
        wrong_exprs = ["ord('{}')".format(ch), "ord('{}') + ord('{}')".format(ch, ch2)]
        expl = "ord 返回字符编码整数，相减可得两个字符在编码表上的距离（对应大小写字母相差 32）。"
    wrongs = [eval_expr(e) for e in wrong_exprs] + [str(ord(ch) + d) for d in range(-8, 9)]
    return make_q("基础语法与运算", "ord与chr字符编码", 2,
                  "表达式 {} 的值是：".format(expr), eval_expr(expr), wrongs, expl, rng)


def gen_str_index(rng):
    s = rng.choice(WORDS) + str(rng.randint(10, 99))
    i = rng.randint(-len(s), len(s) - 1)
    wrong_exprs = ["s[0]", "s[-1]", "s[1]", "s[-2]"]
    return q_from_exprs(
        rng, "字符串", "字符串正/负索引", 1,
        "字符串 s = '{}'，则 s[{}] 的值是：".format(s, i),
        "s = " + repr(s), "s[{}]".format(i), wrong_exprs,
        "正索引从 0 开始，负索引从末尾 -1 开始。索引超出范围会报 IndexError，但本题索引合法。",
    )


def gen_str_slice(rng):
    s = rng.choice(WORDS) + rng.choice(["", "123", "_py"])
    n = len(s)
    mode = rng.randrange(5)
    if mode == 0:
        a = rng.randint(0, n - 2)
        b = rng.randint(a + 1, n)
        expr = "s[{}:{}]".format(a, b)
    elif mode == 1:
        expr = "s[{}:]".format(rng.randint(0, n - 1))
    elif mode == 2:
        expr = "s[:{}]".format(rng.randint(1, n - 1))
    elif mode == 3:
        expr = "s[::{}]".format(rng.choice([2, 3]))
    else:
        expr = rng.choice(["s[::-1]", "s[-3:]", "s[-4:-1]", "s[1::2]"])
    return q_from_exprs(
        rng, "字符串", "字符串切片", 1,
        "已知 s = '{}'，执行 print({}) 的输出是：".format(s, expr),
        "s = " + repr(s), expr,
        ["s[::-1]", "s[1:]", "s[:3]", "s[0:2]", "s[-2:]", "s[1:-1]", "s[::2]"],
        "切片规则是「左闭右开」：包含起点、不包含终点；步长 -1 表示从右往左取。切片不会修改原字符串。",
    )


def gen_str_case(rng):
    w1, w2 = rng.choice(WORDS), rng.choice(WORDS)
    s = "{}{}".format(w1.capitalize(), w2.capitalize()) if rng.random() < 0.4 else "{} {}".format(w1, w2)
    if rng.random() < 0.3:
        s = s.upper()
    method = rng.choice(["upper()", "lower()", "title()", "capitalize()", "swapcase()"])
    expr = "s." + method
    return q_from_exprs(
        rng, "字符串", "字符串大小写方法", 1,
        "字符串 s = '{}'，调用 s.{} 的返回值是：".format(s, method),
        "s = " + repr(s), expr,
        ["s.upper()", "s.lower()", "s.title()", "s.capitalize()", "s.swapcase()"],
        "upper 全大写、lower 全小写、title 每个单词首字母大写、capitalize 仅整个字符串首字母大写、swapcase 大小写互换；原字符串不变。",
    )


def gen_str_replace(rng):
    base = rng.choice(["ab", "xy", "na", "py"])
    s = base * rng.randint(3, 6) + rng.choice(["c", "z", "ba"])
    new = rng.choice(["X", "_", "OK", "0"])
    count_part = rng.choice(["", ", {}".format(rng.randint(1, 3))])
    expr = "s.replace('{}', '{}'{})".format(base, new, count_part)
    return q_from_exprs(
        rng, "字符串", "replace替换与count参数", 2,
        "字符串 s = '{}'，执行 print({}) 的输出是：".format(s, expr),
        "s = " + repr(s), expr,
        ["s.replace('{}', '{}')".format(base, new), "s", "s.replace('{}', '{}', 0)".format(base, new)],
        "replace 默认替换所有匹配子串；第三个参数 count 指定最多替换次数（从左边开始）。返回新字符串。",
    )


def gen_str_split(rng):
    sep = rng.choice([",", "-", " "])
    parts = [rng.choice(["a", "bb", "py", "3", "tom", ""]) for _ in range(rng.randint(3, 6))]
    s = sep.join(parts)
    expr = rng.choice([
        "len(s.split('{}'))".format(sep),
        "s.split('{}')".format(sep),
        "'*'.join(s.split('{}'))".format(sep),
        "s.split()",
    ])
    return q_from_exprs(
        rng, "字符串", "split与join", 2,
        "已知 s = {}，执行 print({}) 的输出是：".format(repr(s), expr),
        "s = " + repr(s), expr,
        ["s.split()", "len(s.split())", "'-'.join(s.split('{}'))".format(sep), s.replace(sep, "|"), str(len(s.split(sep)) + 1)],
        "split(指定分隔符) 会保留连续分隔符产生的空字符串；而 split() 不传参数时会按任意空白切分并忽略空段。join 把列表拼成字符串。",
    )


def gen_str_find(rng):
    s = rng.choice(WORDS) + rng.choice(WORDS[:15])
    sub = s[rng.randint(0, max(0, len(s) - 3)):][:3] if rng.random() < 0.6 else rng.choice(["zz", "q", "aa"])
    expr = rng.choice(["s.find({})".format(repr(sub)), "s.count({})".format(repr(sub)),
                       "s.startswith({})".format(repr(sub))])
    return q_from_exprs(
        rng, "字符串", "find/count/startswith", 1,
        "已知 s = '{}'，执行 print({}) 的输出是：".format(s, expr),
        "s = " + repr(s), expr,
        ["s.rfind({})".format(repr(sub)), str(s.find(sub) + 1), str(len(s)), "0", "1", "-1", "True", "False"],
        "find 返回第一次出现的位置（下标从 0 开始），找不到返回 -1（不是 0）；count 统计不重叠出现次数。",
    )


def gen_str_format(rng):
    x = rng.randint(1, 50)
    y = round(rng.choice([2.345, 3.14159, 5.678, 12.5, 7.0]) + x / 10.0, 3)
    pre = "x = {}\ny = {}".format(x, y)
    expr = rng.choice([
        'f"值={x}"',
        '"{}-{}".format(x, x + 3)',
        'f"{y:.1f}"',
        'f"{x:04d}"',
        '"%d:%s" % (x, str(x))',
        '"{0}*{0}={1}".format(x, x * x)',
    ])
    return q_from_exprs(
        rng, "字符串", "f-string与字符串格式化", 2,
        "已知 x = {}，y = {}，执行 print({}) 的输出是：".format(x, y, expr),
        pre, expr,
        ["str(x)", "str(y)", "{:.2f}".format(y), "{}-{}".format(x, x + 3), "0" + str(x), f"{x:03d}", str(x * x)],
        "f-string 在字符串前加 f，花括号内写表达式；{y:.1f} 保留一位小数，{x:04d} 整数宽度不足 4 位前面补 0。",
    )


def gen_str_repeat_in(rng):
    s = rng.choice(["ab", "xy", "py", "ha", "go"])
    k = rng.randint(2, 5)
    sub = s if rng.random() < 0.6 else rng.choice(["z", "b", "ab"])
    expr = rng.choice(["len('{}' * {})".format(s, k), "'{}' in '{}'".format(sub, s),
                       "'{}' * {}".format(s, k)])
    return q_from_exprs(
        rng, "字符串", "字符串乘法、len与in", 1,
        "表达式 {} 的值是：".format(expr), "", expr,
        [str(len(s) + k), str(len(s) * (k - 1)), "True", "False"],
        "字符串 * k 表示重复 k 次拼接；len 求总字符数；in 判断子串是否存在（区分大小写）。",
    )


def rand_list(rng, n=None, lo=1, hi=40):
    n = n or rng.randint(5, 8)
    return [rng.randint(lo, hi) for _ in range(n)]


def gen_list_slice(rng):
    lst = rand_list(rng, rng.randint(5, 8))
    a = rng.randint(-3, 2)
    b = rng.randint(3, len(lst))
    expr = rng.choice(["lst[{}:{}]".format(a, b), "lst[::-1]", "lst[{}]".format(rng.randint(-len(lst), len(lst) - 1)), "lst[::2]"])
    return q_from_exprs(
        rng, "列表与元组", "列表索引与切片", 1,
        "已知列表 lst = {}，print({}) 的输出是：".format(lst, expr),
        "lst = " + repr(lst), expr,
        ["lst[::-1]", "lst[1:]", "lst[:3]", "lst[-2:]", "lst[0:2]"],
        "列表切片同样遵循「左闭右开」，支持负索引；print(列表) 会带方括号输出。",
    )


def gen_append_extend(rng):
    a = rand_list(rng, 3, 1, 20)
    b = rand_list(rng, 2, 21, 40)
    is_append = rng.random() < 0.5
    body = "lst.append([{}, {}])".format(b[0], b[1]) if is_append else "lst.extend([{}, {}])".format(b[0], b[1])
    correct = run_print("lst = {}\n{}\nprint(lst)".format(a, body))
    wrongs = [str(a + [b[0], b[1]]), str(a + b), str(a + [[b[0], b[1]]]), "None"]
    stem = "执行以下代码后，屏幕输出是：\n    lst = {}\n    {}".format(a, body)
    expl = ("append(x) 把 x 当作一个整体追加（列表嵌套，长度只加 1）；"
            "extend(可迭代对象) 是把里面的元素逐个加进来（长度加 2）。本题输出 {}。").format(correct)
    return make_q("列表与元组", "append与extend区别", 2, stem, correct, wrongs, expl, rng)


def gen_insert_pop(rng):
    lst = rand_list(rng, rng.randint(4, 6), 10, 60)
    i = rng.randint(0, len(lst))
    val = rng.randint(70, 99)
    j = rng.randint(0, len(lst))
    code = "lst = {}\nlst.insert({}, {})\nx = lst.pop({})\nprint(lst, x)".format(lst, i, val, j)
    correct = run_print(code)
    wrongs = []
    t = lst[:]
    if j < len(t):
        px = t.pop(j)
        wrongs.append("{} {}".format(t, px))
    t2 = lst[:]
    t2.insert(i, val)
    last_p = t2.pop()
    wrongs.append("{} {}".format(t2, last_p))
    t3 = lst[:]
    t3.insert(i, val)
    t3.pop(i)
    wrongs.append("{} {}".format(t3, lst[i] if i < len(lst) else val))
    expl = "insert(i, x) 把 x 插到下标 i 的位置（原位置及后面的元素后移）；pop(i) 删除并返回下标 i 的元素。"
    return make_q("列表与元组", "insert与pop", 2,
                  "执行以下代码后，屏幕输出是：\n    lst = {}\n    lst.insert({}, {})\n    x = lst.pop({})\n    print(lst, x)".format(lst, i, val, j),
                  correct, wrongs, expl, rng)


def gen_list_remove(rng):
    while True:
        lst = [rng.randint(1, 5) for _ in range(6)]
        target = rng.randint(1, 5)
        if target in lst:
            break
    correct = run_print("lst = {}\nlst.remove({})\nprint(lst)".format(lst, target))
    lst_all = [x for x in lst if x != target]
    rev = lst[::-1]
    rev.remove(target)
    wrongs = [str(lst_all), "None", str(rev), str(lst[1:])]
    expl = "remove(x) 只删除列表中第一个值为 x 的元素（不会删光所有同名元素），且返回 None；若 x 不存在会报 ValueError。"
    return make_q("列表与元组", "remove删除第一个匹配值", 2,
                  "执行以下代码后，lst 的值是：\n    lst = {}\n    lst.remove({})".format(lst, target),
                  correct, wrongs, expl, rng)


def gen_list_sort(rng):
    lst = rand_list(rng, rng.randint(5, 7), 1, 50)
    if rng.random() < 0.5:
        code = "lst = {}\nnew_lst = sorted(lst)\nprint(lst)".format(lst)
        correct = run_print(code)
        stem = "执行以下代码后，屏幕输出是：\n    lst = {}\n    new_lst = sorted(lst)\n    print(lst)".format(lst)
        wrongs = [str(sorted(lst)), str(sorted(lst, reverse=True)), "None"]
        expl = "sorted(lst) 生成一个排好序的新列表，不修改原列表 lst；sort() 才会原地修改列表。这里 print(lst) 打印的是原列表。"
        return make_q("列表与元组", "sorted与sort区别", 2, stem, correct, wrongs, expl, rng)
    rev = rng.choice(["True", "False"])
    code = "lst = {}\nresult = sorted(lst, reverse={})\nprint(result, lst)".format(lst, rev)
    correct = run_print(code)
    wrongs = [str(sorted(lst, reverse=(rev == "False"))), str(lst), str(lst[::-1]), "None"]
    expl = "sorted(lst, reverse=True/False) 返回新列表（reverse=True 降序），原列表 lst 保持不变，所以打印原列表时顺序未变。"
    return make_q("列表与元组", "sorted返回新列表", 2,
                  "执行以下代码后，屏幕输出是：\n    lst = {}\n    result = sorted(lst, reverse={})\n    print(result, lst)".format(lst, rev),
                  correct, wrongs, expl, rng)


def gen_nested_list(rng):
    rows, cols = rng.randint(2, 3), rng.randint(2, 4)
    m = [[rng.randint(1, 30) for _ in range(cols)] for _ in range(rows)]
    i, j = rng.randrange(rows), rng.randrange(cols)
    expr = rng.choice(["m[{}][{}]".format(i, j), "sum(m[{}])".format(i), "len(m)", "len(m[0])"])
    return q_from_exprs(
        rng, "列表与元组", "二维列表与嵌套索引", 2,
        "已知二维列表 m = {}，表达式 {} 的值是：".format(m, expr),
        "m = " + repr(m), expr,
        ["m[{}][{}]".format(j % rows, i % cols), "sum(m[0])", "sum(m[-1])", "len(m)", "len(m[0])"],
        "m[i] 先取第 i 行子列表，m[i][j] 再取该行第 j 个元素；len(m) 是行数，len(m[0]) 是第 0 行的列数。",
    )


def gen_list_mul_concat(rng):
    a, b, c = rng.randint(1, 9), rng.randint(10, 19), rng.randint(20, 29)
    k = rng.randint(2, 4)
    expr = rng.choice(["[{}, {}] * {} + [{}]".format(a, b, k, c), "([{}] + [{}]) * {}".format(a, b, k)])
    wrong_exprs = ["[{}, {}] * {}".format(a, b, k), "[{}] * {} + [{}]".format(a, k, c), "[{}, {} + {}]".format(a, b, c)]
    return q_from_exprs(
        rng, "列表与元组", "列表拼接+与重复*", 1,
        "表达式 {} 的值是：".format(expr), "", expr, wrong_exprs,
        "列表 + 表示首尾拼接成新列表；列表 * k 表示把整段列表重复 k 次。注意运算顺序：* 优先于 +。",
    )


def gen_list_comp(rng):
    a, b = rng.randint(1, 5), rng.randint(10, 25)
    m = rng.choice([2, 3, 4])
    k = rng.choice([2, 3])
    expr = "[x * {} for x in range({}, {}) if x % {} == 0]".format(k, a, b, m)
    return q_from_exprs(
        rng, "列表与元组", "列表推导式", 2,
        "表达式 {} 的值是：".format(expr), "", expr,
        ["[x * {} for x in range({}, {}) if x % {} != 0]".format(k, a, b, m),
         "[x + {} for x in range({}, {}) if x % {} == 0]".format(k, a, b, m),
         "[x * {} for x in range({}, {})]".format(k, a, b)],
        "列表推导式 [表达式 for 变量 in 序列 if 条件]：先取序列元素，满足 if 条件的才代入左边表达式生成新列表。",
    )


def gen_tuple_ops(rng):
    a, b = rng.randint(1, 50), rng.randint(60, 99)
    mode = rng.randrange(4)
    if mode == 0:
        return make_q("列表与元组", "元组解包交换", 2,
                      "执行 a, b = {}, {} 后执行 a, b = b, a，此时 (a, b) 的值是：".format(a, b),
                      "({}, {})".format(b, a), ["({}, {})".format(a, b), "[{}, {}]".format(b, a), "None"],
                      "a, b = b, a 是 Python 经典的元组打包解包交换写法，先把 (b, a) 打包再分别解包给 a 和 b。", rng)
    if mode == 1:
        expr = "( {}, {} )".format(b, a)
    elif mode == 2:
        expr = "len(({},))".format(a)
    else:
        expr = "({},) + ({}, {})".format(a, b, a)
    return q_from_exprs(
        rng, "列表与元组", "元组定义与运算", 2,
        "表达式 {} 的值是：".format(expr), "", expr,
        ["({}, {})".format(a, b), "[{}, {}]".format(a, b), "({},)".format(a), str(a + b), str(a * b)],
        "单元素元组必须写成 (x,)（只写 (x) 只是加了括号的整数）；元组支持 + 拼接，但一旦创建元素不可修改。",
    )


def rand_dict(rng, n=None):
    keys = rng.sample("abcdefgh", n or rng.randint(3, 5))
    return {k: rng.randint(10, 99) for k in keys}


def gen_dict_get(rng):
    d = rand_dict(rng)
    present = rng.choice(list(d.keys()))
    missing = rng.choice([c for c in "xyz" if c not in d])
    default = rng.randint(100, 999)
    expr = rng.choice([
        "d.get('{}', {})".format(missing, default),
        "d.get('{}', {})".format(present, default),
        "d['{}']".format(present),
        "len(d)",
    ])
    return q_from_exprs(
        rng, "字典与集合", "字典取值与get默认值", 2,
        "已知字典 d = {}，表达式 {} 的值是：".format(d, expr),
        "d = " + repr(d), expr,
        ["None", "0", str(default), str(d[present]), str(len(d)), str(len(d) + 1)] + [str(v) for v in d.values()],
        "d.get(键, 默认值)：键存在则返回对应值，不存在则返回默认值（默认不写第二个参数时返回 None），不会报错。",
    )


def gen_dict_update(rng):
    d = rand_dict(rng, 4)
    exist_key = rng.choice(list(d.keys()))
    new_val = rng.randint(200, 300)
    new_key = rng.choice([c for c in "xyz" if c not in d])
    key = exist_key if rng.random() < 0.5 else new_key
    code = "d = {}\nd[{}] = {}\nprint(len(d), d[{}])".format(d, repr(key), new_val, repr(key))
    correct = run_print(code)
    wrongs = ["{} {}".format(len(d) + 1, new_val), "{} {}".format(len(d), new_val), "{} {}".format(len(d) + 1, new_val + 1)]
    expl = "字典的键唯一：给已存在的键赋值是【修改值，键数量不变】；给新键赋值才会让长度 len(d) 增加 1。"
    return make_q("字典与集合", "字典键唯一与长度变化", 2,
                  "执行以下代码后，屏幕输出是：\n    d = {}\n    d['{}'] = {}\n    print(len(d), d['{}'])".format(d, key, new_val, key),
                  correct, wrongs, expl, rng)


def gen_dict_views(rng):
    d = rand_dict(rng, rng.randint(3, 4))
    expr = rng.choice(["list(d.keys())", "list(d.values())", "list(d.items())", "sum(d.values())", "sorted(d.keys())"])
    return q_from_exprs(
        rng, "字典与集合", "keys/values/items视图", 2,
        "已知字典 d = {}（按字面量从左到右插入），执行 print({}) 的输出是：".format(d, expr),
        "d = " + repr(d), expr,
        ["list(d.keys())", "list(d.values())", "list(d.items())", "list(d)", "sorted(d.values())", "list(reversed(d.values()))"],
        "Python 3.7+ 字典保持插入顺序。keys() 是键序列，values() 是值序列，items() 是 (键, 值) 元组序列。",
    )


def gen_dict_in(rng):
    # 用 'Y'/'N' 拼接长度构造 4 个以上不重复的字符串答案
    d = rand_dict(rng, rng.randint(3, 5))
    k = rng.choice(list(d.keys()) + ["z"])
    expr = "('Y' if '{}' in d else 'N') + '-' + str(len(d))".format(k)
    return q_from_exprs(
        rng, "字典与集合", "in判断字典的键", 2,
        "已知字典 d = {}，执行 print({}) 的输出是：".format(d, expr),
        "d = " + repr(d), expr,
        ["'Y-'", "'N-'", "str(len(d))"],
        "in 判断字典时默认检查【键】而不是【值】！要检查值需写 in d.values()。另外字符串拼接要求两边都是 str，所以用 str(len(d))。",
    ) or make_q("字典与集合", "in判断字典的键", 2,
                "已知字典 d = {}，执行 print({}) 的输出是：".format(d, expr),
                eval_expr(expr, "d = " + repr(d)),
                ["N-" + str(len(d)), "Y-" + str(len(d)), "Y-" + str(len(d) + 1), "N-" + str(len(d) + 1), "Y-0"],
                "in 判断字典的【键】；表达式 ('Y' if 条件 else 'N') 是条件表达式（三目运算符）。", rng)


def gen_dict_comp(rng):
    a, b = rng.randint(1, 4), rng.randint(5, 9)
    k = rng.choice([2, 3])
    expr = "{{x: x * {} for x in range({}, {})}}".format(k, a, b)
    key = rng.randint(a, b - 1)
    target = rng.choice([expr, "len(" + expr + ")", "(" + expr + ")[" + str(key) + "]"])
    return q_from_exprs(
        rng, "字典与集合", "字典推导式", 2,
        "表达式 {} 的值是：".format(target), "", target,
        ["len(" + expr + ")", str(key * 2), str(key * 3), "{x: x for x in range(5)}"],
        "字典推导式写成 {键表达式: 值表达式 for 变量 in 序列}。本题完整字典为 " + eval_expr(expr),
    )


def gen_set_dedup(rng):
    lst = [rng.randint(1, 10) for _ in range(rng.randint(6, 10))]
    expr = rng.choice(["len(set(lst))", "sorted(set(lst))", "sorted(set(lst))[0]"])
    return q_from_exprs(
        rng, "字典与集合", "集合去重特性", 1,
        "已知列表 lst = {}，表达式 {} 的值是：".format(lst, expr),
        "lst = " + repr(lst), expr,
        [str(len(lst)), str(min(lst)), str(max(lst))] + [str(len(set(lst)) + d) for d in (-2, -1, 1, 2)] + ["sorted(lst)"],
        "集合 set 的元素自动去重且无序。把列表转成 set 可去重，但直接打印 set 顺序不保证；sorted(set(...)) 可排序后输出列表。",
    )


def gen_set_ops(rng):
    universe = list(range(1, 15))
    s1 = set(rng.sample(universe, rng.randint(3, 6)))
    s2 = set(rng.sample(universe, rng.randint(3, 6)))
    op = rng.choice(["&", "|", "-", "^"])
    expr = "sorted(A {} B)".format(op)
    names = {"&": "交集（两集合共有元素）", "|": "并集（两集合所有元素合并去重）",
             "-": "差集（属于 A 但不属于 B 的元素）", "^": "对称差集（只属于其中一方的元素）"}
    return q_from_exprs(
        rng, "字典与集合", "集合交并差对称差运算", 2,
        "已知集合 A = {}，B = {}（为便于阅读已排序展示），表达式 {} 的值是：".format(sorted(s1), sorted(s2), expr),
        "A = {}\nB = {}".format(repr(s1), repr(s2)), expr,
        ["sorted(A & B)", "sorted(A | B)", "sorted(A - B)", "sorted(B - A)", "sorted(A ^ B)"],
        "本题运算符 {} 表示{}。".format(op, names[op]),
    )


def gen_range(rng):
    mode = rng.randrange(3)
    if mode == 0:
        args = "{}, {}, {}".format(rng.randint(0, 5), rng.randint(15, 35), rng.randint(2, 6))
    elif mode == 1:
        args = "{}, {}, {}".format(rng.randint(30, 50), rng.randint(5, 15), -rng.randint(2, 6))
    else:
        args = "{}, {}".format(rng.randint(2, 15), rng.randint(20, 40))
    expr = "list(range({}))".format(args)
    return q_from_exprs(
        rng, "流程控制与函数", "range函数与步长", 2,
        "表达式 {} 的值是：".format(expr), "", expr,
        ["list(range({}))".format(args)] +
        ["list(range({}, {}, {}))".format(rng.randint(0, 4), rng.randint(16, 30), rng.randint(1, 5)) for _ in range(8)],
        "range(起点, 终点, 步长) 包含起点但不包含终点；步长为负时从大到小取值（要求起点大于终点）。",
    )


def gen_loop_sum(rng):
    a = rng.randint(1, 8)
    b = rng.randint(20, 50)
    m = rng.choice([2, 3, 5])
    code = "s = 0\nfor x in range({}, {}):\n    if x % {} == 0:\n        s += x\nprint(s)".format(a, b, m)
    correct = run_print(code)
    val = int(correct)
    wrongs = num_wrongs(val, (-2, -1, 1, 2, m, -m, 2 * m))
    expl = "循环遍历 range({}, {})（含 {} 不含 {}），只累加能被 {} 整除的数，累加结果为 {}。".format(a, b, a, b, m, correct)
    return make_q("流程控制与函数", "for循环条件累加", 1,
                  "以下代码的运行结果是：\n    s = 0\n    for x in range({}, {}):\n        if x % {} == 0:\n            s += x\n    print(s)".format(a, b, m),
                  correct, wrongs, expl, rng)


def gen_break_continue(rng):
    b = rng.randint(12, 30)
    skip_mod = rng.choice([2, 3, 4])
    break_at = rng.randint(8, 20)
    code = "s = 0\nfor i in range(1, {}):\n    if i == {}:\n        break\n    if i % {} == 0:\n        continue\n    s += i\nprint(s)".format(b, break_at, skip_mod)
    correct = run_print(code)
    val = int(correct)
    expl = "break 立即跳出整个循环；continue 只跳过本次循环的剩余部分直接进入下一轮。本题遇到 {} 停止，跳过 {} 的倍数。".format(break_at, skip_mod)
    return make_q("流程控制与函数", "break与continue区别", 2,
                  "以下代码的运行结果是：\n    s = 0\n    for i in range(1, {}):\n        if i == {}:\n            break\n        if i % {} == 0:\n            continue\n        s += i\n    print(s)".format(b, break_at, skip_mod),
                  correct, num_wrongs(val, (-3, -2, -1, 1, 2, 3, 5)), expl, rng)


def gen_for_else(rng):
    n = rng.randint(4, 12)
    hit = rng.random() < 0.5
    target = rng.randint(1, n - 1) if hit else n + rng.randint(1, 5)
    code = "s = 0\nfor i in range({}, {}):\n    if i == {}:\n        s += 100\n        break\n    s += 1\nelse:\n    s += 10\nprint(s)".format(n, n + 3, target)
    correct = run_print(code)
    val = int(correct)
    expl = "Python 特有的 for...else：只有当循环【没有被 break 打断、自然跑完】时，才会执行 else 块。本题是否触发 break 决定了加 100 还是加 10。"
    return make_q("流程控制与函数", "for...else执行条件", 3,
                  "以下代码的运行结果是：\n    s = 0\n    for i in range({}, {}):\n        if i == {}:\n            s += 100\n            break\n        s += 1\n    else:\n        s += 10\n    print(s)".format(n, n + 3, target),
                  correct, num_wrongs(val, (-90, -10, 10, 90, -1, 1, 100)), expl, rng)


def gen_while(rng):
    x0 = rng.randint(1, 10)
    limit = rng.randint(30, 80)
    step = rng.randint(3, 9)
    expr = rng.choice(["x", "count"])
    code = "x = {}\ncount = 0\nwhile x < {}:\n    x += {}\n    count += 1\nprint({})".format(x0, limit, step, expr)
    correct = run_print(code)
    val = int(correct)
    wrongs = num_wrongs(val, (-2, -1, 1, 2, 3, step, x0))
    expl = "while 先判断条件 x < {} 再执行循环体，每轮 x 加 {}、计数加 1，直到 x 不小于 {} 为止。最终 {} = {}。".format(limit, step, limit, expr, correct)
    return make_q("流程控制与函数", "while循环终止条件", 2,
                  "以下代码运行后 print 的输出是：\n    x = {}\n    count = 0\n    while x < {}:\n        x += {}\n        count += 1\n    print({})".format(x0, limit, step, expr),
                  correct, wrongs, expl, rng)


def gen_func_default(rng):
    b, c = rng.randint(2, 9), rng.randint(1, 5)
    k1, k2 = rng.randint(1, 15), rng.randint(1, 10)
    call_args = rng.choice(["{}".format(k1), "{}, {}".format(k1, k2)])
    code = "def f(a, b={}, c={}):\n    return a * b + c\nprint(f({}))".format(b, c, call_args)
    correct = run_print(code)
    val = int(correct)
    expl = "调用 f({}) 时，没传的参数使用默认值 b={}、c={}。代入函数体 a*b+c 得 {}。".format(call_args, b, c, correct)
    return make_q("流程控制与函数", "函数默认参数", 2,
                  "执行以下代码的输出是：\n    def f(a, b={}, c={}):\n        return a * b + c\n    print(f({}))".format(b, c, call_args),
                  correct, num_wrongs(val, (-c, -1, 1, c, b, -b, 2 * c)), expl, rng)


def gen_varargs(rng):
    nums = [rng.randint(1, 20) for _ in range(rng.randint(2, 5))]
    mode = rng.choice(["sum", "len", "max"])
    if mode == "sum":
        body, expl = "return sum(args)", "*args 会把传入的多个位置实参收集成一个元组 args。"
    elif mode == "len":
        body, expl = "return len(args) * 10", "*args 收集成元组，len(args) 是实参个数，再乘 10。"
    else:
        body, expl = "return max(args) + min(args)", "*args 收集成元组，可对它使用 max/min/sum 等函数。"
    code = "def f(*args):\n    {}\nprint(f({}))".format(body, ", ".join(map(str, nums)))
    correct = run_print(code)
    val = int(correct)
    expl = expl + " 本题传入 {}，结果为 {}。".format(nums, correct)
    return make_q("流程控制与函数", "*args可变位置参数", 2,
                  "执行以下代码的输出是：\n    def f(*args):\n        {}\n    print(f({}))".format(body, ", ".join(map(str, nums))),
                  correct, num_wrongs(val, (-10, -2, -1, 1, 2, 10)), expl, rng)


def gen_global_scope(rng):
    a, b = rng.randint(1, 20), rng.randint(2, 10)
    if rng.random() < 0.5:
        code = "x = {}\ndef change():\n    global x\n    x += {}\nchange()\nprint(x)".format(a, b)
        body_desc = "global x\n        x += {}".format(b)
        expl = "函数内声明 global x 后，修改的是全局变量 x；若没有 global 声明且直接赋值，只会新建同名局部变量。"
    else:
        code = "x = {}\ndef change():\n    x = {}\nchange()\nprint(x)".format(a, a + b)
        body_desc = "x = {}".format(a + b)
        expl = "函数内 x = ... 只是新建了局部变量 x，函数外的全局变量 x 完全不受影响。"
    correct = run_print(code)
    val = int(correct)
    return make_q("流程控制与函数", "局部变量与global", 3,
                  "执行以下代码的输出是：\n    x = {}\n    def change():\n        {}\n    change()\n    print(x)".format(a, body_desc),
                  correct, num_wrongs(val, (-1, 1, -2, 2)) + [str(a), str(a + b), "None"], expl, rng)


def gen_lambda(rng):
    lst = [(rng.randint(1, 9), rng.randint(1, 30)) for _ in range(4)]
    rev = rng.choice(["True", "False"])
    expr = "sorted(lst, key=lambda t: t[1], reverse={})".format(rev)
    return q_from_exprs(
        rng, "流程控制与函数", "lambda与sorted的key参数", 3,
        "已知列表 lst = {}，执行 print({}) 的输出是：".format(lst, expr),
        "lst = " + repr(lst), expr,
        ["sorted(lst, key=lambda t: t[0])", "sorted(lst, reverse=True)", "sorted(lst)"],
        "sorted 的 key 参数接收一个函数，告诉 Python 按每个元素的哪一部分排序；lambda t: t[1] 表示按每个元组的第 2 个元素排序。",
    )


def gen_exception(rng):
    a, b = rng.randint(2, 12), rng.choice([0, 2, 3])
    code = ("x = 0\n"
            "try:\n"
            "    x = 100 // {}\n"
            "    x += 1\n"
            "except ZeroDivisionError:\n"
            "    x = 5\n"
            "else:\n"
            "    x += 10\n"
            "finally:\n"
            "    x += {}\n"
            "print(x)").format(b, a)
    correct = run_print(code)
    val = int(correct)
    expl = ("除数 {} {} 0：{}走 except 分支；else 只在 try 没出错时执行；finally 无论是否出错都会执行。"
            "最终 x = {}。").format(b, "等于" if b == 0 else "不等于", "会" if b == 0 else "不会", correct)
    return make_q("文件异常与面向对象", "try/except/else/finally", 3,
                  "执行以下代码后，print 输出的是：\n    x = 0\n    try:\n        x = 100 // {}\n        x += 1\n    except ZeroDivisionError:\n        x = 5\n    else:\n        x += 10\n    finally:\n        x += {}\n    print(x)".format(b, a),
                  correct, num_wrongs(val, (-11, -10, -5, 1, 5, 10, 11)), expl, rng)


def gen_oop(rng):
    n = rng.randint(5, 20)
    k = rng.randint(2, 9)
    mode = rng.randrange(3)
    if mode == 0:
        code = ("class Box:\n"
                "    def __init__(self, v):\n"
                "        self.v = v\n"
                "    def add(self, k):\n"
                "        self.v += k\n"
                "        return self.v\n"
                "b = Box({})\n"
                "print(b.add({}))").format(n, k)
        expl = "创建 Box 实例时 __init__ 把 self.v 设为 {}；调用 b.add({}) 后 v 增加 {} 并返回新值。".format(n, k, k)
    elif mode == 1:
        base = rng.randint(1, 8)
        code = ("class Pet:\n"
                "    count = {}\n"
                "    def __init__(self, name):\n"
                "        self.name = name\n"
                "        Pet.count += 1\n"
                "p1 = Pet('a')\np2 = Pet('b')\nprint(Pet.count)\n".format(base))
        expl = "count 是【类属性】，所有实例共享同一个；每创建 1 个实例执行 Pet.count += 1，本题初始为 {}，新建 2 个实例后变成 {}。".format(base, base + 2)
    else:
        code = ("class A:\n"
                "    def __init__(self, x):\n"
                "        self.x = x\n"
                "class B(A):\n"
                "    def __init__(self, x):\n"
                "        super().__init__(x)\n"
                "        self.y = {}\n"
                "b = B({})\n"
                "print(b.x + b.y)").format(k, n)
        expl = "class B(A) 表示继承；super().__init__(x) 调用父类构造方法设置 self.x，再加上自身属性 y = {}，相加得 {}。".format(k, n + k)
    correct = run_print(code)
    wrongs = num_wrongs(int(correct), (-2, -1, 1, 2)) + [str(n), str(k), str(n * k)]
    return make_q("文件异常与面向对象", "类、实例属性、继承", 3,
                  "执行以下代码的输出是：\n    " + code.replace("\n", "\n    "),
                  correct, wrongs, expl, rng)


def gen_class_list_trap(rng):
    a, b = rng.randint(1, 9), rng.randint(10, 19)
    code = ("class Demo:\n"
            "    items = []\n"
            "d1 = Demo()\n"
            "d2 = Demo()\n"
            "d1.items.append({})\n"
            "d2.items.append({})\n"
            "print(len(d1.items), d2.items[-1])").format(a, b)
    correct = run_print(code)
    wrongs = ["1 {}".format(b), "1 {}".format(a), "2 {}".format(a), "0 None"]
    expl = "类属性 items 是可变列表且被所有实例共享！d1.items.append() 直接改了同一个列表，因此两个实例看到的列表长度都是 2。"
    return make_q("文件异常与面向对象", "类属性可变列表共享陷阱", 3,
                  "执行以下代码的输出是：\n    class Demo:\n        items = []\n    d1 = Demo()\n    d2 = Demo()\n    d1.items.append({})\n    d2.items.append({})\n    print(len(d1.items), d2.items[-1])".format(a, b),
                  correct, wrongs, expl, rng)


def gen_file_modes(rng):
    desc_map = {
        "w": "清空原文件内容，从头写入；文件不存在则新建",
        "a": "在原文件末尾追加内容，不清空旧内容；文件不存在则新建",
        "r": "只读模式，文件不存在时会报 FileNotFoundError",
        "x": "独占创建模式，如果文件已存在会报 FileExistsError",
        "r+": "读写模式，不清空原文件，从文件开头开始写入",
    }
    key = rng.choice(list(desc_map.keys()))
    others = rng.sample([m for m in desc_map if m != key], 3)
    templates = [
        "关于 Python 文件打开模式 '{}'，下列说法正确的是：".format(key),
        "使用 open(文件名, '{}') 打开文件时，其行为特点是：".format(key),
        "若想对文件进行特定操作，模式 '{}' 的描述正确的是：".format(key),
    ]
    return make_q("文件异常与面向对象", "open文件打开模式", 2, rng.choice(templates),
                  desc_map[key], [desc_map[m] for m in others],
                  "文件模式必背：r 只读不创建、w 覆盖清空、a 末尾追加、x 存在即报错；默认文本模式，加 b 为二进制模式（如 rb）。", rng)


def gen_tree_math(rng):
    mode = rng.randrange(4)
    if mode == 0:
        k = rng.randint(3, 10)
        correct = 2 ** (k - 1)
        stem = "在非空二叉树的第 {} 层（根结点为第 1 层）上，最多有多少个结点？".format(k)
        expl = "二叉树第 k 层最多有 2^(k-1) 个结点，2^({}-1) = {}。".format(k, correct)
        wrongs = [str(2 ** k), str(2 ** k - 1), str(k * 2)]
    elif mode == 1:
        k = rng.randint(3, 11)
        correct = 2 ** k - 1
        stem = "深度为 {} 的二叉树，最多能有多少个结点？".format(k)
        expl = "深度为 k 的二叉树最多有 2^k - 1 个结点（即满二叉树），2^{} - 1 = {}。".format(k, correct)
        wrongs = [str(2 ** k), str(2 ** (k - 1)), str(2 * k)]
    elif mode == 2:
        n2 = rng.randint(5, 80)
        correct = n2 + 1
        stem = "一棵非空二叉树中，度为 2 的结点有 {} 个，则叶子结点（度为 0）有多少个？".format(n2)
        expl = "二叉树经典性质：叶子结点数 n0 = n2 + 1（与度为 1 的结点数无关），所以 n0 = {} + 1 = {}。".format(n2, correct)
        wrongs = [str(n2 - 1), str(2 * n2), str(n2)]
    else:
        n = rng.randint(30, 500)
        depth = n.bit_length()
        correct = depth
        stem = "一棵有 {} 个结点的完全二叉树，深度（高度，根为第 1 层）是多少？".format(n)
        expl = "完全二叉树深度为 floor(log2(n)) + 1。2^{} ≤ {} < 2^{}，所以深度为 {}。".format(depth - 1, n, depth, depth)
        wrongs = [str(depth - 1), str(depth + 1), str(depth + 2)]
    return make_q("公共基础知识", "二叉树性质计算", 2, stem, str(correct), wrongs, expl, rng)


def gen_stack_queue(rng):
    vals = [rng.randint(10, 99) for _ in range(rng.randint(4, 5))]
    if rng.random() < 0.5:
        code = "s = []\nfor v in {}:\n    s.append(v)\nprint(s.pop(), s[-1])".format(vals)
        expl = "栈是后进先出（LIFO）：依次入栈 {} 后，pop() 弹出最后入栈的元素，此时栈顶是剩余元素末尾。".format(vals)
        point = "栈的后进先出特性"
        stem = "用列表模拟栈（append 入栈、pop() 出栈），执行以下代码的输出是：\n    " + code.replace("\n", "\n    ")
        wrongs = ["{} {}".format(vals[-1], vals[-2]), "{} {}".format(len(vals) - 1, vals[-2]),
                  "{} {}".format(len(vals), vals[-2]), "{} {}".format(1, vals[-2])]
    else:
        code = "q = []\nfor v in {}:\n    q.append(v)\nq.pop(0)\nprint(len(q), q[0])".format(vals)
        expl = "队列是先进先出（FIFO）：用列表模拟，append 从队尾入队，pop(0) 让队头出队。剩余长度减 1，新队头是原第 2 个元素。"
        point = "队列的先进先出特性"
        stem = "用列表模拟队列（append 入队、pop(0) 出队），执行以下代码的输出是：\n    " + code.replace("\n", "\n    ")
        wrongs = ["{} {}".format(len(vals) - 1, vals[-1]), "{} {}".format(len(vals), vals[0]),
                  "{} {}".format(len(vals) - 2, vals[1]), "{} {}".format(len(vals), vals[1])]
    return make_q("公共基础知识", point, 2, stem, run_print(code), wrongs, expl, rng)


def gen_complexity_count(rng):
    n = rng.randint(6, 500)
    kind = rng.randrange(3)
    if kind == 0:
        correct = n * (n - 1) // 2
        stem = "对含 {} 个元素的序列进行冒泡排序，最坏情况下需要的比较次数是多少？".format(n)
        expl = "冒泡排序最坏比较次数为 n(n-1)/2 = {}*{}//2 = {}。".format(n, n - 1, correct)
        wrongs = [str(n), str(n * (n - 1)), str(n * n // 2)]
    elif kind == 1:
        correct = n
        stem = "在长度为 {} 的无序线性表中顺序查找一个一定存在的元素，最坏需要比较多少次？".format(n)
        expl = "顺序查找最坏情况是把每个元素都比一遍，即比较 n = {} 次。".format(n)
        wrongs = [str(n - 1), str(n // 2), str(n.bit_length())]
    else:
        correct = n.bit_length()
        stem = "在长度为 {} 的有序顺序表中二分查找一个存在的元素，最坏需要比较多少次？".format(n)
        expl = "二分查找最坏比较次数为 floor(log2(n)) + 1 = {}。注意二分查找前提是【顺序存储且已经有序】。".format(correct)
        wrongs = [str(n.bit_length() - 1), str(n.bit_length() + 1), str(n)]
    return make_q("公共基础知识", "查找与排序比较次数", 2, stem, str(correct), wrongs, expl, rng)


PROCEDURAL_GENERATORS = [
    gen_arith, gen_floor_mod, gen_pow_priority, gen_logic_value, gen_type_cast,
    gen_aug_assign, gen_base_convert, gen_ascii, gen_str_index, gen_str_slice,
    gen_str_case, gen_str_replace, gen_str_split, gen_str_find, gen_str_format,
    gen_str_repeat_in, gen_list_slice, gen_append_extend, gen_insert_pop,
    gen_list_remove, gen_list_sort, gen_nested_list, gen_list_mul_concat,
    gen_list_comp, gen_tuple_ops, gen_dict_get, gen_dict_update, gen_dict_views,
    gen_dict_in, gen_dict_comp, gen_set_dedup, gen_set_ops, gen_range,
    gen_loop_sum, gen_break_continue, gen_for_else, gen_while, gen_func_default,
    gen_varargs, gen_global_scope, gen_lambda, gen_exception, gen_oop,
    gen_class_list_trap, gen_file_modes, gen_tree_math, gen_stack_queue,
    gen_complexity_count,
]



# ---------------------------------------------------------------------------
# 三、手写高频概念真题池（补齐软件工程、数据库、Python 概念等非纯计算考点）
# 格式：(分类, 知识点, 难度, 题干, 正确答案, [干扰项1,2,3], 解析)
# ---------------------------------------------------------------------------

CURATED_RAW = [
    # ===== 公共基础知识：数据结构与算法 =====
    ("公共基础知识", "算法基本特性", 1, "算法必须具备的特性不包括下列哪一项？", "无穷性（可以无限运行不终止）",
     ["有穷性", "确定性", "可行性"], "算法必须具备：有穷性（有限步骤内结束）、确定性（每步含义明确）、可行性、至少一个输入（可为0个）和一个以上输出。"),
    ("公共基础知识", "算法复杂度", 1, "算法的时间复杂度主要取决于什么？", "问题规模 n 与基本语句执行次数",
     ["程序代码的行数", "计算机的内存大小", "程序员的打字速度"], "时间复杂度衡量算法执行效率随问题规模 n 增长的变化趋势，通常用最坏情况下的基本操作次数表示。"),
    ("公共基础知识", "逻辑结构与存储结构", 2, "下列关于数据结构的说法正确的是：", "数据的逻辑结构独立于其存储结构",
     ["顺序存储结构只能用于线性表", "链式存储结构必须占用连续内存", "逻辑结构决定了数据的物理地址"], "逻辑结构（线性、树、图等）描述数据间关系，与物理存储无关；链式存储不要求内存连续。"),
    ("公共基础知识", "栈的出入栈序列", 3, "元素 1、2、3、4、5 依次入栈（入栈过程中允许出栈），下列哪个出栈序列不可能出现？", "4, 3, 5, 1, 2",
     ["5, 4, 3, 2, 1", "2, 1, 5, 4, 3", "1, 3, 2, 5, 4"], "出栈序列判据：栈内剩下的元素从栈底到栈顶（或剩余序列逆序）必须保持相对顺序。序列 4,3,5,1,2 中 5 在 1,2 之后出栈时，2 在 1 上方，不可能 1 先出。"),
    ("公共基础知识", "栈的应用", 2, "下列哪项是栈（Stack）的典型应用？", "函数调用与递归时的现场保护（调用栈）",
     ["打印任务按先后顺序排队", "操作系统作业先来先服务调度", "图的广度优先搜索"], "函数调用返回地址保存遵循后进先出，典型用栈；排队调度和 BFS 用队列。"),
    ("公共基础知识", "队列的先进先出", 1, "队列的插入和删除操作分别在什么位置进行？", "队尾插入、队头删除",
     ["队头插入、队尾删除", "栈顶插入、栈底删除", "任意位置均可插入删除"], "队列遵循先进先出（FIFO），入队在队尾，出队在队头。"),
    ("公共基础知识", "循环队列", 3, "设循环队列容量为 m（最多存 m-1 个元素，牺牲一个单元区分满空），队头指针 front、队尾指针 rear 约定 rear 指向下次插入位置，则队列中元素个数为：", "(rear - front + m) % m",
     ["(rear - front) % m", "(front - rear + m) % m", "(rear - front + 1) % m"], "循环队列元素个数经典公式：(rear - front + 容量m) % m。加 m 再取模是为了防止 rear 绕回后比 front 小导致负数。"),
    ("公共基础知识", "二叉树遍历", 2, "某二叉树的前序遍历为 ABDEC，中序遍历为 DBEAC，则后序遍历为：", "DEBCA",
     ["EDBCA", "DEBAC", "DBECA"], "前序首字符 A 是根；中序中 A 左边的 DBE 是左子树、右边的 C 是右子树；再推左子树 B 为根（左D右E），左子树后序为 DEB，最后访问根 A 得 DEBCA。"),
    ("公共基础知识", "二叉树遍历特点", 2, "在二叉树的三种基本遍历（前序、中序、后序）中，哪一种的访问次序是「左子树 -> 根结点 -> 右子树」？", "中序遍历",
     ["前序遍历", "后序遍历", "层次遍历"], "根在前是前序（根左右），根在中是中序（左根右），根在后是后序（左右根）。"),
    ("公共基础知识", "完全二叉树与满二叉树", 2, "下列关于满二叉树和完全二叉树的说法正确的是：", "满二叉树一定是完全二叉树，但完全二叉树不一定是满二叉树",
     ["完全二叉树一定是满二叉树", "满二叉树叶子结点可以不相邻", "只有完全二叉树才有深度概念"], "满二叉树每层结点全满；完全二叉树要求编号 1..n 与满二叉树前 n 个位置一一对应（最后一层靠左连续排列）。"),
    ("公共基础知识", "链式存储特点", 1, "与顺序存储结构相比，线性表的链式存储结构的主要优点是：", "插入和删除元素时不需要大量移动元素",
     ["可以随机访问任意元素 O(1)", "一定更节省存储空间", "查找指定元素更快"], "链表通过指针链接，插入删除只需改指针；但需额外指针空间，且不能按下标 O(1) 直接访问。"),
    ("公共基础知识", "二分查找前提", 2, "二分查找（折半查找）能够进行的必要前提是：", "数据采用顺序存储且已经按关键字有序",
     ["数据采用链式存储", "数据必须全部是小整数", "数据必须没有重复值"], "二分查找每次折半需要 O(1) 按下标访问中间元素，且必须有序，所以要求顺序存储的有序表。"),
    ("公共基础知识", "快速排序最坏复杂度", 3, "快速排序在最坏情况下（每次划分极不均匀）的时间复杂度是：", "O(n^2)",
     ["O(n log n)", "O(n)", "O(log n)"], "快排平均复杂度 O(n log n)，但最坏（如已有序序列总选一端为基准）退化为 O(n^2)。"),
    ("公共基础知识", "排序稳定性", 3, "下列排序算法中，属于稳定排序算法的是：", "冒泡排序",
     ["快速排序", "简单选择排序", "希尔排序"], "直接插入、冒泡、归并排序是稳定的；快速排序、简单选择、希尔、堆排序是不稳定的（口诀：快选希堆不稳定）。"),

    # ===== 公共基础知识：软件工程 =====
    ("公共基础知识", "软件生命周期", 2, "软件生命周期中，决定「软件要做什么」的阶段是：", "需求分析阶段",
     ["软件设计阶段", "编码实现阶段", "软件测试阶段"], "需求分析确定软件功能与性能需求（做什么）；概要/详细设计解决怎么做。"),
    ("公共基础知识", "软件生命周期顺序", 2, "下列软件生命周期阶段按正常先后顺序排列正确的是：", "需求分析 -> 软件设计 -> 编码实现 -> 软件测试 -> 运行维护",
     ["软件设计 -> 需求分析 -> 编码 -> 维护 -> 测试", "编码实现 -> 需求分析 -> 测试 -> 维护", "需求分析 -> 编码实现 -> 软件设计 -> 维护"], "标准流程：计划/可行性 -> 需求分析 -> 设计（概要+详细） -> 编码 -> 测试 -> 运行维护。"),
    ("公共基础知识", "软件测试目的", 2, "关于软件测试的目的，正确的是：", "尽可能多地发现并暴露软件中的错误",
     ["证明软件已经完全没有任何错误", "证明程序逻辑百分之百正确", "评估程序员的工作量"], "测试是为了找错而不是证明没错；测试只能证明有错，不能证明无错（迪杰斯特拉名言，NCRE 常考）。"),
    ("公共基础知识", "黑盒测试方法", 2, "下列属于黑盒测试方法的是：", "等价类划分法与边界值分析法",
     ["语句覆盖", "判定（分支）覆盖", "条件组合覆盖"], "黑盒测试不看内部代码结构，只看功能输入输出：等价类划分、边界值、错误推测、因果图。白盒测试：语句/分支/条件覆盖。"),
    ("公共基础知识", "白盒测试方法", 2, "基于程序内部逻辑结构设计测试用例的方法是：", "白盒测试（如语句覆盖、分支覆盖）",
     ["等价类划分法", "边界值分析法", "需求评审"], "白盒测试依据程序内部逻辑路径；黑盒测试依据需求规格说明。"),
    ("公共基础知识", "模块独立性：内聚", 2, "下列软件模块内聚类型中，内聚程度最高（最强）的是：", "功能内聚",
     ["偶然内聚", "逻辑内聚", "时间内聚"], "内聚由弱到强常见排序：偶然内聚 < 逻辑内聚 < 时间内聚 < 过程内聚 < 通信内聚 < 顺序内聚 < 功能内聚。"),
    ("公共基础知识", "模块独立性：耦合", 2, "设计软件模块时，追求的最佳内聚与耦合原则是：", "高内聚、低耦合",
     ["高内聚、高耦合", "低内聚、低耦合", "低内聚、高耦合"], "内聚衡量模块内部联系（越高越好），耦合衡量模块间依赖（越低越好）。"),
    ("公共基础知识", "耦合强弱排序", 3, "下列模块耦合类型中，耦合程度最弱（最好）的是：", "非直接耦合",
     ["内容耦合", "公共耦合", "控制耦合"], "耦合由弱到强：非直接耦合 < 数据耦合 < 标记耦合 < 控制耦合 < 外部耦合 < 公共耦合 < 内容耦合。"),
    ("公共基础知识", "软件工程三要素", 2, "软件工程的三要素是：", "方法、工具和过程",
     ["硬件、软件和人员", "算法、数据和界面", "需求、编码和文档"], "软件工程方法为技术手段，工具提供自动或半自动支撑，过程是组织和管理框架。"),

    # ===== 公共基础知识：数据库 =====
    ("公共基础知识", "数据模型要素", 2, "数据模型的三个组成要素是：", "数据结构、数据操作和数据约束",
     ["数据类型、数据长度和数据精度", "实体、属性和联系", "关系、元组和属性"], "数据模型三要素：数据结构（静态结构）、数据操作（增删改查等）、完整性约束（规则）。"),
    ("公共基础知识", "E-R图图形符号", 2, "在 E-R（实体-联系）图中，通常用矩形、椭圆和菱形分别表示：", "实体、属性、联系",
     ["实体、联系、属性", "属性、实体、联系", "联系、属性、实体"], "记忆：E-R 图方框装实体（矩形）、圆圈装属性（椭圆）、菱形做联系。"),
    ("公共基础知识", "关系模型基本术语", 2, "在关系数据库中，二维表中的一行被称为：", "元组（或记录）",
     ["属性（或字段）", "主键", "域"], "二维表的行 = 元组（记录），列 = 属性（字段）。"),
    ("公共基础知识", "主键特性", 2, "关于关系表的主键（主关键字），下列说法正确的是：", "主键值能唯一标识表中每一行，且不允许为空值",
     ["主键列的值可以重复", "一个表必须包含两个以上的主键", "主键只能是整数类型"], "主键具有唯一性和非空性；一个表只有一个主键（可以由多个列组成联合主键）。"),
    ("公共基础知识", "关系代数选择运算", 2, "在关系代数中，从关系中选出满足给定条件的若干【元组（行）】的运算是：", "选择（Selection）",
     ["投影（Projection）", "连接（Join）", "并（Union）"], "选择选【行】（水平方向，σ），投影选【列】（垂直方向，π），连接把两个关系按条件拼起来。"),
    ("公共基础知识", "关系代数投影运算", 2, "在关系代数中，从关系中抽取指定若干【属性列】组成新关系的运算是：", "投影（Projection）",
     ["选择（Selection）", "除法（Division）", "交（Intersection）"], "投影是对列的操作，注意投影结果会自动去掉重复的元组。"),
    ("公共基础知识", "数据库系统组成", 2, "数据库系统（DBS）通常由哪几部分组成？", "数据库、数据库管理系统、应用程序和数据库管理员（及用户）",
     ["操作系统、编译器、硬件和网络", "数据表、索引和视图", "需求分析员、程序员和测试员"], "DBS（数据库系统）> DBMS（数据库管理系统，系统软件）；DBMS 是 DBS 的核心软件。"),
    ("公共基础知识", "视图与基本表", 3, "关于数据库视图（View），下列说法正确的是：", "视图是虚表，其数据通常不独立物理存储，而是来自基本表查询",
     ["视图就是基本表的另一个物理副本", "视图一旦创建就不能删除", "视图只能由单张基本表生成"], "视图是虚拟表，保存的是查询定义，内容由基本表动态产生；可基于一个或多个基本表。"),

    # ===== Python 专业概念 =====
    ("Python通用概念", "Python语言特点", 1, "下列关于 Python 语言的说法中，错误的是：", "Python 源代码必须先编译成机器语言二进制文件才能运行",
     ["Python 是一种解释型高级语言", "Python 使用缩进来划分代码块", "Python 支持面向对象编程"], "Python 是解释型语言（通常由 CPython 解释器边解释边执行，也有字节码缓存），无需先编译成 exe 机器码。"),
    ("Python通用概念", "缩进与代码块", 1, "Python 程序中用来表示代码块从属关系（替代 C/Java 大括号）的是：", "统一的缩进（通常 4 个空格）",
     ["花括号 { }", "begin 和 end 关键字", "圆括号 ( )"], "Python 强制用缩进表示语句块；同一函数块内缩进量必须一致（建议统一用 4 个空格，不要混用 Tab）。"),
    ("Python通用概念", "注释方式", 1, "在 Python 中，单行注释使用的符号是：", "#",
     ["//", "/* */", "--"], "Python 单行注释用 #；三引号 '''...''' 或 \"\"\"...\"\"\" 常用于多行字符串或文档字符串（docstring）。"),
    ("Python通用概念", "标识符命名规则", 1, "下列哪个标识符可以作为合法的 Python 变量名？", "_score2",
     ["2score", "for", "my-score"], "标识符由字母、数字、下划线组成且不能以数字开头；区分大小写；不能使用关键字（for/if/class 等）；不建议用系统函数名如 list。"),
    ("Python通用概念", "保留字关键字", 1, "下列哪个单词是 Python 3 的保留关键字（不能用作变量名）？", "lambda",
     ["main", "print", "int"], "lambda 是 Python 关键字；print、int 是内置函数名（不建议覆盖但不是关键字，不会报语法错）。"),
    ("Python通用概念", "pass语句", 1, "在 Python 中，关键字 pass 的作用是：", "空语句占位，不做任何操作，用于保持语法结构完整",
     ["立即退出整个程序", "跳过本次循环进入下一次", "删除指定的变量"], "pass 是什么都不做的占位语句；break 才是跳出循环，continue 是跳过本轮。"),
    ("Python通用概念", "可变与不可变类型", 2, "下列 Python 数据类型中，属于【不可变类型】的是：", "元组 tuple",
     ["列表 list", "字典 dict", "集合 set"], "不可变类型：数字(int/float)、布尔、字符串 str、元组 tuple；可变类型：列表、字典、集合。"),
    ("Python通用概念", "字典键的要求", 2, "下列哪种对象不能作为 Python 字典（dict）的键（key）？", "列表 [1, 2]",
     ["元组 (1, 2)", "字符串 'abc'", "整数 10"], "字典的键必须是可哈希（hashable）的不可变对象。列表可变、不可哈希，不能作键；包含不可变元素的元组可以。"),
    ("Python通用概念", "is与==区别", 3, "关于 Python 中 == 和 is 运算符的区别，正确的是：", "== 比较两个对象的值是否相等，is 比较是否是同一个内存对象",
     ["== 比较内存地址，is 比较数值", "两者功能完全相同", "is 只能用于字符串比较"], "判断两个对象是否相等用 ==；判断是否为同一对象（如同一个列表引用）用 is；判断是否为 None 推荐 is None。"),
    ("Python通用概念", "转义字符与原始字符串", 2, "在 Python 字符串中，要在路径中禁止反斜杠 \\ 被当作转义符，最简单的写法是：", "在字符串前加 r，如 r'C:\\new\\test'",
     ["在字符串后加 r", "把单引号改成花括号", "写成 b'...'"], "r'...' 是原始字符串（raw string），内部反斜杠不转义（但结尾不能是单个反斜杠）。\\n 换行、\\t 制表符。"),
    ("Python通用概念", "内置函数round特性", 3, "在 Python 3 中执行 print(round(2.5), round(3.5))，输出是：", "2 4",
     ["3 4", "3 3", "2 3"], "Python 3 的 round 对 .5 采用「四舍六入五成双」（银行家舍入）：2.5 最接近的偶数是 2，3.5 最接近的偶数是 4。"),
    ("Python通用概念", "模块导入方式", 2, "执行 from math import sqrt 之后，计算 16 的平方根的正确写法是：", "sqrt(16)",
     ["math.sqrt(16)", "math:sqrt(16)", "import sqrt(16)"], "from 模块 import 名字 会把指定名字直接导入当前命名空间，直接用 sqrt(16) 调用（写 math.sqrt(16) 反而报 NameError）。"),
    ("Python通用概念", "main入口保护", 2, "Python 中常见的 if __name__ == '__main__': 代码块的作用是：", "让块内代码只在本文件被直接运行时执行，被 import 时不执行",
     ["让代码只在 import 时执行", "定义类的构造函数", "强制程序以管理员权限运行"], "直接运行脚本时 __name__ 为 '__main__'；被别的文件 import 时 __name__ 为模块名。常用它保护测试代码。"),
    ("Python通用概念", "pip第三方库", 2, "在命令行中安装第三方库 requests 的标准命令是：", "pip install requests",
     ["python install requests", "import requests", "pip get requests"], "安装用 pip install 库名；在 Python 代码里 import requests 只是导入（没装会报 ModuleNotFoundError）。"),
    ("Python通用概念", "random.randint区间", 2, "Python 标准库 random.randint(1, 5) 生成的随机整数取值范围是：", "1 到 5（包含 1 和 5）",
     ["1 到 5（不包含 5）", "0 到 5（包含 0）", "1 到 4（不包含 5）"], "高频陷阱：random.randint(a, b) 左右两端都包含！（与 range(a, b) 不包含右端不同）。"),
    ("Python通用概念", "函数返回值None", 2, "如果 Python 函数内部没有写 return 语句（或只有 return 后面没跟值），调用它得到的返回值是：", "None",
     ["0", "False", "空字符串 ''"], "函数不写 return 默认返回 None；因此执行 print(list.sort()) 会打印 None，因为 sort() 是原地排序。"),
    ("Python通用概念", "函数参数传递", 3, "把列表 lst 作为实参传给函数，函数内部执行参数.append(1)，对原列表 lst 的影响是：", "原列表 lst 也会被修改（原地添加元素）",
     ["原列表不变，只有函数内副本变化", "程序直接报错 TypeError", "原列表被清空"], "Python 参数传递传递的是对象引用：可变对象（列表/字典）在函数内做原地修改会影响外部；但若在函数内重新赋值参数名则不影响外部绑定。"),
    ("Python通用概念", "文件with语句", 2, "使用 with open('a.txt', 'r', encoding='utf-8') as f: 打开文件的好处是：", "离开 with 代码块时会自动关闭文件，即使发生异常也能正确关闭",
     ["文件内容会被自动加密", "不再需要 close 也不能手动读", "文件会被自动删除"], "with 语句配合上下文管理器自动管理资源（最典型就是文件自动关闭），是 Python 推荐的文件读写方式。"),
    ("Python通用概念", "文件readlines返回值", 2, "对于文本文件对象 f，f.readlines() 的返回值类型是：", "列表（每个元素是文件的一行字符串）",
     ["字符串（包含全文）", "字典", "整数（行数）"], "read() 读全文返回 str；readline() 读一行返回 str；readlines() 读所有行返回 list（保留行尾换行符 \\n）。"),
    ("Python通用概念", "raise与异常", 2, "在 Python 中，主动抛出一个人为指定的异常使用的关键字是：", "raise",
     ["throw", "error", "except"], "Python 用 raise 抛出异常（如 raise ValueError('参数不合法')）；捕获用 try...except。"),
    ("Python通用概念", "面向对象self", 1, "在 Python 类的实例方法定义中，第一个形参 self 代表：", "调用该方法的当前实例对象本身",
     ["类本身（类名）", "父类对象", "一个固定关键字不能改名"], "self 指向当前调用方法的对象（调用时 Python 自动传入，不用手动传）；按惯例命名为 self，方法内属性写 self.x。"),
    ("Python通用概念", "多态概念", 3, "面向对象中「不同类的对象对同一个方法调用做出各自不同的响应」体现的特性是：", "多态",
     ["封装", "继承", "实例化"], "封装是隐藏内部细节、继承是子类获得父类特性、多态是同一接口不同实现。"),
    ("Python通用概念", "集合与字典无序误区", 2, "关于 Python 中的集合 set 和字典 dict（Python 3.7+），下列说法正确的是：", "集合 set 是无序的，字典 dict 保持键的插入顺序",
     ["字典 dict 完全无序", "集合 set 允许重复元素", "字典的键可以重复"], "Python 3.7 起 dict 保证插入顺序；set 依然是无序且不重复集合，不能用下标 s[0] 访问集合。"),
    ("Python通用概念", "enumerate与zip", 2, "执行 list(enumerate(['a', 'b'])) 的输出结果是：", "[(0, 'a'), (1, 'b')]",
     ["['a', 'b', 0, 1]", "[('a', 0), ('b', 1)]", "[0, 1]"], "enumerate 把序列包装成 (索引, 元素) 元组序列，默认索引从 0 开始（可传第二参数指定起始值）。"),
    ("Python通用概念", "zip合并序列", 2, "已知 a = [1, 2, 3]，b = ['x', 'y']，则执行 print(list(zip(a, b))) 的输出是：", "[(1, 'x'), (2, 'y')]",
     ["[(1, 'x'), (2, 'y'), (3, 'x')]", "[1, 2, 3, 'x', 'y']", "报错，因为两个列表长度不同"], "zip 按位置打包多个序列，以【最短】的序列为准停止（不会循环取第一个序列，也不会报错）。"),
]

# 上面分类里写了 "Python通用概念"，统一归入对应细分类，方便专项练习
CATEGORY_MAP_RULES = {
    "Python语言特点": "基础语法与运算", "缩进与代码块": "基础语法与运算", "注释方式": "基础语法与运算",
    "标识符命名规则": "基础语法与运算", "保留字关键字": "基础语法与运算", "pass语句": "基础语法与运算",
    "可变与不可变类型": "列表与元组", "字典键的要求": "字典与集合", "is与==区别": "基础语法与运算",
    "转义字符与原始字符串": "字符串", "内置函数round特性": "基础语法与运算", "模块导入方式": "基础语法与运算",
    "main入口保护": "基础语法与运算", "pip第三方库": "基础语法与运算", "random.randint区间": "基础语法与运算",
    "函数返回值None": "流程控制与函数", "函数参数传递": "流程控制与函数", "文件with语句": "文件异常与面向对象",
    "文件readlines返回值": "文件异常与面向对象", "raise与异常": "文件异常与面向对象", "面向对象self": "文件异常与面向对象",
    "多态概念": "文件异常与面向对象", "集合与字典无序误区": "字典与集合", "enumerate与zip": "流程控制与函数",
    "zip合并序列": "流程控制与函数",
}


def build_curated_questions(rng):
    """把手写概念表转换成标准题目字典。"""
    result = []
    used_stems = set()
    for cat, point, diff, stem, correct, wrongs, expl in CURATED_RAW:
        real_cat = CATEGORY_MAP_RULES.get(point, cat)
        q = make_q(real_cat, point, diff, stem, correct, wrongs, expl, rng)
        if q is not None and stem not in used_stems:
            used_stems.add(stem)
            result.append(q)
    return result


def generate_question_bank(total=10000, seed=20261224, show_progress=True):
    """
    生成 total 道【题干不重复】的四选一单选题。
    组成：约 100 道手写精选概念题 + 剩余由 48 个程序化生成器轮转生成。
    """
    rng = random.Random(seed)
    questions = build_curated_questions(rng)
    seen_stems = {q["question"] for q in questions}
    n_gen = len(PROCEDURAL_GENERATORS)
    index = 0
    max_attempts = total * 40
    attempts = 0
    last_report = -1

    while len(questions) < total and attempts < max_attempts:
        gen_func = PROCEDURAL_GENERATORS[index % n_gen]
        index += 1
        attempts += 1
        try:
            q = gen_func(rng)
        except Exception:
            q = None
        if q is None or q["question"] in seen_stems:
            continue
        seen_stems.add(q["question"])
        q["id"] = len(questions) + 1
        questions.append(q)
        if show_progress and len(questions) // 2000 != last_report:
            last_report = len(questions) // 2000
            print("  已生成 {} / {} 道题...".format(len(questions), total))

    if len(questions) < total:
        raise RuntimeError("题库只生成了 {} 道，未达到目标 {} 道".format(len(questions), total))
    return questions


def save_question_bank(questions, path=BANK_FILE):
    """把题库以 UTF-8 JSON 保存到本地文件。"""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, separators=(",", ":"))


def load_question_bank(auto_build=True):
    """优先读取本地 question_bank.json；没有或损坏则现场生成并保存。"""
    if os.path.exists(BANK_FILE):
        try:
            with open(BANK_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) >= 1000:
                return data
        except (json.JSONDecodeError, OSError):
            pass
    if not auto_build:
        return []
    print("未检测到本地题库文件，正在首次生成 10000 道题（约需几秒，之后会保存到本地）...")
    t0 = time.time()
    bank = generate_question_bank(10000)
    save_question_bank(bank)
    print("题库生成完成，用时 {:.1f} 秒，已保存到：{}".format(time.time() - t0, BANK_FILE))
    return bank


def validate_question_bank(bank):
    """自检题库质量：题干不重复、4 个选项互不相同、答案字母合法、解析非空。"""
    problems = []
    stems = set()
    for idx, q in enumerate(bank):
        tag = "第{}题".format(idx + 1)
        stem = q.get("question", "")
        if stem in stems:
            problems.append(tag + "：题干重复")
        stems.add(stem)
        opts = q.get("options", [])
        if len(opts) != 4 or len(set(opts)) != 4:
            problems.append(tag + "：选项数量不是4个或选项有重复")
        if q.get("answer") not in ("A", "B", "C", "D"):
            problems.append(tag + "：答案字母非法")
        if not q.get("explanation"):
            problems.append(tag + "：缺少解析")
    return problems


class QuestionDeck:
    """抽题器：按类别抽题，并尽量避免同一局游戏反复抽到同一道题。"""

    def __init__(self, bank):
        self.bank = bank
        self.rng = random.Random()
        self.by_category = {}
        for q in bank:
            self.by_category.setdefault(q["category"], []).append(q)
        self.seen_stems = set()

    def draw(self, categories=None):
        """从指定类别列表（None 表示全部类别）中抽一道没见过的题。"""
        if categories is None:
            pool = self.bank
        elif isinstance(categories, str):
            pool = self.by_category.get(categories, self.bank)
        else:
            pool = []
            for cat in categories:
                pool.extend(self.by_category.get(cat, []))
        if not pool:
            pool = self.bank

        fresh = [q for q in pool if q["question"] not in self.seen_stems]
        if not fresh:
            # 这一类题全见过了，重置这批题的标记
            for q in pool:
                self.seen_stems.discard(q["question"])
            fresh = pool
        chosen = self.rng.choice(fresh)
        self.seen_stems.add(chosen["question"])
        return chosen


# ---------------------------------------------------------------------------
# 四、玩家与怪物：用类封装属性，附带少量直观方法练手
# ---------------------------------------------------------------------------

class Player:
    """玩家角色：所有可变列表都在 __init__ 内部新建，避免多个玩家共享同一个列表。"""

    def __init__(self, name):
        self.name = name
        self.level = 1
        self.hp = 100
        self.max_hp = 100
        self.attack = 20
        self.defense = 5
        self.exp = 0
        self.exp_to_next = 50
        self.gold = 0
        self.equipment = []   # 装备名称列表，购买时直接叠加攻防属性
        self.potions = 2      # 生命药水数量（开局送 2 瓶）
        self.defeated = 0     # 击败怪物数量
        self.correct = 0      # 答对题数
        self.answered = 0     # 总答题数

    def is_alive(self):
        return self.hp > 0

    def take_damage(self, amount):
        actual = min(self.hp, max(0, amount))
        self.hp = max(0, self.hp - max(0, amount))
        return actual

    def heal(self, amount):
        actual = min(self.max_hp - self.hp, max(0, amount))
        self.hp += actual
        return actual


class Monster:
    """怪物：包含名称、血量、攻防、奖励以及本题库抽题类别。"""

    def __init__(self, name, hp, attack, defense, exp_reward, gold_reward,
                 stage_title, categories):
        self.name = name
        self.hp = hp
        self.max_hp = hp
        self.attack = attack
        self.defense = defense
        self.exp_reward = exp_reward
        self.gold_reward = gold_reward
        self.stage_title = stage_title
        self.categories = categories

    def is_alive(self):
        return self.hp > 0

    def take_damage(self, amount):
        actual = min(self.hp, max(0, amount))
        self.hp = max(0, self.hp - max(0, amount))
        return actual


# 商店商品表（字典列表）：kind 为 equip 表示装备，potion 表示药水
SHOP_ITEMS = [
    {"name": "生命药水", "price": 25, "attack_bonus": 0, "defense_bonus": 0, "kind": "potion", "desc": "恢复 45 点生命"},
    {"name": "木剑", "price": 30, "attack_bonus": 5, "defense_bonus": 0, "kind": "equip", "desc": "攻击力 +5"},
    {"name": "皮甲", "price": 35, "attack_bonus": 0, "defense_bonus": 3, "kind": "equip", "desc": "防御力 +3"},
    {"name": "铁剑", "price": 55, "attack_bonus": 10, "defense_bonus": 0, "kind": "equip", "desc": "攻击力 +10"},
    {"name": "锁子甲", "price": 65, "attack_bonus": 0, "defense_bonus": 7, "kind": "equip", "desc": "防御力 +7"},
    {"name": "精钢大剑", "price": 95, "attack_bonus": 18, "defense_bonus": 0, "kind": "equip", "desc": "攻击力 +18"},
    {"name": "龙鳞甲", "price": 110, "attack_bonus": 0, "defense_bonus": 12, "kind": "equip", "desc": "防御力 +12"},
]

# 七大关卡（BOSS 强度递增，考点各不相同）
STAGE_TEMPLATES = [
    ("史莱姆·语法小怪", 45, 12, 3, 40, 35, "第1关：基础语法的试炼", ["基础语法与运算"]),
    ("字符串妖精", 65, 16, 5, 55, 45, "第2关：字符串迷雾森林", ["字符串"]),
    ("列表与字典树妖", 85, 19, 6, 70, 60, "第3关：容器结构迷宫", ["列表与元组", "字典与集合"]),
    ("循环函数巨狼", 105, 23, 8, 85, 75, "第4关：循环与函数高塔", ["流程控制与函数"]),
    ("文件与类守卫", 130, 26, 10, 105, 95, "第5关：文件、异常与类遗迹", ["文件异常与面向对象"]),
    ("公共基础魔像", 160, 30, 12, 125, 120, "第6关：公共基础深渊", ["公共基础知识"]),
    ("终焉巨龙·二级考官", 210, 35, 14, 220, 200, "第7关：二级真题终极试炼", None),  # None 表示全科混合
]

CATEGORY_CHOICE_LIST = [
    "基础语法与运算",
    "字符串",
    "列表与元组",
    "字典与集合",
    "流程控制与函数",
    "文件异常与面向对象",
    "公共基础知识",
]



# ---------------------------------------------------------------------------
# 五、错题本：自动收集错题，用 JSON 文件持久化保存
# ---------------------------------------------------------------------------

def load_wrong_book():
    if not os.path.exists(WRONG_FILE):
        return []
    try:
        with open(WRONG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_wrong_book(wrong_list):
    try:
        with open(WRONG_FILE, "w", encoding="utf-8") as f:
            json.dump(wrong_list, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print("  保存错题本失败（不影响本次游戏）：{}".format(e))


def add_wrong(wrong_list, question):
    """按题干去重加入错题本，返回是否为新增。"""
    existing = {q["question"] for q in wrong_list}
    if question["question"] not in existing:
        wrong_list.append(dict(question))
        return True
    return False


# ---------------------------------------------------------------------------
# 六、答题与战斗系统
# ---------------------------------------------------------------------------

def calculate_damage(attack, defense):
    """基础伤害公式：攻击减防御，保底 1 点。"""
    return max(1, attack - defense)


def hp_bar(hp, max_hp, width=12):
    """生成纯 ASCII 血条，任何终端都不会乱码。"""
    ratio = max(0.0, hp / max_hp) if max_hp > 0 else 0.0
    filled = int(round(ratio * width))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def show_combat_status(player, monster):
    print("  {:<10} {} HP {}/{}  攻{} 防{}".format(
        player.name, hp_bar(player.hp, player.max_hp), player.hp, player.max_hp,
        player.attack, player.defense))
    print("  {:<10} {} HP {}/{}  攻{} 防{}".format(
        monster.name, hp_bar(monster.hp, monster.max_hp), monster.hp, monster.max_hp,
        monster.attack, monster.defense))


def show_panel(player):
    print(SUBLINE)
    print("  角色：{}  Lv.{}   经验 {}/{}   金币 {}".format(
        player.name, player.level, player.exp, player.exp_to_next, player.gold))
    print("  生命 {}/{}   攻击 {}   防御 {}   药水 {} 瓶   击败怪物 {} 只".format(
        player.hp, player.max_hp, player.attack, player.defense,
        player.potions, player.defeated))
    print("  装备：{}".format("、".join(player.equipment) if player.equipment else "（暂无）"))
    rate = "0%" if player.answered == 0 else "{:.1f}%".format(100 * player.correct / player.answered)
    print("  答题战绩：{}/{}（正确率 {}）".format(player.correct, player.answered, rate))
    print(SUBLINE)


def present_question(q):
    """打印一道选择题（题干中的代码行自动缩进对齐）。"""
    lines = q["question"].split("\n")
    print("\n【{} | {} | 难度{}】".format(q["category"], q["knowledge_point"], q["difficulty"]))
    print("  " + lines[0])
    for line in lines[1:]:
        print("    " + line.strip())
    for letter, opt in zip("ABCD", q["options"]):
        print("  {}. {}".format(letter, opt))


def ask_question(q):
    """展示题目并读取 A/B/C/D，返回是否答对（不在这里打印解析，交给调用方决定）。"""
    present_question(q)
    choice = read_choice("  请选择答案 (A/B/C/D)：", ["A", "B", "C", "D"])
    return choice == q["answer"]


def show_feedback(q, is_right):
    """答错或练习模式打印详细解析；答对时简短鼓励。"""
    right_text = q["options"]["ABCD".index(q["answer"])]
    if is_right:
        print("  [正确] 回答正确！答案：{}".format(q["answer"]))
    else:
        print("  [错误] 正确答案：{}（{}）".format(q["answer"], right_text))
        print("  解析：" + q["explanation"])


def gain_rewards(player, monster):
    """胜利奖励：加经验金币，并用 while 处理可能的一次连升多级。"""
    player.gold += monster.gold_reward
    player.exp += monster.exp_reward
    player.defeated += 1
    print("\n★ 击败 {}！获得经验 {}、金币 {}。".format(
        monster.name, monster.exp_reward, monster.gold_reward))
    while player.exp >= player.exp_to_next:
        player.exp -= player.exp_to_next
        player.exp_to_next = int(player.exp_to_next * 1.5)
        player.level += 1
        player.max_hp += 20
        player.attack += 5
        player.defense += 2
        healed = player.heal(40)
        print("★ 升级！当前 Lv.{}：攻击+5、防御+2、最大生命+20，生命恢复 {}。".format(
            player.level, healed))


def battle(player, monster, deck, wrong_list):
    """单场回合制战斗：返回 'win'、'lose' 或 'retreat'。"""
    combo = 0

    print("\n" + LINE)
    print("  遭遇 {}！".format(monster.name))
    print("  规则：答题攻击答对 = 高伤暴击且本回合不受反击；答错 = 低伤且被全额反击。")
    print(LINE)

    while player.is_alive() and monster.is_alive():
        print("\n回合开始（连击数：{}）".format(combo))
        show_combat_status(player, monster)
        print("  1. 答题攻击（推荐）   2. 普通攻击（不答题）   3. 喝药水(剩{})   4. 角色面板   5. 撤退".format(player.potions))
        action = read_choice("  你的行动：", ["1", "2", "3", "4", "5"])

        if action == "4":
            show_panel(player)
            continue  # 查看面板不消耗回合

        if action == "3":
            if player.potions <= 0:
                print("  背包里没有生命药水了！可到战斗间隙商店购买。")
                continue  # 不消耗回合
            player.potions -= 1
            healed = player.heal(45)
            print("  喝下药水，恢复 {} 点生命（当前 {}）。".format(healed, player.hp))
            monster_attack_value = calculate_damage(monster.attack, player.defense)
            taken = player.take_damage(monster_attack_value)
            print("  怪物趁你喝药反击，造成 {} 点伤害！".format(taken))

        elif action == "2":
            dmg = calculate_damage(player.attack, monster.defense)
            monster.take_damage(dmg)
            combo = 0
            print("  你挥剑普攻，造成 {} 点伤害。".format(dmg))
            if monster.is_alive():
                taken = player.take_damage(calculate_damage(monster.attack, player.defense))
                print("  {} 反击，对你造成 {} 点伤害！".format(monster.name, taken))

        elif action == "1":
            q = deck.draw(monster.categories)
            player.answered += 1
            is_right = ask_question(q)
            if is_right:
                player.correct += 1
                combo += 1
                base = calculate_damage(player.attack, monster.defense)
                multiplier = 1.8 + min(combo - 1, 5) * 0.1  # 连击加成最高 +50%
                dmg = int(base * multiplier) + 5
                dealt = monster.take_damage(dmg)
                print("  [暴击命中] 造成 {} 点伤害！{} 被击退，本回合无力反击！".format(dealt, monster.name))
                if combo % 3 == 0:
                    healed = player.heal(12)
                    print("  ★ 连对 {} 题触发「顿悟」：额外恢复 {} 点生命！".format(combo, healed))
            else:
                combo = 0
                add_wrong(wrong_list, q)
                base = calculate_damage(player.attack, monster.defense)
                dmg = max(1, base // 2)
                dealt = monster.take_damage(dmg)
                print("  回答失误，仅造成 {} 点伤害。已自动收入错题本。".format(dealt))
                show_feedback(q, False)
                if monster.is_alive():
                    taken = player.take_damage(calculate_damage(monster.attack, player.defense))
                    print("  {} 发起反击，造成 {} 点伤害！".format(monster.name, taken))

        elif action == "5":
            confirm = read_choice("  确定撤退并结束本局闯关吗？(Y/N)：", ["Y", "N"])
            if confirm == "Y":
                return "retreat"

        if not monster.is_alive():
            gain_rewards(player, monster)
            return "win"

    return "lose"


# ---------------------------------------------------------------------------
# 七、升级、商店与闯关模式
# ---------------------------------------------------------------------------

def buy_item(player, item):
    """购买商品：金币不足返回 False；成功扣钱并生效返回 True。"""
    if player.gold < item["price"]:
        return False
    player.gold -= item["price"]
    if item["kind"] == "potion":
        player.potions += 1
        print("  购买成功：生命药水 +1（当前 {} 瓶）。".format(player.potions))
    else:
        player.attack += item["attack_bonus"]
        player.defense += item["defense_bonus"]
        player.equipment.append(item["name"])
        print("  购买成功：【{}】已装备生效（{}）。".format(item["name"], item["desc"]))
    return True


def open_shop(player):
    """营地休整 + 商店购物。"""
    healed = player.heal(25)
    print("\n" + LINE)
    print("  【营地休整】篝火旁稍作休息，恢复生命 {} 点（当前 {}/{}）。".format(
        healed, player.hp, player.max_hp))
    print("  欢迎来到补给商店！当前金币：{}  |  攻击 {}  防御 {}".format(
        player.gold, player.attack, player.defense))
    print(LINE)
    while True:
        print("  你的金币：{}   药水：{}   生命：{}/{}".format(
            player.gold, player.potions, player.hp, player.max_hp))
        for idx, item in enumerate(SHOP_ITEMS, start=1):
            print("  {}. {:<6} 价格 {:>3} 金币  -  {}".format(
                idx, item["name"], item["price"], item["desc"]))
        print("  0. 离开商店，准备下一场战斗")
        choice = read_int("  选择商品编号：", 0, len(SHOP_ITEMS))
        if choice == 0:
            return
        item = SHOP_ITEMS[choice - 1]
        if not buy_item(player, item):
            print("  金币不足！需要 {} 金币，你还差 {} 金币。".format(
                item["price"], item["price"] - player.gold))


def show_summary(player, result_text):
    """战绩结算页面。"""
    print("\n" + LINE)
    print("  ★★★ 冒险战绩结算 ★★★")
    print(LINE)
    print("  最终结局：{}".format(result_text))
    print("  玩家姓名：{}    最终等级：Lv.{}".format(player.name, player.level))
    print("  击败怪物：{} / {} 只".format(player.defeated, len(STAGE_TEMPLATES)))
    print("  剩余血量：{} / {}    金币：{}".format(player.hp, player.max_hp, player.gold))
    print("  攻击/防御：{}/{}    剩余药水：{}".format(
        player.attack, player.defense, player.potions))
    print("  拥有装备：{}".format("、".join(player.equipment) if player.equipment else "无"))
    rate = "0.0%" if player.answered == 0 else "{:.1f}%".format(100 * player.correct / player.answered)
    print("  答题正确：{} / {} 题（正确率 {}）".format(player.correct, player.answered, rate))
    print(LINE)


def adventure_mode(deck, wrong_list):
    """闯关模式主流程：7 个关卡依次推进，战斗间隙进商店。"""
    print("\n" + LINE)
    print("  欢迎来到【Python 二级通关勇者】闯关模式！")
    print("  考试小提示：二级 Python 满分 100（选择 40 + 操作 60），合格需总分 >=60 且选择题 >=20。")
    print(LINE)
    name = input("  请输入勇者姓名（直接回车默认「小萌新」）：").strip() or "小萌新"
    player = Player(name)
    result_text = "挑战失败（生命归零）"

    for stage_index, tpl in enumerate(STAGE_TEMPLATES):
        name_m, hp, atk, dfn, exp, gold, title, cats = tpl
        monster = Monster(name_m, hp, atk, dfn, exp, gold, title, cats)
        print("\n" + title)
        print("  镇守怪物：{}  HP={}  攻击={}  防御={}".format(name_m, hp, atk, dfn))
        print("  本关考点：{}".format("全科随机混合" if cats is None else "、".join(cats)))
        pause()

        outcome = battle(player, monster, deck, wrong_list)
        if outcome == "win":
            if stage_index == len(STAGE_TEMPLATES) - 1:
                result_text = "通关成功！你是真正的 Python 勇者！"
            else:
                # 战斗间隙：营地休整恢复少量生命 + 进商店买装备
                open_shop(player)
            continue
        if outcome == "retreat":
            result_text = "主动撤退，冒险结束"
        break

    show_summary(player, result_text)
    save_wrong_book(wrong_list)
    pause()


# ---------------------------------------------------------------------------
# 八、专项刷题、错题本与模拟考试
# ---------------------------------------------------------------------------

def quiz_practice_mode(deck, wrong_list):
    print("\n" + LINE)
    print("  【专项刷题模式】答错自动进错题本，立即给出详细解析")
    for i, cat in enumerate(CATEGORY_CHOICE_LIST, start=1):
        print("  {}. {}".format(i, cat))
    print("  8. 全部类别混合")
    print("  0. 返回主菜单")
    pick = read_int("  选择练习类别：", 0, 8)
    if pick == 0:
        return
    cats = None if pick == 8 else [CATEGORY_CHOICE_LIST[pick - 1]]
    count = read_int("  本次刷多少道题？(1-100，直接回车默认 10)：", 1, 100, default=10)

    right_num = 0
    point_stats = {}  # 知识点 -> [答对数, 总题数]
    for i in range(1, count + 1):
        print("\n" + SUBLINE)
        print("第 {}/{} 题（当前答对 {} 题）".format(i, count, right_num))
        q = deck.draw(cats)
        ok = ask_question(q)
        if ok:
            right_num += 1
        else:
            add_wrong(wrong_list, q)
        st = point_stats.setdefault(q["knowledge_point"], [0, 0])
        st[1] += 1
        if ok:
            st[0] += 1
        show_feedback(q, ok)

    print("\n" + LINE)
    print("  专项练习结束：共 {} 题，答对 {} 题，正确率 {:.1f}%".format(
        count, right_num, 100 * right_num / count))
    print("  知识点掌握情况：")
    for point, (r, t) in point_stats.items():
        print("    - {}：{}/{}".format(point, r, t))
    print(LINE)
    save_wrong_book(wrong_list)
    pause()


def wrong_book_mode(wrong_list):
    print("\n" + LINE)
    print("  【错题本】当前共收录 {} 道错题".format(len(wrong_list)))
    if not wrong_list:
        pause()
        return
    print("  1. 重做全部错题（答对一题自动移出，答错保留并看解析）")
    print("  2. 随机重练 10 道错题")
    print("  3. 清空错题本")
    print("  0. 返回主菜单")
    choice = read_choice("  请选择：", ["1", "2", "3", "0"])
    if choice == "0":
        return
    if choice == "3":
        if read_choice("  确定清空全部错题吗？(Y/N)：", ["Y", "N"]) == "Y":
            wrong_list.clear()
            save_wrong_book(wrong_list)
            print("  错题本已清空。")
        return

    if choice == "2":
        batch = random.sample(wrong_list, min(10, len(wrong_list)))
    else:
        batch = list(wrong_list)

    removed = 0
    for i, q in enumerate(batch, start=1):
        print("\n" + SUBLINE)
        print("错题重练 {}/{}".format(i, len(batch)))
        ok = ask_question(q)
        show_feedback(q, ok)
        if ok:
            # 按题干找到原列表中的对应项删除
            for idx, item in enumerate(wrong_list):
                if item["question"] == q["question"]:
                    wrong_list.pop(idx)
                    removed += 1
                    break
            print("  该题已移出错题本！")
    save_wrong_book(wrong_list)
    print("\n本次重练共掌握并移除 {} 道题，错题本剩余 {} 道。".format(removed, len(wrong_list)))
    pause()


def mock_exam_mode(deck, wrong_list):
    """模拟正式二级选择题部分：40 题（10 公共基础 + 30 Python）。"""
    print("\n" + LINE)
    print("  【模拟考试：选择题部分（40 分）】")
    print("  题型：1-10 题为公共基础知识，11-40 题为 Python 语言专业题，每题 1 分。")
    print("  官方规则：二级 Python 属于语言类，合格要求【总分 >=60 且 选择题 >=20 分】。")
    print("  注意：正式考试总分 100 = 选择题 40 + 操作题 60，本模拟只考核选择题。")
    if read_choice("  准备好开始计时考试了吗？(Y 开始 / N 返回)：", ["Y", "N"]) == "N":
        return

    rng = random.Random()
    pub_pool = deck.by_category.get("公共基础知识", [])
    py_pool = [q for q in deck.bank if q["category"] != "公共基础知识"]
    # 为考试抽样时专门避开重复的题干
    pub_sample = rng.sample(pub_pool, min(10, len(pub_pool)))
    used = {q["question"] for q in pub_sample}
    py_sample = []
    for q in rng.sample(py_pool, min(len(py_pool), 2000)):
        if q["question"] not in used:
            used.add(q["question"])
            py_sample.append(q)
            if len(py_sample) == 30:
                break

    exam_questions = pub_sample + py_sample
    answers = [None] * len(exam_questions)
    start_time = time.time()

    for i, q in enumerate(exam_questions):
        print("\n" + SUBLINE)
        print("第 {}/40 题".format(i + 1))
        present_question(q)
        while True:
            choice = read_choice("  请选择答案（A/B/C/D，输入 Q 提前交卷）：",
                                 ["A", "B", "C", "D", "Q"])
            if choice != "Q":
                answers[i] = choice
                break
            if read_choice("  确认提前交卷？未作答题目按 0 分计 (Y/N)：", ["Y", "N"]) == "Y":
                break
        if choice == "Q" and answers[i] is None:
            break

    elapsed_min = (time.time() - start_time) / 60.0
    score = 0
    pub_score = 0
    wrong_items = []
    for i, q in enumerate(exam_questions):
        if answers[i] is not None and answers[i] == q["answer"]:
            score += 1
            if i < 10:
                pub_score += 1
        else:
            wrong_items.append(q)
            add_wrong(wrong_list, q)
    save_wrong_book(wrong_list)

    print("\n" + LINE)
    print("  ★ 模拟考试交卷（用时 {:.1f} 分钟，正式考试全卷限时 120 分钟）".format(elapsed_min))
    print("  选择题得分：{} / 40 分   （其中公共基础 {} / 10 分，Python 专业 {} / 30 分）".format(
        score, pub_score, score - pub_score))
    if score >= 20:
        print("  结论：选择题部分已达到 >=20 分的获证硬指标！接下来重点刷【编程上机实操】冲 60+ 总分。")
    else:
        print("  结论：选择题未达 20 分及格线（即使操作题满分也难拿证）！建议先用【专项刷题】和【错题本】补强。")
    print(LINE)

    if wrong_items and read_choice("  是否查看本次错题解析？(Y/N)：", ["Y", "N"]) == "Y":
        for idx, q in enumerate(wrong_items, start=1):
            print("\n错题 {}：{}".format(idx, q["question"]))
            show_feedback(q, False)
    pause()


# ---------------------------------------------------------------------------
# 九、编程上机实操：15 道二级高频编程大题 + 子进程限时判题
# 每题格式：题目说明、初始模板、参考代码、解析、测试表达式与期望结果
# ---------------------------------------------------------------------------

CODING_TASKS = [
    {
        "id": 1, "title": "斐波那契数列", "point": "循环/递推基础",
        "func_name": "fib",
        "desc": "编写函数 fib(n)：返回斐波那契数列第 n 项（规定第 1 项为 1，第 2 项为 1，从第 3 项起为前两项之和）。当 n <= 0 时返回 0。",
        "stub": "def fib(n):\n    # 请在这里编写代码\n    pass\n",
        "ref": "def fib(n):\n    if n <= 0:\n        return 0\n    a, b = 1, 1\n    for _ in range(n - 1):\n        a, b = b, a + b\n    return a\n",
        "hint": "用两个变量 a、b 表示前两项，循环 n-1 次执行 a, b = b, a+b。",
        "explain": "Python 元组赋值 a, b = b, a+b 无需借助第三个临时变量就能同时更新两项，是二级操作题常客。",
        "tests": [("fib(1)", 1), ("fib(2)", 1), ("fib(6)", 8), ("fib(10)", 55), ("fib(0)", 0)],
    },
    {
        "id": 2, "title": "判断素数", "point": "循环与条件、数学",
        "func_name": "is_prime",
        "desc": "编写函数 is_prime(n)：若正整数 n 是素数返回 True，否则返回 False。注意 1 不是素数，2 是素数。",
        "stub": "def is_prime(n):\n    # 请在这里编写代码\n    pass\n",
        "ref": "def is_prime(n):\n    if n < 2:\n        return False\n    for i in range(2, int(n ** 0.5) + 1):\n        if n % i == 0:\n            return False\n    return True\n",
        "hint": "只需检查 2 到 n 的平方根之间有没有因数；一旦找到就立即 return False。",
        "explain": "判断素数必须单独处理 n < 2 的情况；找到第一个因数马上 return False 可以提高效率。",
        "tests": [("is_prime(1)", False), ("is_prime(2)", True), ("is_prime(17)", True), ("is_prime(25)", False), ("is_prime(97)", True)],
    },
    {
        "id": 3, "title": "回文判断", "point": "字符串切片",
        "func_name": "is_palindrome",
        "desc": "编写函数 is_palindrome(s)：判断字符串 s 是否为回文（正读反读完全相同），是返回 True，否则 False。",
        "stub": "def is_palindrome(s):\n    pass\n",
        "ref": "def is_palindrome(s):\n    return s == s[::-1]\n",
        "hint": "利用切片步长 -1 反转字符串再比较。",
        "explain": "s[::-1] 是字符串反转的最简写法；比较字符串内容用 ==。",
        "tests": [("is_palindrome('level')", True), ("is_palindrome('python')", False), ("is_palindrome('上海自来水来自海上')", True), ("is_palindrome('')", True)],
    },
    {
        "id": 4, "title": "最大公约数", "point": "while循环与取余",
        "func_name": "gcd",
        "desc": "编写函数 gcd(a, b)：返回两个非负整数 a、b 的最大公约数（规定 gcd(0, b) = b）。",
        "stub": "def gcd(a, b):\n    pass\n",
        "ref": "def gcd(a, b):\n    while b != 0:\n        a, b = b, a % b\n    return a\n",
        "hint": "辗转相除法：只要 b 不为 0，就不断更新 (a, b) 为 (b, a%b)。",
        "explain": "欧几里得算法（辗转相除）核心循环：while b: a, b = b, a % b，循环结束时 a 就是最大公约数。",
        "tests": [("gcd(12, 18)", 6), ("gcd(7, 13)", 1), ("gcd(0, 5)", 5), ("gcd(100, 75)", 25)],
    },
    {
        "id": 5, "title": "列表去重保持原顺序", "point": "列表与成员判断",
        "func_name": "unique_keep_order",
        "desc": "编写函数 unique_keep_order(lst)：去除列表中的重复元素，保持元素【第一次出现】的先后顺序，返回新列表。",
        "stub": "def unique_keep_order(lst):\n    pass\n",
        "ref": "def unique_keep_order(lst):\n    result = []\n    for x in lst:\n        if x not in result:\n            result.append(x)\n    return result\n",
        "hint": "不能直接 sorted(set(lst))（会改变原顺序），用新列表配合 not in 判断。",
        "explain": "去重保序是经典陷阱题：list(set(lst)) 虽然去重，但 set 无序会打乱原有顺序，不能得分。",
        "tests": [("unique_keep_order([3, 1, 3, 2, 1])", [3, 1, 2]), ("unique_keep_order([])", []), ("unique_keep_order(['a', 'b', 'a'])", ["a", "b"])],
    },
    {
        "id": 6, "title": "冒泡排序", "point": "双重循环与交换",
        "func_name": "bubble_sort",
        "desc": "编写函数 bubble_sort(lst)：用冒泡排序思想返回一个升序排列的新列表，【不要修改原列表 lst】。",
        "stub": "def bubble_sort(lst):\n    pass\n",
        "ref": "def bubble_sort(lst):\n    arr = lst[:]\n    n = len(arr)\n    for i in range(n - 1):\n        for j in range(n - 1 - i):\n            if arr[j] > arr[j + 1]:\n                arr[j], arr[j + 1] = arr[j + 1], arr[j]\n    return arr\n",
        "hint": "先复制 arr = lst[:]，外层控制趟数，内层把相邻逆序元素两两交换。",
        "explain": "二级经常要求用指定算法（如冒泡）排序，直接调 .sort() 可能拿不到过程分；切片复制可避免改动原列表。",
        "tests": [("bubble_sort([5, 2, 8, 1])", [1, 2, 5, 8]), ("bubble_sort([3, 3, 1])", [1, 3, 3]), ("bubble_sort([])", [])],
    },
    {
        "id": 7, "title": "二分查找", "point": "while与折半思想",
        "func_name": "binary_search",
        "desc": "编写函数 binary_search(lst, target)：在已升序排列的列表 lst 中查找 target，找到返回其下标（保证不存在重复值），找不到返回 -1。",
        "stub": "def binary_search(lst, target):\n    pass\n",
        "ref": "def binary_search(lst, target):\n    low, high = 0, len(lst) - 1\n    while low <= high:\n        mid = (low + high) // 2\n        if lst[mid] == target:\n            return mid\n        elif lst[mid] < target:\n            low = mid + 1\n        else:\n            high = mid - 1\n    return -1\n",
        "hint": "维护左右边界 low、high，循环条件是 low <= high，每次取中间 mid 排除一半。",
        "explain": "注意 low/high 更新为 mid+1 和 mid-1（因为 mid 本身已经比较过了），循环条件是 <=。",
        "tests": [("binary_search([1, 3, 5, 7, 9], 7)", 3), ("binary_search([1, 3, 5, 7, 9], 4)", -1), ("binary_search([], 2)", -1), ("binary_search([2], 2)", 0)],
    },
    {
        "id": 8, "title": "统计字符类型个数", "point": "字典计数与字符串方法",
        "func_name": "count_chars",
        "desc": "编写函数 count_chars(s)：统计字符串 s 中大写字母、小写字母、数字的个数，返回字典 {'upper': 大写数, 'lower': 小写数, 'digit': 数字数}。",
        "stub": "def count_chars(s):\n    pass\n",
        "ref": "def count_chars(s):\n    d = {'upper': 0, 'lower': 0, 'digit': 0}\n    for ch in s:\n        if ch.isupper():\n            d['upper'] += 1\n        elif ch.islower():\n            d['lower'] += 1\n        elif ch.isdigit():\n            d['digit'] += 1\n    return d\n",
        "hint": "用字典存三个键，用 isupper()、islower()、isdigit() 判断每个字符。",
        "explain": "字典键名必须与题目完全一致；字符方法 isupper/islower/isdigit 返回布尔值，注意其它符号（如空格标点）不计入。",
        "tests": [("count_chars('AbC12!x')", {"upper": 2, "lower": 2, "digit": 2}), ("count_chars('')", {"upper": 0, "lower": 0, "digit": 0})],
    },
    {
        "id": 9, "title": "词频统计最高频词", "point": "字典遍历与max",
        "func_name": "most_frequent",
        "desc": "编写函数 most_frequent(words)：给定非空字符串列表 words，返回其中出现次数最多的单词（测试数据保证最高频单词唯一）。",
        "stub": "def most_frequent(words):\n    pass\n",
        "ref": "def most_frequent(words):\n    count = {}\n    for w in words:\n        count[w] = count.get(w, 0) + 1\n    return max(count, key=lambda k: count[k])\n",
        "hint": "先用字典统计词频，再用 max(字典, key=字典.get) 找出对应值最大的键。",
        "explain": "dict.get(w, 0)+1 是词频统计万能模板；max(d, key=d.get) 按字典的值找最大的键。",
        "tests": [("most_frequent(['a', 'b', 'a', 'c', 'a'])", "a"), ("most_frequent(['py', 'py', 'cpp', 'java', 'py'])", "py")],
    },
    {
        "id": 10, "title": "水仙花数", "point": "数位拆分与推导",
        "func_name": "narcissus",
        "desc": "编写函数 narcissus()：返回 100 到 999 之间所有的「水仙花数」组成的升序列表（水仙花数指各位数字的立方和等于它本身的数，如 153 = 1³+5³+3³）。",
        "stub": "def narcissus():\n    pass\n",
        "ref": "def narcissus():\n    result = []\n    for n in range(100, 1000):\n        a, b, c = n // 100, (n // 10) % 10, n % 10\n        if a**3 + b**3 + c**3 == n:\n            result.append(n)\n    return result\n",
        "hint": "百位 n//100，十位 (n//10)%10，个位 n%10。",
        "explain": "整除和取余配合拆分整数各位数字是二级高频手法；也可以用字符串 s=str(n) 后 int(s[0]) 拆分。",
        "tests": [("narcissus()", [153, 370, 371, 407])],
    },
    {
        "id": 11, "title": "杨辉三角", "point": "二维列表构造",
        "func_name": "yanghui",
        "desc": "编写函数 yanghui(n)：返回杨辉三角前 n 行（n >= 1），每一行是一个列表。例如 n=3 返回 [[1], [1, 1], [1, 2, 1]]。",
        "stub": "def yanghui(n):\n    pass\n",
        "ref": "def yanghui(n):\n    tri = []\n    for i in range(n):\n        row = [1] * (i + 1)\n        for j in range(1, i):\n            row[j] = tri[i - 1][j - 1] + tri[i - 1][j]\n        tri.append(row)\n    return tri\n",
        "hint": "每一行首尾都是 1，中间元素等于上一行相邻两个数之和。",
        "explain": "注意 inner loop 范围 range(1, i) 只更新非首尾位置，上一行对应下标 tri[i-1][j-1] 与 tri[i-1][j]。",
        "tests": [("yanghui(1)", [[1]]), ("yanghui(4)", [[1], [1, 1], [1, 2, 1], [1, 3, 3, 1]])],
    },
    {
        "id": 12, "title": "成绩等级划分", "point": "多分支条件边界",
        "func_name": "score_level",
        "desc": "编写函数 score_level(score)：按成绩返回等级：90 分及以上 'A'，80-89 'B'，70-79 'C'，60-69 'D'，60 以下 'E'。",
        "stub": "def score_level(score):\n    pass\n",
        "ref": "def score_level(score):\n    if score >= 90:\n        return 'A'\n    elif score >= 80:\n        return 'B'\n    elif score >= 70:\n        return 'C'\n    elif score >= 60:\n        return 'D'\n    else:\n        return 'E'\n",
        "hint": "从高到低用 if...elif 依次判断下限即可，无需写上下双边界。",
        "explain": "elif 互斥分支会自动排除上面已满足的情况，从高到低判断下限最简洁且不易出错。",
        "tests": [("score_level(90)", "A"), ("score_level(89)", "B"), ("score_level(60)", "D"), ("score_level(59)", "E")],
    },
    {
        "id": 13, "title": "求第二大的不同整数", "point": "列表遍历与去重排序",
        "func_name": "second_max",
        "desc": "编写函数 second_max(lst)：返回列表中第二大的不同整数值（即去重后从大到小排第 2 的数）；如果不足两个不同整数则返回 None。",
        "stub": "def second_max(lst):\n    pass\n",
        "ref": "def second_max(lst):\n    unique = sorted(set(lst), reverse=True)\n    return unique[1] if len(unique) >= 2 else None\n",
        "hint": "先 set 去重、再 sorted(reverse=True) 降序排列，检查长度后取下标 1。",
        "explain": "别直接用 sorted(lst)[-2]：若列表为 [5, 5]，最大是 5 但没有第二大，排序后倒数第 2 也是 5 会算错！",
        "tests": [("second_max([1, 3, 2])", 2), ("second_max([5, 5])", None), ("second_max([4, 9, 7, 9])", 7)],
    },
    {
        "id": 14, "title": "凯撒密码移位", "point": "字符串与ord/chr",
        "func_name": "caesar",
        "desc": "编写函数 caesar(s, k)：把字符串 s 中的小写英文字母向后循环移动 k 位（k >= 0），非小写字母保持不变。例如 'xyz' 移动 1 位变为 'yza'。",
        "stub": "def caesar(s, k):\n    pass\n",
        "ref": "def caesar(s, k):\n    out = []\n    for ch in s:\n        if 'a' <= ch <= 'z':\n            out.append(chr((ord(ch) - ord('a') + k) % 26 + ord('a')))\n        else:\n            out.append(ch)\n    return ''.join(out)\n",
        "hint": "先转偏移量 ord(ch) - 97，加 k 后对 26 取余，再加 97 转回字符。",
        "explain": "关键公式 (ord(ch) - ord('a') + k) % 26 + ord('a')，% 26 保证字母表循环回绕；最后 join 拼接字符串列表。",
        "tests": [("caesar('abcz', 3)", "defc"), ("caesar('xyz', 1)", "yza"), ("caesar('Hello', 2)", "Hgnnq")],
    },
    {
        "id": 15, "title": "银行账户类设计", "point": "面向对象与self",
        "func_name": "BankAccount",
        "desc": "定义类 BankAccount：__init__(self, balance=0) 初始化属性 self.balance；方法 deposit(self, amount) 存入金额（amount>0）不返回值；方法 withdraw(self, amount) 取款，余额充足则扣款并返回 True，余额不足则余额不变并返回 False。",
        "stub": "class BankAccount:\n    def __init__(self, balance=0):\n        pass\n",
        "ref": "class BankAccount:\n    def __init__(self, balance=0):\n        self.balance = balance\n    def deposit(self, amount):\n        if amount > 0:\n            self.balance += amount\n    def withdraw(self, amount):\n        if amount <= self.balance:\n            self.balance -= amount\n            return True\n        return False\n",
        "hint": "实例属性必须写 self.balance；取款分支里注意成功返回 True、失败返回 False 且不能扣钱。",
        "explain": "面向对象是二级 Python 必考内容，重点检查 self.属性名、默认参数 balance=0 以及返回值布尔 True/False。",
        "tests": [
            ("(lambda b: (b.deposit(100), b.balance)[-1])(BankAccount(20))", 120),
            ("(lambda b: (b.withdraw(50), b.balance)[-1])(BankAccount(30))", 30),
            ("BankAccount(10).withdraw(5)", True),
        ],
    },
]


# 判题测试运行器脚本（在独立子进程中运行，加超时限制，避免死循环卡死游戏）
RUNNER_TEMPLATE = '''# -*- coding: utf-8 -*-
import runpy, json, sys

ns = runpy.run_path(r"{file_path}")
results = []

def check(desc, expr, expected):
    try:
        got = eval(expr, ns, ns)
        ok = (got == expected) and (type(got) is type(expected))
        results.append({{"desc": desc, "pass": bool(ok), "got": repr(got), "expected": repr(expected)}})
    except Exception as e:
        results.append({{"desc": desc, "pass": False, "got": type(e).__name__ + ": " + str(e), "expected": repr(expected)}})

{checks}

print("===JSON_RESULT===")
print(json.dumps(results))
'''


def run_code_task(file_path, task):
    """在独立 Python 子进程中运行测试用例，返回 (结果列表或None, 错误信息)。"""
    checks = "\n".join(
        "check({}, {}, {})".format(repr("测试调用 " + expr), repr(expr), repr(expected))
        for expr, expected in task["tests"]
    )
    script = RUNNER_TEMPLATE.format(file_path=file_path, checks=checks)
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, timeout=8,
        )
    except subprocess.TimeoutExpired:
        return None, "运行超过 8 秒被强制终止：很可能存在死循环（检查 while 条件是否有变量更新）！"
    except Exception as e:
        return None, "无法启动 Python 解释器：{}".format(e)

    # 用 ASCII 编码读取 stdout（json.dumps 默认 ensure_ascii=True 转义中文），跨平台不乱码
    out_text = proc.stdout.decode("utf-8", errors="replace")
    err_text = proc.stderr.decode("utf-8", errors="replace")
    if "===JSON_RESULT===" not in out_text:
        detail = err_text.strip()[-1500:] if err_text.strip() else out_text.strip()[-800:]
        return None, "代码运行报错（通常是语法错误或缺少函数名）：\n" + detail
    json_part = out_text.split("===JSON_RESULT===")[-1].strip()
    try:
        return json.loads(json_part), None
    except json.JSONDecodeError:
        return None, "判题结果解析异常：\n" + json_part


def write_starter_file(file_path, task, overwrite=False):
    """把题目初始模板写入练习文件（已存在且不要求覆盖时保留用户代码）。"""
    if overwrite or not os.path.exists(file_path):
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("# -*- coding: utf-8 -*-\n# 题目 {}：{}\n# 要求：{}\n\n{}".format(
                task["id"], task["title"], task["desc"], task["stub"]))


def open_in_idle(file_path):
    """尝试用 Python 自带 IDLE 打开练习文件（不阻塞游戏）；失败则打印手动打开方法。"""
    try:
        subprocess.Popen([sys.executable, "-m", "idlelib", file_path],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("  已尝试启动 IDLE 打开文件。如果窗口没弹出，请手动用 IDLE 打开：\n  " + file_path)
    except Exception:
        print("  未能自动启动 IDLE，请手动找到该文件并用 IDLE 打开：\n  " + file_path)


def coding_practice_mode():
    os.makedirs(PRACTICE_DIR, exist_ok=True)
    while True:
        print("\n" + LINE)
        print("  【编程上机实操】练习目录：{}".format(PRACTICE_DIR))
        for task in CODING_TASKS:
            fpath = os.path.join(PRACTICE_DIR, "task_{:02d}.py".format(task["id"]))
            flag = "（已有代码文件）" if os.path.exists(fpath) else ""
            print("  {:>2}. {:<14} 考点：{}{}".format(task["id"], task["title"], task["point"], flag))
        print("  0. 返回主菜单")
        pick = read_int("  选择题目编号：", 0, len(CODING_TASKS))
        if pick == 0:
            return
        task = next(t for t in CODING_TASKS if t["id"] == pick)
        fpath = os.path.join(PRACTICE_DIR, "task_{:02d}.py".format(task["id"]))

        if os.path.exists(fpath):
            ans = read_choice("  检测到已有文件，保留你的代码(1) 还是 重置为初始模板(2)？", ["1", "2"])
            write_starter_file(fpath, task, overwrite=(ans == "2"))
        else:
            write_starter_file(fpath, task, overwrite=True)
            print("  已为你创建初始代码文件：\n  " + fpath)

        while True:
            print("\n" + SUBLINE)
            print("题目 {}：{}  【考点：{}】".format(task["id"], task["title"], task["point"]))
            print(task["desc"])
            print("文件位置：" + fpath)
            print("  1. 提交判题   2. 用 IDLE 打开文件   3. 查看提示   4. 查看参考代码与解析")
            print("  5. 重置为初始模板   0. 返回题目列表")
            sub = read_choice("  请选择操作：", ["1", "2", "3", "4", "5", "0"])
            if sub == "0":
                break
            if sub == "2":
                open_in_idle(fpath)
            elif sub == "3":
                print("  【提示】" + task["hint"])
            elif sub == "4":
                print("\n  【参考代码】\n" + task["ref"])
                print("  【解析】" + task["explain"])
            elif sub == "5":
                if read_choice("  确定覆盖你当前写的代码吗？(Y/N)：", ["Y", "N"]) == "Y":
                    write_starter_file(fpath, task, overwrite=True)
                    print("  已重置为初始模板。")
            elif sub == "1":
                print("  正在调用 Python 解释器运行测试用例...")
                results, err = run_code_task(fpath, task)
                if err is not None:
                    print("  [运行失败] " + err)
                    continue
                passed = sum(1 for r in results if r["pass"])
                print("  测试结果：通过 {}/{} 组".format(passed, len(results)))
                for r in results:
                    if r["pass"]:
                        print("    [通过] " + r["desc"])
                    else:
                        print("    [未过] {}".format(r["desc"]))
                        print("           你的结果：{}    期望结果：{}".format(r["got"], r["expected"]))
                if passed == len(results):
                    print("  ★ 恭喜全部测试通过！你可以对照参考代码看看有没有更简洁的写法：")
                    print(task["ref"])


# ---------------------------------------------------------------------------
# 十、题库管理与自动自检
# ---------------------------------------------------------------------------

def bank_manager_mode():
    bank = load_question_bank()
    print("\n" + LINE)
    print("  【题库管理】当前加载题目总数：{}".format(len(bank)))
    print("  题库文件位置：" + BANK_FILE)
    for cat in CATEGORIES:
        count = sum(1 for q in bank if q["category"] == cat)
        print("    - {}：{} 题".format(cat, count))
    print("  1. 重新生成 10000 道题并保存到 question_bank.json（会覆盖题库文件，不影响错题本）")
    print("  0. 返回主菜单")
    choice = read_choice("  请选择：", ["1", "0"])
    if choice == "1":
        t0 = time.time()
        new_bank = generate_question_bank(10000, seed=int(time.time()) % 100000000)
        problems = validate_question_bank(new_bank)
        save_question_bank(new_bank)
        print("  完成！生成 {} 道题，用时 {:.1f} 秒，质量校验问题数：{}。".format(
            len(new_bank), time.time() - t0, len(problems)))
        print("  题库文件已更新。重新进入游戏主菜单后会自动加载新题库。")


def self_test():
    """自动测试：验证核心类与函数、题库生成与质量、所有编程题参考答案与测试用例一致性。"""
    print("=" * 60)
    print("开始运行 game.py 自动自检...")
    print("=" * 60)

    # 1. 测试伤害计算与角色类
    assert calculate_damage(20, 3) == 17
    assert calculate_damage(5, 10) == 1  # 保底伤害
    p1 = Player("测试甲")
    p2 = Player("测试乙")
    p1.equipment.append("木剑")
    assert p2.equipment == [], "不同玩家的装备列表不能共享！"
    p1.take_damage(999)
    assert p1.hp == 0 and not p1.is_alive()
    p1.heal(45)
    assert p1.hp == 45 and p1.is_alive()
    print("[通过] 玩家/怪物类、伤害公式、列表隔离测试")

    # 2. 测试商店购买
    p1.gold = 30
    assert buy_item(p1, SHOP_ITEMS[1]) is True  # 木剑 30
    assert p1.gold == 0 and p1.attack == 25 and "木剑" in p1.equipment
    assert buy_item(p1, SHOP_ITEMS[0]) is False  # 金币不够买药水
    print("[通过] 商店购买逻辑测试")

    # 3. 测试完整 10000 道题库生成与质量校验
    t0 = time.time()
    bank = generate_question_bank(10000, seed=20261224, show_progress=False)
    t1 = time.time()
    problems = validate_question_bank(bank)
    assert len(bank) == 10000
    assert problems == [], "题库质量问题示例：{}".format(problems[:5])
    pub_count = sum(1 for q in bank if q["category"] == "公共基础知识")
    print("[通过] 10000 道题库生成成功：用时 {:.2f} 秒，重复/选项/解析问题 {} 个，公共基础题 {} 道".format(
        t1 - t0, len(problems), pub_count))

    # 4. 测试抽题器
    deck = QuestionDeck(bank)
    drawn = [deck.draw(["字符串"]) for _ in range(50)]
    assert all(q["category"] == "字符串" for q in drawn)
    assert len({q["question"] for q in drawn}) == 50, "抽题器 50 次抽题不应出现重复"
    print("[通过] 分类抽题与去重测试")

    # 5. 测试所有编程题的参考答案能否通过测试用例
    with tempfile.TemporaryDirectory() as tmp:
        for task in CODING_TASKS:
            fpath = os.path.join(tmp, "task_{}.py".format(task["id"]))
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(task["ref"])
            results, err = run_code_task(fpath, task)
            assert err is None, "任务 {} 报错：{}".format(task["id"], err)
            failed = [r for r in results if not r["pass"]]
            assert not failed, "任务 {} 参考答案未通过测试：{}".format(task["id"], failed)
    print("[通过] 全部 {} 道编程实操题的参考代码与判题用例一致性测试".format(len(CODING_TASKS)))

    print("\n全部自检通过！游戏核心逻辑、10000 题库生成器和上机判题系统均工作正常。")


# ---------------------------------------------------------------------------
# 十一、主菜单与程序入口
# ---------------------------------------------------------------------------

def main():
    # 支持命令行参数直接生成题库或自检（不进入交互菜单）
    if "--self-test" in sys.argv:
        self_test()
        return
    if "--build-bank" in sys.argv:
        t0 = time.time()
        bank = generate_question_bank(10000)
        save_question_bank(bank)
        print("10000 道题库已生成并保存到：{}（用时 {:.1f} 秒）".format(BANK_FILE, time.time() - t0))
        return

    print(LINE)
    print("  Python 二级通关勇者  |  刷题打怪 + 10000 题库 + 上机实操")
    print(LINE)
    bank = load_question_bank()
    deck = QuestionDeck(bank)
    wrong_list = load_wrong_book()
    print("  题库就绪：{} 道题  |  当前错题本：{} 道题".format(len(bank), len(wrong_list)))

    while True:
        print("\n" + LINE)
        print("  主菜单   （题库 {} 题  |  错题本 {} 题）".format(len(deck.bank), len(wrong_list)))
        print(LINE)
        print("  1. 闯关打怪（答题暴击 + 升级 + 商店，7 大关卡通关二级）")
        print("  2. 专项刷题（按知识点分类自由练习，立即看解析）")
        print("  3. 错题本（重做错题，答对自动移出）")
        print("  4. 模拟考试（40 道选择 = 10 公共基础 + 30 Python，计时评分）")
        print("  5. 编程上机实操（15 道二级大题，自动限时判题）")
        print("  6. 题库管理（查看分布 / 重新生成导出 10000 题 JSON）")
        print("  0. 退出游戏（自动保存错题本）")
        choice = read_choice("  请选择功能：", ["1", "2", "3", "4", "5", "6", "0"])

        if choice == "1":
            adventure_mode(deck, wrong_list)
        elif choice == "2":
            quiz_practice_mode(deck, wrong_list)
        elif choice == "3":
            wrong_book_mode(wrong_list)
        elif choice == "4":
            mock_exam_mode(deck, wrong_list)
        elif choice == "5":
            coding_practice_mode()
        elif choice == "6":
            bank_manager_mode()
            # 题库管理可能更新了题库文件，重新加载抽题器保证用的是最新题
            bank = load_question_bank()
            deck = QuestionDeck(bank)
        elif choice == "0":
            save_wrong_book(wrong_list)
            print("\n错题本已自动保存。坚持刷题 + 多写代码，二级一定过！再见！")
            break


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # 捕获未预料的报错：打印完整堆栈并停住，避免双击时黑窗口一闪而过
        import traceback
        traceback.print_exc()
        try:
            input("\n程序遇到错误停止。请把上面的红色/白色报错文字截图，按回车关闭窗口...")
        except EOFError:
            pass
    else:
        # 交互式窗口退出时多停一次，确保能看清「再见」提示
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                input("\n游戏已结束，按回车关闭窗口...")
            except EOFError:
                pass
