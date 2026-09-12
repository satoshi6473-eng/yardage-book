// ポケット版ヤーデージブック: A4片面5枚 → 四つ折り → 重ねて左端をホチキス
// node print/make-pocket.js print/layouts
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const { HOLES, TEES } = require('./course-data');
const imgDir = process.argv[2] || path.join(__dirname, 'layouts');
const FONT_DIR = process.env.FONT_DIR || '';
const fontFace = (w) => { const f = path.join(FONT_DIR, `noto-sans-jp-japanese-${w}-normal.woff2`); return fs.existsSync(f) ? `@font-face{font-family:"NotoJP";font-weight:${w};src:url(data:font/woff2;base64,${fs.readFileSync(f).toString('base64')}) format("woff2")}` : ''; };
const findImg = (c, n) => { for (const ext of ['jpg','png','jpeg']) { const f = path.join(imgDir, `${c}${n}.${ext}`); if (fs.existsSync(f)) return 'data:image/' + (ext==='jpg'?'jpeg':ext) + ';base64,' + fs.readFileSync(f).toString('base64'); } return null; };

function holePanel(h, pageNo) {
  const [c, n, par, hdcp, A, B] = h; const img = findImg(c, n); const white = A[1];
  const ds = [180, 200, 220, 240, 260];
  return `<div class="panel">
    <div class="ph"><span class="hn">${c}${n}</span><span class="par">PAR ${par}</span><span class="hd">HDCP ${hdcp}</span><span class="pg">${pageNo}</span></div>
    <table class="tees"><tr><th></th>${TEES.map(x=>`<th class="${x.toLowerCase()}">${x}</th>`).join('')}</tr>
      <tr><th>A</th>${A.map(v=>`<td>${v}</td>`).join('')}</tr><tr><th>B</th>${B.map(v=>`<td>${v}</td>`).join('')}</tr></table>
    <div class="pbody">
      <div class="pimg">${img ? `<img src="${img}">` : ''}</div>
      <div class="pside">
        <table class="rem"><tr><th colspan="2">残り (White/A)</th></tr>${ds.map(d=>`<tr><td>${d}y</td><td>${white-d>0?white-d:'-'}</td></tr>`).join('')}</table>
        <div class="lbl">番手</div><div class="lines" style="height:16mm"></div>
      </div>
    </div>
    <div class="lbl">メモ</div><div class="lines" style="height:22mm"></div>
    <div class="pf">S <span></span> P <span></span> FW <span>○×</span> GIR <span>○×</span></div>
  </div>`;
}
function coverPanel(pageNo) {
  return `<div class="panel cover">
    <div class="ctitle">YARDAGE BOOK</div>
    <div class="cname">おおむらさきゴルフ倶楽部</div>
    <div class="csub">西コース → 中コース</div>
    <div class="cline">日付　　　　/　　　/　　　</div>
    <div class="cline">スタート　　　:　　　　　　</div>
    <div class="cline">使用グリーン　A ・ B</div>
    <div class="cline">同伴</div><div class="cline">　</div>
    <div class="cfoot">推奨ホール　西: ドラコン9 / ニアピン4　中: ドラコン9 / ニアピン5<br>距離・図: アコーディア公式サイト（個人利用）</div>
    <span class="pg">${pageNo}</span></div>`;
}
function scorePanel(pageNo) {
  const rows = HOLES.map(h => `<tr><td class="h">${h[0]}${h[1]}</td><td>${h[2]}</td><td>${h[3]}</td><td>${h[4][1]}</td><td></td><td></td></tr>`).join('');
  const w = HOLES.slice(0,9), m = HOLES.slice(9);
  const tot = (r, l) => `<tr class="tot"><td>${l}</td><td>${r.reduce((a,h)=>a+h[2],0)}</td><td></td><td>${r.reduce((a,h)=>a+h[4][1],0)}</td><td></td><td></td></tr>`;
  return `<div class="panel score">
    <div class="ph"><span class="hn" style="font-size:11pt">スコア</span><span class="pg">${pageNo}</span></div>
    <table class="sc"><tr><th>H</th><th>Par</th><th>HD</th><th>White</th><th>Score</th><th>Putt</th></tr>
    ${HOLES.slice(0,9).map(h => `<tr><td class="h">${h[0]}${h[1]}</td><td>${h[2]}</td><td>${h[3]}</td><td>${h[4][1]}</td><td></td><td></td></tr>`).join('')}${tot(w,'西')}
    ${HOLES.slice(9).map(h => `<tr><td class="h">${h[0]}${h[1]}</td><td>${h[2]}</td><td>${h[3]}</td><td>${h[4][1]}</td><td></td><td></td></tr>`).join('')}${tot(m,'中')}
    <tr class="tot"><td>計</td><td>72</td><td></td><td>${HOLES.reduce((a,h)=>a+h[4][1],0)}</td><td></td><td></td></tr></table></div>`;
}
// パネル順: 表紙, 西1..9, 中1..9, スコア表 = 20面 = 5枚
const panels = [coverPanel(1), ...HOLES.map((h, i) => holePanel(h, i + 2)), scorePanel(20)];
// 1枚の配置: 左上=表(1面目), 左下=見開き左(2面目), 右下=見開き右(3面目), 右上=裏(4面目)。上段は180°回転
const sheets = [];
for (let i = 0; i < panels.length; i += 4) {
  const [p1, p2, p3, p4] = panels.slice(i, i + 4);
  sheets.push(`<section class="sheet">
    <div class="pos tl">${p1}</div><div class="pos bl">${p2}</div><div class="pos br">${p3}</div><div class="pos tr">${p4 || ''}</div>
    <div class="foldh"></div><div class="foldv"></div>
    <div class="mark m1">① 上半分を後ろへ折る（印刷面が外）</div><div class="mark m2">② 左半分を手前へ折る → 左端をホチキス</div>
  </section>`);
}
const guide = `<section class="sheet guide">
  <h1>ポケット版ヤーデージブック　作り方</h1>
  <ol>
    <li>次の5枚を <b>A4・片面・実際のサイズ（拡大縮小なし）</b> で印刷する。この説明ページは綴じない。</li>
    <li>各紙を、<b>印刷面を外側</b>にして、<b>上半分を後ろへ</b>折る（横の点線）。</li>
    <li>続けて <b>左半分を手前へ</b> 折る（縦の点線）。表紙（左上の面）が正しい向きで手前に来ていればOK。</li>
    <li>5枚を面番号順（1→5→9→13→17が表）に重ね、<b>左端の折り目側</b>を上下2か所ホチキスで留める。</li>
    <li>開くとA6（105×148mm）。各紙は「表 → 開いて見開き2面 → 裏」の4面。面番号が1〜20の順に並べば正しい。</li>
  </ol>
  <div class="diag">
    <div class="d"><div class="dp">1<br><small>表紙（回転）</small></div><div class="dp">4<br><small>裏（回転）</small></div><div class="dp">2<br><small>見開き左</small></div><div class="dp">3<br><small>見開き右</small></div></div>
    <div class="dtxt">← 印刷面の配置（1枚目）。上段は折ると正しい向きになるよう180°回転して印刷してあります。</div>
  </div>
  <p class="note">距離・HDCP・レイアウト図の出典：アコーディア・ゴルフ公式サイト「おおむらさきゴルフ倶楽部 コースレイアウト」。個人利用に限る。</p>
</section>`;

