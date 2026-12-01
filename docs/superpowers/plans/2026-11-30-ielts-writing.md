# IELTS 라이팅 탭 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 모범 에세이를 분해해 보고, 표현 카드로 복습하고, 다시 짜보기로 확인하는 GitHub Pages 앱(라이팅 탭)을 만든다.

**Architecture:** 기존 english-review처럼 `index.html` 한 파일. 순수 로직은 `/*LOGIC-START*/ … /*LOGIC-END*/` 블록에 모아 node 테스트가 그 블록만 잘라 `vm`으로 실행한다. 데이터는 비공개 저장소 `ielts-study-data`(essays.json, progress.json)를 GitHub Contents API로 읽고 쓴다.

**Tech Stack:** 바닐라 JS/HTML/CSS, node 22 (`node --test`), 헤드리스 Chrome(playwright python)로 화면 확인.

**Spec:** `docs/superpowers/specs/2026-11-30-ielts-writing-design.md`

**참고 코드:** `/home/claude/ref/english-review/index.html` (CSS 변수·컴포넌트, `LS`, `ymd`, `shuffle`, `grade`, `INTERVAL`, `gh`, `mergeIn`, `pull/push/schedulePush`, `vHome`의 21일 칸, `vLog`).

## Global Constraints
- 공개 저장소 `bom5252/ielts-study`에는 에세이 원문·분석·SEED를 절대 넣지 않는다. 테스트 픽스처는 직접 지은 가짜 에세이만.
- 데이터 저장소: `bom5252/ielts-study-data` (private). 파일: `essays.json`, `progress.json`.
- 디자인: 기존 앱 CSS 변수 그대로 (`--bg --surface --ink --mute --line --soft --blue --blueSoft --coral --ok`), Pretendard, light-dark().
- 상단 탭 순서: 오늘 · 리딩 · 리스닝 · 스피킹 · 라이팅 · 기록. 라이팅 하위 탭: 에세이 · 표현 카드 · 다시 짜보기 · 북마크.
- 영어 문단은 처음에 가린다. 목록에는 영어 문제를 보이지 않는다.
- 표현 종류: `link`(연결어) `topic`(주제 어휘) `frame`(문장 틀). 카드 간격은 기존 `INTERVAL`, `grade(c,g)` (g: 0 모름 / 1 애매 / 2 알아).
- localStorage 키 접두사 `ielts.` (같은 github.io 도메인의 english-review와 충돌 방지).

## Review Focus
1. 토큰 없음/만료/저장소 없음 → 앱이 깨지지 않고 캐시된 에세이 + 기록 탭 안내를 보여야 한다.
2. `match` 정규식이 문장에 안 걸리거나 잘못된 정규식 → 하이라이트만 빠지고 화면은 정상, 검사 스크립트가 커밋 전에 잡는다.
3. 같은 표현이 에세이에 두 번 나옴 / 표현끼리 겹침 → 하이라이트가 HTML을 깨지 않는다(긴 것 우선, 겹치면 앞의 것).
4. 빈칸 답에 대소문자·구두점·앞뒤 공백 차이 → 정답 처리.
5. 두 기기에서 같은 에세이 edits를 고침 → `u`가 최신인 쪽이 이긴다, 카드 기록은 잃지 않는다.

---

### Task 0: 저장소 준비 (사용자 + Claude)
- [ ] 사용자: GitHub에서 `ielts-study`(Public) 와 `ielts-study-data`(Private) 생성, `ielts-study`는 Settings → Pages → main/(root).
- [ ] 사용자: 기존 fine-grained 토큰에 `ielts-study-data` 추가 (Contents read/write).
- [ ] Claude: 두 저장소를 push 권한으로 세션에 연결, 클론. 이 spec/plan을 `ielts-study/docs/superpowers/`에 커밋.

### Task 1: 로직 블록 + 테스트 하네스

**Files:** Create `index.html`(뼈대+LOGIC 블록), `tests/load.mjs`, `tests/logic.test.mjs`, `tests/fixtures/essays.json`(가짜 에세이 2편, 문단 4개, 표현 각 종류 포함, 중복·겹침 표현 포함)

