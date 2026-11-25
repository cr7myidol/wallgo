"""두 평가 가중치를 같은 생각 시간으로 맞붙인다(자리 바꿔 가며). python3 duel.py --games 10 --time 1"""
import argparse, json, pathlib, random
import wallgo as W

ap = argparse.ArgumentParser(); ap.add_argument("--games", type=int, default=10); ap.add_argument("--time", type=float, default=1.0)
a = ap.parse_args()
LEARN = json.loads(pathlib.Path(__file__).with_name("weights.json").read_text())["w"]
evals = {"학습": LEARN, "손": W.W_HAND}
win = {"학습": 0, "손": 0}
rng = random.Random(3)
for g in range(a.games):
    side = ["학습", "손"] if g % 2 == 0 else ["손", "학습"]
    s = W.new_game(2)
    # 배치는 둘 다 같은 규칙(무작위 섞기로 판마다 다르게) — 평가 차이는 이동 단계에서 본다
    while s.to_place:
        occ = s.occ(); s = W.place(s, rng.choice([c for c in range(W.CELLS) if c not in occ]))
    for _ in range(300):
        if W.over(s): break
        W.W_EVAL = evals[side[s.turn]]
        s = W.apply(s, W.search(s, s.turn, a.time))
    sc = W.score(s); w = side[0] if sc[0] > sc[1] else side[1]
    win[w] += 1
    print(f"{g+1}판 빨강={side[0]} 파랑={side[1]} 점수 {sc[0][0]}:{sc[1][0]} → {w}", flush=True)
print(win)
