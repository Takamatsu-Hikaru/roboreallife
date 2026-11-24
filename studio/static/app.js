"use strict";
const $ = (sel, el = document) => el.querySelector(sel);
const view = $("#view");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const api = async (path, opts) => {
  const res = await fetch(path, opts);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || body.log || res.statusText);
  return body;
};
const pct = (x) => (x == null ? "—" : `${Math.round(x * 100)}%`);
const fmtT = (s) => (s == null ? "—" : `${Number(s).toFixed(2)} s`);
const when = (iso) => (iso ? new Date(iso).toLocaleString("zh-CN", { hour12: false }) : "—");
const enc = encodeURIComponent;

const REASONS = { success: "成功", budget: "超出预算", sim_time: "超时", declared_done: "宣布完成但未达成", fault: "故障", max_sim_s: "超时", max_decisions: "决策次数用完" };
const reasonText = (r) => REASONS[r] || r || "—";
const TASKS = { pharmacy_pick_v0: "药店取药", store_restock_v0: "便利店补货 v0", parcel_induct_v0: "快递站供件", bolt_sort_v0: "螺栓分拣", smoke_pick_v0: "冒烟测试",
  store_restock_v1: "便利店补货 L1", store_lookalike_v1: "便利店相似款 L2", store_empty_lane_v1: "便利店找空道 L2",
  store_fill_lane_v1: "便利店补满一道 L3", store_misplaced_v1: "便利店放错要改 L4" };
const taskName = (id) => TASKS[id] || id;
const chip = (ok, yes = "成功", no = "失败") => (ok == null ? `<span class="chip muted">—</span>` : ok ? `<span class="chip pass">${yes}</span>` : `<span class="chip fail">${no}</span>`);
const rateChip = (rate, n) => {
  if (rate == null) return `<span class="chip muted">无数据</span>`;
  const cls = rate >= 0.9 ? "pass" : rate >= 0.5 ? "warn" : "fail";
  return `<span class="chip ${cls}">${pct(rate)}</span> <span class="tag">n=${n}</span>`;
};

// ---------- routing ----------
let stopReplay = null;
async function route() {
  if (stopReplay) { stopReplay(); stopReplay = null; }
  const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent).filter(Boolean);
  const name = parts[0] || "overview";
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("on",
    a.dataset.route === (["run", "ep"].includes(name) ? "overview" : name)));
  view.innerHTML = `<div class="empty">加载中…</div>`;
  try {
    if (name === "overview") await overview();
    else if (name === "run") await runPage(parts[1]);
    else if (name === "ep") await episodePage(parts[1], parts[2]);
    else if (name === "compare") await comparePage(parts[1]);
    else if (name === "assets") await assetsPage(parts[1]);
    else view.innerHTML = `<div class="empty">没有这个页面。</div>`;
  } catch (err) {
    view.innerHTML = `<div class="empty">出错了：${esc(err.message)}</div>`;
  }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);

$("#sync").addEventListener("click", async () => {
  const btn = $("#sync"), state = $("#sync-state");
  btn.disabled = true; state.textContent = "正在从摩尔拉取…";
  try { await api("/api/sync", { method: "POST" }); state.textContent = `已同步 ${new Date().toLocaleTimeString("zh-CN", { hour12: false })}`; route(); }
  catch (err) { state.textContent = "同步失败：" + err.message.slice(0, 120); }
  finally { btn.disabled = false; }
});

