#!/usr/bin/env python3
"""벽바둑(Wall Go, 데블스 플랜: 데스룸 5일차 감옥 매치) — 규칙 엔진 + 이기는 AI.

규칙(나무위키 「데블스 플랜: 데스룸/5일차」 5.1 룰):
- 7×7 판. 순서대로 말 1개를 1칸 또는 2칸(상하좌우, 꺾어도 됨) 옮기고, 옮긴 말의 상하좌우 면 중 한 곳에 벽을 반드시 세운다.
  - 다른 말이 있는 칸으로는 못 간다. 지나온 칸으로 되돌아갈 수 있다(E3→E3 같은 「제자리」도 이렇게 된다).
  - 이동 경로에 벽이 있으면 그 방향으로는 못 간다. 이미 벽이 있는 면에는 벽을 못 세운다.
- 벽 때문에 모든 플레이어의 공간이 서로 갈리면 즉시 끝난다.
  점수 = 내 말이 있는 공간들의 칸 수 합. 같으면 가장 넓은 공간이 큰 쪽.
- 1라운드(3인): 말 2개씩, 배치 순서 1-2-3-3-2-1, 각자 한 번 「벽 부수기」(이동 경로의 벽 하나를 부수고 지나감).
- 2라운드(2인): 말 4개씩(2개는 고정 — 방송: 선 B6·F2, 후 B2·F6), 남은 2개는 1-2-2-1 순서로 배치, 벽 부수기 없음.

규칙에 안 적혀 있어 정한 것(바꾸려면 아래 상수/함수):
- 판 가장자리에는 벽을 세우지 않는다(이미 막혀 있다).
- 움직일 수 있는 말이 하나도 없으면 그 차례는 넘긴다.

사용:
  python3 wallgo.py play            # 2인전: 당신(선) vs AI
  python3 wallgo.py play --you 2    # 당신이 후공
  python3 wallgo.py play --players 3 --you 1   # 3인전(1라운드 규칙)
  python3 wallgo.py advise          # 양쪽 수를 직접 입력, 'hint' 치면 AI 추천 — 다른 곳에서 두는 판을 따라가며 쓰기
  python3 wallgo.py bench --games 20   # AI vs 탐욕(1수 앞) 대전 — 이기는지 확인
입력: 배치 'D4' / 수 'F2 D2 L'(출발 도착 벽방향 U·D·L·R) / 벽 부수기가 필요한 수는 끝에 '!' / 'hint' / 'quit'
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from dataclasses import dataclass, field

N = 7
CELLS = N * N
DIRS = {"U": (1, 0), "D": (-1, 0), "L": (0, -1), "R": (0, 1)}
PERP = {"U": ("L", "R"), "D": ("L", "R"), "L": ("U", "D"), "R": ("U", "D")}   # 원형말: 1칸 뒤 좌·우로 꺾기


def rc(i: int) -> tuple[int, int]:
    return divmod(i, N)


def name(i: int) -> str:
    r, c = rc(i)
    return f"{'ABCDEFG'[c]}{r + 1}"


def parse_cell(s: str) -> int:
    s = s.strip().upper()
    c, r = "ABCDEFG".index(s[0]), int(s[1:]) - 1
    if not (0 <= r < N):
        raise ValueError(s)
    return r * N + c


def edge(i: int, d: str) -> int | None:
    """칸 i 의 d 면 벽 번호(가장자리면 None). 오른쪽 벽 = i, 위쪽 벽 = 64 + i."""
    r, c = rc(i)
    if d == "R":
        return None if c == N - 1 else i
    if d == "L":
        return None if c == 0 else i - 1
    if d == "U":
        return None if r == N - 1 else 64 + i
    return None if r == 0 else 64 + i - N


def step(i: int, d: str) -> int:
    dr, dc = DIRS[d]
    return i + dr * N + dc


# 칸마다 (벽 번호, 이웃 칸) — 가장자리 면은 빠진다. open_/edge 를 부르는 대신 이것을 돈다(탐색 속도).
ADJ = [[(edge(i, d), step(i, d)) for d in DIRS if edge(i, d) is not None] for i in range(CELLS)]
_REG: dict[int, list[list[int]]] = {}


def regions_of(walls: int) -> list[list[int]]:
    """벽 상태 → 공간들. 같은 벽 상태는 다시 계산하지 않는다(탐색 중 같은 벽 상태를 여러 번 본다)."""
    hit = _REG.get(walls)
    if hit is not None:
        return hit
    seen, out = [False] * CELLS, []
    for i in range(CELLS):
        if seen[i]:
            continue
        seen[i] = True
        stack, reg = [i], []
        while stack:
            x = stack.pop()
            reg.append(x)
            for e, y in ADJ[x]:
                if not (walls >> e) & 1 and not seen[y]:
                    seen[y] = True
                    stack.append(y)
        out.append(reg)
    if len(_REG) > 200000:
        _REG.clear()
    _REG[walls] = out
    return out


@dataclass
class State:
    players: int
    pieces: list[list[int]]               # 플레이어별 말 칸
    walls: int = 0                        # 벽 비트(edge 번호)
    turn: int = 0
    breaks: list[int] = field(default_factory=list)   # 남은 벽 부수기
    to_place: list[int] = field(default_factory=list)  # 배치 순서(남은 것)
    first: int = 0                        # 배치가 끝난 뒤 먼저 움직이는 플레이어
    kinds: list | None = None             # 벽바둑 2: 플레이어별 말 종류('s' 사각·'o' 원형), None 이면 모두 일반 말
    place_kind: str | None = None         # 벽바둑 2: 새로 놓는 말 종류

    def copy(self) -> "State":
        return State(self.players, [p[:] for p in self.pieces], self.walls, self.turn, self.breaks[:], self.to_place[:], self.first,
                     [k[:] for k in self.kinds] if self.kinds else None, self.place_kind)

    def occ(self) -> set[int]:
        return {x for p in self.pieces for x in p}

    def open_(self, i: int, d: str) -> bool:
        e = edge(i, d)
        return e is not None and not (self.walls >> e) & 1


# 배치가 끝난 뒤 첫 이동: wallgo.app 은 파랑(후, P2)이 먼저(기보 60판 확인). 방송 2라운드는 선(P1)이 먼저였다.
FIRST_MOVER = 1


def new_game2() -> State:
    """벽바둑 2(byeok.web.app 2인): 원형말 고정 선 B2·F6 / 후 B6·F2(사이트 좌표 = 행 A~G 위에서, 열 1~7), 사각말 2개씩 1-2-2-1 배치,
    배치 뒤 선이 먼저 움직임. 엔진 칸 이름(A~G 열, 1~7 행 아래서)으로는 선 B6·F2 / 후 F6·B2 — 판 모양은 같다."""
    return State(2, [[parse_cell("B6"), parse_cell("F2")], [parse_cell("F6"), parse_cell("B2")]], 0, 0, [0, 0], [0, 1, 1, 0], 0,
                 [["o", "o"], ["o", "o"]], "s")


def new_game(players: int) -> State:
    if players == 2:
        return State(2, [[parse_cell("B6"), parse_cell("F2")], [parse_cell("B2"), parse_cell("F6")]], 0, 0, [0, 0], [0, 1, 1, 0],
                     FIRST_MOVER)
    return State(3, [[], [], []], 0, 0, [1, 1, 1], [0, 1, 2, 2, 1, 0], 0)


# ── 수 만들기 ──
Move = tuple  # (말 번호, 도착, 벽 방향, 부순 벽 edge 또는 None)


def moves(s: State) -> list[Move]:
    me = s.turn
    occ = s.occ()
    out = []
    for k, p in enumerate(s.pieces[me]):
        others = occ - {p}
        seen = set()
        kind = s.kinds[me][k] if s.kinds else None
        for d1 in DIRS:
            e1 = edge(p, d1)
            if e1 is None:
                continue
            n1 = step(p, d1)
            if n1 in others:
                continue
            b1 = (s.walls >> e1) & 1
            if b1 and not s.breaks[me]:
                continue
            br1 = e1 if b1 else None
            seen.add((n1, br1))
            for d2 in (d1,) if kind == "s" else PERP[d1] if kind == "o" else DIRS:
                e2 = edge(n1, d2)
                if e2 is None:
                    continue
                n2 = step(n1, d2)
                if n2 in others:
                    continue
                b2 = (s.walls >> e2) & 1 and e2 != br1
                if b2 and (br1 is not None or not s.breaks[me]):
                    continue
                seen.add((n2, br1 if br1 is not None else (e2 if b2 else None)))
        for dest, br in seen:
            w = s.walls & ~(1 << br) if br is not None else s.walls
            for d in DIRS:
                e = edge(dest, d)
                if e is not None and not (w >> e) & 1:
                    out.append((k, dest, d, br))
    return out


def apply(s: State, m: Move | None) -> State:
    t = s.copy()
    if m is not None:
        k, dest, d, br = m
        if br is not None:
            t.walls &= ~(1 << br)
            t.breaks[t.turn] -= 1
        t.pieces[t.turn][k] = dest
        t.walls |= 1 << edge(dest, d)
    t.turn = (t.turn + 1) % t.players
    return t


def place(s: State, cell: int) -> State:
    t = s.copy()
    who = t.to_place.pop(0)
    t.pieces[who].append(cell)
    if t.kinds is not None:
        t.kinds[who].append(t.place_kind)
    t.turn = t.to_place[0] if t.to_place else t.first
    return t


# ── 공간·점수 ──
def regions(s: State) -> list[list[int]]:
    return regions_of(s.walls)


def owners(s: State) -> dict[int, int]:
    return {x: pl for pl, ps in enumerate(s.pieces) for x in ps}


def over(s: State) -> bool:
    if s.to_place:
        return False
    own = owners(s)
    return all(len({own[x] for x in r if x in own}) <= 1 for r in regions(s))


def score(s: State) -> list[tuple[int, int]]:
    """플레이어별 (칸 수 합, 가장 넓은 공간)."""
    own = owners(s)
    tot = [[0, 0] for _ in range(s.players)]
    for r in regions(s):
        for pl in {own[x] for x in r if x in own}:
            tot[pl][0] += len(r)
            tot[pl][1] = max(tot[pl][1], len(r))
    return [tuple(x) for x in tot]


# ── 평가 ──
FEATS = ("vor", "settled", "trap3", "trap2", "mob", "tomove")
# 손으로 정한 기본값. weights.json(learn.py 가 기보로 맞춘 값)이 있으면 그것을 쓴다.
W_HAND = {"vor": 1.0, "settled": 0.0, "trap3": -1.5, "trap2": 0.0, "mob": 0.0, "tomove": 0.0}
try:
    import json as _json
    import pathlib as _pl
    W_EVAL = _json.loads((_pl.Path(__file__).with_name("weights.json")).read_text())["w"]
except (OSError, ValueError, KeyError):
    W_EVAL = W_HAND


def features(s: State) -> list[dict[str, float]]:
    """플레이어별 특징 — vor: 갈린 공간은 정확히, 섞인 공간은 말에서 가까운 칸(벽 따라 거리, 같으면 나눔)
    settled: 이미 혼자 가진 공간 칸 수 · trap3/trap2: 세·두 면이 막힌 말 수(「호구」) · mob: 움직일 수 있는 수 · tomove: 지금 차례."""
    own = owners(s)
    occ = s.occ()
    f = [{k: 0.0 for k in FEATS} for _ in range(s.players)]
    for r in regions(s):
        pls = {own[x] for x in r if x in own}
        if not pls:
            continue
        if len(pls) == 1:
            pl = next(iter(pls))
            f[pl]["vor"] += len(r)
            f[pl]["settled"] += len(r)
            continue
        rs = set(r)
        dist = {}
        for pl in pls:
            dd = {x: 0 for x in s.pieces[pl] if x in rs}
            q = list(dd)
            walls = s.walls
            while q:
                nq = []
                for x in q:
                    nd = dd[x] + 1
                    for e, y in ADJ[x]:
                        if not (walls >> e) & 1 and y not in dd and (y not in occ or own.get(y) == pl):
                            dd[y] = nd
                            nq.append(y)
                q = nq
            dist[pl] = dd
        for x in r:
            ds = [(dist[pl].get(x, 99), pl) for pl in pls]
            best = min(d for d, _ in ds)
            if best == 99:
                continue
            win = [pl for d, pl in ds if d == best]
            for pl in win:
                f[pl]["vor"] += 1 / len(win)
    for pl, ps in enumerate(s.pieces):
        for x in ps:
            shut = 4 - sum(1 for e, y in ADJ[x] if not (s.walls >> e) & 1 and y not in occ)
            f[pl]["trap3"] += shut >= 3
            f[pl]["trap2"] += shut == 2
    if W_EVAL.get("mob"):
        for pl in range(s.players):
            t = s.copy()
            t.turn = pl
            f[pl]["mob"] = len(moves(t)) / 50
    f[s.turn]["tomove"] = 1.0
    return f


def territory(s: State) -> list[float]:
    return [x["vor"] for x in features(s)]


def value(s: State, me: int) -> float:
    if over(s):
        sc = score(s)
        mine, best = sc[me], max(sc[p] for p in range(s.players) if p != me)
        return 1000 * (mine[0] - best[0]) + (mine[1] - best[1]) + (0.5 if mine > best else -0.5)
    f = features(s)
    v = [sum(W_EVAL[k] * x[k] for k in FEATS) for x in f]
    # 동점 규칙(가장 넓은 구역) — 확정 칸이 같아지는 끝판에서 갈린다(11-25 byeok 23:23 패: 넓은 구역 8 대 12).
    # 확정된 가장 넓은 구역을 작게 더해 같은 영역이면 한 덩어리로 모으는 쪽을 고르게 한다.
    own = owners(s)
    best = [0] * s.players
    for r in regions(s):
        pls = {own[x] for x in r if x in own}
        if len(pls) == 1:
            pl = next(iter(pls))
            best[pl] = max(best[pl], len(r))
    v = [v[p] + 0.05 * best[p] for p in range(s.players)]
    return v[me] - max(v[p] for p in range(s.players) if p != me)


# ── 탐색: 내 차례는 최대, 남 차례는 최소(편집증 최소최대) + 알파베타 + 빔 + 반복 심화 ──
class Timeout(Exception):
    pass


def search(s: State, me: int, budget: float = 5.0, beam: int = 14, verbose: bool = False) -> Move | None:
    ms = moves(s)
    if not ms:
        return None
    deadline = time.time() + budget

    def ordered(st: State, ms_: list, maximize: bool, width: int):
        scored = []
        for m in ms_:
            c = apply(st, m)
            scored.append((value(c, me), m, c))
        scored.sort(key=lambda x: x[0], reverse=maximize)
        return scored[:width]

    def ab(st: State, depth: int, alpha: float, beta: float) -> float:
        if time.time() > deadline:
            raise Timeout
        if depth == 0 or over(st):
            return value(st, me)
        ms_ = moves(st)
        if not ms_:
            return ab(apply(st, None), depth - 1, alpha, beta)
        maxi = st.turn == me
        best = -1e9 if maxi else 1e9
        for _, _m, c in ordered(st, ms_, maxi, beam):
            v = ab(c, depth - 1, alpha, beta)
            if maxi:
                best, alpha = max(best, v), max(alpha, v)
            else:
                best, beta = min(best, v), min(beta, v)
            if alpha >= beta:
                break
        return best

    root = ordered(s, ms, True, max(beam * 2, 24))
    bk = sys.modules.get("book")                    # 수별 승률 책(book.use_book() 으로 켠다) — 많이 둬 본 수는 그 승률을 더한다
    if bk is not None and bk._BOOK is not None:
        root = sorted(((v + bk.bonus(s, m), m, c) for v, m, c in root), key=lambda x: -x[0])
    best_m, best_v = root[0][1], root[0][0]
    if root[0][0] >= 1000:                          # 이번 수로 이기며 끝남
        return best_m
    depth = 2
    while depth <= 8:
        try:
            cur_m, cur_v, alpha = None, -1e9, -1e9
            for _, m, c in root:
                v = ab(c, depth - 1, alpha, 1e9)
                if v > cur_v:
                    cur_m, cur_v = m, v
                alpha = max(alpha, v)
            best_m, best_v = cur_m, cur_v
            if verbose:
                print(f"  깊이 {depth}: {fmt(s, best_m)} 평가 {best_v:+.1f}")
            if abs(best_v) >= 900:
                break
            depth += 1
        except Timeout:
            break
    return best_m


def place_ai(s: State, me: int) -> int:
    occ = s.occ()
    best, best_v = None, -1e9
    for c in range(CELLS):
        if c in occ:
            continue
        t = place(s, c)
        v = value(t, me)
        bk = sys.modules.get("book")
        if bk is not None and bk._BOOK is not None:
            v += bk.bonus(s, c)
        if t.to_place and t.to_place[0] != me:      # 바로 다음에 남이 놓는 자리까지 본다
            occ2 = t.occ()
            v = min(value(place(t, c2), me) for c2 in range(CELLS) if c2 not in occ2)
        if v > best_v:
            best, best_v = c, v
    return best


def greedy(s: State, me: int) -> Move | None:
    ms = moves(s)
    return max(ms, key=lambda m: value(apply(s, m), me)) if ms else None


# ── 표시·입력 ──
def fmt(s: State, m: Move | None) -> str:
    if m is None:
        return "넘김"
    k, dest, d, br = m
    return f"{name(s.pieces[s.turn][k])}→{name(dest)} {d}" + (" (벽 부수기)" if br is not None else "")


MARK = "●○◆"


def show(s: State) -> None:
    own = owners(s)
    print("     A   B   C   D   E   F   G")
    print("   +" + "---+" * N)
    for r in range(N - 1, -1, -1):
        row = f" {r + 1} |"
        for c in range(N):
            i = r * N + c
            row += f" {MARK[own[i]] if i in own else '.'} " + ("|" if not s.open_(i, "R") else " ")
        print(row)
        line = "   +"
        for c in range(N):
            i = r * N + c
            line += ("---" if not s.open_(i, "D") else "   ") + "+"
        print(line)
    sc = score(s)
    print("   " + "  ".join(f"P{p + 1}{MARK[p]} 확정 {sc[p][0]}칸·어림 {territory(s)[p]:.1f}"
                         + (f"·부수기 {s.breaks[p]}" if s.players > 2 else "") for p in range(s.players)))


def read_move(s: State, text: str) -> Move | None:
    parts = text.replace("→", " ").split()
    want_break = text.strip().endswith("!")
    a, b, d = parse_cell(parts[0]), parse_cell(parts[1]), parts[2].rstrip("!").upper()
    k = s.pieces[s.turn].index(a)
    cands = [m for m in moves(s) if m[0] == k and m[1] == b and m[2] == d and (m[3] is not None) == want_break]
    if not cands:
        raise ValueError("규칙에 맞지 않는 수")
    return cands[0]


def run(players: int, humans: set[int], budget: float, advise: bool = False) -> None:
    s = new_game(players)
    while s.to_place:
        who = s.to_place[0]
        show(s)
        if who in humans:
            while True:
                t = input(f"P{who + 1}{MARK[who]} 배치(예 D4, hint): ").strip()
                if t == "quit":
                    return
                if t == "hint":
                    print("  추천:", name(place_ai(s, who)))
                    continue
                try:
                    c = parse_cell(t)
                    assert c not in s.occ()
                    break
                except Exception:
                    print("  빈 칸을 A1~G7 로")
        else:
            c = place_ai(s, who)
            print(f"AI P{who + 1} 배치 {name(c)}")
        s = place(s, c)
    while not over(s):
        show(s)
        who = s.turn
        if not moves(s):
            print(f"P{who + 1} 움직일 말 없음 — 넘김")
            s = apply(s, None)
            continue
        if who in humans:
            while True:
                t = input(f"P{who + 1}{MARK[who]} 수(예 F2 D2 L, hint): ").strip()
                if t == "quit":
                    return
                if t == "hint":
                    print("  추천:", fmt(s, search(s, who, budget, verbose=True)))
                    continue
                try:
                    m = read_move(s, t)
                    break
                except Exception as e:
                    print("  ", e)
        else:
            m = search(s, who, budget)
            print(f"AI P{who + 1}: {fmt(s, m)}")
        s = apply(s, m)
    show(s)
    sc = score(s)
    win = max(range(players), key=lambda p: sc[p])
    print(f"끝 — 점수 {sc}, 승자 P{win + 1}{MARK[win]}")


def play_out(players: int, agents: list, rng: random.Random) -> list[tuple[int, int]]:
    s = new_game(players)
    while s.to_place:
        who = s.to_place[0]
        occ = s.occ()
        c = place_ai(s, who) if agents[who] == "ai" else rng.choice([x for x in range(CELLS) if x not in occ])
        s = place(s, c)
    for _ in range(400):
        if over(s):
            break
        a = agents[s.turn]
        m = search(s, s.turn, 1.0) if a == "ai" else greedy(s, s.turn) if a == "greedy" else (rng.choice(moves(s)) if moves(s) else None)
        s = apply(s, m)
    return score(s)


def bench(games: int, seed: int) -> None:
    rng = random.Random(seed)
    wins = 0
    for g in range(games):
        ai = g % 2
        agents = ["greedy", "greedy"]
        agents[ai] = "ai"
        sc = play_out(2, agents, rng)
        won = sc[ai] > sc[1 - ai]
        wins += won
        print(f"{g + 1:2d}판 AI={'선' if ai == 0 else '후'} 점수 AI {sc[ai]} vs 탐욕 {sc[1 - ai]} {'승' if won else '패'}")
    print(f"AI {wins}/{games} 승")


def selfcheck() -> None:
    """규칙 시험 — 깨면 assert 가 잡는다."""
    s = new_game(2)
    s.to_place = []
    s.pieces = [[parse_cell("A1")], [parse_cell("G7")]]
    ms = moves(s)
    assert any(m[1] == parse_cell("A1") for m in ms), "되돌아오기(제자리) 가능"
    assert all(m[1] in {parse_cell(x) for x in ("A1", "A2", "A3", "B1", "C1", "B2")} for m in ms), "최대 2칸"
    assert not any(edge(m[1], m[2]) is None for m in ms), "가장자리엔 벽 없음"
    t = s.copy()
    t.walls |= 1 << edge(parse_cell("A1"), "R")
    assert not any(m[1] in (parse_cell("B1"), parse_cell("C1")) for m in moves(t) if m[3] is None), "벽 너머로 못 감"
    t.breaks = [1, 1]
    assert any(m[1] == parse_cell("B1") and m[3] is not None for m in moves(t)), "부수기로 넘어감"
    # 세로 벽 7개로 판을 둘로 가르면 끝, 점수 = 칸 수
    u = s.copy()
    for r in range(N):
        u.walls |= 1 << edge(r * N + 2, "R")
    assert over(u) and score(u) == [(21, 21), (28, 28)], score(u)
    v = new_game2()
    v.to_place = []
    v.pieces, v.kinds = [[parse_cell("D4")], [parse_cell("G7")]], [["s"], ["o"]]
    got = {m[1] for m in moves(v)}
    assert got == {parse_cell(x) for x in ("D5", "D6", "D3", "D2", "C4", "B4", "E4", "F4")}, "사각말 = 한 방향 1~2칸"
    v.kinds = [["o"], ["o"]]
    got = {m[1] for m in moves(v)}
    assert got == {parse_cell(x) for x in ("D5", "D3", "C4", "E4", "C5", "E5", "C3", "E3")}, "원형말 = 1칸 + 꺾어 1칸"
    print("규칙 시험 통과")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["play", "advise", "bench", "test"])
    ap.add_argument("--players", type=int, default=2, choices=[2, 3])
    ap.add_argument("--you", type=int, default=1)
    ap.add_argument("--time", type=float, default=5.0, help="AI 한 수 생각 시간(초)")
    ap.add_argument("--games", type=int, default=10)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--show-order", action="store_true", help="방송 규칙: 배치 뒤 선(P1)이 먼저 움직임(기본은 wallgo.app — 후가 먼저)")
    a = ap.parse_args()
    if a.show_order:
        FIRST_MOVER = 0
    if a.cmd == "test":
        selfcheck()
    elif a.cmd == "bench":
        bench(a.games, a.seed)
    elif a.cmd == "advise":
        run(a.players, set(range(a.players)), a.time, advise=True)
    else:
        run(a.players, {a.you - 1}, a.time)
