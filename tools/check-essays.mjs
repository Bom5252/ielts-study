// 사용: node tools/check-essays.mjs <essays.json>
// 문제가 있으면 줄마다 출력하고 exit 1. 경고(warn)만 있으면 exit 0.
import fs from 'node:fs';

const file = process.argv[2];
if (!file) { console.log('usage: node tools/check-essays.mjs <essays.json>'); process.exit(2); }
const essays = JSON.parse(fs.readFileSync(file, 'utf8'));
const errs = [], warns = [];
const REQ = ['id', 'task', 'topicKo', 'question', 'questionKo', 'paragraphs', 'expressions'];
const ROLES = ['intro', 'body', 'conclusion'], KINDS = ['link', 'topic', 'frame'];
const ids = new Set();

for (const e of essays) {
  const at = `#${e.id ?? '?'}`;
  for (const k of REQ) if (e[k] == null || e[k] === '') errs.push(`${at}: missing ${k}`);
  if (ids.has(e.id)) errs.push(`${at}: duplicate id`); ids.add(e.id);
  (e.paragraphs || []).forEach((p, i) => {
    if (!ROLES.includes(p.role)) errs.push(`${at} p${i}: bad role "${p.role}"`);
    if (!Array.isArray(p.sentences) || !p.sentences.length) errs.push(`${at} p${i}: missing sentences`);
    for (const k of ['roleKo', 'labelKo', 'outlineKo']) if (!p[k]) errs.push(`${at} p${i}: missing ${k}`);
    if (!p.sentencesKo) warns.push(`${at} p${i}: warn missing sentencesKo (해석·영작 연습에 필요)`);
    else if (!Array.isArray(p.sentencesKo) || p.sentencesKo.length !== (p.sentences || []).length || p.sentencesKo.some(t => !t)) errs.push(`${at} p${i}: sentencesKo must have one Korean line per sentence`);
  });
  if (!e.review) warns.push(`${at}: warn missing review`);
  else { const r = e.review; if (typeof r.bandKo !== 'string' || !['good', 'weak', 'tips'].every(k => Array.isArray(r[k]) && r[k].every(t => typeof t === 'string' && t))) errs.push(`${at}: review needs bandKo (text) and good/weak/tips (lists of text)`); }
  for (const v of e.videos || []) if (!/^[\w-]{11}$/.test(v.youtubeId || '') || !v.title) errs.push(`${at}: video needs an 11-character youtubeId and a title`);
  const ex = e.expressions || [];
  if (ex.length < 12 || ex.length > 20) warns.push(`${at}: warn ${ex.length} expressions (aim 12-20)`);
  for (const x of ex) {
    const w = `${at} "${x.en}"`;
    for (const k of ['en', 'ko', 'match']) if (!x[k]) errs.push(`${w}: missing ${k}`);
    if (!KINDS.includes(x.kind)) errs.push(`${w}: bad kind "${x.kind}"`);
    let re; try { re = new RegExp(x.match, 'i'); } catch { errs.push(`${w}: bad regex ${x.match}`); continue; }
    const para = e.paragraphs?.[x.p];
    if (!para) errs.push(`${w}: p ${x.p} is not a paragraph`);
    else if (!re.test(para.sentences.join(' '))) errs.push(`${w}: match not found in paragraph ${x.p}`);
    if (!Array.isArray(x.examples) || x.examples.length !== 2) errs.push(`${w}: needs 2 examples`);
    else x.examples.forEach((s, j) => { if (!re.test(s.en || '')) errs.push(`${w}: example ${j + 1} does not match`); if (!s.ko) errs.push(`${w}: example ${j + 1} missing ko`); });
  }
}
for (const l of [...errs, ...warns]) console.log(l);
console.log(errs.length ? `FAIL ${errs.length} error(s)` : `OK ${essays.length} essay(s)`);
process.exit(errs.length ? 1 : 0);
