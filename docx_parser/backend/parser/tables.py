# -*- coding: utf-8 -*-
"""
第四层：表格结构还原层
=====================
处理 docx 表格的合并单元格（w:gridSpan 跨列、w:vMerge 跨行），
把表格还原成"逻辑网格"，每个可见单元格带 rowSpan / colSpan。
支持单元格内多段落（以换行连接）、嵌套表格标记、表头识别。

本层不做表格业务类型判断（评分表/资格表等由第五层完成）。
"""
from dataclasses import dataclass, field
from typing import Optional
from .common import w, wq, get_text, local
from .elements import TableBlock


@dataclass
class TableCell:
    text: str
    row_index: int
    col_index: int
    row_span: int = 1
    col_span: int = 1
    has_nested_table: bool = False
    is_header: bool = False

    def to_dict(self):
        return {
            "text": self.text,
            "rowIndex": self.row_index,
            "colIndex": self.col_index,
            "rowSpan": self.row_span,
            "colSpan": self.col_span,
            "hasNestedTable": self.has_nested_table,
            "isHeader": self.is_header,
        }


@dataclass
class ParsedTable:
    block_index: int
    row_count: int
    col_count: int
    rows: list = field(default_factory=list)   # [[TableCell,...], ...] 仅含可见单元格
    caption: str = ""                           # 表格前一段文字（标题候选）
    raw_element: object = None

    def to_dict(self):
        return {
            "blockIndex": self.block_index,
            "rowCount": self.row_count,
            "colCount": self.col_count,
            "caption": self.caption,
            "rows": [[c.to_dict() for c in row] for row in self.rows],
        }

    @property
    def cells_flat(self):
        out = []
        for row in self.rows:
            out.extend(row)
        return out


def _cell_text(tc) -> str:
    """收集单元格内所有段落文本，多段以 \\n 连接；标记嵌套表格。"""
    texts = []
    for child in tc:
        ln = local(child.tag)
        if ln == "p":
            t = get_text(child).strip()
            texts.append(t)
        elif ln == "tbl":
            texts.append("[嵌套表格]")
    return "\n".join(t for t in texts if t)


def _has_nested(tc) -> bool:
    for child in tc:
        if local(child.tag) == "tbl":
            return True
    return False


def _grid_col_count(tbl) -> int:
    grid = tbl.find(w("tblGrid"))
    if grid is not None:
        n = len(grid.findall(w("gridCol")))
        if n > 0:
            return n
    # 退化：各行 gridSpan 之和的最大值
    max_cols = 0
    for tr in tbl.findall(w("tr")):
        total = 0
        for tc in tr.findall(w("tc")):
            tcPr = tc.find(w("tcPr"))
            gs = 1
            if tcPr is not None:
                g = tcPr.find(w("gridSpan"))
                if g is not None:
                    try:
                        gs = int(g.get(w("val")))
                    except (TypeError, ValueError):
                        gs = 1
            total += gs
        max_cols = max(max_cols, total)
    return max_cols or 1


def parse_table(block: TableBlock, caption: str = "") -> ParsedTable:
    """把 TableBlock 还原为 ParsedTable 逻辑网格。"""
    tbl = block.element
    nrows = block.row_count
    ncols = _grid_col_count(tbl)

    # occupied[r][c] 标记该逻辑位置是否已被某单元格占据（合并）
    occupied = [[False] * ncols for _ in range(nrows)]
    # 用 dict 记录 (r,c) -> TableCell，便于 vMerge 回填 rowSpan
    cell_map = {}

    trs = tbl.findall(w("tr"))
    for r, tr in enumerate(trs):
        c = 0
        for tc in tr.findall(w("tc")):
            # 跳过被占据的列
            while c < ncols and occupied[r][c]:
                c += 1
            if c >= ncols:
                break

            tcPr = tc.find(w("tcPr"))
            gridspan = 1
            vmerge = None  # None | 'restart' | 'continue'
            if tcPr is not None:
                g = tcPr.find(w("gridSpan"))
                if g is not None:
                    try:
                        gridspan = int(g.get(w("val")))
                    except (TypeError, ValueError):
                        gridspan = 1
                vm = tcPr.find(w("vMerge"))
                if vm is not None:
                    vmerge = vm.get(w("val"))
                    vmerge = "restart" if vmerge == "restart" else "continue"

            if vmerge == "continue":
                # 被上方合并，占据位置，但不产生可见单元格
                for cc in range(c, min(c + gridspan, ncols)):
                    occupied[r][cc] = True
                c += gridspan
                continue

            # 普通单元格或 vMerge restart
            cell = TableCell(
                text=_cell_text(tc),
                row_index=r,
                col_index=c,
                row_span=1,
                col_span=gridspan,
                has_nested_table=_has_nested(tc),
            )
            for cc in range(c, min(c + gridspan, ncols)):
                occupied[r][cc] = True
            cell_map[(r, c)] = cell
            c += gridspan

    # 回填 vMerge restart 的 rowSpan：向下扫描 continue 行
    for (r, c), cell in cell_map.items():
        # 判断该单元格是否是 vMerge restart
        # 重新定位 tc 较复杂；这里用启发式：若下方同一列起始位置被 continue 占据，则 rowSpan 增加
        rr = r + 1
        # 找该单元格占据的起始列范围
        span_cols = range(c, min(c + cell.col_span, ncols))
        while rr < nrows:
            if all(occupied[rr][cc] and (rr, cc) not in cell_map for cc in span_cols):
                # 该行对应位置被合并占据
                cell.row_span += 1
                rr += 1
            else:
                break

    # 组装 rows（仅可见单元格）
    rows_out = []
    for r in range(nrows):
        row_cells = []
        for (cr, cc), cell in cell_map.items():
            if cr == r:
                row_cells.append(cell)
        row_cells.sort(key=lambda x: x.col_index)
        rows_out.append(row_cells)

    # 表头识别：首行通常为表头（文字短、无空、可能是标题词）
    if rows_out:
        first = rows_out[0]
        if first and all(cell.text.strip() for cell in first):
            for cell in first:
                cell.is_header = True

    return ParsedTable(
        block_index=block.index,
        row_count=nrows,
        col_count=ncols,
        rows=rows_out,
        caption=caption,
        raw_element=tbl,
    )


def parse_all_tables(blocks: list) -> list:
    """从 blocks 中提取所有表格并还原为 ParsedTable。caption 取表格前一个非空段落文本。"""
    tables = []
    n = len(blocks)
    for i, b in enumerate(blocks):
        if isinstance(b, TableBlock):
            # 向前找最近非空段落作 caption
            caption = ""
            j = i - 1
            while j >= 0:
                from .elements import ParagraphBlock
                if isinstance(blocks[j], ParagraphBlock) and blocks[j].text.strip():
                    caption = blocks[j].text.strip()
                    break
                j -= 1
            tables.append(parse_table(b, caption))
    return tables
