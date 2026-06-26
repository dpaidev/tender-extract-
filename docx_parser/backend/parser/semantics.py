# -*- coding: utf-8 -*-
"""
第五层：招标语义识别层
=====================
基于规则、关键词、结构模式（不依赖大模型）识别招标文件的语义对象：
  - 项目基础信息（名称/编号/预算/限价/截止时间/保证金/交货期…）
  - 资格要求
  - 废标条款
  - 评分标准（从评分表结构化抽取）
  - 技术要求
  - 商务要求
  - 投标文件提交要求
  - 投标检查清单（自动判定的是/否项）
  - 表格业务类型分类

每条结果都带 sourceMap，可回溯到章节/段落/表格/单元格。
"""
import re
from dataclasses import dataclass, field
from typing import Optional
from .elements import ParagraphBlock, TableBlock
from .numbering import SectionNode
from .tables import ParsedTable, TableCell


# ============== 数据结构 ==============

@dataclass
class RequirementItem:
    id: str
    category: str          # projectInfo/qualification/invalidBid/scoring/technical/commercial/submission
    type: str              # 子类型
    text: str
    source: dict = field(default_factory=dict)
    keywords: list = field(default_factory=list)
    value: str = ""        # 结构化值（如金额、日期）

    def to_dict(self):
        return {
            "id": self.id,
            "category": self.category,
            "type": self.type,
            "text": self.text,
            "source": self.source,
            "keywords": self.keywords,
            "value": self.value,
        }


@dataclass
class CheckItem:
    id: str
    question: str          # 如"是否需要投标保证金"
    detected: Optional[bool] = None   # None=未检出/待确认 True/False=自动判定
    evidence: str = ""
    source: dict = field(default_factory=dict)

    def to_dict(self):
        return {
            "id": self.id,
            "question": self.question,
            "detected": self.detected,
            "evidence": self.evidence,
            "source": self.source,
        }


# ============== 辅助：原文定位 ==============

def locate_section(flat_nodes: list, block_index: int) -> str:
    """找到最具体包含该 block_index 的 section，返回其标题链。"""
    best = None
    for node in flat_nodes:
        if node.content_start <= block_index <= node.content_end:
            if best is None or node.level > best.level:
                best = node
    if best is None:
        return ""
    # 构建标题链
    chain = []
    cur = best
    while cur is not None:
        chain.append(cur.heading_text or cur.title)
        cur = cur.parent
    return " > ".join(reversed(chain))


def _src(flat_nodes, block_index, table_index=None, cell=None, section=None):
    return {
        "section": section or locate_section(flat_nodes, block_index) if flat_nodes else "",
        "paragraphIndex": block_index if table_index is None else None,
        "tableIndex": table_index,
        "cell": cell,
    }


# ============== 正则与关键词 ==============

MONEY_RE = re.compile(r"([\d,，.]+)\s*(人民币)?\s*(万元|元)")
DATETIME_RE = re.compile(
    r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
    r"(?:\s*(\d{1,2})\s*[时:：]\s*(\d{0,2})\s*分?)?"
)
TEL_RE = re.compile(r"1[3-9]\d{9}")

INVALID_KEYWORDS = [
    "无效投标", "作无效", "视为无效", "否决投标", "否决其投标", "作废",
    "不予受理", "不予认可", "不予接受",
    "未按要求", "未提供", "未签字", "未盖章", "未加盖",
    "未密封", "逾期送达", "逾期", "超过最高限价", "超过限价",
    "不满足实质性", "实质性要求", "负偏离", "不响应",
]

QUALIFICATION_KEYWORDS = [
    ("资质", "qualification_cert"),
    ("营业执照", "qualification_license"),
    ("业绩", "qualification_performance"),
    ("人员", "qualification_personnel"),
    ("项目负责人", "qualification_personnel"),
    ("财务", "qualification_finance"),
    ("信用", "qualification_credit"),
    ("联合体", "qualification_consortium"),
    ("资格", "qualification_general"),
]

