// Test PWA en navigateur réel : service worker, contenu du cache, hors connexion, installabilité, mise à jour.
// Le serveur doit tourner avec les données de démonstration ; SRV_PID = PID du serveur (arrêté à la fin pour simuler la perte de réseau).
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import fs from 'fs';
const BASE = process.env.BASE || 'http://127.0.0.1:8777', MDP = 'Demo-Passw0rd!';
const CSS = process.env.CSS_PATH || new URL('../static/css/bde.css', import.meta.url).pathname;
const ok = (c, msg) => { console.log((c ? 'OK     ' : 'ÉCHEC  ') + msg); if (!c) process.exitCode = 1; };
const browser = await puppeteer.launch({ args: [...chromium.args, '--no-sandbox'], executablePath: await chromium.executablePath(), headless: 'shell' });
const page = await browser.newPage();
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.goto(BASE + '/comptes/connexion/', { waitUntil: 'networkidle0' });
await page.type('#id_username', 'ETU001'); await page.type('#id_password', MDP);
await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }), page.click('form button.btn-primary')]);

// 1. service worker actif et contrôlant la page
const reg = await page.evaluate(async () => { const r = await navigator.serviceWorker.ready; return { scope: r.scope, etat: r.active && r.active.state }; });
ok(reg.etat === 'activated' && reg.scope === BASE + '/', `service worker activé, portée ${reg.scope}`);
await page.reload({ waitUntil: 'networkidle0' });
ok(await page.evaluate(() => !!navigator.serviceWorker.controller), 'la page est contrôlée par le service worker');

// 2. navigation dans des pages sensibles, puis inventaire des caches
for (const p of ['/', '/listes/election/1/', '/vote/1/', '/comptes/mot-de-passe/', '/aide/']) await page.goto(BASE + p, { waitUntil: 'networkidle0' });
const inventaire = await page.evaluate(async () => { const out = []; for (const nom of await caches.keys()) { const c = await caches.open(nom); for (const r of await c.keys()) out.push(new URL(r.url).pathname); } return out; });
const interdits = inventaire.filter(u => !(u.startsWith('/static/') || u === '/hors-ligne/'));
ok(inventaire.length > 5 && interdits.length === 0, `${inventaire.length} entrées en cache, uniquement /static/ et /hors-ligne/ (intrus : ${JSON.stringify(interdits)})`);
ok(!inventaire.some(u => /vote|resultats|elections|listes|comptes\/mot/.test(u)), 'aucune page de vote, de résultats, de listes ou de compte en cache');

// 4. installabilité (critères Chrome) et manifeste
const cdp = await page.createCDPSession();
await page.goto(BASE + '/', { waitUntil: 'networkidle0' });
const { installabilityErrors } = await cdp.send('Page.getInstallabilityErrors');
ok(installabilityErrors.length === 0, `installabilité Chrome : ${installabilityErrors.length} erreur(s) ${JSON.stringify(installabilityErrors.map(e => e.errorId))}`);
const manifeste = await page.evaluate(async () => { const m = await (await fetch(document.querySelector('link[rel=manifest]').href)).json(); const st = []; for (const i of m.icons) st.push((await fetch(i.src)).status); return { nom: m.name, display: m.display, st }; });
ok(manifeste.display === 'standalone' && manifeste.st.every(s => s === 200), `manifeste « ${manifeste.nom} », ${manifeste.st.length} icônes chargées (${manifeste.st})`);
ok(await page.evaluate(() => !!document.querySelector('link[rel=apple-touch-icon]') && document.querySelector('meta[name=apple-mobile-web-app-capable]').content === 'yes'), 'métadonnées Apple présentes');

// 5. mise à jour : un fichier précaché change -> bandeau « Mettre à jour » -> rechargement sur demande
const avant = await page.evaluate(async () => (await navigator.serviceWorker.ready).active.scriptURL);
const dateOrig = fs.statSync(CSS);
fs.utimesSync(CSS, new Date(), new Date(Date.now() + 5000));
await page.evaluate(async () => { const r = await navigator.serviceWorker.ready; await r.update(); });
await page.waitForFunction(() => { const b = document.getElementById('maj-disponible'); return b && !b.hidden; }, { timeout: 15000 }).catch(() => {});
const banniere = await page.evaluate(() => { const b = document.getElementById('maj-disponible'); return b && !b.hidden; });
ok(banniere, 'mise à jour détectée : bandeau « nouvelle version disponible » affiché');
const rechargement = page.waitForNavigation({ waitUntil: 'networkidle0', timeout: 15000 }).then(() => true).catch(() => false);
await page.click('[data-mise-a-jour]');
ok(await rechargement, 'après clic sur « Mettre à jour » : la page se recharge sur la nouvelle version');
fs.utimesSync(CSS, dateOrig.atime, dateOrig.mtime);
// 6. serveur réellement arrêté : page générique, jamais une page déjà vue
process.kill(Number(process.env.SRV_PID)); await new Promise(r => setTimeout(r, 1500));
await page.goto(BASE + '/vote/1/', { waitUntil: 'domcontentloaded' }).catch(() => {});
const texte = await page.evaluate(() => document.body.innerText);
ok(/hors connexion/i.test(texte), 'hors connexion : page « Vous êtes hors connexion » affichée');
ok(!/Bulletin|Vote blanc|ETU001|Omar|Déconnexion/.test(texte), 'hors connexion : aucune donnée personnelle ni bulletin affiché');
const styleOk = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
ok(styleOk === 'rgb(20, 45, 78)', `hors connexion : styles servis depuis le cache (fond ${styleOk})`);
// un vote (POST) hors connexion échoue : il n'est jamais mis en file
const post = await page.evaluate(async () => { try { await fetch('/vote/1/', { method: 'POST' }); return 'envoyé'; } catch (e) { return 'refusé'; } });
ok(post === 'refusé', 'serveur arrêté : une requête POST (vote) échoue, rien n\'est mis en attente');

await browser.close();
