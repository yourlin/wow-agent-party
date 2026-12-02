/* 战况室 (war room): fog-free zone map with our characters' live positions, 3-hour trails, quest targets,
   turn-in NPCs and deaths of the last 24 h. Data: D.x.war from dashboard/x_war.py; maps: assets/maps/. */
WD.add({
  "战况室": "War room", "全部": "All", "{l} 的小队": "{l}'s party", "区域": "Zone", "大陆": "Continent",
  "轨迹": "Trails", "任务目标": "Quest targets", "交任务": "Turn-ins", "死亡": "Deaths", "跟随": "Follow",
  "重置视图": "Reset view", "队员": "Characters", "近 24 小时死亡": "Deaths (last 24 h)", "没有死亡记录": "No deaths",
  "战斗中": "In combat", "已死亡": "Dead", "灵魂状态": "Ghost", "正常": "Idle", "离线": "Offline",
  "离线，最后位置 {m} 分钟前": "Offline, last position {m} min ago", "任务 {n}": "{n} quests",
  "3 小时移动 {d} 码": "Moved {d} yd in 3 h", "等级": "Level", "生命": "Health", "位置": "Position",
  "区域图": "Zone map", "线条 = 最近 3 小时轨迹": "lines = movement in the last 3 h", "可交": "ready",
  "未完成": "not done yet", "交任务 NPC": "Turn-in NPC", "击杀目标": "Kill", "收集": "Collect",
  "约 {n} 个刷新点": "about {n} spawn points", "相关角色": "Characters", "原因": "Cause",
  "滚轮缩放 · 拖拽平移 · 点击角色选中": "wheel zoom · drag pan · click a character to select",
  "双指缩放 · 拖动平移": "pinch zoom · drag pan", "还没有数据": "No data yet", "{h} 小时前": "{h} h ago",
  "{m} 分钟前": "{m} min ago", "刚刚": "just now", "攻击者 {n}": "{n} attackers", "在此地图外": "not on this map",
  "交任务（可交）": "Turn in (ready)", "交任务（未完成）": "Turn in (not ready)", "死亡（24 小时）": "Deaths (24 h)",
  "位置实时更新（每 10 秒）": "positions live (every 10 s)",
  "东部王国": "Eastern Kingdoms", "卡利姆多": "Kalimdor", "战场": "Battlegrounds", "整张大陆": "Whole continent",
  "上一级": "Up", "返回大陆地图（右键 / Esc）": "Back to the continent map (right-click / Esc)", "我的角色": "My characters",
  "另有 {n} 人在其他地图": "{n} on other maps", "点击打开这个区域": "click to open this zone",
  "播放": "Play", "暂停": "Pause", "回放": "Replay", "实时": "Live", "回放 {t}": "Replay {t}",
  "拖动时间轴回看最近 3 小时的移动路线": "drag the timeline to replay the last 3 hours of movement",
  "已走路线": "path so far", "之后的路线": "path after this", "回放时间": "Replay time",
});
(() => {
const LS = (k, d) => { try { const v = localStorage.getItem("war." + k); return v == null ? d : v; } catch (e) { return d; } };
const SV = (k, v) => { try { localStorage.setItem("war." + k, v); } catch (e) {} };
const S = {sel: LS("sel", ""), mode: LS("mode", "zone"), tr: LS("tr", "1") === "1", obj: LS("obj", "1") === "1",
           end: LS("end", "1") === "1", dth: LS("dth", "1") === "1", follow: false,
           s: 1, tx: 0, ty: 0, area: null, fit: true, view: null,
           rt: null, play: false, speed: +LS("speed", "60")};   // rt：回放到的时刻（epoch 秒），null = 实时
let X = null, H = null, EL = null, TIPS = [], TBASE = 0;

const CSS = `
#t-war{grid-template-columns:minmax(0,1fr) calc(var(--u)*30);gap:calc(var(--u)*1.2)}
#t-war .wr-main{gap:calc(var(--u)*.5);position:relative}
#t-war .wr-leg{position:absolute;left:calc(var(--u)*1 + 7px);bottom:calc(var(--u)*.8 + 7px);background:rgba(0,0,0,.72);border:1px solid #6b4f1d;border-radius:3px;padding:3px 8px;font-size:max(12px,calc(var(--u)*.82));color:#d8c9a3;pointer-events:none;line-height:1.5}
#t-war .wr-bar{display:flex;flex-wrap:wrap;gap:calc(var(--u)*.35);align-items:center;flex:none}
#t-war .wr-bar .sp{width:calc(var(--u)*.6)}
#t-war .wr-bar button{font:inherit;font-size:max(12px,calc(var(--u)*.9));cursor:pointer;color:#a08850;background:#1a1208;
  border:1px solid #6b4f1d;border-radius:2px;padding:calc(var(--u)*.15) calc(var(--u)*.6);white-space:nowrap}
#t-war .wr-bar button.on{background:#6b4f1d;color:#ffd100;border-color:#c9a14a}
#t-war .wr-bar button.c{border-left:3px solid var(--cc)}
#t-war .wr-bar button.c.on{color:var(--cc);background:#2c2010}
#t-war .wr-map{position:relative;flex:1 1 auto;min-height:0;overflow:hidden;background:#000;border:1px solid #3a2d14;
  cursor:grab;touch-action:none;user-select:none}
#t-war .wr-map.drag{cursor:grabbing}
#t-war .wr-img{position:absolute;left:0;top:0;transform-origin:0 0;pointer-events:none;image-rendering:auto}
#t-war .wr-svg{position:absolute;inset:0;width:100%;height:100%;overflow:hidden}
#t-war .wr-svg text{font:12px Georgia,"Songti SC",serif;paint-order:stroke;stroke:#000;stroke-width:3px;fill:#f2e6c9;
  pointer-events:none}
#t-war .wr-svg .tr{fill:none;stroke-width:2;opacity:.8;stroke-linejoin:round;stroke-linecap:round}
#t-war .wr-svg .tr.dim{opacity:.3}
#t-war .wr-svg .mo image,#t-war .wr-svg .me image,#t-war .wr-svg .md image{filter:drop-shadow(0 0 1.5px #000) drop-shadow(0 0 1px #000)}
#t-war .wr-svg .md circle{fill:rgba(0,0,0,.7);stroke-width:1.5}
#t-war .wr-svg .md text{font:12px Menlo,monospace;fill:#ff8a8a}
#t-war .wr-svg .wc{cursor:pointer}
#t-war .wr-svg .wc circle{stroke:#fff;stroke-width:2}
#t-war .wr-svg .wc.fight circle{stroke:#ff2a2a;stroke-width:3}
#t-war .wr-svg .wc.sel circle{stroke:#ffd100;stroke-width:3}
#t-war .wr-svg .wc.off{opacity:.55}
#t-war .wr-svg .wc.off circle{stroke-dasharray:3 2}
#t-war .wr-svg .wc.dim{opacity:.45}
#t-war .wr-svg .wc text{font-weight:bold;font-size:12px;fill:#fff}
#t-war .wr-svg .wc text.lv{fill:#ffd100}
#t-war .wr-leg b{color:#ffd100;font-weight:normal;font-size:1.1em}
#t-war .wr-leg i{display:inline-block;vertical-align:-.1em;margin:0 3px 0 8px}
#t-war .wr-leg i:first-child{margin-left:0}
#t-war .wr-leg .ic{width:16px;height:16px;vertical-align:-.3em;background:center/contain no-repeat;filter:drop-shadow(0 0 1px #000)}
#t-war .wr-leg .ln{width:14px;height:2px;background:#c9a14a}
#t-war .wr-leg .ring{width:9px;height:9px;border-radius:50%;border:2px solid #ff2a2a}
#t-war .wr-hint{position:absolute;right:6px;bottom:6px;font-size:max(12px,calc(var(--u)*.78));color:#a4967a;
  background:rgba(0,0,0,.6);padding:2px 6px;border-radius:3px;pointer-events:none}
#t-war .wr-side{gap:calc(var(--u)*.5)}
#t-war .wr-cards{flex:none;display:flex;flex-direction:column;gap:calc(var(--u)*.4)}
#t-war .wr-card{border:1px solid #3a2d14;border-left:3px solid var(--cc);background:rgba(0,0,0,.25);border-radius:2px;
  padding:calc(var(--u)*.35) calc(var(--u)*.55);cursor:pointer;display:grid;grid-template-columns:minmax(0,1fr) 38%;
  gap:calc(var(--u)*.6);align-items:stretch}
#t-war .wr-card .l{display:flex;flex-direction:column;justify-content:space-between;gap:calc(var(--u)*.2);min-width:0}
#t-war .wr-card.sel{border-color:#c9a14a;border-left-color:var(--cc);background:rgba(255,209,0,.07)}
#t-war .wr-card.dim{opacity:.6}
#t-war .wr-card .h{display:flex;align-items:center;gap:calc(var(--u)*.45);font-size:max(12px,calc(var(--u)*1.05));min-width:0;white-space:nowrap}
#t-war .wr-card .h .cicon-s{flex:none}
#t-war .wr-card .h b{font-weight:normal;flex:0 0 auto;max-width:62%;overflow:hidden;text-overflow:ellipsis}
#t-war .wr-card .h .lv{flex:none;color:#ffd100;font-size:max(12px,calc(var(--u)*.9))}
#t-war .wr-card .h .st{margin-left:auto;flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;font-size:max(12px,calc(var(--u)*.8))}
#t-war .wr-card .bars{display:grid;grid-template-rows:1fr 1fr;gap:calc(var(--u)*.25)}
#t-war .wr-card .bars.one{grid-template-rows:1fr}
#t-war .wr-card .bar{height:auto;min-height:calc(var(--u)*1.1)}
#t-war .wr-card .bar span{font-size:max(12px,calc(var(--u)*.75))}
#t-war .wr-card .f{display:flex;gap:calc(var(--u)*.6);color:#a4967a;font-size:max(12px,calc(var(--u)*.8));white-space:nowrap;min-width:0}
#t-war .wr-card .f>span{flex:none}
#t-war .wr-card .f .z{color:#d8c9a3;flex:0 0 auto;max-width:58%;overflow:hidden;text-overflow:ellipsis}
#t-war .wr-card .f .mv{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
#t-war .wr-card .f .qn{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
#t-war .wr-deaths{flex:1 1 auto;min-height:0;overflow:auto}
#t-war .wr-deaths td:nth-child(1){width:3.6em}
#t-war .wr-deaths td:nth-child(2){width:30%}
#t-war .wr-nav{display:inline-flex;gap:calc(var(--u)*.3);align-items:center}
#t-war .wr-nav select{font:inherit;font-size:max(12px,calc(var(--u)*.9));color:#ffd100;background:#1a1208;border:1px solid #6b4f1d;
  border-radius:2px;padding:calc(var(--u)*.1) calc(var(--u)*.3);max-width:calc(var(--u)*14)}
#t-war .wr-map.cont{cursor:pointer}
#t-war .wr-hover{position:absolute;pointer-events:none;background:rgba(0,0,0,.8);border:1px solid #c9a14a;color:#ffd100;
  padding:2px 8px;border-radius:3px;font-size:max(12px,calc(var(--u)*.95));white-space:nowrap;z-index:2}
#t-war .wr-hover small{display:block;color:#a4967a;font-size:max(12px,.8em)}
#t-war .wr-tl{display:flex;align-items:center;gap:calc(var(--u)*.5);flex:none;font-size:max(12px,calc(var(--u)*.9));color:#d8c9a3}
#t-war .wr-tl button,#t-war .wr-tl select{font:inherit;cursor:pointer;color:#ffd100;background:#1a1208;border:1px solid #6b4f1d;
  border-radius:2px;padding:calc(var(--u)*.15) calc(var(--u)*.6);white-space:nowrap}
#t-war .wr-tl button.on{background:#6b4f1d;border-color:#c9a14a}
#t-war .wr-tl input[type=range]{flex:1;min-width:0;accent-color:#c9a14a}
#t-war .wr-tl .tm{font-family:Menlo,monospace;min-width:5.2em;text-align:center}
#t-war .wr-rp{position:absolute;left:8px;top:8px;background:rgba(0,0,0,.75);border:1px solid #c9a14a;color:#ffd100;
  padding:2px 10px;border-radius:3px;font:bold max(12px,calc(var(--u)*1.1)) Menlo,monospace;pointer-events:none;z-index:2}
#t-war .wr-svg .tr.fut{opacity:.18;stroke-dasharray:4 3}
#t-war .wr-svg .tr.done{opacity:.95;stroke-width:2.6}
@media (max-width: 900px){
  #t-war .wr-map{flex:none;aspect-ratio:1002/668;height:auto}
  #t-war .wr-hint{display:none}
  #t-war .wr-leg{font-size:12px;padding:0 2px;position:static;border:0;background:none}
  #t-war .wr-bar button{font-size:12px;padding:5px 8px}
  #t-war .wr-cards,#t-war .wr-deaths{max-height:none;overflow:visible}
  /* 用户 2026-11-23「移动端文字超出宽度」：队员卡左半只有约 170px，「区域 / 任务数 / 3 小时移动」挤在一行被省略成「Redridge Mount… 任… 3 小时…」；
     死亡表的死因被省略成一行。窄屏允许换行 */
  #t-war .wr-card .f{flex-wrap:wrap;white-space:normal;row-gap:2px}
  #t-war .wr-card .f .z{max-width:100%;flex:0 1 auto}
  #t-war .wr-card .f .mv,#t-war .wr-card .f .qn{flex:none;overflow:visible;text-overflow:clip}
  #t-war .wr-deaths td{white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere;vertical-align:top}
  #t-war .wr-deaths td:nth-child(2){width:auto}
}`;

const esc = s => H.esc(s);
const bj = ts => new Date(ts * 1000).toLocaleTimeString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false}).slice(0, 5);
const agoS = s => s < 60 ? t("刚刚") : s < 3600 ? t("{m} 分钟前", {m: Math.floor(s / 60)}) : t("{h} 小时前", {h: Math.floor(s / 3600)});
const col = c => (H.CC && H.CC[c.cls]) || "#ccc";
/* 用户 2026-11-24「地点名要支持中文地名」：地图区域 id → [英文名, 中文名]（和观察室作战室同一张表）。
   index.json 里的 name 是贴图名（Barrens、Elwynn），页面上按语言显示这里的名字；角色卡、死亡记录里服务端送来的
   英文区域名也按这张表换成中文 */
