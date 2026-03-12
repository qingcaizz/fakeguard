# 谣言检测前端 API 对接实现计划

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `tools/rumor/index.html` 的 5 个视图从静态 Mock 数据切换为调用 Flask 后端真实 API（端口 5001）。

**Architecture:** 保持 HTML 结构和 CSS 完全不变，仅重写 `<script>` 块并在 `</body>` 前追加两个 div（toast + review-modal）。所有 API 调用通过统一 `api()` 封装，视图切换时自动触发对应视图的数据加载。

**Tech Stack:** 原生 JS (ES2020)，Fetch API，D3.js v7（已加载），后端 Flask 5001 端口

**Spec:** `docs/superpowers/specs/2026-03-12-rumor-frontend-api-design.md`

---

## Chunk 1: 基础设施（State + API层 + Toast + Modal）

### Task 1: 在 `</body>` 前追加 Toast 和 Modal HTML

**Files:**
- Modify: `tools/rumor/index.html`（在 `</body>` 前追加，约 2349 行）

- [ ] **Step 1: 在 `</body>` 标签前插入 Toast 和 Review Modal 的 HTML + CSS**

在 `tools/rumor/index.html` 的 `</body>` 前插入：

```html
  <!-- ===== TOAST ===== -->
  <div id="toast" style="
    position:fixed;bottom:24px;right:24px;
    background:#1a2040;border:1px solid rgba(255,255,255,0.12);
    padding:12px 18px;border-radius:2px;font-size:11px;
    font-family:'IBM Plex Mono',monospace;letter-spacing:0.04em;
    color:#dde6f5;z-index:9999;opacity:0;
    transition:opacity 0.25s;pointer-events:none;
    max-width:340px;line-height:1.5;
  "></div>

  <!-- ===== REVIEW MODAL ===== -->
  <div id="review-modal" style="
    display:none;position:fixed;inset:0;
    background:rgba(0,0,0,0.65);z-index:1000;
    align-items:center;justify-content:center;
  ">
    <div style="
      background:#0d1020;border:1px solid rgba(255,255,255,0.1);
      padding:28px;border-radius:2px;width:300px;
    ">
      <div style="font-size:12px;color:#8a9ab8;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:16px">
        人工复核 — 修正标签
      </div>
      <select id="review-label" style="
        width:100%;background:rgba(255,255,255,0.04);
        border:1px solid rgba(255,255,255,0.1);
        padding:8px 10px;font-size:11px;color:#dde6f5;
        font-family:'IBM Plex Mono',monospace;margin-bottom:16px;
        border-radius:1px;outline:none;
      ">
        <option value="真谣言">真谣言</option>
        <option value="假谣言">假谣言</option>
        <option value="未证实">未证实</option>
        <option value="非谣言">非谣言</option>
      </select>
      <div style="display:flex;gap:8px">
        <button onclick="submitReview()"
          style="flex:1;background:#ff4560;border:none;color:#fff;
          padding:8px;font-size:10px;letter-spacing:0.1em;
          font-family:'IBM Plex Mono',monospace;cursor:pointer;border-radius:1px">
          确认
        </button>
        <button onclick="closeReviewModal()"
          style="flex:1;background:transparent;border:1px solid rgba(255,255,255,0.15);
          color:#8a9ab8;padding:8px;font-size:10px;letter-spacing:0.1em;
          font-family:'IBM Plex Mono',monospace;cursor:pointer;border-radius:1px">
          取消
        </button>
      </div>
    </div>
  </div>
```

- [ ] **Step 2: 验证 HTML 合法性**

在浏览器直接打开 `tools/rumor/index.html`，确认页面正常渲染，无 JS 报错（此时 script 尚未改动）。

- [ ] **Step 3: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 添加 toast 通知和人工复核 modal"
```

---

### Task 2: 替换 `<script>` 块 — 全局基础设施

**Files:**
- Modify: `tools/rumor/index.html`（替换整个 `<script>` 块，约 2083-2346 行）

- [ ] **Step 1: 找到现有 `<script>` 块的起止行**

打开 `tools/rumor/index.html`，定位 `<script>` 标签（约 2083 行）和 `</script>` 标签（约 2346 行）。

- [ ] **Step 2: 用新 script 块替换，写入全局基础设施**

将原有 `<script>...</script>` 块替换为以下内容（分多个 Task 逐步补全，本步骤先写基础部分）：

```html
  <script>
    // ============================================================
    // 常量 & 全局状态
    // ============================================================
    const API_BASE = 'http://localhost:5001/api/v1/rumor';

    const state = {
      currentPostId: null,
      currentPredId: null,
      resultsPage: 1,
      resultsFilter: { label: '', query: '' },
      reviewTargetId: null,
      reviewRowEl: null,       // 正在复核的 <tr> 元素引用
      graphLoading: false,     // 传播图加载锁
      existingRiskScore: null  // 分析视图缓存的风险评分
    };

    // ============================================================
    // API 封装
    // ============================================================
    async function api(method, path, body = null, isFile = false, timeoutMs = 15000) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const opts = { method, signal: controller.signal };
        if (body && !isFile) {
          opts.headers = { 'Content-Type': 'application/json' };
          opts.body = JSON.stringify(body);
        } else if (body) {
          opts.body = body; // FormData
        }
        const res = await fetch(API_BASE + path, opts);
        const json = await res.json();
        if (json.code !== 0) throw new Error(json.message || '请求失败');
        return json.data;
      } catch (e) {
        if (e.name === 'AbortError') throw new Error('请求超时');
        throw e;
      } finally {
        clearTimeout(timer);
      }
    }

    // ============================================================
    // Toast 通知
    // ============================================================
    let _toastTimer = null;
    function toast(msg, type = 'info') {
      const el = document.getElementById('toast');
      const colors = { info: '#4a9eff', warn: '#eab308', error: '#ff4560', ok: '#22c55e' };
      el.style.borderLeftColor = colors[type] || colors.info;
      el.style.borderLeft = `3px solid ${colors[type] || colors.info}`;
      el.textContent = msg;
      el.style.opacity = '1';
      if (_toastTimer) clearTimeout(_toastTimer);
      _toastTimer = setTimeout(() => { el.style.opacity = '0'; }, 2500);
    }

    // ============================================================
    // 导航
    // ============================================================
    const viewNames = {
      upload: '数据接入', graph: '传播图预测',
      analysis: 'AI 多维分析', dashboard: '检测仪表盘', results: '结果归档'
    };

    function requirePost(viewId) {
      if (!state.currentPostId) {
        toast('请先上传数据', 'warn');
        switchView('upload', document.querySelector('.nav-item'));
        return false;
      }
      return true;
    }

    function switchView(viewId, navEl) {
      document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
      document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
      const el = document.getElementById('view-' + viewId);
      if (el) el.classList.add('active');
      if (navEl) navEl.classList.add('active');
      document.getElementById('breadcrumb-cur').textContent = viewNames[viewId] || viewId;

      if (viewId === 'graph')     { if (requirePost('graph'))    initGraph(); }
      if (viewId === 'analysis')  { if (requirePost('analysis')) initAnalysis(false); }
      if (viewId === 'dashboard') { if (requirePost('dashboard')) initDashboard(); }
      if (viewId === 'results')   loadResults();
    }
  </script>
