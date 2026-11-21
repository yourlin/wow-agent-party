// Mobile overflow check for the dashboard: for each tab at phone widths, list elements wider than the
// viewport (or sticking out of it) and take a screenshot. Usage: node mobile_overflow.cjs <url> <outdir>
const p = require('puppeteer-core');
(async () => {
  const url = process.argv[2], out = process.argv[3];
  const b = await p.launch({executablePath: process.env.HOME + '/.local/bin/chrome-nosandbox', args: ['--no-sandbox'], networkEnabled: false});
  for (const w of [375, 414]) {
    const pg = await b.newPage();
    await pg.setViewport({width: w, height: 800, deviceScaleFactor: 2, isMobile: true, hasTouch: true});
    const errs = []; pg.on('pageerror', e => errs.push(e.message));
    await pg.goto(url, {waitUntil: 'load'});
    const tabs = await pg.evaluate(() => [...document.querySelectorAll('#tabs button[data-t]')].map(b => b.dataset.t));
    for (const t of tabs) {
      await pg.evaluate(t => document.querySelector(`#tabs button[data-t="${t}"]`).click(), t);
      await new Promise(r => setTimeout(r, 700));
      const rep = await pg.evaluate(() => {
        const W = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth, bad = [];
        const sec = document.querySelector('section.tab.on') || document.body;
        for (const el of [document.querySelector('header'), document.querySelector('#tabs'), ...sec.querySelectorAll('*')]) {
          if (!el) continue;
          const r = el.getBoundingClientRect();
          if (!r.width || !r.height) continue;
          let clip = false;
          for (let q = el.parentElement; q && q !== document.body; q = q.parentElement) {
            const s = getComputedStyle(q);
            if (s.overflowX !== 'visible') { const qr = q.getBoundingClientRect(); if (qr.right <= W + 1 && qr.left >= -1) { clip = true; break; } }
          }
          if (clip) continue;
          if (r.right > W + 1 || r.left < -1) {
            const id = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
            bad.push(`${id} [${Math.round(r.left)}..${Math.round(r.right)}] "${(el.innerText || '').slice(0, 30).replace(/\n/g, ' ')}"`);
          }
        }
        return {W, sw, bad: [...new Set(bad)].slice(0, 12), n: bad.length, clipped: (() => {
          // 被 overflow:hidden 裁掉的内容（不算故意的省略号截断和本来就能滚动的容器）
          const out = [];
          for (const el of [document.querySelector('footer'), ...sec.querySelectorAll('*')]) {
            if (!el) continue;
            const s = getComputedStyle(el);
            if (s.overflowX !== 'hidden' || s.textOverflow === 'ellipsis' || el.clientWidth < 20) continue;
            if (el.scrollWidth > el.clientWidth + 4 && el.querySelector('button,a,input,select,table'))
              out.push(`${el.tagName.toLowerCase()}.${String(el.className).split(' ')[0]} ${el.scrollWidth}>${el.clientWidth} "${(el.innerText || '').slice(0, 30).replace(/\n/g, ' ')}"`);
          }
          return out.slice(0, 8);
        })()};
      });
      console.log(`w=${w} tab=${t} scrollWidth=${rep.sw}/${rep.W} overflow=${rep.n}`);
      rep.bad.forEach(x => console.log('   ', x));
      rep.clipped.forEach(x => console.log('    clipped', x));
      if (w === 375) await pg.screenshot({path: `${out}/m_${t}.png`, fullPage: false});
    }
    if (errs.length) console.log('errors', errs);
    await pg.close();
  }
  await b.close();
})();
