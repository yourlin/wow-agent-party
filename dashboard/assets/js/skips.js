/* 放弃的任务 tab：哪些任务被主动放弃 / 自动跳过、原因、是否疑似 bug；以及暂时不当目标的任务。
   Data: D.x.skips from dashboard/x_skips.py. */
WD.add({
  "放弃的任务": "Skipped quests", "放弃": "Skipped", "主动放弃 / 跳过": "Abandoned / skipped", "暂时不当目标": "Deferred (not focused for now)",
  "任务": "Quest", "等级": "Lv", "来源": "Source", "原因": "Why", "是否 bug": "Bug?", "生效": "Active",
  "次数": "Times", "最近": "Last", "暂无数据": "No data yet", "疑似 bug": "Likely bug", "待查": "Check",
  "不是 bug": "Not a bug", "bot 限制": "Bot limit", "是": "yes", "否": "no",
  "当前编成：{p}": "Current parties: {p}", "最近 3 MB 日志，按任务合并": "Last 3 MB of run.log, merged by quest",
  "说明：「主动放弃 / 跳过」里的任务不会再当目标。自动跳过 = 当目标累计 45 分钟、全队进度一直没涨（bot/quest_skips.json，删掉那一条就恢复）。「是否 bug」按原因粗判，仅供排查。":
    "Note: quests in “abandoned / skipped” are never focused again. Auto-skip = focused for 45 min in total with no progress for the whole party (bot/quest_skips.json — delete the entry to restore). “Bug?” is a rough guess from the reason.",
});
(function () {
  const H = () => WD.h;
  const css = `
#t-skips{grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1.3fr) minmax(0,1fr);align-content:stretch;gap:calc(var(--u)*.7)}
#t-skips .pan{gap:calc(var(--u)*.45);min-width:0;min-height:0;overflow:hidden}
#t-skips .sscroll{flex:1 1 0;min-height:0;min-width:0;max-width:100%;overflow:auto;scrollbar-width:thin;scrollbar-color:#6b4f1d #0c0a08}
#t-skips th{position:sticky;top:0;z-index:1}
@media (max-width: 900px){ #t-skips{grid-template-rows:auto} #t-skips .sscroll{flex:none;max-height:none} #t-skips td.q{white-space:normal} }
#t-skips table{width:100%;border-collapse:collapse;font-size:max(12px,calc(var(--u)*1.02))}
#t-skips th,#t-skips td{padding:calc(var(--u)*.35) calc(var(--u)*.55);border-bottom:1px solid #2e2414;text-align:left;vertical-align:top}
#t-skips th{color:var(--gold-d);font-weight:normal;background:#16110b;white-space:nowrap}
#t-skips td.num{text-align:right;white-space:nowrap}
#t-skips td.q{white-space:nowrap;color:#e9dfc7} #t-skips td.q small{color:#a4967a;margin-left:.3em;font-size:max(10px,.85em)}
#t-skips td.why{color:#d9cfb4;line-height:1.45;max-width:60em}
#t-skips .bg{display:inline-block;border-radius:3px;padding:.05em .45em;font-size:max(11px,.85em);white-space:nowrap;border:1px solid}
#t-skips .bg.bug{color:#ff8a7a;border-color:#d9534f;background:rgba(217,83,79,.12)}
#t-skips .bg.check{color:#ffd27a;border-color:#b8862d;background:rgba(184,134,45,.12)}
#t-skips .bg.limit{color:#9fd3ff;border-color:#3d7fb5;background:rgba(61,127,181,.12)}
#t-skips .bg.ok{color:#8fe28f;border-color:#3f8f3f;background:rgba(63,143,63,.12)}
#t-skips .bgt{display:block;color:#a4967a;font-size:max(11px,.85em);margin-top:.2em;line-height:1.35}
#t-skips tr.off td{opacity:.6}
#t-skips .note{color:#a4967a;font-size:max(12px,calc(var(--u)*1.0));line-height:1.45}`;
  if (!document.getElementById("wd-css-skips")) {
    const s = document.createElement("style"); s.id = "wd-css-skips"; s.textContent = css; document.head.appendChild(s);
  }
  const LBL = {bug: "疑似 bug", check: "待查", limit: "bot 限制", ok: "不是 bug"};
  const badge = (b, esc) => `<span class="bg ${b[0]}">${esc(t(LBL[b[0]] || b[0]))}</span><span class="bgt">${esc(b[1] || "")}</span>`;
  function render(D, el) {
    const X = (D.x || {}).skips, esc = H().esc;
    if (!X || X.error) { el.innerHTML = `<div class="pan frame"><div class="empty">${esc((X && X.error) || t("暂无数据"))}</div></div>`; return; }
    const ph = (title, sub) => `<div class="ph"><h3 class="title">${esc(t(title))}</h3>${sub ? `<span class="sub">${esc(sub)}</span>` : ""}</div>`;
    const order = {bug: 0, check: 1, limit: 2, ok: 3};
    const rows = X.rows.slice().sort((a, b) => (order[a.bug[0]] - order[b.bug[0]]) || (b.active - a.active));
    const main = rows.length ? `<table><thead><tr><th>${esc(t("任务"))}</th><th>${esc(t("是否 bug"))}</th><th>${esc(t("原因"))}</th><th>${esc(t("来源"))}</th><th>${esc(t("生效"))}</th></tr></thead><tbody>
      ${rows.map(r => `<tr class="${r.active ? "" : "off"}"><td class="q">[${r.id}] ${esc(r.title)}${r.level ? `<small>${r.level} ${esc(t("等级"))}</small>` : ""}${r.ts ? `<small>${esc(r.ts.slice(5, 16))}</small>` : ""}</td>
        <td>${badge(r.bug, esc)}</td><td class="why">${esc(r.reason || "—")}${r.deferred ? `<span class="bgt">${esc(r.deferred)}</span>` : ""}</td><td>${esc(r.src)}</td><td>${esc(t(r.active ? "是" : "否"))}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">${esc(t("暂无数据"))}</div>`;
    const tmp = X.temp.length ? `<table><thead><tr><th>${esc(t("任务"))}</th><th>${esc(t("原因"))}</th><th>${esc(t("是否 bug"))}</th><th>${esc(t("次数"))}</th><th>${esc(t("最近"))}</th></tr></thead><tbody>
      ${X.temp.map(r => `<tr><td class="q">${esc(r.title)}</td><td class="why">${esc(r.why)}</td><td>${badge(r.bug, esc)}</td><td class="num">${r.n}</td><td class="num">${esc(r.last)}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">${esc(t("暂无数据"))}</div>`;
    el.innerHTML = `<div class="pan frame">${ph("主动放弃 / 跳过", t("当前编成：{p}", {p: (X.parties || []).join("、") || "?"}))}<div class="sscroll">${main}
        <div class="note">${esc(t("说明：「主动放弃 / 跳过」里的任务不会再当目标。自动跳过 = 当目标累计 45 分钟、全队进度一直没涨（bot/quest_skips.json，删掉那一条就恢复）。「是否 bug」按原因粗判，仅供排查。"))}</div></div></div>
      <div class="pan frame">${ph("暂时不当目标", t("最近 3 MB 日志，按任务合并"))}<div class="sscroll">${tmp}</div></div>`;
  }
  WD.tab({id: "skips", zh: "放弃", order: 72, render});
})();