```

- [ ] **Step 3: 浏览器验证导航可用**

打开页面，点击侧边栏各导航项，确认：
- 点击"传播图预测/AI多维分析/检测仪表盘"时，因 `currentPostId` 为空，自动跳回数据接入视图并弹出 toast
- 点击"数据接入/结果归档"正常切换视图

- [ ] **Step 4: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 全局 state + api 封装 + toast + 导航守卫"
```

---

## Chunk 2: 数据接入视图

### Task 3: 文件上传接入真实 API

**Files:**
- Modify: `tools/rumor/index.html`（在 script 块中追加上传相关函数）

上传视图的 HTML 已有：
- `<input type="file" id="file-input" onchange="handleFileSelect(this.files)">`
- `.queue-list` 容器（含3条静态示例）

- [ ] **Step 1: 在 script 末尾追加上传处理函数**

```javascript
    // ============================================================
    // 视图 1: 数据接入
    // ============================================================
    function handleDrop(e) {
      e.preventDefault();
      e.currentTarget.classList.remove('drag-over');
      if (e.dataTransfer.files.length > 0) handleFileSelect(e.dataTransfer.files);
    }

    async function handleFileSelect(files) {
      if (!files || files.length === 0) return;
      const file = files[0];
      const fd = new FormData();
      fd.append('file', file);

      toast('上传中...', 'info');
      try {
        const data = await api('POST', '/data/upload', fd, true);
        // data = { inserted: N, post_ids: [...] }
        state.currentPostId = data.post_ids[0];
        toast(`上传成功：${data.inserted} 条记录`, 'ok');
        prependQueueItem(file.name, data.inserted);
      } catch (e) {
        toast('上传失败：' + e.message, 'error');
      }
    }

    function prependQueueItem(filename, count) {
      const list = document.querySelector('.queue-list');
      // 移除旧的"开始检测"按钮（如有）
      const oldBtn = list.querySelector('.start-btn-wrap');
      if (oldBtn) oldBtn.remove();

      // 插入新条目
      const item = document.createElement('div');
      item.className = 'queue-item';
      item.innerHTML = `
        <div>
          <div class="queue-name">${filename}</div>
          <div class="queue-meta">已上传 · ${count} 条记录</div>
        </div>
        <div style="display:flex;align-items:center;gap:10px">
          <div class="progress-bar"><div class="progress-fill ready"></div></div>
          <span style="font-size:10px;color:var(--green);width:28px">✓</span>
        </div>
        <div class="queue-status ready">就绪</div>
      `;
      list.insertBefore(item, list.querySelector('.queue-item'));

      // 插入"开始检测"按钮
      const btnWrap = document.createElement('div');
      btnWrap.className = 'start-btn-wrap';
      btnWrap.style.cssText = 'padding:12px 0 4px;';
      btnWrap.innerHTML = `
        <button class="tb-btn primary" style="width:100%"
          onclick="switchView('graph', document.querySelectorAll('.nav-item')[1])">
          开始检测 →
        </button>
      `;
      list.insertBefore(btnWrap, list.firstChild);
    }
```

- [ ] **Step 2: 确保后端已启动再测试**

```bash
cd tools/rumor/backend
pip install -r requirements.txt   # 首次
python app.py                      # 启动，监听 5001
```

- [ ] **Step 3: 手动测试上传**

1. 浏览器打开 `index.html`
2. 准备一个测试 JSON 文件：
```json
[{"post_id":"test001","content":"测试帖子内容","publisher_info":{"verified":false,"followers":100}}]
```
3. 拖拽或选择该文件，确认：
   - toast 显示"上传成功：1 条记录"
   - 队列列表顶部出现新条目 + "开始检测"按钮
   - `state.currentPostId` = `"test001"`（可在 console 打印验证）

