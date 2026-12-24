// Audit responsive en navigateur réel (Chromium headless) : débordements horizontaux, texte trop petit, erreurs console/HTTP.
// Usage : voir tests_navigateur/LISEZMOI.md
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import fs from 'fs';
const BASE = process.env.BASE || 'http://127.0.0.1:8777';
const WIDTHS = (process.env.WIDTHS || '320,360,375,390,414,480,768,1024,1280,1440,1920').split(',').map(Number);
const SHOT_WIDTHS = (process.env.SHOTS || '390,1440').split(',').map(Number);
const MDP = 'Demo-Passw0rd!';
const roles = JSON.parse(process.env.ROLES || '{}');
const browser = await puppeteer.launch({ args: [...chromium.args, '--no-sandbox'], executablePath: await chromium.executablePath(), headless: 'shell' });
const problems = []; const rapport = [];
for (const [role, def] of Object.entries(roles)) {
  const ctx = await browser.createBrowserContext(); const page = await ctx.newPage();
  const erreurs = new Set();
  page.on('console', m => { if (['error', 'warning'].includes(m.type())) erreurs.add(`[console ${m.type()}] ${m.text().slice(0, 160)}`); });
  page.on('pageerror', e => erreurs.add(`[js] ${e.message.slice(0, 160)}`));
  page.on('response', r => { if (r.url().startsWith(BASE) && r.status() >= 400 && !def.tolerer?.includes(new URL(r.url()).pathname)) erreurs.add(`[http ${r.status()}] ${new URL(r.url()).pathname}`); });
  await page.setViewport({ width: 1280, height: 900 });
  if (def.login) {
    await page.goto(BASE + '/comptes/connexion/', { waitUntil: 'networkidle0' });
    await page.type('#id_username', def.login); await page.type('#id_password', MDP);
    await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }), page.click('form button.btn-primary')]);
  }
  let pages = def.pages;
  if (def.suivre) { // liens découverts depuis l'accueil
    const hrefs = await page.$$eval(def.suivre, as => as.map(a => a.getAttribute('href')));
    pages = pages.concat(hrefs.slice(0, 1));
  }
  for (const path of pages) {
    for (const w of WIDTHS) {
      await page.setViewport({ width: w, height: 900, deviceScaleFactor: 1 });
      const resp = await page.goto(BASE + path, { waitUntil: 'networkidle0' });
      const info = await page.evaluate(() => {
        const de = document.documentElement, vw = de.clientWidth, over = [];
        for (const el of document.body.querySelectorAll('*')) {
          const b = el.getBoundingClientRect(); if (b.width === 0 || b.height === 0) continue;
          if (b.right > vw + 1 || b.left < -1) {
            let p = el.parentElement, defile = false;
            while (p && p !== document.body) { const o = getComputedStyle(p).overflowX; if (['auto', 'scroll', 'hidden', 'clip'].includes(o)) { defile = true; break; } p = p.parentElement; }
            const pos = getComputedStyle(el).position;
            if (!defile && pos !== 'absolute' && pos !== 'fixed') over.push(`${el.tagName.toLowerCase()}.${String(el.className).slice(0, 40)} droite=${Math.round(b.right)} gauche=${Math.round(b.left)}`);
          }
        }
        // texte illisible : élément texte dont la taille < 12px
        const petits = [...document.body.querySelectorAll('p,li,td,th,a,span,label,button,dt,dd')].filter(e => e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && parseFloat(getComputedStyle(e).fontSize) < 11.5).length;
        return { scrollW: de.scrollWidth, clientW: vw, over: over.slice(0, 4), petits };
      });
      if (info.scrollW > info.clientW + 1 || info.over.length) problems.push(`${role} ${path} @${w}px : scrollW=${info.scrollW} > ${info.clientW} ; hors-cadre: ${info.over.join(' | ')}`);
      if (info.petits) problems.push(`${role} ${path} @${w}px : ${info.petits} élément(s) < 11,5 px`);
      if (SHOT_WIDTHS.includes(w)) await page.screenshot({ path: `/tmp/nav/shots/${role}_${path.replace(/[^a-z0-9]+/gi, '_')}_${w}.png`, fullPage: true });
    }
    rapport.push(`${role} ${path} → ${[...WIDTHS].length} largeurs`);
  }
  if (erreurs.size) problems.push(`${role} erreurs navigateur : ` + [...erreurs].join(' ; '));
  await ctx.close();
}
await browser.close();
console.log(rapport.join('\n')); console.log('\n=== PROBLÈMES (' + problems.length + ') ==='); console.log(problems.join('\n') || 'aucun');
