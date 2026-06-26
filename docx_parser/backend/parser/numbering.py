# -*- coding: utf-8 -*-
"""
第三层：编号与层级还原层
=======================
做两件事：
  1. 解析 numbering.xml，对每个自动编号段落计算其实际编号文本（"1." "1.1" "（1）" 等）。
  2. 综合样式标题级别、大纲级别、手动编号文本模式，推断每个段落的章节层级，
     据此建立章节树（SectionNode 树），并标注每个章节"管辖"的正文段落范围。

输出章节树 + 编号计算器，供后续语义层定位使用。
"""
import re
from dataclasses import dataclass, field
from typing import Optional
from .common import w, local
from .elements import ParagraphBlock, TableBlock, resolve_style


# ============== 编号定义解析 ==============

@dataclass
class LvlDef:
    start: int = 1
    num_fmt: str = "decimal"
    lvl_text: str = "%1."


def _fmt_value(val: int, fmt: str) -> str:
    if fmt in ("decimal", "decimalZero"):
        return str(val)
    if fmt == "lowerLetter":
        return chr(ord("a") + val - 1) if 1 <= val <= 26 else str(val)
    if fmt == "upperLetter":
        return chr(ord("A") + val - 1) if 1 <= val <= 26 else str(val)
    if fmt == "lowerRoman":
        return _to_roman(val).lower()
    if fmt == "upperRoman":
        return _to_roman(val)
    if fmt == "decimalEnclosedParen":
        return f"({val})"
    if fmt in ("chineseCounting", "chineseCountingThousand", "ideographDigital",
               "ideographTraditional", "chineseLegalSimplified"):
        return _to_chinese(val)
    if fmt == "decimalEnclosedCircle":
        return _to_circled(val)
    return str(val)


