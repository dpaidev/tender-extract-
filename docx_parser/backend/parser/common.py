# -*- coding: utf-8 -*-
"""命名空间常量与 XML 辅助函数（各解析层共用）。"""
from lxml import etree

# ---- OOXML 主要命名空间 ----
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
PR_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"

NSMAP = {"w": W_NS, "r": R_NS, "a": A_NS, "wp": WP_NS, "pic": PIC_NS}


def w(tag):
    """返回 wordprocessingml 命名空间下的完整 tag，如 w('p') -> '{ns}p'。"""
    return f"{{{W_NS}}}{tag}"


def r(tag):
    return f"{{{R_NS}}}{tag}"


def parse_xml(data: bytes):
    """解析 XML 字节流，返回 root element；去除空白文本以稳定遍历。"""
    parser = etree.XMLParser(remove_blank_text=False)
    return etree.fromstring(data, parser)


def local(tag: str) -> str:
    """从 '{ns}local' 中取出 localname。"""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def wq(el, tag):
    """在子元素中查找首个 w:tag 元素，找不到返回 None。"""
    return el.find(w(tag))


def wqall(el, tag):
    """查找所有直接子级 w:tag 元素。"""
    return el.findall(w(tag))


def get_text(el) -> str:
    """
    递归收集元素内所有 w:t / w:tab / w:br 的可见文本。
    - w:t -> 文本
    - w:tab -> 制表符
    - w:br / w:cr -> 换行（单元格内多段以 \\n 连接由上层处理）
    """
    if el is None:
        return ""
    parts = []
    for node in el.iter():
        ln = local(node.tag)
        if ln == "t":
            parts.append(node.text or "")
        elif ln == "tab":
            parts.append("\t")
        elif ln in ("br", "cr"):
            parts.append("\n")
    return "".join(parts)


def attr(el, tag, attr_name="val"):
    """读取子元素 w:tag 的 w:val 属性，缺失返回 None。"""
    child = el.find(w(tag)) if el is not None else None
    if child is not None:
        return child.get(w(attr_name))
    return None
