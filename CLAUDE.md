# IELTS Trainer — 작업 규칙

GitHub Pages 앱: https://bom5252.github.io/ielts-study/
앱 = `index.html` 한 파일 (공개 저장소 `bom5252/ielts-study`).
데이터 = 비공개 저장소 `bom5252/ielts-study-data`의 `essays.json`(에세이 분석) + `progress.json`(앱 기록).
설계: `docs/superpowers/specs/2026-11-30-ielts-writing-design.md`

## 절대 규칙
- **에세이 원문·분석은 `ielts-study-data`에만 넣는다.** 공개 저장소(`ielts-study`)의 코드, 테스트, 커밋 메시지 어디에도 넣지 않는다. 사이트(ieltsprepz) 자료는 저작권이 있다.
- 테스트 픽스처(`tests/fixtures/essays.json`)는 직접 지은 가짜 에세이만.

## 새 에세이 추가 (사용자가 문제 + 모범답안을 붙여넣으면)
1. `ielts-study-data`를 pull.
2. `essays.json`에 에세이 객체를 하나 추가한다. 형식:
   - `id`: 사이트 문제 번호를 세 자리로 ("001"), `task`: 2, `no`: 번호(숫자), `source`: 샘플 링크
   - `topicKo`: 주제 한국어 요약(짧게), `question`: 영어 문제 그대로, `questionKo`: 문제 번역, `band`, `words`, `addedAt`
   - `paragraphs`: 문단마다 `{role, roleKo, labelKo, outlineKo, sentences}`
     - `role`: intro / body / conclusion, `roleKo`: 서론 / 본론 1 / 본론 2 / 결론
     - `labelKo`: 문단 역할 (예: "문제 재진술 + 입장", "주장 + 근거 + 예시")
     - `outlineKo`: 문단 내용 한국어 한 줄 (다시 짜보기에서 순서 맞추기에 쓰임, 서로 구별되게)
     - `sentences`: 영어 문장 배열, 원문 그대로 한 문장씩
     - `sentencesKo`: 문장마다 자연스러운 한국어 해석 (개수 같게, 영작 연습 문제로 쓰임)
   - `videos`(선택): 사용자가 준 관련 영상 [{youtubeId(11자), title, channel, noteKo(내용 요약 + 에세이에 쓸 만한 점)}]
   - 원본을 고쳐 쓴 경우: `revised`: {fromBand, by:"Claude", noteKo}, `original`: {band, paragraphs:[[원문 문장...]]} — 화면 위에 "원본 보기"로 접혀 나옴. review.weak에 [원본] 문제 → 고친 점을 적는다.
   - `review`: {bandKo: 밴드 판단 한두 문장(추정임을 밝힘), good: [], weak: [], tips: []} — 솔직하게, 아쉬운 점은 구체적으로
   - `expressions`: **12~20개**, 세 종류가 고루 섞이게
     - `kind`: `link`(연결어) / `topic`(주제 어휘·콜로케이션) / `frame`(다른 주제에도 쓰는 문장 틀)
     - `en`: 표현(에세이 속 형태), `ko`: 뜻, `note`: 쓰임 설명(한국어, 짧게), `p`: 나오는 문단 번호(0부터)
     - `match`: 에세이 문장과 예문에서 표현을 찾는 정규식(대소문자 무시로 쓰임). 변형(복수형, 시제)도 걸리게.
     - `examples`: 2개 `{en, ko, topic}` — **다른 IELTS 주제**(교육, 환경, 기술, 건강, 일, 도시, 범죄 등)에 응용, B2~C1 수준, 둘 다 `match`에 걸려야 한다.
   - 사용자가 사이트의 한국어 개요·핵심 표현도 붙여넣으면 참고하되, 개요는 새로 쓰고 핵심 표현은 빠짐없이 포함한다.
3. `node tools/check-essays.mjs <ielts-study-data>/essays.json` → `OK`가 나와야 한다 (warn은 개수 경고).
4. `ielts-study-data`에 커밋/푸시. 사용자에게 앱 기록 탭에서 "지금 동기화"를 누르라고 안내.

## 앱 수정할 때
- 순수 로직은 `/*LOGIC-START*/ … /*LOGIC-END*/` 블록 안에. 테스트: `node --test tests/*.test.mjs`
- 화면 테스트: `python3 tests/smoke.py` (헤드리스 크롬, GitHub API는 가짜 응답). 스크린샷: `python3 tests/smoke.py shots` → `/tmp/shot-*.png`
- 둘 다 통과한 뒤 커밋/푸시.

## 화면 원칙 (사용자 요청)
- 영어 문단은 처음에 가린다. 에세이 목록에는 영어 문제를 보이지 않는다.
- 맨 아래 "관련 영상"(videos: [{youtubeId, title, channel, noteKo}]) — 평가 카드 다음, youtube-nocookie 임베드.
- 관련 영상 아래 "영상 메모": 댓글처럼 최신순, 수정·삭제(두 번 눌러 삭제). progress.vnotes {id:{id,essay,t,u,text,ed?,del?}}, 병합은 u 최신.
- 문단 펼치면 "한국어 해석"(sentencesKo), 맨 아래 "이 에세이 평가"(review: bandKo, good, weak, tips — Claude 추정임을 표시).
- 써보기: 한 문장씩 필사(영어 보고) / 영작(sentencesKo 보고), 단어 단위 비교, 위치는 progress.write에.
- 듣기: 문단마다 ▶ 듣기(문장 단위로 이어 읽고 읽는 문장 표시), 펼친 문장을 누르면 그 문장만. 브라우저 음성(speechSynthesis), 영국식 목소리 우선, 속도 3단계.
- 상단 탭: 오늘 · 리딩 · 리스닝 · 스피킹 · 라이팅 · 기록. 라이팅 하위 탭: 에세이 · 표현 카드 · 다시 짜보기 · 써보기 · 북마크.
- 에세이·다시 짜보기·써보기 상세: 위에 ← 목록 / ‹ 이전 / 다음 ›(번호순), 에세이 맨 아래에 이전·다음 에세이 카드.
- 디자인은 english-review 앱과 같게: Pretendard, 무채색 + 딥블루, 말하기 계열 버튼만 코랄.
- 리딩/리스닝/스피킹은 아직 "준비 중". 스피킹은 사용자가 교재 PDF를 주면 따로 설계한다.

## 기록 데이터 (`progress.json`)
- `srs.cards[에세이id|표현en]` = {box, due, seen}, `logs[YYYY-MM-DD]` = [{at, what:"card"|"rebuild", ...}]
- `bmMeta[에세이id|표현en]` = {on, t}, `edits[에세이id]` = {labels:{문단idx:labelKo}, removed:[en], added:[표현], u}
- `rebuild[에세이id]` = {dates:[...], score}
- 병합: 카드는 seen 큰 쪽(같으면 due 늦은 쪽), 로그는 at+what 합집합, bmMeta는 t·edits는 u 최신, rebuild 날짜 합집합.
- **표현 `en`을 바꾸면 그 표현의 카드 기록·북마크·빼기 기록이 풀린다.** 이미 올린 에세이의 `en`은 되도록 바꾸지 않는다.