**Interfaces — Produces (LOGIC 블록, 전부 순수 함수):**
- `load.mjs`: `export function logic(): object` — index.html에서 블록을 잘라 `vm.runInNewContext` 후 전역 반환.
- `essayText(e): string` — 문장 전부 이어 붙임
- `highlight(text: string, exprs: Expr[]): Array<{t:string, x?:number}>` — 조각 배열(x = 표현 인덱스). 잘못된 정규식은 건너뜀, 긴 매치 우선, 겹치면 앞선 것.
- `applyEdits(e: Essay, ed?: Edit): Essay` — labels{문단idx:labelKo}, removed[en], added[Expr] 적용한 복사본
- `cardsOf(essays: Essay[]): Card[]` — `{id:"essayId|en", e, x}`
- `clozeOf(e, x): {before, after, answer}` — 표현이 있는 문장에서 빈칸
- `normAns(s): string` / `isCorrect(input, answer): boolean`
- `grade`, `INTERVAL`, `dueCards(cards, srs, now)`
- `mergeProgress(local, remote): progress` — srs(seen 큰 쪽, 같으면 due 늦은 쪽), logs(at+what 합집합), bmMeta/edits(u·t 최신), rebuild(날짜 합집합)

- [ ] **Step 1: 실패 테스트 작성** — 대표 단언:
```js
test('highlight: 중복·겹침', ()=>{ const p=L.highlight('However, however it is.',[{en:'However',match:'however'},{en:'it is',match:'it is'}]); assert.equal(p.filter(s=>s.x!==undefined).length,3) })
test('highlight: 잘못된 정규식 무시', ()=>{ assert.deepEqual(L.highlight('abc',[{match:'('}]),[{t:'abc'}]) })
test('isCorrect 관대함', ()=>{ assert.ok(L.isCorrect('  it is often ARGUED that. ','It is often argued that')) })
test('applyEdits', ()=>{ const e2=L.applyEdits(F[0],{labels:{1:'새 라벨'},removed:[F[0].expressions[0].en],added:[],u:1}); assert.equal(e2.paragraphs[1].labelKo,'새 라벨'); assert.equal(e2.expressions.length,F[0].expressions.length-1); assert.notEqual(F[0].paragraphs[1].labelKo,'새 라벨') })
test('mergeProgress edits u 최신', ()=>{ const m=L.mergeProgress({edits:{a:{u:2,labels:{0:'L'}}}},{edits:{a:{u:1,labels:{0:'R'}}}}); assert.equal(m.edits.a.labels[0],'L') })
test('mergeProgress srs seen 큰 쪽', ...)
test('dueCards', ...)  test('clozeOf', ...)  test('cardsOf id 형식', ...)
```
- [ ] **Step 2:** `node --test tests/` → FAIL
- [ ] **Step 3:** LOGIC 블록 구현 (grade/INTERVAL은 기존 앱에서 가져옴)
- [ ] **Step 4:** `node --test tests/` → 전부 PASS
- [ ] **Step 5:** commit `feat: logic block and tests`

### Task 2: 에세이 데이터 검사 스크립트

**Files:** Create `tools/check-essays.mjs`, `tests/check.test.mjs`

**Interfaces:** `node tools/check-essays.mjs <essays.json>` → 문제 있으면 줄마다 출력 후 exit 1. 검사: 필수 키, id 중복, role∈{intro,body,conclusion}, kind∈{link,topic,frame}, 정규식 컴파일, `match`가 `p`번 문단 문장에 걸림, 예문 2개 모두 걸림, 표현 12~20개(경고만).

- [ ] 테스트: 픽스처는 통과, 일부러 망가뜨린 사본(안 걸리는 match)은 exit 1 + 메시지에 표현 en 포함 → FAIL 확인 → 구현 → PASS → commit `feat: essay data checker`

### Task 3: 앱 셸 — 디자인, 라우팅, 탭, 저장/동기화

**Files:** Modify `index.html`

