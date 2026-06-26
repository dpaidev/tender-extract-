// ===== 招标文件结构化解析工作台 —— 前端 =====

const state = { dom: null, currentPage: 'overview', currentClauseCat: 'all' };

const CAT_NAMES = {
  projectInfo: '项目信息', qualification: '资格要求', invalidBid: '废标条款',
  scoring: '评分标准', technical: '技术要求', commercial: '商务要求', submission: '提交要求',
};
const FIELD_NAMES = {
  projectName: '项目名称', projectCode: '项目编号', purchaser: '招标人', agency: '招标代理',
  budget: '预算金额', maxPrice: '最高限价', deposit: '投标保证金', deliveryPeriod: '交货/服务期',
};
const TABLE_TYPE_NAMES = {
  scoring: '评分标准表', qualification: '资格审查表', technicalParam: '技术参数表',
  quotation: '报价表', projectInfo: '项目信息表', deviation: '偏离表', format: '格式表', unknown: '未识别',
};

// ===== 工具 =====
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function toast(msg, isErr) {
  const t = $('#toast');
  t.textContent = msg;
  t.className = 'toast show' + (isErr ? ' error' : '');
  setTimeout(() => t.className = 'toast', 2600);
}
function getBlockIndexFromSource(src) {
  if (!src) return null;
  if (src.paragraphIndex != null) return src.paragraphIndex;
  if (src.tableIndex != null) return src.tableIndex;
  return null;
}

// ===== 数据加载 =====
async function loadSample() {
  $('#content').innerHTML = '<div class="loading"><div class="spinner"></div><p style="margin-top:12px">正在解析样例招标文件…</p></div>';
  try {
    const res = await fetch('/api/sample');
    if (!res.ok) throw new Error((await res.json()).detail || '解析失败');
    state.dom = await res.json();
    $('#fileName').textContent = '📄 ' + state.dom.documentInfo.fileName;
    render();
    toast('解析完成');
  } catch (e) { toast(e.message, true); renderEmpty(); }
}

