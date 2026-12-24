#!/usr/bin/env python3
"""test_slots.py — 投稿の枠の決まり（朝・昼・夜）を確かめる

  python video/tools/test_slots.py

昼の枠（next_post.py の NOON_*）を足したときに作った。確かめること:
  ・朝と夜（本線）の型とシードは、昼の枠があってもなくても同じ
  ・昼の枠は、始まる日から 1 日 1 回、朝と夜のあいだに入る。型は、本線で出る日から離れている
  ・「いま出す物」（due）: 朝・昼・夜の呼び出し、遅れて届いた予備、朝の呼び出しが失敗した日
日付を決め打ちで入れるので、いつ動かしても同じ結果になる。型の名前には頼らない（順番を直しても通る）。
"""

import json
import os
import sys
import tempfile
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import next_post as np_      # noqa: E402
import variants              # noqa: E402

JST = np_.JST
D = date(2030, 3, 10)        # 試しに使う日（昼の枠がある日として扱う）


def at(day, h, m):
    return datetime(day.year, day.month, day.day, h, m, tzinfo=JST)


def main_seed(day, idx):
    return int(day.strftime("%Y%m%d")) * 10 + idx


def post(when, seed):
    return {"posted_at": when.astimezone(np_.timezone.utc).isoformat(timespec="seconds"), "seed": seed, "type": "x"}


def check(name, got, want):
    if got != want:
        raise AssertionError(f"{name}: {got!r}（期待は {want!r}）")


def with_posts(posts, fn):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "posts.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(posts, f)
        old = np_.POSTS
        np_.POSTS = path
        try:
            return fn()
        finally:
            np_.POSTS = old


def test_main_unchanged():
    """本線の並びは、昼の枠があってもなくても同じ。"""
    now = at(D - timedelta(days=3), 8, 0)
    np_.NOON_START, np_.NOON_END = D, None
    mixed = np_.upcoming_slots(90, now)
    np_.NOON_START = None
    plain = np_.upcoming_slots(60, now)
    check("昼の枠がないときは本線だけ", [s for s in plain if s[3] == np_.NOON], [])
    check("本線の並び", [s for s in mixed if s[3] != np_.NOON][:60], plain)
    # 本線の 1 本ずつも、今までの式（年月日 × 10 + 枠）のまま
    for name, seed, day, idx in plain:
        check("本線のシード", seed, main_seed(day, idx))
        check("本線の型", (name, seed), np_.rotation_pick(day, idx))
    np_.NOON_START = D


def test_noon_placement():
    """昼は、始まる日から 1 日 1 回。朝のあと・夜の前。シードは 10 桁。"""
    np_.NOON_START, np_.NOON_END = D, None
    slots = np_.upcoming_slots(40, at(D - timedelta(days=2), 8, 0))
    order = [(day, idx) for _n, _s, day, idx in slots]
    check("始まる前の日", [i for d, i in order if d < D], [1, 0, 1])
    for k in range(5):
        day = D + timedelta(days=k)
        check(f"{day} の並び", [i for d, i in order if d == day], [0, np_.NOON, 1])
    for name, seed, day, idx in slots:
        if idx == np_.NOON:
            check("昼のシード", seed, np_.NOON_SEED + int(day.strftime("%Y%m%d")) * 10)
            check("昼のシードの見分け", (np_.is_noon_seed(seed), np_.slot_name(seed)), (True, "昼"))
            check("昼の時刻", np_.slot_time(seed), at(day, *np_.NOON_TIME))
            check("昼の周（次のシードで作り直した回）", variants.cycle_of(seed + 7), variants.cycle_of(seed))
        else:
            check("本線のシードの見分け", (np_.is_noon_seed(seed), np_.slot_name(seed)), (False, "朝夜"[idx]))
            check("本線の時刻", np_.slot_time(seed), at(day, *np_.POST_TIMES[idx]))
    # いまの時刻ごとの「次の枠」
    check("朝 8 時の次", np_.upcoming_slots(1, at(D, 8, 0))[0][2:], (D, np_.NOON))
    check("昼 12:30 の次", np_.upcoming_slots(1, at(D, 12, 30))[0][2:], (D, 1))
    check("前の晩 23:30 の次", [s[2:] for s in np_.upcoming_slots(3, at(D - timedelta(days=1), 23, 30))],
          [(D, 0), (D, np_.NOON), (D, 1)])
    # やめる日を入れたら、その日から昼がない
    np_.NOON_END = D + timedelta(days=2)
    order = [(day, idx) for _n, _s, day, idx in np_.upcoming_slots(12, at(D, 6, 0))]
    check("やめる日のあと", [i for d, i in order if d >= np_.NOON_END and i == np_.NOON], [])
    check("やめる日より前", [i for d, i in order if d == D + timedelta(days=1)], [0, np_.NOON, 1])
    np_.NOON_END = None


