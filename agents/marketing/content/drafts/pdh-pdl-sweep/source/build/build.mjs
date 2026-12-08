// Generates index.html for the PDH/PDL sweep short from build/script.json + build/timing.json.
// Run: node build/build.mjs   (after python3 -I build/make_voice.py)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const script = JSON.parse(fs.readFileSync(path.join(root, 'build/script.json'), 'utf8'));
const timing = JSON.parse(fs.readFileSync(path.join(root, 'build/timing.json'), 'utf8'));
const D = Math.ceil(timing.duration * 10) / 10;

// ---------- palette (style: ChartTactix-like card, first sample; not locked) ----------
const C = {
  bg: '#F2F2F0', card: '#FFFFFF', ink: '#161616', grey: '#8A8A86', line: '#3A3A38',
  bull: '#14967A', bear: '#1B1B1B', red: '#E5484D', green: '#14967A', blue: '#78AAE6',
  pill: '#A9E0EC', accent: '#CF6200',
};

// ---------- words and captions from the timing ----------
const wordsOf = (seg) => seg.sentences.map((s) => {
  const toks = []; let key = false; let cur = '';
  const flush = () => { if (cur) { toks.push({ raw: cur, key }); cur = ''; } };
  for (const ch of s.text) {
    if (ch === '*') { flush(); key = !key; } else if (/\s/.test(ch)) flush(); else cur += ch;
  }
  flush();
  const wt = toks.map((t) => t.raw.replace(/[^\p{L}\p{N}]/gu, '').length + 1 + (/[.?!:,]$/.test(t.raw) ? 2 : 0));
  const sum = wt.reduce((a, b) => a + b, 0);
  let t0 = s.start; const out = [];
  toks.forEach((t, i) => {
    const d = ((s.end - s.start) * wt[i]) / sum;
    out.push({ ...t, start: t0, end: t0 + d }); t0 += d;
  });
  return out;
});
const SEG = Object.fromEntries(timing.segments.map((s) => [s.id, { ...s, words: wordsOf(s) }]));
// start time of the n-th (0-based) word of sentence si in segment id whose text matches re
function W(id, si, re, occ = 0) {
  const ws = SEG[id].words[si].filter((w) => new RegExp(re, 'i').test(w.raw));
  if (!ws[occ]) throw new Error(`no word ${re} in ${id}[${si}]`);
  return ws[occ].start;
}
const S0 = (id, si = 0) => SEG[id].sentences[si].start;
const E0 = (id, si = 0) => SEG[id].sentences[si].end;

// caption groups: max 3 words, break at punctuation
const groups = [];
for (const seg of timing.segments) {
  for (const ws of SEG[seg.id].words) {
    let g = [];
    ws.forEach((w, i) => {
      g.push(w);
      const brk = /[.?!:,]$/.test(w.raw) || g.length >= 3 || i === ws.length - 1;
      if (brk) { groups.push(g); g = []; }
    });
  }
}
// merge a lone trailing single word into the previous group when short
const capHtml = (g) => g.map((w) => {
  const t = w.raw.replace(/[.,:;]/g, '').toUpperCase();
  return `<span style="color:${w.key ? C.accent : C.ink}">${t}</span>`;
}).join('');
const capText = (g) => g.map((w) => w.raw.replace(/[.,:;]/g, '')).join(' ');

// ---------- chart geometry ----------
const P = (p) => +(1070 - (p - 95) * 4.92).toFixed(1);
const PDH = 200, PDL = 100, EQ = 150;
const yest = [
  [150, 160, 138, 142], [142, 150, 120, 126], [126, 140, 100, 118], [118, 148, 114, 144],
  [144, 170, 140, 166], [166, 190, 160, 186], [186, 200, 178, 182], [182, 186, 168, 172],
];
const today = [
  [172, 180, 166, 178], [178, 186, 174, 184], [184, 192, 180, 190], [190, 196, 186, 194],
  [194, 199, 190, 197], [197, 214, 195, 194], [194, 196, 182, 184], [184, 188, 174, 176],
  [176, 180, 162, 164], [164, 170, 152, 156], [156, 160, 144, 148], [148, 158, 146, 155],
  [155, 158, 128, 132], [132, 136, 108, 112], [112, 114, 100, 103],
];
const yx = (i) => 134 + i * 20, tx = (i) => 330 + i * 24;
const xL = 120, xR = 686, xLab = 696;
const cur6 = 205; // sweep candle first looks like a breakout (close 205), then closes back at 194

