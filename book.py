#!/usr/bin/env python3
"""수별 승률 책 — 국면마다 「이 수를 둔 판이 몇 판, 그중 둔 쪽이 몇 판 이겼나」를 모은다.

    python3 book.py ingest                    # records/*.json(wallgo.app 기보)을 책에 넣는다
    python3 book.py selfplay --games 50       # 자가 대국: 책 안에서는 UCB 로 여러 수를 시험, 밖에서는 빠른 평가 수
    python3 book.py show                      # 시작 국면(배치) 각 수의 판 수·승률
    python3 book.py query '<advise.py 와 같은 JSON>'   # 그 국면의 수별 승률 + 각 수 뒤 상대 응수 승률

책은 book.json.gz 에 쌓인다(국면 키 → 수 키 → [판 수, 둔 쪽 승]). 끝까지 간 판만 넣는다.
wallgo.app 규칙(2인, 배치 뒤 파랑 먼저)만 다룬다.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import pathlib
import random
import sys
import time

import wallgo as W

PATH = pathlib.Path(__file__).with_name("book.json.gz")
PLY_LIMIT = 24          # 책에 넣는 깊이(배치 4수 + 이동 20수) — 그 뒤는 국면이 거의 안 겹친다


def load() -> dict:
    try:
        return json.loads(gzip.decompress(PATH.read_bytes()))
    except OSError:
        return {}


def save(book: dict) -> None:
    PATH.write_bytes(gzip.compress(json.dumps(book, separators=(",", ":")).encode()))


def key(s: W.State) -> str:
    """국면 키 — 말 자리(플레이어별 정렬)·벽·차례·남은 배치. 말 번호 순서와 무관하게 같은 국면이면 같은 키."""
    return f"{'|'.join(','.join(map(str, sorted(p))) for p in s.pieces)}#{s.walls:x}#{s.turn}#{''.join(map(str, s.to_place))}"


def mkey(s: W.State, m) -> str:
    """수 키 — 배치는 칸, 이동은 「출발-도착-벽」(칸 이름)."""
    if isinstance(m, int):
        return W.name(m)
    k, dest, d, _ = m
    return f"{W.name(s.pieces[s.turn][k])}-{W.name(dest)}-{d}"


def record_game(book: dict, path: list[tuple[str, str, int]], winner: int | None) -> None:
    """path = [(국면 키, 수 키, 둔 사람)]. winner None = 무승부(반 승)."""
    for pk, mk, who in path:
        e = book.setdefault(pk, {}).setdefault(mk, [0, 0.0])
        e[0] += 1
        e[1] += 1.0 if winner == who else 0.5 if winner is None else 0.0


def winner_of(s: W.State) -> int | None:
    sc = W.score(s)
    return 0 if sc[0] > sc[1] else 1 if sc[1] > sc[0] else None


# ── 기보 넣기 ──
def ingest() -> None:
    import records as R
    book = load()
    n = 0
    for f in sorted(R.DIR.glob("*.json")):
        rec = json.loads(f.read_text())
        s, err = R.replay(rec)
        if err or not W.over(s):
            continue
        # 다시 재생하며 경로를 모은다
        t = W.new_game(2)
        path = []
        for log in rec["data"]["logs"]:
            if len(path) >= PLY_LIMIT:
                break
            a, d = log["actionType"], log.get("data") or {}
            if a == "place-piece":
                c = R.cell(d["x"], d["y"])
                path.append((key(t), W.name(c), t.to_place[0]))
                t = W.place(t, c)
            elif a == "place-wall":
                b = log["before"]
                src, dst, dr = R.cell(b["x"], b["y"]), R.cell(d["x"], d["y"]), R.DMAP[d["dir"]]
                m = next(m for m in W.moves(t) if m[0] == t.pieces[t.turn].index(src) and m[1] == dst and m[2] == dr)
                path.append((key(t), mkey(t, m), t.turn))
                t = W.apply(t, m)
            elif a == "skip-turn":
                t = W.apply(t, None)
        record_game(book, path, winner_of(s))
        n += 1
    save(book)
    print(f"기보 {n}판 넣음 · 책 국면 {len(book)}")


# ── 자가 대국 ──
def ucb_pick(book: dict, s: W.State, cands: list, c: float = 1.2):
    """책에 있는 국면이면 UCB(승률 + 탐험) — 안 둬 본 후보가 있으면 먼저. cands = [(수, 수 키)]."""
    st = book.get(key(s), {})
    total = sum(v[0] for v in st.values()) + 1
    best, bv = None, -1e9
    for m, mk in cands:
        n, w = st.get(mk, (0, 0.0))
        v = 1e6 + random.random() if n == 0 else w / n + c * math.sqrt(math.log(total) / n)
        if v > bv:
            best, bv = m, v
    return best


def fast_move(s: W.State, noise: float):
    """책 밖: 1수 평가 + 약간의 무작위(같은 판만 되풀이하지 않게)."""
    ms = W.moves(s)
    if not ms:
        return None
    me = s.turn
    scored = sorted(((W.value(W.apply(s, m), me) + random.gauss(0, noise), m) for m in ms), key=lambda x: -x[0])
    return scored[0][1]


def selfplay(games: int, width: int, noise: float, seed: int) -> None:
    random.seed(seed)
    W.W_EVAL = W.W_HAND                      # 자가 대국은 빠른 평가(mob 계산 없음)
    book = load()
    t0 = time.time()
    res = [0, 0, 0]
    for g in range(games):
        s = W.new_game(2)
        path = []
        while not W.over(s) and len(path) < 200:
            ply = len(path)
            if s.to_place:
                who = s.to_place[0]
                occ = s.occ()
                # 배치 후보: 평가 상위 width 칸 — 책 안에서 고루 시험
                cells = sorted((c for c in range(W.CELLS) if c not in occ), key=lambda c: -W.value(W.place(s, c), who))[:width]
                c = ucb_pick(book, s, [(c, W.name(c)) for c in cells])
                path.append((key(s), W.name(c), who))
                s = W.place(s, c)
                continue
            if not W.moves(s):
                s = W.apply(s, None)
                path.append(None)
                continue
            if ply < PLY_LIMIT:
                ms = W.moves(s)
                top = sorted(ms, key=lambda m: -W.value(W.apply(s, m), s.turn))[:width]
                m = ucb_pick(book, s, [(m, mkey(s, m)) for m in top])
            else:
                m = fast_move(s, noise)
            path.append((key(s), mkey(s, m), s.turn))
            s = W.apply(s, m)
        if not W.over(s):
            continue
        w = winner_of(s)
        record_game(book, [p for p in path[:PLY_LIMIT] if p], w)
        res[2 if w is None else w] += 1
        if (g + 1) % 10 == 0:
            save(book)
            print(f"{g + 1}판 · 빨강 {res[0]} 파랑 {res[1]} 무 {res[2]} · 책 국면 {len(book)} · {time.time() - t0:.0f}초", flush=True)
    save(book)
    print(f"끝 {games}판 · 빨강 {res[0]} 파랑 {res[1]} 무 {res[2]} · 책 국면 {len(book)}")


# ── 보기 ──
def stats(book: dict, s: W.State, top: int = 8) -> list[dict]:
    st = book.get(key(s), {})
    rows = sorted(({"move": mk, "n": v[0], "win": round(v[1] / v[0], 3)} for mk, v in st.items()), key=lambda r: (-r["n"], -r["win"]))
    return rows[:top]


def query(s: W.State, top: int = 6) -> list[dict]:
    """각 수의 승률과, 그 수 뒤 상대가 둔 응수들의 승률(상대 기준)."""
    book = load()
    out = []
    for r in stats(book, s, top):
        nxt = None
        if s.to_place:
            nxt = W.place(s, W.parse_cell(r["move"]))
        else:
            for m in W.moves(s):
                if mkey(s, m) == r["move"]:
                    nxt = W.apply(s, m)
                    break
        r["replies"] = stats(book, nxt, 4) if nxt is not None else []
        out.append(r)
    return out


def bonus(s: W.State, m, min_n: int = 10) -> float:
    """탐색 뿌리에서 쓰는 책 가산 — 충분히 둬 본 수만, 승률 0.5 기준 ±."""
    st = _BOOK.get(key(s), {}) if _BOOK is not None else {}
    v = st.get(mkey(s, m))
    if not v or v[0] < min_n:
        return 0.0
    return 8.0 * (v[1] / v[0] - 0.5)


_BOOK = None


def use_book() -> None:
    global _BOOK
    _BOOK = load()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ingest", "selfplay", "show", "query"])
    ap.add_argument("state", nargs="?")
    ap.add_argument("--games", type=int, default=50)
    ap.add_argument("--width", type=int, default=6, help="책 안에서 시험할 후보 수")
    ap.add_argument("--noise", type=float, default=0.8)
    ap.add_argument("--seed", type=int, default=int(time.time()))
    a = ap.parse_args()
    if a.cmd == "ingest":
        ingest()
    elif a.cmd == "selfplay":
        selfplay(a.games, a.width, a.noise, a.seed)
    elif a.cmd == "show":
        print(json.dumps(query(W.new_game(2)), ensure_ascii=False, indent=1))
    else:
        import advise
        print(json.dumps(query(advise.build(json.loads(a.state))), ensure_ascii=False, indent=1))
