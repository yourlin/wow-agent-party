/* 角色详情 tab: buffs with time left, professions + recipes, spellbook.
   Data: D.x.char from dashboard/x_char.py (poller status/skills/spellbook + bot/recipes.json + local client data). */
WD.add({
  "角色详情": "Character details",
  "当前增益": "Current buffs",
  "专业与配方": "Professions & recipes",
  "{m}分": "{m}m", "{s}秒": "{s}s", "另有 {n} 个增益": "{n} more buffs",
  "法术书": "Spellbook",
  "无增益": "No buffs",
  "永久": "Permanent",
  "{h} 小时 {m} 分": "{h} h {m} min",
  "{m} 分": "{m} min",
  "{s} 秒": "{s} s",
  "剩余 {x}": "{x} left",
  "减益": "Debuff",
  "未学习专业": "No professions",
  "暂无配方": "No recipes known",
  "通用": "General",
  "专业技能": "Professions",
  "制造：": "Creates: ",
  "材料：": "Reagents:", "需要：": "Requires: ",
  "消耗": "Cost",
  "距离": "Range",
  "冷却": "Cooldown",
  "{n} 码": "{n} yd",
  "{n} 秒冷却": "{n} s",
  "已学 {n} 个等级": "{n} ranks known",
  "需要技能 {n}": "Requires skill {n}",
  "技能 {v} / {m}": "Skill {v} / {m}",
  "难度：": "Difficulty: ",
  "橙色（必定升级）": "orange (always skill-up)",
  "黄色（大概率升级）": "yellow (likely skill-up)",
  "绿色（偶尔升级）": "green (rare skill-up)",
  "灰色（不再升级）": "grey (no skill-up)",
  "法术书尚未获取（轮询每 5 分钟读取一次 spellbook）": "Spellbook not fetched yet (the poller reads spellbook every 5 minutes)",
  "{n} 个法术": "{n} spells",
  "{n} 个配方": "{n} recipes",
  "{n} 个增益": "{n} buffs",
  "配方来自法术书和机器人记录（bot/recipes.json）": "Recipes from the spellbook and the bot's records (bot/recipes.json)",
  "接口未提供声望数据": "Reputation: not provided by the API",
  "离线": "Offline",
  "无数据": "No data",
  "法力": "Mana", "怒气": "Rage", "能量": "Energy",
  "战士": "Warrior", "圣骑士": "Paladin", "潜行者": "Rogue", "牧师": "Priest", "法师": "Mage",
  "猎人": "Hunter", "萨满祭司": "Shaman", "术士": "Warlock", "德鲁伊": "Druid",
});

