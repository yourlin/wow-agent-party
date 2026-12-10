/* 副本 tab。用户 2026-12-10「小队观察的副本界面，应该和艾泽拉斯观察室的一样」：照门户（attendee_app renderDungeons）
   做成同一张「小队副本进度」表——地下城 / 团队副本两个标签，按区域分组（可折叠）、区域和副本按等级排序，
   副本行有图标、中文名、等级段、人数、每人进度，首领行有头像、中文名（悬停看掉落和概率）、全服首杀、每人 ✓ / ◉，
   点首领展开掉落（图标 + 中文名 + 概率，悬停看属性）。门户没有、看板原有的内容放在每个副本下面的「看板详情」里：
   副本准备度（等级段 / 副本任务）、副本地图（多层每层一张，叠上队员实时位置）、打法要点、死亡次数。
   Data: D.x.dungeon from dashboard/x_dungeon.py（wall = 门户 api/dungeons；掉落在 assets/v/<loot>/dungeon_loot.json）。 */
WD.add({
  "副本": "Dungeons", "小队副本进度": "Party dungeon progress", "地下城": "Dungeons", "团队副本": "Raids", "首领": "Boss",
  "{a}-{b} 级": "Lv {a}-{b}", "{a} 级": "Lv {a}", "{n} 人": "{n}-player", "服务器最多允许 {n} 人进入": "The server lets up to {n} players in",
  "东部王国": "Eastern Kingdoms", "卡利姆多": "Kalimdor", "已击杀 {k} / {n} 个首领": "{k} of {n} bosses killed",
  "正在副本里": "in the dungeon now", "绑定在这个副本进度": "saved to this instance", "{t} 重置": "resets {t}",
  "首次记录击杀": "First seen killed", "首杀：": "First kill:", "全服首杀": "Server first kill", "共 {n} 次副本中击杀": "killed in {n} runs",
  "本次副本进度中已击杀": "killed in the current save", "最近 {n} 次击杀": "last {n} kills",
  "服务器不记录这个首领的击杀": "the server does not record this encounter", "击杀记录从 {t} 开始": "kill history recorded since {t}",
  "还没有击杀记录": "no kills recorded yet", "未安装击杀记录表，只显示当前副本进度": "kill history not installed — showing current saves only",
  "✓ 已击杀  ◉ 本次副本进度中已击杀": "✓ killed  ◉ killed in the current instance save", "已击杀首领": "bosses killed",
  "掉落（每次击杀的概率）": "Drops (chance per kill)", "点首领展开掉落，鼠标停在装备上看属性": "Click the boss to list the drops; hover an item for its stats",
  "掉落加载中…": "Loading drops…", "暂无数据": "No data yet", "艾泽拉斯观察室的副本数据取不到：": "Could not read the portal's dungeon data: ",
  "看板详情：副本地图 · 准备度 · 打法要点": "Dashboard details: map · readiness · strategy",
  "副本准备度": "Dungeon readiness", "推荐等级": "Level range", "队伍等级": "Party level", "在等级段内": "In range",
  "最低 {a} · 平均 {b}": "min {a} · avg {b}", "副本任务": "Dungeon quests", "角色": "Character", "装等": "iLvl",
  "本次订单已击杀": "Killed this order", "死亡": "Deaths", "正在打": "In progress",
  "已交": "Turned in", "已完成": "Complete", "已接": "Accepted", "可接": "Available", "缺前置": "Needs prior quest", "等级不够": "Level too low",
  "副本地图": "Dungeon map", "这个副本没有平面图": "No floor plan for this dungeon", "第 {n} 层": "Floor {n}", "位置": "Position", "状态": "State",
  "✓ 杀过 · ✕ 还没杀过 · 圆点是正在副本里的队员": "✓ killed · ✕ not yet · dots are party members inside",
  "没有固定位置（脚本召唤）：": "no fixed spawn (scripted): ", "{n} 人在副本里": "{n} inside",
  "打法要点": "Strategy", "先处理：": "first: ", "在这个首领附近死亡 {n} 次": "{n} deaths near this boss",
  "资料：门户 api/dungeons（服务器击杀记录）+ Atlas 1.12 副本资料（guide/data/dungeons.json）+ bot/dungeon.py 打法": "Data: portal api/dungeons (server kill record) + Atlas 1.12 (guide/data/dungeons.json) + bot/dungeon.py strategy",
});
(function () {
  const H = () => WD.h;
  const css = `
#t-dungeon{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr)}
#t-dungeon .awall{height:100%;min-height:0;display:flex;flex-direction:column;background:radial-gradient(ellipse at 50% 0%,#241a0e 0%,#0b0805 75%);
  border:2px solid #6b4f1d;box-shadow:0 0 0 1px #000,inset 0 0 0 1px rgba(255,209,0,.18),inset 0 0 calc(var(--u)*3) #000;border-radius:4px;
  padding:0 calc(var(--u)*.8) calc(var(--u)*.5);font-size:max(12px,calc(var(--u)*1.05))}
#t-dungeon .awhead{display:flex;align-items:center;gap:calc(var(--u)*1);margin:0 calc(var(--u)*-.8);padding:calc(var(--u)*.5) calc(var(--u)*1.2);
  background:linear-gradient(#3b0f08,#1c0603);border-bottom:2px solid #6b4f1d;box-shadow:inset 0 -1px 0 rgba(255,209,0,.25)}
#t-dungeon .awtitle{white-space:nowrap;font-weight:bold;font-size:max(12px,calc(var(--u)*1.7));color:var(--gold);letter-spacing:.08em;text-shadow:0 0 6px rgba(255,140,0,.45),1px 1px 0 #000}
#t-dungeon .awsub,#t-dungeon .awhint{color:#a39477;font-size:max(12px,calc(var(--u)*.95))}
#t-dungeon .awhint{margin-left:auto;align-self:center}
#t-dungeon .awpts{margin-left:auto;display:flex;align-items:center;gap:calc(var(--u)*.6)}
#t-dungeon .awpts b{min-width:3.4em;padding:.15em .6em .35em;text-align:center;font-weight:bold;font-size:1.25em;color:#fff2c0;text-shadow:1px 1px 0 #000;
  background:linear-gradient(#e0b54a,#8a5a10);border:1px solid #ffe08a;clip-path:polygon(0 0,100% 0,100% 70%,50% 100%,0 70%)}
#t-dungeon .awpts i{font-style:normal;color:var(--gold-d)}
#t-dungeon .awtabs{display:flex;flex-wrap:wrap;gap:3px;padding:calc(var(--u)*.5) 0}
#t-dungeon .awtabs button{cursor:pointer;padding:calc(var(--u)*.25) calc(var(--u)*.8);color:#e9dfc7;background:linear-gradient(#2a2014,#140e07);font:inherit;
  border:1px solid #5c4521;border-bottom-color:#2a1f10;border-radius:5px 5px 0 0;font-weight:bold;text-shadow:1px 1px 0 #000}
#t-dungeon .awtabs button b{font-weight:normal;color:var(--gold-d);margin-left:.3em}
#t-dungeon .awtabs button.sel{background:linear-gradient(#5a3a14,#2a1a08);border-color:var(--gold-d);box-shadow:inset 0 1px 0 rgba(255,209,0,.35)}
#t-dungeon .awtabs button:hover{filter:brightness(1.25)}
#t-dungeon .dscroll{flex:1 1 0;min-height:0;overflow:auto;background:rgba(0,0,0,.4);border:1px solid #3a2c15;scrollbar-width:thin;scrollbar-color:#6b4f1d transparent}
#t-dungeon table.dw{width:100%;border-collapse:collapse;table-layout:fixed}
#t-dungeon .dw th{position:sticky;top:0;z-index:1;padding:calc(var(--u)*.35) calc(var(--u)*.5);background:linear-gradient(#3b0f08,#1c0603);
  border-bottom:2px solid #6b4f1d;font-weight:bold;text-shadow:1px 1px 0 #000;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#t-dungeon .dw th:first-child{width:34%;text-align:left;color:var(--gold)}
#t-dungeon .dw th .lv{color:#a39477;font-weight:normal}
#t-dungeon .dw>tbody>tr>td{padding:calc(var(--u)*.2) calc(var(--u)*.5);text-align:center;white-space:nowrap;color:#e9dfc7;border-bottom:1px solid rgba(107,79,29,.25)}
#t-dungeon .dw>tbody>tr>td:first-child{text-align:left;overflow:hidden;text-overflow:ellipsis}
#t-dungeon .pm{display:inline-block;width:1.1em;height:1.1em;line-height:1em;text-align:center;font-style:normal;margin-right:.4em;
  color:var(--gold);border:1px solid #8a6a2a;background:#140e07;border-radius:2px;font-size:.9em}
#t-dungeon tr.zg td{cursor:pointer;user-select:none;padding:calc(var(--u)*.4) calc(var(--u)*.6)!important;color:var(--gold)!important;font-weight:bold;text-shadow:1px 1px 0 #000;
  background:linear-gradient(#3a2a14,#1f160a);border-top:1px solid #5c4521;border-bottom:1px solid #000!important}
#t-dungeon tr.zg:hover td{filter:brightness(1.25)}
#t-dungeon tr.zg .n{color:#a39477;font-weight:normal;margin-left:.6em}
#t-dungeon tr.dg td{cursor:pointer;user-select:none;background:linear-gradient(#2b2b2b,#191919);border-bottom:1px solid #3d3d3d!important;color:#a8a8a8!important}
#t-dungeon tr.dg.got td{background:linear-gradient(#4e3313,#2a1a09);border-bottom-color:#6b4f1d!important;color:#f3ead6!important}
#t-dungeon tr.dg:hover td{filter:brightness(1.2)}
#t-dungeon tr.dg td:first-child{padding-left:calc(var(--u)*1.2)}
#t-dungeon .dico{display:inline-block;vertical-align:middle;width:calc(var(--u)*2.6);height:calc(var(--u)*2.6);min-width:26px;min-height:26px;margin-right:.5em;
  background:#000 center/cover;border:1px solid #6d6d6d;border-radius:3px;box-shadow:0 0 0 1px #000;filter:grayscale(1) brightness(.7)}
#t-dungeon tr.dg.got .dico{filter:none;border-color:#d8b050}
#t-dungeon tr.dg .dn{font-weight:bold;color:#d0d0d0}#t-dungeon tr.dg.got .dn{color:var(--gold)}
#t-dungeon tr.dg .n{color:#a39477;margin-left:.5em;font-size:max(12px,.9em)}
#t-dungeon tr.dg .dk{float:right;margin-top:.35em;font-family:Menlo,Consolas,monospace;color:#a39477}
#t-dungeon tr.dg .dk.full{color:#1eff00;font-weight:bold}
#t-dungeon tr.dg .act{color:#ffb000;margin-left:.5em;font-weight:normal}
#t-dungeon tr.dg td.zp{position:relative;font-family:Menlo,Consolas,monospace}
#t-dungeon tr.dg td.zp i{position:absolute;left:0;bottom:2px;height:3px;background:linear-gradient(#3fbf3f,#167316);box-shadow:0 0 0 1px #000}
#t-dungeon tr.dg td.zp.in{color:#1eff00!important;font-weight:bold}
#t-dungeon tr.bs td{background:rgba(0,0,0,.35);color:#9a9a9a!important}
#t-dungeon tr.bs td:first-child{padding-left:calc(var(--u)*3.6);white-space:normal}
#t-dungeon tr.bs .wing{display:block;color:var(--gold-d);font-size:max(12px,.85em);margin:calc(var(--u)*.2) 0 0 calc(var(--u)*-1)}
#t-dungeon tr.bs .bn{color:#d8d8d8}
#t-dungeon tr.bs .fk{display:block;margin-top:.15em;font-size:max(12px,.85em);color:var(--gold-d);cursor:help}
#t-dungeon tr.bs .hasloot{cursor:help;text-decoration:underline dotted rgba(255,209,0,.5)}
#t-dungeon tr.bs .dim{color:#777;cursor:help}
#t-dungeon tr.bs .dth{color:#ff6b5a;margin-left:.4em;font-size:max(12px,.85em);cursor:help}
#t-dungeon tr.bs .bpt{display:inline-block;vertical-align:middle;width:calc(var(--u)*4.4);height:calc(var(--u)*2.2);min-width:52px;min-height:26px;
  margin:2px .55em 2px 0;background:#141414 center/cover no-repeat;border:1px solid #5a4520;box-shadow:0 0 0 1px #000}
#t-dungeon tr.bs.lt td:first-child{cursor:pointer}
#t-dungeon tr.bs.lt:hover td:first-child{background:rgba(255,209,0,.06)}
#t-dungeon tr.bs.lopen td:first-child .bpt{border-color:var(--gold)}
#t-dungeon tr.blt td{background:rgba(0,0,0,.55);padding:calc(var(--u)*.4) calc(var(--u)*.8) calc(var(--u)*.6) calc(var(--u)*3.6)!important;text-align:left!important;white-space:normal!important}
#t-dungeon .blg{display:grid;grid-template-columns:repeat(auto-fill,minmax(calc(var(--u)*15),1fr));gap:calc(var(--u)*.25) calc(var(--u)*.9)}
#t-dungeon .bli{display:flex;align-items:center;gap:.45em;min-width:0}
#t-dungeon .bli .ic{flex:none;width:calc(var(--u)*2.1);height:calc(var(--u)*2.1);min-width:24px;min-height:24px;margin:0}
#t-dungeon .bli span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#t-dungeon .bli b{flex:none;font-weight:normal;color:#ccc;font-family:Menlo,Consolas,monospace}
#t-dungeon .q0{color:var(--q0)}#t-dungeon .q1{color:var(--q1)}#t-dungeon .q2{color:var(--q2)}#t-dungeon .q3{color:var(--q3)}#t-dungeon .q4{color:var(--q4)}#t-dungeon .q5{color:var(--q5)}
#t-dungeon .dw td.ok{color:#1eff00!important;font-weight:bold;text-shadow:0 0 4px rgba(30,255,0,.35)}
#t-dungeon .dw td.na{color:#4a4a4a!important}
#tip .kv.lq1 .k{color:var(--q1)} #tip .kv.lq2 .k{color:var(--q2)} #tip .kv.lq3 .k{color:var(--q3)} #tip .kv.lq4 .k{color:var(--q4)} #tip .kv.lq5 .k{color:var(--q5)}
/* 看板详情（门户没有）：副本准备度、地图、打法 */
#t-dungeon tr.dxh td{cursor:pointer;user-select:none;background:rgba(20,14,7,.9);color:var(--gold-d)!important;padding-left:calc(var(--u)*3.6)!important;text-align:left!important}
#t-dungeon tr.dxh:hover td{color:var(--gold)!important}
#t-dungeon tr.dx>td{background:rgba(0,0,0,.6);padding:calc(var(--u)*.5) calc(var(--u)*.8) calc(var(--u)*.8) calc(var(--u)*3.6)!important;text-align:left!important;white-space:normal!important}
#t-dungeon .dxw{display:flex;flex-direction:column;gap:calc(var(--u)*.5);min-width:0}
#t-dungeon .dxcols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:calc(var(--u)*1);align-items:start}
#t-dungeon .dxcols>div{min-width:0;display:flex;flex-direction:column;gap:calc(var(--u)*.4)}
#t-dungeon .dkv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:calc(var(--u)*.4) calc(var(--u)*.8)}
#t-dungeon .dkv div{display:flex;flex-direction:column;min-width:0}
#t-dungeon .dkv small{color:var(--gold-d);font-size:max(12px,calc(var(--u)*1.0))}
#t-dungeon .dkv b{font-weight:normal;font-size:max(13px,calc(var(--u)*1.3));color:#fff}
#t-dungeon .sub2{color:var(--gold);font-size:max(12px,calc(var(--u)*1.05))}
#t-dungeon .dsc{overflow-x:auto;scrollbar-width:thin}
#t-dungeon .dxt{width:100%;border-collapse:collapse}
#t-dungeon .dxt th,#t-dungeon .dxt td{padding:calc(var(--u)*.25) calc(var(--u)*.45);border-bottom:1px solid #2e2414;text-align:left;white-space:nowrap;font-weight:normal;color:#d9cfb4}
#t-dungeon .dxt th{color:var(--gold-d);background:#16110b}
#t-dungeon .dxt th small{display:block;color:#7f7258;font-size:max(12px,.85em)}
#t-dungeon .dxt td.gd{white-space:normal;line-height:1.45}
#t-dungeon .dxt td.gd small{display:block;color:#a4967a;margin-top:.2em}
#t-dungeon .st{display:inline-block;border-radius:3px;padding:0 .45em;border:1px solid;font-size:max(12px,.9em)}
#t-dungeon .st.done{color:#9d9d9d;border-color:#555}
#t-dungeon .st.complete{color:#ffd100;border-color:#b8862d}
#t-dungeon .st.have{color:#8fe28f;border-color:#3f8f3f}
#t-dungeon .st.todo{color:#9fd3ff;border-color:#3d7fb5}
#t-dungeon .st.prev,#t-dungeon .st.low{color:#ff8a7a;border-color:#d9534f}
#t-dungeon .note{color:#7f7258;font-size:max(12px,calc(var(--u)*.9))}
#t-dungeon .ok{color:#1eff00}#t-dungeon .warn{color:#ffb000}#t-dungeon .bad{color:#ff6b5a}
#t-dungeon .dmap{position:relative;width:100%;aspect-ratio:1002/668;border:1px solid #3a2d14;background:#0b0906}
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
#t-dungeon .dfl{display:flex;flex-wrap:wrap;gap:.4em}
#t-dungeon .dfl button{background:#16110b;border:1px solid #3a2d14;color:#d9cfb4;padding:.15em .6em;cursor:pointer;font:inherit}
#t-dungeon .dfl button.on{border-color:#ffd100;color:#ffd100}
#t-dungeon .dnote{color:#7f7258;font-size:max(12px,calc(var(--u)*.9));padding-top:calc(var(--u)*.3)}
@media (max-width: 900px){
  #t-dungeon .awall{height:auto}
  #t-dungeon .dscroll{flex:none;max-height:calc(100vh - 150px)}
  #t-dungeon table.dw{min-width:640px}
  #t-dungeon .awhint{margin-left:0;flex-basis:100%}
  #t-dungeon .awpts i{display:none}
  #t-dungeon .dxcols{grid-template-columns:minmax(0,1fr)}
  #t-dungeon .dkv{grid-template-columns:repeat(2,minmax(0,1fr))}
}`;
  if (!document.getElementById("wd-css-dungeon")) {
    const s = document.createElement("style"); s.id = "wd-css-dungeon"; s.textContent = css; document.head.appendChild(s);
  }
  const ST = {done: "已交", complete: "已完成", have: "已接", todo: "可接", prev: "缺前置", low: "等级不够"};
  const K = {tab: "wowdash-dg-tab", zfold: "wowdash-dg-zfold", open: "wowdash-dg-open", loot: "wowdash-dg-loot", dx: "wowdash-dg-dx", fl: "wowdash-dg-fl"};
  const get = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (_) { return d; } };
  const put = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) { /* 无痕模式 */ } };
  const EN = () => WD.lang === "en";
  const loc = (o, k) => EN() ? o[k] : (o[k + "_zh"] || o[k]);
  const SEP = () => EN() ? ", " : "、";
  const pad = n => String(n).padStart(2, "0");
  // 和门户 I18N 的 datetime / dateOnly / fullTime 同样的格式，按北京时间（看板其他地方都是北京时间）
  const parts = ts => { const d = new Date((ts + 8 * 3600) * 1000); return [d.getUTCFullYear(), pad(d.getUTCMonth() + 1), pad(d.getUTCDate()), pad(d.getUTCHours()), pad(d.getUTCMinutes()), pad(d.getUTCSeconds())]; };
  const dateOnly = ts => { const p = parts(ts); return `${p[0]}-${p[1]}-${p[2]}`; };
  const datetime = ts => { const p = parts(ts); return `${p[1]}-${p[2]} ${p[3]}:${p[4]}`; };
  const fullTime = ts => { const p = parts(ts); return `${dateOnly(ts)} ${p[3]}:${p[4]}:${p[5]}`; };
  let LOOT = null, LOADING = null, LAST = null;
  function loadLoot(ver) {
    if (LOOT || LOADING || !ver) return;
    LOADING = fetch(`assets/v/${ver}/dungeon_loot.json`).then(r => r.ok ? r.json() : null).then(j => {
      if (!j) { LOADING = null; return; }
      LOOT = j; Object.assign(H().IT, j.items || {});
      if (LAST && H().cur() === "dungeon") render(LAST[0], LAST[1]);
    }).catch(() => { LOADING = null; });
  }
  const bossLoot = b => (LOOT && b.entry && LOOT.bosses[String(b.entry)]) || [];
  const itemName = id => { const it = H().IT[String(id)] || {}; return EN() ? (it.n || `#${id}`) : (it.nz || it.n || `#${id}`); };

  /* 看板详情（门户没有的部分）：准备度 + 副本任务、地图、打法要点 */
  function readiness(g, esc) {
    const [lo, hi] = g.range;
    const lvCls = g.party_lo == null ? "" : g.party_lo < lo ? "bad" : g.party_lo > hi ? "warn" : "ok";
    const nq = g.quests.length, ready = g.chars.reduce((s, c) => s + Object.values(c.q).filter(v => v === "have" || v === "complete").length, 0);
    const kv = `<div class="sub2">${esc(t("副本准备度"))}${g.active ? ` · <b class="warn">${esc(t("正在打"))}</b>` : ""}</div><div class="dkv">
      <div><small>${esc(t("推荐等级"))}</small><b>${lo}–${hi}</b></div>
      <div><small>${esc(t("队伍等级"))}</small><b class="${lvCls}">${esc(t("最低 {a} · 平均 {b}", {a: g.party_lo ?? "—", b: g.party_avg ?? "—"}))}</b></div>
      <div><small>${esc(t("在等级段内"))}</small><b class="${g.in_range === g.n ? "ok" : "warn"}">${g.in_range}/${g.n}</b></div>
      <div><small>${esc(t("副本任务"))}</small><b class="${ready ? "ok" : "warn"}">${ready}/${nq * g.chars.length}</b></div>
      <div><small>${esc(t("本次订单已击杀"))}</small><b>${g.killed.length}/${g.bosses.length}</b></div>
      <div><small>${esc(t("死亡"))}</small><b class="${g.deaths ? "bad" : ""}">${g.deaths}</b></div></div>`;
    if (!nq) return kv;
    const qh = g.quests.map(q => `<th>${esc(q.title)}<small>${q.level} · ${esc(q.giver)}</small></th>`).join("");
    const rows = g.chars.map(c => `<tr><td style="color:${H().CC[c.cls] || "#ccc"}">${esc(c.name)} <small>${c.lvl}</small></td>
      <td>${c.ilvl ?? "—"}</td>${g.quests.map(q => { const s = c.q[String(q.id)]; return `<td><span class="st ${s}">${esc(t(ST[s] || s))}</span></td>`; }).join("")}</tr>`).join("");
    return kv + `<div class="dsc"><table class="dxt"><thead><tr><th>${esc(t("角色"))}</th><th>${esc(t("装等"))}</th>${qh}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }
  const proj = (f, x, y) => [(f.left - y) / (f.left - f.right) * 100, (f.top - x) / (f.top - f.bottom) * 100];
  const killedAny = b => Object.keys(b.by || {}).length > 0;
  const nowAny = b => Object.values(b.by || {}).some(v => v && v.now);
  function mapBlock(d, esc) {
    if (!d.floors.length) return `<div class="note">${esc(t("这个副本没有平面图"))}</div>`;
    const FL = get(K.fl, {});
    const cur = d.floors.find(f => f.id === FL[d.map]) || d.floors[0];
    const tabs = d.floors.length > 1 ? `<div class="dfl">${d.floors.map(f =>
      `<button class="${f.id === cur.id ? "on" : ""}" data-fl="${f.id}" data-fm="${d.map}">${esc(EN() ? (f.name || t("第 {n} 层", {n: f.floor + 1})) : (f.zh || f.name || t("第 {n} 层", {n: f.floor + 1})))}</button>`).join("")}</div>` : "";
    const marks = d.bosses.filter(b => b.x != null && b.area === cur.id).map(b => {
      const [u, v] = proj(cur, b.x, b.y);
      return `<div class="bm${killedAny(b) ? " k" : ""}${nowAny(b) ? " now" : ""}" style="left:${u.toFixed(2)}%;top:${v.toFixed(2)}%" ${bossTip(b, d)}>` +
        `<i>${killedAny(b) ? "✓" : "✕"}</i><span>${esc(loc(b, "name"))}</span></div>`;
    }).join("");
    const ppl = d.here.filter(p => p.area === cur.id).map(p => {
      const [u, v] = proj(cur, p.x, p.y);
      return `<div class="pd${p.dead ? " dead" : ""}" style="left:${u.toFixed(2)}%;top:${v.toFixed(2)}%;--c:${H().CC[p.cls] || "#fff"}"` +
        ` ${H().tt(p.name, [[t("位置"), `${Math.round(p.x)}, ${Math.round(p.y)}`], p.dead ? [t("状态"), t("死亡"), "bad"] : null].filter(Boolean), H().CC[p.cls])}><span>${esc(p.name)}</span></div>`;
    }).join("");
    const nopos = d.bosses.filter(b => b.x == null);
    return `<div class="sub2">${esc(t("副本地图"))}${d.here.length ? ` · <b class="warn">${esc(t("{n} 人在副本里", {n: d.here.length}))}</b>` : ""}</div>${tabs}` +
      `<div class="dmap"><img src="${esc(cur.url)}" alt="" loading="lazy">${marks}${ppl}</div>` +
      `<div class="note">${esc(t("✓ 杀过 · ✕ 还没杀过 · 圆点是正在副本里的队员"))}` +
      (nopos.length ? ` · ${esc(t("没有固定位置（脚本召唤）："))}${nopos.map(b => esc(loc(b, "name"))).join(SEP())}` : "") + `</div>`;
  }
  function strategy(d, esc) {
    const bs = d.bosses.filter(b => b.notes || (b.adds && b.adds.length) || b.deaths);
    if (!bs.length) return "";
    return `<div class="sub2">${esc(t("打法要点"))}</div><div class="dsc"><table class="dxt"><thead><tr><th>${esc(t("首领"))}</th><th>${esc(t("死亡"))}</th><th>${esc(t("打法要点"))}</th></tr></thead><tbody>` +
      bs.map(b => `<tr><td>${esc(loc(b, "name"))}</td><td class="${b.deaths ? "bad" : ""}">${b.deaths ? "☠" + b.deaths : "—"}</td>` +
        `<td class="gd">${esc(b.notes || "—")}${b.adds && b.adds.length ? `<small>${esc(t("先处理："))}${esc(b.adds.join(SEP()))}</small>` : ""}</td></tr>`).join("") + `</tbody></table></div>`;
  }
  function details(d, gd, esc) {
    const left = (gd ? readiness(gd, esc) : "") + strategy(d, esc);
    return `<div class="dxw"><div class="dxcols"><div>${mapBlock(d, esc)}</div><div>${left || `<div class="note">—</div>`}</div></div></div>`;
  }
  /* 首领名的悬停：掉落和概率（门户同样的内容），再加上看板的打法要点和死亡 */
  function bossTip(b, d) {
    const L = bossLoot(b);
    const lines = [];
    if (!b.tracked) lines.push(t("服务器不记录这个首领的击杀"));
    if (L.length) lines.push(t("掉落（每次击杀的概率）"), ...L.map(x => [itemName(x.id), `${x.p}%`, `lq${x.q}`]), t("点首领展开掉落，鼠标停在装备上看属性"));
    else if (b.loot_n && !LOOT) lines.push(t("掉落加载中…"));
    if (b.notes) lines.push([t("打法要点"), b.notes]);
    if (b.deaths) lines.push([t("死亡"), t("在这个首领附近死亡 {n} 次", {n: b.deaths}), "bad"]);
    return lines.length ? H().tt(loc(b, "name"), lines, "#ffd100") : "";
  }
  function render(D, el) {
    LAST = [D, el];
    const X = (D.x || {}).dungeon, esc = H().esc;
    const dd = X && X.wall;
    if (!dd) {
      el.innerHTML = `<div class="awall"><div class="empty">${esc((X && (X.error || (X.portal_err && t("艾泽拉斯观察室的副本数据取不到：") + X.portal_err))) || t("暂无数据"))}</div></div>`;
      return;
    }
    loadLoot(X.loot);
    const cs = dd.characters || [];
    const GD = Object.fromEntries((X.dungeons || []).map(g => [g.map, g]));
    const kind = get(K.tab, "dungeon") === "raid" ? "raid" : "dungeon";
    const zfold = new Set(get(K.zfold, [])), open = get(K.open, {}), lopen = new Set(get(K.loot, [])), dxo = get(K.dx, {});
    const lv = l => l[0] === l[1] ? t("{a} 级", {a: l[0]}) : t("{a}-{b} 级", {a: l[0], b: l[1]});
    const count = raid => {
      let k = 0, n = 0;
      for (const z of dd.zones) for (const d of z.dungeons) if (d.raid === raid) { k += d.killed; n += d.total; }
      return [k, n];
    };
    const zones = dd.zones.map(z => ({...z, dungeons: z.dungeons.filter(d => d.raid === (kind === "raid"))}))
      .filter(z => z.dungeons.length)
      .map(z => ({...z, level: [Math.min(...z.dungeons.map(d => d.level[0])), Math.max(...z.dungeons.map(d => d.level[1]))]}))
      .sort((a, b) => a.level[0] - b.level[0] || a.level[1] - b.level[1]);
    const isOpen = d => d.map in open ? open[d.map] : (d.killed > 0 || d.inside.length > 0 || d.saved.length > 0 || d.here.length > 0);
    const dxOpen = d => d.map in dxo ? dxo[d.map] : (d.here.length > 0 || !!(GD[d.map] && GD[d.map].active));
    const cc = c => H().CC[c.cls] || "#ccc";
    const nameOf = c => `<span style="color:${cc(c)}">${esc(c.name)}</span>`;
    const dungeonRow = d => {
      const shut = !isOpen(d), gd = GD[d.map];
      const cells = cs.map(c => {
        const k = d.bosses.filter(b => b.by[c.guid]).length;
        const sv = d.saved.find(s => s.guid === c.guid), here = d.inside.includes(c.guid);
        const tip = H().tt(c.name, [loc(d, "name") + "：" + t("已击杀 {k} / {n} 个首领", {k, n: d.total}),
          here ? [t("正在副本里"), "✓", "g"] : null,
          sv ? [t("绑定在这个副本进度"), sv.reset ? t("{t} 重置", {t: datetime(sv.reset)}) : "✓"] : null].filter(Boolean), cc(c));
        return `<td class="zp${here ? " in" : ""}" ${tip}>${here ? "⚑ " : ""}${k}/${d.total}` +
          (k ? `<i style="width:${Math.round(k / d.total * 100)}%"></i>` : "") + `</td>`;
      }).join("");
      const sz = (d.size || [d.players]);
      const cap = sz.includes(d.players) ? "" : H().tt(loc(d, "name"), [t("服务器最多允许 {n} 人进入", {n: d.players})], "#ffd100");
      const head = `<tr class="dg${shut ? " shut" : ""}${d.killed ? " got" : ""}" data-m="${d.map}"><td><i class="pm">${shut ? "+" : "−"}</i>` +
        `<i class="dico" style="background-image:url('${PORTAL_ICONS}${encodeURIComponent(d.icon || "ui/unknown").replace(/%2F/g, "/")}.webp')"></i>` +
        `<span class="dn">${esc(loc(d, "name"))}</span><span class="n" ${cap}>${esc(lv(d.level))} · ${esc(t("{n} 人", {n: sz.join("-")}))}</span>` +
        (gd && gd.active ? `<span class="act">${esc(t("正在打"))}</span>` : "") +
        `<span class="dk${d.killed && d.killed === d.total ? " full" : ""}">${d.killed}/${d.total}</span></td>${cells}</tr>`;
      if (shut) return head;
      let wing = null;
      const bosses = d.bosses.map(b => {
        const L = bossLoot(b);
        let w = "";
        if (b.wing && b.wing !== wing) { wing = b.wing; w = `<span class="wing">${esc(loc(b, "wing"))}</span>`; }
        const cells = cs.map(c => {
          const k = b.by[c.guid];
          if (!k) return `<td class="na">—</td>`;
          const tip = H().tt(c.name, [loc(b, "name"),
            k.first ? [t("首次记录击杀"), datetime(k.first)] : null,
            k.runs > 1 ? t("共 {n} 次副本中击杀", {n: k.runs}) : null,
            (k.recent || []).length ? [t("最近 {n} 次击杀", {n: k.recent.length}), k.recent.map(datetime).join(SEP())] : null,
            k.now ? [t("本次副本进度中已击杀"), "◉", "g"] : null].filter(Boolean), cc(c));
          return `<td class="ok" ${tip}>${k.now ? "◉" : "✓"}</td>`;
        }).join("");
        const tipA = bossTip(b, d);
        const nm = `<span class="${b.tracked ? "" : "dim "}${L.length || b.loot_n ? "hasloot" : ""}" ${tipA}>${esc(loc(b, "name"))}</span>`;
        const pt = b.portrait ? `<i class="bpt" style="background-image:url('${PORTAL_ICONS}${esc(b.portrait)}.webp')"></i>` : `<i class="bpt"></i>`;
        const key = `${d.map}:${b.bit}`, lo = L.length && lopen.has(key);
        // 全服首杀（门户 2026-11-25）：最早击杀这个首领的玩家和日期，悬停看到秒
        const fkBy = b.first_kill ? b.first_kill.by.map(x => ({...x, cls: {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock", 11: "druid"}[x.class]})) : [];
        const fk = b.first_kill ? `<span class="fk" ${H().tt(t("全服首杀"), [fkBy.map(x => x.name).join(SEP()), fullTime(b.first_kill.ts)], "#ffd100")}>` +
          `${esc(t("首杀："))} ${fkBy.slice(0, 3).map(nameOf).join(SEP())}${fkBy.length > 3 ? ` +${fkBy.length - 3}` : ""} · ${esc(dateOnly(b.first_kill.ts))}</span>` : "";
        const dth = b.deaths ? `<span class="dth" ${H().tt(loc(b, "name"), [[t("死亡"), t("在这个首领附近死亡 {n} 次", {n: b.deaths}), "bad"]], "#ff6b5a")}>☠${b.deaths}</span>` : "";
        const row = `<tr class="bs${L.length ? " lt" : ""}${lo ? " lopen" : ""}" data-lk="${key}"><td>${w}${pt}<span class="bn">${nm}</span>${dth}${fk}</td>${cells}</tr>`;
        if (!lo) return row;
        return row + `<tr class="blt"><td colspan="${cs.length + 1}"><div class="blg">` + L.map(x =>
          `<div class="bli">${H().slot(String(x.id))}<span class="q${x.q}">${esc(itemName(x.id))}</span><b>${x.p}%</b></div>`).join("") + `</div></td></tr>`;
      }).join("");
      const dxs = dxOpen(d);
      const dx = `<tr class="dxh" data-dx="${d.map}"><td colspan="${cs.length + 1}"><i class="pm">${dxs ? "−" : "+"}</i>${esc(t("看板详情：副本地图 · 准备度 · 打法要点"))}</td></tr>` +
        (dxs ? `<tr class="dx"><td colspan="${cs.length + 1}">${details(d, gd, esc)}</td></tr>` : "");
      return head + bosses + dx;
    };
    const body = zones.map(z => {
      const shut = zfold.has(z.zone);
      const k = z.dungeons.reduce((a, d) => a + d.killed, 0), n = z.dungeons.reduce((a, d) => a + d.total, 0);
      const head = `<tr class="zg${shut ? " shut" : ""}" data-z="${esc(z.zone)}"><td colspan="${cs.length + 1}"><i class="pm">${shut ? "+" : "−"}</i>` +
        `${esc(loc(z, "zone"))}<span class="n">${esc(lv(z.level))} · ${esc(t(z.continent ? "卡利姆多" : "东部王国"))} · ${k}/${n}</span></td></tr>`;
      return head + (shut ? "" : z.dungeons.map(dungeonRow).join(""));
    }).join("");
    const note = dd.history === false ? t("未安装击杀记录表，只显示当前副本进度")
      : dd.since ? t("击杀记录从 {t} 开始", {t: datetime(dd.since)}) : t("还没有击杀记录");
    const [kk, kn] = count(kind === "raid");
    el.innerHTML = `<div class="awall"><div class="awhead"><span class="awtitle">${esc(t("小队副本进度"))}</span>` +
      `<span class="awsub">${esc(note)}</span>` +
      `<span class="awpts"><b>${kk}/${kn}</b><i>${esc(t("已击杀首领"))}</i></span></div>` +
      `<div class="awtabs">${[["dungeon", t("地下城"), count(false)], ["raid", t("团队副本"), count(true)]].map(([k, lb, [a, b]]) =>
        `<button data-dt="${k}" class="${k === kind ? "sel" : ""}">${esc(lb)} <b>${a}/${b}</b></button>`).join("")}` +
      `<span class="awhint">${esc(t("✓ 已击杀  ◉ 本次副本进度中已击杀"))}</span></div>` +
      `<div class="dscroll"><table class="dw"><thead><tr><th>${esc(t("首领"))}</th>${cs.map(c =>
        `<th style="color:${cc(c)}">${esc(c.name)} <span class="lv">${c.level}</span></th>`).join("")}</tr></thead>` +
      `<tbody>${body}</tbody></table></div>` +
      `<div class="dnote">${esc(t("资料：门户 api/dungeons（服务器击杀记录）+ Atlas 1.12 副本资料（guide/data/dungeons.json）+ bot/dungeon.py 打法"))}` +
      (X.portal_err ? ` · <span class="bad">${esc(t("艾泽拉斯观察室的副本数据取不到："))}${esc(X.portal_err)}</span>` : "") + `</div></div>`;
    const sc = el.querySelector(".dscroll");
    if (render.top != null && sc) sc.scrollTop = render.top;
    sc.onscroll = () => { render.top = sc.scrollTop; };
    el.onclick = e => {
      const q = s => e.target.closest && e.target.closest(s);
      let n;
      if ((n = q("[data-dt]"))) { put(K.tab, n.dataset.dt); render.top = 0; }
      else if ((n = q("[data-fl]"))) { const FL = get(K.fl, {}); FL[+n.dataset.fm] = +n.dataset.fl; put(K.fl, FL); }
      else if ((n = q("tr.zg"))) { const s = new Set(get(K.zfold, [])), z = n.dataset.z; s.has(z) ? s.delete(z) : s.add(z); put(K.zfold, [...s]); }
      else if ((n = q("tr.dg"))) {
        const o = get(K.open, {}), m = n.dataset.m, d = zones.flatMap(z => z.dungeons).find(x => String(x.map) === m);
        o[m] = !isOpen(d); put(K.open, o);
      } else if ((n = q("tr.dxh"))) {
        const o = get(K.dx, {}), m = n.dataset.dx, d = zones.flatMap(z => z.dungeons).find(x => String(x.map) === m);
        o[m] = !dxOpen(d); put(K.dx, o);
      } else if ((n = q("tr.bs.lt"))) {
        if (q("td.ok, td.na")) return;                  // 每人的格子保留自己的悬停
        const s = new Set(get(K.loot, [])), k = n.dataset.lk; s.has(k) ? s.delete(k) : s.add(k); put(K.loot, [...s]);
      } else return;
      render(D, el);
    };
  }
  const PORTAL_ICONS = "https://wow.agentnumber47.com/leaderboard/icons/";
  WD.tab({id: "dungeon", zh: "副本", order: 47, render});
})();
