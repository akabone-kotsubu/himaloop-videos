"""sims_board2.py — 盤上ゲーム（1 対 1）: 先に向こう岸へ着いたほうが勝ち。壁で邪魔し合う

`walls`（4 色で王冠を目指す。sims_board.py）の 1 対 1 版。持ち主の指摘（2026-12-19）から作った:
「途中で優勝が読めてハラハラ感が無かったかも、次は最後の方まで優勝が分からないようにしてみて」
「1対1でも良いかも、既存のボードゲームを参考にして」

決まり（昔からある、壁を置き合う盤上ゲームの遊び方だけを借りた。名前・絵・見た目は使っていない）:
  ・9×9 の盤。赤は上の端から下の端へ、青は下の端から上の端へ。先に向こうの端の列へ着いたほうが勝ち
  ・自分の番では「1 マス進む」か「壁を 1 枚置く」。壁は 1 人 10 枚、マス 2 つぶんの長さ
  ・壁で遠回りはさせられるが、道を完全にふさぐ壁は置けない
  ・相手と隣り合ったら、飛び越えられる（向こうが壁か盤の外なら、ななめへ）

最後まで勝者が分からないようにする工夫:
  ・先に何局も指して、その中から「終わりぎわまで先頭が入れ替わる」局を選ぶ（_score）
  ・壁は、相手がゴールに近いときほど使う。だから終わりぎわに「あと 1 歩で壁」が続く
  ・ゴールまでの歩数は画面に出さない（QUALITY.md の決まり 6）。出すのは残りの壁の枚数だけ

先に全部の手を決めてから、その記録を再生する形で描く。

まだ registry.py には入れていない（持ち主の合格が出るまで、投稿の順番に入れない。registry.py を直すと
作り置きが全部作り直しになるので、合格のあとにまとめて入れる）。入れるときは、下の SPEC と COPY を写す。
"""

import pygame

from engine import CX, CY, Particles, mix, penta