const ZONES = {
  1: ["Dun Morogh", "丹莫罗"], 3: ["Badlands", "荒芜之地"], 4: ["Blasted Lands", "诅咒之地"], 8: ["Swamp of Sorrows", "悲伤沼泽"],
  10: ["Duskwood", "暮色森林"], 11: ["Wetlands", "湿地"], 12: ["Elwynn Forest", "艾尔文森林"], 14: ["Durotar", "杜隆塔尔"],
  15: ["Dustwallow Marsh", "尘泥沼泽"], 16: ["Azshara", "艾萨拉"], 17: ["The Barrens", "贫瘠之地"], 28: ["Western Plaguelands", "西瘟疫之地"],
  33: ["Stranglethorn Vale", "荆棘谷"], 36: ["Alterac Mountains", "奥特兰克山脉"], 38: ["Loch Modan", "洛克莫丹"], 40: ["Westfall", "西部荒野"],
  41: ["Deadwind Pass", "逆风小径"], 44: ["Redridge Mountains", "赤脊山"], 45: ["Arathi Highlands", "阿拉希高地"],
  46: ["Burning Steppes", "燃烧平原"], 47: ["The Hinterlands", "辛特兰"], 51: ["Searing Gorge", "灼热峡谷"], 85: ["Tirisfal Glades", "提瑞斯法林地"],
  130: ["Silverpine Forest", "银松森林"], 139: ["Eastern Plaguelands", "东瘟疫之地"], 141: ["Teldrassil", "泰达希尔"], 148: ["Darkshore", "黑海岸"],
  215: ["Mulgore", "莫高雷"], 267: ["Hillsbrad Foothills", "希尔斯布莱德丘陵"], 331: ["Ashenvale", "灰谷"], 357: ["Feralas", "菲拉斯"],
  361: ["Felwood", "费伍德森林"], 400: ["Thousand Needles", "千针石林"], 405: ["Desolace", "凄凉之地"], 406: ["Stonetalon Mountains", "石爪山脉"],
  440: ["Tanaris", "塔纳利斯"], 490: ["Un'Goro Crater", "安戈洛环形山"], 493: ["Moonglade", "月光林地"], 618: ["Winterspring", "冬泉谷"],
  1377: ["Silithus", "希利苏斯"], 1497: ["Undercity", "幽暗城"], 1519: ["Stormwind City", "暴风城"], 1537: ["Ironforge", "铁炉堡"],
  1637: ["Orgrimmar", "奥格瑞玛"], 1638: ["Thunder Bluff", "雷霆崖"], 1657: ["Darnassus", "达纳苏斯"],
  2597: ["Alterac Valley", "奥特兰克山谷"], 3277: ["Warsong Gulch", "战歌峡谷"], 3358: ["Arathi Basin", "阿拉希盆地"],
  // 不是地图区域、但会出现在角色卡 / 死亡记录里的地名（副本、起始区）
  1581: ["The Deadmines", "死亡矿井"], 717: ["The Stockade", "暴风城监狱"], 9: ["Northshire Valley", "北郡山谷"],
  132: ["Coldridge Valley", "寒脊山谷"], 2257: ["Deeprun Tram", "矿道地铁"], 718: ["Wailing Caverns", "哀嚎洞穴"],
  209: ["Shadowfang Keep", "影牙城堡"], 719: ["Blackfathom Deeps", "黑暗深渊"],
};
const ZONE_ZH = Object.fromEntries(Object.values(ZONES));
const zoneT = s => (WD.lang === "en" || !s) ? s : (ZONE_ZH[s] || (H.ZONE && H.ZONE[s]) || s);
/* 服务端送来的游戏名称（任务、怪物、物品）按 D.zn 换成中文：H.esc 已经会换，但它对「Spotted Sunfish 1/10」这种带数字的
   整串不认，所以名字单独换好再和数字拼起来。去掉 H.esc 加的转义，标签函数会再转义一次 */
