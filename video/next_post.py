#!/usr/bin/env python3
"""next_post.py — 次に投稿する動画（種類とシード）を決める

  python video/next_post.py             次の 1 本を「種類 シード 出どころ」で表示
  python video/next_post.py --pop       投稿が成功したあと、予約リストの先頭を消す

video/post_queue.txt に「種類 シード」を 1 行ずつ書いておくと、上から順に 1 日 1 本ずつ投稿されます。
リストが空になったら、種類を日替わりで回しながら新しいシードで作ります。
"""

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "post_queue.txt")
# 自動投稿で回す型。確認が済んだものだけを入れる。
# 入れていないもの: plinko（試しの 1 本が伸びなかった）、fill（参考動画なしで保留）、marble・faces・chime（3D。自動投稿に入れるかは検討中）
# 並びは 2026-12-02 に、それまでの再生数の多い順に直した（持ち主の指示）。似た型が続かないようにしてある。
# 並べ直したら、下の ROTATION_START も「この並びの先頭を出す枠」に合わせる。
# 2026-12-06 に `fillwave` を足した（試しの 1 本が 8,101 回・視聴率 101%。持ち主の指示）。再生数の順で 3 番目に入れ、
# その先の型が 1 枠ずつずれないように、ROTATION_START も 1 枠前へ動かした（12/14 夜までの予定は変わらない。fillwave の最初は 12/16 朝）。
# 2026-12-12 に `bins`・`freeze`・`tug` を足した（確認ページで合格。持ち主「合格した形は順番に入れて良い」）。
# 12/12 夜〜12/14 夜（前の周の残り 5 本）と、見本を見てもらった 12/15 朝〜12/17 夜の 6 本は、型もシードも変えていない
# （ROTATION_START を次の周の頭 12/15 朝へ動かし、足す場所を 7 番目より後ろ・最後の 5 つより前にした）。
# 12/18 夜から先は、型が出る日がずれる（= シードが変わる）。新しい 3 つは、数字の出やすい夜の枠から始まるように置いた
# 2026-12-13 に `escape`・`bridge`・`wreck` も足した（12/12 夜の返事で合格。読むのが遅れた）。12/24 朝までの回は変えていない。
# 最初は escape 12/24 夜、bridge 12/26 夜、wreck 12/27 夜。bridge と wreck は「同じ型が伸びれば」という返事なので、最初の数字が弱ければ外す
ROTATION = ["gear2", "towers2", "fillwave", "grow", "cannons", "gear", "merge", "bins", "blackhole", "rings", "towers",
            "freeze", "bomb", "cam", "weapon", "tug", "hammer", "colorwar", "battle", "escape", "music", "multiply",
            "bricks2", "bridge", "glass", "wreck", "walls", "bricks", "rays", "beams", "rps2", "arms"]
# ROTATION の先頭を出す枠（日付, その日の何番目の枠か。0 = 朝、1 = 夜）。
# 途中に型を足すときは、足した場所より後ろの型がずれる。いまの枠より前に足したら、ここを 1 枠前へ動かす。
# この枠より前の日は、並びの後ろから数える（12/14 夜 = 最後の型）
ROTATION_START = (date(2026, 12, 15), 0)
# ROTATION_START の枠から始まる周の番号。型の「見た目と条件の組」を回ごとに変えるのに使う（variants.py）。
# 型を足す・抜くだけなら、そのまま。並べ直して ROTATION_START を先の日付へ動かしたときは、「その時の周 + 1」にする
# （今の周は `python video/tools/upcoming.py` で見える）。同じ番号に戻すと、前と同じ組がもう一度出てしまう
ROTATION_CYCLE = 59197

