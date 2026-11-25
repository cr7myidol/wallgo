# 벽바둑(Wall Go) 엔진·AI

데블스 플랜에 나온 벽바둑의 규칙 엔진과 탐색 AI다. 두 사이트 규칙을 모두 지원한다.

- wallgo.app (벽바둑 1): 일반 말, 시작 말 빨강 B6·F2 / 파랑 B2·F6, 빨-파-파-빨 배치, 배치 뒤 파랑이 먼저 움직임
- byeok.web.app (벽바둑 2): 사각말(한 방향 1~2칸)·원형말(1칸 + 꺾어 1칸), 원형말 고정, 배치 뒤 선이 먼저 움직임

## 파일

| 파일 | 하는 일 |
|---|---|
| `wallgo.py` | 규칙 엔진, 평가, 알파베타 탐색, 터미널 대국(`play`·`advise`·`bench`·`test`) |
| `records.py` | wallgo.app 기보 받기(`fetch`), 엔진으로 재생해 규칙 검증(`check`) |
| `learn.py` | 기보로 평가 가중치 맞추기(로지스틱 회귀) → `weights.json` |
| `advise.py` | wallgo.app 화면 상태(JSON) → 다음 수 |
| `advise2.py` | byeok.web.app 화면 상태(JSON) → 다음 수 |
| `duel.py` | 학습 가중치 vs 손 가중치 대전 |
| `records_byeok/` | byeok.web.app 대국 기보 |

## 쓰기

```
python3 wallgo.py test                 # 규칙 시험
python3 wallgo.py play                 # 사람 vs AI
python3 records.py fetch --n 200 && python3 records.py check
python3 learn.py
```

## 확인된 것

- wallgo.app 기보 993판을 재생해 모든 수가 합법, 끝 점수 일치
- wallgo.app AI 「고수」에 36:12 승
- byeok.web.app AI 「어려움」에 23:23 동점 규칙(가장 넓은 구역 8 대 12) 패 — 평가에 동점 규칙을 넣었다

## 남은 것

- 탐색 속도: 파이썬이라 2~3수 앞까지만 읽는다(byeok AI 는 8수)
- byeok: 모두 연달아 넘기면 끝나는 규칙 미반영
