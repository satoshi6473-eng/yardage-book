// 全自動生成版（人手ゼロ）: 公式サイトから自動解析したスコア表 + 地理院空中写真 + OSM地物の全体図
// ホール位置の自動特定ができなかったため、ホール別の写真欄は空欄（手描き/貼付用）。
// node print/make-auto.js
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = path.dirname(__dirname);
const card = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/derived/scorecard.json'), 'utf8'));
const FONT_DIR = process.env.FONT_DIR || '';
const fontFace = (w) => { const f = path.join(FONT_DIR, `noto-sans-jp-japanese-${w}-normal.woff2`); return fs.existsSync(f) ? `@font-face{font-family:"NotoJP";font-weight:${w};src:url(data:font/woff2;base64,${fs.readFileSync(f).toString('base64')}) format("woff2")}` : ''; };
const b64 = (p) => fs.existsSync(p) ? 'data:image/jpeg;base64,' + fs.readFileSync(p).toString('base64') : null;
const overview = b64(path.join(ROOT, 'data/derived/course_overview.jpg'));
const TEES = ['Blue', 'White', 'Green', 'Red'];
const order = ['東', '中', '西'];
const holes = card.slice().sort((a, b) => order.indexOf(a.course) - order.indexOf(b.course) || a.no - b.no);

