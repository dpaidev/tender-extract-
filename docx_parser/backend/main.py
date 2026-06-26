# -*- coding: utf-8 -*-
"""
招标文件结构化解析工作台 —— 后端服务
==================================
提供 REST 接口：
  POST /api/parse   上传 docx 并解析，返回完整 TenderDOM
  GET  /api/dom     获取最近一次解析结果
  GET  /api/sample  用内置样例文件解析（便于快速体验）
静态托管前端工作台（/）。
"""
import os
import sys
import shutil
import tempfile

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parser import parse_docx

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
SAMPLE_DOCX = os.path.join(BASE_DIR, "tests", "sample_tender.docx")

app = FastAPI(title="招标文件结构化解析工作台", version="1.0")

# 最近解析缓存
_CACHE = {"dom": None, "fileName": None}


@app.post("/api/parse")
async def api_parse(file: UploadFile = File(...)):
    """上传 docx 并解析。"""
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="仅支持 .docx 文件")
    tmp = os.path.join(tempfile.gettempdir(), f"upload_{os.getpid()}_{file.filename}")
    with open(tmp, "wb") as f:
        shutil.copyfileobj(file.file, f)
    try:
        dom = parse_docx(tmp)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析失败：{e}")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    result = dom.to_dict()
    _CACHE["dom"] = result
    _CACHE["fileName"] = file.filename
    return JSONResponse(result)


@app.get("/api/dom")
async def api_dom():
    """获取最近一次解析结果。"""
    if _CACHE["dom"] is None:
        raise HTTPException(status_code=404, detail="尚未解析任何文件")
    return JSONResponse(_CACHE["dom"])


@app.get("/api/sample")
async def api_sample():
    """用内置样例招标文件解析。"""
    if not os.path.exists(SAMPLE_DOCX):
        raise HTTPException(status_code=404, detail="样例文件不存在")
    dom = parse_docx(SAMPLE_DOCX)
    result = dom.to_dict()
    _CACHE["dom"] = result
    _CACHE["fileName"] = os.path.basename(SAMPLE_DOCX)
    return JSONResponse(result)


# ---- 静态前端（放在最后，作为兜底）----
if os.path.isdir(FRONTEND_DIR):
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