const gname = s => s ? H.esc(s).replace(/&(amp|lt|gt|quot);/g, (m, k) => ({amp: "&", lt: "<", gt: ">", quot: '"'}[k])) : s;
function tip(n, L, c) { TIPS.push({n, L: (L || []).filter(x => x != null && x !== ""), c}); return `data-tt="w${TIPS.length - 1}"`; }
function tipHTML(x) {
  return `<div class="tn" style="color:${x.c || "#ffd100"}">${esc(x.n)}</div>` + x.L.map(l => Array.isArray(l)
    ? `<div class="tl"><span style="color:#ffd100;white-space:nowrap">${esc(l[0])}</span><span style="text-align:right">${esc(l[1])}</span></div>`
    : `<div class="tl"><span>${esc(l)}</span></div>`).join("");
}
function showTip(e) {
  const n = e.target.closest && e.target.closest('[data-tt^="w"]'), tp = document.getElementById("tip");
  if (!n || !tp) return;
  const x = TIPS[+n.dataset.tt.slice(1)];
  if (!x) return;
  tp.innerHTML = tipHTML(x); tp.style.display = "block";
  const w = tp.offsetWidth, h = tp.offsetHeight;
  let px = e.clientX + 16, py = e.clientY + 14;
  if (px + w > innerWidth - 4) px = e.clientX - w - 12;
  if (px < 4) px = Math.max(4, (innerWidth - w) / 2);
  if (py + h > innerHeight - 4) py = Math.max(4, innerHeight - h - 4);
  tp.style.left = px + "px"; tp.style.top = py + "px";
}

