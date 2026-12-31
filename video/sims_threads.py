"""sims_threads.py — 糸切りの対決（試作）

  threads  上下に 2 つの円。どちらの円も、ふちから内側へ糸が同じ本数だけ張ってある。玉が糸に触れると、糸が切れて、玉は跳ね返る。
           片方は「切るたびに玉が 2 個に増える」、もう片方は「切るたびに玉が大きくなる」。
           全部切ると次のラウンド（糸が増える。玉は 1 個・元の大きさからやり直し）。先に 3 ラウンドを切り終えた円の勝ち。

作った理由（2026-12-27 の調べ。IDEAS.md）: 「糸を切る形」と「条件の違う 2 つの対決」が、よその動画で伸びていた。
借りたのは決まりの考え方だけで、名前・絵・音は写していない。

ラウンド制にした理由（2026-12-30 の試算）: 「2 個に増える」は倍々なので、糸が 30 本でも 150 本でも 6 秒ほどで切り終わる。
1 回勝負で 20 秒にするには玉を 3 分の 1 の速さにするしかなく、出だしの 10 秒が「玉 1〜4 個がゆっくり動くだけ」になる
（QUALITY.md の 10）。速さを保ったまま 3 回くり返す形にした。ラウンドごとに小さな山場（弾ける）ができる。

決まり（QUALITY.md）との対応:
  ・切れる理由が見える（玉が触れた糸だけが、触れた所で切れて縮む）。触れたのに切れない糸はない
  ・「2 個に増える」は、切った玉がその場で 2 つに分かれる。「大きくなる」は、切った玉が 1 回ぶん大きくなる。例外なし
  ・色は「その玉が糸を切った回数」だけで決まる（増えて出た玉は、同じ回数を引き継ぐ）
  ・音は、切れた糸の場所で高さが決まる（ふちを 1 周すると音階を上り下りする）。切れていないのに鳴らさない
出来事の時刻は、コマではなく 1/120 秒の刻みの通し番号で決める（試し書き出しと本番で、勝者も長さも同じになる）。
数字を変えたら、このファイルの末尾の試算（python video/sims_threads.py）で、勝ち方のかたよりと長さを確かめる。
"""

import math
import random

import numpy as np
import pygame

import lux
import variants
from engine import CX, H, W, mix, penta
from sims_duel import DUEL_BOT, DUEL_R, DUEL_TOP

STEP = 1.0 / 120.0            # 物理と出来事の刻み
TH_LEN = 78.0                 # 糸の長さ（ふちから内側へ）
TH_R0 = 12.0                  # 最初の玉の半径
TH_BIG_END = 250.0            # 「大きくなる」玉が、そのラウンドの糸を全部切ったときの半径（円がほぼいっぱいになる）
TH_SPREAD = 0.42              # 2 個に分かれるとき、跳ね返る向きから左右に開く角度（ラジアン）
TH_WOBBLE = 0.16              # 壁で跳ね返るたびに、向きが少しぶれる（同じ道を回り続けないように）
TH_GROW_IN = 0.35             # ラウンドの始めに、糸がふちから伸びてくる時間


def _thread_color(g, pal):
    """糸を切った回数 g の玉の色。1 回切るたびに 1 段進む（12 段で色の並びの端まで行き、同じ道を戻る）。"""
    return lux.ramp(pal, g, 12)


