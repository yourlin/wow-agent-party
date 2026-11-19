/* Shared hooks for extension tabs (loaded before the page script in template.html).

   Register a tab:
     WD.tab({id: "war", zh: "战况室", order: 35,
             render(D, el) { el.innerHTML = ... },   // every refresh (10 s); D = page data, D.x.<module> = your data
             draw(D, el) { ... } });                 // optional: after the tab is shown / on resize (charts, sizes)
   The section element is <section class="tab" id="t-<id>">, created by the page.
   order: position among the tabs (built-in: ov 10, party 20, agent 30, sheet 40, trend 50, lb 60, dec 70).

   Text: write Chinese in the code and wrap it in t():  t("近 {h} 小时", {h: 6})
   Add English for every string with WD.add({"近 {h} 小时": "Last {h} h"}). Missing English falls back to Chinese.
   Game names (items, quests, zones, spells, mobs) stay as the server sends them (English); do not wrap them.
*/
window.WD = window.WD || {
  tabs: [],
  dict: {},
  lang: (() => { try { return localStorage.getItem("wowdash-lang") || "zh"; } catch (e) { return "zh"; } })(),
  tab(def) { this.tabs = this.tabs.filter(x => x.id !== def.id); this.tabs.push(def); },
  add(d) { Object.assign(this.dict, d); },
  setLang(l) { this.lang = l; try { localStorage.setItem("wowdash-lang", l); } catch (e) {} },
};
function t(s, v) {
  let r = WD.lang === "en" ? (WD.dict[s] ?? s) : s;
  if (v) r = r.replace(/\{(\w+)\}/g, (m, k) => (v[k] ?? m));
  return r;
}
