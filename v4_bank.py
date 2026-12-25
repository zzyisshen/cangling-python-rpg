# -*- coding: utf-8 -*-
"""
V4 题库合并与解析补全（5 万题支撑）：
1. 按规范化题干合并 question_bank.json + question_bank_extra.json + question_bank_v4_extra.json（或 part1~3 分片）；
2. 为旧题补齐三段式解析：【本题解析】【相关知识点与易混概念】【配套小例子（代码片段）】；
3. 使用本地缓存文件加速二次启动（校验源文件大小与修改时间，变更自动重建）。
"""
import json
import os
import re
from pathlib import Path

CAT_KNOTES = {
    "基础语法与运算": (
        "标识符命名规则、变量动态绑定、算术/比较/逻辑运算符优先级、`//` 向下取整与 `%` 取余的符号规则、类型隐式转换与 `int()/float()/str()/bool()` 显式转换",
        "`/` 恒为浮点除法而 `//` 向下取整（负数注意向负无穷方向取整）；`and/or` 返回操作数本身而非一定是布尔值；`=` 是赋值而 `==` 是相等比较",
        "a, b = 17, 5\nprint(a // b, a % b, divmod(a, b))\nprint(type(3 / 2).__name__, int(-3.7))",
    ),
    "字符串": (
        "字符串不可变特性、索引与切片 `[start:stop:step]`（左闭右开）、常用方法 `find/count/replace/split/join/strip/upper/lower/startswith`、转义字符与 f-string 格式化",
        "切片越界不会报错而索引越界会抛 `IndexError`；字符串方法不会修改原串而是返回新字符串；`''.join` 中的分隔符在前括号里的序列在后",
        "s = '  Python_NCRE  '\nprint(s.strip(), s.strip().split('_'))\nprint(s[1:8][::-1], 'py' in s.lower())",
    ),
    "列表与元组": (
        "列表可变序列的增删改查（`append/extend/insert/pop/remove/sort/reverse`）、切片赋值与浅拷贝、列表推导式、元组不可变特性与解包赋值、`sorted` 的 key 参数",
        "`append` 修改原列表返回 None 而 `sorted` 返回新列表；`list.sort()` 无返回值；元组只有一个元素时必须写 `(x,)`；嵌套列表浅拷贝共享内层对象",
        "a = [3, 1, 4, 1, 5]\nb = sorted(a, reverse=True)\na.append([9, 2])\nprint(a, b, b[:2])",
    ),
    "字典与集合": (
        "字典键值对存储与键不可变可哈希要求、`get/keys/values/items/pop/setdefault/update` 方法、字典推导式、集合去重与交并差补运算（`& | - ^`）、成员判断时间复杂度",
        "访问不存在的键用 `d[k]` 抛 `KeyError` 而 `d.get(k, 默认)` 不抛错；空集合必须写 `set()` 而非 `{}`（`{}` 是空字典）；集合无序不可按下标访问",
        "d = {'py': 90, 'cpp': 80}\nd.setdefault('java', 70)\ns1, s2 = {1, 2, 3}, {2, 3, 4}\nprint(d.get('c', 0), s1 & s2, s1 ^ s2)",
    ),
    "流程控制与函数": (
        "`if/elif/else`、`for/while` 循环、`break/continue/else` 子句作用、range 参数、函数默认参数与位置/关键字参数、`*args` 与 `**kwargs`、作用域 LEGB 规则、`global/nonlocal`、lambda 与递归",
        "循环 `else` 只在未被 `break` 打断时执行；默认参数在函数定义时只计算一次（慎用可变对象作默认值）；函数内不声明 `global` 直接给外层变量赋值会报局部变量未绑定错误",
        "def f(a, b=10, *args, **kw):\n    return a + b + sum(args) + len(kw)\nprint(f(1, 2, 3, 4, x=5))\nfor i in range(3):\n    if i == 1: break\nelse:\n    print('no break')",
    ),
    "公共基础知识": (
        "计算机系统组成（CPU/内存/外存/I/O）、数据表示与进制转换、算法时间复杂度估算、线性表/栈/队列/树/图基本性质、二叉树遍历与性质、常见排序与查找复杂度及稳定性、软件工程与信息安全常识",
        "栈是先进后出（LIFO）、队列是先进先出（FIFO）；满二叉树与完全二叉树的叶子结点数公式不同；快排平均 O(n log n) 最坏 O(n²) 且不稳定；`len` 是字符/元素个数而非字节数",
        "print(bin(45), int('2d', 16), 0b1011)\nstack = [1, 2, 3]\nstack.append(4); print(stack.pop(), len(stack))",
    ),
    "文件异常与面向对象": (
        "文件打开模式 `'r'/'w'/'a'/'x'/'b'/'+'` 与 `with open(...) as f:` 自动关闭、文本/二进制读写、`try/except/else/finally` 执行顺序与异常继承层次、类与实例属性、`__init__/__str__/__eq__/__len__` 魔法方法、继承与 `super()`、类方法/静态方法/property",
        "`'w'` 会清空原文件而 `'a'` 追加；`finally` 即使 `return` 也会执行；子类重写方法后默认覆盖父类方法需用 `super()` 显式调用；`__eq__` 控制 `==` 而 `is` 判断内存身份",
        "class Animal:\n    def __init__(self, name): self.name = name\n    def speak(self): return self.name + ' makes a sound'\nclass Dog(Animal):\n    def speak(self): return super().speak() + ' (Woof!)'\nprint(Dog('Lucky').speak())",
    ),
}