COMMERCIAL_KEYWORDS = [
    ("保证金", "commercial_deposit"),
    ("履约保证金", "commercial_performance_deposit"),
    ("付款方式", "commercial_payment"),
    ("支付", "commercial_payment"),
    ("报价", "commercial_price"),
    ("发票", "commercial_invoice"),
    ("违约", "commercial_breach"),
    ("违约责任", "commercial_breach"),
    ("知识产权", "commercial_ip"),
    ("保密", "commercial_confidentiality"),
    ("质保", "commercial_warranty"),
]

SUBMISSION_KEYWORDS = [
    ("正本", "submission_original"),
    ("副本", "submission_copy"),
    ("电子版", "submission_electronic"),
    ("U盘", "submission_electronic"),
    ("逐页盖章", "submission_seal"),
    ("加盖公章", "submission_seal"),
    ("密封", "submission_seal"),
    ("签字", "submission_sign"),
    ("投标函", "submission_letter"),
    ("授权委托书", "submission_authorization"),
    ("偏离表", "submission_deviation"),
    ("报价表", "submission_quotation"),
    ("开标一览表", "submission_opening"),
    ("中小企业声明函", "submission_sme"),
    ("承诺函", "submission_commitment"),
    ("资格证明", "submission_qualification_doc"),
]

TECHNICAL_KEYWORDS = [
    ("功能要求", "tech_function"),
    ("性能", "tech_performance"),
    ("技术参数", "tech_param"),
    ("验收", "tech_acceptance"),
    ("售后", "tech_aftersales"),
    ("售后服务", "tech_aftersales"),
    ("安全", "tech_security"),
    ("对接", "tech_integration"),
    ("部署", "tech_deployment"),
]

# 表格类型识别关键词（匹配表头/标题）
TABLE_TYPE_RULES = [
    ("scoring", ["评审因素", "评分标准", "分值", "得分", "评分项"]),
    ("qualification", ["审查因素", "资格审查", "审查标准", "审查内容"]),
    ("technicalParam", ["技术参数", "设备名称", "参数要求", "技术要求"]),
    ("quotation", ["投标报价", "报价", "开标一览", "报价明细"]),
    ("projectInfo", ["项目名称", "项目编号", "预算", "招标人"]),
    ("deviation", ["偏离", "偏离表"]),
    ("format", ["投标文件格式", "格式"]),
]


def classify_table(pt: ParsedTable) -> tuple:
    """返回 (type, confidence, matched_keywords)。type 为 unknown 时未识别。"""
    # 收集表头 + caption 文本
    head_texts = []
    if pt.rows:
        for cell in pt.rows[0]:
            head_texts.append(cell.text)
    all_head = " ".join(head_texts) + " " + (pt.caption or "")
    best_type = "unknown"
    best_kw = []
    for ttype, kws in TABLE_TYPE_RULES:
        hit = [k for k in kws if k in all_head]
        if len(hit) > len(best_kw):
            best_kw = hit
            best_type = ttype
    confidence = round(len(best_kw) / 3, 2) if best_kw else 0
    return best_type, confidence, best_kw


# ============== 项目基础信息提取 ==============

PROJECT_INFO_FIELDS = [
    ("projectName", ["项目名称"]),
    ("projectCode", ["项目编号", "招标编号", "项目编号"]),
    ("purchaser", ["招标人", "采购人"]),
    ("agency", ["招标代理", "采购代理", "代理机构"]),
    ("budget", ["预算金额", "预算", "项目预算"]),
    ("maxPrice", ["最高限价", "限价", "控制价"]),
    ("deposit", ["投标保证金"]),
    ("deliveryPeriod", ["交货期", "交货时间", "服务期", "服务期限", "合同履行期限", "工期"]),
]


def _extract_project_info_from_blocks(blocks, flat_nodes):
    """从正文段落提取项目信息（键值对模式：'项目名称：XXX'）。"""
    items = []
    text_all = []
    for b in blocks:
        if isinstance(b, ParagraphBlock):
            text_all.append((b.index, b.text))
    # 合并表格文本一起搜
    full_text = "\n".join(t for _, t in text_all)
    info = {}
    sources = {}

    for field_key, kws in PROJECT_INFO_FIELDS:
        for kw in kws:
            # 模式：关键词 + 全角/半角冒号 + 值
            pat = re.compile(rf"{re.escape(kw)}\s*[：:]\s*([^\n，,。；;]+)")
            m = pat.search(full_text)
            if m:
                val = m.group(1).strip()
                if field_key not in info:
                    info[field_key] = val
                    # 定位段落
                    for bidx, txt in text_all:
                        if kw in txt:
                            sources[field_key] = _src(flat_nodes, bidx)
                            break
                break
    return info, sources