function candle(id, [o, h, l, c], cx, w, close = c) {
  const bull = c >= o; const col = bull ? C.bull : C.bear;
  const top = P(Math.max(o, close)), bot = P(Math.min(o, close));
  const bh = Math.max(4, bot - top);
  return `<g id="${id}" class="cd" opacity="0"><line x1="${cx}" x2="${cx}" y1="${P(h)}" y2="${P(l)}" stroke="${col}" stroke-width="3"/><rect id="${id}b" x="${cx - w / 2}" y="${top}" width="${w}" height="${bh}" fill="${col}"/></g>`;
}
function pill(id, text, x, y, { fill = C.ink, color = '#fff', size = 28, anchor = 'start', pad = 14 } = {}) {
  const w = Math.round(text.length * size * 0.6 + pad * 2), h = size + 16;
  const rx = anchor === 'start' ? x : anchor === 'end' ? x - w : x - w / 2;
  return `<g id="${id}" opacity="0"><rect x="${rx}" y="${y - h / 2}" width="${w}" height="${h}" rx="${h / 2}" fill="${fill}"/><text x="${rx + w / 2}" y="${y + size * 0.36}" text-anchor="middle" font-family="Inter" font-weight="700" font-size="${size}" fill="${color}">${text}</text></g>`;
}