/* which characters are selected, which one the map follows, and which map area is shown */
function selected() {
  const cs = X.chars;
  if (S.sel.startsWith("c:")) { const c = cs.find(x => x.name === S.sel.slice(2)); if (c) return {names: [c.name], focus: c}; }
  if (S.sel.startsWith("p:")) {
    const p = X.parties.find(x => x.leader === S.sel.slice(2));
    if (p) return {names: p.members, focus: cs.find(x => x.name === p.leader && x.area != null) || cs.find(x => p.members.includes(x.name) && x.area != null)};
  }
  return {names: cs.map(x => x.name), focus: cs.find(x => x.ok && x.area != null) || cs.find(x => x.area != null)};
}
function pickArea(focus) {
  if (S.view != null && X.areas[S.view]) return X.areas[S.view];      // browsing, like the game's world map
  let a = focus && X.areas[focus.area];
  if (a && S.mode === "continent") a = Object.values(X.areas).find(x => x.map === a.map && x.area === 0) || a;
  return a || Object.values(X.areas)[0] || null;
}
/* map browsing (wowwebapps PR #10): continent -> zone dropdowns; on a continent map the zone under the pointer is
   named and a click opens it; right-click / Esc / "Up" goes back to the continent; "My characters" follows the party
   again. Maps 0 and 1 are the two continents; anything else (battlegrounds) has no continent map. */
const CONT = [[0, "东部王国"], [1, "卡利姆多"], [-1, "战场"]];
const contOf = a => a.map === 0 || a.map === 1 ? a.map : -1;
const areaName = a => {
  if (!a.area) return t(CONT.find(c => c[0] === a.map)[1]);
  const z = ZONES[a.area];
  return z ? z[WD.lang === "en" ? 0 : 1] : t(a.name);
};
const contMap = cont => Object.values(X.areas).find(a => a.area === 0 && a.map === cont);
function zonesOf(cont) {
  return Object.values(X.areas).filter(a => a.area && contOf(a) === cont)
    .sort((p, q) => areaName(p).localeCompare(areaName(q), WD.lang === "en" ? "en" : "zh-CN"));
}
function zoneAt(a, u, v) {          // continent rectangles overlap: take the one whose centre is nearest
  const y = a.left - u / X.w * (a.left - a.right), x = a.top - v / X.h * (a.top - a.bottom);
  let best = null;
  for (const z of Object.values(X.areas)) {
    if (!z.area || z.map !== a.map || x > z.top || x < z.bottom || y > z.left || y < z.right) continue;
    const d = ((z.top + z.bottom) / 2 - x) ** 2 + ((z.left + z.right) / 2 - y) ** 2;
    if (!best || d < best[0]) best = [d, z];
  }
  return best && best[1];
}
function view(id) { S.view = id; S.follow = false; S.fit = true; render({x: {war: X}}, EL); }
function up(a) { const c = a && a.area ? contMap(a.map) : null; if (c) view(c.id); }
function navBar(a) {
  const cont = contOf(a), whole = contMap(cont);
  const opt = (v, label, sel) => `<option value="${v}"${sel ? " selected" : ""}>${esc(label)}</option>`;
  return `<span class="wr-nav"><select data-nav="cont">${CONT.filter(([m]) => m < 0 ? zonesOf(-1).length : contMap(m))
      .map(([m, k]) => opt(m, t(k), m === cont)).join("")}</select>` +
    `<select data-nav="zone">${whole ? opt(whole.id, t("整张大陆"), a.id === whole.id) : ""}` +
    zonesOf(cont).map(z => opt(z.id, areaName(z), z.id === a.id)).join("") + `</select>` +
    (a.area && whole ? `<button data-wb="up" title="${esc(t("返回大陆地图（右键 / Esc）"))}">▲ ${esc(t("上一级"))}</button>` : "") +
    (S.view != null ? `<button data-wb="home">⌖ ${esc(t("我的角色"))}</button>` : "") + `</span>`;
}
const proj = (a, x, y) => [(a.left - y) / (a.left - a.right) * X.w, (a.top - x) / (a.top - a.bottom) * X.h];

function geom(box) {
  const W = box.clientWidth, Hh = box.clientHeight, f = Math.min(W / X.w, Hh / X.h);
  return {W, H: Hh, f, ox: (W - X.w * f) / 2, oy: (Hh - X.h * f) / 2};
}
const scr = (g, u, v) => [g.ox + S.tx + u * g.f * S.s, g.oy + S.ty + v * g.f * S.s];

/* frame the selected characters (on area change or a new selection) */
function fitView(g, a, names) {
  const pts = X.chars.filter(c => names.includes(c.name) && c.map === a.map && c.x != null).map(c => proj(a, c.x, c.y))
    .filter(([u, v]) => u >= 0 && v >= 0 && u <= X.w && v <= X.h);
  S.s = 1; S.tx = S.ty = 0; S.cu = null;
  if (!pts.length || a.area === 0 && names.length === X.chars.length) return;
  const us = pts.map(p => p[0]), vs = pts.map(p => p[1]);
  const bw = Math.max(140, Math.max(...us) - Math.min(...us)) * 1.5, bh = Math.max(95, Math.max(...vs) - Math.min(...vs)) * 1.5;
  S.s = Math.max(1, Math.min(a.area === 0 ? 3 : 2, Math.min(g.W / (bw * g.f), g.H / (bh * g.f))));
  center(g, (Math.max(...us) + Math.min(...us)) / 2, (Math.max(...vs) + Math.min(...vs)) / 2);
}
function center(g, u, v) {
  S.cu = u; S.cv = v;
  S.tx = g.W / 2 - g.ox - u * g.f * S.s; S.ty = g.H / 2 - g.oy - v * g.f * S.s;
  clampPan(g);
}
function clampPan(g) {   // the zoomed map always covers the box (or sits centred where it is smaller)
  const mw = X.w * g.f * S.s, mh = X.h * g.f * S.s;
  S.tx = mw >= g.W ? Math.min(-g.ox, Math.max(g.W - g.ox - mw, S.tx)) : (g.W - mw) / 2 - g.ox;
  S.ty = mh >= g.H ? Math.min(-g.oy, Math.max(g.H - g.oy - mh, S.ty)) : (g.H - mh) / 2 - g.oy;
  if (S.s === 1) { S.tx = 0; S.ty = 0; }
}