- [ ] **Step 4: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 数据接入视图接入真实上传 API"
```

---

## Chunk 3: 传播图预测视图

### Task 4: 传播图接入真实 API

**Files:**
- Modify: `tools/rumor/index.html`

传播图视图 HTML 已有：
- `.post-card`（内含 `.post-id`、`.post-content`、`.post-meta`）
- `#stat-nodes`, `#stat-predicted`, `#stat-conf`, `#stat-depth`
- `#graph-svg`（D3 渲染目标）
- `.checkpoint-btn` × 6

- [ ] **Step 1: 追加传播图相关函数**

```javascript
    // ============================================================
    // 视图 2: 传播图预测
    // ============================================================
    let svgEl, simulation, zoomBehavior, gMain;
    let currentCheckpoint = 30;

    async function initGraph() {
      if (state.graphLoading) return;
      state.graphLoading = true;
      // 禁用所有截点按钮防竞态
      document.querySelectorAll('.checkpoint-btn').forEach(b => b.disabled = true);

      try {
        // 1. 预测图
        const predData = await api(
          'POST',
          `/posts/${state.currentPostId}/predict-graph`,
          { checkpoint_minutes: currentCheckpoint }
        );
        // predData = { pred_id, node_count, avg_confidence, max_depth, checkpoint_minutes }
        state.currentPredId = predData.pred_id;

        // 2. 获取 D3 格式数据
        const graphData = await api('GET', `/predictions/${predData.pred_id}/graph`);
        // graphData = { nodes, links, meta }

        // 更新 stat pills
        document.getElementById('stat-nodes').textContent = predData.node_count;
        document.getElementById('stat-conf').textContent = predData.avg_confidence;
        document.getElementById('stat-depth').textContent = predData.max_depth;
        const predicted = graphData.nodes.filter(n => !n.is_observed).length;
        document.getElementById('stat-predicted').textContent = predicted;

        // 更新 post-card
        updatePostCard();

        // 渲染 D3
        renderGraph(graphData);

      } catch (e) {
        toast('传播图加载失败：' + e.message, 'error');
      } finally {
        state.graphLoading = false;
        document.querySelectorAll('.checkpoint-btn').forEach(b => b.disabled = false);
      }
    }

    function updatePostCard() {
      const pid = state.currentPostId || '—';
      const pidEl = document.querySelector('.post-id');
      if (pidEl) pidEl.textContent = `POST_ID: ${pid.slice(0,8)} · 已上传`;
    }

    function selectCheckpoint(btn, minutes) {
      if (state.graphLoading) return;
      document.querySelectorAll('.checkpoint-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentCheckpoint = minutes;
      initGraph();
    }

    function renderGraph(data) {
      svgEl = document.getElementById('graph-svg');
      const W = svgEl.clientWidth || 700;
      const H = svgEl.clientHeight || 500;
      const svg = d3.select('#graph-svg');
      svg.selectAll('*').remove();

      zoomBehavior = d3.zoom().scaleExtent([0.3, 3]).on('zoom', e => {
        gMain.attr('transform', e.transform);
      });
      svg.call(zoomBehavior);
      gMain = svg.append('g');

      const defs = svg.append('defs');
      const filter = defs.append('filter').attr('id', 'glow');
      filter.append('feGaussianBlur').attr('stdDeviation', '3').attr('result', 'coloredBlur');
      const feMerge = filter.append('feMerge');
      feMerge.append('feMergeNode').attr('in', 'coloredBlur');
      feMerge.append('feMergeNode').attr('in', 'SourceGraphic');

      const link = gMain.append('g').selectAll('line')
        .data(data.links).join('line')
        .attr('stroke', d => d.is_predicted ? 'rgba(255,69,96,0.4)' : 'rgba(200,210,230,0.5)')
        .attr('stroke-width', d => d.confidence * 2.5)
        .attr('stroke-dasharray', d => d.is_predicted ? '5,4' : null)
        .attr('stroke-linecap', 'round');

      const node = gMain.append('g').selectAll('g')
        .data(data.nodes).join('g')
        .call(d3.drag()
          .on('start', (e, d) => { if (!e.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
          .on('drag',  (e, d) => { d.fx = e.x; d.fy = e.y; })
          .on('end',   (e, d) => { if (!e.active) simulation.alphaTarget(0); d.fx = null; d.fy = null; })
        );

      node.append('circle')
        .attr('r', d => d.isSource ? 14 : (d.is_observed ? 6 + d.influence * 6 : 4 + d.influence * 4))
        .attr('fill', d => {
          if (d.isSource) return '#ff4560';
          if (d.is_observed) return `rgba(200,210,230,${0.5 + d.influence * 0.5})`;
          return 'rgba(50,65,100,0.8)';
        })
        .attr('stroke', d => d.isSource ? '#ff7090' : (d.is_observed ? 'rgba(200,210,230,0.4)' : 'rgba(90,110,160,0.5)'))
        .attr('stroke-width', d => d.isSource ? 2 : 1)
        .attr('filter', d => d.isSource ? 'url(#glow)' : null)
        .on('mouseover', (e, d) => showTooltip(e, d))
        .on('mousemove', (e) => moveTooltip(e))
        .on('mouseout', () => hideTooltip());

      node.filter(d => d.isSource).append('text')
        .attr('dy', -18).attr('text-anchor', 'middle')
        .attr('fill', '#ff4560').attr('font-size', 9)
        .attr('font-family', 'IBM Plex Mono').attr('letter-spacing', '0.1em')
        .text('SOURCE');

      simulation = d3.forceSimulation(data.nodes)
        .force('link', d3.forceLink(data.links).id(d => d.id).distance(d => d.is_predicted ? 80 : 60).strength(0.8))
        .force('charge', d3.forceManyBody().strength(-180))
        .force('center', d3.forceCenter(W / 2, H / 2))
        .force('collision', d3.forceCollide(d => (d.isSource ? 20 : 15)))
        .on('tick', () => {
          link.attr('x1', d => d.source.x).attr('y1', d => d.source.y)
              .attr('x2', d => d.target.x).attr('y2', d => d.target.y);
          node.attr('transform', d => `translate(${d.x},${d.y})`);
        });
    }

    function showTooltip(e, d) {
      const tt = document.getElementById('graph-tooltip');
      document.getElementById('tt-id').textContent = `NODE: ${d.id.toUpperCase()}`;
      document.getElementById('tt-influence').textContent = d.influence.toFixed(2);
      document.getElementById('tt-followers').textContent = d.followers?.toLocaleString() || '—';
      document.getElementById('tt-verified').textContent = d.verified ? '已认证' : '未认证';
      document.getElementById('tt-type').textContent = d.isSource ? '源帖子' : (d.is_observed ? '已观测' : 'HeGAN 预测');
      tt.classList.add('show');
    }
    function moveTooltip(e) {
      const tt = document.getElementById('graph-tooltip');
      const area = document.querySelector('.graph-canvas-area').getBoundingClientRect();
      tt.style.left = (e.clientX - area.left + 12) + 'px';
      tt.style.top  = (e.clientY - area.top  + 12) + 'px';
    }
    function hideTooltip() {
      document.getElementById('graph-tooltip').classList.remove('show');
    }
    function zoomIn()    { d3.select('#graph-svg').transition().call(zoomBehavior.scaleBy, 1.4); }
    function zoomOut()   { d3.select('#graph-svg').transition().call(zoomBehavior.scaleBy, 0.7); }
    function resetZoom() { d3.select('#graph-svg').transition().call(zoomBehavior.transform, d3.zoomIdentity); }
```

