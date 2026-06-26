# -*- coding: utf-8 -*-
"""
生成自包含 HTML 解析报告：完整内联前端渲染逻辑 + 数据，
追加一段初始化脚本直接渲染（不修改原 app.js），离线可看。
"""
import json, os

DOM_PATH = "/tmp/dom.json"
OUT = "/workspace/tests/解析报告_样例招标文件.html"

with open(DOM_PATH, encoding="utf-8") as f:
    dom = json.load(f)
with open("/workspace/frontend/css/style.css", encoding="utf-8") as f:
    css = f.read()
with open("/workspace/frontend/js/app.js", encoding="utf-8") as f:
    app_js = f.read()

# 追加初始化：设置内联数据并渲染（覆盖 app.js 末尾的空状态）
init_script = """
// ---- 离线报告初始化 ----
state.dom = window.__DOM__;
var _fn = document.getElementById('fileName');
if (_fn) _fn.textContent = '📄 ' + state.dom.documentInfo.fileName;
render();
"""

html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>招标文件解析报告 - {dom['documentInfo'].get('fileName','')}</title>
<style>{css}</style>
</head>
<body>
<header class="topbar">
  <div class="brand">📋 招标文件结构化解析报告（离线版）</div>
  <div class="actions"><span id="fileName" class="filename"></span></div>
</header>
<div class="layout">
  <nav class="sidebar">
    <a data-page="overview" class="nav-item active">① 文件解析概览</a>
    <a data-page="sections" class="nav-item">② 章节结构树</a>
    <a data-page="clauses" class="nav-item">③ 关键条款提取</a>
    <a data-page="tables" class="nav-item">④ 表格解析结果</a>
    <a data-page="checklist" class="nav-item">⑤ 投标检查清单</a>
    <div class="nav-footer" id="navFooter"></div>
  </nav>
  <main id="content" class="content"></main>
</div>
<div id="toast" class="toast"></div>
<script>window.__DOM__ = {json.dumps(dom, ensure_ascii=False)};</script>
<script>{app_js}</script>
<script>{init_script}</script>
</body>
</html>"""

with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(f"已生成自包含解析报告: {OUT}")
print(f"文件大小: {os.path.getsize(OUT)} 字节")
