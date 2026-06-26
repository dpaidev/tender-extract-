# -*- coding: utf-8 -*-
"""提取各页面渲染后的关键文本，验证数据正确性。"""
import os
os.environ.pop("NODE_OPTIONS", None)
from playwright.sync_api import sync_playwright
import time

URL = "http://127.0.0.1:8000/?sample=1"

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(URL)
    page.wait_for_selector(".page-title", timeout=15000)
    time.sleep(0.5)

    def check(label, selectors_expect):
        print(f"\n===== {label} =====")
        for sel, expect in selectors_expect:
            el = page.query_selector(sel)
            txt = (el.inner_text() if el else "(未找到)")
            ok = "✓" if expect in txt else "✗"
            print(f"  {ok} {sel}: 期望含「{expect}」-> {txt[:80]!r}")

    # 概览页
    check("概览页", [
        (".page-title", "文件解析概览"),
        (".stat .num", "104"),  # 段落数
    ])
    # 检查项目信息
    pi = page.query_selector_all(".kv .v")
    pi_texts = [e.inner_text() for e in pi]
    print("  项目信息包含 'SC-2026-001':", "✓" if any("SC-2026-001" in t for t in pi_texts) else "✗")
    print("  项目信息包含 '500':", "✓" if any("500" in t for t in pi_texts) else "✗")

    # 章节树页
    page.click('.nav-item[data-page="sections"]')
    time.sleep(1)
    check("章节树页", [
        (".tree-node", "招标公告"),
        (".block-item.heading", "第一章"),
    ])
    tn = page.query_selector_all(".tree-node")
    print(f"  章节树节点数: {len(tn)}")
    # 检查原文是否含表格块
    doc_txt = page.query_selector(".sec-doc .card").inner_text()
    print("  原文含'表格':", "✓" if "表格" in doc_txt else "✗")

    # 条款页
    page.click('.nav-item[data-page="clauses"]')
    time.sleep(0.8)
    check("条款页", [
        (".tab[data-cat='invalidBid'] .count", ""),
    ])
    # 点废标 tab
    page.click('.tab[data-cat="invalidBid"]')
    time.sleep(0.5)
    clause_txt = page.query_selector("#clauseList").inner_text()
    print("  废标条款含'无效投标':", "✓" if "无效投标" in clause_txt else "✗")
    print("  废标条款含'不予受理':", "✓" if "不予受理" in clause_txt else "✗")
    print("  废标条款含'定位原文'按钮:", "✓" if "定位原文" in clause_txt else "✗")

    # 评分项
    page.click('.tab[data-cat="scoring"]')
    time.sleep(0.5)
    sc_txt = page.query_selector("#clauseList").inner_text()
    print("  评分项含'技术分':", "✓" if "技术分" in sc_txt else "✗")
    print("  评分项含'30分':", "✓" if "30分" in sc_txt else "✗")

    # 表格页
    page.click('.nav-item[data-page="tables"]')
    time.sleep(0.8)
    tbl_txt = page.query_selector(".content").inner_text()
    check("表格页", [
        (".tbl-caption", "评分标准"),
    ])
    print("  含'评分标准表':", "✓" if "评分标准表" in tbl_txt else "✗")
    print("  含'资格审查表':", "✓" if "资格审查表" in tbl_txt else "✗")
    print("  含'技术参数表':", "✓" if "技术参数表" in tbl_txt else "✗")
    # 检查 colspan/rowspan 渲染
    tds = page.query_selector_all("table.grid td[rowspan], table.grid th[rowspan]")
    print(f"  含跨行合并单元格(rowspan)数: {len(tds)}")
    tds2 = page.query_selector_all("table.grid td[colspan], table.grid th[colspan]")
    print(f"  含跨列合并单元格(colspan)数: {len(tds2)}")

    # 检查清单页
    page.click('.nav-item[data-page="checklist"]')
    time.sleep(0.8)
    ck_txt = page.query_selector(".content").inner_text()
    check("检查清单页", [
        (".check-item .q", "投标保证金"),
    ])
    print("  含'是'状态:", "✓" if "是" in ck_txt else "✗")
    print("  含'否'状态(联合体):", "✓" if "否" in ck_txt else "✗")
    # 验证联合体=否
    items = page.query_selector_all(".check-item")
    for it in items:
        q = it.query_selector(".q").inner_text()
        st = it.query_selector(".status").inner_text()
        if "联合体" in q:
            print(f"  联合体检查项状态: {st} (期望'否')")

    # 定位原文测试
    page.click('.nav-item[data-page="clauses"]')
    time.sleep(0.5)
    page.click('.tab[data-cat="invalidBid"]')
    time.sleep(0.5)
    page.query_selector('.locate-btn').click()
    time.sleep(1.2)
    hl = page.query_selector(".block-item.highlight")
    print(f"\n===== 定位原文测试 =====")
    print("  高亮块存在:", "✓" if hl else "✗")
    print("  当前页面已切到章节树:", "✓" if page.query_selector('.tree-node') else "✗")

    browser.close()
    print("\n验证完成")