- [ ] **Step 2: 手动测试传播图**

1. 上传一条帖子（见 Task 3）
2. 点击"开始检测" → 进入传播图视图
3. 确认：
   - stat-nodes / stat-predicted / stat-conf / stat-depth 显示真实数值
   - D3 图正常渲染（有红色中心节点 SOURCE）
   - 切换截点（如 60 分钟）后节点数量增多
   - 快速连续点击截点不会出现多重渲染

- [ ] **Step 3: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 传播图预测视图接入真实 API"
```

---

## Chunk 4: AI 多维分析视图

### Task 5: 分析视图接入 LLM API

**Files:**
- Modify: `tools/rumor/index.html`

分析视图 HTML 已有：
- `.analysis-right`（含 `.accordion-item` × 6，静态内容）
- `.risk-bar-wrap` / `#risk-indicator`
- `.op-content`（帖子文本）

- [ ] **Step 1: 在分析视图 `.analysis-info-header` 后追加"重新生成"按钮**

在 HTML 中找到 `id="view-analysis"` 内的：
```html
<div class="analysis-info-header">LLM 多视角分析 · GLM-4.5</div>
```
在其后插入：
```html
<button id="btn-gen-analysis"
  onclick="generateAnalysis()"
  style="font-size:9px;letter-spacing:0.1em;background:rgba(255,69,96,0.15);
  border:1px solid rgba(255,69,96,0.3);color:#ff4560;padding:4px 12px;
  cursor:pointer;font-family:'IBM Plex Mono',monospace;margin-bottom:12px">
  ↺ 重新生成
</button>
```

- [ ] **Step 2: 给 analysis-right 的 accordion 容器加 id**

找到：
```html
<div class="analysis-stage-label">阶段一：核心事实与内容审查</div>
```
其上方添加 `id="accordion-root"`，用于动态渲染时清空并替换内容。

实际操作：将 `.analysis-right` 中，从 `<div class="analysis-stage-label">阶段一` 到最后一个 `</div>（关闭 .analysis-right）` 之前的所有静态 accordion 内容包裹在：
```html
<div id="accordion-root">
  <!-- 静态内容保留作为初始占位，initAnalysis() 会替换 -->
  ...
</div>
```

- [ ] **Step 3: 追加分析视图 JS 函数**

