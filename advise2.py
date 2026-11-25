#!/usr/bin/env python3
"""byeok.web.app(벽바둑 2) 화면 상태 → 다음 수. 사이트 좌표 r(행 A=0 위)·c(열 1=0).

    python3 advise2.py '{"P":[{"r":1,"c":1,"k":"o","o":0},...],"W":[["h",r,c],["v",r,c]],"me":0,"turn":0,"time":20}'
  W: h r,c = r 행과 r+1 행 사이(열 c) · v r,c = c 열과 c+1 열 사이(행 r)
출력: {"from":[r,c],"to":[r,c],"dir":"U|D|L|R","eval":…} 또는 {"pass":true}
"""
import json
import sys

import wallgo as W


def cell(r, c):
    return (W.N - 1 - r) * W.N + c


def rc(i):
    R, c = divmod(i, W.N)
    return [W.N - 1 - R, c]


def build(q):
    s = W.State(2, [[], []], 0, q["turn"], [0, 0], list(q.get("placing", [])), 0, [[], []], "s")
    for p in q["P"]:
        s.pieces[p["o"]].append(cell(p["r"], p["c"]))
        s.kinds[p["o"]].append(p["k"])
    for t, r, c in q["W"]:
        s.walls |= 1 << W.edge(cell(r, c), "D" if t == "h" else "R")
    return s


def main():
    q = json.loads(sys.argv[1])
    s = build(q)
    me = q.get("me", 0)
    if s.to_place:                                  # 사각말 배치 단계 — placing = 남은 배치 순서(예 [0,1,1,0])
        print(json.dumps({"place": rc(W.place_ai(s, me))}))
        return
    m = W.search(s, me, q.get("time", 20))
    if m is None:
        print(json.dumps({"pass": True}))
        return
    k, dest, d, _ = m
    dests = sorted({tuple(rc(x[1])) for x in W.moves(s) if x[0] == k})      # 검수용: 사이트가 보여 주는 이동 칸과 같아야 한다
    print(json.dumps({"from": rc(s.pieces[me][k]), "to": rc(dest), "dir": d, "eval": round(W.value(W.apply(s, m), me), 2), "dests": dests}))


if __name__ == "__main__":
    main()
