/* 记录 tab: data the bot keeps in files but no other tab shows — server changelog, quest turn-in problems,
   bank contents, lock-picking results. Data: D.x.records from dashboard/x_records.py. */
WD.add({
  "记录": "Records", "服务器更新日志": "Server changelog", "交任务问题": "Turn-in problems", "银行仓库": "Bank",
  "开锁记录": "Lock-picking", "当前服务器版本 {v}": "Server api {v}", "暂无数据": "No data yet",
  "任务": "Quest", "角色": "Character", "交付人": "Turn-in NPC", "次数": "Times", "最近一次": "Last", "原因": "Why",
  "能开锁": "Pickable", "不用 / 不能开锁": "Not pickable", "共 {n} 条，按任务和角色合并，最近 40 组": "{n} records, merged by quest and character, latest 40",
  "上次开银行 {t}": "Last opened {t}", "仓库里没有记录": "Nothing recorded",
  "盗贼 16 级学会 Pick Lock 后才会有记录": "Appears once the rogue learns Pick Lock at level 16",
  "不兼容": "Breaking",
});
(function () {
  const H = () => WD.h;
  const css = `
#t-records{grid-template-columns:repeat(auto-fit,minmax(calc(var(--u)*40),1fr));grid-template-rows:auto;align-content:start;gap:calc(var(--u)*.7)}
#t-records .pan{gap:calc(var(--u)*.45);min-width:0}
#t-records .wide{grid-column:1 / -1}
#t-records .rscroll{overflow:auto;max-height:calc(var(--u)*30);scrollbar-width:thin;scrollbar-color:#6b4f1d #0c0a08}
#t-records table{width:100%;border-collapse:collapse;font-size:max(12px,calc(var(--u)*.95))}
#t-records th,#t-records td{padding:calc(var(--u)*.3) calc(var(--u)*.5);border-bottom:1px solid #2e2414;text-align:left;vertical-align:top}
#t-records th{color:var(--gold-d);font-weight:normal;position:sticky;top:0;background:#16110b}
#t-records td.num{text-align:right;white-space:nowrap}
#t-records .cl{border-left:3px solid var(--gold-dd);padding:calc(var(--u)*.3) calc(var(--u)*.6);margin-bottom:calc(var(--u)*.4)}
#t-records .cl h5{margin:0;font-weight:normal;color:var(--gold);font-size:max(12px,calc(var(--u)*1))}
#t-records .cl small{color:#a4967a;font-size:max(12px,.85em)}
#t-records .cl p{margin:.2em 0 0;color:#d9cfb4;font-size:max(12px,calc(var(--u)*.92));line-height:1.45}
#t-records .tag{display:inline-block;border:1px solid #6b4f1d;color:#e8c060;border-radius:2px;padding:0 .3em;margin-right:.3em;font-size:max(12px,.8em)}
#t-records .tag.bad{border-color:#d9534f;color:#ff8a7a}
#t-records .ok{color:#3ce13f} #t-records .bad{color:#ff5a4a}`;
  if (!document.getElementById("wd-css-records")) {
    const s = document.createElement("style"); s.id = "wd-css-records"; s.textContent = css; document.head.appendChild(s);
  }
  function render(D, el) {
    const X = (D.x || {}).records, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    const ph = (title, sub) => `<div class="ph"><h3 class="title">${esc(t(title))}</h3>${sub ? `<span class="sub">${esc(sub)}</span>` : ""}</div>`;
    const cl = X.changelog.map(e => `<div class="cl"><h5>${(e.links || []).map(l => `<span class="tag">${esc(l)}</span>`).join("")}${e.breaking ? `<span class="tag bad">${esc(t("不兼容"))}</span>` : ""}${esc(e.title || "")}</h5>
      <small>${esc(e.api_version || "")} · ${esc(e.fetched_at || e.published_at || "")}</small>${e.agent_guidance ? `<p>${esc(e.agent_guidance)}</p>` : ""}</div>`).join("")
      || `<div class="empty">${esc(t("暂无数据"))}</div>`;
    const iss = X.issues.length ? `<div class="rscroll"><table><thead><tr><th>${esc(t("任务"))}</th><th>${esc(t("角色"))}</th><th>${esc(t("交付人"))}</th><th>${esc(t("次数"))}</th><th>${esc(t("最近一次"))}</th><th>${esc(t("原因"))}</th></tr></thead><tbody>
      ${X.issues.map(r => `<tr><td>[${r.quest}] ${esc(r.title || "")}</td><td>${esc(r.who || "")}</td><td>${esc(r.ender || "")}</td><td class="num">${r.n}</td><td class="num">${esc((r.last || "").slice(5, 16))}</td><td>${esc(r.notes || "")}</td></tr>`).join("")}</tbody></table></div>`
      : `<div class="empty">${esc(t("暂无数据"))}</div>`;
    const bank = Object.entries(X.bank || {}).map(([who, b]) => `<div class="cl"><h5>${esc(who)}</h5><small>${esc(t("上次开银行 {t}", {t: b.t || "—"}))}</small>
      <p>${b.items.length ? b.items.map(([n, c]) => `${esc(n)} ×${c}`).join("、") : esc(t("仓库里没有记录"))}</p></div>`).join("")
      || `<div class="empty">${esc(t("暂无数据"))}</div>`;
    const lp = X.lockpick.length ? `<table><tbody>${X.lockpick.map(([n, v]) => `<tr><td>${esc(n)}</td><td class="${v === "ok" ? "ok" : "bad"}">${esc(t(v === "ok" ? "能开锁" : "不用 / 不能开锁"))}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">${esc(t("盗贼 16 级学会 Pick Lock 后才会有记录"))}</div>`;
    el.innerHTML = `<div class="pan frame wide">${ph("服务器更新日志", t("当前服务器版本 {v}", {v: (X.version || {}).api_version || "?"}))}<div class="rscroll">${cl}</div></div>
      <div class="pan frame wide">${ph("交任务问题", t("共 {n} 条，按任务和角色合并，最近 40 组", {n: X.issues_total}))}${iss}</div>
      <div class="pan frame wide">${ph("开锁记录")}${lp}</div>`;   // 银行仓库只在「角色 → 银行」显示一份（用户 2026-11-23 去重）
    void bank;
  }
  WD.tab({id: "records", zh: "记录", order: 75, render});
})();
