---
name: wallgo
description: 벽바둑(Wall Go, 데블스 플랜) 두기·조언·학습 — wallgo.app(벽바둑 1)·byeok.web.app(벽바둑 2, 사각·원형말)에서 브라우저로 직접 두거나, 상대 수를 받아 다음 수와 수별 승률을 알려 주거나, 기보·자가 대국으로 엔진을 더 가르칠 때. 「벽바둑 둬」「벽바둑 이겨」「이 판 다음 수」「벽바둑 학습」.
---

# 벽바둑

엔진·책·학습 코드는 저장소 하나에 있다. `WG=/Users/an/work/wallgo`(GitHub ansj1105/wallgo, 비공개). 모든 명령은 `cd $WG` 뒤 `python3 …`.
엔진이 수를 고르고, 내가 그 수를 화면에 넣고 결과를 확인한다. 수를 머리로 정하지 않는다 — 엔진 답을 쓴다.

## 규칙 요약 (자세한 것은 references/rules.md)

- 7×7. 내 차례에 말 하나를 움직이고, 움직인 말의 상하좌우 면 하나에 벽을 반드시 세운다. 움직일 말이 없으면 넘긴다.
- 모든 공간에 한 사람 말만 남으면 끝. 점수 = 내 말이 있는 공간 칸 수 합, 같으면 가장 넓은 공간.
- 벽바둑 1(wallgo.app): 일반 말 1~2칸(꺾기·제자리 가능). 시작 빨강 B6·F2 / 파랑 B2·F6, 빨-파-파-빨 배치, **배치 뒤 파랑 먼저**.
- 벽바둑 2(byeok.web.app): 사각말 = 한 방향 1~2칸, 원형말 = 1칸 또는 1칸 뒤 좌·우로 꺾어 1칸. 원형말 고정, 사각말 2개씩 배치, **배치 뒤 선 먼저**.

## 브라우저로 두기

claude-in-chrome 으로 사이트를 연다(새 탭이 내 탭 그룹이 아니면 그 탭을 navigate 해서 쓴다). 화면 상태 읽기·수 넣기 함수는 references/browser.md 의 JS 를 페이지에 한 번 넣고 쓴다.

한 수 순서:
1. 상태 읽기 — wallgo.app `__state()`, byeok `__bk()`.
2. 다음 수 — wallgo.app `python3 advise.py '<상태 JSON>'`, byeok `python3 advise2.py '<상태 JSON>'`. 생각 시간 `"time"` 20~40초.
3. 넣기 — wallgo.app `await __play(fx,fy,tx,ty,dir)`, byeok `await __play2(fr,fc,tr,tc,'U|D|L|R')`. 상대 수를 기다린 뒤 새 상태를 돌려준다.
4. **검수** — byeok 은 `__play2` 가 돌려주는 사이트 이동 칸(`dests`)과 advise2 의 `dests` 가 같은지 본다. 다르면 멈추고 규칙 차이를 보고한다(엔진이 틀린 것).
5. 끝나면(`over` 또는 화면 「게임 종료」) 점수를 읽어 보고하고, 기보를 `records_byeok/`(byeok)에 남긴다. wallgo.app 은 기보 사이트에 자동으로 쌓인다.

수마다 길게 설명하지 않는다 — 몇 수째·평가값만 짧게. 진 판은 원인(평가 부족·수읽기 깊이)을 한 줄로 남긴다.

## 조언만 하기 (사람이 두고 내가 다음 수를 알려 줄 때)

`python3 wallgo.py advise` — 양쪽 수를 입력받는 터미널 대국, `hint` 로 추천. 또는 화면 상태를 advise.py 에 넣는다.
advise.py 출력의 `book` = 그 국면에서 각 수를 둔 판 수(`n`)·둔 쪽 승률(`win`)과, 그 수 뒤 상대 응수(`replies`)의 승률. 판 수가 적으면(10 미만) 참고만.

## 학습

- 기보 받기·규칙 검증: `python3 records.py fetch --date YYYY-MM-DD --n 400` → `python3 records.py check`(어긋남 0 이어야 한다)
- 평가 가중치: `python3 learn.py` → weights.json
- 수별 승률 책: `python3 book.py ingest`(기보) · `python3 book.py selfplay --games 500`(자가 대국 — 책 안에서는 UCB 로 여러 수를 고루 시험) · `python3 book.py show`
- 바꾼 뒤에는 `python3 wallgo.py test` 와 `records.py check` 를 다시 돌리고, 저장소에 커밋·푸시한다. records/ 는 남의 기보라 올리지 않는다(.gitignore).
