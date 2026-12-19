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


def cycle_of(seed):
    """シードから「何周目か」を出す。日替わりのシード（年月日 + 枠）でなければ、シードそのもの。

    周は、投稿の順番（next_post.ROTATION）の先頭の型が出る枠で 1 つ進む。数え始めは next_post.ROTATION_START の枠で、
    その周の番号が next_post.ROTATION_CYCLE。順番に型を足しても引いても、先頭の枠から数え直すので、周の境目はずれない。"""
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
    # 枠の数字が 2 以上になるのは、長さの合うシードを探して先へ進んだときだけ。その日の夜の枠と同じ周に数える
    n = (day.toordinal() - start_day.toordinal()) * per_day + min(idx, per_day - 1) - start_idx
    return next_post.ROTATION_CYCLE + n // len(next_post.ROTATION)


def index(rng):
    seed = getattr(rng, "seed_value", None)
    return 0 if seed is None else cycle_of(seed)


def pick(rng, options, shift=0):
    """shift: 同じ一覧を別の型でも使うとき、型ごとにずらす数（同じ周に、同じ色の組が並ばないように）。"""
    return options[(index(rng) + shift) % len(options)]
