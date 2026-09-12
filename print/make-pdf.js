// ヤーデージブック風PDF生成: node print/make-pdf.js [画像フォルダ]
// 画像フォルダに 西1.png / 中3.jpg のような名前で置くと各ホールに差し込む。
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
// アコーディア公式サイト「レイアウト」スコア表より転記 (2026-09-12)
// [コース, No, PAR, HDCP, Aグリーン[Blue,White,Green,Red], Bグリーン[Blue,White,Green,Red]]
const HOLES = [
  ['西',1,5,5,[560,537,514,455],[536,513,490,431]],
  ['西',2,4,7,[356,333,311,264],[331,308,286,237]],
  ['西',3,4,1,[443,420,399,375],[425,402,381,354]],
  ['西',4,3,4,[169,149,120,115],[164,144,115,110]],
  ['西',5,4,8,[343,324,294,210],[315,296,263,179]],
  ['西',6,4,2,[447,420,393,354],[399,372,345,306]],
  ['西',7,4,6,[362,338,313,282],[338,314,284,260]],
  ['西',8,3,3,[186,164,142,114],[196,174,152,126]],
  ['西',9,5,9,[518,497,471,433],[498,477,451,413]],
  ['中',1,5,8,[516,496,474,439],[496,476,422,387]],
  ['中',2,4,5,[379,351,325,286],[368,340,300,273]],
  ['中',3,4,1,[445,425,401,265],[359,343,329,193]],
  ['中',4,4,7,[360,336,310,281],[336,312,286,258]],
  ['中',5,3,3,[169,144,121,115],[154,129,106,100]],
  ['中',6,4,4,[406,381,356,309],[379,354,282,235]],
  ['中',7,3,2,[207,181,155,123],[160,146,132,96]],
  ['中',8,4,6,[358,330,303,276],[348,320,293,263]],
  ['中',9,5,9,[532,507,482,447],[478,453,428,393]],
];
const TEES = ['Blue','White','Green','Red'];
const imgDir = process.argv[2] || '';
const FONT_DIR = process.env.FONT_DIR || '';
const fontFace = (w) => { const f = path.join(FONT_DIR, `noto-sans-jp-japanese-${w}-normal.woff2`); return fs.existsSync(f) ? `@font-face{font-family:"NotoJP";font-weight:${w};src:url(data:font/woff2;base64,${fs.readFileSync(f).toString('base64')}) format("woff2")}` : ''; };
const findImg = (c, n) => {
  if (!imgDir) return null;
  for (const ext of ['png','jpg','jpeg','webp']) for (const name of [`${c}${n}`, `${c}0${n}`]) {
    const f = path.join(imgDir, `${name}.${ext}`); if (fs.existsSync(f)) return 'data:image/' + (ext==='jpg'?'jpeg':ext) + ';base64,' + fs.readFileSync(f).toString('base64');
  }
  return null;
};
const scoreRows = (rows) => rows.map(h => `<tr><td class="hn">${h[0]}${h[1]}</td><td>${h[2]}</td><td>${h[3]}</td>${h[4].map(v=>`<td>${v}</td>`).join('')}${h[5].map(v=>`<td class="bg">${v}</td>`).join('')}<td></td><td></td><td></td></tr>`).join('');
const tot = (rows, label) => `<tr class="tot"><td>${label}</td><td>${rows.reduce((a,h)=>a+h[2],0)}</td><td>-</td>${[0,1,2,3].map(i=>`<td>${rows.reduce((a,h)=>a+h[4][i],0)}</td>`).join('')}${[0,1,2,3].map(i=>`<td class="bg">${rows.reduce((a,h)=>a+h[5][i],0)}</td>`).join('')}<td></td><td></td><td></td></tr>`;
const HEAD = `<tr><th rowspan="2">H</th><th rowspan="2">PAR</th><th rowspan="2">HDCP</th><th colspan="4">Aグリーン</th><th colspan="4" class="bg">Bグリーン</th><th rowspan="2">番手</th><th rowspan="2">Score</th><th rowspan="2">Putt</th></tr><tr>${TEES.map(x=>`<th>${x}</th>`).join('')}${TEES.map(x=>`<th class="bg">${x}</th>`).join('')}</tr>`;
const W = HOLES.slice(0, 9), M = HOLES.slice(9);