```javascript
    // ============================================================
    // 视图 3: AI 多维分析
    // ============================================================
    const RATIONALE_META = [
      { key: 'source_background',    stage: 1, title: '来源与背景信息分析',       role: '事实核查专家',           tags: ['来源审查', '背景核查', '综合评估'] },
      { key: 'emotional_words',      stage: 1, title: '极端与绝对化语言识别',     role: '语义和话术分析专家',     tags: ['词汇识别', '煽动性分析', '综合评估'] },
      { key: 'logic_fallacy',        stage: 1, title: '逻辑一致性与常识识别',     role: '逻辑分析专家',           tags: ['论点拆解', '逻辑审查', '矛盾检查', '常识比对'] },
      { key: 'publisher_motivation', stage: 2, title: '动机与意图刻画',           role: '网络行为和心理画像分析专家', tags: ['证据整合 R1-R3', '动机推演', '整合结论'] },
      { key: 'emotion_incitation',   stage: 2, title: '情感倾向与情绪价值分析',   role: '情感与语义分析专家',     tags: ['情感识别', '价值分析', '综合评估'] },
      { key: 'credibility',          stage: 2, title: '发布者可信度分析',         role: '信源评估专家',           tags: ['画像审查', '行为-内容交叉验证', '信源定级'] },
    ];

    async function initAnalysis(readonly = false) {
      const genBtn = document.getElementById('btn-gen-analysis');
      if (genBtn) genBtn.style.display = readonly ? 'none' : '';

      const root = document.getElementById('accordion-root');
      if (!root) return;

      try {
        const data = await api('GET', `/results?post_id=${encodeURIComponent(state.currentPostId)}&page_size=1`);
        // data = { total, page, page_size, items: [...] }
        const item = (data.items || [])[0];
        if (item && item.llm_rationales) {
          state.existingRiskScore = item.risk_score ?? null;
          renderRationales(item.llm_rationales, item.risk_score);
        } else {
          root.innerHTML = `
            <div style="color:var(--text-dim);font-size:11px;padding:24px 0;text-align:center;letter-spacing:0.06em">
              暂无 LLM 分析结果 — 点击「↺ 重新生成」开始分析
            </div>`;
        }
      } catch (e) {
        toast('加载分析结果失败：' + e.message, 'error');
      }
    }

    function renderRationales(rationales, riskScore) {
      const root = document.getElementById('accordion-root');
      if (!root) return;

      const s1 = rationales.stage_1_fact_review || {};
      const s2 = rationales.stage_2_user_review  || {};
      const allData = { ...s1, ...s2 };

      let html = '<div class="analysis-stage-label">阶段一：核心事实与内容审查</div>';
      let stage1Done = false;

      RATIONALE_META.forEach((m, idx) => {
        if (m.stage === 2 && !stage1Done) {
          html += '<div class="analysis-stage-label" style="margin-top:20px">阶段二：用户与行为审查</div>';
          stage1Done = true;
        }
        const text = allData[m.key] || '（暂无内容）';
        const tags = m.tags.map(t => `<span class="acc-tag">${t}</span>`).join('');
        html += `
          <div class="accordion-item open">
            <div class="accordion-header" onclick="toggleAccordion(this)">
              <div class="acc-num">${idx + 1}</div>
              <div>
                <div class="acc-title">${m.title}</div>
                <div class="acc-role">角色：${m.role}</div>
              </div>
              <div class="acc-chevron">▾</div>
            </div>
            <div class="accordion-body">
              <div class="accordion-content">
                <div class="acc-tags">${tags}</div>
                <div class="acc-text">${text}</div>
                <div class="llm-meta">
                  <span>GLM-4.5 · stage_${m.stage}.${m.key}</span>
                </div>
              </div>
            </div>
          </div>`;
      });

      root.innerHTML = html;

      // 更新风险评分指示器
      if (riskScore != null) {
        const indicator = document.getElementById('risk-indicator');
        const scoreEl   = document.querySelector('.rsn-val');
        if (indicator) setTimeout(() => { indicator.style.left = (riskScore * 100).toFixed(1) + '%'; }, 300);
        if (scoreEl)   scoreEl.textContent = riskScore.toFixed(3);
      }
    }

    function showAnalysisSkeleton() {
      const root = document.getElementById('accordion-root');
      if (!root) return;
      let html = '';
      for (let i = 0; i < 6; i++) {
        html += `
          <div class="accordion-item" style="margin-bottom:8px">
            <div style="height:40px;background:rgba(255,255,255,0.04);border-radius:1px;
              animation:pulse 1.5s ease-in-out infinite;"></div>
          </div>`;
      }
      root.innerHTML = `<style>@keyframes pulse{0%,100%{opacity:.4}50%{opacity:.8}}</style>` + html;
    }

    async function generateAnalysis() {
      const backup = document.getElementById('accordion-root')?.innerHTML;
      showAnalysisSkeleton();
      const genBtn = document.getElementById('btn-gen-analysis');
      if (genBtn) genBtn.disabled = true;

      try {
        const data = await api(
          'POST',
          `/posts/${state.currentPostId}/llm-rationales`,
          null, false, 60000
        );
        // data = { result_id, llm_rationales: { stage_1_fact_review, stage_2_user_review } }
        renderRationales(data.llm_rationales, state.existingRiskScore);
        toast('分析生成完成', 'ok');
      } catch (e) {
        const root = document.getElementById('accordion-root');
        if (root && backup) root.innerHTML = backup;
        toast(e.message === '请求超时' ? '分析超时（>60s），请重试' : '生成失败：' + e.message, 'error');
      } finally {
        if (genBtn) genBtn.disabled = false;
      }
    }

    function toggleAccordion(header) {
      header.parentElement.classList.toggle('open');
    }
```

- [ ] **Step 4: 手动测试分析视图**

1. 上传帖子（test001）→ 开始检测 → 切换到 AI 多维分析视图
2. 确认：
   - 若数据库中无分析结果，显示"暂无 LLM 分析结果"
3. 点击"↺ 重新生成"：
   - 6个骨架屏 placeholder 出现
   - 等待 LLM 返回（10-30s）
   - 6个 accordion 展开，显示真实 LLM 内容
4. 切换到结果归档，点击"详情"返回分析视图：
   - "重新生成"按钮隐藏（readonly=true）
   - 已有分析内容正常展示

- [ ] **Step 5: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): AI 多维分析视图接入 LLM API，骨架屏+只读模式"
```

---

## Chunk 5: 检测仪表盘视图

### Task 6: 仪表盘接入真实分类 API

**Files:**
- Modify: `tools/rumor/index.html`

仪表盘 HTML 已有：
- `#gauge-num`, `#gauge-arc`, `#gauge-needle`
- `#rf1`~`#rf4`（风险因子进度条）
- `.gauge-label-final`
- `.mc-val` × 3（metric cards）

