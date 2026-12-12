#!/usr/bin/env python3
"""gear_still.py — 歯車の型（gear・gear2）で、端の玉が止まったままになっていないかを測る

  python video/tools/gear_still.py            全部の形（gear 3 つ・gear2 3 つ）× シード 3・5。数分かかる

円が割れる 4 秒前・2 秒前・0.5 秒前について、端（中心から 330 より外）の玉のうち、1 秒で 15 も動かなかった玉の割合と、
1 秒の動きのまん中の値を出す。割合が 1 割を超えたら、目で見ても「止まっている」と分かる
（2026-12-12 の指摘「最後の方の玉が、端によって動いていないのが気になる」。直す前は 43%、直したあとは 0%。QUALITY.md の決まり 18）。
形を足したり、アームの大きさ・速さを変えたりしたら回す。動画の絵（画素）を比べるやり方は、差が出なかったので使わない。"""
import math
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
def one(job):
    name, i, seed = job
    import engine, sims_pack
    shape = dict((sims_pack.GEAR_SHAPES if name == "gear" else sims_pack.GEAR2_SHAPES)[i])
    v = engine.Video("", dry=True); rec = []
    m = sims_pack.run_gear(v, engine.Rng(seed), by_squeezes=True, look=sims_pack.SQUEEZE_LOOKS[0], rec=rec, **shape)
    secs = round(v.finish(), 1); fps = v.fps
    live = [f for f in rec if f["done"] is None]
    out = []
    for back in (4.0, 2.0, 0.5):
        i1 = len(live) - 1 - int(back * fps); i0 = i1 - fps
        p0, p1 = live[i0]["p"], live[i1]["p"]
        n = len(p0); still = outer = 0; mv = []
        for (x0, y0, _), (x1, y1, _) in zip(p0, p1[:n]):
            if math.hypot(x0, y0) > 330:
                outer += 1; d = math.hypot(x1 - x0, y1 - y0); mv.append(d); still += d < 15
        out.append((n, f"{round(100 * still / max(1, outer))}%", round(sorted(mv)[len(mv) // 2]) if mv else None))
    return name, i, seed, secs, m["result"], out
if __name__ == "__main__":
    jobs = [(n, i, s) for n in ("gear2", "gear") for i in range(3) for s in (3, 5)]
    with mp.Pool(3) as pool:
        for r in pool.imap(one, jobs, chunksize=1):
            print(r[0], "形", r[1], "seed", r[2], "|", r[3], "s |", r[4], "| (個数, 端で止まっている割合, 1 秒の動きの中央値) 4・2・0.5 秒前:", r[5], flush=True)
