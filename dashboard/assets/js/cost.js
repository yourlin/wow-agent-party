/* 成本 tab: Kiro credits per agent and where they go (tool categories), over 1 h / 6 h / today / yesterday / all.
   Data: D.x.cost from dashboard/x_cost.py (metrics.db credit_events + credit_agent + credit_detail). */
WD.add({
  "成本": "Cost", "Kiro credits 消耗：每个 agent、每个环节": "Kiro credits: per agent and per stage",
  "最近 1 小时": "Last hour", "最近 6 小时": "Last 6 hours", "今天": "Today", "昨天": "Yesterday", "全部": "All",
  "合计": "Total", "每小时": "Per hour", "最多的": "Top spender", "agent": "Agent", "类型": "Type",
  "credits": "Credits", "占比": "Share", "运行次数": "Runs", "轮次": "Turns", "平均 / 次": "Avg / run",
  "最大一轮": "Largest turn", "模型": "Model", "运行频次": "Run frequency", "定时轮次": "Scheduled rounds", "每 {n} 分钟（每小时 {at} 分）": "Every {n} min (at :{at})",
  "这段时间 {n} 轮，平均每轮 {k} 个 agent": "{n} rounds here, {k} agents per round on average", "每 {m} 分钟一次": "every {m} min", "{r} 次/时": "{r}/h",
  "只跑了 1 次": "ran once", "未记录": "Not recorded", "耗时": "Time", "环节分摊": "Stages", "估": "est.",
  "主 agent（定时轮次 + 实现方案）": "Main agent (scheduled rounds + fixes)", "监督 agent": "Supervisor",
  "北郡小队指挥": "Party A commander", "寒脊小队指挥": "Party B commander", "其他子代理": "Other sub-agents",
  "主会话（和你对话）": "Main chat (with you)",
  "角色": "Character", "小队指挥": "Commander", "监督": "Supervisor", "主 agent": "Main agent", "主会话": "Chat",
  "角色合计": "Characters total", "小队指挥合计": "Commanders total",
  "命令": "Shell", "读文件": "Read files", "搜索": "Search", "改文件": "Edit files", "派子代理": "Spawn sub-agents",
  "联网": "Web", "其他工具": "Other tools", "思考 / 回复": "Thinking / reply", "未记录": "Not recorded",
  "趋势": "Trend", "暂无数据": "No data yet", "{a} – {b}（北京时间）": "{a} – {b} (Beijing time)",
  "{n} 分钟": "{n} min", "{h} 小时 {m} 分": "{h} h {m} min",
  "说明": "Note",
  "说明：credits 来自 Kiro 会话的 usage_summary（每一轮一条），按会话归到 agent：子代理看它读的提示词文件（run_<角色>.md、run_party_X.md、supervisor.md），定时轮次是主 agent（调度 + 实现方案），用户对话是主会话。Kiro 只按轮给 credits，不拆到每次工具调用，「环节分摊」按这一轮里各类工具调用的次数比例分摊，是估算；没调用工具的轮次算「思考 / 回复」。「运行次数」是会话数，一次 agent 运行通常是一个会话。":
    "Note: credits come from each Kiro session's usage_summary (one per turn) and are assigned to an agent by session: a sub-agent by the prompt file it reads (run_<character>.md, run_party_X.md, supervisor.md), the scheduled round is the main agent (orchestration + fixes), the conversation with you is the main chat. Kiro reports credits per turn, not per tool call, so “Stages” splits each turn by how many calls of each tool kind it made (an estimate); turns without tool calls count as “Thinking / reply”. “Runs” is the number of sessions; one agent run is usually one session.",
  "数据从 {t} 起": "Data since {t}",
});
(function () {
  const H = () => WD.h;
  let lastD = null, win = (() => { try { return localStorage.getItem("wd-cost-win") || "today"; } catch (e) { return "today"; } })();
  const WIN = {"1h": "最近 1 小时", "6h": "最近 6 小时", today: "今天", yesterday: "昨天", all: "全部"};
  const NAME = {main: "主 agent（定时轮次 + 实现方案）", supervisor: "监督 agent", party_A: "北郡小队指挥", party_B: "寒脊小队指挥",
                other_sub: "其他子代理", chat: "主会话（和你对话）"};
  const KIND = {main: "主 agent", supervisor: "监督", party_A: "小队指挥", party_B: "小队指挥", other_sub: "其他子代理", chat: "主会话"};
  const CC = {Linyeshone: "#F58CBA", Linyeshtwo: "#C79C6E", Linyeshthree: "#FFF569", Linyeshfour: "#FFFFFF", Linyeshfive: "#69CCF0",
              main: "#ffd100", supervisor: "#c9b6ff", party_A: "#5bc0de", party_B: "#f0ad4e", other_sub: "#8a8a8a", chat: "#3ce13f"};
  const PH = {"命令": "#d9534f", "读文件": "#5bc0de", "搜索": "#2f8fb0", "改文件": "#3ce13f", "派子代理": "#c9b6ff",
              "联网": "#f0ad4e", "其他工具": "#8a8a8a", "思考 / 回复": "#ffd100", "未记录": "#444"};
  const css = `
#t-cost{grid-template-columns:minmax(0,1fr);grid-template-rows:auto;align-content:start}
#t-cost .pan{gap:calc(var(--u)*.5)}
#t-cost .ph{flex-wrap:wrap;row-gap:calc(var(--u)*.3)}
#t-cost .rng{display:flex;gap:calc(var(--u)*.35);margin-left:auto}
#t-cost .rng button{background:linear-gradient(#2a1d0c,#120b04);border:1px solid var(--gold-dd);border-radius:3px;color:#d9cfb4;
  font:inherit;font-size:max(12px,calc(var(--u)*.95));padding:calc(var(--u)*.2) calc(var(--u)*.7);cursor:pointer}
#t-cost .rng button.sel{color:var(--gold);border-color:var(--gold)}
#t-cost .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(calc(var(--u)*12),1fr));gap:calc(var(--u)*.5)}
/* 用户 2026-11-21：数字卡片放左边一列，趋势图放右边 */
#t-cost .top{display:grid;grid-template-columns:minmax(calc(var(--u)*18),calc(var(--u)*24)) minmax(0,1fr);gap:calc(var(--u)*.8);align-items:stretch}
#t-cost .top .kpis{grid-template-columns:minmax(0,1fr);align-content:start;gap:calc(var(--u)*.35)}
#t-cost .top .kp b{font-size:max(12px,calc(var(--u)*1.35))}
#t-cost .top .rt{display:flex;flex-direction:column;gap:calc(var(--u)*.4);min-width:0}
#t-cost .top .chart{flex:1;height:auto;min-height:calc(var(--u)*9)}
@media (max-width: 900px){ #t-cost .top{grid-template-columns:minmax(0,1fr)} }
#t-cost .kp{border:1px solid #3a2d14;background:rgba(0,0,0,.25);padding:calc(var(--u)*.4) calc(var(--u)*.7)}
#t-cost .kp small{display:block;color:var(--gold-d);font-size:max(12px,calc(var(--u)*.85))}
#t-cost .kp b{font-weight:normal;font-size:max(12px,calc(var(--u)*1.6));color:var(--gold)}
#t-cost .cscroll{overflow:auto;scrollbar-width:thin;scrollbar-color:#6b4f1d #0c0a08}
/* 用户 2026-11-23：PC 端不要横向滚动条。模型、运行频次两列允许折行，占比条和环节分摊条缩窄 */
#t-cost td:nth-child(3),#t-cost td:nth-child(4){white-space:normal;min-width:calc(var(--u)*7)}
#t-cost table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:max(12px,calc(var(--u)*1))}
#t-cost th,#t-cost td{padding:calc(var(--u)*.35) calc(var(--u)*.6);text-align:right;border-bottom:1px solid #2e2414}
#t-cost th{color:var(--gold-d);font-weight:normal;font-size:max(12px,calc(var(--u)*.92));position:sticky;top:0;background:#16110b}
#t-cost th:first-child,#t-cost td.nm{text-align:left}
#t-cost td.nm{border-left:3px solid var(--c,#888);padding-left:calc(var(--u)*.6)}
#t-cost tr.grp td{background:rgba(255,209,0,.05);color:var(--gold)}
#t-cost tr.tot td{font-weight:bold;background:rgba(255,209,0,.09)}
#t-cost .share{display:inline-block;width:calc(var(--u)*4);height:calc(var(--u)*.7);background:#000;box-shadow:0 0 0 1px #3a2d14;vertical-align:middle;margin-right:.4em}
#t-cost .share i{display:block;height:100%;background:var(--gold)}
#t-cost .split{display:flex;height:calc(var(--u)*.85);border-radius:3px;overflow:hidden;background:#000;min-width:calc(var(--u)*8);box-shadow:0 0 0 1px #3a2d14;cursor:help}
#t-cost .split i{display:block;height:100%}
#t-cost .legend{display:flex;flex-wrap:wrap;gap:calc(var(--u)*.3) calc(var(--u)*.9);color:#a4967a;font-size:max(12px,calc(var(--u)*.88))}
#t-cost .legend b{display:inline-block;width:.8em;height:.8em;border-radius:2px;margin-right:.3em;vertical-align:-.05em}
#t-cost .chart{display:flex;align-items:flex-end;gap:2px;height:calc(var(--u)*9);border-bottom:1px solid #3a2d14;padding-top:calc(var(--u)*.4)}
#t-cost .chart .col{flex:1;display:flex;flex-direction:column-reverse;min-width:2px;cursor:help}
#t-cost .chart .col i{display:block}
#t-cost .axis{display:flex;justify-content:space-between;color:#a4967a;font-size:max(12px,calc(var(--u)*.8))}
#t-cost .note{color:#a4967a;font-size:max(12px,calc(var(--u)*.88));line-height:1.45}
#t-cost [data-ct]{cursor:help}
#t-cost .mdl{display:inline-block;border:1px solid #5d4f86;color:#c9b6ff;border-radius:3px;padding:0 .35em;font-size:max(12px,.85em);white-space:nowrap}
#t-cost .est{display:inline-block;font-size:max(12px,.7em);color:#c9b6ff;border:1px solid #5d4f86;border-radius:3px;padding:0 .25em;margin-left:.3em;vertical-align:.15em;font-weight:normal}
@media (max-width: 900px){ #t-cost .rng{margin-left:0;flex:0 0 100%} #t-cost .rng button{flex:1} }`;
  if (!document.getElementById("wd-css-cost")) {
    const s = document.createElement("style"); s.id = "wd-css-cost"; s.textContent = css; document.head.appendChild(s);
  }
  let TIPS = [];
  const ct = (title, lines) => { TIPS.push({title, lines}); return `data-ct="${TIPS.length - 1}"`; };
  if (!window.__costTip) {
    window.__costTip = true;
    window.addEventListener("mouseover", e => {
      const el = e.target && e.target.closest && e.target.closest("#t-cost [data-ct]");
      const tip = document.getElementById("tip");
      if (!el || !tip) return;
      const x = TIPS[+el.dataset.ct]; if (!x) return;
      const esc = H().esc;
      tip.innerHTML = `<div class="tn" style="color:#ffd100">${esc(x.title)}</div>` +
        x.lines.map(l => `<div class="tl"><span>${l}</span></div>`).join("");
      tip.style.display = "block";
      const w = tip.offsetWidth, h = tip.offsetHeight;
      let px = e.clientX + 16, py = e.clientY + 14;
      if (px + w > innerWidth - 4) px = e.clientX - w - 12; if (px < 4) px = 4;
      if (py + h > innerHeight - 4) py = Math.max(4, innerHeight - h - 4);
      tip.style.left = px + "px"; tip.style.top = py + "px";
    });
  }
  const n = (v, d = 1) => v == null ? "—" : (+v).toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d});
  const dur = ms => { const s = Math.round((ms || 0) / 60000); return s >= 60 ? t("{h} 小时 {m} 分", {h: Math.floor(s / 60), m: s % 60}) : t("{n} 分钟", {n: s}); };
  const label = id => t(NAME[id] || id);
  const kind = (id, a) => id === "_" ? "" : t(KIND[id] || (a && a.kind) || "角色");

  function split(ph, title) {
    const tot = Object.values(ph || {}).reduce((s, v) => s + v, 0) || 1;
    const segs = Object.entries(ph || {}).map(([k, v]) => `<i style="width:${v / tot * 100}%;background:${PH[k] || "#888"}"></i>`).join("");
    const lines = Object.entries(ph || {}).map(([k, v]) => `<b style="color:${PH[k] || "#888"}">■</b> ${H().esc(t(k))}：${n(v)}（${Math.round(v / tot * 100)}%）`);
    return `<span class="split" ${ct(title, lines)}>${segs}</span>`;
  }
  const models = (A, esc) => {
    const ms = Object.entries(A.models || {});
    if (!ms.length) return "—";
    const tot = ms.reduce((s, [, v]) => s + v, 0) || 1;
    return ms.map(([m, v]) => `<span class="mdl" ${ct(m, [`${n(v)} credits（${Math.round(v / tot * 100)}%）`])}>${esc(t(m))}</span>`).join(" ");
  };
  const freq = (A, esc) => A.interval_min != null
    ? `<span ${ct(t("运行频次"), [esc(t("{r} 次/时", {r: A.runs_per_h}))])}>${esc(t("每 {m} 分钟一次", {m: Math.round(A.interval_min)}))}</span>`
    : (A.runs === 1 ? esc(t("只跑了 1 次")) : "");
  function render(D, el) {
    lastD = D; TIPS = [];
    const X = (D.x || {}).cost;
    const esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="ph"><h3 class="title">${esc(t("成本"))}</h3></div><div class="empty">${esc(X && X.error || t("暂无数据"))}</div></div>`; return; }
    const W = X.windows[win] || X.windows.today;
    const [a, b] = X.bounds[win] || X.bounds.today;
    const fmt = s => new Date(s * 1000).toLocaleString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit"});
    const ids = X.order.filter(id => W.agents[id]).concat(Object.keys(W.agents).filter(id => !X.order.includes(id)));
    const tot = W.total || 0;
    const top = ids.slice().sort((p, q) => W.agents[q].credits - W.agents[p].credits)[0];
    const row = (id, A, cls = "") => {
      const avg = A.runs ? A.credits / A.runs : null;
      return `<tr class="${cls}"><td class="nm" style="--c:${CC[id] || "#888"}">${esc(label(id))}</td><td>${esc(kind(id, A))}</td><td>${models(A, esc)}</td><td>${freq(A, esc)}</td>
        <td class="num">${n(A.credits)}</td><td><span class="share"><i style="width:${tot ? A.credits / tot * 100 : 0}%"></i></span>${tot ? Math.round(A.credits / tot * 100) : 0}%</td>
        <td class="num">${A.runs}</td><td class="num">${A.turns}</td><td class="num">${n(avg)}</td><td class="num">${n(A.max)}</td>
        <td>${esc(dur(A.ms))}</td><td>${split(A.phase, label(id))}</td></tr>`;
    };
    const sum = (sel, name) => {
      const xs = ids.filter(sel).map(id => W.agents[id]);
      if (!xs.length) return "";
      const S = {credits: 0, runs: 0, turns: 0, ms: 0, max: 0, phase: {}, models: {}};
      xs.forEach(A => { S.credits += A.credits; S.runs += A.runs; S.turns += A.turns; S.ms += A.ms; S.max = Math.max(S.max, A.max);
        Object.entries(A.phase).forEach(([k, v]) => S.phase[k] = (S.phase[k] || 0) + v);
        Object.entries(A.models || {}).forEach(([k, v]) => S.models[k] = (S.models[k] || 0) + v); });
      return `<tr class="grp"><td class="nm" style="--c:var(--gold)">${esc(t(name))}</td><td></td><td>${models(S, esc)}</td><td></td><td class="num">${n(S.credits)}</td>
        <td><span class="share"><i style="width:${tot ? S.credits / tot * 100 : 0}%"></i></span>${tot ? Math.round(S.credits / tot * 100) : 0}%</td>
        <td class="num">${S.runs}</td><td class="num">${S.turns}</td><td class="num">${n(S.runs ? S.credits / S.runs : null)}</td><td class="num">${n(S.max)}</td>
        <td>${esc(dur(S.ms))}</td><td>${split(S.phase, t(name))}</td></tr>`;
    };
    const isChar = id => /^Linyesh/.test(id), isCmd = id => /^party_/.test(id);
    const allPh = {}, allMd = {};
    ids.forEach(id => Object.entries(W.agents[id].phase).forEach(([k, v]) => allPh[k] = (allPh[k] || 0) + v));
    ids.forEach(id => Object.entries(W.agents[id].models || {}).forEach(([k, v]) => allMd[k] = (allMd[k] || 0) + v));
    // trend: stacked bars per bin, colored by agent
    const bins = W.series || [];
    const maxb = Math.max(1e-9, ...bins.map(([, d]) => Object.values(d).reduce((s, v) => s + v, 0)));
    const binT = k => win === "all" ? k * 86400 : a + k * W.step;
    const chart = bins.length ? `<div class="chart">${bins.map(([k, d]) => {
      const s = Object.values(d).reduce((p, v) => p + v, 0);
      const segs = X.order.filter(id => d[id]).map(id => `<i style="height:${d[id] / maxb * 100}%;background:${CC[id] || "#888"}"></i>`).join("");
      const lines = X.order.filter(id => d[id]).map(id => `<b style="color:${CC[id] || "#888"}">■</b> ${esc(label(id))}：${n(d[id])}`);
      return `<span class="col" style="height:100%" ${ct(`${fmt(binT(k))}　${n(s)} credits`, lines)}>${segs}</span>`;
    }).join("")}</div><div class="axis"><span>${esc(fmt(binT(bins[0][0])))}</span><span>${esc(fmt(binT(bins[bins.length - 1][0])))}</span></div>` : "";
    el.innerHTML = `<div class="pan frame">
      <div class="ph"><h3 class="title">${esc(t("Kiro credits 消耗：每个 agent、每个环节"))}</h3>
        <span class="sub">${esc(t("{a} – {b}（北京时间）", {a: fmt(a), b: fmt(b)}))}${X.first ? "　" + esc(t("数据从 {t} 起", {t: X.first})) : ""}</span>
        <span class="rng">${Object.entries(WIN).map(([k, v]) => `<button data-w="${k}" class="${k === win ? "sel" : ""}">${esc(t(v))}</button>`).join("")}</span></div>
      <div class="top"><div class="kpis"><div class="kp"><small>${esc(t("合计"))}</small><b>${n(tot)}</b></div>
        <div class="kp"><small>${esc(t("每小时"))}</small><b>${n(W.per_hour)}</b></div>
        <div class="kp"><small>${esc(t("定时轮次"))}</small><b>${X.schedule && X.schedule.every_min ? esc(t("每 {n} 分钟（每小时 {at} 分）", {n: X.schedule.every_min, at: X.schedule.at.join("、")})) : esc((X.schedule || {}).cron || "—")}</b>
          <small>${W.rounds ? esc(t("这段时间 {n} 轮，平均每轮 {k} 个 agent", {n: W.rounds.n, k: W.rounds.agents_per_round ?? "—"})) : ""}</small></div>
        <div class="kp"><small>${esc(t("最多的"))}</small><b style="color:${CC[top] || "var(--gold)"}">${top ? esc(label(top)) : "—"}</b></div>
        <div class="kp"><small>${esc(t("环节分摊"))}<span class="est">${esc(t("估"))}</span></small>${split(allPh, t("合计"))}</div></div>
      <div class="rt">${chart}
      <div class="legend">${X.order.filter(id => W.agents[id]).map(id => `<span><b style="background:${CC[id] || "#888"}"></b>${esc(label(id))}</span>`).join("")}</div></div></div>
      <div class="cscroll"><table><thead><tr>${["agent", "类型", "模型", "运行频次", "credits", "占比", "运行次数", "轮次", "平均 / 次", "最大一轮", "耗时", "环节分摊"].map(k => `<th>${esc(t(k))}${k === "环节分摊" ? `<span class="est">${esc(t("估"))}</span>` : ""}</th>`).join("")}</tr></thead>
      <tbody>${ids.map(id => row(id, W.agents[id])).join("")}
      ${sum(isChar, "角色合计")}${sum(isCmd, "小队指挥合计")}
      ${ids.length ? `<tr class="tot">${row("_", {credits: tot, runs: ids.reduce((s, id) => s + W.agents[id].runs, 0), turns: ids.reduce((s, id) => s + W.agents[id].turns, 0),
        ms: ids.reduce((s, id) => s + W.agents[id].ms, 0), max: Math.max(...ids.map(id => W.agents[id].max)), phase: allPh, models: allMd}).replace(/^<tr class="">|<\/tr>$/g, "").replace(esc(label("_")), esc(t("合计")))}</tr>` : ""}
      </tbody></table></div>
      <div class="legend">${Object.keys(PH).filter(k => allPh[k]).map(k => `<span><b style="background:${PH[k]}"></b>${esc(t(k))}</span>`).join("")}</div>
      <div class="note">${esc(t("说明：credits 来自 Kiro 会话的 usage_summary（每一轮一条），按会话归到 agent：子代理看它读的提示词文件（run_<角色>.md、run_party_X.md、supervisor.md），定时轮次是主 agent（调度 + 实现方案），用户对话是主会话。Kiro 只按轮给 credits，不拆到每次工具调用，「环节分摊」按这一轮里各类工具调用的次数比例分摊，是估算；没调用工具的轮次算「思考 / 回复」。「运行次数」是会话数，一次 agent 运行通常是一个会话。"))}</div></div>`;
    el.querySelectorAll(".rng button[data-w]").forEach(bt => bt.onclick = () => {
      win = bt.dataset.w; try { localStorage.setItem("wd-cost-win", win); } catch (e) {}
      render(lastD, el);
    });
  }
  WD.tab({id: "cost", zh: "成本", order: 65, render});
})();
