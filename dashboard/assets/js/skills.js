/* 技能释放 tab: per character, what was cast in fights and why, how often it only auto-attacked while a skill was
   ready, and the server's cast failures. Data: D.x.skills from dashboard/x_skills.py (bot/combat_decisions.jsonl + run.log). */
WD.add({
  "技能释放": "Skills", "战斗中的技能释放（Decider 收集的出手记录）": "Skill use in fights (Decider tick records)",
  "最近 1 小时": "Last hour", "最近 6 小时": "Last 6 hours", "最近 12 小时": "Last 12 hours", "最近 24 小时": "Last 24 hours", "今天": "Today",
  "战斗": "Fights", "出手": "Casts", "每场出手": "Casts / fight", "能放没放": "Idle with skill ready",
  "成功/分": "OK / min", "失败/分": "Failed / min",
  "战斗中每分钟成功释放的技能 / 法术次数（出手 − 服务器回报的失败，不含平砍）": "Successful casts per minute in combat (casts minus server-reported failures; auto-attack not counted)",
  "战斗中每分钟施法失败次数（服务器回报的 cast failed）": "Failed casts per minute in combat (server-reported cast failed)",
  "进战延迟": "Join delay", "中位": "Median", "没跟上": "Missed", "最先": "First in",
  "50 码内的队友先进入战斗后，自己隔了多久才进入战斗。中位 / P90 只算跟上了的场次；没跟上 = 队友这场打完了自己都没进战；最先 = 自己是 50 码内最早进战的":
    "How long after the first teammate within 50 yd entered combat this character joined. Median / P90 count joined fights only; Missed = the teammate's fight ended before this character joined; First in = this character was the first within 50 yd",
  "平均资源": "Avg resource", "技能（按原因）": "Skills (by reason)", "施法失败": "Cast failures", "暂无数据": "No data yet",
  "技能循环": "Rotation", "治疗": "Heal", "控制": "CC", "打断": "Interrupt", "嘲讽": "Taunt", "开战": "Opener", "增益": "Buff", "其他": "Other",
  "数据从 {t} 起": "Data since {t}",
  "说明：数据来自 bot/combat_decisions.jsonl，战斗中约每秒一条，记下当时每个技能能不能放（冷却好、资源够）和这一秒实际放了什么。「能放没放」= 有伤害技能冷却好、资源够，这一秒却只在平砍的秒数占比（射程、站位等 bot 另外判断的条件不在里面，所以不全是问题）。施法失败来自 run.log 里服务器回报的 cast failed。":
    "Note: from bot/combat_decisions.jsonl, about one record per second in a fight: whether each skill was castable (off cooldown, enough resource) and what was actually cast. “Idle with skill ready” = seconds where a damage skill was ready and affordable but nothing was cast (range, positioning and other checks the bot does are not included, so not all of it is a problem). Cast failures are the server's “cast failed” events in run.log.",
});
(function () {
  const H = () => WD.h;
  let lastD = null, win = (() => { try { return localStorage.getItem("wd-sk-win") || "6h"; } catch (e) { return "6h"; } })();
  const WIN = {"1h": "最近 1 小时", "6h": "最近 6 小时", "12h": "最近 12 小时", "24h": "最近 24 小时", today: "今天"};
  const WHY = {rotation: ["技能循环", "#ffd100"], heal: ["治疗", "#3ce13f"], cc: ["控制", "#c9b6ff"], interrupt: ["打断", "#5bc0de"],
               taunt: ["嘲讽", "#f0ad4e"], fight: ["开战", "#d9534f"], buff: ["增益", "#69ccf0"]};
  const CC = {warrior: "#C79C6E", paladin: "#F58CBA", rogue: "#FFF569", priest: "#FFFFFF", mage: "#69CCF0"};
  const css = `
#t-skills{grid-template-columns:minmax(0,1fr);grid-template-rows:auto;align-content:start}
#t-skills .pan{gap:calc(var(--u)*.5)}
#t-skills .ph{flex-wrap:wrap;row-gap:calc(var(--u)*.3)}
#t-skills .rng{display:flex;gap:calc(var(--u)*.35);margin-left:auto}
#t-skills .rng button{background:linear-gradient(#2a1d0c,#120b04);border:1px solid var(--gold-dd);border-radius:3px;color:#d9cfb4;font:inherit;
  font-size:max(12px,calc(var(--u)*.95));padding:calc(var(--u)*.2) calc(var(--u)*.7);cursor:pointer}
#t-skills .rng button.sel{color:var(--gold);border-color:var(--gold)}
#t-skills .sgrid{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:calc(var(--u)*.6)}
#t-skills .sc{border:1px solid #3a2d14;border-left:3px solid var(--c);background:rgba(0,0,0,.25);padding:calc(var(--u)*.5) calc(var(--u)*.6);
  display:flex;flex-direction:column;gap:calc(var(--u)*.4);min-width:0}
#t-skills .sc h4{margin:0;font-weight:normal;color:var(--c);font-size:max(14px,calc(var(--u)*1.45))}
#t-skills .kv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:calc(var(--u)*.3) calc(var(--u)*.6)}   /* 用户 2026-11-24：6 项挤一行标签被截成「每场…」，改 3 列 2 行 */
#t-skills .kv div{display:flex;flex-direction:column;min-width:0} #t-skills .kv small{color:var(--gold-d);font-size:max(12px,calc(var(--u)*1.0));line-height:1.35;height:1.35em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#t-skills .kv b{font-weight:normal;font-size:max(15px,calc(var(--u)*1.6));line-height:1.2}
#t-skills .bad{color:#ff5a4a} #t-skills .ok{color:#3ce13f} #t-skills .warn{color:#ffb020}
#t-skills .skb{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(2em,1fr) 2.4em;align-items:center;gap:.4em;font-size:max(13px,calc(var(--u)*1.12))}
#t-skills .skb .sktr{display:flex;height:calc(var(--u)*.8);background:#000;box-shadow:0 0 0 1px #3a2d14;border-radius:2px;overflow:hidden}
#t-skills .skb .sktr i{display:block;height:100%}
#t-skills .skb span:first-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#t-skills .skb em{font-style:normal;text-align:right;color:#d9cfb4}
#t-skills .sub2{color:var(--gold-d);font-size:max(12px,calc(var(--u)*1.02));margin-top:calc(var(--u)*.2)}
#t-skills .legend{display:flex;flex-wrap:wrap;gap:calc(var(--u)*.3) calc(var(--u)*.9);color:#a4967a;font-size:max(12px,calc(var(--u)*1.05))}
#t-skills .legend b{display:inline-block;width:.8em;height:.8em;border-radius:2px;margin-right:.3em;vertical-align:-.05em}
#t-skills .note{color:#a4967a;font-size:max(12px,calc(var(--u)*1.02));line-height:1.45}
@media (max-width: 900px){ #t-skills .sgrid{grid-auto-flow:row;grid-template-columns:minmax(0,1fr)} #t-skills .rng{margin-left:0;flex:0 0 100%} #t-skills .rng button{flex:1} #t-skills .kv{grid-template-columns:repeat(2,1fr)} }`;
  if (!document.getElementById("wd-css-skills")) {
    const s = document.createElement("style"); s.id = "wd-css-skills"; s.textContent = css; document.head.appendChild(s);
  }
  // 用户 2026-11-21：进战延迟——50 码内的队友先进战后，自己隔多久才进战（bot/joinlag.py）
  function joinRow(j) {
    const esc = H().esc;
    if (!j || (!j.n && !j.first)) return `<div class="sub2">${esc(t("进战延迟"))}</div><div class="dim">${esc(t("暂无数据"))}</div>`;
    const cls = v => v == null ? "" : v >= 4 ? "bad" : v >= 2 ? "warn" : "ok";
    const tip = esc(t("50 码内的队友先进入战斗后，自己隔了多久才进入战斗。中位 / P90 只算跟上了的场次；没跟上 = 队友这场打完了自己都没进战；最先 = 自己是 50 码内最早进战的"));
    return `<div class="sub2" title="${tip}">${esc(t("进战延迟"))}</div>
      <div class="kv" title="${tip}"><div><small>${esc(t("中位"))}</small><b class="num ${cls(j.med)}">${j.med ?? "—"}${j.med != null ? "s" : ""}</b></div>
        <div><small>P90</small><b class="num ${cls(j.p90)}">${j.p90 ?? "—"}${j.p90 != null ? "s" : ""}</b></div>
        <div><small>${esc(t("没跟上"))}</small><b class="num ${j.missed ? "bad" : ""}">${j.missed}/${j.n}</b></div>
        <div><small>${esc(t("最先"))}</small><b class="num">${j.first}</b></div></div>`;
  }
  function card(nm, c) {
    const esc = H().esc;
    const max = Math.max(1, ...c.spells.map(s => s[1]));
    const bars = c.spells.map(([sp, n, why]) => {
      const segs = Object.entries(why).map(([w, k]) => `<i style="width:${k / max * 100}%;background:${(WHY[w] || ["", "#8a8a8a"])[1]}"></i>`).join("");
      return `<div class="skb"><span>${esc(sp)}</span><span class="sktr">${segs}</span><em class="num">${n}</em></div>`;
    }).join("") || `<div class="dim">${esc(t("暂无数据"))}</div>`;
    const fmax = Math.max(1, ...Object.values(c.fails || {}));
    const fails = Object.entries(c.fails || {}).map(([r, n]) =>
      `<div class="skb"><span title="${esc(r)}">${esc(r)}</span><span class="sktr"><i style="width:${n / fmax * 100}%;background:#d9534f"></i></span><em class="num">${n}</em></div>`).join("");
    const idleCls = c.idle_pct >= 60 ? "bad" : c.idle_pct >= 35 ? "warn" : "ok";
    const pfCls = c.per_fight < 1 ? "bad" : "";
    return `<div class="sc" style="--c:${CC[c.cls] || "#ccc"}"><h4>${esc(nm)}</h4>
      <div class="kv"><div><small>${esc(t("战斗"))}</small><b class="num">${c.fights}</b></div>
        <div><small>${esc(t("出手"))}</small><b class="num">${c.casts}</b></div>
        <div><small>${esc(t("每场出手"))}</small><b class="num ${pfCls}">${c.per_fight}</b></div>
        <div title="${esc(t("战斗中每分钟成功释放的技能 / 法术次数（出手 − 服务器回报的失败，不含平砍）"))}"><small>${esc(t("成功/分"))}</small><b class="num ok">${c.ok_pm ?? "—"}</b></div>
        <div title="${esc(t("战斗中每分钟施法失败次数（服务器回报的 cast failed）"))}"><small>${esc(t("失败/分"))}</small><b class="num ${c.fail_pm >= 2 ? "bad" : c.fail_pm >= 0.5 ? "warn" : ""}">${c.fail_pm ?? "—"}</b></div>
        <div><small>${esc(t("能放没放"))}</small><b class="num ${idleCls}">${c.idle_pct}%</b></div></div>
      <div class="sub2">${esc(t("技能（按原因）"))} · ${esc(t("平均资源"))} ${c.avg_power ?? "—"} ${esc(c.ptype || "")}</div>${bars}
      ${joinRow(c.join)}
      ${fails ? `<div class="sub2">${esc(t("施法失败"))}</div>${fails}` : ""}</div>`;
  }
  function render(D, el) {
    lastD = D;
    const X = (D.x || {}).skills, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    const W = X.windows[win] || {};
    const order = ["Linyeshone", "Linyeshthree", "Linyeshfour", "Linyeshtwo", "Linyeshfive"].filter(n => W[n]);
    el.innerHTML = `<div class="pan frame"><div class="ph"><h3 class="title">${esc(t("战斗中的技能释放（Decider 收集的出手记录）"))}</h3>
      <span class="sub">${X.first ? esc(t("数据从 {t} 起", {t: X.first})) : ""}</span>
      <span class="rng">${Object.entries(WIN).map(([k, v]) => `<button data-w="${k}" class="${k === win ? "sel" : ""}">${esc(t(v))}</button>`).join("")}</span></div>
      <div class="legend">${Object.values(WHY).map(([k, c]) => `<span><b style="background:${c}"></b>${esc(t(k))}</span>`).join("")}</div>
      <div class="sgrid">${order.map(n => card(n, W[n])).join("") || `<div class="empty">${esc(t("暂无数据"))}</div>`}</div>
      <div class="note">${esc(t("说明：数据来自 bot/combat_decisions.jsonl，战斗中约每秒一条，记下当时每个技能能不能放（冷却好、资源够）和这一秒实际放了什么。「能放没放」= 有伤害技能冷却好、资源够，这一秒却只在平砍的秒数占比（射程、站位等 bot 另外判断的条件不在里面，所以不全是问题）。施法失败来自 run.log 里服务器回报的 cast failed。"))}</div></div>`;
    el.querySelectorAll(".rng button[data-w]").forEach(bt => bt.onclick = () => {
      win = bt.dataset.w; try { localStorage.setItem("wd-sk-win", win); } catch (e) {}
      render(lastD, el);
    });
  }
  WD.tab({id: "skills", zh: "技能释放", order: 72, render});
})();