# ---- 型の入れ替え: (古い型, 新しい型, この日から)。その日からは、順番の中の「古い型」の番に「新しい型」を出す。
# ROTATION の名前をその場で書き換えると、まだ出ていない合格ずみの回まで別の型に変わってしまう。
# 日付を付ければ、その日より前の回は 1 つも変わらない。並びの数も同じなので、ほかの型の日もシードも動かない。
#   walls → walls2（1 対 1 の版。sims_board2.py）: 持ち主の返事（2026-12-20「入れ替えで」）。
#     12/28 朝の walls（4 色。12/19 に合格）は、そのまま出る。walls2 の最初は 1/13 朝
#   bomb → gear: bomb は 3 回とも 2,000 回未満（1,408／1,449／573）で、外すと決まった（持ち主の返事、2026-12-24「3 つとも進める」）。
#     代わりの型は、持ち主が案から選んだ（2026-12-25「gear にする」。gear は 3 本とも 2.3 万〜3.5 万回）。
#     gear は自分の番でも出るので、同じ型が 2 つの番に出る。最初は 12/29 昼（昼の枠）、本線は 1/6 朝から。
#     bomb の番は gear の番の 3.5 日あとで、同じ周にある。そのままだと同じ「形と色の組」が続くので、
#     bomb の番に入った本線の回は、前後の gear の回と別の組を自動で選ぶ（variants.swapped_cycle）。
#   新しい型が、順番にもともと入っている型のとき（今回の gear）は、その型の variants.pick に kind="型の名前" を付ける
#   （付けないと、自分の番の回と同じ組になる）。確かめ方: python video/tools/test_slots.py と upcoming.py の「周」
#   colorwar → multiply、hammer → music、battle → beams: 3 つとも、3 回目の見きわめで外すと決まった
#     （持ち主の返事、2026-12-27「3つ外す」。colorwar 1,563／1,314／1,414、battle 1,545／1,501／991、
#     hammer 1,670／72＝配られなかった回／1,337）。代わりの型は、案を見せて決めた（2026-12-30「進める」）。
#     最初は multiply 12/31 昼、music 1/8 朝、beams 1/9 朝。どれも、自分の番の回と 2 日以上あく。
#     続けて同じ題名・同じ曲にならないよう、multiply と beams の題名は「その型が出た回数」で選び
#     （registry.py の "title_by": "turn"・variants.turn_of）、music は入れ替えで入った回だけ、
#     前後の自分の番の回と別の曲を選ぶ（sims_course.pick_song・variants.near_own_seeds）。動画の中身は、どの型も変えていない。
#     hammer の番は、新しい型が合格したら、そちらに替える
#   bricks → towers2: bricks は 3 回とも 2,000 回未満（1,353／1,328／1,308）で、外すと決まった
#     （持ち主の返事、2027-01-02「bricksは外して」）。代わりは、見せた案のとおり towers2（最初は 1/13 夜。自分の番の 3 日前）。
#     新しい型（gearduel・threads）が合格したら、そちらに替える。
#     数字と色の組は、入れ替えで入った回だけ、前後の自分の番の回と別の組を選ぶ（sims_tower.run_towers2・variants.pick_swapped）
#   hammer → threads（1/8 から）、bricks → gearduel: 新しい型 2 つ（見た目を作り直した版）が 4 本とも合格した
#     （確認ページ、2027-01-02 17:47）。入れる日を見せて聞き、持ち主の返事（2027-01-02）「入れる」。
#     threads の最初は 1/8 朝（hammer の番。それまで入っていた music は、1/7 までの回だけ）。
#     gearduel の最初は 1/13 夜（bricks の番。towers2 は、この番では 1 回も出ないうちに替わった）。
#     どちらも自分の番を持たない型なので、形と色の組は、その番の周の番号でそのまま選ぶ（続けて同じ組にならない）。
#   同じ古い型の行が 2 つあるときは、始まりの日が遅いほうを使う（前の行を残すのは、済んだ回の数え方を変えないため）
SWAPS = [("walls", "walls2", date(2026, 12, 29)),
         ("bomb", "gear", date(2026, 12, 29)),
         ("colorwar", "multiply", date(2026, 12, 31)),
         ("hammer", "music", date(2026, 12, 31)),
         ("battle", "beams", date(2026, 12, 31)),
         ("bricks", "gearduel", date(2027, 1, 5)),
         ("hammer", "threads", date(2027, 1, 8))]


def swapped(kind, day):
    """その日に、その型の番で出す型（入れ替えがなければ、そのまま）。同じ型の行が 2 つあれば、始まりの日が遅いほう。"""
    best = None
    for old, new, start in SWAPS:
        if kind == old and day >= start and (best is None or start >= best[0]):
            best = (start, new)
    return best[1] if best else kind