def _extract_datetimes(blocks, flat_nodes):
    """提取投标截止时间、开标时间。"""
    results = []
    for b in blocks:
        if not isinstance(b, ParagraphBlock):
            continue
        if any(k in b.text for k in ["截止", "开标", "递交"]):
            m = DATETIME_RE.search(b.text)
            if m:
                y, mo, d = m.group(1), m.group(2), m.group(3)
                hh = m.group(4) or ""
                mm = m.group(5) or ""
                dt = f"{y}年{mo}月{d}日"
                if hh:
                    dt += f" {hh}时" + (f"{mm}分" if mm else "")
                cat = "deadline" if "截止" in b.text else ("opening" if "开标" in b.text else "deadline")
                results.append(RequirementItem(
                    id=f"DT-{len(results):04d}",
                    category="projectInfo",
                    type=cat,
                    text=b.text.strip(),
                    value=dt,
                    source=_src(flat_nodes, b.index),
                    keywords=["时间", "截止" if cat == "deadline" else "开标"],
                ))
    return results


def _extract_money(blocks, tables, flat_nodes):
    """提取预算/限价/保证金金额（每个金额归属最近的关键词，全局去重）。"""
    results = []
    seen = set()
    money_kws = ["最高限价", "预算", "投标保证金", "履约保证金", "控制价"]

    def _scan(text, bidx, table_index=None, cell=None):
        for m in MONEY_RE.finditer(text):
            val = m.group(0).replace("，", "").replace(" ", "")
            mpos = m.start()
            # 找距离最近的关键词
            best_kw, best_dist = None, 50
            for kw in money_kws:
                start = 0
                while True:
                    pos = text.find(kw, start)
                    if pos == -1:
                        break
                    dist = abs(mpos - pos)
                    if dist < best_dist:
                        best_dist = dist
                        best_kw = kw
                    start = pos + 1
            if not best_kw:
                continue
            key = (best_kw, val)
            if key in seen:
                continue
            seen.add(key)
            results.append(RequirementItem(
                id=f"MO-{len(results):04d}",
                category="commercial" if "保证金" in best_kw else "projectInfo",
                type=best_kw,
                text=text.strip()[:200],
                value=val,
                source=_src(flat_nodes, bidx, table_index=table_index, cell=cell),
                keywords=[best_kw],
            ))

    for b in blocks:
        if isinstance(b, ParagraphBlock):
            _scan(b.text, b.index)
    for pt in tables:
        # 项目信息表的内容已由 projectInfo 提取，跳过避免键值误判
        ttype, _, _ = classify_table(pt)
        if ttype == "projectInfo":
            continue
        # 按行拼接单元格文本扫描，使键值能关联（如"预算金额：500万元"）
        for row in pt.rows:
            row_text = " ".join(c.text for c in row)
            val_cell = next((c for c in row if c.text.strip()), None)
            cell_ref = f"r{val_cell.row_index}c{val_cell.col_index}" if val_cell else None
            _scan(row_text, pt.block_index, table_index=pt.block_index, cell=cell_ref)
    return results


# ============== 废标条款 / 资格 / 商务 / 技术 / 提交 ==============

def _extract_by_keywords(blocks, flat_nodes, kw_pairs, category, prefix):
    """通用：段落命中关键词则整段作为一个条款。"""
    items = []
    for b in blocks:
        if not isinstance(b, ParagraphBlock):
            continue
        txt = b.text.strip()
        if not txt or len(txt) < 4:
            continue
        hit = [kw for kw, _ in kw_pairs if kw in txt]
        if hit:
            sub_type = kw_pairs[[k for k, _ in kw_pairs].index(hit[0])][1]
            items.append(RequirementItem(
                id=f"{prefix}-{len(items):04d}",
                category=category,
                type=sub_type,
                text=txt,
                source=_src(flat_nodes, b.index),
                keywords=hit,
            ))
    return items


