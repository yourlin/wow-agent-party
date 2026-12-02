/* 效率 tab: per character, party A / B and everyone, over 1 h / 6 h / today / yesterday.
   Data: D.x.eff from dashboard/x_eff.py (metrics.db + bot/run.log). Ported from the portal's efficiency table. */
WD.add({
  "效率": "Efficiency", "效率：每个角色、小队和全体": "Efficiency: each character, party and everyone",
  "最近 1 小时": "Last hour", "最近 6 小时": "Last 6 hours", "最近 12 小时": "Last 12 hours", "最近 24 小时": "Last 24 hours", "今天": "Today", "昨天": "Yesterday",
  "角色名": "Character", "经验/时": "XP / h", "组队 经验/时": "Party XP/h", "单刷 经验/时": "Solo XP/h",
  "升级": "Level-ups", "交任务数": "Quests done", "任务/时": "Quests / h", "净收入/时": "Net income / h",
  "金币 赚 / 花": "Gold earned / spent", "击杀数": "Kills", "死亡": "Deaths", "时间分配": "Time split",
  "卡住": "Stuck", "趋势（经验/时）": "Trend (XP/h)", "估": "est.",
  "小队 A": "Party A", "小队 B": "Party B", "全体": "Everyone",
  "战斗": "Combat", "等待 / 休息": "Waiting / resting", "走路": "Travel", "其他": "Other",
  "{n} 分钟": "{n} min", "{h} 小时 {m} 分": "{h} h {m} min",
  "在线 {t}": "online {t}", "获得经验 {n}": "XP gained {n}", "组队时间 {t}": "party time {t}", "单刷时间 {t}": "solo time {t}",
  "战斗 {n} 次（单刷 {s}）": "fights {n} (solo {s})", "游戏里金币净变化（含邮件和自己人之间的钱）": "Game money change (incl. mail and money between our characters)",
  "赚": "earned", "花": "spent", "暂无数据": "No data yet", "这段时间没有在线记录": "Not online in this period",
  "{a} – {b}（北京时间）": "{a} – {b} (Beijing time)", "每 {n} 段一根柱": "one bar per {n}", "每小时一根柱": "one bar per hour", "每 {n} 分钟一根柱": "one bar per {n} min",
  "统计中…": "Computing…", "按角色堆叠，条长 = 全体；点图例可隐藏角色": "stacked by character, bar length = everyone; click the legend to hide one", "按角色堆叠，柱高 = 全体；点图例可隐藏角色": "stacked by character, bar height = everyone; click the legend to hide one",
  "图表库没有加载": "Chart library failed to load",
  "估算": "estimate",
  "说明：经验/时、任务/时、净收入/时都按在线时间算（有采样或日志的分钟才算在线）。经验、升级、击杀、死亡、金币来自 metrics.db 的记录；交任务数来自 bot/run.log 里服务器确认成功（ok）的「交任务」行，比 ledger 的「任务奖励」全（只给经验的任务 ledger 不记）。标「估」的列是推算：时间分配按每分钟有没有战斗记录和日志关键词判断，组队 / 单刷按 fights.participants（单刷 = 只有自己参战）分摊经验和时间，卡住 = 出现「走不动 / 卡在」的分钟。金币赚 / 花不含邮件、交易和自己角色之间给钱。":
    "Note: XP/h, quests/h and net income/h count online time only (minutes with a sample or a log line). XP, level-ups, kills, deaths and gold come from records in metrics.db; quests done are the “交任务” lines in bot/run.log the server confirmed (ok), which is more complete than the ledger's quest rewards (XP-only quests leave no ledger entry). Columns marked “est.” are estimates: the time split is guessed per minute from fight records and log keywords, party / solo splits XP and time by fights.participants (solo = nobody else fought), stuck = minutes with a “走不动 / 卡在” line. Gold earned / spent leaves out mail, trades and money between our own characters.",
  "日志从 {t} 起才有：之前的交任务、时间分配和卡住不全。": "bot/run.log starts at {t}: quests, time split and stuck time before that are incomplete.",
  "当前状态": "Current state", "现在的快照，不随上面的时间范围变": "a snapshot of now; does not follow the time range above",
});
(function () {
  const H = () => WD.h;
  let lastD = null, win = (() => { try { return localStorage.getItem("wd-eff-win") || "today"; } catch (e) { return "today"; } })();
  const WIN = {"1h": "最近 1 小时", "6h": "最近 6 小时", "12h": "最近 12 小时", "24h": "最近 24 小时", today: "今天", yesterday: "昨天"};
  const SPLIT = [["#d9534f", "战斗"], ["#f0ad4e", "等待 / 休息"], ["#5bc0de", "走路"], ["#6c757d", "其他"]];
  const css = `
/* 用户 2026-11-23：效率表在上面完整显示；下面左边「当前状态」表，右边水平条形趋势图；页面整体可上下滚 */
#t-eff{grid-template-columns:minmax(0,1fr);grid-template-rows:auto;align-content:start;overflow-y:auto}
#t-eff > .pan{min-height:100%}
#t-eff .effrow{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:calc(var(--u)*.8);flex:1 0 auto;min-height:calc(var(--u)*24)}
#t-eff .effleft{display:flex;flex-direction:column;gap:calc(var(--u)*.3);min-width:0}
#t-eff .effchart{min-height:calc(var(--u)*24);display:flex;flex-direction:column;gap:calc(var(--u)*.3);min-width:0}
#t-eff .effchart .ech{display:flex;align-items:baseline;gap:calc(var(--u)*.8);flex-wrap:wrap}
#t-eff .effchart .ech .title{color:var(--gold);font-size:max(12px,calc(var(--u)*1.05))}
#t-eff .effchart .ech .sub{color:#a4967a;font-size:max(12px,calc(var(--u)*.88))}
#t-eff .effchart .ecb{flex:1 1 0;min-height:0;border:1px solid #3a2d14}
#t-eff .pan{gap:calc(var(--u)*.5)}
#t-eff .ph{flex-wrap:wrap;row-gap:calc(var(--u)*.3)}
#t-eff .rng{display:flex;gap:calc(var(--u)*.35);margin-left:auto}
#t-eff .rng button{background:linear-gradient(#2a1d0c,#120b04);border:1px solid var(--gold-dd);border-radius:3px;color:#d9cfb4;
  font:inherit;font-size:max(12px,calc(var(--u)*.95));padding:calc(var(--u)*.2) calc(var(--u)*.7);cursor:pointer}
#t-eff .rng button.sel{color:var(--gold);border-color:var(--gold)}
#t-eff .effscroll{overflow-x:auto;overflow-y:hidden;min-height:0;flex:none;scrollbar-width:thin;scrollbar-color:#6b4f1d #0c0a08}
#t-eff table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:max(12px,calc(var(--u)*1))}
#t-eff th,#t-eff td{padding:calc(var(--u)*.35) calc(var(--u)*.5);text-align:right;border-bottom:1px solid #2e2414}
/* PC 端不要横向滚动条：表头可以折行，金币 赚 / 花 上下两行 */
#t-eff th{white-space:normal;vertical-align:bottom}
#t-eff .gl{display:inline-flex;flex-direction:column;align-items:flex-end;line-height:1.15}
#t-eff th{color:var(--gold-d);font-weight:normal;font-size:max(12px,calc(var(--u)*.92));position:sticky;top:0;background:#16110b;z-index:2}
#t-eff th:first-child,#t-eff td.nm{text-align:left;position:sticky;left:0;z-index:1;background:#16110b}
#t-eff th:first-child{z-index:3}
#t-eff td.nm{padding-left:calc(var(--u)*1)}
#t-eff td.nm .cb{position:absolute;left:0;top:15%;bottom:15%;width:3px}
#t-eff tr.grp td{background:rgba(255,209,0,.04)} #t-eff tr.grp td.nm{background:#1c160d}
#t-eff tr.tot td{font-weight:bold;background:rgba(255,209,0,.08);border-bottom:0} #t-eff tr.tot td.nm{background:#221a0e}
#t-eff tr.grp td.nm,#t-eff tr.tot td.nm{color:var(--gold)}
#t-eff tr.first td{border-top:1px solid var(--gold-dd)}
#t-eff .est{display:inline-block;font-size:max(12px,.7em);color:#c9b6ff;border:1px solid #5d4f86;border-radius:3px;padding:0 .25em;margin-left:.3em;vertical-align:.15em;font-weight:normal}
#tip .ehb{display:grid;grid-template-columns:3.2em 12em 4.6em;align-items:center;gap:.5em;line-height:1.35}
#tip .ehb i{font-style:normal;color:#a4967a;font-family:"Menlo",monospace}
#tip .ehb b{display:block;height:.8em;background:#1a140c;border:1px solid #3a2d14;border-radius:2px;overflow:hidden}
#tip .ehb u{display:block;height:100%;border-radius:1px}
#tip .ehb em{font-style:normal;text-align:right;font-family:"Menlo",monospace}
#t-eff .ok{color:#3ce13f}#t-eff .bad{color:#ff5a4a}#t-eff .warn{color:#ffb020}
#t-eff .coin{vertical-align:-.1em}
#t-eff .split{display:flex;height:calc(var(--u)*.85);border-radius:3px;overflow:hidden;background:#000;min-width:calc(var(--u)*6);box-shadow:0 0 0 1px #3a2d14}
#t-eff .split i{display:block;height:100%}
#t-eff .bars{display:inline-flex;align-items:flex-end;gap:2px;height:calc(var(--u)*1.6);width:calc(var(--u)*9);vertical-align:middle}
#t-eff .bars i{flex:1;display:block;min-height:1px}
#t-eff [data-et]{cursor:help}
#t-eff .effnote{color:#a4967a;font-size:max(12px,calc(var(--u)*.88));line-height:1.45;flex:none}
#t-eff .legend{display:inline-flex;flex-wrap:wrap;gap:calc(var(--u)*.4) calc(var(--u)*1);margin-right:calc(var(--u)*.8)}
#t-eff .legend b,#tip .effsw{display:inline-block;width:.8em;height:.8em;border-radius:2px;margin-right:.3em;vertical-align:-.05em}
#t-eff .warnline{color:#ffb020}
/* 当前状态表：和效率表同样式；经验进度画一条小进度条 */
#t-eff .effnow-h{display:flex;align-items:baseline;gap:calc(var(--u)*.8);flex:none}
#t-eff .effnow-h .title{color:var(--gold);font-size:max(12px,calc(var(--u)*1.05))}
#t-eff .effnow-h .sub{color:#a4967a;font-size:max(12px,calc(var(--u)*.88))}
#t-eff .effnow{flex:none}
#t-eff .xpb{display:inline-block;width:calc(var(--u)*3.5);height:calc(var(--u)*.7);background:#000;box-shadow:0 0 0 1px #3a2d14;vertical-align:middle;margin-right:.4em}
#t-eff .xpb i{display:block;height:100%;background:linear-gradient(90deg,#5b2a9e,#b158ff)}
#t-eff td.score{color:var(--gold)}
#t-eff .effcards{display:none}
@media (max-width: 900px){
  #t-eff{grid-template-rows:auto;align-content:start} #t-eff > .pan{max-height:none}
  #t-eff .effrow{display:flex;flex-direction:column;min-height:0}
  #t-eff .effchart{flex:none;height:calc(var(--u)*34)}
  #t-eff .effscroll,#t-eff .effnow-h{display:none}
  #t-eff .effcards{display:grid;grid-template-columns:minmax(0,1fr);gap:calc(var(--u)*.6)}
  #t-eff .ec{border:1px solid #3a2d14;background:rgba(0,0,0,.25);padding:calc(var(--u)*.5) calc(var(--u)*.7);font-size:max(12px,calc(var(--u)*1.05))}
  #t-eff .ec.grp{background:rgba(255,209,0,.04)} #t-eff .ec.tot{background:rgba(255,209,0,.09);border-color:var(--gold-dd)}
  #t-eff .ec-h{font-size:max(12px,calc(var(--u)*1.2));border-left:3px solid;padding-left:calc(var(--u)*.5);margin-bottom:calc(var(--u)*.35)}
  #t-eff .ec-g{display:grid;grid-template-columns:auto 1fr auto 1fr;gap:calc(var(--u)*.2) calc(var(--u)*.6);align-items:baseline}
  #t-eff .ec-g > span,#t-eff .ec-r > span:first-child{color:var(--gold-d);font-size:max(12px,calc(var(--u)*.92));white-space:nowrap}
  #t-eff .ec-g > b{font-weight:normal;text-align:right;white-space:nowrap}
  #t-eff .ec-r{display:flex;align-items:center;justify-content:space-between;gap:calc(var(--u)*.6);margin-top:calc(var(--u)*.3)}
  #t-eff .ec-r b{font-weight:normal;white-space:nowrap}
  #t-eff .ec-r .split{flex:1;max-width:60%}
  #t-eff .ec-r .bars{width:55%}
  #t-eff .rng{margin-left:0;flex:0 0 100%} #t-eff .rng button{flex:1;padding:calc(var(--u)*.45) 0;font-size:max(12px,calc(var(--u)*1.05))}
  #t-eff table{font-size:max(12px,calc(var(--u)*1.05))} #t-eff th{font-size:max(12px,calc(var(--u)*.95))}
  #t-eff th,#t-eff td{padding:calc(var(--u)*.45) calc(var(--u)*.55)}
  #t-eff .effscroll{max-height:none}
  #t-eff .effnote{font-size:max(12px,calc(var(--u)*.98))}
}
/* 用户 2026-11-23「移动端文字超出宽度」：手机宽度下 4 列（标签 值 标签 值）里的 nowrap 内容比卡片宽，右列贴边 / 伸出卡片（360 宽时超出 38px）。
   窄屏改成两列（标签 值）一行一项 */
@media (max-width: 520px){
  #t-eff .ec-g{grid-template-columns:auto minmax(0,1fr)}
  #t-eff .ec-g > b{min-width:0;overflow-wrap:anywhere}
}`;
  if (!document.getElementById("wd-css-eff")) {
    const s = document.createElement("style"); s.id = "wd-css-eff"; s.textContent = css; document.head.appendChild(s);
  }
  /* tooltips: data-et="<idx>" -> TIPS[idx]; shown on the page's #tip element. Listening on window runs after the
     page's own document handler (which hides #tip when nothing it knows is under the pointer). */
  let TIPS = [];
  const et = (title, lines) => { TIPS.push({title, lines: lines.filter(Boolean)}); return `data-et="${TIPS.length - 1}"`; };
  if (!window.__effTip) {
    window.__effTip = true;
    const showTip = e => {
      const el = e.target && e.target.closest && e.target.closest("#t-eff [data-et]");
      const tip = document.getElementById("tip");
      if (!el || !tip) return;
      const x = TIPS[+el.dataset.et]; if (!x) return;
      const esc = H().esc;
      tip.innerHTML = `<div class="tn" style="color:#ffd100">${esc(x.title)}</div>` +
        x.lines.map(l => `<div class="tl"><span>${l}</span></div>`).join("");
      tip.style.display = "block";
      const w = tip.offsetWidth, h = tip.offsetHeight;
      let px = e.clientX + 16, py = e.clientY + 14;
      if (px + w > innerWidth - 4) px = e.clientX - w - 12; if (px < 4) px = Math.max(4, (innerWidth - w) / 2);
      if (py + h > innerHeight - 4) py = Math.max(4, innerHeight - h - 4);
      tip.style.left = px + "px"; tip.style.top = py + "px";
    };
    window.addEventListener("mouseover", showTip);
    window.addEventListener("touchstart", e => { const p = e.touches[0]; if (p) showTip({target: e.target, clientX: p.clientX, clientY: p.clientY}); }, {passive: true});
  }

  const dash = `<span class="dim">—</span>`;
  const num = (v, d = 0) => v == null ? dash : `<span class="num">${(+v).toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d})}</span>`;
  const perH = (n, s) => s >= 60 && n != null ? n * 3600 / s : null;
  const dur = s => { s = Math.round((s || 0) / 60); return s >= 60 ? t("{h} 小时 {m} 分", {h: Math.floor(s / 60), m: s % 60}) : t("{n} 分钟", {n: s}); };
  const coins = c => H().money(Math.abs(Math.round(c || 0)));
  const signed = v => v == null ? dash : `<span class="${v < 0 ? "bad" : "ok"}">${v < 0 ? "−" : "+"}${coins(v)}</span>`;
  const est = `<span class="est">${t("估")}</span>`;

  /* 用户 2026-11-23：总览「团队状态」里效率页没有的数据并进来（等级、装等、评分、金钱、背包、行动频率）。
     这几列是现在的快照（D.agents），不随上面的时间范围变；金钱是游戏里现有的钱，和「金币 赚 / 花」不同。 */
  function liveOf(name) {
    const a = Object.values((lastD || {}).agents || {}).find(x => x.name === name);
    if (!a || !a.ok) return {live: null};
    const xp = a.xp || {};
    return {live: {lvl: a.lvl, xpp: xp.next ? xp.cur / xp.next * 100 : null, ilvl: a.ilvl, score: a.score, cash: a.money,
                   bagU: (a.bag || {}).used || 0, bagT: (a.bag || {}).total || 0, calls: (a.rate || {}).calls, acts: (a.rate || {}).acts}};
  }
  function nowAgg(rows) {
    const L = rows.map(r => r.live).filter(Boolean);
    if (!L.length) return {live: null};
    const s = k => L.reduce((a, x) => a + (x[k] || 0), 0);
    return {live: {lvl: s("lvl") / L.length, ilvl: s("ilvl") / L.length, score: s("score"), cash: s("cash"),
                   bagU: s("bagU"), bagT: s("bagT"), calls: s("calls"), acts: s("acts"), agg: true}};
  }
  function nowCells(r) {
    const L = r.live, esc = H().esc;
    if (!L) return `<td colspan="7" class="dim" style="text-align:left">${esc(t("离线"))}</td>`;
    const lvl = L.agg ? `<span class="num">${t("均 {v}", {v: L.lvl.toFixed(1)})}</span>` : `<span class="num">${L.lvl}</span>`;
    const xpp = L.xpp == null ? dash : `<span class="xpb"><i style="width:${L.xpp}%"></i></span><span class="num">${Math.round(L.xpp)}%</span>`;
    const full = L.bagT && L.bagU / L.bagT >= .9;
    return `<td>${lvl}</td><td>${xpp}</td><td>${num(L.ilvl, 1)}</td><td class="score">${num(Math.round(L.score || 0))}</td>` +
      `<td>${coins(L.cash)}</td><td><span class="num ${full ? "warn" : ""}">${L.bagU}/${L.bagT}</span></td>` +
      `<td ${et(t("行动频率"), [esc(t("接口调用 / 真正动作（每分钟）"))])}>${L.calls == null ? dash : `<span class="num">${L.calls} / ${L.acts}</span>`}</td>`;
  }

  function row(c) {
    const x = c.w[win], L = liveOf(c.name);
    if (!x) return {name: c.name, cls: c.cls, none: true, ...L};
    return {name: c.name, cls: c.cls, x, online: x.online, ...L,
            xp_h: perH(x.xp, x.online), xp_party: perH(x.xp_party, x.party_s), xp_solo: perH(x.xp_solo, x.solo_s),
            levels: x.levels, quests: x.quests, quests_h: perH(x.quests, x.online),
            net_h: perH(x.earned - x.spent, x.online), earned: x.earned, spent: x.spent, money: x.money,
            kills: x.kills, fights: x.fights, fights_solo: x.fights_solo, deaths: x.deaths,
            split: x.split, stuck: x.stuck, spark: x.spark, xp: x.xp, party_s: x.party_s, solo_s: x.solo_s};
  }
  function sum(rows, name, kind) {
    const all = rows;
    rows = rows.filter(r => !r.none);
    const nowSum = nowAgg(all);
    if (!rows.length) return {name, kind, none: true, ...nowSum};
    const add = k => rows.some(r => r[k] != null) ? rows.reduce((a, r) => a + (r[k] || 0), 0) : null;
    const vec = k => rows.reduce((a, r) => a.map((v, i) => v + ((r[k] || [])[i] || 0)), new Array((rows[0][k] || []).length).fill(0));
    const o = {name, kind, ...nowSum};
    for (const k of ["online", "xp_h", "xp_party", "xp_solo", "levels", "quests", "quests_h", "net_h", "earned", "spent", "money",
                     "kills", "fights", "fights_solo", "deaths", "stuck", "xp", "party_s", "solo_s"]) o[k] = add(k);
    o.split = vec("split"); o.spark = vec("spark");
    return o;
  }
  function splitBar(v) {
    const tot = (v || []).reduce((a, b) => a + b, 0);
    if (!tot) return dash;
    const lines = SPLIT.map(([col, k], i) => `<b class="effsw" style="background:${col}"></b>${H().esc(t(k))} ${H().esc(dur(v[i]))} · ${Math.round(v[i] * 100 / tot)}%`);
    return `<span class="split" ${et(t("时间分配"), lines)}>${SPLIT.map(([col], i) => v[i] ? `<i style="flex:${v[i]};background:${col}"></i>` : "").join("")}</span>`;
  }
  function bars(v, color, bin) {
    if (!v || !v.some(x => x)) return dash;
    const m = Math.max(...v);
    // bin = {step, from}：每根柱一个起始时刻（北京时间 HH:MM）
    const hm = s => new Date(s * 1000).toLocaleTimeString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, hour: "2-digit", minute: "2-digit"});
    const lab = i => hm(bin.from + i * bin.step);
    const lines = v.map((x, i) => `${lab(i)}  ${Math.round(x).toLocaleString()}`);
    // 提示框：横向条形图。条长 = 数值 / 最大值；颜色随数值从蓝（低）经金到橙红（高）渐变，最高的一根标 ▲
    const hue = r => Math.round(215 - r * 200);
    const rows = v.map((x, i) => {
      const r = m ? x / m : 0, h = hue(r);
      return `<span class="ehb"><i>${lab(i)}</i><b><u style="width:${Math.max(x ? 2 : 0, r * 100)}%;` +
        `background:linear-gradient(90deg,hsl(${h},55%,28%),hsl(${h},85%,55%))"></u></b>` +
        `<em style="color:hsl(${h},85%,65%)">${Math.round(x).toLocaleString()}${x === m && m ? " ▲" : ""}</em></span>`;
    });
    return `<span class="bars" ${et(t("趋势（经验/时）"), [...rows, H().esc(bin.step >= 3600 ? t("每小时一根柱") : t("每 {n} 分钟一根柱", {n: Math.round(bin.step / 60)}))])}>` +
      v.map((x, i) => `<i title="${H().esc(lines[i])}" style="height:${Math.max(x ? 8 : 2, Math.round(x * 100 / m))}%;background:${color}"></i>`).join("") + `</span>`;
  }
  function nameCell(r) {
    const esc = H().esc, color = r.kind ? "var(--gold)" : (H().CC[r.cls] || "#ccc");
    return r.kind ? `<td class="nm">${esc(r.name)}</td>`
      : `<td class="nm"><span class="cb" style="background:${color}"></span><span style="color:${color}">${esc(r.name)}</span></td>`;
  }
  function cells(r, bin) {
    const esc = H().esc;
    const nm = nameCell(r);
    if (r.none) return nm + `<td colspan="12" style="text-align:left" class="dim">${esc(t("这段时间没有在线记录"))}</td>`;
    const zero = (v, cls) => v == null ? dash : v ? `<span class="${cls}">${num(v)}</span>` : `<span class="dim">0</span>`;
    const xpTip = et(t("经验/时"), [esc(t("获得经验 {n}", {n: (r.xp || 0).toLocaleString()})), esc(t("在线 {t}", {t: dur(r.online)}))]);
    const psTip = et(t("组队 经验/时") + " / " + t("单刷 经验/时"), [esc(t("组队时间 {t}", {t: dur(r.party_s)})), esc(t("单刷时间 {t}", {t: dur(r.solo_s)})),
                                                   esc(t("战斗 {n} 次（单刷 {s}）", {n: r.fights || 0, s: r.fights_solo || 0}))]);
    const gold = `<span class="gl"><span class="ok">+${coins(r.earned)}</span><span class="bad">−${coins(r.spent)}</span></span>`;
    const goldTip = et(t("金币 赚 / 花"), [`${esc(t("赚"))} ${coins(r.earned)}`, `${esc(t("花"))} ${coins(r.spent)}`,
                                          `${esc(t("游戏里金币净变化（含邮件和自己人之间的钱）"))}: ${r.money < 0 ? "−" : "+"}${coins(r.money)}`]);
    const stuck = r.stuck >= 60 ? `<span class="warn">${esc(t("{n} 分钟", {n: Math.round(r.stuck / 60)}))}</span>` : dash;
    return nm +
      `<td ${xpTip}>${num(r.xp_h)}</td><td ${psTip}>${num(r.xp_party)}</td><td ${psTip}>${num(r.xp_solo)}</td>` +
      `<td>${r.levels ? `<span class="ok">${num(r.levels)}</span>` : dash}</td><td>${num(r.quests)}</td><td>${num(r.quests_h, 1)}</td>` +
      `<td>${signed(r.net_h)}</td><td ${goldTip}>${gold}</td>` +
      `<td ${et(t("击杀数"), [esc(t("战斗 {n} 次（单刷 {s}）", {n: r.fights || 0, s: r.fights_solo || 0})), esc(t("在线 {t}", {t: dur(r.online)}))])}>${num(r.kills)}</td>` +
      `<td>${zero(r.deaths, "bad")}</td><td>${splitBar(r.split)}</td><td>${stuck}</td>`;
  }

  /* 经验趋势大图（表格下方的空白处）：每个时间段一根柱，按角色堆叠（职业色），柱高 = 全体经验/时。
     悬停显示该时段每个角色、两个小队和全体的数值。数据和原来表格里的小柱子相同（x_eff.py 的 spark）。 */
  let CHART = null;
  function drawChart(el) {
    const box = el && el.querySelector(".effchart .ecb");
    if (!box || !CHART || !box.clientWidth || !box.clientHeight) return;
    if (typeof echarts === "undefined") { box.innerHTML = `<div class="empty">${H().esc(t("图表库没有加载"))}</div>`; return; }
    const {rows, chars, bin} = CHART, h = H(), esc = h.esc;
    const live = rows.map((r, i) => ({r, c: chars[i]})).filter(x => !x.r.none && (x.r.spark || []).some(v => v));
    if (!live.length) { box.innerHTML = `<div class="empty">${esc(t("暂无数据"))}</div>`; return; }
    const n = Math.max(...live.map(x => x.r.spark.length));
    const hmBJ = s => new Date(s * 1000).toLocaleTimeString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, hour: "2-digit", minute: "2-digit"});
    const cats = Array.from({length: n}, (_, i) => hmBJ(bin.from + i * bin.step));
    const fs = Math.max(12, Math.min(13, box.clientWidth / 60));
    const fmt = v => Math.round(v || 0).toLocaleString("en-US");
    const parties = [...new Set(live.map(x => x.c.party))].sort();
    h.ecInit(box).setOption({
      animation: false, backgroundColor: "rgba(0,0,0,.35)",
      legend: {top: 2, right: 8, itemWidth: 10, itemHeight: 10, textStyle: {color: "#d9cfb4", fontSize: fs}, inactiveColor: "#4a3f2c"},
      grid: {left: 6, right: 10, top: fs * 2.6, bottom: 4, containLabel: true, show: true, borderColor: "#6b4f1d", backgroundColor: "transparent"},
      tooltip: {trigger: "axis", confine: true, axisPointer: {type: "shadow", shadowStyle: {color: "rgba(255,209,0,.06)"}},
        backgroundColor: "rgba(8,6,2,.95)", borderColor: "#6b4f1d", textStyle: {color: "#e9dfc7", fontSize: 12},
        formatter: ps => {
          const i = ps[0].dataIndex, end = hmBJ(bin.from + (i + 1) * bin.step);
          const line = (col, name, v, b) => `<div style="display:flex;justify-content:space-between;gap:1.5em${b ? ";font-weight:bold" : ""}"><span>` +
            (col ? `<i style="display:inline-block;width:.7em;height:.7em;border-radius:2px;margin-right:.4em;background:${col}"></i>` : "") +
            `${esc(name)}</span><b>${fmt(v)}</b></div>`;
          const val = x => x.r.spark[i] || 0;
          return `<div style="color:#a4967a">${esc(cats[i])} – ${esc(end)} · ${esc(t("经验/时"))}</div>` +
            live.slice().sort((a, b) => val(b) - val(a)).map(x => line(h.CC[x.r.cls] || "#ccc", x.r.name, val(x))).join("") +
            `<div style="border-top:1px solid #3a2d14;margin-top:.3em;padding-top:.3em">` +
            parties.map(p => line("", t("小队 " + p), live.filter(x => x.c.party === p).reduce((a, x) => a + val(x), 0))).join("") +
            line("", t("全体"), live.reduce((a, x) => a + val(x), 0), 1) + `</div>`;
        }},
      // 用户 2026-11-23：趋势图放到「当前状态」右边，改成水平条形图（纵轴是时间，从上到下）
      yAxis: {type: "category", data: cats, inverse: true, axisLabel: {...h.ecAxisFont(fs), hideOverlap: true}, axisLine: {lineStyle: {color: "#6b4f1d"}}, axisTick: {show: false}},
      xAxis: {type: "value", splitNumber: 4, axisLabel: {...h.ecAxisFont(fs), formatter: v => v >= 1000 ? (v / 1000) + "k" : v},
        splitLine: {lineStyle: {color: "#3a2d14", type: [2, 3]}}},
      series: live.map(x => ({name: x.r.name, type: "bar", stack: "xp", barMaxWidth: 22, barCategoryGap: "24%",
        itemStyle: {color: h.CC[x.r.cls] || "#ccc", borderColor: "rgba(0,0,0,.55)", borderWidth: .5},
        emphasis: {focus: "series"}, data: Array.from({length: n}, (_, i) => x.r.spark[i] || 0)}))
    }, {notMerge: true});
  }

  function card(r, bin) {
    const esc = H().esc;
    const color = r.kind ? "var(--gold)" : (H().CC[r.cls] || "#ccc");
    const head = `<div class="ec-h" style="color:${color};border-left-color:${color}">${esc(r.name)}</div>`;
    const kv = (k, v, e) => `<span>${esc(t(k))}${e ? est : ""}</span><b>${v}</b>`;
    const stuck = r.stuck >= 60 ? `<span class="warn">${esc(t("{n} 分钟", {n: Math.round(r.stuck / 60)}))}</span>` : dash;
    const L = r.live, nowKv = L ? kv("等级", L.agg ? t("均 {v}", {v: L.lvl.toFixed(1)}) : `${L.lvl}${L.xpp != null ? ` · ${Math.round(L.xpp)}%` : ""}`) +
      kv("平均装等", num(L.ilvl, 1)) + kv("评分", `<span class="score">${num(Math.round(L.score || 0))}</span>`) + kv("金钱", coins(L.cash)) +
      kv("背包", `${L.bagU}/${L.bagT}`) + kv("行动频率", L.calls == null ? dash : `${L.calls} / ${L.acts}`) : "";
    if (r.none) return `<div class="ec ${r.kind || ""}">${head}${nowKv ? `<div class="ec-g">${nowKv}</div>` : ""}<div class="dim">${esc(t("这段时间没有在线记录"))}</div></div>`;
    return `<div class="ec ${r.kind || ""}">${head}<div class="ec-g">` + nowKv +
      kv("经验/时", num(r.xp_h)) + kv("升级", r.levels ? `<span class="ok">${num(r.levels)}</span>` : dash) +
      kv("组队 经验/时", num(r.xp_party), 1) + kv("单刷 经验/时", num(r.xp_solo), 1) +
      kv("交任务数", num(r.quests)) + kv("任务/时", num(r.quests_h, 1)) +
      kv("击杀数", num(r.kills)) + kv("死亡", r.deaths ? `<span class="bad">${num(r.deaths)}</span>` : `<span class="dim">0</span>`) +
      kv("净收入/时", signed(r.net_h)) + kv("卡住", stuck, 1) +
      `</div><div class="ec-r"><span>${esc(t("金币 赚 / 花"))}</span><b><span class="ok">+${coins(r.earned)}</span> / <span class="bad">−${coins(r.spent)}</span></b></div>` +
      `<div class="ec-r"><span>${esc(t("时间分配"))}${est}</span>${splitBar(r.split)}</div>` +
      `<div class="ec-r"><span>${esc(t("趋势（经验/时）"))}</span>${bars(r.spark, color, bin)}</div></div>`;
  }

  function render(D, el) {
    lastD = D; TIPS = [];
    const X = D.x && D.x.eff, esc = H().esc;
    const head = sub => `<div class="ph"><h3 class="title">${esc(t("效率：每个角色、小队和全体"))}</h3><span class="sub">${sub || ""}</span>` +
      `<span class="rng">${Object.keys(WIN).map(w => `<button data-w="${w}" class="${w === win ? "sel" : ""}">${esc(t(WIN[w]))}</button>`).join("")}</span></div>`;
    if (!X) { el.innerHTML = `<div class="pan frame">${head()}<div class="empty">${esc(t("统计中…"))}</div></div>`; bind(el); return; }
    if (X.error) { el.innerHTML = `<div class="pan frame">${head()}<div class="errbox">${esc(X.error)}</div></div>`; bind(el); return; }
    if (!X.bounds[win]) win = "today";
    const [a, b] = X.bounds[win];
    const fmt = s => new Date(s * 1000).toLocaleString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit"});
    const step = (X.spark_step || {})[win] || (b - a) / (X.spark_bins || 12);
    const bin = {step, from: (X.spark_from || {})[win] || a};
    const rows = X.chars.map(row);
    const byParty = p => X.chars.map((c, i) => c.party === p ? rows[i] : null).filter(Boolean);
    const groups = [...[...new Set(X.chars.map(c => c.party))].sort().map(p => sum(byParty(p), t("小队 " + p), "grp")), sum(rows, t("全体"), "tot")];
    const cols = [["角色名"], ["经验/时"], ["组队 经验/时", 1], ["单刷 经验/时", 1], ["升级"], ["交任务数"], ["任务/时"], ["净收入/时"],
                  ["金币 赚 / 花"], ["击杀数"], ["死亡"], ["时间分配", 1], ["卡住", 1]];
    // 用户 2026-11-23：总览「团队状态」里效率表没有的数据单独一张「当前状态」表（并进同一张表会太宽，PC 端要横向滚动）
    const ncols = ["角色名", "等级", "经验进度", "平均装等", "评分", "金钱", "背包", "行动频率"];
    const nowTable = `<div class="effscroll effnow"><table>
      <thead><tr>${ncols.map(k => `<th>${esc(t(k))}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(r => `<tr>${nameCell(r)}${nowCells(r)}</tr>`).join("")}
      ${groups.map((g, i) => `<tr class="${g.kind}${i === 0 ? " first" : ""}">${nameCell(g)}${nowCells(g)}</tr>`).join("")}</tbody></table></div>`;
    CHART = {rows, chars: X.chars, bin};
    const stepTxt = bin.step >= 3600 ? t("每小时一根柱") : t("每 {n} 分钟一根柱", {n: Math.round(bin.step / 60)});
    const legend = SPLIT.map(([col, k]) => `<span><b style="background:${col}"></b>${esc(t(k))}</span>`).join("");
    const logFrom = X.log_from && X.log_from > a
      ? `<div class="warnline">${esc(t("日志从 {t} 起才有：之前的交任务、时间分配和卡住不全。", {t: fmt(X.log_from)}))}</div>` : "";
    el.innerHTML = `<div class="pan frame">${head(esc(t("{a} – {b}（北京时间）", {a: fmt(a), b: fmt(b)})))}
      <div class="effscroll"><table>
      <thead><tr>${cols.map(([k, e]) => `<th>${esc(t(k))}${e ? est : ""}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(r => `<tr>${cells(r, bin)}</tr>`).join("")}
      ${groups.map((g, i) => `<tr class="${g.kind}${i === 0 ? " first" : ""}">${cells(g, bin)}</tr>`).join("")}</tbody></table></div>
      <div class="effrow"><div class="effleft"><div class="ech effnow-h"><span class="title">${esc(t("当前状态"))}</span><span class="sub">${esc(t("现在的快照，不随上面的时间范围变"))}</span></div>
      ${nowTable}</div>
      <div class="effcards">${rows.concat(groups).map(r => card(r, bin)).join("")}</div>
      <div class="effchart"><div class="ech"><span class="title">${esc(t("趋势（经验/时）"))}</span>` +
      `<span class="sub">${esc(stepTxt)} · ${esc(t("按角色堆叠，条长 = 全体；点图例可隐藏角色"))}</span></div><div class="ecb"></div></div></div>
      <div class="effnote">${logFrom}<span class="legend">${legend}</span>${esc(t("说明：经验/时、任务/时、净收入/时都按在线时间算（有采样或日志的分钟才算在线）。经验、升级、击杀、死亡、金币来自 metrics.db 的记录；交任务数来自 bot/run.log 里服务器确认成功（ok）的「交任务」行，比 ledger 的「任务奖励」全（只给经验的任务 ledger 不记）。标「估」的列是推算：时间分配按每分钟有没有战斗记录和日志关键词判断，组队 / 单刷按 fights.participants（单刷 = 只有自己参战）分摊经验和时间，卡住 = 出现「走不动 / 卡在」的分钟。金币赚 / 花不含邮件、交易和自己角色之间给钱。"))}</div></div>`;
    bind(el);
    requestAnimationFrame(() => drawChart(el));
  }
  function bind(el) {
    el.querySelectorAll(".rng button[data-w]").forEach(bt => bt.onclick = () => {
      win = bt.dataset.w; try { localStorage.setItem("wd-eff-win", win); } catch (e) {}
      render(lastD, el);
    });
  }
  WD.tab({id: "eff", zh: "效率", order: 25, render, draw: (D, el) => drawChart(el)});
})();