def read_queue():
    if not os.path.exists(QUEUE):
        return [], []
    with open(QUEUE, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    entries = [(i, ln.split()) for i, ln in enumerate(lines) if ln.strip() and not ln.strip().startswith("#")]
    return lines, entries


JST = timezone(timedelta(hours=9))
# 自動投稿の時刻（日本時間）。朝と夜の 1 日 2 回が「本線」。外部の呼び出し（cron-job.org）の時刻と合わせる。
# ここの数（2）は、順番とシードと「何周目か」の計算に使う。昼の枠を足しても、ここは変えない（変えると、本線の予定が全部ずれる）
POST_TIMES = [(7, 10), (23, 10)]
POST_TIME = POST_TIMES[-1]    # 古い呼び出し元のために残してある（1 つだけ使う所は夜の時刻を使う）
EARLY = 3                     # 枠の切り替えは投稿時刻の 3 分前（時計のずれで呼び出しが少し早く来ても、次の枠に入るように）
POSTS = os.path.join(HERE, "posts.json")

# ---- 昼の枠（2026-12-22 から 2 週間の試し。持ち主の指示、2026-12-19「12:10 含めて、1 日 3 本は？」「作り始めて」）
# 朝と夜（本線）の型・シード・順番は、昼の枠があってもなくても 1 つも変わらない。昼は別の列で、
#   ・型は ROTATION から、本線で出る日がいちばん遠い型（約 8 日前に出て、約 8 日後にまた出る型）を選ぶ（noon_pick）
#   ・シードは NOON_SEED + 年月日 × 10（10 桁。本線のシードは 9 桁なので、重ならない）
#   ・見た目と条件の組（variants.py）は、約 8 日後に本線で出る同じ型の、NOON_CYCLE_SHIFT 周先の組を使う
#     （約 8 日前・約 8 日後の本線の回とも、前後の昼の回とも、同じ組にならない。組が 3 つ以上ある型）
#   ・予約リスト（post_queue.txt）は本線だけが使う
# やめるとき: NOON_END に「昼の枠をなくす最初の日」を入れる（NOON_START は消さない。出た回の記録を読むのに使う）
# 2027-01-05 から止めた（持ち主の指示、2027-01-02「昼の枠は5日に止めて様子を見て」。最後の昼の回は 1/4）。
#   12/28 からほとんどの回が同じ型の前の回を下回り、1 日 3 本のせいかどうかを見るため。
#   また始めるときの注意: いまの式は期間を 1 つしか持てない。NOON_END を None に戻すと、止めていた日にも昼の回があったことになる
#   （同じ型の前後の回の数え方が変わる）。期間を 2 つ持てる形に直してから始める
NOON_TIME = (12, 10)
NOON_START = date(2026, 12, 22)     # この日から昼の枠がある。それより前の日は、今までどおり 1 日 2 回
NOON_END = date(2027, 1, 5)         # この日から昼の枠がない（None なら続ける）
NOON_SEED = 1_000_000_000
NOON_CYCLE_SHIFT = 1
NOON = 2                           # 枠の番号。0 = 朝、1 = 夜（本線）、2 = 昼
SLOT_NAMES = "朝夜昼"


def slot(when):
    """その時刻が「どの投稿枠」か。(日付, 何番目) を返す。枠は投稿時刻に始まり、次の投稿時刻の直前まで続く。
    いちばん早い投稿時刻より前の時間は、前日の最後の枠に入る。"""
    local = when.astimezone(JST)
    minutes = local.hour * 60 + local.minute
    starts = [h * 60 + m - EARLY for h, m in POST_TIMES]
    idx = max((i for i, st in enumerate(starts) if minutes >= st), default=None)
    if idx is None:
        return (local.date() - timedelta(days=1), len(POST_TIMES) - 1)
    return (local.date(), idx)


def on_hold(now=None):
    """自動投稿を止めている時間か（video/post_config.json の hold_until より前）。"""
    cfg = os.path.join(HERE, "post_config.json")
    if not os.path.exists(cfg):
        return False
    with open(cfg, "r", encoding="utf-8") as f:
        until = (json.load(f).get("hold_until") or "").strip()
    if not until:
        return False
    return (now or datetime.now(timezone.utc)) < datetime.fromisoformat(until)


def noon_on(day):
    """その日に昼の枠があるか。"""
    return NOON_START is not None and day >= NOON_START and (NOON_END is None or day < NOON_END)


def is_noon_seed(seed):
    """昼の枠のシードか（関門に当たって次のシードで作り直した回も含む）。"""
    try:
        return int(seed) >= NOON_SEED
    except (TypeError, ValueError):
        return False


def _noon_window(local):
    """その時刻（日本時間）が、昼の枠の時間か。昼の投稿時刻の 3 分前から、次の本線の投稿時刻の 3 分前まで。"""
    minutes = local.hour * 60 + local.minute
    start = NOON_TIME[0] * 60 + NOON_TIME[1]
    later = [h * 60 + m for h, m in POST_TIMES if h * 60 + m > start]
    return start - EARLY <= minutes < (min(later) - EARLY if later else 24 * 60)


def due(now=None):
    """いま投稿する物。"main"（朝か夜）・"noon"（昼）・None（投稿済み、または自動投稿を止めている）。

    本線（朝・夜）は、今までどおり「いまの枠の分を、もう出したか」で決める。数えるのは本線の投稿だけ
    （昼の投稿があっても、本線の枠が「出た」ことにはならない）。
    本線がまだなら、昼の時間でも本線を先に出す（朝の呼び出しが失敗した日は、昼の呼び出しが朝の動画を出す。
    昼の動画は、そのあとの予備の実行が出す）。昼は、その日の昼の投稿がまだなく、昼の時間のあいだだけ出す。"""
    now = now or datetime.now(timezone.utc)
    if on_hold(now):
        return None
    posts = []
    if os.path.exists(POSTS):
        with open(POSTS, "r", encoding="utf-8") as f:
            posts = [p for p in json.load(f) if p.get("posted_at")]
    main = [p["posted_at"] for p in posts if not is_noon_seed(p.get("seed"))]
    if not main or slot(datetime.fromisoformat(max(main))) < slot(now):
        return "main"
    local = now.astimezone(JST)
    if noon_on(local.date()) and _noon_window(local):
        today = [p for p in posts if is_noon_seed(p.get("seed"))
                 and datetime.fromisoformat(p["posted_at"]).astimezone(JST).date() == local.date()]
        if not today:
            return "noon"
    return None


def already_posted(now=None):
    """いま出す物がないか（遅れて届いた自動実行で 2 本目を出さないための確認）。
    自動投稿を止めている時間も「投稿しない」と答える。"""
    return due(now) is None


def rotation_pick(day, idx):
    """予約リストが空のときに作る動画（種類, シード）。枠ごとに種類もシードも変わる（同じ日に同じ動画を 2 回出さない）。"""
    n = (day.toordinal() - ROTATION_START[0].toordinal()) * len(POST_TIMES) + idx - ROTATION_START[1]
    return swapped(ROTATION[n % len(ROTATION)], day), int(day.strftime("%Y%m%d")) * 10 + idx


def noon_number(day):
    """昼の枠が借りる、本線の枠の通し番号。その日の朝の枠から半周先（＋ 1 周ごとに 1 つずらす）。
    本線では、その番号の枠は約 8 日後に来る。ひと回り前の同じ型は、約 8 日前に出ている。
    1 つずらすのは、朝の枠に出る型と夜の枠に出る型の両方が、昼にも回ってくるようにするため。"""
    n = (day.toordinal() - ROTATION_START[0].toordinal()) * len(POST_TIMES) - ROTATION_START[1]
    return n + len(ROTATION) // 2 + (n // len(ROTATION)) % 2


def noon_pick(day):
    """昼の枠の動画（種類, シード）。型は、本線で出る日がいちばん遠い型（noon_number）。同じ型が近い日に並ばない。"""
    return swapped(ROTATION[noon_number(day) % len(ROTATION)], day), NOON_SEED + int(day.strftime("%Y%m%d")) * 10


def base_kind(day, idx):
    """入れ替え（SWAPS）を当てる前の、その枠の型。idx は 0 = 朝、1 = 夜、NOON = 昼。"""
    if idx == NOON:
        return ROTATION[noon_number(day) % len(ROTATION)]
    n = (day.toordinal() - ROTATION_START[0].toordinal()) * len(POST_TIMES) + idx - ROTATION_START[1]
    return ROTATION[n % len(ROTATION)]


def slot_minutes(idx):
    """枠の番号（0 = 朝、1 = 夜、NOON = 昼）から、その枠の投稿時刻（0 時からの分）。枠を時刻の順に並べるのに使う。"""
    h, m = NOON_TIME if idx == NOON else POST_TIMES[idx]
    return h * 60 + m


def swapped_in(kind, day):
    """その日の本線（朝・夜）に、入れ替え（SWAPS）で kind が出る枠があれば、その枠の番号。なければ None。
    もともと kind の番の枠は数えない。kind が自分の番を持たない型（walls → walls2 の walls2 のように、
    入れ替えで入っただけの型）のときも None（もとの番の周をそのまま使えば、続けて同じ組にならない）。"""
    if kind not in ROTATION or swapped(kind, day) != kind:
        return None
    for idx in range(len(POST_TIMES)):
        base = base_kind(day, idx)
        if base != kind and swapped(base, day) == kind:
            return idx
    return None


def appearances(kind, day, span=40):
    """day の前後 span 日に kind が出る枠を、時刻の順に [(日付, 枠の番号, シード, 入れ替えで本線に入った枠か)] で返す。
    順番の式だけで数える（予約リストは見ない）。variants.swapped_cycle が、前後の同じ型の回を探すのに使う。"""
    out = []
    for k in range(-span, span + 1):
        d = day + timedelta(days=k)
        slots = list(range(len(POST_TIMES))) + ([NOON] if noon_on(d) else [])
        for idx in sorted(slots, key=slot_minutes):
            name, seed = noon_pick(d) if idx == NOON else rotation_pick(d, idx)
            if name == kind:
                out.append((d, idx, seed, idx != NOON and base_kind(d, idx) != kind))
    return out


def slot_name(seed):
    """日替わりのシードから、枠の名前（朝・夜・昼）。手で付けたシードは「予約」。"""
    seed = int(seed)
    if seed >= NOON_SEED:
        return SLOT_NAMES[NOON]
    if seed > 10 ** 8:
        return SLOT_NAMES[1] if seed % 10 == 1 else SLOT_NAMES[0]
    return "予約"


def slot_time(seed):
    """日替わりのシード（その回に割り当てられた数）なら、その回の投稿の時刻。そうでなければ None。"""
    seed = int(seed)
    noon = seed >= NOON_SEED
    d, idx = divmod(seed - NOON_SEED if noon else seed, 10)
    try:
        h, m = NOON_TIME if noon else POST_TIMES[min(idx, len(POST_TIMES) - 1)]
        return datetime(d // 10000, d // 100 % 100, d % 100, h, m, tzinfo=JST)
    except ValueError:
        return None


def following(now=None):
    """いまの枠より後の投稿枠を、時刻の順に (日付, 枠の番号) で出し続ける。枠の番号は 0 = 朝、1 = 夜、NOON = 昼。"""
    now = (now or datetime.now(timezone.utc)).astimezone(JST)
    day, idx = slot(now)
    start = NOON_TIME[0] * 60 + NOON_TIME[1]
    before = max((i for i, (h, m) in enumerate(POST_TIMES) if h * 60 + m < start), default=None)   # 昼の直前の本線の枠
    if idx == before and noon_on(day) and now.hour * 60 + now.minute < start - EARLY:
        yield day, NOON                            # いまが朝の枠で、昼がまだ先
    while True:
        idx += 1                                   # 本線の次の枠へ
        if idx >= len(POST_TIMES):
            day, idx = day + timedelta(days=1), 0
        yield day, idx
        if idx == before and noon_on(day):
            yield day, NOON


def upcoming_slots(n, now=None):
    """これから投稿される n 本を [(種類, シード, 投稿予定日, 枠の番号)] で返す。
    本線は予約リスト → 日替わりの順。昼の枠は、予約リストを使わない。"""
    _, entries = read_queue()
    out, used = [], 0
    for day, idx in following(now):
        if len(out) >= n:
            break
        if idx == NOON:
            out.append((*noon_pick(day), day, idx))
        elif used < len(entries):
            parts = entries[used][1]
            used += 1
            out.append((parts[0], int(parts[1]) if len(parts) > 1 else 1, day, idx))
        else:
            out.append((*rotation_pick(day, idx), day, idx))
    return out


def upcoming(n, now=None):
    """これから投稿される n 本を [(種類, シード, 投稿予定日)] で返す（昼の枠がある日は、朝・昼・夜の順）。"""
    return [item[:3] for item in upcoming_slots(n, now)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", action="store_true")
    ap.add_argument("--already-posted", action="store_true",
                    help="いまの枠の動画を投稿済みなら終了コード 0（まだなら 1）")
    args = ap.parse_args()
    if args.already_posted:
        return 0 if already_posted() else 1
    now = datetime.now(timezone.utc)
    if not args.pop and due(now) == "noon":        # 昼の枠（本線の分は出ていて、今日の昼がまだ）。予約リストは使わない
        kind, seed = noon_pick(now.astimezone(JST).date())
        print(kind, seed, "noon")
        return 0
    lines, entries = read_queue()
    if args.pop:
        if entries:
            del lines[entries[0][0]]
            with open(QUEUE, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        return 0
    if entries:
        parts = entries[0][1]
        print(parts[0], parts[1] if len(parts) > 1 else "1", "queue")
        return 0
    day, idx = slot(datetime.now(timezone.utc))
    kind, seed = rotation_pick(day, idx)
    print(kind, seed, "rotation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
