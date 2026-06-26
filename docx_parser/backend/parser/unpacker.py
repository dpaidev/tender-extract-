# -*- coding: utf-8 -*-
"""
第一层：文件解包层
=================
把 docx 当作 zip 包打开，完整读取内部各 XML part 与媒体资源，
解析关系文件，输出一个 DocxPackage 对象，供后续各层使用。

本层不做任何业务判断，只负责"完整拿到文档内部材料"。
"""
import os
import zipfile
from dataclasses import dataclass, field
from typing import Optional
from lxml import etree

from .common import W_NS, R_NS, PR_NS, parse_xml, w, local


@dataclass
class DocxPackage:
    """docx 解包后的完整材料容器。"""
    file_name: str
    raw_parts: dict = field(default_factory=dict)          # name -> bytes
    document_xml: Optional[object] = None                  # word/document.xml root
    styles_xml: Optional[object] = None
    numbering_xml: Optional[object] = None
    headers: list = field(default_factory=list)            # [(target, root), ...]
    footers: list = field(default_factory=list)
    comments_xml: Optional[object] = None
    footnotes_xml: Optional[object] = None
    endnotes_xml: Optional[object] = None
    media: list = field(default_factory=list)              # media 文件名列表
    doc_rels: dict = field(default_factory=dict)           # rId -> (type, target)
    has_tracked_changes: bool = False
    has_comments: bool = False

    def part_text(self, name: str) -> Optional[bytes]:
        return self.raw_parts.get(name)


def _read_rels(rels_bytes: bytes) -> dict:
    """解析 .rels，返回 {rId: (type_local, target)}。"""
    if not rels_bytes:
        return {}
    root = parse_xml(rels_bytes)
    rels = {}
    pr = f"{{{PR_NS}}}"
    for rel in root:
        rid = rel.get("Id")
        rtype = rel.get("Type", "")
        target = rel.get("Target", "")
        rtype_local = rtype.rsplit("/", 1)[-1]
        rels[rid] = (rtype_local, target)
    return rels


def unpack(docx_path: str) -> DocxPackage:
    """打开 docx 并解包所有 part。"""
    pkg = DocxPackage(file_name=os.path.basename(docx_path))

    with zipfile.ZipFile(docx_path) as z:
        for name in z.namelist():
            pkg.raw_parts[name] = z.read(name)

    # ---- 关系文件 ----
    pkg.doc_rels = _read_rels(pkg.raw_parts.get("word/_rels/document.xml.rels", b""))

    # ---- 正文 ----
    doc_bytes = pkg.raw_parts.get("word/document.xml")
    if doc_bytes:
        pkg.document_xml = parse_xml(doc_bytes)

    # ---- 样式 ----
    if "word/styles.xml" in pkg.raw_parts:
        pkg.styles_xml = parse_xml(pkg.raw_parts["word/styles.xml"])

    # ---- 编号 ----
    if "word/numbering.xml" in pkg.raw_parts:
        pkg.numbering_xml = parse_xml(pkg.raw_parts["word/numbering.xml"])

    # ---- 批注 / 脚注 / 尾注 ----
    if "word/comments.xml" in pkg.raw_parts:
        pkg.comments_xml = parse_xml(pkg.raw_parts["word/comments.xml"])
        pkg.has_comments = True
    if "word/footnotes.xml" in pkg.raw_parts:
        pkg.footnotes_xml = parse_xml(pkg.raw_parts["word/footnotes.xml"])
    if "word/endnotes.xml" in pkg.raw_parts:
        pkg.endnotes_xml = parse_xml(pkg.raw_parts["word/endnotes.xml"])

    # ---- 页眉页脚：通过关系定位 ----
    for rid, (rtype, target) in pkg.doc_rels.items():
        if rtype == "header":
            path = "word/" + target if not target.startswith("/") else target[1:]
            data = pkg.raw_parts.get(path)
            if data:
                pkg.headers.append((target, parse_xml(data)))
        elif rtype == "footer":
            path = "word/" + target if not target.startswith("/") else target[1:]
            data = pkg.raw_parts.get(path)
            if data:
                pkg.footers.append((target, parse_xml(data)))

    # ---- 媒体资源 ----
    pkg.media = [n for n in pkg.raw_parts if n.startswith("word/media/")]

    # ---- 修订痕迹检测：扫描正文中的 w:ins / w:del ----
    if pkg.document_xml is not None:
        for el in pkg.document_xml.iter():
            ln = local(el.tag)
            if ln in ("ins", "del"):
                pkg.has_tracked_changes = True
                break

    return pkg


def parts_summary(pkg: DocxPackage) -> dict:
    """生成第一层 parts 清单（用于概览页展示）。"""
    return {
        "document": "word/document.xml" if pkg.document_xml is not None else None,
        "styles": "word/styles.xml" if pkg.styles_xml is not None else None,
        "numbering": "word/numbering.xml" if pkg.numbering_xml is not None else None,
        "headers": [t for t, _ in pkg.headers],
        "footers": [t for t, _ in pkg.footers],
        "comments": "word/comments.xml" if pkg.has_comments else None,
        "footnotes": "word/footnotes.xml" if pkg.footnotes_xml is not None else None,
        "endnotes": "word/endnotes.xml" if pkg.endnotes_xml is not None else None,
        "media": pkg.media,
        "hasTrackedChanges": pkg.has_tracked_changes,
        "relationCount": len(pkg.doc_rels),
    }