def extract_invalid_bids(blocks, flat_nodes):
    """废标/无效投标条款。"""
    items = []
    for b in blocks:
        if not isinstance(b, ParagraphBlock):
            continue
        txt = b.text.strip()
        if not txt:
            continue
        hit = [kw for kw in INVALID_KEYWORDS if kw in txt]
        if hit:
            items.append(RequirementItem(
                id=f"IV-{len(items):04d}",
                category="invalidBid",
                type="invalidBid",
                text=txt,
                source=_src(flat_nodes, b.index),
                keywords=hit,
            ))
    return items


# ============== 评分标准提取（从评分表） ==============

def extract_scoring_items(tables, flat_nodes):
    """从识别为评分表的表格中结构化抽取评分项。"""
    items = []
    for pt in tables:
        ttype, conf, _ = classify_table(pt)
        if ttype != "scoring":
            continue
        if len(pt.rows) < 2:
            continue
        # 识别列：评审因素/评分项/评分标准/分值/属性
        header = {cell.text.strip(): cell.col_index for cell in pt.rows[0]}
        col_map = {}
        for label, keys in [
            ("factor", ["评审因素"]),
            ("item", ["评分项"]),
            ("standard", ["评分标准"]),
            ("score", ["分值"]),
            ("attr", ["属性"]),
        ]:
            for h, c in header.items():
                if any(k in h for k in keys):
                    col_map[label] = c
                    break

        for row in pt.rows[1:]:
            if not row:
                continue
            # 跳过合计/注释行
            texts = [c.text.strip() for c in row]
            joined = "".join(texts)
            if any(k in joined for k in ["合计", "注：", "备注", "小计"]):
                continue
            def _get(label):
                if label not in col_map:
                    return ""
                ci = col_map[label]
                for c in row:
                    if c.col_index == ci:
                        return c.text.strip()
                return ""
            factor = _get("factor")
            item_name = _get("item")
            standard = _get("standard")
            score = _get("score")
            attr = _get("attr")
            if not (item_name or standard):
                continue
            cell_ref = None
            for c in row:
                if c.text.strip() == score and score:
                    cell_ref = f"r{c.row_index}c{c.col_index}"
                    break
            # 组装评分项文本（处理空值）
            parts = []
            if factor:
                parts.append(f"[{factor}] ")
            if item_name:
                parts.append(f"{item_name}：")
            parts.append(standard or "")
            detail = []
            if score:
                detail.append(f"{score}分")
            if attr:
                detail.append(attr)
            if detail:
                parts.append(f"（{'，'.join(detail)}）")
            items.append(RequirementItem(
                id=f"SC-{len(items):04d}",
                category="scoring",
                type="scoringItem",
                text="".join(parts),
                value=score,
                source=_src(flat_nodes, pt.block_index, table_index=pt.block_index, cell=cell_ref),
                keywords=[k for k in [factor, attr] if k],
            ))
    return items


# ============== 检查清单（自动判定） ==============

def build_checklist(blocks, tables, flat_nodes, project_info):
    """生成投标检查清单，自动判定能判定的项。"""
    full = "\n".join(b.text for b in blocks if isinstance(b, ParagraphBlock))
    for pt in tables:
        for row in pt.rows:
            for c in row:
                full += "\n" + c.text

    def find_evidence(kws):
        for b in blocks:
            if isinstance(b, ParagraphBlock) and any(k in b.text for k in kws):
                return b.text.strip()[:120], b.index
        return "", -1

    checks = []
    rules = [
        ("CHK-001", "是否要求投标保证金", ["投标保证金"], "deposit"),
        ("CHK-002", "是否接受联合体投标", ["联合体"], "consortium"),
        ("CHK-003", "是否有最高限价", ["最高限价", "限价"], "maxPrice"),
        ("CHK-004", "是否要求逐页盖章", ["逐页盖章", "逐页加盖"], "seal"),
        ("CHK-005", "是否要求电子版文件", ["电子版", "U盘", "电子文件"], "electronic"),
        ("CHK-006", "是否有业绩证明要求", ["业绩", "类似项目"], "performance"),
        ("CHK-007", "是否有人员证书要求", ["项目负责人", "证书", "资格证"], "personnel"),
        ("CHK-008", "是否要求现场踏勘", ["踏勘", "现场考察"], "site"),
        ("CHK-009", "是否要求履约保证金", ["履约保证金"], "performanceDeposit"),
        ("CHK-010", "是否要求技术偏离表", ["技术偏离"], "techDeviation"),
        ("CHK-011", "是否要求商务偏离表", ["商务偏离"], "commDeviation"),
        ("CHK-012", "投标报价方式", ["报价", "最高限价"], "price"),
    ]
    for cid, q, kws, _tag in rules:
        ev, bidx = find_evidence(kws)
        detected = None
        if "联合体" in q:
            if "不接受联合体" in full or "不接受联合体投标" in full:
                detected = False
            elif "接受联合体" in full:
                detected = True
        elif ev:
            detected = True
        checks.append(CheckItem(
            id=cid,
            question=q,
            detected=detected,
            evidence=ev,
            source=_src(flat_nodes, bidx) if bidx >= 0 else {},
        ))
    return checks