function ticks(len) { const o = []; for (let d = 50; d < len - 20; d += 50) o.push(`<div class="tick" style="top:${(d / len) * 100}%"><span>${d}</span></div>`); return o.join(''); }
function holePanel(h, pg) {
  const w = h.A[1], ds = [180, 200, 220, 240, 260];
  return `<div class="panel"><div class="ph"><span class="hn">${h.course}${h.no}</span><span class="par">PAR ${h.par}</span><span class="hd">HDCP ${h.hdcp ?? '　'}</span><span class="pg">${pg}</span></div>
  <table class="tees"><tr><th></th>${TEES.map(x => `<th class="${x.toLowerCase()}">${x}</th>`).join('')}</tr><tr><th>A</th>${h.A.map(v => `<td>${v}</td>`).join('')}</tr>${h.B ? `<tr><th>B</th>${h.B.map(v => `<td>${v}</td>`).join('')}</tr>` : ''}</table>
  <div class="pbody"><div class="pimg"><div class="guide"><div class="gtop">G</div><div class="gline"></div>${ticks(w)}<div class="gbot">T</div><div class="note">目盛=グリーンからの距離(y)</div></div></div>
  <div class="pside"><table class="rem"><tr><th colspan="2">残り (White/A)</th></tr>${ds.map(d => `<tr><td>${d}y</td><td>${w - d > 0 ? w - d : '-'}</td></tr>`).join('')}</table><div class="lbl">番手</div><div class="lines" style="height:16mm"></div></div></div>
  <div class="lbl">メモ</div><div class="lines" style="height:22mm"></div><div class="pf">S <span></span> P <span></span> FW <span>○×</span> GIR <span>○×</span></div></div>`;
}
function coverPanel(pg) { return `<div class="panel cover"><div class="ctitle">YARDAGE BOOK (AUTO)</div><div class="cname">おおむらさきゴルフ倶楽部</div><div class="csub">東・中・西 27ホール</div><div class="cline">日付</div><div class="cline">スタート</div><div class="cline">使用グリーン　A ・ B</div><div class="cline">同伴</div><div class="cfoot">距離・HDCP: 公式サイトのスコア表を自動解析（${new Date().toISOString().slice(0, 10)}取得）<br>全体図: 地理院タイル（出典：国土地理院）+ © OpenStreetMap contributors (ODbL)</div><span class="pg">${pg}</span></div>`; }
function scorePanel(c, pg) {
  const hs = holes.filter(h => h.course === c);
  return `<div class="panel score"><div class="ph"><span class="hn" style="font-size:11pt">${c}コース</span><span class="pg">${pg}</span></div><table class="sc"><tr><th>H</th><th>Par</th><th>HD</th><th>Blue</th><th>White</th><th>Score</th><th>Putt</th></tr>
  ${hs.map(h => `<tr><td class="h">${h.no}</td><td>${h.par}</td><td>${h.hdcp ?? ''}</td><td>${h.A[0]}</td><td>${h.A[1]}</td><td></td><td></td></tr>`).join('')}
  <tr class="tot"><td>計</td><td>${hs.reduce((a, h) => a + h.par, 0)}</td><td></td><td>${hs.reduce((a, h) => a + h.A[0], 0)}</td><td>${hs.reduce((a, h) => a + h.A[1], 0)}</td><td></td><td></td></tr></table></div>`;
}
// 32面 = 8枚: 表紙, 東1-9, 東スコア, 中1-9, 中スコア, 西1-9, 西スコア, 空白
const panels = [coverPanel(1)];
for (const c of order) { for (const h of holes.filter(h => h.course === c)) panels.push(holePanel(h, panels.length + 1)); panels.push(scorePanel(c, panels.length + 1)); }
while (panels.length % 4) panels.push('<div class="panel"></div>');
const sheets = [];
for (let i = 0; i < panels.length; i += 4) {
  const [p1, p2, p3, p4] = panels.slice(i, i + 4);
  sheets.push(`<section class="sheet"><div class="pos tl">${p1}</div><div class="pos bl">${p2}</div><div class="pos br">${p3}</div><div class="pos tr">${p4}</div><div class="foldh"></div><div class="foldv"></div></section>`);
}
const ovPage = overview ? `<section class="sheet ov"><h1>コース全体図（自動生成）</h1><p>地理院シームレス空中写真に OpenStreetMap のグリーン(緑)・バンカー(黄)・フェアウェイ(白)・池(青)を重ねたもの。ホール番号は自動では特定できなかったため、番号を書き込んで使う。</p><img src="${overview}"><p class="src">出典：国土地理院（地理院タイル）、© OpenStreetMap contributors</p></section>` : '';
const html = `<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>
${fontFace(400)}${fontFace(700)}
@page{size:A4 portrait;margin:0}*{box-sizing:border-box}
body{margin:0;font-family:"NotoJP","Noto Sans CJK JP",system-ui,sans-serif;color:#111}
.sheet{width:210mm;height:297mm;position:relative;overflow:hidden;break-after:page;page-break-after:always}
.sheet:last-child{break-after:auto}
.pos{position:absolute;width:105mm;height:148.5mm}.tl{left:0;top:0;transform:rotate(180deg)}.tr{left:105mm;top:0;transform:rotate(180deg)}.bl{left:0;top:148.5mm}.br{left:105mm;top:148.5mm}
.foldh{position:absolute;left:0;right:0;top:148.5mm;border-top:0.3mm dashed #bbb}.foldv{position:absolute;top:0;bottom:0;left:105mm;border-left:0.3mm dashed #bbb}
.panel{width:105mm;height:148.5mm;padding:6mm 5mm 5mm 7mm;display:flex;flex-direction:column;font-size:8pt}
.ph{display:flex;align-items:baseline;gap:3mm;border-bottom:0.5mm solid #222;padding-bottom:1mm;margin-bottom:1.5mm;position:relative}
.hn{font-size:16pt;font-weight:800}.par{font-size:10pt;font-weight:700}.hd{font-size:9pt}.pg{margin-left:auto;font-size:7pt;color:#888}
table.tees{border-collapse:collapse;width:100%;font-size:8pt;margin-bottom:1.5mm}table.tees th,table.tees td{border:0.2mm solid #999;padding:0.6mm;text-align:center}table.tees th{background:#eee}
table.tees th.blue{background:#dcecfb}table.tees th.green{background:#e3f3e3}table.tees th.red{background:#fbe1e1}table.tees td{font-weight:700;font-size:9.5pt}
.pbody{display:flex;gap:2mm;flex:1;min-height:0}.pimg{width:56mm;border:0.2mm solid #bbb;background:#fafcf9;position:relative}
.guide{position:absolute;inset:0}.gline{position:absolute;left:50%;top:8mm;bottom:8mm;border-left:1px dashed #9ab}
.gtop,.gbot{position:absolute;left:50%;transform:translateX(-50%);width:5mm;height:5mm;border-radius:50%;border:0.3mm solid #333;background:#fff;text-align:center;line-height:5mm;font-size:7pt;font-weight:700}.gtop{top:2mm}.gbot{bottom:2mm}
.tick{position:absolute;left:50%;width:4mm;border-top:1px solid #9ab;transform:translateX(-50%)}.tick span{position:absolute;left:4mm;top:-2mm;font-size:6pt;color:#678}
.note{position:absolute;bottom:0.5mm;left:0;right:0;text-align:center;font-size:5.5pt;color:#889}
.pside{flex:1;display:flex;flex-direction:column}table.rem{border-collapse:collapse;width:100%;font-size:7.5pt;margin-bottom:1mm}table.rem th,table.rem td{border:0.2mm solid #aaa;padding:0.5mm 1mm;text-align:center}table.rem th{background:#eef2ee}table.rem td:last-child{font-weight:700}
.lbl{font-size:6.5pt;color:#555;margin-top:1mm}.lines{background:repeating-linear-gradient(to bottom,transparent 0,transparent 5.2mm,#bbb 5.2mm,#bbb calc(5.2mm + 0.2mm))}
.pf{border-top:0.3mm solid #333;margin-top:1.5mm;padding-top:1mm;font-size:7.5pt}.pf span{display:inline-block;min-width:9mm;border-bottom:0.2mm solid #333;margin:0 2mm 0 0.5mm;text-align:center}
.cover{padding-top:14mm}.ctitle{font-size:11pt;letter-spacing:0.3em;color:#2d6a4f;font-weight:700}.cname{font-size:16pt;font-weight:800;margin:2mm 0 1mm}.csub{font-size:10pt;margin-bottom:10mm}
.cline{font-size:9.5pt;border-bottom:0.2mm solid #333;padding:2.5mm 0 1mm;margin-bottom:2mm}.cfoot{margin-top:auto;font-size:6.5pt;color:#666;line-height:1.5}.cover .pg{position:absolute;right:5mm;bottom:4mm}
table.sc{border-collapse:collapse;width:100%;font-size:8pt}table.sc th,table.sc td{border:0.2mm solid #888;padding:0.8mm 0.5mm;text-align:center;height:7mm}table.sc th{background:#e8efe9}table.sc td.h{font-weight:700;background:#f4f6f3}table.sc tr.tot td{font-weight:700;background:#f4f6f3}
.ov{padding:12mm 14mm;font-size:9.5pt}.ov h1{font-size:15pt;margin:0 0 3mm}.ov img{width:100%;max-height:235mm;object-fit:contain;border:0.3mm solid #999}.ov .src{font-size:7.5pt;color:#666}
</style></head><body>${ovPage}${sheets.join('')}</body></html>`;
const out = path.join(__dirname, 'auto-omurasaki.html'); fs.writeFileSync(out, html);
(async () => { const b = await chromium.launch(); const p = await b.newPage(); await p.goto('file://' + out); await p.emulateMedia({ media: 'print' });
  await p.pdf({ path: path.join(__dirname, 'auto-omurasaki.pdf'), format: 'A4', printBackground: true, preferCSSPageSize: true }); await b.close(); console.log('ok', panels.length, 'panels'); })();
