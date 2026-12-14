/* 任务 tab: per-party shared-quest table + every character's full quest log with objective progress.
   Data: D.x.quests from dashboard/x_quests.py (poller quest_log + quest NPCs from the local world DB). */
WD.add({
  "任务": "Quests",
  "北郡小队": "Northshire party", "寒脊小队": "Coldridge party",
  "{n} 个任务 · {s} 个共享": "{n} quests · {s} shared",
  "{n} 个任务 · {c} 个可交付": "{n} quests · {c} ready", "已完成 {d}": "{d} done",
  "任务等级": "Lv", "每小时交任务": "Quests turned in per hour", "最近 24 小时：交任务 {n} 次，任务经验 {x}": "Last 24 h: {n} turn-ins, {x} quest XP",
  "交任务": "Turn-ins", "任务经验": "Quest XP", "交任务次数": "Turn-ins", "次数": "Count", "经验": "XP",
  "进行": "Active",
  "可交付": "Ready",
  "失败": "Failed",
  "组队": "Group",
  "职业": "Class",
  "职业任务": "Class quest",
  "地下城": "Dungeon",
  "团队": "Raid",
  "同队：": "Shared with: ",
  "交付：{n}": "Turn in: {n}",
  "任务给予者": "Quest giver",
  "交付人": "Turn in to",
  "任务日志为空": "Quest log is empty",
  "离线": "Offline",
  "无任务数据": "No quest data",
  "建议人数：{n}": "Suggested players: {n}",
  "{h} / {n} 名队员有此任务": "{h} of {n} party members have it",
  "任务进度每分钟更新（quest_log，只读）": "Quest progress updates every minute (quest_log, read-only)",
  "击杀目标": "Kill", "收集": "Collect", "使用物品": "Use object",
  "目标": "Objectives",
  "颜色表示任务难度（相对角色等级）": "Colour = quest difficulty relative to the character's level",
  "小队当前的目标任务": "The party's current focus quest", "其他": "Other", "当前目标": "Focus",
  "（地下城）": " (Dungeon)", "全部": "All", "未完成": "In progress", "已完成": "Completed", "已交付": "Turned in",
  "已放弃": "Abandoned", "放弃原因": "Reason", "时间": "Time", "没有放弃的任务": "No abandoned quests",
  "已交 {d} / 共 {n} 个任务": "{d} of {n} quests turned in",
  "按时间": "By time", "还没有交过任务": "No quests turned in yet", "交付时间": "Turned in at", "时间未知": "Time unknown", "区域": "Zone",
});