function svg(a, g, sel) {
  TIPS.length = TBASE;
  const on = new Set(sel.names), out = [], inView = (x, y) => x > -40 && y > -40 && x < g.W + 40 && y < g.H + 40;
  const P = (x, y) => scr(g, ...proj(a, x, y));
  const zoomed = S.s >= 1.6 || a.area !== 0;
  const LB = [];   // placed label boxes: move a label down until it does not overlap an earlier one
  const lab = (u, v, s) => {
    const w = String(s).length * 6.8 + 4;
    // 用户 2026-11-23「移动端文字超出宽度」：标签放在标记右边会伸出地图右缘被裁掉（「Spotted Sunfish 1/10」「Oslow's Toolbox」），
    // 右边放不下、左边放得下时改放左边（text-anchor:end）
    const flip = u + 9 + w > g.W - 2 && u - 9 - w > 2, x = flip ? u - 9 - w : u + 9;
    let y = v + 4;
    for (let i = 0; i < 6 && LB.some(b => x < b[0] + b[2] && b[0] < x + w && Math.abs(b[1] - y) < 12); i++) y += 12;
    LB.push([x, y, w]);
    return `<text x="${flip ? -9 : 9}" y="${(y - v).toFixed(1)}"${flip ? ' text-anchor="end"' : ""}>${esc(s)}</text>`;
  };
  const rpAgo = S.rt != null ? X.now - S.rt : null;     // 回放：这一刻离数据时刻多少秒（轨迹点是 [秒前, 地图, x, y]）
  if (S.tr) for (const c of X.chars) {
    const tr = (X.trails[c.name] || []).filter(p => p[1] === a.map);
    if (tr.length < 2) continue;
    const path = pts => {
      let d = "";
      pts.forEach((p, i) => {
        const q = pts[i - 1], jump = !q || q[0] - p[0] > 300 || Math.hypot(p[2] - q[2], p[3] - q[3]) > 250;
        const [u, v] = P(p[2], p[3]);
        d += `${jump ? "M" : "L"}${u.toFixed(1)},${v.toFixed(1)}`;
      });
      return d;
    };
    if (rpAgo == null) {
      out.push(`<path class="tr${on.has(c.name) ? "" : " dim"}" d="${path(tr)}" stroke="${col(c)}"/>`);
      continue;
    }
    // 回放：已走过的路线（到回放时刻为止，末端接到插值位置）实线，之后的路线淡虚线
    const head = posAt(c, rpAgo);
    const done = tr.filter(p => p[0] >= rpAgo), fut = tr.filter(p => p[0] < rpAgo);
    if (head && head[0] === a.map) { done.push([rpAgo, a.map, head[1], head[2]]); fut.unshift([rpAgo, a.map, head[1], head[2]]); }
    if (fut.length > 1) out.push(`<path class="tr fut${on.has(c.name) ? "" : " dim"}" d="${path(fut)}" stroke="${col(c)}"/>`);
    if (done.length > 1) out.push(`<path class="tr done${on.has(c.name) ? "" : " dim"}" d="${path(done)}" stroke="${col(c)}"/>`);
  }
  const marks = X.marks.filter(m => m.map === a.map && m.who.some(n => on.has(n)) && (m.k === "obj" ? S.obj : S.end));
  const vis = marks.map(m => [m, P(m.x, m.y)]).filter(([, p]) => inView(...p));
  const label = zoomed && vis.length <= 24;
  for (const [m, [u, v]] of vis) {
    const who = m.who.join(", ");
    // 用户 2026-11-24「用更形象的图标，风格遵从游戏」：游戏自己的图（wowwebapps tools/build_map_icons.py 从 1.12 客户端取出）——
    // 击杀目标 = 攻击光标（剑），收集 = 拾取光标（口袋），交任务 = NPC 头上的黄色 ?（未完成是灰色 ?），死亡 = 骷髅
    if (m.k === "obj") {
      const tt = tip(m.q, [[m.kind === "kill" ? t("击杀目标") : t("收集"), `${m.t} ${m.have}/${m.need}`],
        m.n ? t("约 {n} 个刷新点", {n: m.n}) : "", [t("相关角色"), who]], "#ff7a5a");
      out.push(`<g class="mo" transform="translate(${u.toFixed(1)},${v.toFixed(1)})" ${tt}>` +
        `<image href="assets/icons/map/${m.kind === "kill" ? "kill" : "collect"}.png" x="-9" y="-9" width="18" height="18"/>` +
        (label ? lab(u, v, `${gname(m.t)} ${m.have}/${m.need}`) : "") + `</g>`);
    } else {
      const tt = tip(m.q, [[t("交任务 NPC"), m.done ? t("可交") : t("未完成")], [t("相关角色"), who]], m.done ? "#ffd100" : "#b0a890");
      out.push(`<g class="me${m.done ? "" : " no"}" transform="translate(${u.toFixed(1)},${v.toFixed(1)})" ${tt}>` +
        `<image href="assets/icons/map/${m.done ? "turnin" : "turnin_no"}.png" x="-9" y="-9" width="18" height="18"/>` +
        (label && m.done ? lab(u, v, gname(m.q)) : "") + `</g>`);
    }
  }
  if (S.dth) for (const d of X.deaths) {
    if (d.map !== a.map || !on.has(d.name)) continue;
    if (S.rt != null && d.ts > S.rt) continue;           // 回放：只显示到回放时刻为止的死亡
    const [u, v] = P(d.x, d.y);
    if (!inView(u, v)) continue;
    const c = X.chars.find(x => x.name === d.name) || {cls: d.cls};
    const tt = tip(`${d.name} · ${t("死亡")}`, [[bj(d.ts), agoS(X.now - d.ts)], [t("原因"), d.cause], [t("位置"), zoneT(d.zone)],
      d.lvl ? [t("等级"), d.lvl] : ""], "#ff6b6b");
    out.push(`<g class="md" transform="translate(${u.toFixed(1)},${v.toFixed(1)})" ${tt}><circle r="9" stroke="${col(c)}"/>` +
      `<image href="assets/icons/map/death.png" x="-8" y="-8" width="16" height="16"/>` +
      (label && S.s >= 2 ? lab(u, v, bj(d.ts)) : "") + `</g>`);
  }
  // characters last, on top; stack the labels of characters standing on the same spot
  const placed = [];
  const chars = replayChars().filter(c => c.map === a.map && c.x != null).map(c => [c, P(c.x, c.y)])
    .sort((p, q) => (on.has(p[0].name) ? 1 : 0) - (on.has(q[0].name) ? 1 : 0));
  for (const [c, [u, v]] of chars) {
    if (!inView(u, v)) continue;
    // labels of characters within 28 px of an earlier one stack under that one's label
    const anc = placed.find(p => Math.hypot(p[0] - u, p[1] - v) < 28);
    let lx = 11, ly = 4;
    if (anc) {
      anc[2]++; lx = anc[0] + 11 - u; ly = anc[1] + 4 + anc[2] * 14 - v;
      if (v + ly > g.H - 4) ly = anc[1] + 4 - anc[2] * 14 - v;
    } else placed.push([u, v, 0]);
    const isSel = S.sel === "c:" + c.name, st = state(c);
    const cls = ["wc", isSel ? "sel" : "", c.combat ? "fight" : "", c.ok ? "" : "off", on.has(c.name) ? "" : "dim"].join(" ");
    const tt = tip(c.name, [[t("等级"), c.lvl ?? "—"], [t("生命"), c.hp != null ? c.hp + "%" : "—"], st[0],
      c.attackers ? t("攻击者 {n}", {n: c.attackers}) : "", [t("位置"), zoneT(c.zone) || ""],
      c.stale ? t("离线，最后位置 {m} 分钟前", {m: Math.round(c.stale / 60)}) : ""], col(c));
    out.push(`<g class="${cls}" transform="translate(${u.toFixed(1)},${v.toFixed(1)})" data-wc="${esc(c.name)}" ${tt}>` +
      `<circle r="${isSel ? 8 : 6.5}" fill="${col(c)}"/>` +
      `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}">${esc(c.name.replace("Linyesh", ""))} <tspan class="lv">${c.lvl ?? ""}</tspan></text></g>`);
  }
  return out.join("");
}
/* ---------- 时间回放（用户 2026-11-20：战况室要支持时间播放、移动线路） ---------- */
// 某个角色在「ago 秒前」的位置 [地图, x, y]：在相邻两个轨迹点之间线性插值；换地图 / 炉石飞行这类跳变不插值
function posAt(c, ago) {
  const tr = X.trails[c.name] || [];
  if (!tr.length || ago > tr[0][0]) return null;           // 那时还没有记录
  for (let i = 0; i < tr.length - 1; i++) {
    const p = tr[i], q = tr[i + 1];
    if (ago <= p[0] && ago >= q[0]) {
      if (p[1] !== q[1] || p[0] - q[0] > 300 || Math.hypot(q[2] - p[2], q[3] - p[3]) > 250)
        return ago - q[0] < p[0] - ago ? [q[1], q[2], q[3]] : [p[1], p[2], p[3]];
      const f = p[0] === q[0] ? 1 : (p[0] - ago) / (p[0] - q[0]);
      return [p[1], p[2] + (q[2] - p[2]) * f, p[3] + (q[3] - p[3]) * f];
    }
  }
  const z = tr[tr.length - 1];
  return [z[1], z[2], z[3]];
}
// 回放时角色画在回放时刻的位置（不显示战斗 / 离线等实时状态）；实时就是原数据
function replayChars() {
  if (S.rt == null) return X.chars;
  const ago = X.now - S.rt;
  return X.chars.map(c => { const p = posAt(c, ago); return p ? {...c, map: p[0], x: p[1], y: p[2], combat: false, ok: true, stale: 0} : null; })
    .filter(Boolean);
}
const span = () => Math.min(X.trail_s || 10800, Math.max(60, ...Object.values(X.trails).map(t => t.length ? t[0][0] : 0)));
function tlHTML() {
  const sp = span(), v = S.rt == null ? sp : Math.round(S.rt - (X.now - sp));
  return `<div class="wr-tl" title="${esc(t("拖动时间轴回看最近 3 小时的移动路线"))}">
    <button data-tl="play">${S.play ? "❚❚ " + esc(t("暂停")) : "▶ " + esc(t("播放"))}</button>
    <input type="range" min="0" max="${sp}" step="10" value="${v}" data-tl="seek">
    <span class="tm">${S.rt == null ? esc(t("实时")) : bj(S.rt)}</span>
    <select data-tl="speed">${[30, 60, 120, 300, 600].map(x => `<option value="${x}"${x === S.speed ? " selected" : ""}>×${x}</option>`).join("")}</select>
    <button data-tl="live" class="${S.rt == null ? "on" : ""}">● ${esc(t("实时"))}</button></div>`;
}
function tlSync() {      // 播放时只改时间轴和地图，不重建整页
  if (!EL) return;
  const r = EL.querySelector('.wr-tl input[data-tl="seek"]'), tm = EL.querySelector(".wr-tl .tm"), ov = EL.querySelector(".wr-rp");
  const sp = span();
  if (r) { r.max = sp; r.value = S.rt == null ? sp : Math.round(S.rt - (X.now - sp)); }
  if (tm) tm.textContent = S.rt == null ? t("实时") : bj(S.rt);
  if (ov) { ov.hidden = S.rt == null; ov.textContent = S.rt == null ? "" : t("回放 {t}", {t: new Date(S.rt * 1000).toLocaleTimeString("zh-CN", {timeZone: "Asia/Shanghai", hour12: false})}); }
  const pb = EL.querySelector('.wr-tl button[data-tl="play"]');
  if (pb) pb.textContent = S.play ? "❚❚ " + t("暂停") : "▶ " + t("播放");
  const lb = EL.querySelector('.wr-tl button[data-tl="live"]');
  if (lb) lb.classList.toggle("on", S.rt == null);
}
let lastTick = 0;
setInterval(() => {
  const now = performance.now(), dt = lastTick ? (now - lastTick) / 1000 : 0;
  lastTick = now;
  if (!S.play || !X || S.rt == null) return;
  S.rt += dt * S.speed;
  if (S.rt >= X.now) { S.rt = null; S.play = false; }      // 播到现在：回到实时
  tlSync(); later();
}, 100);
function bindTL(el) {
  el.querySelectorAll(".wr-tl [data-tl]").forEach(n => {
    const k = n.dataset.tl;
    if (k === "play") n.onclick = () => {
      if (!S.play && S.rt == null) S.rt = X.now - span();   // 实时状态点播放：从最早的记录开始
      S.play = !S.play; tlSync(); later();
    };
    else if (k === "live") n.onclick = () => { S.rt = null; S.play = false; tlSync(); later(); };
    else if (k === "speed") n.onchange = () => { S.speed = +n.value; SV("speed", n.value); };
    else if (k === "seek") n.oninput = () => {
      const sp = span(), v = +n.value;
      S.rt = v >= sp ? null : X.now - sp + v;
      if (S.rt == null) S.play = false;
      tlSync(); later();
    };
  });
}