- [ ] **Step 1: 追加仪表盘 JS 函数**

```javascript
    // ============================================================
    // 视图 4: 检测仪表盘
    // ============================================================
    async function initDashboard() {
      try {
        const data = await api('POST', `/posts/${state.currentPostId}/classify`);
        // data = { final_label, risk_score, confidence }
        animateDashboard(data.risk_score, data.confidence, data.final_label);
      } catch (e) {
        toast('分类失败：' + e.message, 'error');
      }
    }

    function animateDashboard(riskScore, confidence, finalLabel) {
      const target   = riskScore;
      const duration = 1400;
      const start    = performance.now();
      const totalLen = 314;

      // 更新标签文字
      const labelEl = document.querySelector('.gauge-label-final');
      if (labelEl) labelEl.textContent = finalLabel;

      // 更新 metric cards
      const cards = document.querySelectorAll('.mc-val');
      if (cards[0]) cards[0].innerHTML = `${riskScore.toFixed(3)}<span class="mc-unit">/ 1.0</span>`;
      if (cards[1]) cards[1].innerHTML = `${(confidence * 100).toFixed(1)}<span class="mc-unit">%</span>`;
      // cards[2] 传播规模保留 Mock

      function easeOut(t) { return 1 - Math.pow(1 - t, 3); }

      function tick(now) {
        const t = Math.min((now - start) / duration, 1);
        const e = easeOut(t);
        const val = target * e;

        document.getElementById('gauge-num').textContent = val.toFixed(3);
        const arcLen = val * totalLen;
        document.getElementById('gauge-arc').setAttribute('stroke-dasharray', `${arcLen} ${totalLen - arcLen + 200}`);
        const angle = -90 + val * 180;
        document.getElementById('gauge-needle').setAttribute('transform', `rotate(${angle}, 130, 140)`);

        if (t < 1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);

      // 风险因子进度条（Mock 值，后端未提供细分）
      setTimeout(() => {
        const bars = [
          { id: 'rf1', w: Math.round(riskScore * 100) },
          { id: 'rf2', w: Math.round(confidence * 100) },
          { id: 'rf3', w: 60 },
          { id: 'rf4', w: Math.round((1 - riskScore) * 100) }
        ];
        bars.forEach((b, i) => {
          setTimeout(() => {
            const el = document.getElementById(b.id);
            if (el) {
              el.style.transition = 'width 0.7s cubic-bezier(0.16,1,0.3,1)';
              el.style.width = b.w + '%';
            }
          }, i * 100);
        });
      }, 200);
    }
```

- [ ] **Step 2: 手动测试仪表盘**

1. 上传帖子 → 开始检测 → 传播图视图 → 点击侧边栏"检测仪表盘"
2. 确认：
   - 仪表盘指针从 0 动画到真实 `risk_score`
   - `gauge-label-final` 显示真实标签（真谣言/假谣言/未证实/非谣言）
   - 综合风险评分 metric 显示真实值
   - 检测置信度 metric 显示真实值（百分比）

- [ ] **Step 3: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 检测仪表盘接入真实分类 API"
```

---

## Chunk 6: 结果归档视图

### Task 7: 结果列表、分页、搜索、PDF、复核

**Files:**
- Modify: `tools/rumor/index.html`

结果归档 HTML 已有：
- `.search-input`（搜索框）
- `.filter-select` × 2（标签筛选、日期筛选）
- `<tbody>`（静态6行，需清空后动态渲染）
- `.results-footer`（含分页，需动态渲染）
- "导出 PDF" 按钮、"批量检测"按钮

- [ ] **Step 1: 给 `<tbody>` 和 `.results-footer` 加 id**

HTML 改动（两处）：
```html
<!-- 将 <tbody> 改为 -->
<tbody id="results-tbody"></tbody>

<!-- 将 .results-footer 的 .page-info 改为 -->
<div class="page-info" id="page-info"></div>