def test_noon_far_from_main():
    """昼に出る型は、本線ではその日の前後 3 日に出ない（順番が 16 個以上あるとき）。"""
    np_.NOON_START, np_.NOON_END = D, None
    if len(np_.ROTATION) < 16:
        return
    for k in range(3 * len(np_.ROTATION)):
        day = D + timedelta(days=k)
        kind, _seed = np_.noon_pick(day)
        near = {np_.rotation_pick(day + timedelta(days=j), idx)[0] for j in range(-3, 4) for idx in (0, 1)}
        if kind in near:
            raise AssertionError(f"{day} の昼の型 {kind} が、本線の前後 3 日にある")
    # 昼にも、全部の型が回ってくる
    # （型の入れ替え next_post.SWAPS があるときは、入れ替えたあとの名前で数える）
    last = D + timedelta(days=4 * len(np_.ROTATION))
    seen = {np_.swapped(np_.noon_pick(D + timedelta(days=k))[0], last) for k in range(4 * len(np_.ROTATION))}
    check("昼に回ってくる型", sorted(seen), sorted({np_.swapped(k, last) for k in np_.ROTATION}))


def test_swap():
    """型の入れ替え（SWAPS）: 決めた日からだけ、古い型の番に新しい型が出る。ほかの回・シード・日は 1 つも変わらない。"""
    np_.NOON_START, np_.NOON_END = D, None
    saved = np_.SWAPS
    start = D + timedelta(days=9)
    now = at(D - timedelta(days=3), 8, 0)
    try:
        np_.SWAPS = []
        plain = np_.upcoming_slots(8 * len(np_.ROTATION), now)
        old = plain[5][0]
        np_.SWAPS = [(old, "NEW", start)]
        mixed = np_.upcoming_slots(8 * len(np_.ROTATION), now)
    finally:
        np_.SWAPS = saved
    check("枠の数", len(mixed), len(plain))
    hit = {"before": 0, "after": 0}
    for (n0, s0, d0, i0), (n1, s1, d1, i1) in zip(plain, mixed):
        check("シード・日・枠は変わらない", (s1, d1, i1), (s0, d0, i0))
        if n0 == old and d0 >= start:
            check(f"{d0} は新しい型", n1, "NEW")
            hit["after"] += 1
        else:
            check(f"{d0} は元のまま", n1, n0)
            hit["before"] += n0 == old
    if not hit["before"] or not hit["after"]:
        raise AssertionError(f"入れ替えの前後の回が試せていない: {hit}")
    # いまの決まり: 12/28 朝は walls（4 色。合格ずみ）のまま。次の番（1/13 朝）から walls2
    for old_, new_, start_ in np_.SWAPS:
        if (old_, new_) == ("walls", "walls2"):
            d28, d13 = np_.date(2026, 12, 28), np_.date(2027, 1, 13)
            check("12/28 朝", np_.rotation_pick(d28, 0), ("walls", 202612280))
            check("1/13 朝", np_.rotation_pick(d13, 0), ("walls2", 202701130))
        if (old_, new_) == ("bomb", "gear"):
            # いまの決まり: 12/21 朝は bomb のまま（もう出た回）。12/29 昼と 1/6 朝から gear。gear の自分の番（1/2 夜）はそのまま
            check("12/21 朝", np_.rotation_pick(np_.date(2026, 12, 21), 0), ("bomb", 202612210))
            check("12/29 昼", np_.noon_pick(np_.date(2026, 12, 29)), ("gear", 1202612290))
            check("1/2 夜", np_.rotation_pick(np_.date(2027, 1, 2), 1), ("gear", 202701021))
            check("1/6 朝", np_.rotation_pick(np_.date(2027, 1, 6), 0), ("gear", 202701060))
            check("1/6 朝は入れ替えで入った枠", np_.swapped_in("gear", np_.date(2027, 1, 6)), 0)
            check("1/2 夜は自分の番", np_.swapped_in("gear", np_.date(2027, 1, 2)), None)
            check("ほかの型には効かない", np_.swapped_in("cam", np_.date(2027, 1, 6)), None)
            check("入れ替えで入っただけの型には効かない", np_.swapped_in("walls2", np_.date(2027, 1, 13)), None)
            # 型の名前を渡さなければ、周の番号は今までどおり（ほかの型の組は変わらない）
            check("1/6 朝の周（名前なし）", variants.cycle_of(202701060), variants.cycle_of(202701021))
            check("1/6 夜の cam の周", variants.cycle_of(202701061, "cam"), variants.cycle_of(202701061))


