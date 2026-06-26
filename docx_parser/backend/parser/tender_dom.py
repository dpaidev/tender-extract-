# -*- coding: utf-8 -*-
"""
Tender Document Object Model（招标文档对象模型）
==============================================
把前 6 层的输出整合为统一结构，作为系统的最终解析结果。
保证每条结构化结果都能回溯到原文（sourceMap）。
"""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TenderDOM:
    document_info: dict = field(default_factory=dict)
    parts_summary: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    project_info: dict = field(default_factory=dict)
    project_info_sources: dict = field(default_factory=dict)
    sections: list = field(default_factory=list)          # 章节树
    section_flat: list = field(default_factory=list)      # 扁平章节
    blocks: list = field(default_factory=list)            # 原文 block 流（带 section 定位）
    tables: list = field(default_factory=list)            # 结构化表格
    table_classifications: list = field(default_factory=list)
    requirements: list = field(default_factory=list)      # 关键条款
    checklist: list = field(default_factory=list)         # 投标检查清单
    parse_stats: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "documentInfo": self.document_info,
            "partsSummary": self.parts_summary,
            "meta": self.meta,
            "projectInfo": self.project_info,
            "projectInfoSources": self.project_info_sources,
            "sections": self.sections,
            "sectionFlat": self.section_flat,
            "blocks": self.blocks,
            "tables": self.tables,
            "tableClassifications": self.table_classifications,
            "requirements": self.requirements,
            "checklist": self.checklist,
            "parseStats": self.parse_stats,
        }