class _ThreadCell:
    """円 1 つぶん。rule: "x2" = 切るたびに、切った玉が 2 個に分かれる / "big" = 切るたびに、切った玉が大きくなる。
    rounds: ラウンドごとの糸の本数。pal: 玉の色の並び（lux.py）、slot: 上の円か下の円か（絵の使い回しの番号）。"""

    def __init__(self, rng, C, rule, rounds, speed, pal=lux.WARM, R=DUEL_R, slot=0):
        self.rng, self.C, self.R, self.rule, self.rounds, self.speed, self.pal = rng, np.array(C, dtype=float), R, rule, rounds, speed, pal
        self.slot = slot
        self.arena = None                                             # 絵の道具（最初に描くときに作る。試算では作らない）
        self.round = 0                                                # いま何ラウンド目か（0 から）
        self.snaps = []                                               # 切れた糸の縮む絵 [付け根, 先, 切れた位置 0〜1, 経過]
        self.cut_times = []                                           # 糸が切れた時刻（試算用）
        self.clear_times = []                                         # ラウンドを切り終えた時刻
        self.cuts = 0                                                 # 切った糸の合計
        self.done_at = None                                           # 最後のラウンドを切り終えた時刻
        self.stopped_at = None                                        # 負けが決まって止まった時刻
        self.burst_at = None
        self.parts = lux.Sparks()
        self._setup(0.0)

    def _setup(self, t):
        """ラウンドの始め: 糸を張り直し、玉を 1 個・元の大きさに戻す。"""
        rng, n = self.rng, self.rounds[self.round]
        self.n = n
        self.round_at = t
        phase = rng.uniform(0, math.tau)
        self.th = phase + np.arange(n) * math.tau / n                 # 糸の向き（ふちを等間隔に 1 周）
        self.alive = np.ones(n, dtype=bool)
        U = np.stack([np.cos(self.th), np.sin(self.th)], axis=1)
        self.A = self.C + U * self.R                                  # 糸の付け根（ふち）
        self.B = self.C + U * (self.R - TH_LEN)                       # 糸の先（内側）
        self.grow = (TH_BIG_END - TH_R0) / n                          # 「大きくなる」の 1 回ぶん（本数が多いラウンドほど小さい）
        # 最初の 1 個: 中心から少し外れた所から、中心を通らない向きへ（中心を通ると、同じ 2 か所を往復し続ける）
        a = rng.uniform(0, math.tau)
        off = rng.uniform(40.0, 90.0)
        d = a + math.pi / 2 + rng.uniform(-0.5, 0.5)
        self.P = np.array([[self.C[0] + math.cos(a) * off, self.C[1] + math.sin(a) * off]])
        self.V = np.array([[math.cos(d) * self.speed, math.sin(d) * self.speed]])
        self.rad = np.array([TH_R0])
        self.gen = np.array([0])                                      # その玉が糸を切った回数（色はこれで決まる）

    @property
    def left(self):
        return int(self.alive.sum())

    @property
    def progress(self):
        """切った糸の割合（全ラウンドの合計に対して）。"""
        return self.cuts / float(sum(self.rounds))

    def step(self, t):
        """1/120 秒ぶん進める。(この刻みで切れた糸の番号の一覧, ラウンドを切り終えたか) を返す。"""
        if self.stopped_at is not None:
            return [], False
        rng = self.rng
        self.P = self.P + self.V * STEP
        if self.burst_at is not None:
            return [], False
        # ---- 壁: 円の内側で跳ね返る。向きは少しぶれる
        D = self.P - self.C
        dist = np.hypot(D[:, 0], D[:, 1])
        lim = np.maximum(self.R - 4.0 - self.rad, 0.0)
        for i in np.nonzero(dist > lim)[0]:
            nx, ny = (D[i] / dist[i]) if dist[i] > 1e-6 else (1.0, 0.0)
            self.P[i] = self.C + np.array([nx, ny]) * lim[i]
            vn = self.V[i, 0] * nx + self.V[i, 1] * ny
            if vn > 0:
                vx, vy = self.V[i, 0] - 2 * vn * nx, self.V[i, 1] - 2 * vn * ny
                w = rng.uniform(-TH_WOBBLE, TH_WOBBLE)
                ca, sa = math.cos(w), math.sin(w)
                self.V[i] = (vx * ca - vy * sa, vx * sa + vy * ca)
        # ---- 糸: 玉が触れた糸は、その場で切れる
        cut = []
        idx = np.nonzero(self.alive)[0]
        if len(idx):
            A, B = self.A[idx], self.B[idx]
            AB = B - A
            AP = self.P[:, None, :] - A[None, :, :]
            s = np.clip((AP * AB[None]).sum(-1) / (AB * AB).sum(-1)[None], 0.0, 1.0)
            vec = AP - s[..., None] * AB[None]
            dall = np.hypot(vec[..., 0], vec[..., 1])
            hit = dall < self.rad[:, None] + 1.5
            for j in np.nonzero(hit.any(axis=0))[0]:
                i = int(np.argmax(hit[:, j]))                         # その糸に触れた玉（複数なら、番号の若い玉）
                k = int(idx[j])
                self.alive[k] = False
                self.snaps.append([self.A[k].copy(), self.B[k].copy(), float(s[i, j]), 0.0])
                self.cut_times.append(t)
                self.cuts += 1
                cut.append(k)
                g = int(self.gen[i]) + 1
                self.gen[i] = g
                x, y = float(A[j, 0] + AB[j, 0] * s[i, j]), float(A[j, 1] + AB[j, 1] * s[i, j])
                self.parts.burst(rng, (x, y), mix(lux.accent(self.pal), (255, 255, 255), 0.45), n=5, speed=300, life=0.32, size=3)
                # 糸は切れる前に玉を跳ね返す（張った糸に当たって、はじかれる）。通り抜けると、ふちの近くで続けて何本も切れて、
                # 3 秒で全部なくなる（2026-12-30 の試算）。跳ね返れば、次の糸までは円を横切るぶんの時間がかかる
                nx, ny = float(vec[i, j, 0]), float(vec[i, j, 1])
                nd = math.hypot(nx, ny)
                if nd > 1e-6:
                    nx, ny = nx / nd, ny / nd
                    vn = self.V[i, 0] * nx + self.V[i, 1] * ny
                    if vn < 0:
                        self.V[i] = (self.V[i, 0] - 2 * vn * nx, self.V[i, 1] - 2 * vn * ny)
                if self.rule == "x2":
                    # 切った玉が、その場で 2 つに分かれる（跳ね返る向きから左右に開く）
                    vx, vy = self.V[i]
                    ca, sa = math.cos(TH_SPREAD), math.sin(TH_SPREAD)
                    self.V[i] = (vx * ca - vy * sa, vx * sa + vy * ca)
                    self.P = np.vstack([self.P, self.P[i]])
                    self.V = np.vstack([self.V, (vx * ca + vy * sa, -vx * sa + vy * ca)])
                    self.rad = np.append(self.rad, self.rad[i])
                    self.gen = np.append(self.gen, g)
                else:
                    self.rad[i] += self.grow
            if not self.alive.any():
                self.clear_times.append(t)
                if self.round + 1 < len(self.rounds):
                    # ラウンドを切り終えた: 玉が弾けて、次のラウンド（糸が増える。玉は 1 個・元の大きさから）
                    self._pop()
                    self.round += 1
                    self._setup(t)
                else:
                    self.done_at = t
                return cut, True
        return cut, False

    def _pop(self):
        """いまの玉が、その場で弾けて火花になる（ラウンドの終わり）。輪（波紋）は出さない（2026-12-31 の指摘）。"""
        for (x, y), r, g in zip(self.P, self.rad, self.gen):
            col = _thread_color(int(g), self.pal)
            if r > 40:
                for _ in range(36):
                    a, q = self.rng.uniform(0, math.tau), r * math.sqrt(self.rng.random())
                    self.parts.burst(self.rng, (x + math.cos(a) * q, y + math.sin(a) * q), col, n=2, speed=560, life=0.55, size=6)
            else:
                self.parts.burst(self.rng, (float(x), float(y)), col, n=5, speed=420, life=0.45, size=4)

    def tick_fx(self, dt):
        for sn in self.snaps:
            sn[3] += dt
        self.snaps = [sn for sn in self.snaps if sn[3] < 0.28]
        self.parts.step(dt)                                           # 火花（絵だけ。玉の動きには関わらない）

    def stop(self, t):
        """負けが決まった: 玉をその場で止める（残った糸は、そのまま見せる）。"""
        self.stopped_at = t

    def burst(self, t):
        """最後のラウンドを切り終えた: 円が割れて、玉が外へ飛ぶ。大きな 1 個は、その場で弾けて小さな玉になる。"""
        self.burst_at = t
        rng = self.rng
        if self.rule == "big":
            x, y, r = float(self.P[0, 0]), float(self.P[0, 1]), float(self.rad[0])
            n = 110
            ang = [rng.uniform(0, math.tau) for _ in range(n)]
            rr = [r * math.sqrt(rng.random()) for _ in range(n)]
            self.P = np.array([[x + math.cos(a) * q, y + math.sin(a) * q] for a, q in zip(ang, rr)])
            self.V = np.array([[math.cos(a) * rng.uniform(350, 1100), math.sin(a) * rng.uniform(350, 1100)] for a in ang])
            self.gen = np.full(n, int(self.gen[0]))
            self.rad = np.full(n, 11.0)
        else:
            D = self.P - self.C
            d = np.hypot(D[:, 0], D[:, 1]) + 1e-6
            k = np.array([rng.uniform(350, 1100) for _ in range(len(d))]) * (0.4 + d / self.R)
            self.V = D / d[:, None] * k[:, None]

    def draw(self, v, t):
        if self.arena is None:
            self.arena = lux.Arena(self.C, self.R, self.pal, self.slot)
        ar, surf = self.arena, v.surf
        total = float(sum(self.rounds))
        marks = [sum(self.rounds[:j]) / total for j in range(1, len(self.rounds))]      # 溝の区切り = ラウンドの境目
        ar.draw_dish(surf, progress=self.progress, marks=marks, broke=None if self.burst_at is None else t - self.burst_at)
        # ---- 糸（2 倍の大きさの重ね絵に描いて縮める）: 色のついた光の帯の上に、明るい芯
        lay = ar.layer
        lay.clear()
        glow = ar.accent + (70,)
        core = mix(ar.accent, (255, 255, 255), 0.62)
        q_in = min(1.0, (t - self.round_at) / TH_GROW_IN)             # ラウンドの始めは、糸がふちから伸びてくる
        ends, tips = [], []
        for k in np.nonzero(self.alive)[0]:
            tip = self.A[k] + (self.B[k] - self.A[k]) * q_in
            ends.append((ar.to_layer(self.A[k]), ar.to_layer(tip)))
            tips.append(tip)
        for a2, b2 in ends:
            pygame.draw.line(lay.big, glow, a2, b2, 18)
        for a2, b2 in ends:
            pygame.draw.line(lay.big, core + (255,), a2, b2, 6)
        for a_, b_, s, age in self.snaps:                             # 切れた糸: 切れた所から、両側へ縮んで消える
            q = age / 0.28
            m = a_ + (b_ - a_) * s
            col = core + (int(255 * (1 - q)),)
            pygame.draw.line(lay.big, col, ar.to_layer(a_), ar.to_layer(a_ + (m - a_) * (1 - q)), 6)
            pygame.draw.line(lay.big, col, ar.to_layer(b_), ar.to_layer(b_ + (m - b_) * (1 - q)), 6)
        lay.put(surf, ar.org)
        bead = lux.ball(mix(ar.accent, (255, 255, 255), 0.5), 6.0)    # 糸の先の小さな玉
        half = bead.get_width() / 2
        surf.blits([(bead, (tip[0] - half, tip[1] - half)) for tip in tips])
        # ---- 玉（影を全部描いてから、玉）
        shadows, blits = [], []
        for (x, y), r, g in zip(self.P, self.rad, self.gen):
            if -60 < x < W + 60 and -60 < y < H + 60:
                lux.put_ball(blits, shadows, _thread_color(int(g), self.pal), float(x), float(y), float(r), self.slot)
        surf.blits(shadows)
        surf.blits(blits)
        self.parts.draw(surf)
        if self.stopped_at is not None:
            ar.dim(surf, (t - self.stopped_at) / 0.4)