function remainTable(white) {
  const ds = [180, 200, 220, 240, 260];
  return `<table class="rem"><tr><th>ティーから</th>${ds.map(d => `<th>${d}y</th>`).join('')}</tr><tr><th>残り(White/A)</th>${ds.map(d => `<td>${white - d > 0 ? white - d : '-'}</td>`).join('')}</tr></table>`;
}
function ticks(len) { // グリーンからの距離目盛（上がグリーン）
  const out = []; for (let d = 50; d < len - 20; d += 50) { const pct = (d / len) * 100; out.push(`<div class="tick" style="top:${pct}%"><span>${d}</span></div>`); } return out.join('');
}
function card(h) {
  const [c, n, par, hdcp, A, B] = h; const img = findImg(c, n);
  const teeTbl = `<table class="tees"><tr><th></th>${TEES.map(x=>`<th class="${x.toLowerCase()}">${x}</th>`).join('')}</tr><tr><th>A</th>${A.map(v=>`<td>${v}</td>`).join('')}</tr><tr><th>B</th>${B.map(v=>`<td>${v}</td>`).join('')}</tr></table>`;
  return `<div class="card">
    <div class="head"><div class="title">${c}コース <b>${n}</b>番</div>
      <div class="stats"><span>PAR <b>${par}</b></span><span>HDCP <b>${hdcp}</b></span></div></div>
    <div class="body">
      <div class="layout">${img ? `<img src="${img}">` : `<div class="guide"><div class="gtop">G</div><div class="gline"></div>${ticks(A[1])}<div class="gbot">T</div><div class="note">レイアウト（手描き / 写真貼付）　目盛はグリーンからの距離(y)</div></div>`}</div>
      <div class="side">
        ${teeTbl}
        ${remainTable(A[1])}
        <div class="box"><b>ハザード・注意点</b><div class="lines l4"></div></div>
        <div class="box"><b>番手プラン</b><div class="lines l3"></div></div>
        <div class="box"><b>結果・次回への申し送り</b><div class="lines l3"></div></div>
        <div class="score">スコア <span></span> パット <span></span> FW <span>○ ×</span> GIR <span>○ ×</span></div>
      </div></div></div>`;
}
const pages = [];
for (let i = 0; i < HOLES.length; i += 2) pages.push(`<section class="page">${card(HOLES[i])}${card(HOLES[i + 1])}</section>`);
const html = `<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>
${fontFace(400)}${fontFace(700)}
@page{size:A4 portrait;margin:9mm}
body{margin:0;font-family:"NotoJP","Noto Sans CJK JP","Noto Sans JP","Hiragino Sans",system-ui,sans-serif;color:#111;font-size:10pt}
.page{break-after:page;page-break-after:always;height:278mm;display:flex;flex-direction:column;gap:5mm}
.page:last-child{break-after:auto;page-break-after:auto}
h1{font-size:18pt;margin:0 0 2mm}
.sub{color:#555;font-size:9pt;margin-bottom:4mm}
table.sc{border-collapse:collapse;width:100%;font-size:8.8pt;margin-bottom:4mm}
table.sc th,table.sc td{border:1px solid #888;padding:1.2mm 0.6mm;text-align:center;height:5.2mm}
table.sc th{background:#e8efe9}
table.sc td.hn{font-weight:700;background:#f4f6f3}
table.sc tr.tot td{font-weight:700;background:#f4f6f3}
.card{flex:1;border:1.2px solid #333;border-radius:3mm;padding:3mm 4mm;display:flex;flex-direction:column;min-height:0}
.head{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1.2px solid #333;padding-bottom:1.5mm;margin-bottom:2.5mm}
.title{font-size:15pt}.title b{font-size:22pt}
.stats span{margin-left:4mm;font-size:10.5pt}.stats b{font-size:12.5pt}.blank{border-bottom:1px solid #333}
.body{flex:1;display:grid;grid-template-columns:88mm 1fr;gap:4mm;min-height:0}
.layout{border:1px solid #999;position:relative;background:#fafcf9;overflow:hidden}
.layout img{width:100%;height:100%;object-fit:contain;display:block}
.guide{position:absolute;inset:0}
.gline{position:absolute;left:50%;top:8mm;bottom:8mm;border-left:1px dashed #9ab}
.gtop,.gbot{position:absolute;left:50%;transform:translateX(-50%);width:6mm;height:6mm;border-radius:50%;border:1.2px solid #333;background:#fff;text-align:center;line-height:6mm;font-size:8pt;font-weight:700}
.gtop{top:2mm}.gbot{bottom:2mm}
.tick{position:absolute;left:50%;width:4mm;border-top:1px solid #9ab;transform:translateX(-50%)}
.tick span{position:absolute;left:5mm;top:-2.2mm;font-size:7pt;color:#678}
.note{position:absolute;bottom:1mm;left:0;right:0;text-align:center;font-size:6.5pt;color:#889}
.side{display:flex;flex-direction:column;gap:2mm;min-height:0}
table.rem{border-collapse:collapse;width:100%;font-size:8.5pt}
table.rem th,table.rem td{border:1px solid #aaa;padding:0.8mm;text-align:center}
table.rem th{background:#eef2ee;font-weight:600}
.box{flex:1;display:flex;flex-direction:column}.box b{font-size:8.5pt;color:#444}
.lines{flex:1;background:repeating-linear-gradient(to bottom,transparent 0,transparent 6.4mm,#bbb 6.4mm,#bbb calc(6.4mm + 1px));min-height:14mm}
.l3{min-height:16mm}.l4{min-height:20mm}
.score{border-top:1px solid #333;padding-top:1.5mm;font-size:9pt}.score span{display:inline-block;min-width:12mm;border-bottom:1px solid #333;margin:0 3mm 0 1mm;text-align:center}
.foot{font-size:7.5pt;color:#666;margin-top:auto}
.small{font-size:9pt;margin:2mm 0}
table.sc td.bg,table.sc th.bg{background:#f3f7ff}
table.sc tr.tot td.bg{background:#e6eefc}
table.tees{border-collapse:collapse;width:100%;font-size:9.5pt;margin-bottom:1mm}
table.tees th,table.tees td{border:1px solid #aaa;padding:1mm;text-align:center}
table.tees th{background:#eef2ee;font-weight:600}
table.tees th.blue{background:#dcecfb}table.tees th.white{background:#fff}table.tees th.green{background:#e3f3e3}table.tees th.red{background:#fbe1e1}
table.tees td{font-weight:700;font-size:11pt}
</style></head><body>
<section class="page">
<h1>おおむらさきゴルフ倶楽部　西・中コース　ヤーデージブック</h1>
<div class="sub">日付：　　　　/　　　/　　　　　同伴：　　　　　　　　　　　　　天候・風：　　　　　　　　　　　　スタート：　　　　　</div>
<table class="sc">${HEAD}${scoreRows(W)}${tot(W,'西 計')}</table>
<table class="sc">${HEAD}${scoreRows(M)}${tot(M,'中 計')}</table>
<div class="small">推奨ホール　西：ドラコン9番 / ニアピン4番　　中：ドラコン9番 / ニアピン5番　　当日の使用グリーン（A/B）：　　　</div>
<div class="foot">距離・HDCP・レイアウト図出典：アコーディア・ゴルフ公式サイト「おおむらさきゴルフ倶楽部 コースレイアウト」（個人利用）。各ホールの「残り」表は Aグリーン White ティー基準。</div>
</section>
${pages.join('\n')}
</body></html>`;
const out = path.join(__dirname, 'yardage-book-omurasaki.html');
fs.writeFileSync(out, html);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + out); await p.emulateMedia({ media: 'print' });
  await p.pdf({ path: path.join(__dirname, 'yardage-book-omurasaki.pdf'), format: 'A4', printBackground: true, preferCSSPageSize: true });
  await b.close(); console.log('ok');
})();
