import fs from 'node:fs'; import vm from 'node:vm';
const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
export function logic(){ const m = html.match(/\/\*LOGIC-START\*\/([\s\S]*?)\/\*LOGIC-END\*\//); if(!m) throw new Error('no LOGIC block');
  const ctx = {}; vm.createContext(ctx); vm.runInContext(m[1] + '\n;globalThis.__L={essayText,highlight,applyEdits,cardsOf,clozeOf,normAns,isCorrect,grade,INTERVAL,DAY,dueCards,mergeProgress,wordDiff,diffScore};', ctx); const L={}; for(const [k,v] of Object.entries(ctx.__L)) L[k]=typeof v==='function'?(...a)=>{const r=v(...a);return r==null?r:structuredClone(r)}:structuredClone(v); return L; }
export const F = JSON.parse(fs.readFileSync(new URL('./fixtures/essays.json', import.meta.url), 'utf8'));