def _to_roman(num: int) -> str:
    table = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
             (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
             (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    res = ""
    for v, s in table:
        while num >= v:
            res += s
            num -= v
    return res


_CN_DIGITS = "零一二三四五六七八九"


def _to_chinese(num: int) -> str:
    if num <= 0:
        return str(num)
    if num < 10:
        return _CN_DIGITS[num]
    if num < 20:
        return "十" if num == 10 else "十" + _CN_DIGITS[num - 10]
    if num < 100:
        tens, ones = divmod(num, 10)
        return _CN_DIGITS[tens] + "十" + (_CN_DIGITS[ones] if ones else "")
    return str(num)


_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _to_circled(val: int) -> str:
    if 1 <= val <= 20:
        return _CIRCLED[val - 1]
    return f"({val})"


class NumberingComputer:
    """维护每个 (numId, ilvl) 的计数器，计算编号文本。"""

    def __init__(self, abstract_defs: dict, num_to_abstract: dict, overrides: dict):
        self.abstract_defs = abstract_defs        # {absId: {ilvl: LvlDef}}
        self.num_to_abstract = num_to_abstract    # {numId: absId}
        self.overrides = overrides                # {numId: {ilvl: start_override}}
        self.counters = {}                        # (numId, ilvl) -> current

    def compute(self, num_id: str, ilvl: int) -> str:
        if num_id is None:
            return ""
        ilvl = int(ilvl) if ilvl is not None else 0
        abs_id = self.num_to_abstract.get(str(num_id))
        if abs_id is None:
            return ""
        levels = self.abstract_defs.get(abs_id, {})
        # 重置更深层级计数
        for k in list(self.counters.keys()):
            if k[0] == str(num_id) and int(k[1]) > ilvl:
                del self.counters[k]
        # 递增当前层级
        key = (str(num_id), ilvl)
        if key not in self.counters:
            start_override = self.overrides.get(str(num_id), {}).get(ilvl)
            ld = levels.get(ilvl)
            base_start = ld.start if ld else 1
            self.counters[key] = (start_override if start_override else base_start) - 1
        self.counters[key] += 1

        # 用 lvlText 模板替换 %k
        ld = levels.get(ilvl)
        if ld is None:
            return str(self.counters[key])
        text = ld.lvl_text
        for k in range(0, 9):
            token = f"%{k + 1}"
            if token in text:
                kkey = (str(num_id), k)
                val = self.counters.get(kkey, 0)
                fmt = levels.get(k).num_fmt if k in levels else "decimal"
                text = text.replace(token, _fmt_value(val, fmt))
        return text


def parse_numbering(pkg) -> Optional[NumberingComputer]:
    """解析 numbering.xml，返回 NumberingComputer。"""
    if pkg.numbering_xml is None:
        return None

    abstract_defs = {}
    for an in pkg.numbering_xml.findall(w("abstractNum")):
        abs_id = an.get(w("abstractNumId"))
        levels = {}
        for lvl in an.findall(w("lvl")):
            ilvl = lvl.get(w("ilvl"))
            if ilvl is None:
                continue
            ld = LvlDef()
            start = lvl.find(w("start"))
            if start is not None:
                try:
                    ld.start = int(start.get(w("val")))
                except (TypeError, ValueError):
                    pass
            fmt = lvl.find(w("numFmt"))
            if fmt is not None:
                ld.num_fmt = fmt.get(w("val"), "decimal")
            lt = lvl.find(w("lvlText"))
            if lt is not None:
                ld.lvl_text = lt.get(w("val"), "%1.")
            levels[int(ilvl)] = ld
        abstract_defs[abs_id] = levels

    num_to_abstract = {}
    overrides = {}
    for num in pkg.numbering_xml.findall(w("num")):
        num_id = num.get(w("numId"))
        aid = num.find(w("abstractNumId"))
        if aid is not None:
            num_to_abstract[num_id] = aid.get(w("val"))
        ovs = {}
        for lo in num.findall(w("lvlOverride")):
            ilvl = lo.get(w("ilvl"))
            so = lo.find(w("startOverride"))
            if ilvl is not None and so is not None:
                try:
                    ovs[int(ilvl)] = int(so.get(w("val")))
                except (TypeError, ValueError):
                    pass
        overrides[num_id] = ovs

    return NumberingComputer(abstract_defs, num_to_abstract, overrides)


# ============== 手动编号识别 ==============

# 章节型手动编号（参与建树）
_CHAP_PATTERNS = [
    (re.compile(r"^(第[一二三四五六七八九十百零\d]+章)[\s　、\.]*"), 1),
    (re.compile(r"^(第[一二三四五六七八九十百零\d]+节)[\s　、\.]*"), 2),
    (re.compile(r"^([一二三四五六七八九十]{1,3}、)\s*"), 2),
    (re.compile(r"^(\d+\.\d+(?:\.\d+)*)\s*"), None),  # 1.1 / 1.1.1，level 按点数动态算
    (re.compile(r"^(\d+[、．])\s*"), 3),
]

# 列表型手动编号（不建树，仅记录编号文本）
_LIST_PATTERNS = [
    re.compile(r"^([（(][一二三四五六七八九十\d]{1,3}[)）])\s*"),
    re.compile(r"^([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳])\s*"),
    re.compile(r"^([a-zA-Z])[、\.．]\s*"),
]


def infer_manual_number(text: str):
    """
    返回 (number_text, level, title_remain) 或 None。
    level 为 None 表示列表型（不建树）。
    """
    if not text:
        return None
    for pat, lvl in _CHAP_PATTERNS:
        m = pat.match(text)
        if m:
            num = m.group(1)
            remain = text[m.end():].strip()
            if lvl is None:  # X.Y 形式，按点数算 level
                dots = num.count(".")
                level = 2 + dots  # 1.1 -> 3, 1.1.1 -> 4
            else:
                level = lvl
            return (num, level, remain)
    for pat in _LIST_PATTERNS:
        m = pat.match(text)
        if m:
            num = m.group(1)
            remain = text[m.end():].strip()
            return (num, None, remain)
    return None


# ============== 章节树 ==============

@dataclass
class SectionNode:
    title: str
    level: int
    number: str = ""
    heading_text: str = ""
    block_index: int = -1
    children: list = field(default_factory=list)
    content_start: int = -1       # 管辖正文起始 block index
    content_end: int = -1         # 管辖正文结束 block index（含）
    parent: Optional[object] = None

    def to_dict(self):
        return {
            "title": self.title,
            "level": self.level,
            "number": self.number,
            "headingText": self.heading_text,
            "blockIndex": self.block_index,
            "contentStart": self.content_start,
            "contentEnd": self.content_end,
            "children": [c.to_dict() for c in self.children],
        }


def _decide_heading(block: ParagraphBlock, styles: dict, computer: NumberingComputer):
    """
    判断段落是否为章节标题。
    返回 (level, number, title, heading_text) 或 None（非标题）。
    """
    style_level = None
    si = resolve_style(block.style_id, styles) if block.style_id else None
    if si and si.is_heading and si.heading_level:
        style_level = si.heading_level
    if style_level is None and block.outline_lvl is not None and 0 <= block.outline_lvl <= 8:
        style_level = block.outline_lvl + 1

    # 自动编号
    auto_number = ""
    if block.num_id is not None and computer is not None:
        auto_number = computer.compute(block.num_id, block.ilvl or 0)

    # 手动编号
    manual = infer_manual_number(block.text)

    # 有样式标题级别 -> 一定是章节节点
    if style_level is not None:
        if manual:
            number = manual[0] if not auto_number else auto_number
            title = manual[2] if manual[2] else ""
        else:
            number = auto_number
            title = block.text
        heading_text = block.text if not auto_number else f"{auto_number} {block.text}".strip()
        if number and not heading_text.startswith(number):
            heading_text = f"{number} {title}".strip() if title else number
        else:
            heading_text = block.text if block.text else (number or "")
        return (style_level, number, title or block.text, heading_text)

    # 无样式，但匹配到章节型手动编号（level 非 None）
    if manual and manual[1] is not None:
        level = manual[1]
        number = manual[0] if not auto_number else auto_number
        title = manual[2]
        heading_text = block.text
        return (level, number, title, heading_text)

    # 列表型手动编号或自动编号但无标题样式：不建节点，但仍可能记录编号
    return None


def build_section_tree(blocks: list, styles: dict, computer: Optional[NumberingComputer]):
    """
    构建章节树。返回 (roots, flat_nodes)。
    roots 为顶层节点列表；flat_nodes 为所有节点扁平列表（带 parent/children 引用）。
    每个节点的 content_start/content_end 标注其管辖的非标题 block 范围。
    """
    headings = []  # (block_index, level, number, title, heading_text)
    for b in blocks:
        if isinstance(b, ParagraphBlock) and b.text.strip():
            result = _decide_heading(b, styles, computer)
            if result is not None:
                level, number, title, heading_text = result
                headings.append((b.index, level, number, title, heading_text))

    if not headings:
        return [], []

    # 用栈建树
    roots = []
    flat = []
    stack = []  # 当前路径

    for i, (bidx, level, number, title, heading_text) in enumerate(headings):
        node = SectionNode(
            title=title,
            level=level,
            number=number,
            heading_text=heading_text,
            block_index=bidx,
        )
        # 弹栈直到栈顶 level < 当前 level
        while stack and stack[-1].level >= level:
            stack.pop()
        if stack:
            node.parent = stack[-1]
            stack[-1].children.append(node)
        else:
            roots.append(node)
        stack.append(node)
        flat.append(node)

    # 计算 content 范围：每个节点管辖 [自身 block_index, 下一个同级或更高级标题 block_index - 1]
    # 用 flat 列表 + 栈关系确定边界
    for i, node in enumerate(flat):
        node.content_start = node.block_index
        # 找下一个"祖先或同级"的标题，即下一个在树中不是该节点后代的首个标题
        end = len(blocks) - 1
        for j in range(i + 1, len(flat)):
            nxt = flat[j]
            # nxt 是 node 的后代则跳过
            p = nxt.parent
            is_descendant = False
            while p is not None:
                if p is node:
                    is_descendant = True
                    break
                p = p.parent
            if not is_descendant:
                end = nxt.block_index - 1
                break
        node.content_end = max(end, node.block_index)

    return roots, flat