<!-- 将 .page-btns 改为 -->
<div class="page-btns" id="page-btns"></div>
```

- [ ] **Step 2: 追加结果归档 JS 函数**

```javascript
    // ============================================================
    // 视图 5: 结果归档
    // ============================================================
    const LABEL_CLASS = {
      '真谣言': 'rumor', '假谣言': 'false', '未证实': 'unknown', '非谣言': 'false'
    };

    async function loadResults() {
      const { label, query } = state.resultsFilter;
      const params = new URLSearchParams({ page: state.resultsPage, page_size: 20 });
      if (label) params.set('label', label);
      if (query) params.set('post_id', query);

      try {
        const data = await api('GET', `/results?${params}`);
        // data = { total, page, page_size, items: [...] }
        renderResultsTable(data.items || []);
        renderPagination(data.total, data.page, data.page_size);
      } catch (e) {
        toast('加载结果失败：' + e.message, 'error');
      }
    }

    function renderResultsTable(items) {
      const tbody = document.getElementById('results-tbody');
      if (!tbody) return;

      if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--text-dim);padding:32px">暂无数据</td></tr>`;
        return;
      }

      tbody.innerHTML = items.map(item => {
        const pid     = item.post_id || '—';
        const label   = item.final_label || '—';
        const score   = item.risk_score != null ? item.risk_score.toFixed(3) : '—';
        const time    = (item.updated_at || '').slice(0, 16).replace('T', ' ');
        const cls     = LABEL_CLASS[label] || 'unknown';
        const scoreClass = item.risk_score > 0.6 ? 'high' : item.risk_score > 0.4 ? 'mid' : 'low';
        return `
          <tr data-result-id="${item.result_id || ''}" data-post-id="${pid}" data-label="${label}">
            <td style="color:var(--red);letter-spacing:0.05em">${pid.slice(0,8)}</td>
            <td style="color:var(--text);max-width:220px">
              <div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">
                ${(item.content_preview || pid)}
              </div>
            </td>
            <td class="score-cell ${scoreClass}">${score}</td>
            <td><span class="label-badge ${cls}">${label}</span></td>
            <td>${time}</td>
            <td>—</td>
            <td>
              <div class="action-btns">
                <button class="act-btn" onclick="viewDetail('${pid}', this)">详情</button>
                <button class="act-btn" onclick="openReviewModal('${item.result_id}', '${label}', this.closest('tr'))">复核</button>
                <button class="act-btn" onclick="exportPDF('${item.result_id}')">PDF</button>
              </div>
            </td>
          </tr>`;
      }).join('');
    }

    function renderPagination(total, page, pageSize) {
      const info = document.getElementById('page-info');
      const btns = document.getElementById('page-btns');
      if (!info || !btns) return;

      const from = Math.min((page - 1) * pageSize + 1, total);
      const to   = Math.min(page * pageSize, total);
      info.textContent = `显示 ${from}-${to}，共 ${total} 条记录`;

      const totalPages = Math.max(1, Math.ceil(total / pageSize));
      let html = `<button class="page-btn" onclick="goPage(${page-1})" ${page<=1?'disabled':''}>‹</button>`;
      for (let p = 1; p <= totalPages; p++) {
        if (p === 1 || p === totalPages || Math.abs(p - page) <= 1) {
          html += `<button class="page-btn ${p===page?'active':''}" onclick="goPage(${p})">${p}</button>`;
        } else if (Math.abs(p - page) === 2) {
          html += `<span style="color:var(--text-dim);padding:0 4px">…</span>`;
        }
      }
      html += `<button class="page-btn" onclick="goPage(${page+1})" ${page>=totalPages?'disabled':''}>›</button>`;
      btns.innerHTML = html;
    }

    function goPage(p) {
      state.resultsPage = Math.max(1, p);
      loadResults();
    }

    function viewDetail(postId) {
      state.currentPostId = postId;
      // 直接以只读模式初始化分析视图，避免按钮闪现
      document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
      document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
      document.getElementById('view-analysis')?.classList.add('active');
      document.querySelectorAll('.nav-item')[2]?.classList.add('active');
      document.getElementById('breadcrumb-cur').textContent = 'AI 多维分析';
      initAnalysis(true); // readonly=true：隐藏"重新生成"按钮
    }

    // 搜索和筛选（绑定到 HTML 的 oninput / onchange）
    function onResultsSearch(val) {
      state.resultsFilter.query = val;
      state.resultsPage = 1;
      loadResults();
    }

    function onResultsLabelFilter(val) {
      // val: "" | "真谣言" | "假谣言" | "未证实" | "非谣言"
      state.resultsFilter.label = val === '全部标签' ? '' : val;
      state.resultsPage = 1;
      loadResults();
    }

    // PDF 导出
    async function exportPDF(resultId) {
      toast('生成 PDF 中...', 'info');
      try {
        const res = await fetch(`${API_BASE}/results/${resultId}/export-pdf`, { method: 'POST' });
        const ct = res.headers.get('Content-Type') || '';
        if (res.ok && ct.includes('application/pdf')) {
          const blob = await res.blob();
          const url  = URL.createObjectURL(blob);
          const a    = document.createElement('a');
          a.href     = url;
          a.download = `rumor_report_${resultId.slice(0,8)}.pdf`;
          a.click();
          URL.revokeObjectURL(url);
          toast('PDF 下载成功', 'ok');
        } else {
          let msg = '导出失败';
          try { const j = await res.json(); msg = j.message || msg; } catch {}
          toast(msg, 'error');
        }
      } catch (e) {
        toast('导出失败：' + e.message, 'error');
      }
    }

    // 人工复核
    function openReviewModal(resultId, currentLabel, rowEl) {
      state.reviewTargetId = resultId;
      state.reviewRowEl    = rowEl;
      const sel = document.getElementById('review-label');
      if (sel) sel.value = currentLabel;
      const modal = document.getElementById('review-modal');
      if (modal) modal.style.display = 'flex';
    }

    function closeReviewModal() {
      const modal = document.getElementById('review-modal');
      if (modal) modal.style.display = 'none';
      state.reviewTargetId = null;
      state.reviewRowEl    = null;
    }

    async function submitReview() {
      const label = document.getElementById('review-label')?.value;
      if (!label || !state.reviewTargetId) return;

      try {
        const data = await api(
          'POST',
          `/results/${state.reviewTargetId}/human-review`,
          { final_label: label }
        );
        // data = { result_id, final_label } — 取响应值更新 DOM
        const newLabel = data.final_label;
        if (state.reviewRowEl) {
          const badge = state.reviewRowEl.querySelector('.label-badge');
          if (badge) {
            badge.textContent  = newLabel;
            badge.className    = `label-badge ${LABEL_CLASS[newLabel] || 'unknown'}`;
          }
          state.reviewRowEl.dataset.label = newLabel;
        }
        toast('标签已更新', 'ok');
        closeReviewModal();
      } catch (e) {
        toast('复核失败：' + e.message, 'error');
        // 不关闭 modal，让用户重试
      }
    }