N = 9
CELL = 104
K = CELL / 84.0                     # 駒や壁の太さの倍率（84 が元の大きさ）
OX, OY = CX - N * CELL // 2, CY - N * CELL // 2
PLAYERS = [("RED", (255, 77, 110)), ("BLUE", (70, 130, 255))]
START = [N // 2, (N - 1) * N + N // 2]          # 赤は上の端のまん中、青は下の端のまん中
GOAL_ROW = [N - 1, 0]                           # 赤は下の端、青は上の端を目指す
WALLS_EACH = 10
T_MOVE, T_WALL = 0.30, 0.56
T_START, T_END = 0.6, 2.6                       # 最初の手までの間、決着のあとの間
GAMES = 400                                     # 先に指してみる局の数（この中から 1 局を選ぶ。1 局は 1/1000 秒ほど）
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _key(a, b):
    """となり合う 2 マスの「境目」の番号。"""
    return a * 128 + b if a < b else b * 128 + a


NB = []                                         # マスごとの、となりのマスと境目
for _c in range(N * N):
    _row = []
    for _dx, _dy in DIRS:
        _x, _y = _c % N + _dx, _c // N + _dy
        if 0 <= _x < N and 0 <= _y < N:
            _row.append((_y * N + _x, _key(_c, _y * N + _x)))
    NB.append(_row)


def _wall_keys(orient, x, y):
    """壁 1 枚がふさぐ 2 つの境目。h = 行 y と y+1 のあいだ（列 x, x+1）、v = 列 x と x+1 のあいだ（行 y, y+1）。"""
    a, b, c, d = y * N + x, y * N + x + 1, (y + 1) * N + x, (y + 1) * N + x + 1
    return (_key(a, c), _key(b, d)) if orient == "h" else (_key(a, b), _key(c, d))


def _dist(blocked, row):
    """行 row の端から各マスまでの歩数（壁は越えられない。届かないマスは -1）。"""
    dist = [-1] * (N * N)
    q = [row * N + x for x in range(N)]
    for c in q:
        dist[c] = 0
    i = 0
    while i < len(q):
        c = q[i]
        i += 1
        d = dist[c] + 1
        for n, k in NB[c]:
            if dist[n] < 0 and k not in blocked:
                dist[n] = d
                q.append(n)
    return dist


def _steps(c, other, blocked):
    """c にいる駒が 1 手で行けるマス。[(行き先, 飛び越えたか)]"""
    out = []
    x, y = c % N, c // N
    for dx, dy in DIRS:
        nx, ny = x + dx, y + dy
        if not (0 <= nx < N and 0 <= ny < N):
            continue
        n = ny * N + nx
        if _key(c, n) in blocked:
            continue
        if n != other:
            out.append((n, False))
            continue
        jx, jy = nx + dx, ny + dy               # 相手がいる: まっすぐ飛び越える
        if 0 <= jx < N and 0 <= jy < N and _key(n, jy * N + jx) not in blocked:
            out.append((jy * N + jx, True))
            continue
        for sx, sy in ((dy, dx), (-dy, -dx)):   # 向こうが壁か盤の外なら、ななめへ
            tx, ty = nx + sx, ny + sy
            if 0 <= tx < N and 0 <= ty < N and _key(n, ty * N + tx) not in blocked:
                out.append((ty * N + tx, True))
    return out


def _path_walls(c, dist, blocked):
    """c からゴールまでのいちばん近い道（の 1 本）を止められる壁の置き場所。
    歩数を伸ばせる壁は、必ずこの道のどこかを横切る。だから、ここに出た場所だけ試せば足りる。"""
    out = []
    while dist[c] > 0:
        for n, k in NB[c]:
            if dist[n] == dist[c] - 1 and k not in blocked:
                break
        x, y, nx, ny = c % N, c // N, n % N, n // N
        if x == nx:                             # 縦に進む所は、横向きの壁で止まる
            for wx in (x - 1, x):
                if 0 <= wx <= N - 2:
                    out.append(("h", wx, min(y, ny)))
        else:
            for wy in (y - 1, y):
                if 0 <= wy <= N - 2:
                    out.append(("v", min(x, nx), wy))
        c = n
    return sorted(set(out))                     # 並べ直す（集合の順番は実行のたびに変わりうるので、そのまま使わない）


def _want_wall(threat, behind):
    """壁を置きたい気持ち（0〜1）。相手がゴールに近いほど、競走で負けているほど強い。
    枚数に限りがあるので、相手が遠いうちはあまり使わない（終わりぎわまで壁が残る）。"""
    if threat <= 1:
        return 0.98
    if threat == 2:
        return 0.9 if behind else 0.5
    if threat == 3:
        return 0.55 if behind else 0.2
    if threat == 4:
        return 0.3 if behind else 0.1
    return 0.12 if behind else 0.04


def _play(rng):
    """1 局ぶんの手を決める。戻り値: (手の一覧, 勝者)。手は dict。
    手には、その手のあとの様子も付ける: d = (赤の残り歩数, 青の残り歩数)、left = (赤の残りの壁, 青の残りの壁)。"""
    pos = list(START)
    left = [WALLS_EACH] * 2
    blocked = set()
    slots = set()
    turns = []
    first = rng.randrange(2)
    dist = [_dist(blocked, GOAL_ROW[0]), _dist(blocked, GOAL_ROW[1])]
    winner = None
    for step in range(260):
        p = (first + step) % 2
        o = 1 - p
        dp, do = dist[p][pos[p]], dist[o][pos[o]]
        steps = _steps(pos[p], pos[o], blocked)
        can_win = any(n // N == GOAL_ROW[p] for n, _ in steps)
        placed = None
        if left[p] > 0 and not can_win and rng.random() < _want_wall(do, dp > do):
            must = do <= 1                                  # 次の手で相手が着く: 自分が遠回りになっても、止められる壁は置く
            best = None
            for orient, x, y in _path_walls(pos[o], dist[o], blocked):
                if (orient, x, y) in slots or (("v" if orient == "h" else "h"), x, y) in slots:
                    continue                                # 同じ場所・十字に交わる場所には置けない
                keys = _wall_keys(orient, x, y)
                if keys[0] in blocked or keys[1] in blocked:
                    continue                                # ほかの壁と重なる
                blocked.update(keys)
                do2 = _dist(blocked, GOAL_ROW[o])[pos[o]]
                dp2 = _dist(blocked, GOAL_ROW[p])[pos[p]] if do2 > do else -1
                blocked.difference_update(keys)
                if do2 <= do or dp2 < 0:
                    continue                                # 伸びない壁・だれかの道を完全にふさぐ壁は置かない
                gain = (do2 - do) - (0.4 if must else 1.2) * (dp2 - dp) + rng.random() * 0.3
                if best is None or gain > best[0]:
                    best = (gain, orient, x, y, keys, do2)
            if best and (must or best[0] >= 0.8):
                _, orient, x, y, keys, do2 = best
                blocked.update(keys)
                slots.add((orient, x, y))
                left[p] -= 1
                dist = [_dist(blocked, GOAL_ROW[0]), _dist(blocked, GOAL_ROW[1])]
                placed = {"type": "wall", "p": p, "orient": orient, "x": x, "y": y, "was": do, "now": do2}
        if placed:
            turns.append(placed)
        elif steps:
            # 進む: ゴールに近づくマスへ（同じ近さなら、くじで決める）
            n, jump = min(steps, key=lambda s: (dist[p][s[0]], rng.random()))
            turns.append({"type": "move", "p": p, "from": pos[p], "to": n, "jump": jump})
            pos[p] = n
            if n // N == GOAL_ROW[p]:
                winner = p
        else:
            turns.append({"type": "wait", "p": p})
        turns[-1]["d"] = (dist[0][pos[0]], dist[1][pos[1]])
        turns[-1]["left"] = tuple(left)
        if winner is not None:
            break
    if winner is None:
        winner = 0 if dist[0][pos[0]] <= dist[1][pos[1]] else 1
    return turns, winner


def _facts(turns, winner):
    """1 局の流れを数字にする（どの局を選ぶか・点検で何を見るかに使う）。時刻は、対局の長さに対する割合（0〜1）。

    先頭 = いまのまま壁なしで競走したら勝つほう（次に動く人は、歩数が同じなら勝つ）。
      flip        勝者が、最後に「先頭でなかった」時刻。大きいほど、終わりぎわまで分からない
      changes     先頭が入れ替わった回数
      margin      決着のとき、負けたほうがゴールまであと何歩だったか（1 なら、あと 1 歩の差）
      out         負けたほうの壁が尽きた時刻（最後まで残っていたら 1）。早いと「もう止められない」と先に読めてしまう
      spare       勝ったほうが最後に残した壁の枚数
      late        終わりの 3 割の中で、負けたほうが「あと 2 歩以内」まで行って壁を置かれた回数
      blocks      「あと 2 歩以内」で壁を置かれた回数。(赤が置かれた, 青が置かれた)"""
    total = sum(T_WALL if tn["type"] == "wall" else T_MOVE for tn in turns)
    loser = 1 - winner
    t, flip, changes, prev, out, late = 0.0, 0.0, 0, None, 1.0, 0
    blocks = [0, 0]
    for tn in turns:
        t += T_WALL if tn["type"] == "wall" else T_MOVE
        nxt = 1 - tn["p"]
        lead = nxt if tn["d"][nxt] <= tn["d"][1 - nxt] else 1 - nxt
        if lead != winner:
            flip = t / total
        if prev is not None and lead != prev:
            changes += 1
        prev = lead
        if tn["left"][loser] == 0 and out == 1.0 and t < total:
            out = t / total
        if tn["type"] == "wall" and tn["was"] <= 2:
            blocks[1 - tn["p"]] += 1
            if tn["p"] == winner and t >= 0.7 * total:
                late += 1
    return {"time": total, "flip": flip, "changes": changes, "margin": turns[-1]["d"][loser], "out": out,
            "spare": turns[-1]["left"][winner], "kept": turns[-1]["left"][loser], "late": late,
            "blocks": tuple(blocks)}


def _score(f):
    """局の良さ。大きいほど良い（先に並べた項目ほど大事）。"""
    ok_time = 24.0 <= f["time"] <= 36.0                 # 前後の間を足して、動画は 27〜39 秒ほど
    tense = f["flip"] >= 0.88 and f["margin"] <= 1      # 終わりぎわまで先頭が入れ替わり、決着はあと 1 歩の差
    # 壁の残りを見ても、早いうちには読めない: 負けたほうは壁を使い切って負ける（残して負けると「なぜ置かない？」になる）。
    # それも終わりぎわに尽きる。勝ったほうも、ほぼ使い切っている
    fair = f["kept"] == 0 and f["out"] >= 0.85 and f["spare"] <= 1
    drama = f["late"] >= 1 and min(f["blocks"]) >= 2    # どちらも「あと少しで壁」を受けていて、終わりぎわにもある
    return (ok_time, tense, fair, drama,
            f["flip"] + 0.02 * min(f["changes"], 12) - 0.05 * f["margin"] - 0.02 * abs(f["time"] - 30.0))


def _choose(rng):
    """何局か指して、いちばん「最後まで分からない」局を選ぶ。4 つの条件を全部満たす局が出たら、そこで決める。"""
    best = None
    for _ in range(GAMES):
        turns, winner = _play(rng)
        f = _facts(turns, winner)
        s = _score(f)
        if best is None or s > best[0]:
            best = (s, turns, winner, f)
        if all(s[:4]):
            break
    return best[1], best[2], best[3]


def _center(c):
    return OX + (c % N) * CELL + CELL / 2, OY + (c // N) * CELL + CELL / 2


def run_walls2(v, rng):
    turns, winner, facts = _choose(rng)
    t = T_START
    for tn in turns:
        tn["t"] = t
        t += T_WALL if tn["type"] == "wall" else T_MOVE
    end_at = t
    total = end_at + T_END
    walls_used = sum(1 for tn in turns if tn["type"] == "wall")
    denied = sum(1 for tn in turns if tn["type"] == "wall" and tn["was"] <= 2)
    result = {"result": f"{PLAYERS[winner][0]} wins after {len(turns)} turns, {walls_used} walls, {denied} close blocks",
              "winner": PLAYERS[winner][0], "facts": facts}

    # 音: 進むたびに、ゴールに近いほど高い音（壁で遠回りになると、音も下がる）。赤は低い弦、青は高い木琴
    for tn in turns:
        if tn["type"] == "move":
            p = tn["p"]
            k = max(0, 12 - tn["d"][p])
            if p == 0:
                v.audio.note(tn["t"], penta(k, 48), 0.34, "pluck")
            else:
                v.audio.note(tn["t"], penta(k, 60), 0.3, "marimba")
            if tn["jump"]:
                v.audio.play(tn["t"] + 0.08, 900, 0.3, "pop")
        elif tn["type"] == "wall":
            v.audio.play(tn["t"] + 0.05, 150, 0.6, "thud")
            v.audio.play(tn["t"] + 0.05, 2300, 0.2, "click")
            if tn["was"] <= 1:
                v.audio.note(tn["t"] + 0.1, 40, 0.8, "piano")
    for i, m in enumerate((60, 64, 67, 72, 76)):
        v.audio.note(end_at + 0.07 * i, m, 0.8, "piano")
    if v.dry:
        while v.t < total:
            v.end()
        return result

    parts = Particles()
    board = pygame.Rect(OX - 26, OY - 26, N * CELL + 52, N * CELL + 52)
    burst_done = False
    red, blue = PLAYERS[0][1], PLAYERS[1][1]
    while v.t < total:
        now = v.t
        pos = list(START)
        walls = []
        active = None
        caption = None
        moving = None
        used = [0, 0]
        for tn in turns:
            if tn["t"] > now:
                break
            active = tn["p"]
            if tn["type"] == "move":
                k = min(1.0, (now - tn["t"]) / (T_MOVE * 0.75))
                if k < 1.0:
                    moving = (tn["p"], tn["from"], tn["to"], k, tn["jump"])
                pos[tn["p"]] = tn["to"]
            elif tn["type"] == "wall":
                used[tn["p"]] += 1
                walls.append(tn)
                if tn["was"] <= 2 and now - tn["t"] < 1.7:
                    who = 1 - tn["p"]
                    caption = (f"{PLAYERS[who][0]} was {tn['was']} step{'s' if tn['was'] != 1 else ''} away...",
                               PLAYERS[who][1])

        v.begin(bg=(6, 8, 14))
        pygame.draw.rect(v.surf, (10, 14, 26), board, border_radius=22)
        pygame.draw.rect(v.surf, (60, 220, 230), board, 4, border_radius=22)
        for gx in range(N):
            for gy in range(N):
                col = (22, 28, 44)
                if gy == GOAL_ROW[0]:                           # ゴールの列は、その色をうすく敷く
                    col = mix(col, red, 0.3)
                elif gy == GOAL_ROW[1]:
                    col = mix(col, blue, 0.3)
                pygame.draw.rect(v.surf, col, (OX + gx * CELL + 6, OY + gy * CELL + 6, CELL - 12, CELL - 12),
                                 border_radius=12)
        # ゴールの線（上の端は青、下の端は赤）
        pygame.draw.rect(v.surf, blue, (OX + 6, OY - 20, N * CELL - 12, 12), border_radius=6)
        pygame.draw.rect(v.surf, red, (OX + 6, OY + N * CELL + 8, N * CELL - 12, 12), border_radius=6)
        v.text("BLUE GOAL", 44, (CX, OY - 62), color=blue, outline=3)
        v.text("RED GOAL", 44, (CX, OY + N * CELL + 62), color=red, outline=3)
        # 壁
        for w in walls:
            age = now - w["t"]
            grow = min(1.0, age / 0.16)
            col = mix((255, 255, 255), PLAYERS[w["p"]][1], min(1.0, age / 0.35))
            if w["orient"] == "h":
                yy = OY + (w["y"] + 1) * CELL
                xm = OX + (w["x"] + 1) * CELL
                v.line(col, (xm - CELL * grow + 10, yy), (xm + CELL * grow - 10, yy), 14)
            else:
                xx = OX + (w["x"] + 1) * CELL
                ym = OY + (w["y"] + 1) * CELL
                v.line(col, (xx, ym - CELL * grow + 10), (xx, ym + CELL * grow - 10), 14)
        # ボール
        for i in range(2):
            x, y = _center(pos[i])
            size = 1.0
            if moving and moving[0] == i:
                fx, fy = _center(moving[1])
                k = moving[3]
                if moving[4]:
                    size = 1.0 + 0.3 * 4 * k * (1 - k)          # 飛び越えるときは、いちど大きくなる
                k = k * k * (3 - 2 * k)
                x, y = fx + (x - fx) * k, fy + (y - fy) * k
            col = PLAYERS[i][1]
            r = K * size
            if i == active and now < end_at:
                v.circle((255, 255, 255), (x, y), 37 * r, width=3)
            v.circle(mix(col, (0, 0, 0), 0.45), (x, y), 31 * r)
            v.circle(col, (x, y), 27 * r)
            v.circle(mix(col, (255, 255, 255), 0.65), (x - 9 * r, y - 9 * r), 7 * r)
        # 上の字幕
        if now >= end_at:
            v.text(f"{PLAYERS[winner][0]} WINS", 130, (CX, 230), color=PLAYERS[winner][1], outline=6)
            if not burst_done:
                burst_done = True
                bx, by = _center(pos[winner])
                parts.burst(rng, (bx, by), PLAYERS[winner][1], n=70, speed=760, life=1.2, size=9)
        elif caption:
            v.text(caption[0], 84, (CX, 215), color=caption[1], outline=5)
        else:
            v.text("First to cross wins", 92, (CX, 215))
        if now < end_at:
            v.text(f"{WALLS_EACH} walls each - a path must always stay open", 46, (CX, 300), color=(190, 195, 210),
                   outline=3)
        # 下: 残りの壁（使った分は暗くなる）。左が赤、右が青
        py = OY + N * CELL + 150
        for i in range(2):
            side = -1 if i == 0 else 1
            v.circle(PLAYERS[i][1], (CX + side * 440, py), 28)
            for k in range(WALLS_EACH):
                c = PLAYERS[i][1] if k < WALLS_EACH - used[i] else (48, 52, 66)
                wx = CX + side * (392 - k * 27) - (0 if side < 0 else 21)
                pygame.draw.rect(v.surf, c, (int(wx), int(py - 8), 21, 16), border_radius=4)
        v.text("walls left", 44, (CX, py), color=(190, 195, 210), outline=3)
        parts.step(1 / v.fps)
        parts.draw(v)
        v.end(glow=0.3)
    return result


# ---- registry.py に入れるときの中身（合格のあとで写す）
SPEC = {
    "run": run_walls2, "length": (24, 42), "search": False, "ja": "1 対 1 で向こう岸を目指し、壁で邪魔し合う盤上ゲーム",
    "titles": ["あと1歩で壁を置かれる", "First to cross wins"],
}
COPY = {
    "en": ["First to cross wins", "One step away... then a wall", "Red vs Blue, 10 walls each"],
    "ja": ["先に渡りきるのは赤？青？", "あと1歩で壁を置かれる", "赤と青、壁は10枚ずつ"],
    "rule_en": "Each turn a ball either moves one square or places a wall. Red must reach the bottom edge, Blue the top. "
               "Walls can force a detour but can never seal the path off completely.",
    "rule_ja": "自分の番では「1マス進む」か「壁を1枚置く」。赤は下の端、青は上の端を目指します。"
               "壁で相手を遠回りさせられますが、道を完全にふさぐことはできません。",
    "ask_en": "Red or Blue - who did you pick?", "ask_ja": "赤と青、どっちを選んだ？",
    "hash": ["#boardgame", "#satisfying"], "keys": ["board game", "maze", "strategy", "壁 ゲーム"],
}