const svg = [];
svg.push(`<rect id="yband" x="122" y="${P(PDH)}" width="170" height="${P(PDL) - P(PDH)}" fill="${C.blue}" opacity="0.16"/>`);
svg.push(`<line x1="304" x2="304" y1="445" y2="1070" stroke="#CFCFCB" stroke-width="2" stroke-dasharray="4 8"/>`);
svg.push(`<text x="${xL + 2}" y="1090" font-family="Inter" font-weight="700" font-size="28" fill="${C.grey}">GISTEREN</text>`);
svg.push(`<text x="322" y="1090" font-family="Inter" font-weight="700" font-size="28" fill="${C.grey}">VANDAAG</text>`);
// position boxes (behind candles)
const eX = tx(6) + 7;
svg.push(`<rect id="bxStop" x="${eX}" y="${P(217)}" width="${xR - eX}" height="${P(184) - P(217)}" fill="${C.red}" opacity="0"/>`);
svg.push(`<rect id="bxTP1" x="${eX}" y="${P(184)}" width="${xR - eX}" height="${P(EQ) - P(184)}" fill="${C.green}" opacity="0"/>`);
svg.push(`<rect id="bxTP2" x="${eX}" y="${P(EQ)}" width="${xR - eX}" height="${P(PDL) - P(EQ)}" fill="${C.green}" opacity="0"/>`);
// level lines
svg.push(`<line id="lnPDH" x1="${xL}" x2="${xR}" y1="${P(PDH)}" y2="${P(PDH)}" stroke="${C.line}" stroke-width="3" opacity="0.4"/>`);
svg.push(`<line id="lnPDL" x1="${xL}" x2="${xR}" y1="${P(PDL)}" y2="${P(PDL)}" stroke="${C.line}" stroke-width="3" opacity="0"/>`);
svg.push(`<line id="lnEQ" x1="${xL}" x2="${xR}" y1="${P(EQ)}" y2="${P(EQ)}" stroke="${C.grey}" stroke-width="3" stroke-dasharray="14 10" opacity="0"/>`);
// stop-order markers above PDH
[430, 458, 520, 548].forEach((x, i) => svg.push(`<circle id="stp${i}" cx="${x}" cy="${P(PDH) - 18 - (i % 2) * 14}" r="7" fill="${C.red}" opacity="0"/>`));
// candles
yest.forEach((c, i) => svg.push(candle(`y${i + 1}`, c, yx(i), 12)));
today.forEach((c, i) => svg.push(candle(`t${i + 1}`, c, tx(i), 14, i === 5 ? cur6 : c[3])));
// sweep ring + labels
svg.push(`<circle id="ring" cx="${tx(5)}" cy="${(P(214) + P(194)) / 2}" r="46" fill="none" stroke="${C.accent}" stroke-width="5" opacity="0"/>`);
svg.push(pill('lbSweep', 'SWEEP', tx(5) + 64, P(214) - 6, { fill: C.accent, size: 30 }));
svg.push(pill('lbStops', 'STOPS', tx(5) - 44, P(PDH) - 66, { fill: C.red, size: 28, anchor: 'end' }));
svg.push(pill('lbWick', 'LONTE', tx(5) - 22, P(209), { fill: C.ink, size: 28, anchor: 'end' }));
svg.push(pill('lbClose', 'SLUIT TERUG', tx(5) + 60, P(194) + 24, { fill: C.ink, size: 28 }));
svg.push(pill('lbConf', 'BEVESTIGING', tx(6) + 40, P(184) + 66, { fill: C.green, size: 28 }));
// right-hand labels
svg.push(pill('rPDH', 'PDH', xLab, P(PDH), { size: 28 }));
svg.push(pill('rPDL', 'PDL', xLab, P(PDL), { size: 28 }));
svg.push(pill('rEQ', 'EQ', xLab, P(EQ), { fill: C.grey, size: 28 }));
svg.push(pill('rStop', 'STOP', xLab, P(217), { fill: C.red, size: 28 }));
svg.push(pill('rEntry', 'ENTRY', xLab, P(184), { size: 28 }));
svg.push(pill('rTP1', 'TP1', xLab, P(EQ) + 50, { fill: C.green, size: 28 }));
svg.push(pill('rTP2', 'TP2', xLab, P(PDL) - 50, { fill: C.green, size: 28 }));
svg.push(`<line id="lnEntry" x1="${eX - 8}" x2="${xR}" y1="${P(184)}" y2="${P(184)}" stroke="${C.ink}" stroke-width="3" stroke-dasharray="8 8" opacity="0"/>`);
// hit marks
svg.push(`<g id="hit1" opacity="0"><circle cx="${tx(10)}" cy="${P(EQ)}" r="22" fill="${C.green}"/><path d="M ${tx(10) - 10} ${P(EQ)} l 7 8 l 13 -16" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>`);
svg.push(`<g id="hit2" opacity="0"><circle cx="${tx(14)}" cy="${P(PDL) - 2}" r="22" fill="${C.green}"/><path d="M ${tx(14) - 10} ${P(PDL) - 2} l 7 8 l 13 -16" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>`);
svg.push(pill('lbRev', 'OMGEKEERD BIJ PDL', 440, 760, { fill: C.ink, size: 30, anchor: 'middle', pad: 18 }));
// step tag
['1', '2', '3', '4'].forEach((n) => svg.push(pill(`step${n}`, `STAP ${n}`, 122, 440, { fill: C.accent, size: 32 })));
// question lines
svg.push(`<line id="lnA" x1="${tx(6) - 20}" x2="${xR}" y1="${P(218)}" y2="${P(218)}" stroke="${C.ink}" stroke-width="3" opacity="0"/>`);
svg.push(`<line id="lnB" x1="${tx(6) - 20}" x2="${xR}" y1="${P(140)}" y2="${P(140)}" stroke="${C.ink}" stroke-width="3" opacity="0"/>`);
[['A', P(218)], ['B', P(140)]].forEach(([L, y]) => svg.push(`<g id="mk${L}" opacity="0"><circle cx="${xLab + 26}" cy="${y}" r="26" fill="${C.ink}"/><text x="${xLab + 26}" y="${y + 11}" text-anchor="middle" font-family="Inter" font-weight="800" font-size="32" fill="#fff">${L}</text></g>`));
['3', '2', '1'].forEach((n) => svg.push(`<text id="cd${n}" x="580" y="700" text-anchor="middle" font-family="Archivo Black" font-size="170" fill="${C.accent}" opacity="0">${n}</text>`));

// ---------- timeline ----------
const T = [];
const add = (s) => T.push(s);
const fade = (sel, t, d = 0.25, to = 1) => add(`tl.fromTo('${sel}', { opacity: 0 }, { opacity: ${to}, duration: ${d}, ease: 'power2.out' }, ${t.toFixed(3)});`);
const out = (sel, t, d = 0.25) => add(`tl.to('${sel}', { opacity: 0, duration: ${d}, ease: 'power2.in' }, ${t.toFixed(3)});`);
const grow = (id, t, dur = 0.3) => {
  const [o] = id[0] === 'y' ? yest[+id.slice(1) - 1] : today[+id.slice(1) - 1];
  const cx = id[0] === 'y' ? yx(+id.slice(1) - 1) : tx(+id.slice(1) - 1);
  add(`tl.fromTo('#${id}', { opacity: 0, scaleY: 0.05, svgOrigin: '${cx} ${P(o)}' }, { opacity: 1, scaleY: 1, duration: ${dur}, ease: 'power2.out' }, ${t.toFixed(3)});`);
};