function state(c) {
  if (!c.ok) return [t("离线"), "dim"];
  if (c.life === "dead") return [t("已死亡"), "red"];
  if (c.life === "ghost" || c.life === "spirit") return [t("灵魂状态"), "red"];
  if (c.combat) return [t("战斗中"), "red"];
  return [t("正常"), "grn"];
}

function card(c, on) {
  const st = state(c), pw = c.pw || {}, pwp = pw.m ? pw.c / pw.m * 100 : 0;
  const PWC = {mana: ["var(--mp1)", "var(--mp2)"], rage: ["var(--rg1)", "var(--rg2)"], energy: ["var(--en1)", "var(--en2)"]}[pw.t] || ["#666", "#333"];
  const isSel = S.sel === "c:" + c.name;
  return `<div class="wr-card${isSel ? " sel" : ""}${on ? "" : " dim"}" data-wc="${esc(c.name)}" style="--cc:${col(c)}">
    <div class="l">
      <div class="h">${H.CIC(c.cls)}<b style="color:${col(c)}">${esc(c.name)}</b><span class="lv">Lv ${c.lvl ?? "—"}</span>
        <span class="st ${st[1]}">${esc(c.stale ? t("离线，最后位置 {m} 分钟前", {m: Math.round(c.stale / 60)}) : st[0])}${c.attackers ? " · " + t("攻击者 {n}", {n: c.attackers}) : ""}</span></div>
      <div class="f"><span class="z">${esc(zoneT(c.zone) || "—")}</span><span class="qn">${t("任务 {n}", {n: c.quests})}</span>
        <span class="mv">${t("3 小时移动 {d} 码", {d: (c.walked || 0).toLocaleString()})}</span></div>
    </div>
    <div class="bars${pw.m ? "" : " one"}">${H.bar(c.hp ?? 0, "var(--hp1)", "var(--hp2)", c.hp != null ? `${t("生命")} ${c.hp}%` : "—")}
    ${pw.m ? H.bar(pwp, PWC[0], PWC[1], `${pw.c} / ${pw.m}`) : ""}</div>
  </div>`;
}

