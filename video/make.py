#!/usr/bin/env python3
"""make.py — 物理シミュレーション動画を作る

  python video/make.py list                       種類の一覧
  python video/make.py grow                       1 本作る（video/out/ に mp4 と投稿用テキスト）
  python video/make.py all --count 2              全種類を 2 本ずつ
  python video/make.py rings --seed 7 --preview   低画質・30fps で手早く確認

長さが決まっていない種類（脱出・バトルなど）は、先に物理だけを高速で回して
ちょうどよい長さ（種類ごとの目標秒数）になる乱数シードを探してから書き出します。
"""

import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import engine          # noqa: E402
import registry        # noqa: E402
import variants        # noqa: E402


def measure(spec, seed):
    v = engine.Video("", dry=True)
    meta = spec["run"](v, engine.Rng(seed)) or {}
    # 終わりを短くする型（engine.END_TRIM）は、短くする前の長さで合否を決める。
    # 短くしたせいで目標の長さから外れて、選ばれるシード（＝動画の中身）が変わらないようにするため
    d = v.finish() + v.cut
    # 型が「この回は見どころが足りない」と言ったら、長さが合っていても選ばない（registry.py の "accept"）
    if "accept" in spec and not spec["accept"](meta):
        return 0.0
    return d


def find_seed(spec, start_seed, tries=60, kind=None):
    """kind: 型の名前。型の入れ替えでほかの型の番にも出る型（variants.cycle_of の説明）は、渡すと、その回の組のまま探す。"""
    lo, hi = spec["length"]
    best = None
    for i in range(tries):
        seed = start_seed + i
        # 回ごとに形や条件が変わる型は、探している途中で別の回の組に変わらないようにする（variants.py）
        if spec.get("variants") and variants.cycle_of(seed, kind) != variants.cycle_of(start_seed, kind):
            continue
        d = measure(spec, seed)
        if lo <= d <= hi:
            return seed, d
        miss = min(abs(d - lo), abs(d - hi))
        if best is None or miss < best[2]:
            best = (seed, d, miss)
    return best[0], best[1]


def make_one(name, seed, out_dir, preview=False):
    spec = registry.SIMS[name]
    t0 = time.time()
    seed, expect = find_seed(spec, seed, kind=name) if spec.get("search", True) else (seed, None)
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"{name}_{seed}")
    v = engine.Video(base + ".mp4", fps=30 if preview else 60, preview=preview)
    meta = spec["run"](v, engine.Rng(seed)) or {}
    duration = v.finish()
    with open(base + ".txt", "w", encoding="utf-8") as f:
        f.write(registry.post_text(name, meta, duration, seed))
    info = registry.post_meta(name, meta, seed)
    info.update({"seed": seed, "duration": round(duration, 1), "result": meta.get("result", "")})
    with open(base + ".json", "w", encoding="utf-8") as f:      # 自動投稿用
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(f"{name}: seed={seed} {duration:.1f}s -> {base}.mp4 ({time.time() - t0:.0f}s) {meta.get('result', '')}",
          flush=True)
    if not preview:
        self_check(base + ".mp4")
    return base + ".mp4"