(function () {
  // 法术书分组（技能线）中文名：中文界面显示中文，英文界面原样显示
  const XC_LINE_ZH = {
    "Holy": "神圣", "Protection": "防护", "Retribution": "惩戒", "Arms": "武器", "Fury": "狂暴", "Discipline": "戒律",
    "Shadow Magic": "暗影魔法", "Arcane": "奥术", "Fire": "火焰", "Frost": "冰霜", "Assassination": "刺杀", "Combat": "战斗",
    "Subtlety": "敏锐", "Survival": "生存", "Crossbows": "弩", "Guns": "枪械", "Bows": "弓", "Thrown": "投掷", "Wands": "魔杖",
    "Daggers": "匕首", "Swords": "单手剑", "Two-Handed Swords": "双手剑", "Maces": "单手锤", "Two-Handed Maces": "双手锤",
    "Axes": "单手斧", "Two-Handed Axes": "双手斧", "Staves": "法杖", "Polearms": "长柄武器", "Unarmed": "徒手战斗",
    "Defense": "防御", "Dual Wield": "双武器", "Racial - Human": "种族 - 人类", "Racial - Gnome": "种族 - 侏儒",
    "Racial - Dwarf": "种族 - 矮人", "Dwarven Racial": "矮人种族", "Racial - Night Elf": "种族 - 暗夜精灵",
    "Elemental Combat": "元素战斗", "Enhancement": "增强", "Restoration": "恢复", "Balance": "平衡", "Feral Combat": "野性战斗",
    "Affliction": "痛苦", "Demonology": "恶魔学识", "Destruction": "毁灭", "Beast Mastery": "野兽控制", "Marksmanship": "射击",
  };
  const DIFF = {o: ["#ff8040", "橙色（必定升级）"], y: ["#ffff00", "黄色（大概率升级）"], n: ["#40c040", "绿色（偶尔升级）"], g: ["#9d9d9d", "灰色（不再升级）"]};
  const POW = {mana: "法力", rage: "怒气", energy: "能量"};
  const QC = q => `var(--q${Math.max(0, Math.min(5, q ?? 1))})`;
  const UNK = "assets/icons/inv_misc_questionmark.png";

  let TIP = [];
  const tip = (n, L, c) => { TIP.push({n, c, L: (L || []).filter(x => x != null && x !== "")}); return `data-xc="${TIP.length - 1}"`; };
  function tipHTML(o) {
    const esc = WD.h.esc;
    return `<div class="tn" style="color:${o.c || "#ffd100"}">${esc(o.n)}</div>` + o.L.map(l => Array.isArray(l)
      ? `<div class="tl ${l[2] || ""}"><span>${esc(l[0])}</span><span style="text-align:right">${esc(l[1])}</span></div>`
      : `<div class="tl"><span>${esc(l)}</span></div>`).join("");
  }
  function hook(el) {
    if (el._xc) return; el._xc = 1;
    const show = (e, x, y) => {
      const a = e.target.closest && e.target.closest("[data-xc]"); if (!a) return;
      const o = TIP[+a.dataset.xc]; if (!o) return;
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
  }

  function css() {
    if (document.getElementById("wd-css-char")) return;
    const s = document.createElement("style"); s.id = "wd-css-char";
    s.textContent = `
#t-char{grid-template-columns:repeat(5,minmax(0,1fr));gap:calc(var(--u)*1)}
.xc-p{gap:calc(var(--u)*.45)!important}
.xc-p .ph{flex:none}
.xc-p .ph h3{flex:none;white-space:nowrap}
.xc-body{flex:1 1 0;display:flex;flex-direction:column;gap:calc(var(--u)*.5);padding-right:calc(var(--u)*.2)}
.xc-sec{flex:none;display:flex;justify-content:space-between;align-items:baseline;gap:calc(var(--u)*.5);color:var(--gold);
  font-size:max(12px,calc(var(--u)*.92));border-bottom:1px solid #3a2d14;padding-bottom:calc(var(--u)*.1)}
.xc-sec .dim{font-size:max(12px,calc(var(--u)*.75));white-space:nowrap}
.xc-ic{flex:none;width:calc(var(--u)*2.1);height:calc(var(--u)*2.1);background:#0c0a08 center/cover no-repeat;border:1px solid #000;
  box-shadow:inset 0 0 0 1px var(--qc,#6b4f1d);cursor:help;position:relative}
.xc-ic:hover{outline:1px solid #ffd100;z-index:2}
.xc-ic b{position:absolute;right:1px;bottom:0;font:700 max(12px,calc(var(--u)*.7))/1 "Menlo",monospace;color:#fff;text-shadow:0 0 2px #000,0 0 2px #000}
.xc-buffs{flex:none;display:grid;grid-template-columns:repeat(auto-fill,calc(var(--u)*2.2));justify-content:start;gap:calc(var(--u)*.15) calc(var(--u)*.2);
  /* 用户 2026-11-21：最多 2 行（一行 = 图标 1.8u + 间距 .05u + 分钟数一行字）；格子固定宽度，不拉伸 */
  max-height:calc(2 * (var(--u) * 1.85 + max(12px, var(--u) * .78)) + var(--u) * .15);overflow:hidden}
.xc-bf{display:flex;flex-direction:column;align-items:center;gap:calc(var(--u)*.05);min-width:0;cursor:help}
.xc-bf .xc-ic{width:calc(var(--u)*1.8);height:calc(var(--u)*1.8)}
.xc-bf .nm{flex:1 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#e8d3a3}
.xc-bf .tm{flex:none;color:#a4967a;font-size:max(12px,calc(var(--u)*.78));white-space:nowrap;line-height:1}
.xc-bf.db .xc-ic{--qc:#d02020}.xc-bf.db .nm{color:#ff6b5a}
.xc-pf{flex:none;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:calc(var(--u)*.4);align-items:center;font-size:max(12px,calc(var(--u)*.85));color:#e8d3a3}
.xc-pf>span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xc-pf .bar{height:calc(var(--u)*1.1)}.xc-pf .bar span{font-size:max(12px,calc(var(--u)*.72))}
.xc-rl{flex:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:calc(var(--u)*.6);row-gap:calc(var(--u)*.12);margin:0 0 calc(var(--u)*.2) calc(var(--u)*.4)}
.xc-rc{display:flex;align-items:center;gap:calc(var(--u)*.4);font-size:max(12px,calc(var(--u)*.8));min-width:0;cursor:help}
.xc-rc .xc-ic{width:calc(var(--u)*1.55);height:calc(var(--u)*1.55)}
.xc-rc span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.xc-sbg{flex:none;font-size:max(12px,calc(var(--u)*.75));color:#a4967a;margin-top:calc(var(--u)*.1)}
.xc-sb{flex:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(calc(var(--u)*2.1),1fr));gap:calc(var(--u)*.22)}
.xc-sb .xc-ic{width:auto;height:auto;aspect-ratio:1}
.xc-na{flex:none;font-size:max(12px,calc(var(--u)*.8));color:#7f7258;font-style:italic}
#tip .tl.xc-mh{color:#ffd100;margin-top:calc(var(--u)*.15)}#tip .tl.xc-short span{color:#ff5a4a}
.xc-note{flex:none;font-size:max(12px,calc(var(--u)*.72));color:#7f7258}
@media (max-width:900px){
  /* 用户 2026-11-23「手机上法术增益界面溢出」：模板的 .pan .scroll 把内容框限在 60vh 里滚动，面板底部（法术书、裁缝配方）
     被截掉；手机上整页滚动，这里不限高。buff 格子原来 2.2u 宽，下面的「15分」比格子宽，相邻时间叠在一起 */
  .pan .xc-body.scroll{flex:none!important;max-height:none!important;overflow:visible!important}
  .xc-buffs{grid-template-columns:repeat(auto-fill,calc(var(--u)*3.4));max-height:none}
  .xc-sec{font-size:max(12px,calc(var(--u)*1.15))}.xc-sec .dim{font-size:max(12px,calc(var(--u)*.95))}
  .xc-bf,.xc-pf,.xc-rc{font-size:max(12px,calc(var(--u)*1.05))}
  .xc-bf .tm,.xc-sbg,.xc-na,.xc-note{font-size:max(12px,calc(var(--u)*.95))}
  .xc-bf .xc-ic,.xc-rc .xc-ic{width:calc(var(--u)*2.2);height:calc(var(--u)*2.2)}
  .xc-pf .bar{height:calc(var(--u)*1.5)}.xc-pf .bar span{font-size:max(12px,calc(var(--u)*.9))}
  .xc-sb{grid-template-columns:repeat(auto-fill,minmax(calc(var(--u)*3),1fr))}
}`;
    document.head.appendChild(s);
  }

  function dur(s) {
    if (s == null) return t("永久");
    s = Math.max(0, Math.round(s));
    if (s >= 3600) return t("{h} 小时 {m} 分", {h: Math.floor(s / 3600), m: Math.floor(s / 60) % 60});
    if (s >= 60) return t("{m} 分", {m: Math.ceil(s / 60)});
    return t("{s} 秒", {s});
  }
  // 用户 2026-11-21：buff 只显示图标，下面写剩余分钟数（不到 1 分钟写秒，永久写 ∞），名字和效果放在悬停提示里
  function short(s) {
    if (s == null) return "∞";
    s = Math.max(0, Math.round(s));
    return s >= 60 ? t("{m}分", {m: Math.ceil(s / 60)}) : t("{s}秒", {s});
  }
  const icon = (src, extra, qc, badge) =>
    `<div class="xc-ic" style="background-image:url('${src || UNK}');${qc ? `--qc:${qc}` : ""}" ${extra || ""}>${badge || ""}</div>`;

  function panel(D, c) {
    const h = WD.h, esc = h.esc, col = h.CC[c.cls] || "#ccc";
    const head = `<div class="ph"><h3 style="color:${col}">${h.CIC(c.cls)}${esc(c.name)}</h3><span class="sub">Lv ${c.lvl} · ${esc(t(h.CZ[c.cls] || c.cls))}</span></div>`;
    if (!c.ok && !c.nsb && !c.rc.length) return `<div class="pan frame xc-p" style="--c:${col}">${head}<div class="empty">${esc(t("离线"))}</div></div>`;
    const en = WD.lang === "en";
    /* buffs */
    const buffs = c.buffs.map(([sid, zh, enm, desc, rem, ty, stk, ic]) => {
      const nm = en ? enm : zh;
      const L = []; if (desc && !en) L.push(desc); if (!en && zh !== enm) L.push(["", enm, "d"]);
      L.push([ty === "debuff" ? t("减益") : "", rem == null ? t("永久") : t("剩余 {x}", {x: dur(rem)}), "y"]);
      return `<div class="xc-bf ${ty === "debuff" ? "db" : ""}" ${tip(nm, L, ty === "debuff" ? "#ff6b5a" : "#ffd100")}>` +
        icon(ic, "", "", stk > 1 ? `<b>${stk}</b>` : "") + `<span class="tm num">${esc(short(rem))}</span></div>`;
    }).join("");
    /* professions + recipes */
    const nrc = c.rc.reduce((s, g) => s + g.r.length, 0);
    const byLine = {}; c.rc.forEach(g => { byLine[g.id] = g; });
    const profs = c.prof.slice().sort((a, b) => (a[3] === 11 ? 0 : 1) - (b[3] === 11 ? 0 : 1) || String(a[0]).localeCompare(b[0]));
    const lines = profs.map(p => p[4]);
    c.rc.forEach(g => { if (!lines.includes(g.id)) { lines.push(g.id); profs.push([g.sk, g.v, g.m, 0, g.id]); } });
    const prof = profs.map(([nm, v, m, _cat, id]) => {
      const g = byLine[id];
      const row = `<div class="xc-pf"><span>${esc(nm)}</span>${v != null ? h.bar(m ? v / m * 100 : 0, "#3b7de0", "#0a238f", `${v} / ${m}`) : "<span></span>"}</div>`;
      const rl = g ? `<div class="xc-rl">` + g.r.map(([rid, rn, iid, inm, q, ric, dc, mats, tools]) => {
        const it = (h.IT || {})[iid], src = it && it.ic ? `assets/icons/${it.ic}.png` : ric;
        const d = DIFF[dc];
        const L = [];
        if (inm) L.push([t("制造："), inm, ""]);
        if (d) L.push([t("难度："), t(d[1])]);
        if (v != null) L.push(t("技能 {v} / {m}", {v, m}));
        // 用户 2026-11-24：悬停配方显示所需材料（身上有几个 / 要几个，不够的标红）和要带的工具
        if ((mats || []).length) {
          L.push([t("材料："), "", "xc-mh"]);
          mats.forEach(([_e, mn, n, got]) => L.push([mn, got == null ? `× ${n}` : `${got} / ${n}`, got != null && got < n ? "xc-short" : ""]));
        }
        if ((tools || []).length) tools.forEach(([_e, tn, ok]) => L.push([t("需要："), tn, ok === false ? "xc-short" : ""]));
        return `<div class="xc-rc" ${tip(rn, L, d ? d[0] : "#ffd100")}>${icon(src, "", QC(q))}<span style="color:${d ? d[0] : "#e8d3a3"}">${esc(rn)}</span></div>`;
      }).join("") + `</div>` : "";
      return row + rl;
    }).join("");
    /* spellbook */
    let sb;
    if (!c.has_sb) sb = `<div class="xc-na">${esc(t("法术书尚未获取（轮询每 5 分钟读取一次 spellbook）"))}</div>`;
    else sb = c.sb.map(([grp, list]) => `<div class="xc-sbg">${esc(grp === "@prof" ? t("专业技能") : grp ? (en ? grp : XC_LINE_ZH[grp] || grp) : t("通用"))} · ${list.length}</div><div class="xc-sb">` +
      list.map(([id, nm, rk, cost, pw, rng, cd, ic, cnt]) => {
        const L = [];
        if (rk) L.push(["", rk, "d"]);
        if (cost) L.push([t("消耗"), `${cost} ${t(POW[pw] || pw)}`]);
        if (rng) L.push([t("距离"), t("{n} 码", {n: Math.round(rng)})]);
        if (cd) L.push([t("冷却"), t("{n} 秒冷却", {n: Math.round(cd / 100) / 10})]);
        if (cnt > 1) L.push(t("已学 {n} 个等级", {n: cnt}));
        return icon(ic, tip(nm, L));
      }).join("") + `</div>`).join("") || `<div class="xc-na">${esc(t("无数据"))}</div>`;
    return `<div class="pan frame xc-p" style="--c:${col}">${head}<div class="xc-body scroll">
      <div class="xc-sec"><span>${esc(t("当前增益"))}</span><span class="dim">${esc(t("{n} 个增益", {n: c.buffs.length}))}</span></div>
      <div class="xc-buffs">${buffs || `<div class="xc-na">${esc(t("无增益"))}</div>`}</div>
      <div class="xc-sec"><span>${esc(t("专业与配方"))}</span><span class="dim">${esc(t("{n} 个配方", {n: nrc}))}</span></div>
      ${prof || `<div class="xc-na">${esc(t("未学习专业"))}</div>`}
      <div class="xc-sec"><span>${esc(t("法术书"))}</span><span class="dim">${c.has_sb ? esc(t("{n} 个法术", {n: c.sb.reduce((s, g) => s + g[1].length, 0)})) : ""}</span></div>
      ${sb}
    </div></div>`;
  }

  function render(D, el) {
    css(); hook(el); TIP = [];
    const esc = WD.h.esc, X = (D.x || {}).char;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame" style="grid-column:1/-1"><div class="empty">${esc(X && X.error || t("无数据"))}</div></div>`; return; }
    const C = {}; (X.chars || []).forEach(c => { C[c.n] = c; });
    const order = (D.parties || []).flatMap(p => p.members).filter(n => C[n]);
    (X.chars || []).forEach(c => { if (!order.includes(c.n)) order.push(c.n); });
    el.innerHTML = order.map(n => panel(D, C[n])).join("");
    const last = el.lastElementChild && el.lastElementChild.querySelector(".xc-body");
    if (last) last.insertAdjacentHTML("beforeend", `<div class="xc-note">${esc(t("配方来自法术书和机器人记录（bot/recipes.json）"))}</div>`);
    requestAnimationFrame(() => fold(el));
  }

  // buff 最多显示 2 行：超出的收起来，第 2 行最后一格换成「+N」，悬停列出收起的 buff
  function fold(el) {
    el.querySelectorAll(".xc-buffs").forEach(box => {
      const it = [...box.querySelectorAll(":scope > .xc-bf")];
      const rows = [...new Set(it.map(x => x.offsetTop))].sort((a, b) => a - b);
      if (rows.length <= 2) return;
      const keep = it.filter(x => x.offsetTop <= rows[1]);
      const cut = it.slice(keep.length - 1);                  // 第 2 行最后一格也让给「+N」
      const names = cut.map(x => (TIP[+x.dataset.xc] || {}).n).filter(Boolean);
      cut.forEach(x => x.remove());
      box.insertAdjacentHTML("beforeend", `<div class="xc-bf" ${tip(t("另有 {n} 个增益", {n: names.length}), names, "#ffd100")}>` +
        `<div class="xc-ic" style="display:flex;align-items:center;justify-content:center;color:#ffd100;font:700 max(12px,calc(var(--u)*.85)) Menlo,monospace">+${names.length}</div>` +
        `<span class="tm">&nbsp;</span></div>`);
    });
  }

  WD.tab({id: "char", zh: "角色详情", order: 42, render});
  window.__xcFold = fold;              // 测试用：截图脚本塞假 buff 后调用，验证「最多 2 行」
})();
