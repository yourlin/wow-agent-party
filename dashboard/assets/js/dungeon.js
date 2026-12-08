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
  "点首领切换 · 鼠标停在装备上看属性": "click a boss to switch · hover an item for its stats",
  "击杀": "Killed by", "还没打过": "not yet", "首次击杀": "First kill", "最近一次": "Last kill", "打过": "Kills",
  "{n} 次": "{n}×", "当前存档": "Current save", "打法要点": "Strategy", "先处理的小怪": "Deal with first",
  "服务器首杀": "Server first", "这个副本没有平面图": "No floor plan for this dungeon", "第 {n} 层": "Floor {n}",
  "位置": "Position", "状态": "State", "✓ 杀过 · ✕ 还没杀过 · 圆点是正在副本里的队员": "✓ killed · ✕ not yet · dots are party members inside",
  "没有固定位置（脚本召唤）：": "no fixed spawn (scripted): ", "✓ {n} 次": "✓ {n}×", "未击杀": "not killed",
  "先处理：": "first: ", "副本存档": "Saved", "副本地图": "Dungeon map", "{n} 人在副本里": "{n} inside",
  "攻略情况（服务器记录）": "Progress (server record)", "杀过 {k}/{n}": "killed {k}/{n}", "当前存档 {k}/{n}": "this save {k}/{n}",
  "首领": "Boss", "进度": "Progress", "艾泽拉斯观察室的副本数据取不到：": "Could not read the portal's dungeon data: ",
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
#t-dungeon .bl .bc{cursor:pointer}
#t-dungeon .bl .bc.sel{border-color:#ffd100;box-shadow:0 0 0 1px #ffd100 inset}
#t-dungeon .lp{margin-top:calc(var(--u)*.5);border:1px solid #3a2d14;background:#0f0c08;padding:calc(var(--u)*.5)}
#t-dungeon .lp .lh{color:#ffd100;margin-bottom:calc(var(--u)*.4)}
#t-dungeon .lp .lh small{color:#7f7258;margin-left:.6em}
#t-dungeon .lp .lg{display:grid;grid-template-columns:repeat(auto-fill,minmax(calc(var(--u)*15),1fr));gap:calc(var(--u)*.3) calc(var(--u)*.8)}
#t-dungeon .lp .li{display:flex;align-items:center;gap:calc(var(--u)*.45);min-width:0;cursor:help}
#t-dungeon .lp .li .ic{flex:none;width:calc(var(--u)*2.4);height:calc(var(--u)*2.4);min-width:28px;min-height:28px;margin:0}
#t-dungeon .lp .li span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#t-dungeon .lp .li b{flex:none;font-weight:normal;color:#d9cfb4;font-family:Menlo,Consolas,monospace}
#t-dungeon .lp .li.q0 span{color:var(--q0)} #t-dungeon .lp .li.q1 span{color:var(--q1)} #t-dungeon .lp .li.q2 span{color:var(--q2)}
#t-dungeon .lp .li.q3 span{color:var(--q3)} #t-dungeon .lp .li.q4 span{color:var(--q4)} #t-dungeon .lp .li.q5 span{color:var(--q5)}
#tip .kv.lq1 .k{color:var(--q1)} #tip .kv.lq2 .k{color:var(--q2)} #tip .kv.lq3 .k{color:var(--q3)}
#tip .kv.lq4 .k{color:var(--q4)} #tip .kv.lq5 .k{color:var(--q5)}
#t-dungeon .note{color:#7f7258;font-size:max(12px,calc(var(--u)*.9))}
#t-dungeon .ok{color:#1eff00}#t-dungeon .warn{color:#ffb000}#t-dungeon .bad{color:#ff6b5a}
#t-dungeon .dmap{position:relative;width:100%;max-width:720px;aspect-ratio:1002/668;border:1px solid #3a2d14;background:#0b0906}
#t-dungeon .dmap img{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;opacity:.92}
#t-dungeon .dmap .bm,#t-dungeon .dmap .pd{position:absolute;transform:translate(-50%,-50%);display:flex;align-items:center;gap:.3em;
  white-space:nowrap;cursor:help;font-size:max(12px,calc(var(--u)*.95));text-shadow:0 0 3px #000,0 0 3px #000}
#t-dungeon .dmap .bm i{font-style:normal;display:inline-flex;align-items:center;justify-content:center;width:1.5em;height:1.5em;border-radius:50%;
  background:#3a0d08;border:2px solid #ff5a4a;color:#ff8a7a;font-size:.85em}