def make_checked(name, seed, out_dir, retries=2):
    """自動投稿用。書き出したあと「厳しいほうの関門」（tools/review.py の gate(strict=True)）に通し、
    当たったら次のシードで作り直す（retries 回まで）。

    厳しいほうの関門に当たるのは、出だしで長く何も起きない・途中で長く音がない・動きが長く止まる、など
    「見れば誰でもおかしいと分かる」動画。作り直した回は、同じ型・同じ周の別の動き（形や色の組は同じ。variants.py）になる。
    どのシードでも当たるときは、壊れてはいない最初の 1 本を選ぶ（出来の理由だけで、その回の投稿を落とさない）。
    壊れていない物が 1 本もなければ None（その回は投稿しない。失敗の通知が届く）。

    試しの書き出しは out_dir の下の _try1, _try2 … に作り、選んだ 1 本だけを out_dir へ移す
    （あとの手順は out_dir の直下の mp4 を上げるので、選ばなかった物を残さない）。"""
    import shutil
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
    import review
    tried = []                                      # (書き出した動画, 壊れているか)
    chosen = None
    for k in range(retries + 1):
        path = make_one(name, seed, os.path.join(out_dir, f"_try{k + 1}"))
        problems = review.gate(path, strict=True)
        if not problems:
            print(f"  関門: OK（{os.path.basename(path)}）", flush=True)
            chosen = path
            break
        broken = bool(review.gate(path))
        tried.append((path, broken))
        print(f"  関門: 当たった（{os.path.basename(path)}）: " + " / ".join(problems), flush=True)
        if k < retries:
            used = int(os.path.splitext(path)[0].rsplit("_", 1)[1])     # 長さの合うシードを探した型は、指定より先を使っている
            seed = used + 1
            print(f"  シード {seed} で作り直す（{k + 2} 回目）", flush=True)
    if chosen is None:
        ok = [p for p, broken in tried if not broken]
        if ok:
            chosen = ok[0]
            print(f"  どのシードでも関門に当たった。壊れてはいないので、最初の 1 本を使う（{os.path.basename(chosen)}）", flush=True)
        else:
            print("  どのシードでも壊れた動画になった。この回は投稿しない", flush=True)
    final = None
    if chosen is not None:
        base = os.path.splitext(chosen)[0]
        for ext in (".mp4", ".txt", ".json"):
            if os.path.exists(base + ext):
                shutil.move(base + ext, os.path.join(out_dir, os.path.basename(base) + ext))
        final = os.path.join(out_dir, os.path.basename(chosen))
    for k in range(retries + 1):
        shutil.rmtree(os.path.join(out_dir, f"_try{k + 1}"), ignore_errors=True)
    return final


def self_check(path):
    """本番の書き出しのあと、機械で点検して注意点を出す（tools/review.py と同じ基準）。
    出すだけで、止めはしない。点検そのものが失敗しても、書き出しは成功のまま。"""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
        import review
        warn = review.review(path)["warn"]
        print("  点検: " + ("注意なし" if not warn else " / ".join(warn)), flush=True)
    except Exception as e:                          # 点検は補助。ここで投稿を止めない
        print(f"  点検は実行できなかった: {e!r}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("type", help="種類名 / all / list")
    ap.add_argument("--seed", type=int, default=None, help="乱数シード（省略時は時刻から決める）")
    ap.add_argument("--count", type=int, default=1, help="種類ごとの本数")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--preview", action="store_true", help="540x960・30fps で手早く書き出す")
    ap.add_argument("--checked", action="store_true",
                    help="自動投稿用: 投稿前の関門に通らなければ、次のシードで作り直す（2 回まで）。だめなら失敗で終わる")
    args = ap.parse_args()

    if args.type == "list":
        for name, spec in registry.SIMS.items():
            print(f"{name:10} {spec['ja']}")
        return 0
    # all には 3D の型（Blender が必要で 1 本に 1 時間以上かかる）を含めない。作るときは名前で指定する
    names = ([n for n, s in registry.SIMS.items() if not s.get("heavy")] if args.type == "all"
             else [n.strip() for n in args.type.split(",")])
    for n in names:
        if n not in registry.SIMS:
            print(f"unknown type: {n}  (python video/make.py list)")
            return 2
    seed = args.seed if args.seed is not None else int(time.time()) % 1_000_000
    failed = 0
    for name in names:
        for i in range(args.count):
            # 3D の型は 1 本に 1〜3 時間かかるので、作り直しはしない（今までどおり 1 回だけ書き出す）
            if args.checked and not args.preview and not registry.SIMS[name].get("heavy"):
                failed += make_checked(name, seed + i * 1000, args.out) is None
            else:
                make_one(name, seed + i * 1000, args.out, args.preview)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