def _norm_q(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def enrich(q):
    """确保每道题的解析含三段式知识扩展（不改已有正确答案与选项）。"""
    expl = str(q.get("explanation", "") or "").strip()
    cat = q.get("category") if q.get("category") in CAT_KNOTES else "基础语法与运算"
    note, confuse, demo = CAT_KNOTES[cat]
    if "【相关知识点与易混概念】" not in expl:
        expl = (f"【本题解析】{expl}\n"
                f"【相关知识点与易混概念】本类核心考点：{note}。易混点：{confuse}。\n"
                f"【配套小例子（代码片段）】\n{demo}")
    q["explanation"] = expl
    q["category"] = cat
    return q


def load_bank(g, app):
    """合并并校验题库，带磁盘缓存加速启动。"""
    base = Path(g.BASE_DIR)
    v4_single = base / "question_bank_v4_extra.json"
    if v4_single.exists():
        v4_sources = [v4_single]
    else:
        # 公开仓库中拆分成的 3 个分片，按序合并与原单文件完全等价
        v4_sources = [base / f"question_bank_v4_extra_part{i}.json" for i in (1, 2, 3)]
    sources = [
        base / "question_bank.json",
        base / "question_bank_extra.json",
        *v4_sources,
    ]
    cache_path = base / "question_bank_merged_v4_cache.json"
    meta_path = base / "question_bank_merged_v4_cache.meta.json"
    sig = {p.name: [p.stat().st_size, int(p.stat().st_mtime)] for p in sources if p.exists()}

    # 命中缓存直接读
    if cache_path.exists() and meta_path.exists():
        try:
            if json.loads(meta_path.read_text(encoding="utf-8")) == sig:
                merged = json.loads(cache_path.read_text(encoding="utf-8"))
                app.bank = merged
                app.deck = g.core.QuestionDeck(merged)
                return len(merged)
        except Exception:
            pass

    merged = []
    seen = set()
    for p in sources:
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for q in data:
            k = _norm_q(q.get("question", ""))
            if not k or k in seen:
                continue
            opts = q.get("options") or []
            if len(opts) != 4 or len(set(map(str, opts))) != 4:
                continue
            if q.get("answer") not in ("A", "B", "C", "D"):
                continue
            seen.add(k)
            merged.append(enrich(dict(q)))

    app.bank = merged
    app.deck = g.core.QuestionDeck(merged)
    try:
        cache_path.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        meta_path.write_text(json.dumps(sig), encoding="utf-8")
    except Exception:
        pass
    return len(merged)