```

- [ ] **Step 3: 在 HTML 中给搜索框和筛选 select 绑定事件**

找到搜索框：
```html
<input class="search-input" type="text" placeholder="搜索 帖子ID / 内容关键词...">
```
改为：
```html
<input class="search-input" type="text" placeholder="搜索 帖子ID / 内容关键词..."
  oninput="onResultsSearch(this.value)">
```

找到标签筛选 select（第一个 filter-select）：
```html
<select class="filter-select">
  <option>全部标签</option>
  ...
</select>
```
改为：
```html
<select class="filter-select" onchange="onResultsLabelFilter(this.value)">
  <option>全部标签</option>
  ...
</select>
```

- [ ] **Step 4: 手动测试结果归档**

1. 先确保至少执行过一次分类（仪表盘视图）
2. 切换到结果归档视图
3. 验证：
   - 表格展示真实数据（post_id、标签、分数）
   - 搜索框输入 post_id 前缀后表格过滤
   - 标签筛选"真谣言"只显示对应记录
   - 分页按钮在数据 ≤20 条时正确隐藏/禁用
   - "PDF"按钮触发下载（或 toast 错误）
   - "复核"弹出 modal，修改标签后该行原地更新
   - "详情"跳转分析视图且"重新生成"按钮隐藏

- [ ] **Step 5: Commit**

```bash
git add tools/rumor/index.html
git commit -m "feat(rumor-ui): 结果归档接入真实 API，分页/搜索/PDF/复核全部完成"
```

---

## Chunk 7: 最终集成验证

### Task 8: 端到端流程验证与收尾

**Files:**
- Modify: `tasks/todo.md`（更新任务状态）
- Modify: `tasks/devlog.md`（补充日志）

- [ ] **Step 1: 端到端流程测试**

确保后端已启动（`python tools/rumor/backend/app.py`），按以下流程操作：

```
1. 打开 index.html
2. 数据接入：上传包含 3 条帖子的 JSON 文件
   → 确认队列更新 + "开始检测"出现
3. 点击"开始检测" → 传播图视图
   → 确认 D3 图渲染，stat 数值正确
4. 切换截点到 120 分钟 → 节点数增加
5. 导航到 AI 多维分析
   → 初次无结果，点击"↺ 重新生成"
   → 骨架屏 → LLM 结果渲染
6. 导航到检测仪表盘
   → 仪表盘动画到真实 risk_score
   → 标签文字正确
7. 导航到结果归档
   → 表格有数据
   → 测试搜索、筛选、分页
   → 测试 PDF 下载
   → 测试复核（改标签 → 原地更新）
   → 点"详情" → 分析视图，无"重新生成"按钮
8. 测试异常：在后端停止的情况下切换视图
   → toast 提示连接失败，不崩溃
```

- [ ] **Step 2: 验收标准逐条确认（对照 spec 第 8 节）**

| 验收项 | 通过？ |
|--------|-------|
| 上传成功后队列更新 + "开始检测"出现 | |
| 传播图渲染真实 nodes/links | |
| 切换截点重新渲染（60分钟节点多于30分钟） | |
| 骨架屏正常显示，LLM 结果正确渲染 | |
| 仪表盘读数来自真实 classify 接口 | |
| 结果归档展示真实数据，分页/筛选/搜索正常 | |
| PDF 下载或 toast 错误 | |
| 人工复核标签原地更新 | |
| 后端不可达时 toast 提示，不崩溃 | |
| 结果归档"详情"跳分析视图，"重新生成"隐藏 | |

- [ ] **Step 3: 更新 todo.md**

将 `tasks/todo.md` 中「阶段 2：前端对接」的谣言检测前端条目改为：
```
- [x] 谣言检测前端（Vue3 + Element Plus + D3.js → 已改为原生 HTML+D3，接入后端 API）
```

- [ ] **Step 4: 补充 devlog.md**

```markdown
### 2026-03-12 模块 A 谣言检测前端 API 对接

**完成内容：**
- 重写 `tools/rumor/index.html` script 块，接入全部 13 个后端接口
- 新增 toast 通知系统 + 人工复核 modal
- 5 个视图全部接入真实 API：上传/传播图/LLM分析/仪表盘/结果归档
- 骨架屏等待 LLM、竞态防护、PDF 下载、只读模式

**关键决策：**
- 保持单文件结构（无构建工具），便于演示
- renderRationales() 取 items[0].llm_rationales（GET /results 路径）
- submitReview() 取响应 final_label 更新 DOM（非表单值）
- LLM 超时 60s，AbortController 实现

**验收：** 端到端流程全部通过，后端不可达时无崩溃
```

- [ ] **Step 5: 最终 Commit**

```bash
git add tasks/todo.md tasks/devlog.md
git commit -m "docs: 更新谣言检测前端对接完成状态"
```

---

## 附录：后端启动与测试数据

**启动后端：**
```bash
cd tools/rumor/backend
pip install -r requirements.txt
python app.py
# 监听 http://localhost:5001
```

**测试用 JSON 文件（3条帖子）：**
```json
[
  {
    "post_id": "test001",
    "content": "震惊！某市自来水检测出重金属超标数百倍，官方紧急封锁消息！请立即停止饮用！",
    "publisher_info": { "verified": false, "followers": 1247, "registered_days": 3 }
  },
  {
    "post_id": "test002",
    "content": "北京某医院发现不明传染病，患者已达数百人，官方已封锁",
    "publisher_info": { "verified": false, "followers": 500, "registered_days": 10 }
  },
  {
    "post_id": "test003",
    "content": "今日天气晴好，适合户外运动",
    "publisher_info": { "verified": true, "followers": 10000, "registered_days": 1200 }
  }
]
```
