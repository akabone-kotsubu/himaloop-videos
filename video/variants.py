"""variants.py — 同じ型でも、回ごとに見た目と条件を変えるための「回の番号」

持ち主の指摘「前回とほぼ同じなのが気になった。次回は、あまり類似しないように作りたい」（QUALITY.md の 16）への対応。
シードを変えるだけでは玉の動きが少し違うだけで、ほぼ同じ動画に見える。そこで、型ごとに「見た目と条件の組」を
いくつか用意しておき、回ごとに順番に使う。

仕組み:
  ・動画は今までどおり「型の名前 + シード」だけで決まる（同じシードなら、いつ作っても同じ動画）。
  ・日替わりの投稿のシードは「年月日 + 枠（0 = 朝、1 = 夜）」。そこから「何周目か」を出す。
    同じ型は 1 周（ROTATION をひと回り）ごとに 1 回出るので、続けて出る 2 本は必ず別の組になる。
  ・昼の枠（2026-12-22 から。next_post.py）のシードは 10 桁。昼に出る型は、本線ではその約 8 日前と約 8 日後に出る。
    番号は「約 8 日後の回の 1 つ先」なので、3 本続けて別の組になる（組が 3 つ以上ある型）。
  ・手で付けた小さいシード（1, 2, 3 …）は、その数がそのまま番号になる。見本を作るときに組を選びやすい。

型の側の使い方:
    shape = variants.pick(rng, SHAPES)            # 何周目かに合わせて 1 つ選ぶ
    look = variants.pick(rng, LOOKS)              # 長さの違う一覧を別々に引くと、組み合わせが増える
  rng は engine.Rng(seed) で作ったもの。ふつうの random.Random（シードが分からない）なら、先頭の組を返す。
  make.py・smoke.py・balance.py は engine.Rng を使っている。
  ここでは乱数を引かない（引くと、玉の動きまで変わってしまうため）。
"""

from datetime import date


def cycle_of(seed, kind=None):
    """シードから「何周目か」を出す。日替わりのシード（年月日 + 枠）でなければ、シードそのもの。

    周は、投稿の順番（next_post.ROTATION）の先頭の型が出る枠で 1 つ進む。数え始めは next_post.ROTATION_START の枠で、
    その周の番号が next_post.ROTATION_CYCLE。順番に型を足しても引いても、先頭の枠から数え直すので、周の境目はずれない。

    kind（型の名前）を渡すと、型の入れ替え（next_post.SWAPS）でほかの型の番に入った本線の回は、
    前後の同じ型の回と別の組になる番号を返す（swapped_cycle）。渡さなければ、今までどおり。"""
    import next_post
    seed = int(seed)
    noon = seed >= next_post.NOON_SEED
    d, idx = divmod(seed - next_post.NOON_SEED if noon else seed, 10)
    try:
        day = date(d // 10000, d // 100 % 100, d % 100)
    except ValueError:
        return seed
    if noon:
        # 昼の枠のシード（next_post.NOON_SEED + 年月日 + 枠）。昼に出る型は、本線では約 8 日前と約 8 日後に出る。
        # 約 8 日後の回の、NOON_CYCLE_SHIFT（1）周先の番号を使う。前の回とは 2 つ、後の回とは 1 つ違うので、
        # 組が 3 つ以上あれば、どちらとも別の組になる。長さの合うシードを探して先へ進んだ回も、同じ番号
        return (next_post.ROTATION_CYCLE + next_post.noon_number(day) // len(next_post.ROTATION)
                + next_post.NOON_CYCLE_SHIFT)
    per_day = len(next_post.POST_TIMES)
    start_day, start_idx = next_post.ROTATION_START
    if kind is not None:
        # 入れ替えでこの型が入った枠が、その日の本線にあるか。あれば、その日のシードは全部その枠の回として数える
        # （長さの合うシードを探して先へ進んでも、同じ日のうちは同じ組のまま）
        slot_idx = next_post.swapped_in(kind, day)
        if slot_idx is not None:
            n = (day.toordinal() - start_day.toordinal()) * per_day + slot_idx - start_idx
            return swapped_cycle(kind, day, slot_idx, next_post.ROTATION_CYCLE + n // len(next_post.ROTATION))
    # 枠の数字が 2 以上になるのは、長さの合うシードを探して先へ進んだときだけ。その日の夜の枠と同じ周に数える
    n = (day.toordinal() - start_day.toordinal()) * per_day + min(idx, per_day - 1) - start_idx
    return next_post.ROTATION_CYCLE + n // len(next_post.ROTATION)


# 組の一覧の長さ（3〜5 個）ごとに、前後いくつの回と違う組にするか。3 個・4 個の一覧はすぐ前とすぐ後、5 個の一覧は前後 2 回ずつ
SWAP_NEAR = ((3, 1), (4, 1), (5, 2))


def swapped_cycle(kind, day, idx, base):
    """型の入れ替え（next_post.SWAPS）で、本線の枠（day, idx）に入った型 kind の回の番号。base は、その枠のもとの周の番号。

    同じ型が自分の番でも出ているとき（2026-12-25 の bomb → gear）、入れ替えの番は自分の番の数日あとで、同じ周にある。
    そのままだと、同じ「見た目と条件の組」が続けて出る。そこで、前後に出る同じ型の回（自分の番・昼の枠）の番号を見て、
    SWAP_NEAR の決まりでどれとも別の組になる、base にいちばん近い先の番号を選ぶ。
    昼の枠があるかどうかで前後の回が変わるので、数を決め打ちにせず、そのつど数える。
    入れ替えで入った本線の回どうしは、比べる相手に入れない（お互いを見ると決まらない。同じだけ先へずれるので、別の組になる）。"""
    import next_post
    here = (day, next_post.slot_minutes(idx))
    before, after = [], []
    for d, i, seed, swapped_in_main in next_post.appearances(kind, day):
        if swapped_in_main:
            continue
        when = (d, next_post.slot_minutes(i))
        if when < here:
            before.insert(0, cycle_of(seed))        # 近い回が先頭
        elif when > here:
            after.append(cycle_of(seed))
    for step in range(1, 61):                       # 3・4・5 のどれでも重ならない数は、60 までに必ずある
        c = base + step
        if all((c - other) % count for count, near in SWAP_NEAR for other in before[:near] + after[:near]):
            return c
    return base + 1


def index(rng, kind=None):
    seed = getattr(rng, "seed_value", None)
    return 0 if seed is None else cycle_of(seed, kind)


def pick(rng, options, shift=0, kind=None):
    """shift: 同じ一覧を別の型でも使うとき、型ごとにずらす数（同じ周に、同じ色の組が並ばないように）。
    kind: 型の名前。型の入れ替え（next_post.SWAPS）で、ほかの型の番にも出る型は、これを付ける（cycle_of の説明）。"""
    return options[(index(rng, kind) + shift) % len(options)]