// yesterday candles are on screen from frame 0
yest.forEach((_, i) => add(`tl.set('#y${i + 1}', { opacity: 1 }, 0);`));
// hook: today climbs to PDH, then a breakout-looking candle
const hookStart = 0.2, hookBrk = W('hook', 0, '^breekt');
for (let i = 1; i <= 5; i++) grow(`t${i}`, hookStart + ((hookBrk - hookStart - 0.3) * (i - 1)) / 4);
grow('t6', hookBrk, 0.45);
// val: the breakout candle snaps back inside = sweep
const tVal = W('val', 0, '^val');
add(`tl.to('#t6b', { attr: { y: ${P(Math.max(194, 194))}, height: ${Math.max(4, P(194) - P(197) + 4)} }, duration: 0.45, ease: 'power2.inOut' }, ${tVal.toFixed(3)});`);
add(`tl.fromTo('#ring', { opacity: 0, scale: 1.4, svgOrigin: '${tx(5)} ${(P(214) + P(194)) / 2}' }, { opacity: 1, scale: 1, duration: 0.35, ease: 'power2.out' }, ${(tVal + 0.2).toFixed(3)});`);
fade('#lbSweep', W('val', 1, '^sweep'), 0.25);
// levels: names appear with the words
fade('#rPDH', W('levels', 1, '^PDH'), 0.2);
add(`tl.to('#lnPDH', { opacity: 1, duration: 0.25 }, ${W('levels', 1, '^PDH').toFixed(3)});`);
add(`tl.fromTo('#yband', { opacity: 0 }, { opacity: 0.16, duration: 0.4 }, ${S0('levels', 0).toFixed(3)});`);
fade('#rPDL', W('levels', 2, '^PDL'), 0.2);
fade('#lnPDL', W('levels', 2, '^PDL'), 0.3);
fade('#rEQ', W('levels', 3, '^EQ'), 0.2);
fade('#lnEQ', W('levels', 3, '^EQ'), 0.3);
// sweep explained: spotlight on the sweep candle
const sp = S0('sweep', 0);
const dimIds = ['y1', 'y2', 'y3', 'y4', 'y5', 'y6', 'y7', 'y8', 't1', 't2', 't3', 't4', 't5'].map((i) => `#${i}`).join(', ');
add(`tl.to('${dimIds}', { opacity: 0.22, duration: 0.4 }, ${sp.toFixed(3)});`);
add(`tl.to('#ring', { scale: 1.12, svgOrigin: '${tx(5)} ${(P(214) + P(194)) / 2}', duration: 0.3, yoyo: true, repeat: 1 }, ${(sp + 0.2).toFixed(3)});`);
[0, 1, 2, 3].forEach((i) => fade(`#stp${i}`, W('sweep', 1, '^schiet') - 0.6 + i * 0.1, 0.2));
fade('#lbStops', W('sweep', 1, '^stops'), 0.2);
add(`tl.to('#stp0, #stp1, #stp2, #stp3', { opacity: 0, scale: 1.8, duration: 0.3, ease: 'power2.in' }, ${W('sweep', 1, '^pakt').toFixed(3)});`);
out('#lbStops', W('sweep', 1, '^terug'), 0.25);
// wick: long wick, closes back inside
fade('#lbWick', W('wick', 0, '^lont'), 0.2);
fade('#lbClose', W('wick', 0, '^binnen'), 0.2);
out('#lbWick', W('wick', 0, '^binnen'), 0.2);
// steps
const stepIn = (n, t, tOut) => { fade(`#step${n}`, t, 0.2); out(`#step${n}`, tOut, 0.2); };
add(`tl.to('${dimIds}', { opacity: 1, duration: 0.4 }, ${S0('s1', 0).toFixed(3)});`);
out('#lbSweep', S0('s1', 0), 0.2); out('#lbClose', S0('s1', 0), 0.2); out('#ring', S0('s1', 0), 0.2);
stepIn(1, S0('s1', 0), S0('s2', 0) - 0.05);
[['#lnPDH', 'PDH'], ['#lnPDL', 'PDL'], ['#lnEQ', 'EQ']].forEach(([sel, nm], i) => {
  add(`tl.fromTo('${sel}', { strokeWidth: 3 }, { strokeWidth: 8, duration: 0.2, yoyo: true, repeat: 1 }, ${(W('s1', 0, '^' + nm) ).toFixed(3)});`);
});
stepIn(2, S0('s2', 0), S0('s3', 0) - 0.05);
add(`tl.to('#ring', { opacity: 1, duration: 0.3 }, ${W('s2', 0, '^sweep').toFixed(3)});`);
add(`tl.to('#ring', { opacity: 0, duration: 0.3 }, ${(E0('s2', 0) - 0.1).toFixed(3)});`);
stepIn(3, S0('s3', 0), S0('s4', 0) - 0.05);
grow('t7', W('s3', 0, '^body') + 0.1, 0.35);
fade('#lbConf', W('s3', 1, '^bevestiging'), 0.25);
stepIn(4, S0('s4', 0), S0('tp', 0) - 0.05);
add(`tl.fromTo('#lnEntry', { opacity: 0 }, { opacity: 1, duration: 0.25 }, ${W('s4', 0, '^stap', 1).toFixed(3)});`);
fade('#rEntry', W('s4', 0, '^stap', 1), 0.25);
add(`tl.fromTo('#bxStop', { opacity: 0 }, { opacity: 0.3, duration: 0.35 }, ${W('s4', 0, '^stop').toFixed(3)});`);
fade('#rStop', W('s4', 0, '^stop'), 0.25);
out('#lbConf', S0('tp', 0), 0.2);
// targets
add(`tl.fromTo('#bxTP1', { opacity: 0 }, { opacity: 0.26, duration: 0.35 }, ${W('tp', 0, '^EQ').toFixed(3)});`);
fade('#rTP1', W('tp', 0, '^EQ'), 0.25);
add(`tl.fromTo('#bxTP2', { opacity: 0 }, { opacity: 0.16, duration: 0.35 }, ${W('tp', 1, '^andere').toFixed(3)});`);
fade('#rTP2', W('tp', 1, '^andere'), 0.25);
// the run: price travels to EQ then PDL
const rShort = W('run', 0, '^short'), rEQ = W('run', 0, '^EQ'), rPDL = W('run', 0, '^PDL');
for (let i = 8; i <= 11; i++) grow(`t${i}`, rShort + ((rEQ - rShort + 0.5) * (i - 8)) / 3, 0.3);
fade('#hit1', rEQ + 0.55, 0.25);
for (let i = 12; i <= 15; i++) grow(`t${i}`, rEQ + 0.7 + ((rPDL - rEQ + 0.3) * (i - 12)) / 3, 0.3);
fade('#hit2', Math.max(rPDL + 0.6, SEG.run.sentences[0].end - 0.1), 0.25);
fade('#lbRev', W('run', 1, '^draai'), 0.3);
out('#lbRev', E0('run', 1) + 0.2, 0.3);
// disclaimer line lives in the captions (voice + words); question chart:
const qs = S0('ask', 1);
const clearSel = '#t8, #t9, #t10, #t11, #t12, #t13, #t14, #t15, #bxStop, #bxTP1, #bxTP2, #hit1, #hit2, #rStop, #rEntry, #rTP1, #rTP2, #lnEntry';
add(`tl.to('${clearSel}', { opacity: 0, duration: 0.4 }, ${qs.toFixed(3)});`);
fade('#lnA', W('ask', 3, '^Optie'), 0.3); fade('#mkA', W('ask', 3, '^Optie'), 0.3);
fade('#lnB', W('ask', 4, '^Optie'), 0.3); fade('#mkB', W('ask', 4, '^Optie'), 0.3);
const cd0 = E0('ask', 5) + 0.15, cdStep = 0.95;
['3', '2', '1'].forEach((n, i) => {
  add(`tl.fromTo('#cd${n}', { opacity: 0, scale: 1.4, svgOrigin: '580 640' }, { opacity: 1, scale: 1, duration: 0.25, ease: 'power2.out' }, ${(cd0 + i * cdStep).toFixed(3)});`);
  add(`tl.to('#cd${n}', { opacity: 0, duration: 0.2 }, ${(cd0 + (i + 1) * cdStep - 0.2).toFixed(3)});`);
});

