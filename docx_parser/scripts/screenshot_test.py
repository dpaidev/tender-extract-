# -*- coding: utf-8 -*-
"""用 playwright 截图验证 5 个页面渲染。"""
import os
# 清除环境中有问题的 NODE_OPTIONS（bun shim 缺失会导致 node 崩溃）
os.environ.pop("NODE_OPTIONS", None)
from playwright.sync_api import sync_playwright
import time, os

SHOTS = "/workspace/tests/screenshots"
URL = "http://127.0.0.1:8000"

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(URL)
    time.sleep(1)
    # 加载样例
    page.click("#sampleBtn")
    page.wait_for_selector(".page-title", timeout=15000)
    time.sleep(1)
    page.screenshot(path=f"{SHOTS}/1_overview.png", full_page=False)

    pages = ["sections", "clauses", "tables", "checklist"]
    names = ["2_sections", "3_clauses", "4_tables", "5_checklist"]
    for pg, nm in zip(pages, names):
        page.click(f'.nav-item[data-page="{pg}"]')
        time.sleep(1.2)
        page.screenshot(path=f"{SHOTS}/{nm}.png", full_page=False)

    # 测试定位原文：进入条款页，点击第一个定位按钮
    page.click('.nav-item[data-page="clauses"]')
    time.sleep(1)
    # 点废标条款 tab
    page.click('.tab[data-cat="invalidBid"]')
    time.sleep(0.8)
    first_locate = page.query_selector('.locate-btn')
    if first_locate:
        first_locate.click()
        time.sleep(1.5)
        page.screenshot(path=f"{SHOTS}/6_locate.png", full_page=False)
        print("定位原文测试完成")

    # 检查控制台错误
    errors = []
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    time.sleep(0.5)
    print("控制台错误:", errors[-5:] if errors else "无")

    browser.close()
    print("截图完成")
    for f in sorted(os.listdir(SHOTS)):
        print("  ", f, os.path.getsize(f"{SHOTS}/{f}"), "bytes")
