# -*- coding: utf-8 -*-
"""快速验证解析引擎：用模拟招标文件跑通全流程，打印关键结果。"""
import json
import sys

sys.path.insert(0, "/workspace/backend")
from parser import parse_docx

dom = parse_docx("/workspace/tests/sample_tender.docx")
d = dom.to_dict()

print("=" * 60)
print("文档信息")
print(json.dumps(d["documentInfo"], ensure_ascii=False, indent=2))

print("=" * 60)
print("解析统计:", json.dumps(d["parseStats"], ensure_ascii=False))

print("=" * 60)
print("parts 概览:", json.dumps(d["partsSummary"], ensure_ascii=False, indent=2))

print("=" * 60)
print("项目信息:", json.dumps(d["projectInfo"], ensure_ascii=False, indent=2))

print("=" * 60)
print("章节树（前若干节点）:")
def show(nodes, depth=0):
    for n in nodes[:6]:
        print("  " * depth + f"[L{n['level']}] {n.get('number','')} {n['title']}  (block {n['blockIndex']}, content {n.get('contentStart')}-{n.get('contentEnd')})")
        show(n.get("children", []), depth + 1)
show(d["sections"])

print("=" * 60)
print(f"扁平章节数: {len(d['sectionFlat'])}")
for n in d["sectionFlat"][:20]:
    print(f"  [L{n['level']}] {n.get('number','')} {n['headingText']}  (block {n['blockIndex']})")

print("=" * 60)
print(f"表格数: {len(d['tables'])}")
for tc in d["tableClassifications"]:
    print(f"  block {tc['blockIndex']}: type={tc['type']} conf={tc['confidence']} caption={tc['caption']!r} kw={tc['matchedKeywords']}")

print("=" * 60)
print("第一个表格的结构（含合并）:")
if d["tables"]:
    t0 = d["tables"][0]
    print(f"  caption={t0['caption']!r} rows={t0['rowCount']} cols={t0['colCount']}")
    for row in t0["rows"][:3]:
        for c in row:
            print(f"    r{c['rowIndex']}c{c['colIndex']} span={c['rowSpan']}x{c['colSpan']} hdr={c['isHeader']} : {c['text'][:30]!r}")

print("=" * 60)
print("评分表结构（找 type=scoring 的表）:")
for t in d["tables"]:
    for tc in d["tableClassifications"]:
        if tc["blockIndex"] == t["blockIndex"] and tc["type"] == "scoring":
            print(f"  caption={t['caption']!r} rows={t['rowCount']} cols={t['colCount']}")
            for row in t["rows"][:4]:
                cells_str = " | ".join(f"r{c['rowIndex']}c{c['colIndex']}({c['rowSpan']}x{c['colSpan']})={c['text'][:18]!r}" for c in row)
                print("    " + cells_str)
            break

print("=" * 60)
print(f"条款总数: {len(d['requirements'])}")
from collections import Counter
cat_count = Counter(r["category"] for r in d["requirements"])
print("分类统计:", dict(cat_count))
print("\n废标条款示例:")
for r in d["requirements"]:
    if r["category"] == "invalidBid":
        print(f"  [{r['id']}] {r['text'][:60]}  src={r['source'].get('section','')[:30]}")
        print(f"      paragraphIndex={r['source'].get('paragraphIndex')} kw={r['keywords']}")

print("\n评分项示例:")
for r in d["requirements"][:3]:
    if r["category"] == "scoring":
        print(f"  [{r['id']}] {r['text'][:70]}  value={r['value']} src_table={r['source'].get('tableIndex')}")

print("\n金额/时间示例:")
for r in d["requirements"]:
    if r["value"] and r["category"] in ("projectInfo", "commercial") and r["type"] in ("最高限价","预算","投标保证金","deadline","opening"):
        print(f"  [{r['id']}] type={r['type']} value={r['value']} src={r['source'].get('section','')[:30]} para={r['source'].get('paragraphIndex')}")

print("=" * 60)
print("检查清单:")
for c in d["checklist"]:
    print(f"  {c['id']} {c['question']} -> detected={c['detected']} ev={c['evidence'][:40]!r}")