// captions
const capEls = [], capTl = [];
groups.forEach((g, i) => {
  const st = Math.max(0.12, g[0].start - 0.03);
  const nextSt = i + 1 < groups.length ? groups[i + 1][0].start - 0.03 : D;
  const en = Math.min(nextSt - 0.02, g[g.length - 1].end + 0.2);
  const chars = capText(g).length;
  const fs = Math.min(64, Math.floor(660 / (chars * 0.74)));
  capEls.push(`<div id="cg${i}" class="cg" style="font-size:${fs}px">${capHtml(g)}</div>`);
  capTl.push(`tl.fromTo('#cg${i}', { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.1, ease: 'power2.out' }, ${st.toFixed(3)});`);
  capTl.push(`tl.to('#cg${i}', { opacity: 0, duration: 0.08, ease: 'power2.in' }, ${(en - 0.08).toFixed(3)});`);
  capTl.push(`tl.set('#cg${i}', { opacity: 0, visibility: 'hidden' }, ${en.toFixed(3)});`);
});

// ---------- html ----------
const html = `<!doctype html>
<html lang="nl">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: ${C.bg}; }
      #root { position: relative; width: 1080px; height: 1920px; font-family: 'Inter', sans-serif; background: ${C.bg}; }
      .abs { position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; }
      #card { position: absolute; left: 60px; top: 395px; width: 780px; height: 715px; background: ${C.card}; border-radius: 28px; box-shadow: 0 14px 40px rgba(0,0,0,0.10); }
      #wm { position: absolute; left: 60px; top: 690px; width: 780px; text-align: center; font-family: 'Archivo Black'; font-size: 150px; letter-spacing: -2px; color: rgba(20,150,122,0.05); }
      #title { position: absolute; left: 120px; top: 298px; width: 660px; text-align: center; }
      #title span { display: inline-block; background: ${C.pill}; color: ${C.ink}; font-weight: 800; font-size: 46px; padding: 10px 30px; border-radius: 12px; letter-spacing: 1px; }
      #caps { position: absolute; left: 120px; top: 1128px; width: 660px; height: 120px; }
      .cg { position: absolute; left: 0; top: 0; width: 660px; height: 120px; display: flex; align-items: center; justify-content: center; gap: 0.32em; text-align: center; font-family: 'Archivo Black'; line-height: 1.05; white-space: nowrap; -webkit-text-stroke: 0; paint-order: stroke fill; text-shadow: 0 0 0 transparent; opacity: 0; overflow: visible; }
      #foot { position: absolute; left: 0; top: 1300px; width: 900px; text-align: center; font-weight: 700; font-size: 30px; color: ${C.grey}; letter-spacing: 1px; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${D}" data-width="1080" data-height="1920">
      <div id="card-clip" class="clip abs" data-start="0" data-duration="${D}" data-track-index="0"><div id="card"></div><div id="wm" data-layout-ignore>trade-aim</div></div>
      <div id="title-clip" class="clip abs" data-start="0" data-duration="${D}" data-track-index="1"><div id="title"><span>PDH &amp; PDL SWEEP</span></div></div>
      <div id="chart-clip" class="clip abs" data-start="0" data-duration="${D}" data-track-index="2">
        <svg id="chart" class="abs" width="1080" height="1920" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
${svg.map((s) => '          ' + s).join('\n')}
        </svg>
      </div>
      <div id="caps-clip" class="clip abs" data-start="0" data-duration="${D}" data-track-index="3" data-track-kind="captions"><div id="caps">
${capEls.map((s) => '        ' + s).join('\n')}
      </div></div>
      <div id="foot-clip" class="clip abs" data-start="0" data-duration="${D}" data-track-index="4"><div id="foot" data-layout-ignore>trade-aim &middot; educatief voorbeeld, geen financieel advies</div></div>
      <audio id="voice" class="clip" data-start="0" data-duration="${D}" data-track-index="5" src="assets/voice.wav" data-volume="1"></audio>
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
${T.map((s) => '      ' + s).join('\n')}
${capTl.map((s) => '      ' + s).join('\n')}
      window.__timelines['main'] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
`;
fs.writeFileSync(path.join(root, 'index.html'), html);
console.log('index.html written, duration', D, 's, caption groups', groups.length);