def test_variants_differ():
    """同じ型の続けて出る 2 本（朝・昼・夜を通して）は、見た目と条件の組の番号が違う（組が 3〜5 個の型で別の組になる）。"""
    np_.NOON_START, np_.NOON_END = D, None
    if len(set(np_.ROTATION)) != len(np_.ROTATION) or len(np_.ROTATION) < 16:
        return                                   # 同じ型が順番に 2 回入っているときは、この決まりでは守れない
    # 入れ替え（SWAPS）で同じ型が 2 つの番に出るとき（bomb → gear）も、続けて出る 2 本は別の組になる
    # （型の名前を渡して数える。variants.swapped_cycle）。昼の枠がない間・始まる日の前後・ある間・やめたあとを通して見る
    for end in (None, D + timedelta(days=75)):
        np_.NOON_END = end
        last, swapped_in = {}, 0
        # 昼の枠が始まる 40 日前から
        for name, seed, day, idx in np_.upcoming_slots(3 * 8 * len(np_.ROTATION), at(D - timedelta(days=40), 8, 0)):
            cyc = variants.cycle_of(seed, name)
            if name in last:
                was, when = last[name]
                for count in (3, 4, 5):
                    if (cyc - was) % count == 0:
                        raise AssertionError(f"{name}: {when} と {day} が同じ組になる（組が {count} 個のとき）")
            last[name] = (cyc, day)
            if idx != np_.NOON and np_.swapped_in(name, day) == idx:
                swapped_in += 1
                # 長さの合うシードを探して先へ進んでも（同じ日のうちは）、同じ組のまま
                check(f"{day} {name}: 先のシードの周", variants.cycle_of(seed + 7, name), cyc)
                # 前後 2 回ずつの同じ型の回（自分の番・昼の枠）と、5 個の一覧で別の組になる
                here = (day, np_.slot_minutes(idx))
                own = [(d, np_.slot_minutes(i), variants.cycle_of(s)) for d, i, s, sw in np_.appearances(name, day) if not sw]
                near = [c for d, m, c in own if (d, m) < here][-2:] + [c for d, m, c in own if (d, m) > here][:2]
                if any((cyc - c) % 5 == 0 for c in near):
                    raise AssertionError(f"{name}: {day} が、前後 2 回のどれかと同じ組になる（組が 5 個のとき）")
        if any(new in np_.ROTATION for _old, new, _start in np_.SWAPS) and not swapped_in:
            raise AssertionError("入れ替えで本線に入った回が、試せていない")
    np_.NOON_END = None


def test_titles_differ():
    """題名を回の番号で選ぶ型（registry.COPY の "title_by": "cycle"。いまは gear）は、続けて出る 2 本が同じ題名にならない。"""
    import registry
    np_.NOON_START = D
    kinds = {k for k, c in registry.COPY.items() if c.get("title_by") == "cycle"} & set(np_.ROTATION)
    for end in (None, D + timedelta(days=75)):       # 昼の枠がない間・ある間・やめたあとを通して見る
        np_.NOON_END = end
        last, seen = {}, 0
        for name, seed, day, idx in np_.upcoming_slots(3 * 8 * len(np_.ROTATION), at(D - timedelta(days=40), 8, 0)):
            if name not in kinds:
                continue
            seen += 1
            title = registry.post_meta(name, {}, seed)["title"]
            # 長さの合うシードを探して先へ進んでも（同じ日のうちは）、同じ題名のまま
            check(f"{day} {name}: 先のシードの題名", registry.post_meta(name, {}, seed + 3)["title"], title)
            if last.get(name, ("", None))[0] == title:
                raise AssertionError(f"{name}: {last[name][1]} と {day} が同じ題名になる（{title}）")
            last[name] = (title, day)
        if kinds and not seen:
            raise AssertionError("題名を回の番号で選ぶ型が、試せていない")
    np_.NOON_END = None
    # 題名をシードで選ぶ型は、今までどおり（シードを題名の数で割った余り）
    for name in ("towers2", "weapon"):
        if name in registry.COPY and registry.COPY[name].get("title_by") != "cycle":
            check(f"{name} の題名の番号", registry.title_index(name, 202701061), 202701061 % len(registry.COPY[name]["en"]))
    # 手で付けた小さいシードは、どちらの選び方でも同じ番号
    for name in kinds:
        check(f"{name} の題名の番号（小さいシード）", registry.title_index(name, 2), 2 % len(registry.COPY[name]["en"]))


