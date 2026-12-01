# IELTS Trainer

IELTS 아카데믹 라이팅 모범 에세이에서 구조와 표현을 익히는 개인용 웹앱.

- 앱: https://bom5252.github.io/ielts-study/
- 에세이 데이터와 기록은 비공개 저장소 `ielts-study-data`에 있고, 앱은 기록 탭에 넣은 GitHub 토큰으로 불러와요. 토큰이 없으면 에세이가 보이지 않아요.

## 처음 쓸 때
1. 기록 탭 → 토큰(fine-grained, `ielts-study-data` Contents read/write) 붙여넣기 → "저장하고 동기화".
2. 라이팅 탭에 에세이가 나타나요.

## 에세이 추가
Claude 채팅에 문제 번호, 문제, 모범답안(사이트의 개요·핵심 표현도 있으면 함께)을 붙여넣으면, Claude가 분석해서 `ielts-study-data`에 올려요. 그다음 앱 기록 탭에서 "지금 동기화".

## 알아둘 점
- 이 저장소(공개)에는 코드만 있어요. 에세이 원문은 올리지 않아요.
- 기록은 기기마다 브라우저에 저장되고, 토큰이 있으면 `ielts-study-data/progress.json`으로 합쳐져요.
