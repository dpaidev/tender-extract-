# -*- coding: utf-8 -*-
"""
解析引擎：串联 6 层，输入 docx 路径，输出 TenderDOM。
流程：
  docx → 解包 → 元素解析 → 编号还原/章节树 → 表格还原 → 语义识别 → TenderDOM
"""
import os
from .unpacker import unpack, parts_summary
from .elements import parse_styles, parse_elements, ParagraphBlock, TableBlock
from .numbering import parse_numbering, build_section_tree
from .tables import parse_all_tables
from .semantics import extract_semantics, locate_section
from .tender_dom import TenderDOM


def parse_docx(docx_path: str) -> TenderDOM:
    # 第一层：解包
    pkg = unpack(docx_path)
    parts_sum = parts_summary(pkg)

    # 第二层：样式 + 元素
    styles = parse_styles(pkg)
    blocks, meta = parse_elements(pkg, styles)

    # 第三层：编号 + 章节树
    computer = parse_numbering(pkg)
    roots, flat_nodes = build_section_tree(blocks, styles, computer)

    # 第四层：表格还原
    tables = parse_all_tables(blocks)

    # 第五层：语义识别
    sem = extract_semantics(blocks, tables, flat_nodes)

    # ---- 组装 TenderDOM ----
    # 原文 block 流（带 section 定位 + 标题标记）
    node_by_index = {n.block_index: n for n in flat_nodes}
    block_dicts = []
    for b in blocks:
        if isinstance(b, ParagraphBlock):
            node = node_by_index.get(b.index)
            block_dicts.append({
                "index": b.index,
                "type": "paragraph",
                "text": b.text,
                "styleId": b.style_id,
                "styleName": b.style_name,
                "numId": b.num_id,
                "ilvl": b.ilvl,
                "isHeading": node is not None,
                "headingLevel": node.level if node else None,
                "number": node.number if node else "",
                "headingText": node.heading_text if node else "",
                "section": locate_section(flat_nodes, b.index) if (node is None and flat_nodes) else
                           (node.heading_text if node else ""),
            })
        elif isinstance(b, TableBlock):
            block_dicts.append({
                "index": b.index,
                "type": "table",
                "rowCount": b.row_count,
                "colCount": b.col_count,
                "section": locate_section(flat_nodes, b.index) if flat_nodes else "",
            })

    dom = TenderDOM(
        document_info={
            "fileName": pkg.file_name,
            "title": _infer_title(blocks),
            "paragraphCount": meta.paragraph_count,
            "tableCount": meta.table_count,
            "imageCount": meta.image_count,
            "hasComments": pkg.has_comments,
            "hasTrackedChanges": pkg.has_tracked_changes,
            "hasHeader": bool(pkg.headers),
            "hasFooter": bool(pkg.footers),
            "headerTexts": meta.header_texts,
            "footerTexts": meta.footer_texts,
        },
        parts_summary=parts_sum,
        meta=meta.to_dict(),
        project_info=sem["projectInfo"],
        project_info_sources=sem["projectInfoSources"],
        sections=[n.to_dict() for n in roots],
        section_flat=[{
            "title": n.title,
            "level": n.level,
            "number": n.number,
            "headingText": n.heading_text,
            "blockIndex": n.block_index,
            "contentStart": n.content_start,
            "contentEnd": n.content_end,
        } for n in flat_nodes],
        blocks=block_dicts,
        tables=[t.to_dict() for t in tables],
        table_classifications=sem["tableClassifications"],
        requirements=[r.to_dict() for r in sem["requirements"]],
        checklist=[c.to_dict() for c in sem["checklist"]],
        parse_stats={
            "styleCount": len(styles),
            "blockCount": len(blocks),
            "sectionCount": len(flat_nodes),
            "tableCount": len(tables),
            "requirementCount": len(sem["requirements"]),
        },
    )
    return dom


def _infer_title(blocks) -> str:
    """从最前面的大字号/居中段落推断文档标题。"""
    for b in blocks[:8]:
        if isinstance(b, ParagraphBlock) and b.text.strip():
            t = b.text.strip()
            if "招标" in t or "文件" in t:
                return t.replace("\n", " ")
    for b in blocks[:8]:
        if isinstance(b, ParagraphBlock) and b.text.strip():
            return b.text.strip().replace("\n", " ")
    return ""