// ---------- overview ----------
async function overview() {
  const all = await api("/api/runs");
  // Runs with a manifest first; older runs without one are listed below, folded.
  const runs = [...all.filter((r) => r.has_manifest), ...all.filter((r) => !r.has_manifest)];
  const counted = runs.filter((r) => r.has_manifest);
  const tasks = [...new Set(counted.map((r) => r.task))].sort();
  const subjects = [...new Set(counted.map((r) => r.subject))].sort();
  const latest = {};
  for (const r of runs) { const k = r.task + "|" + r.subject; if (!latest[k] && r.has_manifest) latest[k] = r; }
  const episodes = runs.filter((r) => r.has_manifest).reduce((s, r) => s + r.groups.reduce((a, g) => a + g.n, 0), 0);
  const cell = (t, s) => {
    const r = latest[t + "|" + s];
    if (!r) return `<td class="cell"><span class="tag">—</span></td>`;
    const g = r.groups[0] || {};
    return `<td class="cell"><a href="#/run/${enc(r.run_id)}">${rateChip(g.success_rate, g.n)}<div class="bar"><i style="width:${(g.success_rate || 0) * 100}%"></i></div></a></td>`;
  };
  view.innerHTML = `
    <h1>总览</h1>
    <p class="sub">每道题 × 每个考生的最新一次运行。点格子进入那次运行，再点某一局看回放。</p>
    <div class="kpis">
      <div class="card kpi"><small>题目</small><b>${tasks.length}</b></div>
      <div class="card kpi"><small>考生</small><b>${subjects.length}</b></div>
      <div class="card kpi"><small>有清单的运行</small><b>${runs.filter((r) => r.has_manifest).length}</b></div>
      <div class="card kpi"><small>其中的局数</small><b>${episodes}</b></div>
    </div>
    <div class="card"><table class="matrix">
      <thead><tr><th>题目</th>${subjects.map((s) => `<th style="text-align:center">${esc(s)}</th>`).join("")}</tr></thead>
      <tbody>${tasks.map((t) => `<tr><td><b>${esc(taskName(t))}</b><div class="tag mono">${esc(t)}</div></td>${subjects.map((s) => cell(t, s)).join("")}</tr>`).join("")}</tbody>
    </table></div>
    <h2>全部运行 <span class="tag">${counted.length} 次有清单${all.length > counted.length ? ` · 另有 ${all.length - counted.length} 次早期运行` : ""}</span>
      ${all.length > counted.length ? `<button class="ghost" id="older" style="margin-left:8px;padding:2px 10px">显示早期运行</button>` : ""}</h2>
    <div class="card"><table>
      <thead><tr><th>运行</th><th>题目</th><th>级别</th><th>考生</th><th>成功率</th><th>裁判</th><th>代码</th><th>时间</th></tr></thead>
      <tbody>${runs.map((r) => {
        const g = r.groups[0] || {};
        const note = !r.has_manifest ? `<span class="chip muted">无清单</span>` : r.backfilled ? `<span class="chip muted">补记</span>` : "";
        return `<tr class="click${r.has_manifest ? "" : " older"}" ${r.has_manifest ? "" : 'hidden'} onclick="location.hash='#/run/${enc(r.run_id)}'">
          <td class="mono">${esc(r.run_id)} ${note}</td><td>${esc(taskName(r.task))}</td><td>${esc(r.level || "—")}</td>
          <td>${esc(r.subject)}</td><td>${rateChip(g.success_rate, g.n)}</td><td class="mono">${esc(r.judge)}</td>
          <td class="mono">${esc((r.code || "—").replace("unknown (run predates manifests)", "未知"))}</td><td class="tag">${when(r.created_utc)}</td></tr>`;
      }).join("")}</tbody>
    </table></div>`;
  const older = $("#older");
  if (older) older.onclick = () => {
    const show = older.textContent.startsWith("显示");
    view.querySelectorAll("tr.older").forEach((tr) => (tr.hidden = !show));
    older.textContent = show ? "收起早期运行" : "显示早期运行";
  };
}

// ---------- run ----------
async function runPage(runId) {
  const run = await api(`/api/run/${enc(runId)}`);
  const m = run.manifest || {};
  const n = run.episodes.length, ok = run.episodes.filter((e) => e.success).length;
  const times = run.episodes.filter((e) => e.success).map((e) => e.success_time).sort((a, b) => a - b);
  const median = times.length ? times[Math.floor(times.length / 2)] : null;
  view.innerHTML = `
    <div class="crumbs"><a href="#/">总览</a> / 运行</div>
    <h1 class="mono">${esc(runId)}</h1>
    <p class="sub">${esc(taskName(m.task?.id))} · ${esc(m.subject || "")} · ${esc(m.task?.level || "")} ${m.backfilled ? "· 运行早于清单约定，清单为补记" : ""}</p>
    <div class="kpis">
      <div class="card kpi"><small>成功</small><b>${ok} / ${n}</b></div>
      <div class="card kpi"><small>成功率</small><b>${n ? pct(ok / n) : "—"}</b></div>
      <div class="card kpi"><small>成功用时中位数</small><b>${fmtT(median)}</b></div>
      <div class="card kpi"><small>裁判 / 代码</small><b class="mono" style="font-size:14px">${esc(m.versions?.judge || "—")} · ${esc((m.versions?.code || "—").replace("unknown (run predates manifests)", "未知"))}</b></div>
    </div>
    <div class="card"><table>
      <thead><tr><th>初态</th><th>重复</th><th>结果</th><th>原因</th><th>成功用时</th><th>决策数</th><th>结束时未满足</th><th>回放</th></tr></thead>
      <tbody>${run.episodes.map((e) => `<tr class="click" onclick="location.hash='#/ep/${enc(runId)}/${enc(e.episode_id)}'">
        <td class="mono">${esc(e.init_state)}</td><td class="mono">${esc(e.repeat)}</td><td>${chip(e.success)}</td>
        <td>${esc(reasonText(e.reason))}</td><td>${fmtT(e.success_time)}</td><td>${e.decisions ?? "—"}</td>
        <td class="tag">${e.false_at_end.map(esc).join("、") || "—"}</td>
        <td>${e.has_replay ? `<span class="chip pass">已拉取</span>` : `<span class="chip muted">点开拉取</span>`}</td></tr>`).join("")}</tbody>
    </table></div>`;
}