# ============== 主入口 ==============

def extract_semantics(blocks, tables, flat_nodes):
    """第五层主入口：综合各规则提取语义对象。"""
    # 项目信息（键值对）
    project_info, info_sources = _extract_project_info_from_blocks(blocks, flat_nodes)
    # 补充表格里的项目信息（项目基本情况表）
    for pt in tables:
        ttype, _, _ = classify_table(pt)
        if ttype == "projectInfo":
            # 行式键值表：第0列键，第1列值
            for row in pt.rows:
                cells = sorted(row, key=lambda x: x.col_index)
                if len(cells) >= 2:
                    key = cells[0].text.strip()
                    val = cells[1].text.strip()
                    for fkey, kws in PROJECT_INFO_FIELDS:
                        if any(k in key for k in kws) and not project_info.get(fkey):
                            project_info[fkey] = val
                            info_sources[fkey] = _src(flat_nodes, pt.block_index,
                                                      table_index=pt.block_index,
                                                      cell=f"r{cells[0].row_index}c{cells[0].col_index}")
    # 合并段落+表格的"项目信息要求"作为 RequirementItem
    reqs = []
    rid = 0
    for fkey, val in project_info.items():
        if val:
            reqs.append(RequirementItem(
                id=f"PI-{rid:04d}",
                category="projectInfo",
                type=fkey,
                text=f"{fkey}：{val}",
                value=val,
                source=info_sources.get(fkey, {}),
            ))
            rid += 1

    # 时间
    reqs.extend(_extract_datetimes(blocks, flat_nodes))
    # 金额
    reqs.extend(_extract_money(blocks, tables, flat_nodes))
    # 废标
    reqs.extend(extract_invalid_bids(blocks, flat_nodes))
    # 资格
    reqs.extend(_extract_by_keywords(blocks, flat_nodes, QUALIFICATION_KEYWORDS, "qualification", "QL"))
    # 商务
    reqs.extend(_extract_by_keywords(blocks, flat_nodes, COMMERCIAL_KEYWORDS, "commercial", "CM"))
    # 技术
    reqs.extend(_extract_by_keywords(blocks, flat_nodes, TECHNICAL_KEYWORDS, "technical", "TC"))
    # 提交
    reqs.extend(_extract_by_keywords(blocks, flat_nodes, SUBMISSION_KEYWORDS, "submission", "SB"))
    # 评分
    reqs.extend(extract_scoring_items(tables, flat_nodes))

    # 表格分类
    table_classifs = []
    for pt in tables:
        ttype, conf, kws = classify_table(pt)
        table_classifs.append({
            "blockIndex": pt.block_index,
            "type": ttype,
            "confidence": conf,
            "matchedKeywords": kws,
            "caption": pt.caption,
            "rowCount": pt.row_count,
            "colCount": pt.col_count,
        })

    # 检查清单
    checklist = build_checklist(blocks, tables, flat_nodes, project_info)

    return {
        "requirements": reqs,
        "projectInfo": project_info,
        "projectInfoSources": info_sources,
        "tableClassifications": table_classifs,
        "checklist": checklist,
    }