# 回ごとに変える、条件の組。rounds = ラウンドごとの糸の本数（どちらの円も同じ）、speed = 玉の速さ。
# 速さは、末尾の試算で、どちらも同じくらいの時間で 3 ラウンドを切り終えるように決める
_X2 = dict(rule="x2", name="CUT = x2", ja="切ると2個に増える")
_BIG = dict(rule="big", name="CUT = BIGGER", ja="切ると大きくなる")
THREAD_MATCHES = [
    dict(rounds=(40, 60, 100), a=dict(_X2, speed=250.0), b=dict(_BIG, speed=750.0)),
    dict(rounds=(30, 60, 120), a=dict(_X2, speed=250.0), b=dict(_BIG, speed=695.0)),
    dict(rounds=(50, 50, 50), a=dict(_X2, speed=250.0), b=dict(_BIG, speed=765.0)),
]


def run_threads(v, rng, match=None):
    """上下 2 つの円で、決まりの違う玉が糸を切っていく。先に 3 ラウンドを切り終えた円が割れて勝ち。"""
    match = match or variants.pick(rng, THREAD_MATCHES)
    rounds = match["rounds"]
    flip = rng.random() < 0.5                       # どちらを上に置くか
    sides = [match["b"], match["a"]] if flip else [match["a"], match["b"]]
    rng.random()                                    # 前は色の出だしに使っていた。乱数の進み方を変えないために残す（結果が変わらない）
    pals = variants.pick(rng, lux.PAIRS)            # 上の円と下の円の、色の並び（回ごとに変わる）
    cells = [_ThreadCell(random.Random(rng.randrange(1 << 30)), C, s["rule"], rounds, s["speed"], pal=pals[i], slot=i)
             for i, (s, C) in enumerate(zip(sides, (DUEL_TOP, DUEL_BOT)))]
    spots = tuple((C[0], C[1], 560.0, mix((70, 86, 150), lux.accent(pals[i]), 0.22)) for i, C in enumerate((DUEL_TOP, DUEL_BOT)))
    n_step = 0
    winner, behind, done_at = None, 0.0, None
    lead_changes, last_lead = 0, None
    while True:
        while n_step * STEP < v.t + 1.0 / v.fps - 1e-9:        # このコマの終わりまで進める
            n_step += 1
            t = n_step * STEP
            for i, cell in enumerate(cells):
                n_now = cell.n
                cut, cleared = cell.step(t)
                for k in cut:
                    # 音の高さは、切れた糸の場所で決まる（ふちを 1 周すると、音階を上って下りる）。上の円は高め、下の円は低め
                    pos = k / n_now
                    note = penta(int(round((1 - abs(2 * pos - 1)) * 14)), 60 if i == 0 else 48)
                    v.audio.note(t, note, 0.34, "pluck", channel=f"t{i}", min_gap=0.045)
                if cleared and cell.done_at is None:            # ラウンドを切り終えた合図（最後のラウンドは、下の決着の音）
                    v.audio.play(t, 150, 0.5, "pop")
                    v.audio.note(t, 79 if i == 0 else 67, 0.6, "glock", dur=0.5)
                    v.audio.note(t + 0.08, 84 if i == 0 else 72, 0.6, "glock", dur=0.5)
            if winner is None:
                fin = [i for i, c in enumerate(cells) if c.done_at is not None]
                if fin:
                    winner = fin[0]                             # 同じ刻みで両方が切り終わった回は、あとで選ばない（close_cut）
                    behind = cells[1 - winner].progress
                    done_at = t
                    cells[1 - winner].stop(t)
                    cells[winner].burst(t)
                    v.audio.play(t, 80, 1.0, "thud")
                    for j, m in enumerate((48, 55, 60, 64, 67, 72)):
                        v.audio.note(t + 0.035 * j, m, 0.8, "piano")
                else:
                    lead = 0 if cells[0].cuts > cells[1].cuts else 1 if cells[1].cuts > cells[0].cuts else last_lead
                    if last_lead is not None and lead != last_lead and max(c.cuts for c in cells) >= 10:
                        lead_changes += 1
                    last_lead = lead
        for cell in cells:
            cell.tick_fx(1.0 / v.fps)
        t = v.t
        if not v.dry:
            v.surf.blit(lux.backdrop(spots), (0, 0))
            for cell in cells:
                cell.draw(v, t)
            lux.bloom(v.surf)                                   # 文字は、にじませたあとに描く（くっきり読める）
            lux.text(v.surf, f"FIRST TO CLEAR {len(rounds)} ROUNDS WINS", 60, (CX, 108), track=3)
            for i, (cell, y) in enumerate(zip(cells, (182, 936))):
                col = lux.INK if winner is None else lux.GOLD if i == winner else lux.MUTE
                acc = lux.accent(pals[i]) if winner is None or i == winner else lux.MUTE
                # 右の数字 = 残りの糸。その左の丸 = ラウンドのしるし（切り終えたラウンドは塗った丸、いまのラウンドは輪）
                lux.header(v.surf, CX, y, 336, sides[i]["name"], acc, col, f"{cell.left}", "LEFT",
                           pips=(len(cell.clear_times), cell.round, len(rounds)))
            if done_at is not None:
                lux.text(v.surf, f"{sides[winner]['name']} WINS", 100, (CX, 1745), color=lux.GOLD, track=3)
        v.end(glow=0)
        if done_at is not None and v.t - done_at > v.hold(2.6):
            break
        if v.t > 75:
            break
    name = sides[winner]["name"] if winner is not None else "nobody"
    loser = cells[1 - winner] if winner is not None else cells[0]
    return {"result": f"{name} wins (the other side: round {loser.round + 1}, {loser.left} strings left)", "winner": name,
            "behind": round(behind, 3), "where": "top" if winner == 0 else "bottom", "lead_changes": lead_changes,
            "clears": [[round(x, 1) for x in c.clear_times] for c in cells],
            "fill": {"rounds": str(len(rounds)), "n": str(rounds[-1]), "one": match["a"]["name"], "two": match["b"]["name"],
                     "onej": match["a"]["ja"], "twoj": match["b"]["ja"]}}


