# -*- coding: utf-8 -*-
"""
第二层：文档元素解析层
=====================
把 document.xml 正文 XML 解析成有序的基础元素流（段落 / 表格），
忠实提取每个段落的样式、编号引用、大纲级别、文本，不做业务判断。

同时解析 styles.xml 建立样式表，供第三层判断标题层级使用。

本层还统计页眉页脚文本、图片数量等文档级元信息。
"""
from dataclasses import dataclass, field
from typing import Optional
from lxml import etree

from .common import w, wq, wqall, get_text, attr, local
from .unpacker import DocxPackage


# ---------------- 样式表 ----------------

@dataclass
class StyleInfo:
    style_id: str
    name: str = ""
    type: str = ""            # paragraph / table / character
    based_on: Optional[str] = None
    outline_lvl: Optional[int] = None
    num_id: Optional[str] = None     # 样式自带的编号
    is_heading: bool = False
    heading_level: Optional[int] = None  # 1..9


def parse_styles(pkg: DocxPackage) -> dict:
    """解析 styles.xml，返回 {styleId: StyleInfo}。"""
    styles = {}
    if pkg.styles_xml is None:
        return styles

    for st in pkg.styles_xml.findall(w("style")):
        sid = st.get(w("styleId"))
        if not sid:
            continue
        info = StyleInfo(style_id=sid)
        info.type = st.get(w("type"), "")

        name_el = st.find(w("name"))
        if name_el is not None:
            info.name = name_el.get(w("val"), "")

        based = st.find(w("basedOn"))
        if based is not None:
            info.based_on = based.get(w("val"))

        ppr = st.find(w("pPr"))
        if ppr is not None:
            ol = ppr.find(w("outlineLvl"))
            if ol is not None:
                try:
                    info.outline_lvl = int(ol.get(w("val")))
                except (TypeError, ValueError):
                    pass
            numpr = ppr.find(w("numPr"))
            if numpr is not None:
                nid = numpr.find(w("numId"))
                if nid is not None:
                    info.num_id = nid.get(w("val"))

        # 判断是否标题：styleId 以 Heading 开头，或 name 含"标题"/"heading"
        sid_low = sid.lower()
        name_low = info.name.lower()
        if sid_low.startswith("heading") or sid_low.startswith("标题"):
            info.is_heading = True
            # 从 styleId 提取数字
            digits = "".join(ch for ch in sid if ch.isdigit())
            if digits:
                info.heading_level = int(digits)
        elif "标题" in info.name and any(ch.isdigit() for ch in info.name):
            info.is_heading = True
            digits = "".join(ch for ch in info.name if ch.isdigit())
            if digits:
                info.heading_level = int(digits)
        elif "heading" in name_low:
            info.is_heading = True
            digits = "".join(ch for ch in sid if ch.isdigit())
            if digits:
                info.heading_level = int(digits)

        if info.outline_lvl is not None and 0 <= info.outline_lvl <= 8 and info.heading_level is None:
            info.heading_level = info.outline_lvl + 1
            info.is_heading = True

        styles[sid] = info

    return styles


def resolve_style(style_id: str, styles: dict, _depth=0) -> Optional[StyleInfo]:
    """获取样式，递归 basedOn 继承 outlineLvl / heading 信息。"""
    if _depth > 10:
        return None
    info = styles.get(style_id)
    if info is None:
        return None
    if info.heading_level is None and info.based_on:
        parent = resolve_style(info.based_on, styles, _depth + 1)
        if parent and parent.heading_level is not None:
            info.heading_level = parent.heading_level
            info.is_heading = parent.is_heading
    return info


# ---------------- 基础元素块 ----------------

@dataclass
class ParagraphBlock:
    index: int                       # body 级顺序号
    text: str
    style_id: Optional[str] = None
    style_name: str = ""
    num_id: Optional[str] = None
    ilvl: Optional[str] = None
    outline_lvl: Optional[int] = None
    has_image: bool = False
    element: object = None

    def to_dict(self):
        return {
            "type": "paragraph",
            "index": self.index,
            "text": self.text,
            "styleId": self.style_id,
            "styleName": self.style_name,
            "numId": self.num_id,
            "ilvl": self.ilvl,
            "outlineLvl": self.outline_lvl,
            "hasImage": self.has_image,
        }