// ---------- episode ----------
async function episodePage(runId, epId) {
  let ep = await api(`/api/episode/${enc(runId)}/${enc(epId)}`);
  const head = `<div class="crumbs"><a href="#/">总览</a> / <a href="#/run/${enc(runId)}">${esc(runId)}</a> / 一局</div>
    <h1 class="mono" style="font-size:17px">${esc(epId)}</h1>`;
  if (!ep.replay) {
    view.innerHTML = `${head}<p class="sub">这一局的图像还在摩尔上。拉取约 3–8 MB（每步两张图 + 精简回放）。</p>
      <button class="primary" id="fetch">从摩尔拉取这一局</button> <span class="tag" id="fetch-state"></span>
      ${ep.timeline ? `<div class="card timeline" id="tl"></div>` : ""}`;
    if (ep.timeline) drawTimeline($("#tl"), ep, null, () => {});
    $("#fetch").onclick = async () => {
      $("#fetch").disabled = true; $("#fetch-state").textContent = "拉取中…（摩尔上先导出，再传回本机）";
      try { await api(`/api/sync/${enc(runId)}/${enc(epId)}`, { method: "POST" }); route(); }
      catch (err) { $("#fetch-state").textContent = "失败：" + err.message.slice(0, 200); $("#fetch").disabled = false; }
    };
    return;
  }
  const v = ep.verdict || {}, r = ep.replay, ds = r.decisions;
  const base = `/files/runs/${enc(runId)}/traces/${enc(epId)}/`;
  view.innerHTML = `${head}
    <p class="sub">${esc(taskName(r.task_id))} · 初态 ${esc(r.init_state)} · 目标 <b>${esc(r.target)}</b> · ${esc(r.subject?.name)}（${esc(r.control_mode)}）</p>
    <div class="replay">
      <div>
        <div class="card stage">
          <div class="frames"><figure><img id="img0"><figcaption id="cap0"></figcaption></figure>
            <figure><img id="img1"><figcaption id="cap1"></figcaption></figure></div>
          <div class="controls">
            <button id="prev" title="上一步（←）">← 上一步</button><button id="play" class="primary" title="播放 / 暂停（空格）">▶ 播放</button><button id="next" title="下一步（→）">下一步 →</button>
            <input type="range" id="slider" min="0" max="${ds.length - 1}" value="0"><span class="mono" id="pos"></span>
          </div>
        </div>
        <div class="card timeline" id="tl"></div>
      </div>
      <div class="side">
        <div class="card"><h3>判定</h3><div class="kv">
          <span>结果</span><span>${chip(v.success)}</span>
          <span>原因</span><span>${esc(reasonText(v.reason))}</span>
          <span>成功时刻</span><span>${fmtT(v.success_time)}</span>
          <span>决策数</span><span>${ds.length}</span>
          <span>仿真时长</span><span>${fmtT(r.samples.at(-1)?.t)}</span>
          <span>阶段</span><span>${v.stage_reached ?? "—"}</span>
          <span>裁判</span><span class="mono">${esc(v.judge_version)}</span></div></div>
        <div class="card"><h3 id="act-title">动作</h3><pre class="json" id="act"></pre></div>
        <div class="card"><h3>反馈 · 夹爪</h3><pre class="json" id="fb"></pre></div>
      </div>
    </div>`;
  let i = 0, timer = null;
  const tl = drawTimeline($("#tl"), ep, ds, (k) => show(k));
  function show(k) {
    i = Math.max(0, Math.min(ds.length - 1, k));
    const d = ds[i], cams = Object.entries(d.images || {});
    [0, 1].forEach((j) => {
      const img = $("#img" + j), cap = $("#cap" + j);
      if (cams[j]) { img.src = base + cams[j][1]; img.style.display = ""; cap.textContent = cams[j][0] === "head" ? "头部相机（考生看到的）" : cams[j][0].replace("right_wrist", "右腕相机"); }
      else { img.style.display = "none"; cap.textContent = ""; }
    });
    $("#slider").value = i;
    $("#pos").textContent = `第 ${i + 1}/${ds.length} 步 · ${d.sim_time.toFixed(2)} s`;
    $("#act-title").textContent = d.done ? "动作（宣布完成）" : "动作";
    $("#act").textContent = compact(d.action);
    $("#fb").textContent = compact({ feedback: d.feedback, grippers: d.grippers });
    tl.cursor(d.sim_time);
  }
  const toggle = () => {
    if (timer) { clearInterval(timer); timer = null; $("#play").textContent = "▶ 播放"; return; }
    $("#play").textContent = "❚❚ 暂停";
    timer = setInterval(() => { if (i >= ds.length - 1) toggle(); else show(i + 1); }, 450);
  };
  $("#prev").onclick = () => show(i - 1);
  $("#next").onclick = () => show(i + 1);
  $("#play").onclick = toggle;
  $("#slider").oninput = (e) => show(+e.target.value);
  const keys = (e) => {
    if (e.key === "ArrowLeft") show(i - 1);
    else if (e.key === "ArrowRight") show(i + 1);
    else if (e.key === " ") { e.preventDefault(); toggle(); }
  };
  document.addEventListener("keydown", keys);
  stopReplay = () => { document.removeEventListener("keydown", keys); if (timer) clearInterval(timer); };
  show(0);
}