function render(D, el) {
  H = WD.h; EL = el;
  if (!document.getElementById("wd-css-war")) {
    const s = document.createElement("style"); s.id = "wd-css-war"; s.textContent = CSS; document.head.appendChild(s);
  }
  X = D.x && D.x.war;
  if (!X || X.error || !X.chars) {
    el.innerHTML = `<div class="pan frame" style="grid-column:1/-1"><div class="empty">${esc(X && X.error ? X.error : t("还没有数据"))}</div></div>`;
    X = null; return;
  }
  TIPS = [];
  const sel = selected(), a = pickArea(sel.focus), on = new Set(sel.names);
  const b = (k, isOn, label, extra) => `<button data-wb="${esc(k)}" class="${isOn ? "on" : ""} ${extra || ""}">${esc(label)}</button>`;
  const bar = [b("sel:", S.sel === "", t("全部"))]
    .concat(X.parties.filter(p => p.members.length > 1).map(p => b("sel:p:" + p.leader, S.sel === "p:" + p.leader, t("{l} 的小队", {l: p.leader.replace("Linyesh", "")}))))
    .concat(X.chars.map(c => `<button data-wb="sel:c:${esc(c.name)}" class="c ${S.sel === "c:" + c.name ? "on" : ""}" style="--cc:${col(c)}">${esc(c.name.replace("Linyesh", ""))}</button>`))
    .concat(['<span class="sp"></span>', a ? navBar(a) : "", b("mode:zone", S.view == null && S.mode === "zone", t("区域")),
      b("mode:continent", S.view == null && S.mode === "continent", t("大陆")),
      '<span class="sp"></span>', b("tr", S.tr, t("轨迹")), b("obj", S.obj, t("任务目标")), b("end", S.end, t("交任务")), b("dth", S.dth, t("死亡")),
      b("follow", S.follow, t("跟随")), b("reset", false, t("重置视图"))]).join("");
  const deaths = X.deaths.filter(d => on.has(d.name)).slice().reverse();
  const phone = matchMedia("(max-width: 900px)").matches;
  const away = a ? X.chars.filter(c => c.map != null && c.map !== a.map).length : 0;
  el.innerHTML = `<div class="pan frame wr-main">
      <div class="ph"><h3 class="title">${t("战况室")}</h3><span class="sub">${esc(a ? areaName(a) : "")} · ${t("位置实时更新（每 10 秒）")}</span></div>
      <div class="wr-bar">${bar}</div>
      ${tlHTML()}
      <div class="wr-map${a && !a.area ? " cont" : ""}">${a ? `<img class="wr-img" src="assets/maps/${encodeURIComponent(a.file)}" alt="" draggable="false">` : ""}
        <svg class="wr-svg"></svg><div class="wr-hover" hidden></div><div class="wr-rp" hidden></div>
        <div class="wr-hint">${phone ? t("双指缩放 · 拖动平移") : t("滚轮缩放 · 拖拽平移 · 点击角色选中")}</div></div>
      <div class="wr-leg"><b>${esc(a ? areaName(a) : "")}</b>${away ? ` · ${esc(t("另有 {n} 人在其他地图", {n: away}))}` : ""}<br><i class="ic" style="background-image:url('assets/icons/map/kill.png')"></i>${t("击杀目标")}<i class="ic" style="background-image:url('assets/icons/map/collect.png')"></i>${t("收集")}<i class="ic" style="background-image:url('assets/icons/map/turnin.png')"></i>${t("交任务（可交）")}<i class="ic" style="background-image:url('assets/icons/map/turnin_no.png')"></i>${t("交任务（未完成）")}<br>
          <i class="ic" style="background-image:url('assets/icons/map/death.png')"></i>${t("死亡（24 小时）")}<i class="ring"></i>${t("战斗中")}<i class="ln"></i>${t("线条 = 最近 3 小时轨迹")}</div>
    </div>
    <div class="pan frame wr-side">
      <div class="ph"><h3 class="title">${t("队员")}</h3><span class="sub">${sel.names.length} / ${X.chars.length}</span></div>
      <div class="wr-cards">${X.chars.map(c => card(c, on.has(c.name))).join("")}</div>
      <div class="ph"><h3 class="title">${t("近 24 小时死亡")}</h3><span class="sub">${deaths.length}</span></div>
      <div class="wr-deaths">${deaths.length ? `<table class="dtab dl">${deaths.map(d => `<tr ${tip(`${d.name} · ${t("死亡")}`, [[bj(d.ts), agoS(X.now - d.ts)], [t("原因"), d.cause], [t("位置"), zoneT(d.zone)]], "#ff6b6b")}>` +
        `<td>${bj(d.ts)}</td><td style="color:${col(X.chars.find(c => c.name === d.name) || d)}">${esc(d.name.replace("Linyesh", ""))}</td><td>${esc(d.cause)}</td></tr>`).join("")}</table>`
        : `<div class="empty">${t("没有死亡记录")}</div>`}</div>
    </div>`;
  TBASE = TIPS.length;
  if (a && a.id !== S.area) { S.area = a.id; S.fit = true; }
  bind(el);
  bindTL(el); tlSync();
  if (el.offsetWidth) draw(D, el);
}