const html = `<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><style>
${fontFace(400)}${fontFace(700)}
@page{size:A4 portrait;margin:0}
*{box-sizing:border-box}
body{margin:0;font-family:"NotoJP","Noto Sans CJK JP","Hiragino Sans",system-ui,sans-serif;color:#111}
.sheet{width:210mm;height:297mm;position:relative;overflow:hidden;break-after:page;page-break-after:always}
.sheet:last-child{break-after:auto;page-break-after:auto}
.pos{position:absolute;width:105mm;height:148.5mm}
.tl{left:0;top:0;transform:rotate(180deg)}.tr{left:105mm;top:0;transform:rotate(180deg)}
.bl{left:0;top:148.5mm}.br{left:105mm;top:148.5mm}
.foldh{position:absolute;left:0;right:0;top:148.5mm;border-top:0.3mm dashed #bbb}
.foldv{position:absolute;top:0;bottom:0;left:105mm;border-left:0.3mm dashed #bbb}
.mark{position:absolute;font-size:6pt;color:#999}
.m1{left:2mm;top:146mm}.m2{left:106.5mm;top:146mm}
.panel{width:105mm;height:148.5mm;padding:6mm 5mm 5mm 7mm;display:flex;flex-direction:column;font-size:8pt}
.bl .panel,.tl .panel{padding-left:7mm;padding-right:5mm}
.br .panel,.tr .panel{padding-left:5mm;padding-right:7mm}
.ph{display:flex;align-items:baseline;gap:3mm;border-bottom:0.5mm solid #222;padding-bottom:1mm;margin-bottom:1.5mm;position:relative}
.hn{font-size:16pt;font-weight:800}.par{font-size:10pt;font-weight:700}.hd{font-size:9pt}
.pg{margin-left:auto;font-size:7pt;color:#888}
table.tees{border-collapse:collapse;width:100%;font-size:8pt;margin-bottom:1.5mm}
table.tees th,table.tees td{border:0.2mm solid #999;padding:0.6mm;text-align:center}
table.tees th{background:#eee;font-weight:600}
table.tees th.blue{background:#dcecfb}table.tees th.white{background:#fff}table.tees th.green{background:#e3f3e3}table.tees th.red{background:#fbe1e1}
table.tees td{font-weight:700;font-size:9.5pt}
.pbody{display:flex;gap:2mm;flex:1;min-height:0}
.pimg{width:56mm;border:0.2mm solid #bbb;background:#fafcf9;overflow:hidden}
.pimg img{width:100%;height:100%;object-fit:contain;display:block}
.pside{flex:1;display:flex;flex-direction:column}
table.rem{border-collapse:collapse;width:100%;font-size:7.5pt;margin-bottom:1mm}
table.rem th,table.rem td{border:0.2mm solid #aaa;padding:0.5mm 1mm;text-align:center}
table.rem th{background:#eef2ee;font-weight:600}
table.rem td:last-child{font-weight:700}
.lbl{font-size:6.5pt;color:#555;margin-top:1mm}
.lines{background:repeating-linear-gradient(to bottom,transparent 0,transparent 5.2mm,#bbb 5.2mm,#bbb calc(5.2mm + 0.2mm))}
.pf{border-top:0.3mm solid #333;margin-top:1.5mm;padding-top:1mm;font-size:7.5pt}
.pf span{display:inline-block;min-width:9mm;border-bottom:0.2mm solid #333;margin:0 2mm 0 0.5mm;text-align:center}
.cover{justify-content:flex-start;padding-top:14mm}
.ctitle{font-size:11pt;letter-spacing:0.3em;color:#2d6a4f;font-weight:700}
.cname{font-size:16pt;font-weight:800;margin:2mm 0 1mm}
.csub{font-size:10pt;margin-bottom:10mm}
.cline{font-size:9.5pt;border-bottom:0.2mm solid #333;padding:2.5mm 0 1mm;margin-bottom:2mm}
.cfoot{margin-top:auto;font-size:6.5pt;color:#666;line-height:1.5}
.cover .pg{position:absolute;right:5mm;bottom:4mm}
table.sc{border-collapse:collapse;width:100%;font-size:7.5pt}
table.sc th,table.sc td{border:0.2mm solid #888;padding:0.7mm 0.5mm;text-align:center;height:5.6mm}
table.sc th{background:#e8efe9}table.sc td.h{font-weight:700;background:#f4f6f3}
table.sc tr.tot td{font-weight:700;background:#f4f6f3}
.guide{padding:18mm 20mm;font-size:11pt;line-height:1.7}
.guide h1{font-size:18pt;margin:0 0 6mm}
.guide ol{padding-left:6mm}.guide li{margin-bottom:3mm}
.diag{display:flex;gap:8mm;align-items:center;margin:8mm 0}
.d{display:grid;grid-template-columns:30mm 30mm;grid-template-rows:42mm 42mm;border:0.3mm solid #333}
.dp{border:0.3mm dashed #999;display:flex;align-items:center;justify-content:center;text-align:center;font-size:14pt;font-weight:700;line-height:1.2}
.dp:nth-child(1),.dp:nth-child(2){transform:rotate(180deg)}
.dp small{font-size:8pt;font-weight:400}
.dtxt{font-size:9.5pt;color:#444;max-width:80mm}
.note{font-size:8.5pt;color:#666}
</style></head><body>${guide}${sheets.join('\n')}</body></html>`;
const out = path.join(__dirname, 'pocket-omurasaki.html');
fs.writeFileSync(out, html);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + out); await p.emulateMedia({ media: 'print' });
  await p.pdf({ path: path.join(__dirname, 'pocket-omurasaki.pdf'), format: 'A4', printBackground: true, preferCSSPageSize: true });
  await b.close(); console.log('ok');
})();