def test_due():
    """いま出す物。"""
    np_.NOON_START, np_.NOON_END = D, None
    prev = D - timedelta(days=1)
    night_prev = post(at(prev, 23, 10), main_seed(prev, 1))
    morning = post(at(D, 7, 11), main_seed(D, 0))
    noon = post(at(D, 12, 11), np_.NOON_SEED + main_seed(D, 0) + 3)      # 次のシードで作り直した回でも昼と数える
    night = post(at(D, 23, 11), main_seed(D, 1))
    T = [
        ("投稿の記録がない", [], at(D, 7, 10), "main"),
        ("朝の呼び出し", [night_prev], at(D, 7, 10), "main"),
        ("朝の時刻の 3 分前", [night_prev], at(D, 7, 7), "main"),
        ("朝の時刻の 4 分前", [night_prev], at(D, 7, 6), None),
        ("朝の予備（投稿済み）", [night_prev, morning], at(D, 8, 10), None),
        ("昼の時刻の 4 分前", [night_prev, morning], at(D, 12, 6), None),
        ("昼の呼び出し", [night_prev, morning], at(D, 12, 10), "noon"),
        ("昼の予備（遅れて 17 時）", [night_prev, morning], at(D, 17, 0), "noon"),
        ("昼の予備（投稿済み）", [night_prev, morning, noon], at(D, 13, 10), None),
        ("夜の時刻の直前（昼がまだ）", [night_prev, morning], at(D, 23, 6), "noon"),
        ("夜の呼び出し（昼がまだでも夜を出す）", [night_prev, morning], at(D, 23, 10), "main"),
        ("夜の呼び出し", [night_prev, morning, noon], at(D, 23, 10), "main"),
        ("夜の予備（投稿済み）", [night_prev, morning, noon, night], at(D + timedelta(days=1), 1, 41), None),
        ("次の朝", [night_prev, morning, noon, night], at(D + timedelta(days=1), 7, 10), "main"),
        # 朝の呼び出しが失敗した日: 昼の呼び出しが朝の動画を出し、昼の動画は予備が出す
        ("朝が失敗 → 昼の呼び出し", [night_prev], at(D, 12, 10), "main"),
        ("朝が失敗 → そのあとの予備", [night_prev, post(at(D, 12, 11), main_seed(D, 0))], at(D, 13, 10), "noon"),
        # 昼の投稿は、本線の枠を「出た」ことにしない
        ("昼だけ出ていて朝がまだ", [night_prev, noon], at(D, 14, 0), "main"),
        # 昼の枠がない日
        ("始まる前の日の昼", [post(at(prev, 7, 11), main_seed(prev, 0))], at(prev, 12, 10), None),
        ("始まる前の日の夜", [post(at(prev, 7, 11), main_seed(prev, 0))], at(prev, 23, 10), "main"),
    ]
    for name, posts, now, want in T:
        check(name, with_posts(posts, lambda: np_.due(now)), want)
        check(name + "（already_posted）", with_posts(posts, lambda: np_.already_posted(now)), want is None)


def main():
    saved = (np_.NOON_START, np_.NOON_END, np_.read_queue)
    np_.read_queue = lambda: ([], [])            # 予約リストの中身に左右されないように（本線の式だけを見る）
    try:
        for fn in (test_main_unchanged, test_noon_placement, test_noon_far_from_main, test_variants_differ, test_swap,
                   test_titles_differ, test_due):
            fn()
            print(f"ok   {fn.__name__}: {fn.__doc__.strip()}")
    except AssertionError as e:
        print(f"NG   {e}")
        return 1
    finally:
        np_.NOON_START, np_.NOON_END, np_.read_queue = saved
    print("問題なし")
    return 0


if __name__ == "__main__":
    sys.exit(main())
