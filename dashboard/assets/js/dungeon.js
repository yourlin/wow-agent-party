/* 副本 tab（用户 2026-11-24「Atlas：规划副本」）：副本准备度（等级段 / 副本任务 / 装等）、进度（首领）和死亡。
   Data: D.x.dungeon from dashboard/x_dungeon.py（guide/data/dungeons.json = Atlas 1.12 + classic.db）。 */
WD.add({
  "副本": "Dungeons", "副本准备度": "Dungeon readiness", "推荐等级": "Level range", "队伍等级": "Party level",
  "在等级段内": "In range", "最低 {a} · 平均 {b}": "min {a} · avg {b}", "副本任务": "Dungeon quests", "角色": "Character",
  "装等": "iLvl", "首领进度": "Bosses", "可选": "optional", "死亡": "Deaths", "正在打": "In progress",
  "已交": "Turned in", "已完成": "Complete", "已接": "Accepted", "可接": "Available", "缺前置": "Needs prior quest",
  "等级不够": "Level too low", "发布者": "Giver", "人数": "Players", "入口": "Entrance", "暂无数据": "No data yet",
  "资料：Atlas 1.12 首领顺序 + 服务器数据库坐标（guide/data/dungeons.json）": "Data: Atlas 1.12 boss order + server DB coordinates (guide/data/dungeons.json)",
  "掉落（每次击杀的概率）": "Drops (chance per kill)",
});
(function () {
  const H = () => WD.h;
  const css = `
#t-dungeon{grid-template-columns:minmax(0,1fr);align-content:start;gap:calc(var(--u)*.7)}
#t-dungeon .pan{gap:calc(var(--u)*.5);min-width:0}
#t-dungeon .dkv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:calc(var(--u)*.4) calc(var(--u)*.8)}
#t-dungeon .dkv div{display:flex;flex-direction:column;min-width:0}
#t-dungeon .dkv small{color:var(--gold-d);font-size:max(12px,calc(var(--u)*1.0))}
#t-dungeon .dkv b{font-weight:normal;font-size:max(15px,calc(var(--u)*1.5));color:#fff}
#t-dungeon .sub2{color:var(--gold);font-size:max(12px,calc(var(--u)*1.05));margin-top:calc(var(--u)*.3)}
#t-dungeon .dsc{overflow-x:auto;scrollbar-width:thin}
#t-dungeon table{width:100%;border-collapse:collapse;font-size:max(12px,calc(var(--u)*1.0))}
#t-dungeon th,#t-dungeon td{padding:calc(var(--u)*.3) calc(var(--u)*.5);border-bottom:1px solid #2e2414;text-align:left;white-space:nowrap}
#t-dungeon th{color:var(--gold-d);font-weight:normal;background:#16110b}
#t-dungeon th small{display:block;color:#7f7258;font-size:max(12px,.85em)}
#t-dungeon .st{display:inline-block;border-radius:3px;padding:0 .45em;border:1px solid;font-size:max(12px,.9em)}
#t-dungeon .st.done{color:#9d9d9d;border-color:#555}
#t-dungeon .st.complete{color:#ffd100;border-color:#b8862d}
#t-dungeon .st.have{color:#8fe28f;border-color:#3f8f3f}
#t-dungeon .st.todo{color:#9fd3ff;border-color:#3d7fb5}
#t-dungeon .st.prev,#t-dungeon .st.low{color:#ff8a7a;border-color:#d9534f}
#t-dungeon .bl{display:flex;flex-wrap:wrap;gap:calc(var(--u)*.35)}
#t-dungeon .bl span{border:1px solid #3a2d14;background:#0f0c08;padding:calc(var(--u)*.15) calc(var(--u)*.5);color:#d9cfb4}
#t-dungeon .bl span.k{color:#1eff00;border-color:#2f6b2f;text-decoration:line-through}
#t-dungeon .bl span i{font-style:normal;color:#7f7258;font-size:.85em;margin-left:.3em}
#t-dungeon .bl span em{font-style:normal;color:#ff6b5a;margin-left:.3em}
#t-dungeon .bl span.hasloot{cursor:help;text-decoration-line:underline;text-decoration-style:dotted;text-decoration-color:rgba(255,209,0,.5)}
#t-dungeon .bl span.k.hasloot{text-decoration-line:line-through underline}
#t-dungeon .bl .bc{display:flex;flex-direction:column;align-items:center;gap:calc(var(--u)*.2);width:calc(var(--u)*8.4);min-width:96px;
  padding:calc(var(--u)*.3);border:1px solid #3a2d14;background:#0f0c08;text-decoration:none!important}
#t-dungeon .bl .bc.k{border-color:#2f6b2f}
#t-dungeon .bl .bc.hasloot{cursor:help}
#t-dungeon .bl .bc .pt{width:100%;aspect-ratio:2/1;background:#1a140b center/cover no-repeat;border:1px solid #5a4520;position:relative;
  display:flex;align-items:center;justify-content:center;color:#5a4a2c;font-size:1.4em}
#t-dungeon .bl .bc.k .pt{filter:grayscale(1) brightness(.6);border-color:#2f6b2f}
#t-dungeon .bl .bc.k .pt::after{content:"✓";position:absolute;right:3px;bottom:0;color:#1eff00;font-size:1.1em;filter:none;text-shadow:0 0 3px #000}
#t-dungeon .bl .bc b{font-weight:normal;text-align:center;line-height:1.25;color:#d9cfb4;font-size:max(12px,calc(var(--u)*.85));overflow-wrap:anywhere}
#t-dungeon .bl .bc.k b{color:#1eff00;text-decoration:line-through}
#t-dungeon .bl .bc.hasloot b{text-decoration-line:underline;text-decoration-style:dotted;text-decoration-color:rgba(255,209,0,.5)}
#t-dungeon .bl .bc.k.hasloot b{text-decoration-line:line-through underline}
#t-dungeon .bl .bc i{font-style:normal;color:#7f7258;font-size:.85em}
#t-dungeon .bl .bc em{font-style:normal;color:#ff6b5a}
#tip .kv.lq1 .k{color:var(--q1)} #tip .kv.lq2 .k{color:var(--q2)} #tip .kv.lq3 .k{color:var(--q3)}
#tip .kv.lq4 .k{color:var(--q4)} #tip .kv.lq5 .k{color:var(--q5)}
#t-dungeon .note{color:#7f7258;font-size:max(12px,calc(var(--u)*.9))}
#t-dungeon .ok{color:#1eff00}#t-dungeon .warn{color:#ffb000}#t-dungeon .bad{color:#ff6b5a}
@media (max-width: 900px){ #t-dungeon .dkv{grid-template-columns:repeat(2,minmax(0,1fr))} }`;
  if (!document.getElementById("wd-css-dungeon")) {
    const s = document.createElement("style"); s.id = "wd-css-dungeon"; s.textContent = css; document.head.appendChild(s);
  }
  const ST = {done: "已交", complete: "已完成", have: "已接", todo: "可接", prev: "缺前置", low: "等级不够"};
  function card(g, esc) {
    const [lo, hi] = g.range;
    const lvCls = g.party_lo == null ? "" : g.party_lo < lo ? "bad" : g.party_lo > hi ? "warn" : "ok";
    const nq = g.quests.length, ready = g.chars.reduce((s, c) => s + Object.values(c.q).filter(v => v === "have" || v === "complete").length, 0);
    const head = `<div class="ph"><h3 class="title">${esc(WD.lang === "en" ? g.name : (g.zh || g.name))}</h3>
      <span class="sub">${esc(t("入口"))} ${esc(g.zone || "")} · ${esc(t("人数"))} ${g.players}${g.active ? ` · <b class="warn">${esc(t("正在打"))}</b>` : ""}</span></div>`;
    const kv = `<div class="dkv"><div><small>${esc(t("推荐等级"))}</small><b>${lo}–${hi}</b></div>
      <div><small>${esc(t("队伍等级"))}</small><b class="${lvCls}">${esc(t("最低 {a} · 平均 {b}", {a: g.party_lo ?? "—", b: g.party_avg ?? "—"}))}</b></div>
      <div><small>${esc(t("在等级段内"))}</small><b class="${g.in_range === g.n ? "ok" : "warn"}">${g.in_range}/${g.n}</b></div>
      <div><small>${esc(t("副本任务"))}</small><b class="${ready ? "ok" : "warn"}">${ready}/${nq * g.chars.length}</b></div></div>`;
    const qh = g.quests.map(q => `<th>${esc(q.title)}<small>${q.level} · ${esc(q.giver)}</small></th>`).join("");
    const rows = g.chars.map(c => `<tr><td style="color:${H().CC[c.cls] || "#ccc"}">${esc(c.name)} <small>${c.lvl}</small></td>
      <td>${c.ilvl ?? "—"}</td>${g.quests.map(q => { const s = c.q[String(q.id)]; return `<td><span class="st ${s}">${esc(t(ST[s] || s))}</span></td>`; }).join("")}</tr>`).join("");
    const tbl = `<div class="sub2">${esc(t("副本准备度"))}</div><div class="dsc"><table><thead><tr><th>${esc(t("角色"))}</th><th>${esc(t("装等"))}</th>${qh}</tr></thead><tbody>${rows}</tbody></table></div>`;
    // 用户 2026-11-24：鼠标停在首领名字上显示掉落物和每次击杀的掉落概率（x_dungeon.boss_loot，classic.db 掉落表）
    const ltip = b => {
      const L = (g.loot || {})[b] || [];
      if (!L.length || !H().tt) return "";
      return H().tt(b, [t("掉落（每次击杀的概率）")].concat(L.map(x => [x.name, `${x.p}%`, `lq${x.q}`])), "#ffd100");
    };
    // 用户 2026-11-24：首领显示为头像卡片（冒险指南的首领头像）；没有头像的首领显示编号占位
    const pt = (b, i) => { const u = (g.portrait || {})[b]; return `<div class="pt"${u ? ` style="background-image:url('${esc(u)}')"` : ""}>${u ? "" : i + 1}</div>`; };
    const bl = `<div class="sub2">${esc(t("首领进度"))} · ${g.killed.length}/${g.bosses.length} · ${esc(t("死亡"))} ${g.deaths}</div><div class="bl">` +
      g.bosses.map((b, i) => `<div class="bc${g.killed.includes(b) ? " k" : ""}${(g.loot || {})[b] && g.loot[b].length ? " hasloot" : ""}" ${ltip(b)}>${pt(b, i)}<b>${i + 1}. ${esc(b)}</b>` +
        `${g.optional.includes(b) || g.deaths_by[b] ? `<small>${g.optional.includes(b) ? `<i>${esc(t("可选"))}</i> ` : ""}${g.deaths_by[b] ? `<em>☠${g.deaths_by[b]}</em>` : ""}</small>` : ""}</div>`).join("") + `</div>`;
    return `<div class="pan frame">${head}${kv}${tbl}${bl}<div class="note">${esc(t("资料：Atlas 1.12 首领顺序 + 服务器数据库坐标（guide/data/dungeons.json）"))}</div></div>`;
  }
  function render(D, el) {
    const X = (D.x || {}).dungeon, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    el.innerHTML = X.dungeons.map(g => card(g, esc)).join("");
  }
  WD.tab({id: "dungeon", zh: "副本", order: 47, render});
})();
