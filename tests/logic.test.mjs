import test from 'node:test'; import assert from 'node:assert/strict';
import { logic, F } from './load.mjs';
const L = logic();
const xs = p => p.filter(s => s.x !== undefined);

test('essayText joins all sentences', () => { assert.ok(L.essayText(F[1]).startsWith('Fewer people')); assert.ok(L.essayText(F[1]).includes('To sum up')); });
test('highlight: duplicate matches all marked', () => { const p = L.highlight('However, however it is.', [{en:'However',match:'however'},{en:'it is',match:'it is'}]); assert.equal(xs(p).length, 3); assert.equal(p.map(s=>s.t).join(''), 'However, however it is.'); });
test('highlight: longer match wins on overlap', () => { const p = L.highlight('On the other hand, yes.', F[0].expressions); const h = xs(p); assert.equal(h.length, 1); assert.equal(h[0].t, 'On the other hand'); assert.equal(F[0].expressions[h[0].x].en, 'On the other hand'); });
test('highlight: invalid regex ignored', () => { assert.deepEqual(L.highlight('abc', [{match:'('}]), [{t:'abc'}]); });
test('highlight: no exprs returns single piece', () => { assert.deepEqual(L.highlight('abc', []), [{t:'abc'}]); });
test('applyEdits: labels, removed, added, no mutation', () => {
  const before = JSON.stringify(F[0]);
  const e2 = L.applyEdits(F[0], {labels:{1:'새 라벨'}, removed:['However'], added:[{en:'residents',ko:'주민',kind:'topic',match:'residents',p:1,examples:[]}], u:1});
  assert.equal(e2.paragraphs[1].labelKo, '새 라벨'); assert.ok(!e2.expressions.some(x=>x.en==='However')); assert.ok(e2.expressions.some(x=>x.en==='residents'));
  assert.equal(JSON.stringify(F[0]), before); });
test('applyEdits: undefined edit returns equal essay', () => { assert.deepEqual(L.applyEdits(F[1], undefined), F[1]); });
test('cardsOf: id is essayId|en', () => { const c = L.cardsOf(F); assert.equal(c.length, 7); assert.equal(c[0].id, '901|It is often argued that'); assert.equal(c[0].x, 0); });
test('clozeOf: blank in source sentence', () => { const z = L.clozeOf(F[0], 3); assert.equal(z.answer, 'This is because'); assert.equal(z.before, ''); assert.equal(z.after, ' green areas reduce stress.'); });
test('clozeOf: falls back when no sentence matches', () => { const z = L.clozeOf(F[0], 99); assert.equal(z, null); });
test('isCorrect: lenient case/punct/space', () => { assert.ok(L.isCorrect('  it is often ARGUED that. ', 'It is often argued that')); assert.ok(!L.isCorrect('it is argued that', 'It is often argued that')); assert.ok(!L.isCorrect('', 'However')); });
test('grade: know moves box up and due later; forget resets', () => { const srs = {cards:{}}; const now = 1e12;
  L.grade(srs, 'a', 2, now); assert.equal(srs.cards.a.box, 1); assert.equal(srs.cards.a.seen, 1); assert.ok(srs.cards.a.due > now);
  L.grade(srs, 'a', 0, now); assert.equal(srs.cards.a.box, 0); assert.equal(srs.cards.a.due, now); });
test('dueCards: unseen and past-due are due', () => { const c = L.cardsOf(F); const srs = {cards:{[c[0].id]:{box:2,due:5e12,seen:3}}}; assert.equal(L.dueCards(c, srs, 1e12).length, c.length - 1); });
test('mergeProgress: srs seen larger wins, tie → later due', () => { const m = L.mergeProgress({srs:{cards:{a:{seen:1,due:5},b:{seen:2,due:1}}}}, {srs:{cards:{a:{seen:2,due:1},b:{seen:2,due:9},c:{seen:1,due:1}}}}); assert.equal(m.srs.cards.a.seen, 2); assert.equal(m.srs.cards.b.due, 9); assert.ok(m.srs.cards.c); });
test('mergeProgress: edits newest u wins', () => { const m = L.mergeProgress({edits:{a:{u:2,labels:{0:'L'}}}}, {edits:{a:{u:1,labels:{0:'R'}},b:{u:1}}}); assert.equal(m.edits.a.labels[0], 'L'); assert.ok(m.edits.b); });
test('mergeProgress: logs union by at+what', () => { const m = L.mergeProgress({logs:{'2026-11-30':[{at:1,what:'card'}]}}, {logs:{'2026-11-30':[{at:1,what:'card'},{at:2,what:'rebuild'}]}}); assert.equal(m.logs['2026-11-30'].length, 2); });
test('mergeProgress: bmMeta newest t wins; rebuild dates union', () => { const m = L.mergeProgress({bmMeta:{k:{on:true,t:2}},rebuild:{'901':{dates:['2026-11-29'],score:3}}}, {bmMeta:{k:{on:false,t:1}},rebuild:{'901':{dates:['2026-11-30'],score:5}}}); assert.equal(m.bmMeta.k.on, true); assert.deepEqual(m.rebuild['901'].dates, ['2026-11-29','2026-11-30']); });
test('mergeProgress: missing remote keeps local', () => { const loc = {srs:{cards:{a:{seen:1,due:1}}}}; const m = L.mergeProgress(loc, null); assert.equal(m.srs.cards.a.seen, 1); });