(function () {
  const OBT = {k: "击杀目标", c: "收集", g: "使用物品"};
  const TYPE = {1: "组队", 81: "地下城", 62: "团队"};
  function grayLv(l) { return l <= 5 ? 0 : l <= 39 ? l - 5 - Math.floor(l / 10) : l - 1 - Math.floor(l / 5); }
  function qcol(q, p) {
    if (!q || !p) return "#ffd100";
    const d = q - p;
    return d >= 5 ? "#ff3b2b" : d >= 3 ? "#ff8040" : d >= -2 ? "#ffd100" : q > grayLv(p) ? "#40c040" : "#9d9d9d";
  }
  const short = n => String(n || "").replace(/^Linyesh/, "") || n;

  /* own tooltips: data-xq="<idx>" -> TIP[idx] = {n, c, L:[text | [label, value, cls]]} drawn into the page's #tip */
  let TIP = [];
  const tip = (n, L, c) => { TIP.push({n, c, L: (L || []).filter(x => x != null && x !== "")}); return `data-xq="${TIP.length - 1}"`; };
  function tipHTML(o) {
    const esc = WD.h.esc;
    return `<div class="tn" style="color:${o.c || "#ffd100"}">${esc(o.n)}</div>` + o.L.map(l => Array.isArray(l)
      ? `<div class="tl ${l[2] || ""}"><span>${esc(l[0])}</span><span style="text-align:right">${esc(l[1])}</span></div>`
      : `<div class="tl"><span>${esc(l)}</span></div>`).join("");
  }
  function hook(el) {
    if (el._xq) return; el._xq = 1;
    const show = (e, x, y) => {
      const a = e.target.closest && e.target.closest("[data-xq]"); if (!a) return;
      const o = TIP[+a.dataset.xq]; if (!o) return;
      const tp = document.getElementById("tip"); if (!tp) return;
      e.stopPropagation();
      tp.innerHTML = tipHTML(o); tp.style.display = "block";
      const w = tp.offsetWidth, h = tp.offsetHeight; let l = x + 16, t2 = y + 14;
      if (l + w > innerWidth - 4) l = x - w - 12; if (l < 4) l = Math.max(4, (innerWidth - w) / 2);
      if (t2 + h > innerHeight - 4) t2 = Math.max(4, innerHeight - h - 4);
      tp.style.left = l + "px"; tp.style.top = t2 + "px";
    };
    el.addEventListener("mouseover", e => show(e, e.clientX, e.clientY));
    el.addEventListener("touchstart", e => { const p = e.touches[0]; if (p) show(e, p.clientX, p.clientY); }, {passive: true});
    // 区域折叠（点区域标题）和「全部 / 未完成 / 已完成」标签：改完 localStorage 立即重画
    el.addEventListener("click", e => {
      const z = e.target.closest && e.target.closest("tr.zg[data-z]");
      const tb = e.target.closest && e.target.closest("[data-xqt]");
      if (z) {
        // 「未完成」记折叠起来的区域；「已完成」默认全部折叠，记的是展开的区域（用户 2026-11-23）
        const key = localStorage.getItem("wowdash-qtab") === "done" ? "wowdash-qopen-done" : "wowdash-qfold";
        const f = new Set(JSON.parse(localStorage.getItem(key) || "[]"));
        const k = decodeURIComponent(z.dataset.z); f.has(k) ? f.delete(k) : f.add(k);
        localStorage.setItem(key, JSON.stringify([...f]));
      } else if (tb) {
        localStorage.setItem("wowdash-qtab", tb.dataset.xqt);
      } else return;
      if (LAST) render(LAST[0], LAST[1]);
    });
  }
  let LAST = null;

  function css() {
    if (document.getElementById("wd-css-quests")) return;
    const s = document.createElement("style"); s.id = "wd-css-quests";
    s.textContent = `
#t-quests{grid-template-columns:repeat(5,minmax(0,1fr));grid-template-rows:minmax(0,1.5fr) minmax(0,1fr);gap:calc(var(--u)*1)}
#t-quests .xq-pt{grid-row:1}
#t-quests .xq-hr{grid-row:2;grid-column:1 / -1;min-height:0}
#t-quests .xq-hr .ecb{flex:1 1 0;min-height:0}
#t-quests .xq-pt .scroll{flex:1 1 0}
.xq-tb{width:100%;border-collapse:collapse;table-layout:fixed;font-size:max(12px,calc(var(--u)*.88))}
.xq-tb th{position:sticky;top:0;z-index:1;background:#1c1710;font-weight:400;color:var(--gold-d);text-align:center;
  padding:calc(var(--u)*.15) calc(var(--u)*.3);border-bottom:1px solid #6b4f1d;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xq-tb th:first-child,.xq-tb td:first-child{text-align:left}
.xq-tb td{padding:calc(var(--u)*.15) calc(var(--u)*.3);border-bottom:1px solid #2e2414;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center}
.xq-tb th.qn{width:24%}
.xq-gone th.rs,.xq-gone td.rs{text-align:left;width:62%}
.xq-gone td.rs{color:#c8b88a}
.xq-time th.tm{width:10%}.xq-time th.qn{width:28%}.xq-time th.zn{width:14%}
.xq-time td:nth-child(3){color:#c8b88a}
.xq-time tr.zg td{cursor:default}
.xq-tb td.ok{color:#1eff00}.xq-tb td.na{color:#4a3f2c}.xq-tb td.pr{color:#e8d3a3}
.xq-tb tr.solo td:first-child{opacity:.7}
.xq-tb td .sh{color:#a4967a;font-size:max(12px,calc(var(--u)*.75));margin-left:calc(var(--u)*.3)}
/* 区域分组标题行、小队当前目标任务（用户 2026-11-23） */
.xq-tb tr.zg td{background:rgba(201,161,74,.06);color:var(--gold);font-weight:700;
  letter-spacing:.04em;padding-top:calc(var(--u)*.4);border-bottom:1px solid #6b4f1d;cursor:pointer;user-select:none}
.xq-tb tr.zg td:first-child{background:linear-gradient(90deg,rgba(201,161,74,.28),rgba(201,161,74,.06))}
.xq-tb tr.zg:hover td{color:#fff}
.xq-tb tr.zg td.zp{position:relative;font-weight:400;color:#e8d3a3;text-align:center;letter-spacing:0;background:rgba(201,161,74,.06)}
.xq-tb tr.zg td.zp i{position:absolute;left:0;bottom:0;height:2px;background:#c9a14a;opacity:.85}
.xq-pm{display:inline-block;width:1.1em;height:1.1em;line-height:1em;text-align:center;font-style:normal;margin-right:calc(var(--u)*.4);
  border:1px solid #8f6a25;border-radius:2px;background:#1a1206;color:#ffd100;font-family:"Menlo",monospace}
.xq-tabs{margin-left:auto;display:flex;gap:calc(var(--u)*.3)}
.xq-tabs button{font:inherit;font-size:max(12px,calc(var(--u)*.85));cursor:pointer;color:#c9a14a;padding:0 calc(var(--u)*.7);height:max(22px,calc(var(--u)*1.8));
  line-height:1;background:linear-gradient(180deg,#3a170b,#1a0c06);border:1px solid #6b4f1d;border-radius:calc(var(--u)*.4)}
.xq-tabs button.on{color:var(--gold);background:linear-gradient(180deg,#7a3216,#3a170b);border-color:#f0cf74}
.xq-tabs button b{font-weight:400;opacity:.8}
.xq-tb tr.zg td .num{color:#a4967a;font-weight:400;margin-left:calc(var(--u)*.5);font-size:max(12px,calc(var(--u)*.75))}
.xq-tb tr.focus td{background:rgba(255,209,0,.09)}
.xq-tb tr.focus td:first-child{box-shadow:inset 3px 0 0 #ffd100}
.xq-fo{color:#ffd100;margin-right:calc(var(--u)*.3);cursor:help}
.xq-tag.fo{color:#1a1206;background:#ffd100;border-color:#ffd100;margin-left:calc(var(--u)*.4)}
.xq-tb td.pr{position:relative}
.xq-tb td.pr i{position:absolute;left:2px;bottom:1px;height:2px;background:#c9a14a;opacity:.8}
.xq-ch{gap:calc(var(--u)*.4)!important}
.xq-ch .ph{flex:none}
.xq-ch .ph h3{flex:none;white-space:nowrap}
.xq-list{flex:1 1 0;display:flex;flex-direction:column;gap:calc(var(--u)*.45);padding-right:calc(var(--u)*.2)}
.xq-q{flex:none;border:1px solid #3a2d14;background:linear-gradient(180deg,rgba(255,255,255,.03),rgba(0,0,0,.25));
  padding:calc(var(--u)*.35) calc(var(--u)*.5);display:flex;flex-direction:column;gap:calc(var(--u)*.2)}
.xq-q.done{border-color:#4c6b1d}.xq-q.fail{border-color:#7a2d2d}
.xq-h{display:flex;align-items:baseline;gap:calc(var(--u)*.4);min-width:0}
.xq-h .tt{flex:1 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:max(12px,calc(var(--u)*1));cursor:help;text-shadow:0 1px 0 #000}
.xq-h .lv{flex:none;font-size:max(12px,calc(var(--u)*.8));color:#a4967a}
.xq-tag{flex:none;font-size:max(12px,calc(var(--u)*.72));padding:0 calc(var(--u)*.3);border:1px solid #6b4f1d;color:#e8c060;border-radius:2px}
.xq-tag.cls{border-color:#3a6fb0;color:#69ccf0}
.xq-tag.ok{border-color:#2f7a1d;color:#1eff00}.xq-tag.bad{border-color:#7a2d2d;color:#ff6b5a}
.xq-ob{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,.9fr);gap:calc(var(--u)*.4);align-items:center;font-size:max(12px,calc(var(--u)*.8))}
.xq-ob>span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#d9cfb4}
.xq-ob.ok>span{color:#1eff00}
.xq-ob .bar{height:calc(var(--u)*1.05)}.xq-ob .bar span{font-size:max(12px,calc(var(--u)*.72))}
.xq-mt{font-size:max(12px,calc(var(--u)*.76));color:#a4967a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xq-mt b{font-weight:400}
.xq-note{font-size:max(12px,calc(var(--u)*.75));color:#7f7258;flex:none}
@media (max-width:900px){
  /* 用户 2026-11-24「手机端看不见每小时交任务的图表」：图表框是 flex:1 1 0，手机上面板高度跟着内容走，没有剩余高度，图表被压成 0 */
  #t-quests .xq-hr{grid-row:auto}
  #t-quests .xq-hr .ecb{flex:none;height:max(220px,calc(var(--u)*22))}
  #t-quests .xq-hr .ph{flex-wrap:wrap} #t-quests .xq-hr .ph h3{white-space:nowrap} #t-quests .xq-hr .ph .sub{white-space:normal}
  #t-quests .xq-pt .scroll{max-height:none!important;overflow-x:auto}
  .xq-tb{font-size:max(12px,calc(var(--u)*1.02));min-width:calc(var(--u)*34)}
  .xq-tb th:first-child{width:36%}
  .xq-tb td:first-child{white-space:normal;line-height:1.2}
  .xq-list{flex:none;max-height:none!important;overflow:visible}
  .xq-h .tt{font-size:max(12px,calc(var(--u)*1.2))}
  .xq-ob{font-size:max(12px,calc(var(--u)*1))}
  .xq-ob .bar{height:calc(var(--u)*1.4)}.xq-ob .bar span{font-size:max(12px,calc(var(--u)*.9))}
  .xq-mt,.xq-note{font-size:max(12px,calc(var(--u)*.95))}
}`;
    document.head.appendChild(s);
  }

  function render(D, el) {
    LAST = [D, el];
    css(); hook(el); TIP = [];
    const h = WD.h, esc = h.esc, X = (D.x || {}).quests;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame" style="grid-column:1/-1"><div class="empty">${esc(X && X.error || t("无任务数据"))}</div></div>`; return; }
    const meta = X.meta || {};
    const C = {}; (X.chars || []).forEach(c => { C[c.n] = c; });
    const parties = (D.parties && D.parties.length ? D.parties.map(p => ({title: p.title, members: p.members}))
      : (X.parties || []).map(p => ({title: p.key, members: p.members})));
    const order = parties.flatMap(p => p.members).filter(n => C[n]);
    (X.chars || []).forEach(c => { if (!order.includes(c.n)) order.push(c.n); });
    const partyOf = {}; parties.forEach(p => p.members.forEach(n => { partyOf[n] = p; }));
    const holders = (qid, mem) => mem.filter(n => C[n] && C[n].q.some(q => q.id === qid));
    const tags = m => {
      if (!m) return "";
      const ty = TYPE[m.ty] || (m.sp > 1 ? "组队" : "");
      const cl = m.cl ? `<span class="xq-tag cls" title="${esc(t("职业任务"))}：${esc(m.cl)}">${esc(t("职业"))}·${esc(m.cl)}</span>` : "";
      return cl + (ty ? `<span class="xq-tag">${esc(t(ty))}${m.sp > 1 ? " " + m.sp : ""}</span>` : "");
    };
    const qtip = (q, c) => {
      const m = meta[q.id] || {};
      const L = [];
      if (q.x) L.push(q.x);
      q.o.forEach(o => L.push([(OBT[o[4]] ? t(OBT[o[4]]) + " · " : "") + o[0], `${o[1]} / ${o[2]}`, o[3] ? "g" : ""]));
      if (m.g && m.g.length) L.push([t("任务给予者"), m.g.join(", ")]);
      if (m.e && m.e.length) L.push([t("交付人"), m.e.join(", "), "y"]);
      if (m.sp > 1) L.push(t("建议人数：{n}", {n: m.sp}));
      return tip(`${q.t} [${q.lv}]`, L, qcol(q.lv, c && c.lvl));
    };

    /* ---- party tables: every quest any member holds; one column per member ---- */
    const ptab = p => {
      const mem = p.members.filter(n => C[n]);
      const ids = [], seen = {};
      mem.forEach(n => C[n].q.forEach(q => { if (!seen[q.id]) { seen[q.id] = q; ids.push(q.id); } }));
      const lead = C[mem[0]] || {};
      // 用户 2026-11-23：按区域分组、组内按任务等级排序，并标出小队当前的目标任务（bot 的 focus）
      const focus = new Set((X.focus || []).map(Number));
      // 区域可以像游戏任务日志一样折叠（点区域标题，记在 localStorage，页面每 10 秒重画时保持）
      const fold0 = new Set(JSON.parse(localStorage.getItem("wowdash-qfold") || "[]"));
      const zoneOf = id => (meta[id] || {}).z || "";
      // 用户 2026-11-23：「已完成」= 已经交掉的任务（bot/quests_done.json），还在任务日志里的（含目标已满、没交的）都在「未完成」
      // 用户 2026-12-13「小队观察的任务日志里多一个 tab，显示放弃的任务」：第三个标签「已放弃」读 D.x.skips（x_skips.py）
      const qtab0 = localStorage.getItem("wowdash-qtab");
      // 用户 2026-12-14「我想看时间倒排序的完成任务的列表」：第四个标签「按时间」，已交任务按交付时间倒序平铺（时间来自 run.log，x_quests.py dt）
      const qtab = qtab0 === "done" || qtab0 === "gone" || qtab0 === "time" ? qtab0 : "todo";
      const gone = (((D.x || {}).skips || {}).rows || []).filter(r => r.active)
        .sort((a, b) => String(b.ts || "").localeCompare(String(a.ts || "")) || (a.level || 0) - (b.level || 0));
      // 「已完成」的区域默认折叠：只有点开过的（wowdash-qopen-done）展开
      const openDone = new Set(JSON.parse(localStorage.getItem("wowdash-qopen-done") || "[]"));
      const fold = {has: z => qtab === "done" ? !openDone.has(z) : fold0.has(z)};
      const DQ = X.dq || {};
      const doneIds = [...new Set(mem.flatMap(n => (C[n].dn || []).concat(Object.keys(C[n].dt || {}).map(Number))))].filter(id => DQ[id]);
      const inLog = ids.map(id => ({id, q: seen[id], hs: holders(id, mem), z: zoneOf(id)}));
      const turned = doneIds.map(id => ({id: +id, q: {id: +id, t: DQ[id].t, lv: DQ[id].lv, o: [], x: ""},
                                       hs: mem.filter(n => (C[n].dn || []).includes(+id) || (C[n].dt || {})[id]), z: DQ[id].z || "", done: true}));
      const all = inLog, nDone = turned.length;
      const rows = (qtab === "done" ? turned : inLog)
        .sort((a, b) => (a.q.lv - b.q.lv) || b.hs.length - a.hs.length || String(a.q.t).localeCompare(b.q.t));
      const groups = [];
      rows.forEach(r => { let g = groups.find(x => x.z === r.z); if (!g) groups.push(g = {z: r.z, rows: []}); g.rows.push(r); });
      // 组的顺序：有目标任务的区域在最前，其余按任务数从多到少（当前所在的区域任务最多），「其他」放最后
      groups.sort((a, b) => (b.rows.some(r => focus.has(r.id)) - a.rows.some(r => focus.has(r.id)))
        || (a.z ? 0 : 1) - (b.z ? 0 : 1) || b.rows.length - a.rows.length || a.rows[0].q.lv - b.rows[0].q.lv);
      const shared = inLog.filter(r => r.hs.length > 1).length;
      const span = Math.max(1, mem.length);
      const row = r => {
        const avg = mem.reduce((s, n) => s + (C[n].lvl || 0), 0) / Math.max(1, mem.length);
        const cells = mem.map(n => {
          if (r.done) return (C[n].dn || []).includes(r.id)
            ? `<td class="ok" ${tip(C[n].name, [r.q.t, t("已交付")], h.CC[C[n].cls])}>✓</td>` : `<td class="na">—</td>`;
          const q = C[n].q.find(x => x.id === r.id);
          if (!q) return `<td class="na">—</td>`;
          if (q.s === "complete") return `<td class="ok" ${tip(C[n].name, [q.t, t("可交付")], h.CC[C[n].cls])}>✓</td>`;
          if (q.s === "failed") return `<td class="na" style="color:#ff6b5a">✗</td>`;
          const have = q.o.reduce((s, o) => s + Math.min(o[1], o[2]), 0), need = q.o.reduce((s, o) => s + o[2], 0);
          const txt = q.o.length ? q.o.map(o => `${o[1]}/${o[2]}`).join(" ") : t("进行");
          const part = need && have > 0;
          return `<td class="pr" style="${part ? "color:#ffd100" : ""}" ${tip(C[n].name, [q.t, ...q.o.map(o => [o[0], `${o[1]} / ${o[2]}`, o[3] ? "g" : ""])], h.CC[C[n].cls])}>` +
            `<span class="num">${esc(txt)}</span></td>`;
        }).join("");
        const fo = focus.has(r.id);
        const dung = ((meta[r.id] || {}).ty === 81) ? esc(t("（地下城）")) : "";
        return `<tr class="${r.hs.length > 1 ? "" : "solo"}${fo ? " focus" : ""}"${fold.has(r.z || "") ? " hidden" : ""}><td>` +
          (fo ? `<span class="xq-fo" ${tip(r.q.t, [t("小队当前的目标任务")])}>★</span>` : "") +
          `<span style="color:${qcol(r.q.lv, avg)};cursor:help" ${qtip(r.q, {lvl: avg})}>${esc(`[${r.q.lv || "?"}]${r.q.t}`)}${dung}</span>` +
          `${r.hs.length > 1 ? `<span class="sh num" ${tip(r.q.t, [t("{h} / {n} 名队员有此任务", {h: r.hs.length, n: mem.length})])}>×${r.hs.length}</span>` : ""}` +
          `${fo ? `<span class="xq-tag fo">${esc(t("当前目标"))}</span>` : ""}</td>` +
          `${cells}</tr>`;
      };
      const zname = z => z ? ((h.ZONE || {})[z] || z) : t("其他");
      const ZP = X.zp || {};
      // data-z 存英文区域名原文（URI 编码）：esc() 在中文界面会把名字翻译成中文，存进折叠记录后和 g.z 对不上（用户 2026-11-23：折叠有 bug）
      const body = groups.map(g => `<tr class="zg${fold.has(g.z) ? " shut" : ""}" data-z="${encodeURIComponent(g.z)}"><td>` +
        `<i class="xq-pm">${fold.has(g.z) ? "+" : "−"}</i>${esc(zname(g.z))}<span class="num">${g.rows.length}</span></td>` +
        // 每个角色这个区域的任务进度：已交 / 攻略里这个角色能接的总数
        mem.map(n => {
          const v = g.z && (ZP[C[n].name] || {})[g.z];
          return v ? `<td class="zp" ${tip(C[n].name, [[zname(g.z), t("已交 {d} / 共 {n} 个任务", {d: v[0], n: v[1]})]], h.CC[C[n].cls])}>` +
            `<span class="num">${v[0]}/${v[1]}</span><i style="width:${v[1] ? Math.round(v[0] * 100 / v[1]) : 0}%"></i></td>` : `<td></td>`;
        }).join("") + `</tr>` +
        g.rows.map(row).join("")).join("");
      const head = `<tr><th class="qn">${esc(t("任务"))}</th>` +
        mem.map(n => `<th style="color:${h.CC[C[n].cls] || "#ccc"}">${h.CIC(C[n].cls)}${esc(short(C[n].name))}</th>`).join("") + `</tr>`;
      return `<div class="pan frame xq-pt" style="grid-column:span ${span}"><div class="ph"><h3 class="title">${esc(t(p.title))}</h3>` +
        `<span class="sub">${esc(t("{n} 个任务 · {s} 个共享", {n: all.length, s: shared}))}</span>` +
        `<span class="xq-tabs">${[["todo", t("未完成"), all.length], ["done", t("已完成"), nDone], ["time", t("按时间"), nDone], ["gone", t("已放弃"), gone.length]]
          .map(([k, lb, n]) => `<button data-xqt="${k}" class="${k === qtab ? "on" : ""}">${esc(lb)} <b class="num">${n}</b></button>`).join("")}</span></div>` +
        `<div class="scroll">${qtab === "gone" ? goneTable(gone) : qtab === "time" ? timeTable(turned, mem)
          : rows.length ? `<table class="xq-tb">${head}${body}</table>` : `<div class="empty">${esc(t("任务日志为空"))}</div>`}</div></div>`;
    };
    // 「已放弃」：主动放弃 / 跳过的任务，列原因和时间（数据同「放弃与跳过」页）
    const goneTable = g => {
      if (!g.length) return `<div class="empty">${esc(t("没有放弃的任务"))}</div>`;
      return `<table class="xq-tb xq-gone"><tr><th class="qn">${esc(t("任务"))}</th><th class="rs">${esc(t("放弃原因"))}</th>` +
        `<th>${esc(t("时间"))}</th></tr>` +
        g.map(r => `<tr><td><span style="color:#9d9d9d" ${tip(r.title, [r.src || ""])}>${esc(`[${r.level || "?"}]${r.title}`)}</span></td>` +
          `<td class="rs" ${tip(r.title, [r.reason || ""])}>${esc(r.reason || "")}</td>` +
          `<td class="num">${esc(String(r.ts || "").slice(5, 16))}</td></tr>`).join("") + `</table>`;
    };

    // 「按时间」：已交任务按最后一次交付时间倒序平铺；每人一列显示自己交付的时刻，没有时间记录的（run.log 之前交的）排最后
    const timeTable = (turned, mem) => {
      if (!turned.length) return `<div class="empty">${esc(t("还没有交过任务"))}</div>`;
      const at = (n, id) => ((C[n].dt || {})[id] || [])[0] || "";
      const rows = turned.map(r => {
        const ts = mem.map(n => at(n, r.id)).filter(Boolean).sort();
        const xp = Math.max(0, ...mem.map(n => ((C[n].dt || {})[r.id] || [])[1] || 0));
        return {...r, last: ts[ts.length - 1] || "", xp};
      }).sort((a, b) => (b.last || "").localeCompare(a.last || "") || a.q.lv - b.q.lv);
      const avg = mem.reduce((s, n) => s + (C[n].lvl || 0), 0) / Math.max(1, mem.length);
      const zname = z => z ? ((h.ZONE || {})[z] || z) : t("其他");
      let day = "";
      const body = rows.map(r => {
        const d = r.last ? r.last.slice(0, 10) : t("时间未知");
        const sep = d !== day ? `<tr class="zg"><td colspan="${mem.length + 4}">${esc(d)}</td></tr>` : "";
        day = d;
        const cells = mem.map(n => {
          const s = at(n, r.id);
          if (s) return `<td class="ok num" ${tip(C[n].name, [r.q.t, [t("交付时间"), s]], h.CC[C[n].cls])}>${esc(s.slice(11, 16))}</td>`;
          return (C[n].dn || []).includes(r.id) ? `<td class="ok">✓</td>` : `<td class="na">—</td>`;
        }).join("");
        return sep + `<tr><td class="num">${esc(r.last ? r.last.slice(5, 16) : "—")}</td>` +
          `<td><span style="color:${qcol(r.q.lv, avg)}">${esc(`[${r.q.lv || "?"}]${r.q.t}`)}</span></td>` +
          `<td>${esc(zname(r.z))}</td>${cells}<td class="num">${r.xp ? r.xp.toLocaleString() : ""}</td></tr>`;
      }).join("");
      return `<table class="xq-tb xq-time"><tr><th class="tm">${esc(t("时间"))}</th><th class="qn">${esc(t("任务"))}</th><th class="zn">${esc(t("区域"))}</th>` +
        mem.map(n => `<th style="color:${h.CC[C[n].cls] || "#ccc"}">${h.CIC(C[n].cls)}${esc(short(C[n].name))}</th>`).join("") +
        `<th>${esc(t("经验"))}</th></tr>${body}</table>`;
    };

    /* ---- one panel per character: the full quest log ---- */
    const cpan = n => {
      const c = C[n], col = h.CC[c.cls] || "#ccc", p = partyOf[n];
      const mates = p ? p.members.filter(m => m !== n && C[m]) : [];
      const ready = c.q.filter(q => q.s === "complete").length;
      const items = c.q.slice().sort((a, b) => (a.s === "complete") - (b.s === "complete") || a.lv - b.lv).map(q => {
        const m = meta[q.id] || {};
        const sh = mates.filter(m2 => C[m2].q.some(x => x.id === q.id));
        const st = q.s === "complete" ? `<span class="xq-tag ok">${esc(t("可交付"))}</span>`
          : q.s === "failed" ? `<span class="xq-tag bad">${esc(t("失败"))}</span>` : "";
        const obs = q.o.map(o => {
          const pct = o[2] ? Math.min(100, o[1] / o[2] * 100) : 0;
          return `<div class="xq-ob ${o[3] ? "ok" : ""}"><span>${esc(o[0])}</span>` +
            h.bar(o[3] ? 100 : pct, o[3] ? "#1fd61f" : "#c9a14a", o[3] ? "#0b7a0b" : "#6b4f1d", `${o[1]} / ${o[2]}`) + `</div>`;
        }).join("");
        const who = sh.length ? `<div class="xq-mt">${esc(t("同队："))}${sh.map(m2 => `<b style="color:${h.CC[C[m2].cls] || "#ccc"}">${esc(C[m2].name)}</b>`).join(", ")}</div>` : "";
        const turn = q.s === "complete" && m.e && m.e.length ? `<div class="xq-mt" style="color:#e8c060">${esc(t("交付：{n}", {n: m.e.join(", ")}))}</div>` : "";
        return `<div class="xq-q ${q.s === "complete" ? "done" : q.s === "failed" ? "fail" : ""}">` +
          `<div class="xq-h"><span class="tt" style="color:${qcol(q.lv, c.lvl)}" ${qtip(q, c)}>${esc(q.t)}</span>${tags(m)}${st}<span class="lv num">[${q.lv || "?"}]</span></div>` +
          obs + turn + who + `</div>`;
      }).join("");
      const body = !c.ok && !c.q.length ? `<div class="empty">${esc(t("离线"))}</div>`
        : items || `<div class="empty">${esc(t("任务日志为空"))}</div>`;
      return `<div class="pan frame xq-ch" style="--c:${col}"><div class="ph"><h3 style="color:${col}">${h.CIC(c.cls)}${esc(c.name)}</h3>` +
        `<span class="sub">Lv ${c.lvl} · ${c.done != null ? `<b style="color:#1fd61f">${esc(t("已完成 {d}", {d: c.done}))}</b> · ` : ""}${esc(t("{n} 个任务 · {c} 个可交付", {n: c.q.length, c: ready}))}</span></div>` +
        `<div class="xq-list scroll">${body}</div></div>`;
    };

    el.innerHTML = parties.map(ptab).join("") + hourPan(X.hourly, esc);   // 用户 2026-11-23：去掉每人任务卡片；下面放每小时交任务 / 任务经验
    const last = el.querySelector(".xq-pt:last-of-type") || el.lastElementChild;
    if (last) last.insertAdjacentHTML("beforeend", `<div class="xq-note">${esc(t("颜色表示任务难度（相对角色等级）"))} · ${esc(t("任务进度每分钟更新（quest_log，只读）"))}</div>`);
    requestAnimationFrame(() => drawHour(el, X.hourly, C));
  }

  /* ---- 每小时交任务数（柱）和任务经验（平滑曲线），最近 24 小时，北京时间 ---- */
  function hourPan(Hd, esc) {
    const sub = Hd && !Hd.error ? t("最近 24 小时：交任务 {n} 次，任务经验 {x}", {n: Hd.total_n, x: (Hd.total_xp || 0).toLocaleString()}) : (Hd && Hd.error) || "";
    return `<div class="pan frame xq-hr"><div class="ph"><h3 class="title">${esc(t("每小时交任务"))}</h3><span class="sub">${esc(sub)}</span></div><div class="ecb"></div></div>`;
  }
  function drawHour(el, Hd, C) {
    const box = el.querySelector(".xq-hr .ecb");
    if (!box || !Hd || Hd.error || !box.clientWidth) return;
    if (typeof echarts === "undefined") { box.innerHTML = `<div class="empty">${WD.h.esc(t("图表库没有加载"))}</div>`; return; }
    const h = WD.h, esc = h.esc;
    const hm = s => new Date(s * 1000).toLocaleTimeString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, hour: "2-digit", minute: "2-digit"});
    const cats = Hd.bins.map(b => hm(b.t));
    const fs = Math.max(11, Math.min(13, box.clientWidth / 90));
    const name = a => { const c = Object.values(C).find(x => x.n == a || String(x.n) === String(a)); return c ? c.name : "a" + a; };
    h.ecInit(box).setOption({
      animation: false, backgroundColor: "rgba(0,0,0,.35)",
      legend: {top: 2, right: 8, textStyle: {color: "#d9cfb4", fontSize: fs}, itemWidth: 12, itemHeight: 8},
      grid: {left: 8, right: 10, top: fs * 2.4, bottom: 4, containLabel: true, show: true, borderColor: "#6b4f1d", backgroundColor: "transparent"},
      tooltip: {trigger: "axis", confine: true, backgroundColor: "rgba(8,6,2,.95)", borderColor: "#6b4f1d", textStyle: {color: "#e9dfc7", fontSize: 12},
        formatter: ps => {
          const b = Hd.bins[ps[0].dataIndex];
          const by = Object.entries(b.by || {}).map(([a, v]) => `<div style="display:flex;justify-content:space-between;gap:1.5em"><span>${esc(name(a))}</span><b>${v[0]} · ${v[1].toLocaleString()}</b></div>`).join("");
          return `<div style="color:#a4967a">${esc(cats[ps[0].dataIndex])}–${esc(hm(b.t + 3600))}</div>` +
            `<div>${esc(t("交任务"))} <b>${b.n}</b> · ${esc(t("任务经验"))} <b>${b.xp.toLocaleString()}</b></div>` + by;
        }},
      xAxis: {type: "category", data: cats, axisLabel: {...h.ecAxisFont(fs), hideOverlap: true}, axisLine: {lineStyle: {color: "#6b4f1d"}}, axisTick: {show: false}},
      yAxis: [
        {type: "value", minInterval: 1, axisLabel: h.ecAxisFont(fs), splitLine: {lineStyle: {color: "#3a2d14", type: [2, 3]}}},
        {type: "value", axisLabel: {...h.ecAxisFont(fs), formatter: v => v >= 1000 ? (v / 1000) + "k" : v}, splitLine: {show: false}}],
      series: [
        {name: t("交任务次数"), type: "bar", data: Hd.bins.map(b => b.n), barMaxWidth: 26, itemStyle: {color: "#c9a14a"}},
        {name: t("任务经验"), type: "line", yAxisIndex: 1, smooth: .35, showSymbol: false, data: Hd.bins.map(b => b.xp),
         lineStyle: {width: 2, color: "#69ccf0"}, itemStyle: {color: "#69ccf0"}, areaStyle: {color: "rgba(105,204,240,.12)"}}]
    }, {notMerge: true});
  }

  let lastHD = null;
  WD.tab({id: "quests", zh: "任务", order: 45, render: (D, el) => { lastHD = D; render(D, el); },
          draw: (D, el) => { const X = (D.x || {}).quests || {}; const C = {}; (X.chars || []).forEach(c => { C[c.n] = c; }); drawHour(el, X.hourly, C); }});
})();