**Interfaces — Produces:** `state = {essays, progress, sync:{repo, token}}`, `route()`(hash → view), `render()`, `save()`(localStorage + `schedulePush`), `pull()/push()`(ielts-study-data, Contents API, sha 사용, `mergeProgress`), `loadEssays()`(API → `ielts.essays` 캐시, 실패 시 캐시).
- 기존 CSS 복사, 헤더 "IELTS 공부", 상단 탭 6개, 라이팅 하위 탭 4개. 리딩/리스닝/스피킹 = "준비 중" 카드.
- 기록 탭: 저장소(기본 `bom5252/ielts-study-data`)·토큰 입력, 지금 동기화, 상태 문구, 백업 받기/불러오기, 날짜별 로그.
- 오늘 탭: 오늘 복습 카드 수/전체, 21일 칸, 이어 볼 에세이, 카드 복습 버튼.
- 토큰 없음/401/404: 빈 상태 카드 "기록 탭에서 토큰을 넣어 주세요" + 캐시가 있으면 캐시 사용.

- [ ] `tests/smoke.py`(playwright, `file://`, 픽스처를 `ielts.essays`에 주입): 탭 6개 순서, 해시 이동 시 각 뷰 렌더, 콘솔 에러 0, 토큰 없이도 오늘 탭 렌더 → 실패 확인 → 구현 → PASS → 라이트/다크 모바일(390px) 스크린샷 육안 확인 → commit `feat: app shell, sync, today and log tabs`

### Task 4: 에세이 목록 + 상세(분해 보기) + 수정 + 북마크

**Files:** Modify `index.html`, `tests/smoke.py`

- 목록: `#NNN`, topicKo, 숙련도 점 4개(box≥3 비율), 다시 짜보기 완료 표시. 영어 없음.
- 상세 `#essay-ID`: 문제(탭→questionKo), 문단 카드(roleKo · labelKo, outlineKo), 영어 가림 → 탭 펼침, "모두 펼치기". `highlight()` 조각을 종류별 클래스 `hl-link/hl-topic/hl-frame`로.
- 표현 탭 → 시트: en, ko, note, 예문 2개(topic 표시), ☆ 북마크(`ielts.bmMeta`, 키 `essayId|en`).
- 수정 모드: 라벨 수정, 표현 빼기, 선택 텍스트 → "표현으로 저장"(ko·kind 입력, match는 선택 텍스트 이스케이프) → `progress.edits[id]`에 u=Date.now().
- [ ] smoke: 목록에 영어 문제 텍스트 없음, 문단 처음 가려짐→탭하면 보임, 하이라이트 개수 = 매치 수, 표현 빼기 후 새로고침해도 유지, ☆ 후 북마크 탭에 나옴 → 실패→구현→PASS→ commit `feat: essay list, breakdown view, edits, bookmarks`

### Task 5: 표현 카드

- 범위 선택: 오늘 복습 / 전체 / 북마크 / 에세이별 / 종류별. 앞면 ko + 종류 + `clozeOf` 문장, 뒷면 en + 예문 1 + 출처 링크. 모름/애매/알아 → `grade` → 로그(`what:'card'`).
- [ ] smoke: 오늘 범위 카드 수 = `dueCards` 수, "알아" 후 due 증가·다음 카드로 → 실패→구현→PASS→ commit `feat: expression cards`

### Task 6: 다시 짜보기

- `#rebuild-ID`: ① 문단 순서(outlineKo 섞음, 탭으로 순서) ② 본론 문단 하나의 문장 순서 ③ 빈칸 채우기(전체 에세이, 표현 빈칸 + ko 힌트, `isCorrect`). 틀린 표현 카드는 box 0·due=지금. 끝나면 `progress.rebuild[id]={dates:[ymd], score}`, 로그.
- [ ] smoke: 정답 순서로 탭하면 완료 표시, 틀린 빈칸 → 해당 카드 due ≤ now → 실패→구현→PASS→ commit `feat: rebuild drills`

### Task 7: 작업 규칙 문서 + 배포 + 첫 에세이

**Files:** Create `CLAUDE.md`, `README.md`
- CLAUDE.md: spec 6·7장의 데이터 형식과 에세이 추가 흐름, "에세이는 ielts-study-data에만", 커밋 전 `check-essays` 실행, 화면 원칙.
- [ ] `node --test tests/` + `python3 tests/smoke.py` PASS → `ielts-study` push → Pages 주소 열어 콘솔 에러 0 확인
- [ ] 사용자가 붙여넣은 첫 에세이로 `ielts-study-data/essays.json` 생성 → `check-essays` 통과 → push → 실제 주소에서 토큰 넣고 동기화되는지 사용자와 확인
