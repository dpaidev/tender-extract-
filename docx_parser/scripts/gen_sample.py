# -*- coding: utf-8 -*-
"""
生成模拟招标文件 docx —— 作为解析引擎的测试基准。
刻意包含以下"刁难"结构：
  1. 多级标题（Heading1/2/3 样式）
  2. 手动编号文本（"第一章"、"一、"、"1.1"、"（1）"）
  3. Word 自动编号列表（依赖 numbering.xml）
  4. 合并单元格表格（gridSpan 跨列 + vMerge 跨行）
  5. 嵌套多段单元格
  6. 页眉页脚
  7. 散布废标关键词、资格要求、评分标准、时间金额等招标语义
"""
import copy
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = "/workspace/tests/sample_tender.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def set_cell_bg(cell, color="D9E2F3"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), color)
    tcPr.append(shd)


def add_heading(doc, text, level):
    p = doc.add_heading(text, level=level)
    return p


def add_para(doc, text, bold=False, align=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(12)
    if align:
        p.alignment = align
    return p


def make_numbering(doc):
    """构造 numbering.xml：定义一个 abstractNum（十进制 1. 2. 3.）并绑定 numId=1。"""
    numbering = doc.part.numbering_part.element
    # 已有定义时先清空自定义部分
    abstract_num_id = 100
    num_id = 100

    abstract_num = OxmlElement('w:abstractNum')
    abstract_num.set(qn('w:abstractNumId'), str(abstract_num_id))
    # 多级编号：level0 -> "1." ; level1 -> "(1)" ; level2 -> "a)"
    configs = [
        (0, 'decimal', '%1.', 'left', Cm(0.74), Cm(0.74)),
        (1, 'decimalEnclosedParen', '%2)', 'left', Cm(1.48), Cm(0.74)),
        (2, 'lowerLetter', '%3)', 'left', Cm(2.22), Cm(0.74)),
    ]
    for ilvl, fmt, lvl_text, _j, ind, hang in configs:
        lvl = OxmlElement('w:lvl')
        lvl.set(qn('w:ilvl'), str(ilvl))
        lvl.set(qn('w:tplc'), '04070001')
        start = OxmlElement('w:start'); start.set(qn('w:val'), '1'); lvl.append(start)
        nfmt = OxmlElement('w:numFmt'); nfmt.set(qn('w:val'), fmt); lvl.append(nfmt)
        lt = OxmlElement('w:lvlText'); lt.set(qn('w:val'), lvl_text); lvl.append(lt)
        ppr = OxmlElement('w:pPr')
        ind_el = OxmlElement('w:ind')
        ind_el.set(qn('w:left'), str(int(ind.twips)))
        ind_el.set(qn('w:hanging'), str(int(hang.twips)))
        ppr.append(ind_el)
        lvl.append(ppr)
        abstract_num.append(lvl)

    numbering.append(abstract_num)

    num = OxmlElement('w:num')
    num.set(qn('w:numId'), str(num_id))
    aid = OxmlElement('w:abstractNumId'); aid.set(qn('w:val'), str(abstract_num_id))
    num.append(aid)
    numbering.append(num)
    return num_id


def set_para_numbering(paragraph, num_id, ilvl=0):
    pPr = paragraph._p.get_or_add_pPr()
    numPr = OxmlElement('w:numPr')
    ilvl_el = OxmlElement('w:ilvl'); ilvl_el.set(qn('w:val'), str(ilvl)); numPr.append(ilvl_el)
    numid_el = OxmlElement('w:numId'); numid_el.set(qn('w:val'), str(num_id)); numPr.append(numid_el)
    pPr.append(numPr)


def build():
    doc = Document()

    # ---------- 页眉页脚 ----------
    section = doc.sections[0]
    section.header_distance = Cm(1.5)
    hdr = section.header
    hp = hdr.paragraphs[0]
    hp.text = "某市智慧城市建设项目公开招标文件    编号：SC-2026-001"
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in hp.runs:
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x80, 0x80, 0x80)

    ftr = section.footer
    fp = ftr.paragraphs[0]
    fp.text = "第 "
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    # 插入页码字段
    run = fp.add_run()
    fldBegin = OxmlElement('w:fldChar'); fldBegin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = 'PAGE'
    fldEnd = OxmlElement('w:fldChar'); fldEnd.set(qn('w:fldCharType'), 'end')
    run._r.append(fldBegin); run._r.append(instr); run._r.append(fldEnd)
    fp.add_run(" 页")

    # ---------- 封面 ----------
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("某市智慧城市建设项目\n公开招标文件")
    r.bold = True
    r.font.size = Pt(26)
    doc.add_paragraph()
    info_p = doc.add_paragraph()
    info_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    info_p.add_run("项目编号：SC-2026-001\n招标人：某市信息中心\n招标代理：某招标有限公司\n2026年6月").font.size = Pt(14)
    doc.add_page_break()

    # ---------- 第一章 招标公告 ----------
    add_heading(doc, "第一章 招标公告", 1)
    add_heading(doc, "一、招标条件", 2)
    add_para(doc, "本招标项目某市智慧城市建设项目已由某市发展和改革委员会批准建设，"
                  "招标人为某市信息中心，资金来源为财政资金，出资比例为100%。"
                  "项目已具备招标条件，现进行公开招标。")
    add_heading(doc, "二、项目概况与招标范围", 2)
    add_heading(doc, "2.1 项目基本情况", 3)
    # 项目基本情况表（简单表格，4行2列）
    t = doc.add_table(rows=6, cols=2, style='Table Grid')
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    rows_data = [
        ("项目名称", "某市智慧城市建设项目"),
        ("项目编号", "SC-2026-001"),
        ("招标人", "某市信息中心"),
        ("招标代理", "某招标有限公司"),
        ("预算金额", "人民币 500 万元（最高限价 475 万元）"),
        ("交货期", "合同签订后 90 日历天内交付"),
    ]
    for i, (k, v) in enumerate(rows_data):
        t.cell(i, 0).text = k
        t.cell(i, 1).text = v
        set_cell_bg(t.cell(i, 0), "E7EEF7")
        for c in (0, 1):
            for p in t.cell(i, c).paragraphs:
                for run in p.runs:
                    run.font.size = Pt(11)
    add_para(doc, "")
    add_heading(doc, "2.2 投标人资格要求", 3)
    add_para(doc, "（1）投标人须是在中华人民共和国境内依法注册的独立法人，具有有效营业执照；")
    add_para(doc, "（2）投标人须具备信息安全服务资质三级及以上；")
    add_para(doc, "（3）投标人须具备建筑智能化工程施工专业承包二级及以上资质；")
    add_para(doc, "（4）投标人近三年（2023年1月1日至今）须至少完成1个合同金额不低于200万元的类似项目业绩；")
    add_para(doc, "（5）项目负责人须具备信息系统集成项目管理工程师资格证书，且无在建项目；")
    add_para(doc, "（6）本项目不接受联合体投标。")

    add_heading(doc, "2.3 投标报名及招标文件获取", 3)
    add_para(doc, "凡有意参加投标者，请于2026年6月10日至2026年6月16日（法定公休日、法定节假日除外），"
                  "每日上午9:00时至11:30时，下午14:00时至17:00时（北京时间，下同）在某招标有限公司报名。")

    add_heading(doc, "2.4 投标文件的递交", 3)
    add_para(doc, "投标文件递交截止时间（开标时间）：2026年7月15日09时30分。")
    add_para(doc, "投标文件递交地点：某市公共资源交易中心第一开标室。")
    add_para(doc, "逾期送达的或者未送达指定地点的投标文件，招标人不予受理。")

    # ---------- 第二章 投标人须知 ----------
    add_heading(doc, "第二章 投标人须知", 1)
    add_heading(doc, "一、总则", 2)
    add_heading(doc, "1.1 适用范围", 3)
    add_para(doc, "本须知适用于本招标项目的投标活动。")
    add_heading(doc, "1.2 投标人资格要求", 3)
    add_para(doc, "投标人应具备承担本招标项目的资质条件、能力和信誉，具体资格要求见第一章2.2款。"
                  "资格证明文件不满足要求的，其投标作无效投标处理。")

    add_heading(doc, "二、招标文件", 2)
    add_heading(doc, "2.1 招标文件的构成", 3)
    add_para(doc, "招标文件包括：招标公告、投标人须知、评标办法、合同主要条款、技术需求、投标文件格式。")

    add_heading(doc, "三、投标文件的编制", 2)
    add_heading(doc, "3.1 投标文件的组成", 3)
    add_para(doc, "投标文件应包括下列内容：")
    add_para(doc, "（1）投标函及投标函附录；")
    add_para(doc, "（2）法定代表人身份证明或授权委托书；")
    add_para(doc, "（3）投标保证金交纳凭证；")
    add_para(doc, "（4）资格证明文件（营业执照、资质证书、业绩证明、人员证书等）；")
    add_para(doc, "（5）商务文件（商务偏离表）；")
    add_para(doc, "（6）技术文件（技术方案、技术偏离表）；")
    add_para(doc, "（7）报价文件（开标一览表、报价明细表）；")
    add_para(doc, "（8）中小企业声明函（如适用）；")
    add_para(doc, "（9）招标文件要求的其他材料。")

    add_heading(doc, "3.2 投标报价", 3)
    add_para(doc, "投标报价应包括完成本招标项目所需的全部费用。投标报价超过最高限价的，"
                  "其投标将作为无效投标处理。本项目最高限价为475万元。")
    add_heading(doc, "3.3 投标保证金", 3)
    add_para(doc, "投标人应提交投标保证金人民币10万元。未按招标文件要求提交投标保证金的，"
                  "招标人将否决其投标。保证金须在投标截止时间前到账。")
    add_heading(doc, "3.4 投标有效期", 3)
    add_para(doc, "投标有效期为自投标截止之日起90个日历天。")

    add_heading(doc, "四、投标文件的递交", 2)
    add_heading(doc, "4.1 投标文件的密封和标记", 3)
    add_para(doc, "投标人应将投标文件密封递交。投标文件未按要求密封的，招标人将不予受理。"
                  "投标文件封面须加盖投标人公章并由法定代表人或其委托代理人签字。"
                  "未加盖公章或未签字的投标文件视为无效投标。")

    add_heading(doc, "4.2 投标截止时间", 3)
    add_para(doc, "投标人须在2026年7月15日09时30分前递交投标文件。逾期送达的投标文件，招标人不予受理。")

    add_heading(doc, "五、开标与评标", 2)
    add_heading(doc, "5.1 资格审查", 3)
    add_para(doc, "招标人将对投标人进行资格审查。资格审查不合格的投标人，其投标作无效投标处理。"
                  "资格审查标准见下表：")
    # 资格审查表（含跨行合并 vMerge）
    t2 = doc.add_table(rows=5, cols=4, style='Table Grid')
    t2.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_cells = ["序号", "审查因素", "审查标准", "审查结论"]
    for j, h in enumerate(hdr_cells):
        t2.cell(0, j).text = h
        set_cell_bg(t2.cell(0, j), "BDD7EE")
    # 第1列序号用跨行合并
    t2.cell(1, 0).text = "1"
    t2.cell(1, 1).text = "营业执照"
    t2.cell(1, 2).text = "提供有效营业执照副本复印件并加盖公章"
    t2.cell(1, 3).text = ""
    t2.cell(2, 0).merge(t2.cell(1, 0))  # 序号1跨两行
    t2.cell(2, 1).text = "资质证书"
    t2.cell(2, 2).text = "信息安全服务资质三级及以上、智能化施工二级及以上"
    t2.cell(2, 3).text = ""
    t2.cell(3, 0).text = "2"
    t2.cell(3, 1).text = "业绩证明"
    t2.cell(3, 2).text = "近三年1个200万元以上类似项目合同复印件"
    t2.cell(3, 3).text = ""
    t2.cell(4, 0).text = "3"
    t2.cell(4, 1).text = "人员证书"
    t2.cell(4, 2).text = "项目负责人信息系统集成项目管理工程师证书"
    t2.cell(4, 3).text = ""
    # 第4列结论跨5行合并
    t2.cell(1, 3).merge(t2.cell(4, 3))
    t2.cell(1, 3).text = "合格/不合格"
    add_para(doc, "")

    add_heading(doc, "5.2 评标方法", 3)
    add_para(doc, "本项目采用综合评分法，满分100分。其中价格分30分、技术分50分、商务分20分。")

    # ---------- 第三章 评标办法 ----------
    add_heading(doc, "第三章 评标办法", 1)
    add_heading(doc, "一、评标方法", 2)
    add_para(doc, "本项目采用综合评分法。评标委员会按照本章规定的评分标准对通过资格审查的投标文件进行评分，"
                  "得分最高的投标人为中标候选人。")

    add_heading(doc, "二、评分标准", 2)
    add_para(doc, "评分标准如下表所示：")
    # 评分标准表（含跨列合并 gridSpan + 跨行合并 vMerge）
    t3 = doc.add_table(rows=10, cols=5, style='Table Grid')
    t3.alignment = WD_TABLE_ALIGNMENT.CENTER
    # 表头：评审因素(跨行) | 评分项 | 评分标准 | 分值 | 备注
    t3.cell(0, 0).text = "评审因素"
    t3.cell(0, 1).text = "评分项"
    t3.cell(0, 2).text = "评分标准"
    t3.cell(0, 3).text = "分值"
    t3.cell(0, 4).text = "属性"
    for j in range(5):
        set_cell_bg(t3.cell(0, j), "BDD7EE")

    # 价格分（评审因素跨1行）
    t3.cell(1, 0).text = "价格分"
    t3.cell(1, 1).text = "投标报价"
    t3.cell(1, 2).text = "以有效投标人的最低评标价为基准价，投标报价得分=（基准价/投标报价）×30"
    t3.cell(1, 3).text = "30"
    t3.cell(1, 4).text = "客观分"

    # 技术分：评审因素"技术分"跨5行
    t3.cell(2, 0).text = "技术分"
    t3.cell(2, 1).text = "技术方案"
    t3.cell(2, 2).text = "方案科学合理、针对性强，优18-25分，良12-17分，一般6-11分"
    t3.cell(2, 3).text = "25"
    t3.cell(2, 4).text = "主观分"
    t3.cell(3, 1).text = "项目实施进度"
    t3.cell(3, 2).text = "进度安排合理、保障措施可行，优7-10分，良4-6分，一般1-3分"
    t3.cell(3, 3).text = "10"
    t3.cell(3, 4).text = "主观分"
    t3.cell(4, 1).text = "售后服务方案"
    t3.cell(4, 2).text = "售后服务体系完善，响应时间承诺优于要求的酌情加分"
    t3.cell(4, 3).text = "8"
    t3.cell(4, 4).text = "主观分"
    t3.cell(5, 1).text = "技术参数响应"
    t3.cell(5, 2).text = "完全响应技术参数要求得7分，每负偏离一项扣1分"
    t3.cell(5, 3).text = "7"
    t3.cell(5, 4).text = "客观分"
    # 技术分跨2-5行（共4行）
    t3.cell(2, 0).merge(t3.cell(5, 0))

    # 商务分：评审因素"商务分"跨4行
    t3.cell(6, 0).text = "商务分"
    t3.cell(6, 1).text = "企业业绩"
    t3.cell(6, 2).text = "每提供一个200万元以上类似项目得2分，最高10分"
    t3.cell(6, 3).text = "10"
    t3.cell(6, 4).text = "客观分"
    t3.cell(7, 1).text = "企业资质"
    t3.cell(7, 2).text = "具有信息安全服务资质二级及以上加5分；具有CMMI3级及以上加5分"
    t3.cell(7, 3).text = "10"
    t3.cell(7, 4).text = "客观分"
    # 商务分跨6-7行
    t3.cell(6, 0).merge(t3.cell(7, 0))

    # 合计行（跨列合并）
    t3.cell(8, 0).text = "合计"
    t3.cell(8, 0).merge(t3.cell(8, 2))
    t3.cell(8, 3).text = "100"
    t3.cell(8, 4).text = "—"
    # 废标说明行
    t3.cell(9, 0).text = "注"
    t3.cell(9, 0).merge(t3.cell(9, 4))
    t3.cell(9, 0).text = "注：投标报价超过最高限价的、未按要求提供资格证明文件的、未加盖公章的，作无效投标处理。"
    add_para(doc, "")

    add_heading(doc, "三、废标条款", 2)
    add_para(doc, "出现下列情形之一的，作无效投标处理：")
    add_para(doc, "（1）投标文件未按招标文件要求密封的；")
    add_para(doc, "（2）投标文件未加盖投标人公章或未经法定代表人或其委托代理人签字的；")
    add_para(doc, "（3）投标报价超过最高限价的；")
    add_para(doc, "（4）未按招标文件要求提交投标保证金的；")
    add_para(doc, "（5）投标有效期不满足招标文件要求的；")
    add_para(doc, "（6）资格证明文件不满足招标文件要求的；")
    add_para(doc, "（7）未按要求提供技术偏离表或商务偏离表的；")
    add_para(doc, "（8）逾期送达投标文件的。")

    # ---------- 第四章 合同主要条款 ----------
    add_heading(doc, "第四章 合同主要条款", 1)
    add_heading(doc, "一、付款方式", 2)
    add_para(doc, "合同签订后支付合同总价的30%预付款；货到验收合格后支付60%；"
                  "剩余10%作为质量保证金，质保期满后无息退还。")
    add_heading(doc, "二、履约保证金", 2)
    add_para(doc, "中标人应在签订合同前向招标人提交合同总价5%的履约保证金。")
    add_heading(doc, "三、违约责任", 2)
    add_para(doc, "因中标人原因导致逾期交付的，每逾期一日按合同总价的0.5‰支付违约金，"
                  "逾期超过30日的，招标人有权解除合同并没收履约保证金。")

    # ---------- 第五章 技术需求 ----------
    add_heading(doc, "第五章 技术需求", 1)
    add_heading(doc, "一、功能要求", 2)
    add_para(doc, "系统应满足以下功能要求：")
    # 使用自动编号列表
    num_id = make_numbering(doc)
    for req in [
        "建设统一的城市信息资源目录与数据共享交换平台；",
        "实现与不少于10个市级部门业务系统的数据对接；",
        "提供大数据分析研判与可视化决策支持功能；",
        "建设城市运行指挥中心大屏展示系统；",
        "提供移动端 APP，支持随时随地查看城市运行态势。",
    ]:
        p = doc.add_paragraph(req)
        set_para_numbering(p, num_id, ilvl=0)

    add_heading(doc, "二、技术参数表", 2)
    add_para(doc, "主要设备技术参数要求如下：")
    t4 = doc.add_table(rows=6, cols=4, style='Table Grid')
    t4.alignment = WD_TABLE_ALIGNMENT.CENTER
    th = ["序号", "设备名称", "技术参数要求", "是否实质性要求"]
    for j, h in enumerate(th):
        t4.cell(0, j).text = h
        set_cell_bg(t4.cell(0, j), "BDD7EE")
    dev_data = [
        ("1", "应用服务器", "CPU≥2颗16核，内存≥128GB，硬盘≥2×1.2TB SAS，冗余电源", "是"),
        ("2", "数据库服务器", "CPU≥2颗24核，内存≥256GB，硬盘≥8×1.8TB SAS，支持RAID5", "是"),
        ("3", "核心交换机", "交换容量≥2.56Tbps，端口≥48个千兆+4个万兆光口", "是"),
        ("4", "大屏显示单元", "LED显示屏，像素间距≤1.25mm，亮度≥600cd/㎡", "否"),
        ("5", "防火墙", "吞吐量≥10Gbps，并发连接数≥500万，支持IPS/AV", "是"),
    ]
    for i, row in enumerate(dev_data, 1):
        for j, v in enumerate(row):
            t4.cell(i, j).text = v
    add_para(doc, "")
    add_para(doc, '注：标注为"是"的技术参数为实质性要求，投标人不满足的作无效投标处理。', bold=True)

    # ---------- 第六章 投标文件格式 ----------
    add_heading(doc, "第六章 投标文件格式", 1)
    add_heading(doc, "一、投标函格式", 2)
    add_para(doc, "（投标函格式略，投标人须按本格式编制投标函，加盖公章并由法定代表人签字。）")
    add_heading(doc, "二、授权委托书格式", 2)
    add_para(doc, "（授权委托书格式略，须加盖公章。）")
    add_heading(doc, "三、开标一览表", 2)
    t5 = doc.add_table(rows=3, cols=3, style='Table Grid')
    t5.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(["项目名称", "投标报价（元）", "交货期"]):
        t5.cell(0, j).text = h
        set_cell_bg(t5.cell(0, j), "BDD7EE")
    t5.cell(1, 0).text = "某市智慧城市建设项目"
    t5.cell(1, 1).text = ""
    t5.cell(1, 2).text = "90日历天"
    t5.cell(2, 0).text = "投标人（盖章）："
    t5.cell(2, 0).merge(t5.cell(2, 1))
    t5.cell(2, 2).text = "法定代表人（签字）："

    add_heading(doc, "四、投标文件编制要求", 2)
    add_para(doc, "投标文件须提供正本1份、副本5份，电子版（U盘）1份。"
                  "投标文件须逐页加盖投标人公章。未逐页盖章的，视为无效投标。")

    doc.save(OUT)
    print("已生成测试招标文件:", OUT)


if __name__ == "__main__":
    build()