async function handleUpload(file) {
  if (!file.name.toLowerCase().endsWith('.docx')) { toast('仅支持 .docx 文件', true); return; }
  $('#content').innerHTML = '<div class="loading"><div class="spinner"></div><p style="margin-top:12px">正在上传并解析…</p></div>';
  const fd = new FormData();
  fd.append('file', file);
  try {
    const res = await fetch('/api/parse', { method: 'POST', body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || '解析失败');
    state.dom = await res.json();
    $('#fileName').textContent = '📄 ' + state.dom.documentInfo.fileName;
    render();
    toast('解析完成');
  } catch (e) { toast(e.message, true); renderEmpty(); }
}

// ===== 渲染入口 =====
function render() {
  if (!state.dom) { renderEmpty(); return; }
  const map = {
    overview: renderOverview, sections: renderSections, clauses: renderClauses,
    tables: renderTables, checklist: renderChecklist,
  };
  map[state.currentPage]();
  $('#navFooter').innerHTML = `${state.dom.parseStats.blockCount} 个块 · ${state.dom.parseStats.sectionCount} 个章节<br>${state.dom.parseStats.tableCount} 个表格 · ${state.dom.parseStats.requirementCount} 条条款`;
}

function renderEmpty() {
  $('#content').innerHTML = `
    <div class="empty">
      <div class="icon">📄</div>
      <h2>招标文件结构化解析工作台</h2>
      <p>点击右上角 <b>加载样例文件</b> 体验，或 <b>上传 docx</b> 解析你自己的招标文件。</p>
      <p style="margin-top:18px;color:#94a3b8;font-size:12px">第一阶段：基于 docx 本身的结构化解析引擎（不依赖大模型）</p>
    </div>`;
}

// ===== 页面一：概览 =====
function renderOverview() {
  const d = state.dom.documentInfo;
  const ps = state.dom.partsSummary;
  const pi = state.dom.projectInfo;
  const stats = [
    ['段落数', d.paragraphCount], ['表格数', d.tableCount], ['图片数', d.imageCount],
    ['章节数', state.dom.parseStats.sectionCount], ['条款数', state.dom.parseStats.requirementCount], ['样式数', state.dom.parseStats.styleCount],
  ];
  const flags = [
    ['含页眉', d.hasHeader], ['含页脚', d.hasFooter], ['含批注', d.hasComments], ['含修订痕迹', d.hasTrackedChanges],
  ];
  const html = `
    <div class="page-title">文件解析概览</div>
    <div class="page-desc">文档结构总览 · 内部零件清单 · 项目关键信息</div>
    <div class="card">
      <div class="card-title">📋 文档信息</div>
      <div class="kv-grid">
        <div class="kv"><span class="k">文件名</span><span class="v">${esc(d.fileName)}</span></div>
        <div class="kv"><span class="k">标题</span><span class="v">${esc(d.title)}</span></div>
      </div>
    </div>
    <div class="card">
      <div class="card-title">📊 结构统计</div>
      <div class="stat-grid">
        ${stats.map(([n,v]) => `<div class="stat"><div class="num">${v}</div><div class="label">${n}</div></div>`).join('')}
      </div>
      <div style="margin-top:14px;display:flex;gap:10px;flex-wrap:wrap">
        ${flags.map(([n,v]) => `<span class="tag" style="background:${v?'#d1fae5':'#f1f5f9'};color:${v?'#065f46':'#94a3b8'}">${v?'✓':'✗'} ${n}</span>`).join('')}
      </div>
    </div>
    <div class="card">
      <div class="card-title">📦 docx 内部零件（Parts）</div>
      <div class="kv-grid">
        <div class="kv"><span class="k">正文</span><span class="v">${ps.document||'—'}</span></div>
        <div class="kv"><span class="k">样式</span><span class="v">${ps.styles||'—'}</span></div>
        <div class="kv"><span class="k">编号</span><span class="v">${ps.numbering||'—'}</span></div>
        <div class="kv"><span class="k">页眉</span><span class="v">${ps.headers.length||'—'}</span></div>
        <div class="kv"><span class="k">页脚</span><span class="v">${ps.footers.length||'—'}</span></div>
        <div class="kv"><span class="k">批注</span><span class="v">${ps.comments||'无'}</span></div>
        <div class="kv"><span class="k">媒体文件</span><span class="v">${ps.media.length||'无'}</span></div>
        <div class="kv"><span class="k">关系数</span><span class="v">${ps.relationCount}</span></div>
      </div>
      ${d.headerTexts.length ? `<div style="margin-top:10px;padding:8px 12px;background:#f8fafc;border-radius:6px;font-size:12px;color:#64748b">页眉：${esc(d.headerTexts[0])}</div>`:''}
    </div>
    <div class="card">
      <div class="card-title">🔑 项目关键信息</div>
      <div class="kv-grid">
        ${Object.entries(FIELD_NAMES).map(([k,n]) => pi[k] ? `<div class="kv"><span class="k">${n}</span><span class="v">${esc(pi[k])}</span></div>`:'').join('')||'<div style="color:#94a3b8">未识别到结构化项目信息</div>'}
      </div>
    </div>`;
  $('#content').innerHTML = html;
}

// ===== 页面二：章节结构树 =====
function renderSections(highlightIndex) {
  const treeHtml = state.dom.sections.map(n => renderTreeNode(n)).join('');
  const docHtml = state.dom.blocks.map(b => renderBlock(b)).join('');
  $('#content').innerHTML = `
    <div class="page-title">章节结构树</div>
    <div class="page-desc">左侧为自动还原的章节目录，右侧为原文流。点击章节可定位原文，标题以蓝色标识。</div>
    <div class="sec-layout">
      <div class="sec-tree"><div class="card-title" style="margin-bottom:10px">📑 目录</div><div class="tree-card">${treeHtml}</div></div>
      <div class="sec-doc"><div class="card-title" style="margin-bottom:10px">📜 原文（${state.dom.blocks.length} 个块）</div><div class="card" style="padding:12px">${docHtml}</div></div>
    </div>`;
  // 绑定树点击
  document.querySelectorAll('.tree-node').forEach(el => {
    el.onclick = () => goToBlock(parseInt(el.dataset.idx));
  });
  if (highlightIndex != null) {
    setTimeout(() => goToBlock(highlightIndex), 50);
  }
}

function renderTreeNode(n) {
  const indent = (n.level - 1) * 16;
  return `<div class="tree-node" data-idx="${n.blockIndex}" style="padding-left:${12+indent}px">
            <span class="bnum">${esc(n.number)}</span>${n.number?' ':''}${esc(n.title)}
          </div>` + (n.children||[]).map(c => renderTreeNode(c)).join('');
}

function renderBlock(b) {
  if (b.type === 'table') {
    const cls = state.dom.tableClassifications.find(t => t.blockIndex === b.index);
    const tn = cls ? TABLE_TYPE_NAMES[cls.type] : '表格';
    return `<div class="block-item table-block" data-block="${b.index}" id="blk-${b.index}">
      <span class="bidx">#${b.index}</span>▦ 表格 ${b.rowCount}×${b.colCount}${cls&&cls.type!=='unknown'?`（${tn}）`:''} —— 见「表格解析结果」页
    </div>`;
  }
  const heading = b.isHeading;
  const text = b.text || '(空段落)';
  // 手动编号的标题 text 已含编号，不重复显示；自动编号才前置显示 number
  const showNum = heading && b.number && !text.startsWith(b.number);
  return `<div class="block-item ${heading?'heading':''}" data-block="${b.index}" id="blk-${b.index}">
    <span class="bidx">#${b.index}</span>${showNum?`<span class="bnum">${esc(b.number)} </span>`:''}${esc(text)}
  </div>`;
}

function goToBlock(idx) {
  if (state.currentPage !== 'sections') {
    state.currentPage = 'sections';
    updateNav();
    renderSections(idx);
    return;
  }
  const el = document.getElementById('blk-' + idx);
  if (el) {
    document.querySelectorAll('.block-item.highlight').forEach(e => e.classList.remove('highlight'));
    el.classList.add('highlight');
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
}

// ===== 页面三：关键条款 =====
function renderClauses() {
  const reqs = state.dom.requirements;
  const cats = ['all', ...Object.keys(CAT_NAMES)];
  const counts = { all: reqs.length };
  Object.keys(CAT_NAMES).forEach(c => counts[c] = reqs.filter(r => r.category === c).length);
  const activeCat = state.currentClauseCat;
  const list = activeCat === 'all' ? reqs : reqs.filter(r => r.category === activeCat);

  $('#content').innerHTML = `
    <div class="page-title">关键条款提取</div>
    <div class="page-desc">基于规则与关键词识别的招标条款，每条均可定位回原文。共 ${reqs.length} 条。</div>
    <div class="tabs">
      ${cats.map(c => `<div class="tab ${c===activeCat?'active':''}" data-cat="${c}">${c==='all'?'全部':CAT_NAMES[c]}<span class="count">${counts[c]}</span></div>`).join('')}
    </div>
    <div id="clauseList">${list.map(renderClause).join('') || '<div class="empty">该分类暂无条款</div>'}</div>`;

  document.querySelectorAll('.tab').forEach(el => {
    el.onclick = () => { state.currentClauseCat = el.dataset.cat; renderClauses(); };
  });
  document.querySelectorAll('.locate-btn').forEach(el => {
    el.onclick = () => {
      const idx = parseInt(el.dataset.idx);
      if (!isNaN(idx)) goToBlock(idx);
    };
  });
}

function renderClause(r) {
  const catName = CAT_NAMES[r.category] || r.category;
  const idx = getBlockIndexFromSource(r.source);
  return `<div class="clause">
    <div class="body">
      <div class="text">${esc(r.text)}</div>
      <div class="meta">
        <span class="tag cat-${r.category}">${catName}</span>
        ${r.value ? `<span class="value-badge">${esc(r.value)}</span>`:''}
        ${(r.keywords||[]).slice(0,4).map(k => `<span class="tag kw">${esc(k)}</span>`).join('')}
        <span>📍 ${esc(r.source?.section||'')}</span>
        ${idx!=null ? `<button class="locate-btn" data-idx="${idx}">定位原文 #${idx}</button>`:''}
      </div>
    </div>
  </div>`;
}

// ===== 页面四：表格解析 =====
function renderTables() {
  const tbls = state.dom.tables;
  const classifs = state.dom.tableClassifications;
  $('#content').innerHTML = `
    <div class="page-title">表格解析结果</div>
    <div class="page-desc">所有表格已还原为结构化网格（含合并单元格），并自动推断业务类型。共 ${tbls.length} 个表格。</div>
    ${tbls.map(t => {
      const cls = classifs.find(c => c.blockIndex === t.blockIndex) || {};
      const tName = TABLE_TYPE_NAMES[cls.type] || '未识别';
      return `<div class="tbl-item">
        <div class="tbl-head">
          <div><span class="tbl-caption">${esc(t.caption||'(无标题)')}</span><span class="type-badge" style="background:#eff6ff;color:#1e40af">${tName}</span></div>
          <div class="tbl-meta">块 #${t.blockIndex} · ${t.rowCount}行 × ${t.colCount}列 ${(cls.matchedKeywords||[]).length?`· 命中: ${cls.matchedKeywords.join('、')}`:''}</div>
        </div>
        ${renderTableGrid(t)}
      </div>`;
    }).join('')}`;
}

function renderTableGrid(t) {
  let html = '<table class="grid">';
  t.rows.forEach(row => {
    html += '<tr>';
    row.forEach(cell => {
      const tag = cell.isHeader ? 'th' : 'td';
      const cls = cell.isHeader ? ' class="header-cell"' : '';
      const span = (cell.rowSpan>1?` rowspan="${cell.rowSpan}"`:'') + (cell.colSpan>1?` colspan="${cell.colSpan}"`:'');
      html += `<${tag}${cls}${span}>${esc(cell.text||' ')}${cell.hasNestedTable?'<br><small style="color:#94a3b8">[嵌套表格]</small>':''}</${tag}>`;
    });
    html += '</tr>';
  });
  html += '</table>';
  return html;
}

// ===== 页面五：检查清单 =====
function renderChecklist() {
  const list = state.dom.checklist;
  const yes = list.filter(c => c.detected === true).length;
  const no = list.filter(c => c.detected === false).length;
  const unk = list.filter(c => c.detected == null).length;
  $('#content').innerHTML = `
    <div class="page-title">投标检查清单</div>
    <div class="page-desc">从原文自动生成的待确认事项。✓ 已检出要求 / ✗ 已检出"否定"（如不接受联合体）/ ? 未提及，需人工确认。</div>
    <div class="card" style="display:flex;gap:16px">
      <div class="stat"><div class="num" style="color:var(--success)">${yes}</div><div class="label">已检出</div></div>
      <div class="stat"><div class="num" style="color:var(--danger)">${no}</div><div class="label">否定项</div></div>
      <div class="stat"><div class="num" style="color:var(--text-light)">${unk}</div><div class="label">待确认</div></div>
    </div>
    ${list.map(c => {
      const st = c.detected === true ? ['yes','是'] : c.detected === false ? ['no','否'] : ['unknown','待确认'];
      const idx = getBlockIndexFromSource(c.source);
      return `<div class="check-item">
        <span class="status ${st[0]}">${st[1]}</span>
        <span class="q">${esc(c.question)}</span>
        <span class="ev">${esc(c.evidence)}</span>
        ${idx!=null ? `<button class="locate-btn" data-idx="${idx}">定位</button>`:''}
      </div>`;
    }).join('')}`;
  document.querySelectorAll('.locate-btn').forEach(el => {
    el.onclick = () => goToBlock(parseInt(el.dataset.idx));
  });
}

// ===== 导航 =====
function updateNav() {
  document.querySelectorAll('.nav-item').forEach(el => {
    el.classList.toggle('active', el.dataset.page === state.currentPage);
  });
}

// ===== 事件绑定 =====
document.querySelectorAll('.nav-item').forEach(el => {
  el.onclick = () => { state.currentPage = el.dataset.page; updateNav(); render(); };
});
$('#uploadBtn').onclick = () => $('#fileInput').click();
$('#fileInput').onchange = (e) => { if (e.target.files[0]) handleUpload(e.target.files[0]); };
$('#sampleBtn').onclick = loadSample;

// 初始
renderEmpty();
// 支持 ?sample=1 自动加载样例（便于截图测试与分享链接）
if (new URLSearchParams(location.search).get('sample') === '1') {
  loadSample();
}
