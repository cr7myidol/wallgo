#!/usr/bin/env python3
"""기보로 평가 가중치 맞추기 — 중간 국면의 특징 차(빨강 − 파랑)로 최종 승패(빨강 승?)를 맞히는 로지스틱 회귀.

    python3 learn.py            # records/*.json → weights.json(wallgo.py 가 읽는다), 검증 정확도 출력

끝까지 둔 판만 쓴다. 판 단위로 80/20 나눠 검증(같은 판의 국면이 양쪽에 섞이지 않게).
"""
from __future__ import annotations

import json
import math
import pathlib
import random

import records as R
import wallgo as W

W.W_EVAL = {**W.W_HAND, "mob": 1.0}          # 특징 뽑을 때 mob 도 계산하게


def dataset():
    games = []
    for f in sorted(R.DIR.glob("*.json")):
        rec = json.loads(f.read_text())
        s = W.new_game(2)
        states = []
        color = {"red": 0, "blue": 1}
        ok = True
        for log in rec["data"]["logs"]:
            t, d = log["actionType"], log.get("data") or {}
            if t == "place-piece":
                s = W.place(s, R.cell(d["x"], d["y"]))
            elif t == "place-wall":
                b = log["before"]
                src, dst, dr = R.cell(b["x"], b["y"]), R.cell(d["x"], d["y"]), R.DMAP[d["dir"]]
                if src not in s.pieces[s.turn]:
                    ok = False
                    break
                ms = [m for m in W.moves(s) if m[0] == s.pieces[s.turn].index(src) and m[1] == dst and m[2] == dr]
                if not ms:
                    ok = False
                    break
                s = W.apply(s, ms[0])
                states.append(s)
            elif t == "skip-turn":
                s = W.apply(s, None)
        if not ok or not W.over(s) or not states:
            continue
        sc = W.score(s)
        y = 1.0 if sc[0] > sc[1] else 0.0
        xs = []
        for st in states[:-1]:                      # 마지막(끝난) 국면은 정답이 보이니 뺀다
            f = W.features(st)
            xs.append([f[0][k] - f[1][k] for k in W.FEATS])
        games.append((xs, y))
    return games


def fit(X, Y, l2=1e-3, epochs=400, lr=0.1):
    n = len(X[0])
    mu = [sum(x[j] for x in X) / len(X) for j in range(n)]
    sd = [math.sqrt(sum((x[j] - mu[j]) ** 2 for x in X) / len(X)) or 1.0 for j in range(n)]
    Z = [[(x[j] - mu[j]) / sd[j] for j in range(n)] for x in X]
    w, b = [0.0] * n, 0.0
    for _ in range(epochs):
        gw, gb = [0.0] * n, 0.0
        for z, y in zip(Z, Y):
            p = 1 / (1 + math.exp(-max(-30, min(30, b + sum(wj * zj for wj, zj in zip(w, z))))))
            e = p - y
            gb += e
            for j in range(n):
                gw[j] += e * z[j]
        b -= lr * gb / len(Z)
        w = [wj - lr * (gj / len(Z) + l2 * wj) for wj, gj in zip(w, gw)]
    # 표준화를 풀어 원래 단위 가중치로(절편은 평가 차에 무의미 — 버림)
    return [w[j] / sd[j] for j in range(n)]


def acc(X, Y, w):
    return sum((sum(a * b for a, b in zip(w, x)) > 0) == (y > 0.5) for x, y in zip(X, Y)) / len(X)


def main():
    games = dataset()
    random.Random(7).shuffle(games)
    cut = int(len(games) * 0.8)
    tr = [(x, y) for xs, y in games[:cut] for x in xs]
    te = [(x, y) for xs, y in games[cut:] for x in xs]
    Xtr, Ytr = [x for x, _ in tr], [y for _, y in tr]
    Xte, Yte = [x for x, _ in te], [y for _, y in te]
    w = fit(Xtr, Ytr)
    hand = [W.W_HAND[k] for k in W.FEATS]
    print(f"판 {len(games)} (학습 {cut}·검증 {len(games) - cut}), 국면 학습 {len(tr)}·검증 {len(te)}")
    print("가중치:", {k: round(v, 3) for k, v in zip(W.FEATS, w)})
    print(f"검증 정확도 — 학습 가중치 {acc(Xte, Yte, w):.3f} · 손 가중치 {acc(Xte, Yte, hand):.3f}")
    scale = w[W.FEATS.index("vor")] or 1.0          # vor 1칸 = 1 이 되게(끝난 판 1000×칸 차와 단위를 맞춘다)
    out = {k: v / scale for k, v in zip(W.FEATS, w)}
    pathlib.Path(__file__).with_name("weights.json").write_text(json.dumps({"w": out, "games": len(games)}, ensure_ascii=False, indent=1))
    print("weights.json 저장:", {k: round(v, 3) for k, v in out.items()})


if __name__ == "__main__":
    main()
