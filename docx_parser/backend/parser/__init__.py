# -*- coding: utf-8 -*-
"""招标文件 docx 结构化解析引擎。"""
from .engine import parse_docx
from .tender_dom import TenderDOM

__all__ = ["parse_docx", "TenderDOM"]