@dataclass
class TableBlock:
    index: int
    row_count: int = 0
    col_count: int = 0
    element: object = None

    def to_dict(self):
        return {
            "type": "table",
            "index": self.index,
            "rowCount": self.row_count,
            "colCount": self.col_count,
        }


# ---------------- 文档级元信息 ----------------

@dataclass
class DocumentMeta:
    paragraph_count: int = 0
    table_count: int = 0
    image_count: int = 0
    header_texts: list = field(default_factory=list)
    footer_texts: list = field(default_factory=list)

    def to_dict(self):
        return {
            "paragraphCount": self.paragraph_count,
            "tableCount": self.table_count,
            "imageCount": self.image_count,
            "headerTexts": self.header_texts,
            "footerTexts": self.footer_texts,
        }


def _count_drawings(el) -> int:
    n = 0
    for _ in el.iter():
        if local(_.tag) == "drawing":
            n += 1
    return n


def parse_elements(pkg: DocxPackage, styles: dict):
    """
    遍历 document.xml 的 body，输出 (blocks, meta)。
    blocks 为 ParagraphBlock / TableBlock 列表，保留原始顺序。
    """
    blocks = []
    meta = DocumentMeta()

    if pkg.document_xml is None:
        return blocks, meta

    body = pkg.document_xml.find(w("body"))
    if body is None:
        return blocks, meta

    idx = 0
    for child in body:
        ln = local(child.tag)
        if ln == "p":
            text = get_text(child).strip()
            ppr = child.find(w("pPr"))

            style_id = None
            num_id = None
            ilvl = None
            outline_lvl = None

            if ppr is not None:
                pstyle = ppr.find(w("pStyle"))
                if pstyle is not None:
                    style_id = pstyle.get(w("val"))
                numpr = ppr.find(w("numPr"))
                if numpr is not None:
                    nid = numpr.find(w("numId"))
                    if nid is not None:
                        num_id = nid.get(w("val"))
                    il = numpr.find(w("ilvl"))
                    if il is not None:
                        ilvl = il.get(w("val"))
                ol = ppr.find(w("outlineLvl"))
                if ol is not None:
                    try:
                        outline_lvl = int(ol.get(w("val")))
                    except (TypeError, ValueError):
                        pass

            style_name = ""
            if style_id:
                si = resolve_style(style_id, styles)
                if si:
                    style_name = si.name or ""
                    if outline_lvl is None and si.outline_lvl is not None:
                        outline_lvl = si.outline_lvl
                    # 样式自带编号（段落未显式指定 numId 时继承样式编号）
                    if num_id is None and si.num_id is not None:
                        num_id = si.num_id

            has_img = _count_drawings(child) > 0

            blocks.append(ParagraphBlock(
                index=idx,
                text=text,
                style_id=style_id,
                style_name=style_name,
                num_id=num_id,
                ilvl=ilvl,
                outline_lvl=outline_lvl,
                has_image=has_img,
                element=child,
            ))
            meta.paragraph_count += 1
            if has_img:
                meta.image_count += _count_drawings(child)
            idx += 1

        elif ln == "tbl":
            rows = child.findall(w("tr"))
            # 列数取首行的非合并单元格数，或 tblGrid 的 gridCol 数
            grid = child.find(w("tblGrid"))
            col_count = 0
            if grid is not None:
                col_count = len(grid.findall(w("gridCol")))
            if col_count == 0 and rows:
                col_count = len(rows[0].findall(w("tc")))
            blocks.append(TableBlock(
                index=idx,
                row_count=len(rows),
                col_count=col_count,
                element=child,
            ))
            meta.table_count += 1
            idx += 1
        # 其他（如 sectPr）忽略

    # 页眉页脚文本
    for _, root in pkg.headers:
        meta.header_texts.append(get_text(root).strip())
    for _, root in pkg.footers:
        meta.footer_texts.append(get_text(root).strip())

    return blocks, meta
