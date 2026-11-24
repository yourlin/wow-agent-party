/* 经验 OKR tab（用户 2026-11-24「把经验增长作为 OKR」「团队经验获取效率优先」）：目标、三个 KR、现在用的打法和原因、
   各打法（编成 × 做任务 / 刷怪）的效率比较、最近几段的记录。Data: D.x.okr from dashboard/x_okr.py（bot/okr.json）。 */
WD.add({
  "经验 OKR": "XP OKR", "目标": "Objective", "团队经验获取效率最大化：全队每小时经验越多越好，升级最快":
    "Maximise the team's XP per hour: level up as fast as possible",
  "当前打法": "Current play", "原因": "Why", "打法比较": "Plays compared", "打法": "Play", "效率": "Rate",
  "实测": "measured", "估计": "estimate", "人·小时": "char-hours", "最近各段": "Recent segments",
  "开始": "Start", "结束": "End", "时长": "Length", "近 3 小时每人每小时击杀当量": "Kill-equivalents per character-hour (3 h)",
  "按近 3 小时速度升到下一级": "Time to next level at the 3 h pace", "近 3 小时任务经验占比": "Quest XP share (3 h)",
  "目标 {t} · 基线 {b}": "target {t} · baseline {b}", "全队 {x} 经验 / 小时": "team {x} XP / h", "角色": "Character",
  "等级": "Level", "还差": "Needed", "经验 / 小时": "XP / h", "小时": "hours", "任务 {q} / 全队 {t}": "quests {q} / team {t}",
  "暂无数据": "No data yet", "本段": "This segment", "从 {t} 起": "since {t}",
  "全队 5 人 · 做任务": "Party of 5 · questing", "全队 5 人 · 刷怪": "Party of 5 · grinding",
  "3 人 + 2 人两队 · 做任务": "3 + 2 parties · questing", "3 人 + 2 人两队 · 刷怪": "3 + 2 parties · grinding",
  "击杀当量 = 经验 ÷ 同级怪的单杀经验（45 + 5 × 等级），不同等级的时段可以直接比。每段至少 60 分钟，按估计效率最高的打法跑；没试够 3 人·小时的打法按这个编成历史效率 ×1.1 估计，所以会被试一段。有用户指令（orders.json）时不切换。":
    "Kill-equivalent = XP ÷ the XP of one same-level kill (45 + 5 × level), so periods at different levels compare directly. Each segment runs ≥ 60 min with the play of the highest estimated rate; a play with < 3 char-hours of data is estimated at its formation's historical rate × 1.1, so it gets tried. No switching while orders.json has user orders.",
});
(function () {
  const H = () => WD.h;
  const css = `
#t-okr{grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-content:start;gap:calc(var(--u)*.7)}
#t-okr .pan{gap:calc(var(--u)*.5);min-width:0}
#t-okr .wide{grid-column:1/-1}
#t-okr .obj{font-size:max(15px,calc(var(--u)*1.45));color:var(--gold)}
#t-okr .play{display:flex;flex-wrap:wrap;align-items:baseline;gap:calc(var(--u)*.5) calc(var(--u)*1)}
#t-okr .play b{font-size:max(15px,calc(var(--u)*1.4));color:#fff}
#t-okr .why{color:#d8c9a3}
#t-okr .act{color:#ffb000}
#t-okr .kr{display:flex;flex-direction:column;gap:calc(var(--u)*.3)}
#t-okr .kr .v{font-size:max(18px,calc(var(--u)*2));color:#fff;font-family:Menlo,Consolas,monospace}
#t-okr .kr small{color:#a39477}
#t-okr .barx{position:relative;height:calc(var(--u)*1.2);min-height:12px;background:#0b0906;border:1px solid #4a3c25}
#t-okr .barx i{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(#3fbf3f,#167316)}
#t-okr .barx em{position:absolute;top:-2px;bottom:-2px;width:2px;background:#ffd100}
#t-okr table{width:100%;border-collapse:collapse;font-size:max(12px,calc(var(--u)*1.0))}
#t-okr th,#t-okr td{padding:calc(var(--u)*.3) calc(var(--u)*.5);border-bottom:1px solid #2e2414;text-align:left;white-space:nowrap}
#t-okr th{color:var(--gold-d);font-weight:normal;background:#16110b}
#t-okr td.n,#t-okr th.n{text-align:right;font-family:Menlo,Consolas,monospace}
#t-okr tr.cur td{background:rgba(255,209,0,.08)}
#t-okr tr.cur td:first-child{color:var(--gold)}
#t-okr .est{color:#a39477}
#t-okr .note{color:#7f7258;font-size:max(12px,calc(var(--u)*.9));white-space:normal}
@media (max-width: 900px){ #t-okr{grid-template-columns:minmax(0,1fr)} }`;
  if (!document.getElementById("wd-css-okr")) {
    const s = document.createElement("style"); s.id = "wd-css-okr"; s.textContent = css; document.head.appendChild(s);
  }
  const f1 = v => v == null ? "—" : Number(v).toFixed(1);
  const hm = s => { const m = Math.round(s / 60); return m >= 60 ? `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}` : `${m}m`; };
  const bj = ts => new Date(ts * 1000).toLocaleString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false, month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit"});
  function render(D, el) {
    const X = (D.x || {}).okr, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame wide"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    const [k1, k2, k3] = X.krs || [];
    const pct = v => Math.max(0, Math.min(100, v));
    const top = Math.max(k1.target || 0, k1.value || 0) * 1.15 || 1;
    const head = `<div class="pan frame wide"><div class="ph"><h3 class="title">${esc(t("经验 OKR"))}</h3><span class="sub">${esc(X.t || "")}</span></div>
      <div class="obj">${esc(t("目标"))}：${esc(t(X.objective))}</div>
      <div class="play"><span>${esc(t("当前打法"))}</span><b>${esc(t(X.label))}</b>
        <span class="why">${esc(t("原因"))}：${esc(X.why || "")}</span>${X.action ? `<span class="act">${esc(X.action)}</span>` : ""}</div>
      ${X.segment ? `<div class="why">${esc(t("本段"))} · ${esc(t("从 {t} 起", {t: X.segment.since}))} · ${f1(X.segment.rate)} · ${f1(X.segment.char_hours)} ${esc(t("人·小时"))}</div>` : ""}</div>`;
    const kr1 = `<div class="pan frame kr"><div class="ph"><h3 class="title">KR1</h3><span class="sub">${esc(t(k1.name))}</span></div>
      <div class="v">${f1(k1.value)}</div>
      <div class="barx"><i style="width:${pct((k1.value || 0) / top * 100)}%"></i>${k1.target ? `<em style="left:${pct(k1.target / top * 100)}%"></em>` : ""}</div>
      <small>${esc(t("目标 {t} · 基线 {b}", {t: f1(k1.target), b: f1(k1.baseline)}))} · ${esc(t("全队 {x} 经验 / 小时", {x: (k1.xp_h_team || 0).toLocaleString("en-US")}))}</small></div>`;
    const kr3 = `<div class="pan frame kr"><div class="ph"><h3 class="title">KR3</h3><span class="sub">${esc(t(k3.name))}</span></div>
      <div class="v">${k3.share == null ? "—" : Math.round(k3.share * 100) + "%"}</div>
      <div class="barx"><i style="width:${pct((k3.share || 0) * 100)}%"></i></div>
      <small>${esc(t("任务 {q} / 全队 {t}", {q: (k3.quest_xp || 0).toLocaleString("en-US"), t: (k3.team_xp || 0).toLocaleString("en-US")}))}</small></div>`;
    const ch = Object.entries(k2.chars || {}).sort((a, b) => (a[1].hours ?? 1e9) - (b[1].hours ?? 1e9));
    const kr2 = `<div class="pan frame wide"><div class="ph"><h3 class="title">KR2</h3><span class="sub">${esc(t(k2.name))}</span></div>
      <table><thead><tr><th>${esc(t("角色"))}</th><th class="n">${esc(t("等级"))}</th><th class="n">${esc(t("还差"))}</th><th class="n">${esc(t("经验 / 小时"))}</th><th class="n">${esc(t("小时"))}</th></tr></thead><tbody>` +
      ch.map(([n, v]) => `<tr><td>${esc(n)}</td><td class="n">${v.level}</td><td class="n">${(v.need || 0).toLocaleString("en-US")}</td>` +
        `<td class="n">${(v.xp_h || 0).toLocaleString("en-US")}</td><td class="n">${v.hours == null ? "—" : v.hours}</td></tr>`).join("") + `</tbody></table></div>`;
    const cur = `${X.formation}|${X.activity}`;
    const arms = `<div class="pan frame wide"><div class="ph"><h3 class="title">${esc(t("打法比较"))}</h3></div>
      <table><thead><tr><th>${esc(t("打法"))}</th><th class="n">${esc(t("效率"))}</th><th class="n">${esc(t("实测"))}</th><th class="n">${esc(t("人·小时"))}</th></tr></thead><tbody>` +
      (X.arms || []).map(a => `<tr class="${`${a.formation}|${a.activity}` === cur ? "cur" : ""}"><td>${esc(t(a.label))}</td>` +
        `<td class="n${a.estimated ? " est" : ""}">${f1(a.rate)}${a.estimated ? ` (${esc(t("估计"))})` : ""}</td>` +
        `<td class="n">${f1(a.measured)}</td><td class="n">${f1(a.char_hours)}</td></tr>`).join("") + `</tbody></table>` +
      `<div class="note">${esc(t("击杀当量 = 经验 ÷ 同级怪的单杀经验（45 + 5 × 等级），不同等级的时段可以直接比。每段至少 60 分钟，按估计效率最高的打法跑；没试够 3 人·小时的打法按这个编成历史效率 ×1.1 估计，所以会被试一段。有用户指令（orders.json）时不切换。"))}</div></div>`;
    const segs = (X.segments || []).slice().reverse();
    const seg = `<div class="pan frame wide"><div class="ph"><h3 class="title">${esc(t("最近各段"))}</h3></div>` + (segs.length
      ? `<table><thead><tr><th>${esc(t("开始"))}</th><th class="n">${esc(t("时长"))}</th><th>${esc(t("打法"))}</th><th class="n">${esc(t("效率"))}</th><th class="n">${esc(t("人·小时"))}</th></tr></thead><tbody>` +
        segs.map(s => `<tr><td>${esc(bj(s.t0))}</td><td class="n">${hm(s.t1 - s.t0)}</td><td>${esc(t(`${s.formation === "5" ? "全队 5 人" : "3 人 + 2 人两队"} · ${s.activity === "quest" ? "做任务" : "刷怪"}`))}</td>` +
          `<td class="n">${f1(s.h ? s.keq / s.h : null)}</td><td class="n">${f1(s.h)}</td></tr>`).join("") + `</tbody></table>`
      : `<div class="empty">${esc(t("暂无数据"))}</div>`) + `</div>`;
    el.innerHTML = head + kr1 + kr3 + kr2 + arms + seg;
  }
  WD.tab({id: "okr", zh: "经验 OKR", order: 27, render});
})();
