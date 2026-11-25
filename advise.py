#!/usr/bin/env python3
"""wallgo.app 화면 상태(JSON) → 다음 수. 좌표는 사이트 것(x 0=왼쪽, y 0=맨 위), 벽 dir 0=상 1=하 2=좌 3=우.

    python3 advise.py '{"pieces":[{"x":1,"y":1,"c":"r"},...],"walls":[[x,y,dir],...],"placing":["b","b","r"],"turn":"r","me":"r","time":20}'
출력: {"place":[x,y]} 또는 {"from":[x,y],"to":[x,y],"dir":d} 또는 {"pass":true}
"""
import json
import sys

import book
import wallgo as W

book.use_book()

SDIR = {"U": 0, "D": 1, "L": 2, "R": 3}
INV = {v: k for k, v in SDIR.items()}
PL = {"r": 0, "b": 1}


def cell(x, y):
    return (W.N - 1 - y) * W.N + x


def xy(i):
    r, c = divmod(i, W.N)
    return [c, W.N - 1 - r]


def build(q):
    s = W.State(2, [[], []], 0, PL[q["turn"]], [0, 0], [PL[c] for c in q.get("placing", [])], 1)
    for p in q["pieces"]:
        s.pieces[PL[p["c"]]].append(cell(p["x"], p["y"]))
    for x, y, d in q.get("walls", []):
        e = W.edge(cell(x, y), INV[d])
        if e is not None:
            s.walls |= 1 << e
    return s


def main():
    q = json.loads(sys.argv[1])
    s = build(q)
    me = PL[q["me"]]
    seen = book.query(s, 4)                         # 이 국면 수별 승률 + 상대 응수(기보·자가 대국)
    if s.to_place:
        print(json.dumps({"place": xy(W.place_ai(s, me)), "book": seen}, ensure_ascii=False))
        return
    m = W.search(s, me, q.get("time", 20))
    if m is None:
        print(json.dumps({"pass": True}))
        return
    k, dest, d, _ = m
    print(json.dumps({"from": xy(s.pieces[me][k]), "to": xy(dest), "dir": SDIR[d], "eval": round(W.value(W.apply(s, m), me), 2), "book": seen}, ensure_ascii=False))


if __name__ == "__main__":
    main()