#t-dungeon .dmap .bm span{color:#ffd9b0}
#t-dungeon .dmap .bm.k i{background:#0d2a0d;border-color:#1eff00;color:#1eff00}
#t-dungeon .dmap .bm.k span{color:#b8f5b8}
#t-dungeon .dmap .bm.now i{box-shadow:0 0 0 3px rgba(30,255,0,.35)}
#t-dungeon .dmap .pd::before{content:"";width:.8em;height:.8em;border-radius:50%;background:var(--c);border:1px solid #000;box-shadow:0 0 0 2px rgba(0,0,0,.5)}
#t-dungeon .dmap .pd span{color:var(--c);font-size:.9em}
#t-dungeon .dmap .pd.dead::before{background:#555}
#t-dungeon .dfl{display:flex;gap:.4em;margin-bottom:.3em}
#t-dungeon .dfl button{background:#16110b;border:1px solid #3a2d14;color:#d9cfb4;padding:.15em .6em;cursor:pointer}
#t-dungeon .dfl button.on{border-color:#ffd100;color:#ffd100}
#t-dungeon .gtab td{white-space:normal;vertical-align:top}
#t-dungeon .gtab td:nth-child(-n+4){white-space:nowrap}
#t-dungeon .gtab td.gd{min-width:28em;color:#d9cfb4;line-height:1.45}
#t-dungeon .gtab td.gd small{display:block;color:#a4967a;margin-top:.2em}
#t-dungeon .gtab .bpt{display:inline-block;width:2.2em;height:1.1em;vertical-align:-.2em;margin-right:.4em;background:#1a140b center/cover no-repeat;border:1px solid #5a4520}
@media (max-width: 900px){ #t-dungeon .dkv{grid-template-columns:repeat(2,minmax(0,1fr))} }`;
  if (!document.getElementById("wd-css-dungeon")) {
    const s = document.createElement("style"); s.id = "wd-css-dungeon"; s.textContent = css; document.head.appendChild(s);
  }
  const ST = {done: "已交", complete: "已完成", have: "已接", todo: "可接", prev: "缺前置", low: "等级不够"};
  let SEL = {};                                    // 副本 id → 选中的首领（掉落栏）
  try { SEL = JSON.parse(localStorage.getItem("wowdash-dg-sel") || "{}") || {}; } catch (_) { SEL = {}; }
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
    // 用户 2026-11-24：掉落的装备要有图标，鼠标停在装备上看属性 → 点首领卡片，下面列出它的掉落（图标 + 概率，悬停是装备属性）
    const sb = SEL[g.id] && g.bosses.includes(SEL[g.id]) ? SEL[g.id]
      : (g.bosses.find(b => !g.killed.includes(b) && ((g.loot || {})[b] || []).length) || g.bosses.find(b => ((g.loot || {})[b] || []).length));
    const LL = sb ? (g.loot || {})[sb] || [] : [];
    const lp = LL.length ? `<div class="lp"><div class="lh">${esc(sb)} · ${esc(t("掉落（每次击杀的概率）"))}<small>${esc(t("点首领切换 · 鼠标停在装备上看属性"))}</small></div><div class="lg">` +
      LL.map(x => `<div class="li q${x.q}" data-i="${x.id}">${H().slot(String(x.id))}<span>${esc((H().IT[String(x.id)] || {}).n || x.name)}</span><b>${x.p}%</b></div>`).join("") + `</div></div>` : "";
    const bl = `<div class="sub2">${esc(t("首领进度"))} · ${g.killed.length}/${g.bosses.length} · ${esc(t("死亡"))} ${g.deaths}</div><div class="bl">` +
      g.bosses.map((b, i) => `<div class="bc${g.killed.includes(b) ? " k" : ""}${(g.loot || {})[b] && g.loot[b].length ? " hasloot" : ""}${b === sb ? " sel" : ""}" data-dg="${esc(g.id)}" data-bi="${i}" ${ltip(b)}>${pt(b, i)}<b>${i + 1}. ${esc(b)}</b>` +
        `${g.optional.includes(b) || g.deaths_by[b] ? `<small>${g.optional.includes(b) ? `<i>${esc(t("可选"))}</i> ` : ""}${g.deaths_by[b] ? `<em>☠${g.deaths_by[b]}</em>` : ""}</small>` : ""}</div>`).join("") + `</div>` + lp;
    return `<div class="pan frame">${head}${kv}${tbl}${bl}${pmBlock(g.pm, esc)}<div class="note">${esc(t("资料：Atlas 1.12 首领顺序 + 服务器数据库坐标（guide/data/dungeons.json）"))}</div></div>`;
  }
  /* 用户 2026-12-08「小队观察里还没有副本地图和副本攻略情况」：艾泽拉斯观察室同一份数据（x_dungeon.portal_dungeons）——
     服务器记的每人每个首领的击杀、副本平面图上的首领位置，叠上 bot 的实时位置和 BOSS_GUIDE 打法要点 */
  let FL = {};                                     // 地图 id → 选中的楼层（多层副本）
  try { FL = JSON.parse(localStorage.getItem("wowdash-dg-fl") || "{}") || {}; } catch (_) { FL = {}; }
  const EN = () => WD.lang === "en";
  const nm = x => EN() ? x.name : (x.zh || x.name);
  const when = ts => ts ? new Date(ts * 1000).toLocaleString(EN() ? "en-US" : "zh-CN",
    {timeZone: "Asia/Shanghai", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false}) : "—";
  const proj = (f, x, y) => [(f.left - y) / (f.left - f.right) * 100, (f.top - x) / (f.top - f.bottom) * 100];
  function bossTip(b) {
    const L = [[t("击杀"), b.who.length ? b.who.join(EN() ? ", " : "、") : t("还没打过")],
      b.who.length ? [t("首次击杀"), when(b.first)] : null, b.who.length ? [t("最近一次"), when(b.last)] : null,
      b.who.length ? [t("打过"), t("{n} 次", {n: b.runs})] : null,
      b.now ? [t("当前存档"), t("已击杀"), "g"] : null,
      b.notes ? [t("打法要点"), b.notes] : null,
      b.adds && b.adds.length ? [t("先处理的小怪"), b.adds.join(EN() ? ", " : "、")] : null,
      b.server_first ? [t("服务器首杀"), `${(b.server_first.by || []).slice(0, 3).map(x => x.name).join(EN() ? ", " : "、")} · ${when(b.server_first.ts)}`] : null];
    return H().tt(nm(b), L.filter(Boolean), b.who.length ? "#1eff00" : "#ff8a7a");
  }
  function mapBlock(pm, esc) {
    if (!pm.floors.length) return `<div class="note">${esc(t("这个副本没有平面图"))}</div>`;
    const cur = pm.floors.find(f => f.id === FL[pm.map]) || pm.floors[0];
    const tabs = pm.floors.length > 1 ? `<div class="dfl">${pm.floors.map(f =>
      `<button class="${f.id === cur.id ? "on" : ""}" data-fl="${f.id}" data-fm="${pm.map}">${esc(t("第 {n} 层", {n: f.floor + 1}))}</button>`).join("")}</div>` : "";
    const marks = pm.bosses.filter(b => b.x != null && b.area === cur.id).map(b => {
      const [u, v] = proj(cur, b.x, b.y);
      return `<div class="bm${b.who.length ? " k" : ""}${b.now ? " now" : ""}" style="left:${u.toFixed(2)}%;top:${v.toFixed(2)}%" ${bossTip(b)}>` +
        `<i>${b.who.length ? "✓" : "✕"}</i><span>${esc(nm(b))}</span></div>`;
    }).join("");
    const ppl = pm.here.filter(p => p.area === cur.id).map(p => {
      const [u, v] = proj(cur, p.x, p.y);
      return `<div class="pd${p.dead ? " dead" : ""}" style="left:${u.toFixed(2)}%;top:${v.toFixed(2)}%;--c:${H().CC[p.cls] || "#fff"}"` +
        ` ${H().tt(p.name, [[t("位置"), `${Math.round(p.x)}, ${Math.round(p.y)}`], p.dead ? [t("状态"), t("死亡"), "bad"] : null].filter(Boolean), H().CC[p.cls])}><span>${esc(p.name)}</span></div>`;
    }).join("");
    const nopos = pm.bosses.filter(b => b.x == null);
    return `${tabs}<div class="dmap"><img src="${esc(cur.url)}" alt="" loading="lazy">${marks}${ppl}</div>` +
      `<div class="note">${esc(t("✓ 杀过 · ✕ 还没杀过 · 圆点是正在副本里的队员"))}` +
      (nopos.length ? ` · ${esc(t("没有固定位置（脚本召唤）："))}${nopos.map(b => esc(nm(b))).join(EN() ? ", " : "、")}` : "") + `</div>`;
  }
  function pmBlock(pm, esc) {
    if (!pm) return "";
    const rows = pm.bosses.map(b => `<tr><td ${bossTip(b)}>${b.portrait ? `<i class="bpt" style="background-image:url('${esc(b.portrait)}')"></i>` : ""}${esc(nm(b))}</td>` +
      `<td class="${b.who.length ? "ok" : "bad"}">${b.who.length ? t("✓ {n} 次", {n: b.runs}) : t("未击杀")}${b.now ? ` <small class="ok">${esc(t("当前存档"))}</small>` : ""}</td>` +
      `<td>${when(b.first)}</td><td>${when(b.last)}</td>` +
      `<td class="gd">${esc(b.notes || "—")}${b.adds && b.adds.length ? `<small>${esc(t("先处理："))}${esc(b.adds.join(EN() ? ", " : "、"))}</small>` : ""}</td></tr>`).join("");
    const saved = pm.saved.length ? ` · ${esc(t("副本存档"))} ${pm.saved.map(s => esc(s.name)).join(EN() ? ", " : "、")}` : "";
    return `<div class="sub2">${esc(t("副本地图"))} · ${esc(nm(pm))}${pm.here.length ? ` · <b class="warn">${esc(t("{n} 人在副本里", {n: pm.here.length}))}</b>` : ""}</div>` +
      mapBlock(pm, esc) +
      `<div class="sub2">${esc(t("攻略情况（服务器记录）"))} · ${esc(t("杀过 {k}/{n}", {k: pm.killed, n: pm.total}))} · ${esc(t("当前存档 {k}/{n}", {k: pm.now, n: pm.total}))}${saved}</div>` +
      `<div class="dsc"><table class="gtab"><thead><tr><th>${esc(t("首领"))}</th><th>${esc(t("进度"))}</th><th>${esc(t("首次击杀"))}</th><th>${esc(t("最近一次"))}</th><th>${esc(t("打法要点"))}</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }
  /* 不在 Atlas 副本资料里、但队伍在服务器上打过 / 正在里面的副本：只有地图和攻略情况 */
  function extraCard(pm, esc) {
    const lv = pm.level ? ` · ${esc(t("推荐等级"))} ${pm.level[0]}–${pm.level[1]}` : "";
    return `<div class="pan frame"><div class="ph"><h3 class="title">${esc(nm(pm))}</h3><span class="sub">${esc(t("杀过 {k}/{n}", {k: pm.killed, n: pm.total}))}${lv}</span></div>${pmBlock(pm, esc)}</div>`;
  }
  function render(D, el) {
    const X = (D.x || {}).dungeon, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    Object.assign(H().IT, X.items || {});          // 掉落物的悬停数据并进装备栏同一份表（data-i 悬停）
    el.innerHTML = X.dungeons.map(g => card(g, esc)).join("") + (X.extra || []).map(pm => extraCard(pm, esc)).join("") +
      (X.portal_err ? `<div class="pan frame"><div class="note bad">${esc(t("艾泽拉斯观察室的副本数据取不到："))}${esc(X.portal_err)}</div></div>` : "");
    el.onclick = e => {
      const f = e.target.closest && e.target.closest("[data-fl]");
      if (f) {
        FL[+f.dataset.fm] = +f.dataset.fl;
        try { localStorage.setItem("wowdash-dg-fl", JSON.stringify(FL)); } catch (_) { /* 无痕模式 */ }
        render(D, el);
        return;
      }
      const c = e.target.closest && e.target.closest(".bc[data-bi]");
      if (!c) return;
      // 按序号取英文原名：esc() 会把名字翻成中文，属性里的名字和数据对不上（点了不切换）
      const g = X.dungeons.find(x => String(x.id) === c.dataset.dg);
      if (!g) return;
      SEL[g.id] = g.bosses[+c.dataset.bi];
      try { localStorage.setItem("wowdash-dg-sel", JSON.stringify(SEL)); } catch (_) { /* 无痕模式 */ }
      render(D, el);
    };
  }
  WD.tab({id: "dungeon", zh: "副本", order: 47, render});
})();