function redraw() {
  if (!X || !EL) return;
  const box = EL.querySelector(".wr-map"), img = EL.querySelector(".wr-img"), sv = EL.querySelector(".wr-svg");
  if (!box || !box.clientWidth) return;
  const sel = selected(), a = pickArea(sel.focus);
  if (!a) return;
  const g = geom(box);
  if (S.fit) { fitView(g, a, sel.names); S.fit = false; }
  else if (S.cu != null) center(g, S.cu, S.cv);
  if (S.follow && sel.focus) {
    const f = S.rt != null ? replayChars().find(c => c.name === sel.focus.name) : sel.focus;
    if (f && f.map === a.map && f.x != null) center(g, ...proj(a, f.x, f.y));
  }
  if (img) {
    img.style.width = X.w * g.f + "px"; img.style.height = X.h * g.f + "px";
    img.style.transform = `translate(${g.ox + S.tx}px,${g.oy + S.ty}px) scale(${S.s})`;
  }
  sv.setAttribute("viewBox", `0 0 ${g.W} ${g.H}`);
  sv.innerHTML = svg(a, g, sel);
}
function draw(D, el) { EL = el; redraw(); }

let raf = 0;
const later = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; redraw(); }); };
function act(k) {
  if (k === "up") { const sel = selected(); return up(pickArea(sel.focus)); }
  if (k === "home") { S.view = null; S.fit = true; return render({x: {war: X}}, EL); }
  if (k.startsWith("sel:")) { const v = k.slice(4); S.sel = S.sel === v && v ? "" : v; SV("sel", S.sel); S.fit = true; S.view = null; }
  else if (k.startsWith("mode:")) { S.mode = k.slice(5); SV("mode", S.mode); S.view = null; S.fit = true; }
  else if (k === "follow") S.follow = !S.follow;
  else if (k === "reset") { S.s = 1; S.tx = S.ty = 0; S.cu = null; S.follow = false; }
  else { S[k] = !S[k]; SV(k, S[k] ? "1" : "0"); }
  render({x: {war: X}}, EL);
}
function bind(el) {
  el.querySelectorAll(".wr-bar button").forEach(n => n.onclick = () => act(n.dataset.wb));
  el.querySelectorAll(".wr-nav select").forEach(s => s.onchange = () => {
    if (s.dataset.nav === "zone") return view(+s.value);
    const cont = +s.value, m = contMap(cont) || zonesOf(cont)[0];
    if (m) view(m.id);
  });
  el.querySelectorAll(".wr-card").forEach(n => n.onclick = () => act("sel:c:" + n.dataset.wc));
  el.onmouseover = showTip;
  el.ontouchstart = e => { const p = e.touches[0]; if (p) showTip({target: e.target, clientX: p.clientX, clientY: p.clientY}); };
  const box = el.querySelector(".wr-map");
  if (!box) return;
  const cur = pickArea(selected().focus), hov = box.querySelector(".wr-hover");
  // on a continent map: name the zone under the pointer, a click (not a drag) opens it, right-click goes up
  const zoneUnder = e => {
    if (!cur || cur.area) return null;
    const r = box.getBoundingClientRect(), g = geom(box);
    const u = (e.clientX - r.left - g.ox - S.tx) / (g.f * S.s), v = (e.clientY - r.top - g.oy - S.ty) / (g.f * S.s);
    return u < 0 || v < 0 || u > X.w || v > X.h ? null : zoneAt(cur, u, v);
  };
  box.oncontextmenu = e => { e.preventDefault(); up(cur); };
  box.onpointerleave = () => { if (hov) hov.hidden = true; };
  box.addEventListener("pointermove", e => {
    if (!hov || pts.size) return;
    const z = zoneUnder(e);
    hov.hidden = !z;
    if (z) {
      const r = box.getBoundingClientRect();
      hov.innerHTML = `${esc(areaName(z))}<small>${esc(t("点击打开这个区域"))}</small>`;
      hov.style.left = (e.clientX - r.left + 14) + "px"; hov.style.top = (e.clientY - r.top + 10) + "px";
    }
  });
  const zoomAt = (mx, my, s) => {
    const g = geom(box);
    s = Math.max(1, Math.min(10, s));
    S.tx = mx - g.ox - (mx - g.ox - S.tx) * s / S.s; S.ty = my - g.oy - (my - g.oy - S.ty) * s / S.s;
    S.s = s; S.cu = null; clampPan(g); later();
  };
  box.onwheel = e => {
    e.preventDefault();
    const r = box.getBoundingClientRect();
    zoomAt(e.clientX - r.left, e.clientY - r.top, S.s * (e.deltaY < 0 ? 1.25 : 1 / 1.25));
  };
  const pts = new Map();
  let drag = null, pinch = null, moved = 0;
  box.onpointerdown = e => {
    pts.set(e.pointerId, [e.clientX, e.clientY]); moved = 0;
    if (pts.size === 2) {
      const [p, q] = [...pts.values()];
      pinch = {d: Math.hypot(p[0] - q[0], p[1] - q[1]) || 1, s: S.s}; drag = null;
    } else drag = [e.clientX - S.tx, e.clientY - S.ty, e.clientX, e.clientY];
  };
  box.onpointermove = e => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    if (pinch && pts.size === 2) {
      const [p, q] = [...pts.values()], r = box.getBoundingClientRect();
      zoomAt((p[0] + q[0]) / 2 - r.left, (p[1] + q[1]) / 2 - r.top, pinch.s * Math.hypot(p[0] - q[0], p[1] - q[1]) / pinch.d);
    } else if (drag) {
      moved = Math.max(moved, Math.hypot(e.clientX - drag[2], e.clientY - drag[3]));
      if (moved < 4) return;
      if (!box.hasPointerCapture(e.pointerId)) { try { box.setPointerCapture(e.pointerId); } catch (x) {} }
      box.classList.add("drag");
      S.tx = e.clientX - drag[0]; S.ty = e.clientY - drag[1]; S.follow = false; S.cu = null;
      clampPan(geom(box)); later();
      const tp = document.getElementById("tip"); if (tp) tp.style.display = "none";
    }
  };
  box.onpointerup = box.onpointercancel = e => {
    pts.delete(e.pointerId); if (pts.size < 2) pinch = null;
    if (!pts.size) { drag = null; box.classList.remove("drag"); }
  };
  box.onclick = e => {
    if (moved >= 4) return;
    const n = e.target.closest && e.target.closest(".wc");
    if (n) return act("sel:c:" + n.dataset.wc);
    const z = zoneUnder(e);
    if (z) view(z.id);
  };
}
document.addEventListener("keydown", e => {
  if (!X || !EL || !EL.offsetWidth || e.target.closest("input,select,textarea")) return;
  if (e.key === "Escape" || e.key === "Backspace") { e.preventDefault(); act("up"); }
});

WD.tab({id: "war", zh: "战况室", order: 15, render, draw});
})();
