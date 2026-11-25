#!/usr/bin/env python3
"""wallgo.app 기보 받기·재생 — 엔진 규칙이 실제 판과 맞는지 본다.

    python3 records.py fetch --date 2026-11-24 --n 200     # records/<uuid>.json 으로 저장(이미 있으면 건너뜀)
    python3 records.py check                               # 저장된 기보를 엔진으로 재생: 모든 수가 합법인지, 끝 점수가 같은지

기보 형식(SvelteKit __data.json, devalue 평탄화): logs[] = {actionType: place-piece|place-wall|skip-turn, data, before}
  좌표 x(0=A)·y(0=맨 위, 7행), 벽 dir 0=상 1=하 2=좌 3=우, 시작 말 빨강 (1,1)(5,5) 파랑 (5,1)(1,5), 빨강 선.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
import urllib.request

import wallgo as W

DIR = pathlib.Path(__file__).with_name("records")
UA = {"User-Agent": "Mozilla/5.0"}
DMAP = {0: "U", 1: "D", 2: "L", 3: "R"}


def get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return json.loads(r.read())


def unflatten(data: list, i: int):
    if i < 0:
        return None
    v = data[i]
    if isinstance(v, dict):
        return {k: unflatten(data, j) for k, j in v.items()}
    if isinstance(v, list):
        return [unflatten(data, j) for j in v]
    return v


def fetch(date: str, n: int) -> None:
    DIR.mkdir(exist_ok=True)
    got, page = 0, 1
    while got < n:
        lst = get(f"https://wallgo.app/record?date={date}&page={page}&partial=true")["records"]
        if not lst:
            break
        for r in lst:
            if got >= n:
                break
            f = DIR / f"{r['uuid']}.json"
            if not f.exists():
                node = get(f"https://wallgo.app/record/{r['uuid']}/__data.json")["nodes"][1]["data"]
                f.write_text(json.dumps(unflatten(node, 0)["record"], ensure_ascii=False))
                time.sleep(0.3)                                    # 남의 서버 — 천천히
            got += 1
        page += 1
    print(f"{got}개 (저장 {len(list(DIR.glob('*.json')))})")


def cell(x: int, y: int) -> int:
    return (W.N - 1 - y) * W.N + x


def replay(rec: dict):
    """(마지막 상태, 오류 문구 또는 None). 오류 = 엔진이 그 수를 합법으로 안 봄."""
    s = W.new_game(2)
    color = {"red": 0, "blue": 1}
    for k, log in enumerate(rec["data"]["logs"]):
        t, d = log["actionType"], log.get("data") or {}
        if t == "place-piece":
            if not s.to_place:
                return s, f"{k}: 배치 단계가 아닌데 place-piece"
            if s.to_place[0] != color[d["color"]]:
                return s, f"{k}: 배치 순서 다름"
            s = W.place(s, cell(d["x"], d["y"]))
        elif t == "place-wall":
            b = log.get("before") or {}
            if color[d["color"]] != s.turn:
                return s, f"{k}: 차례 다름(엔진 P{s.turn + 1})"
            src, dst, dr = cell(b["x"], b["y"]), cell(d["x"], d["y"]), DMAP[d["dir"]]
            if src not in s.pieces[s.turn]:
                return s, f"{k}: 출발 칸 {W.name(src)} 에 내 말 없음"
            ki = s.pieces[s.turn].index(src)
            ms = [m for m in W.moves(s) if m[0] == ki and m[1] == dst and m[2] == dr]
            if not ms:
                return s, f"{k}: 엔진이 불법으로 봄 {W.name(src)}→{W.name(dst)} {dr}"
            s = W.apply(s, ms[0])
        elif t == "skip-turn":
            if W.moves(s):
                return s, f"{k}: 움직일 수 있는데 넘김"
            s = W.apply(s, None)
    return s, None


def check() -> None:
    ok = bad = unfinished = 0
    for f in sorted(DIR.glob("*.json")):
        rec = json.loads(f.read_text())
        s, err = replay(rec)
        if err:
            bad += 1
            print(f.stem[:8], err)
            continue
        if not W.over(s):
            unfinished += 1                                         # 기권·시간 끝 등
            continue
        sc = W.score(s)
        if (sc[0][0], sc[1][0]) != (rec["redScore"], rec["blueScore"]):
            bad += 1
            print(f.stem[:8], f"점수 다름 엔진 {sc[0][0]}:{sc[1][0]} 기록 {rec['redScore']}:{rec['blueScore']}")
            continue
        ok += 1
    print(f"끝까지 일치 {ok} · 어긋남 {bad} · 안 끝난 판(기권 등) {unfinished}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "check"])
    ap.add_argument("--date", default=time.strftime("%Y-%m-%d"))
    ap.add_argument("--n", type=int, default=100)
    a = ap.parse_args()
    fetch(a.date, a.n) if a.cmd == "fetch" else check()