def close_cut(meta):
    """投稿に使う回の条件（registry.py の "accept"）: 最後まで勝ちが読めない回だけを選ぶ。
    勝ちが決まった瞬間に、負けたほうも全体の 85% 以上を切り終えている（100% は、同じ刻みで両方が切り終わった回）。"""
    return 0.85 <= meta.get("behind", 0.0) < 1.0


# ---------------------------------------------------------------- 試算（絵なし）
def _time_to_cut(side, rounds, seed):
    """その決まりの円 1 つだけを回して、ラウンドごとの切り終えた時刻と、最後の 1 本にかかった秒数（いちばん長いラウンド）を返す。"""
    cell = _ThreadCell(random.Random(seed), DUEL_TOP, side["rule"], rounds, side["speed"])
    k = 0
    while cell.done_at is None and k < 120 * 120:
        k += 1
        cell.step(k * STEP)
    ct = cell.cut_times
    last = max((ct[i] - ct[i - 1] for i in range(1, len(ct))), default=0.0)
    return (cell.done_at or 199.0), list(cell.clear_times), last


if __name__ == "__main__":
    import sys
    n_seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    for m in THREAD_MATCHES:
        got = {}
        for key in ("a", "b"):
            rows = [_time_to_cut(m[key], m["rounds"], 1000 + s) for s in range(1, n_seeds + 1)]
            ts = sorted(r[0] for r in rows)
            per = []
            for j in range(len(m["rounds"])):
                d = sorted((r[1][j] - (r[1][j - 1] if j else 0.0)) for r in rows if len(r[1]) > j)
                per.append(d[len(d) // 2] if d else 99.0)
            wait = sorted(r[2] for r in rows)
            got[key] = [r[0] for r in rows]
            print(f"{m['rounds']} {m[key]['name']:<13} 速さ {m[key]['speed']:.0f}:  切り終わるまで 中央 {ts[len(ts) // 2]:5.1f} 秒"
                  f"（{ts[0]:.1f}〜{ts[-1]:.1f}）  ラウンドごと {' / '.join(f'{x:.1f}' for x in per)}  1 本も切れない時間の最長 中央 {wait[len(wait) // 2]:.1f}・最悪 {wait[-1]:.1f}")
        wins = sum(1 for x in got["a"] for y in got["b"] if x < y)
        print(f"   → {m['a']['name']} が勝つ割合（総当たり）: {wins / (len(got['a']) * len(got['b'])):.0%}\n")