// JSON with numbers rounded to 4 decimals and short arrays kept on one line.
function compact(value) {
  const round = (x) => (typeof x === "number" ? +x.toFixed(4) : x);
  const text = JSON.stringify(value, (k, x) => (Array.isArray(x) ? x.map(round) : round(x)), 2);
  return text.replace(/\[\s+([^\[\]{}]*?)\s+\]/g, (m, inner) => "[" + inner.replace(/\s*\n\s*/g, " ") + "]");
}

const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, parent) {
  const node = document.createElementNS(NS, tag);
  for (const [k, x] of Object.entries(attrs)) node.setAttribute(k, x);
  if (parent) parent.appendChild(node);
  return node;
}

function drawTimeline(box, ep, decisions, onPick) {
  const t = ep.timeline, v = ep.verdict || {}, samples = ep.replay?.samples || [];
  if (!t || t.error) { box.innerHTML = `<span class="tag">没有时间线${t?.error ? "：" + esc(t.error) : ""}</span>`; return { cursor() {} }; }
  const names = Object.keys(t.conditions);
  const required = new Set(t.required || []);
  names.sort((a, b) => (required.has(b) - required.has(a)));
  const W = 1000, left = 128, right = 16, row = 26, top = samples.length ? 78 : 12;
  const H = top + names.length * row + 26;
  const end = Math.max(t.end_s || 0, samples.at(-1)?.t || 0, 0.01);
  const x = (s) => left + (s / end) * (W - left - right);
  box.innerHTML = `<h3 style="margin:0 0 6px;font-size:13px;color:var(--muted)">条件时间线 · 目标物高度</h3>`;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}` }, box);
  if (samples.length) {
    const zs = samples.map((s) => s.target?.[2]).filter((z) => z != null);
    const lo = Math.min(...zs), hi = Math.max(...zs) + 1e-6;
    const y = (z) => top - 14 - ((z - lo) / (hi - lo)) * 44;
    let start = null;
    samples.forEach((s, k) => {
      const held = (s.held || []).includes(ep.replay.target);
      if (held && start == null) start = s.t;
      if ((!held || k === samples.length - 1) && start != null) { el("rect", { x: x(start), y: top - 62, width: Math.max(1, x(s.t) - x(start)), height: 52, class: "held" }, svg); start = null; }
    });
    el("path", { d: samples.filter((s) => s.target).map((s, k) => `${k ? "L" : "M"}${x(s.t).toFixed(1)},${y(s.target[2]).toFixed(1)}`).join(""), class: "height" }, svg);
    el("text", { x: 0, y: top - 34 }, svg).textContent = "目标高度";
    el("text", { x: left - 6, y: top - 54, "text-anchor": "end" }, svg).textContent = `${(hi * 100).toFixed(0)} cm`;
    el("text", { x: left - 6, y: top - 12, "text-anchor": "end" }, svg).textContent = `${(lo * 100).toFixed(0)} cm`;
  }
  names.forEach((name, k) => {
    const y0 = top + k * row;
    el("text", { x: 0, y: y0 + 18, class: required.has(name) ? "req" : "" }, svg).textContent = name;
    el("rect", { x: left, y: y0 + 4, width: W - left - right, height: row - 8, rx: 3, class: "lane" }, svg);
    for (const span of t.conditions[name]) {
      el("rect", { x: x(span.start_s), y: y0 + 4, width: Math.max(1.5, x(span.end_s) - x(span.start_s)), height: row - 8, rx: 2,
        class: "on" + (required.has(name) ? "" : " opt") }, svg);
    }
  });
  const bottom = top + names.length * row;
  for (const d of decisions || []) el("line", { x1: x(d.sim_time), x2: x(d.sim_time), y1: bottom + 2, y2: bottom + 8, class: "tick" }, svg);
  for (let s = 0; s <= end; s += end > 20 ? 5 : end > 8 ? 2 : 1) {
    el("text", { x: x(s), y: bottom + 22, "text-anchor": "middle" }, svg).textContent = `${s}s`;
  }
  if (v.success_time != null) el("line", { x1: x(v.success_time), x2: x(v.success_time), y1: top - 64, y2: bottom, class: "ok" }, svg);
  const cursor = el("line", { x1: left, x2: left, y1: top - 64, y2: bottom + 8, class: "cursor" }, svg);
  svg.addEventListener("click", (e) => {
    if (!decisions?.length) return;
    const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
    const s = ((pt.matrixTransform(svg.getScreenCTM().inverse()).x - left) / (W - left - right)) * end;
    let best = 0;
    decisions.forEach((d, k) => { if (Math.abs(d.sim_time - s) < Math.abs(decisions[best].sim_time - s)) best = k; });
    onPick(best);
  });
  box.insertAdjacentHTML("beforeend", `<div class="legend"><span><i style="background:var(--pass)"></i>必需条件成立</span>
    <span><i style="background:color-mix(in srgb,var(--pass) 45%,var(--panel))"></i>诊断条件成立</span>
    <span><i style="background:var(--accent-soft)"></i>目标被夹住</span><span><i style="background:var(--accent)"></i>当前步 / 目标高度</span>
    <span>蓝色虚线：确认成功</span><span>下方刻度：每次决策</span></div>`);
  return { cursor(s) { cursor.setAttribute("x1", x(s)); cursor.setAttribute("x2", x(s)); } };
}

// ---------- compare ----------
async function comparePage(sceneId) {
  const scenes = await api("/api/compare");
  const scene = scenes.find((s) => s.id === sceneId) || scenes[0];
  if (!scene) { view.innerHTML = `<h1>真实对比</h1><div class="empty">还没有配置场景（studio/compare.yaml）。</div>`; return; }
  const VIEWS = { overview: "斜上方总览", rear_right: "右后方", left_side: "左侧", front: "正前方", top: "顶视",
    robot_head: "机器人头部相机（考生看到的）", robot_right_wrist: "机器人右腕相机" };
  const note = (src) => {
    const file = src.split("/").pop();
    return scene.notes[file] || VIEWS[file.replace(/\.\w+$/, "")] || file;
  };
  view.innerHTML = `
    <h1>真实对比</h1>
    <p class="sub">左边是真实门店 / 现场照片，右边是我们的仿真画面。点下方缩略图换图，逐项对照尺寸、材质、灯光和布局。</p>
    <div class="tabs">${scenes.map((s) => `<button class="${s.id === scene.id ? "on" : ""}" onclick="location.hash='#/compare/${s.id}'">${esc(s.title)} <span class="tag">${s.real.length} / ${s.sim.length}</span></button>`).join("")}</div>
    <div class="versus">
      ${["real", "sim"].map((side) => `<div class="card pad">
        <div class="col-title"><b>${side === "real" ? "真实参考" : "仿真画面"}</b><span class="tag">${scene[side].length} 张</span></div>
        ${scene[side].length ? `<figure><img class="big" id="big-${side}"><figcaption id="cap-${side}"></figcaption></figure>
        <div class="strip">${scene[side].map((src, k) => `<img loading="lazy" src="${src}" data-side="${side}" data-k="${k}" title="${esc(note(src))}">`).join("")}</div>`
        : `<div class="empty">${side === "real" ? "还没有参考照片（out/refs/" + esc(scene.id) + "/）" : "还没有渲染图"}</div>`}
      </div>`).join("")}
    </div>`;
  const pick = (side, k) => {
    const list = scene[side]; if (!list.length) return;
    $("#big-" + side).src = list[k]; $("#cap-" + side).textContent = note(list[k]);
    view.querySelectorAll(`.strip img[data-side=${side}]`).forEach((img) => img.classList.toggle("on", +img.dataset.k === k));
  };
  view.querySelectorAll(".strip img").forEach((img) => (img.onclick = () => pick(img.dataset.side, +img.dataset.k)));
  pick("real", 0);
  pick("sim", Math.max(0, scene.sim.findIndex((src) => /\/overview\.\w+$/.test(src))));
}

// ---------- assets ----------
async function assetsPage(libId) {
  const libs = await api("/api/assets");
  const names = Object.keys(libs).filter((k) => k !== "robots");
  const lib = libId && libs[libId] ? libId : "all";
  const items = lib === "all" ? names.flatMap((n) => libs[n]) : libs[lib];
  const label = { store: "便利店", parcel: "快递站", bolts: "螺栓", pharmacy: "药店" };
  const physicsChip = (p) => {
    if (!p) return `<span class="chip muted">物理未测</span>`;
    return p.passed ? `<span class="chip pass" title="斜面 ${p.tilt.event} @${p.tilt.at_deg}°（理论 ${p.tilt.expected_event} @${p.tilt.expected_deg}°）">物理 ✓</span>`
      : `<span class="chip fail" title="斜面 ${p.tilt.event} @${p.tilt.at_deg}°（理论 ${p.tilt.expected_event} @${p.tilt.expected_deg}°）">物理 ✗</span>`;
  };
  view.innerHTML = `
    <h1>素材</h1>
    <p class="sub">每件素材的外观、尺寸、质量、摩擦、授权，以及自动检查（落稳）和物理逼真度测试（斜面、侧推）的结果。悬停在物理标签上看数值。</p>
    <div class="tabs"><button class="${lib === "all" ? "on" : ""}" onclick="location.hash='#/assets'">全部 <span class="tag">${names.reduce((s, n) => s + libs[n].length, 0)}</span></button>
      ${names.map((n) => `<button class="${lib === n ? "on" : ""}" onclick="location.hash='#/assets/${n}'">${esc(label[n] || n)} <span class="tag">${libs[n].length}</span></button>`).join("")}</div>
    <div class="assets">${items.map((a) => {
      const m = a.meta, dims = (m.dimensions_m || []).map((d) => (d * 1000).toFixed(0)).join(" × ");
      const desc = [m.brand, m.product, m.pack].filter(Boolean).join(" · ") || m.source || "";
      return `<div class="card asset">
        ${a.thumbnail ? `<img src="${a.thumbnail}">` : `<div class="noimg">缺缩略图</div>`}
        <div class="body"><div class="title"><b class="mono">${esc(a.id)}</b><span class="tag">v${esc(m.version)}</span></div>
          <div class="desc">${esc(desc)}</div>
          <div class="kv"><span>尺寸</span><span>${dims} mm</span><span>质量</span><span>${m.mass_kg ?? "—"} kg</span>
            <span>摩擦</span><span>${esc((m.friction || [])[0] ?? "—")}</span><span>授权</span><span>${esc(m.license || "—")}</span></div>
          <div class="checks">${a.check ? chip(a.check.passed, "落稳 ✓", "落稳 ✗") : `<span class="chip muted">未检查</span>`} ${physicsChip(a.physics)}
            <span class="chip muted">${esc(label[a.library] || a.library)}</span></div>
        </div></div>`;
    }).join("")}</div>`;
}

route();
