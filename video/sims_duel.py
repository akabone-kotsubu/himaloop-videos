"""sims_duel.py — 条件の違う 2 つを上下に並べて、どちらが先かを競う型（試作）

  gearduel  上下に 2 つの円。それぞれの歯車は、アームの本数・大きさ・速さが違う。
            アームに挟まれて潰された玉は 2 個に増える（gear と同じ決まり）。先に 500 個に届いた円が割れて勝ち。

作った理由（2026-12-27 の調べ。IDEAS.md）: 自分の数字でも、よその動画でも、伸びているのは「増えて画面が埋まる」と
「条件の違う 2 つの対決」。その 2 つを 1 本にまとめた。条件の組は回ごとに変える（variants.py）。

出来事の時刻は、コマではなく 1/60 秒の刻みの通し番号で決める（試し書き出しと本番で、勝者も長さも同じになる）。
数字を変えたら、このファイルの末尾の試算（python video/sims_duel.py）で、勝ち方のかたよりと長さを確かめる。
"""

import math
import random

import numpy as np
import pygame
import pymunk

import lux
import variants
from engine import ARP_PAT, ARP_PROG, CX, H, W, mix
from sims_pack import SQUEEZE_LOOKS, _ball, _ring, _space

GEAR_STEPS = 9                # 玉の色は、潰された回数で決まる。この段数で、色の並び（lux.py）の端まで進む

TICK = 1.0 / 60.0             # 出来事を決める刻み（物理は、その中で 1/120 秒を 2 回）
DUEL_R = 330.0                # 円の半径
DUEL_TOP = (CX, 565.0)        # 上の円の中心
DUEL_BOT = (CX, 1310.0)       # 下の円の中心
DUEL_CAP = 500                # 先にこの数に届いたほうの勝ち
DUEL_R0 = 13.0                # 玉の半径（500 個で、円がほぼいっぱいになる大きさ）
DUEL_PINCH = 4.5              # 「潰された」とみなすすき間のゆとり
DUEL_TRIES = 16               # 最初の 1 個を置く向きを、何通り試すか
DUEL_RADII = (120.0, 85.0, 155.0)      # 同じく、中心からの距離
DUEL_SETTLE = 0.15            # 上限に届いたあと、これだけ増えない時間ができたら「ひと増えが済んだ」と数える
DUEL_LAST_BURST = 0.08        # 同じく、上限のあとにこれだけ（上限に対する割合）増えたら、円を割る
DUEL_OVER = 1.6               # 同じく、上限の何倍まで増えたら待つのをやめるか
DUEL_OVER_SECS = 3.0          # 同じく、何秒たったら待つのをやめるか


class _GearCell:
    """円 1 つぶんの歯車。sims_pack.run_gear と同じ決まり（逆向きに回る 2 本のアームに挟まれた玉が 2 個に増える）を、
    小さい円に合わせて作り直した物。大きさに関わる数字は、もとの円（半径 470）との比 k を掛けてある。"""

    def __init__(self, rng, C, shape, look, start=(0, 0), R=DUEL_R, cap=DUEL_CAP, r0=DUEL_R0, pal=None, slot=0):
        self.rng, self.C, self.R, self.cap, self.r0, self.look = rng, C, R, cap, r0, look
        self.pal, self.slot = pal or lux.WARM, slot       # 玉の色の並び（lux.py）と、上の円か下の円か
        self.arena = None                                 # 絵の道具（最初に描くときに作る。試算では作らない）
        self.k = k = R / 470.0
        self.pairs = shape["pairs"]
        self.pull, self.swirl = shape.get("pull", 0.0), shape.get("swirl", 0.0)
        rho, span, slow = shape["rho"], shape["span"], shape["slow"]
        self.thick, n_seg = 9.0 * k, 18
        sp = self.sp = _space(gravity=0.0)
        sp.iterations = 10
        sp.damping = 0.93
        self.ring = _ring(sp, C, R, n=120, thick=4.0, elasticity=1.0, friction=0.0)
        A0, phi0 = rng.uniform(0, math.tau), rng.uniform(0, math.tau)
        dA, dphi = rng.choice((-1, 1)) * rng.uniform(0.25, 0.4) * slow, rng.uniform(2.2, 2.5) * slow
        self.arms = []                              # (回転体, 描く用の点, 線分の始点, 線分の終点)
        for s_, turn in [(s_, j * math.tau / self.pairs) for j in range(self.pairs) for s_ in (1, -1)]:
            rotor = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            rotor.position = C
            rotor.angle = A0 + s_ * phi0 + turn
            rotor.angular_velocity = dA + s_ * dphi
            pts = [(rho + math.cos(math.pi + s_ * span * i / n_seg) * rho, math.sin(math.pi + s_ * span * i / n_seg) * rho)
                   for i in range(n_seg + 1)]
            sp.add(rotor)
            for p_, q_ in zip(pts[:-1], pts[1:]):
                seg = pymunk.Segment(rotor, p_, q_, self.thick)
                seg.elasticity, seg.friction = 0.9, 0.1
                sp.add(seg)
            self.arms.append((rotor, pts, np.array(pts[:-1], dtype=float), np.array(pts[1:], dtype=float)))
        self.balls = []                             # [body, shape, 色, 次に増えてよい時刻]
        self.rad = self.target_rad = r0
        self.squeezes = {}                          # 玉の body → 潰された回数（色はこれだけで決まる。QUALITY.md の 15）
        a = rng.uniform(0, math.tau) + start[0] * math.tau / DUEL_TRIES
        start_r = DUEL_RADII[start[1]]
        bx, by = math.cos(a) * start_r, math.sin(a) * start_r
        # アームに重なる場所からは始めない（アームの下から玉が出てくるように見えてしまう）
        self.blocked = False
        for rotor, pts, _a, _b in self.arms:
            ca, sa = math.cos(rotor.angle), math.sin(rotor.angle)
            if min(math.hypot(x_ * ca - y_ * sa - bx, x_ * sa + y_ * ca - by) for x_, y_ in pts) < self.thick + r0 + 16:
                self.blocked = True
        self._add((C[0] + bx, C[1] + by), (-math.sin(a) * 260 * k, math.cos(a) * 260 * k), lux.ramp(self.pal, 0, GEAR_STEPS), 0.4)
        # 増えた瞬間の白い輪は、出さない（2026-12-31 の指摘「ボールの破裂時の波紋を消して欲しい」。gear2 の 6 本の形と同じ扱い）
        self.cap_at = self.last_born = self.calm_n = None      # 上限に届いた時刻、最後に増えた時刻、落ち着いたときの個数
        self.ready = False                          # 上限のあとの「ひと増え」が済んだ（勝ったほうは、ここで円が割れる）
        self.burst_at = None
        self.stopped_at = None                      # 負けが決まって、歯車が止まった時刻
        self.first_at = None
        self.splits = 0
        self.arm_use = [0] * len(self.arms)         # アームごとの、潰した回数（全部のアームが働いているかの確認用）
        self.marks = []                             # 10・100・250・500 個に達した時刻

    def _add(self, pos, vel, col, t_next):
        b, c = _ball(self.sp, pos, self.rad, vel=vel, elasticity=0.9, friction=0.05)
        self.balls.append([b, c, col, t_next])

    def tick(self, t):
        """1/60 秒ぶん進める。この刻みで増えた個数を返す。"""
        sp, rng, k, C, R = self.sp, self.rng, self.k, self.C, self.R
        sp.step(TICK / 2)
        sp.step(TICK / 2)
        balls = self.balls
        born = 0
        if self.burst_at is None and self.stopped_at is None:
            P = np.array([[b_[0].position.x, b_[0].position.y] for b_ in balls])
            dists, aways = [], []                   # それぞれのアームまでの距離と、アームから玉へ向かう向き
            idx = np.arange(len(P))
            for rotor, _pts, A_loc, B_loc in self.arms:
                ca, sa = math.cos(rotor.angle), math.sin(rotor.angle)
                rot = np.array([[ca, sa], [-sa, ca]])
                A = A_loc @ rot + np.array(C)
                AB = B_loc @ rot + np.array(C) - A
                AP = P[:, None, :] - A[None, :, :]
                tt = np.clip((AP * AB[None]).sum(-1) / (AB * AB).sum(-1)[None], 0.0, 1.0)
                vec = AP - tt[..., None] * AB[None]
                dall = np.hypot(vec[..., 0], vec[..., 1])
                k_min = dall.argmin(axis=1)
                dists.append(dall[idx, k_min])
                aways.append(vec[idx, k_min] / (dall[idx, k_min][:, None] + 1e-9))
            # 潰された = 逆向きに回る 2 本のアームが玉をはさんで向かい合い、すき間が玉の直径より狭い
            squeezed = np.zeros(len(P), dtype=bool)
            side = np.zeros(len(P), dtype=int)
            other = np.zeros(len(P), dtype=int)
            for i_ in range(0, len(self.arms), 2):
                for j_ in range(1, len(self.arms), 2):
                    gap = (dists[i_] - self.thick) + (dists[j_] - self.thick)
                    hit = (gap < 2 * self.rad + DUEL_PINCH) & ((aways[i_] * aways[j_]).sum(axis=1) < -0.4)
                    side[hit & ~squeezed] = i_
                    other[hit & ~squeezed] = j_
                    squeezed |= hit
            limit = max(3, len(balls) // 14)
            for i in np.nonzero(squeezed)[0]:
                item = balls[int(i)]
                if t < item[3] or born >= limit:
                    continue
                body = item[0]
                x, y = body.position.x, body.position.y
                g = self.squeezes.get(body, 0) + 1
                self.squeezes[body] = g
                col = lux.ramp(self.pal, g, GEAR_STEPS)
                # その場で 2 つに割れ、アームのすき間に沿って反対向きに弾け飛ぶ
                ax_, ay_ = float(aways[side[i]][i][0]), float(aways[side[i]][i][1])
                tx_, ty_ = -ay_, ax_
                sp_ = rng.uniform(520, 700) * k
                body.velocity = (tx_ * sp_, ty_ * sp_)
                body.position = (x + tx_ * 3, y + ty_ * 3)
                item[2], item[3] = col, t + rng.uniform(0.45, 0.7)
                self._add((x - tx_ * 3, y - ty_ * 3), (-tx_ * sp_, -ty_ * sp_), col, t + rng.uniform(0.45, 0.7))
                self.squeezes[balls[-1][0]] = g
                self.arm_use[side[i]] += 1
                self.arm_use[other[i]] += 1
                born += 1
            if born:
                if self.first_at is None:
                    self.first_at = round(t, 2)
                self.splits += born
                for m_ in (10, 100, 250, 500):
                    if len(balls) >= m_ > len(balls) - born:
                        self.marks.append((m_, round(t, 1)))
                self.target_rad = min(self.r0, (R - 6) * math.sqrt(0.80 / len(balls)))
                self.last_born = t
                if len(balls) >= self.cap and self.cap_at is None:
                    self.cap_at = t
            # 上限に届いても増やし続け、次のひと増えが済んだ直後を「割れてよい時」にする（QUALITY.md の 17）
            if self.cap_at is not None and not self.ready:
                if t - self.last_born >= DUEL_SETTLE:
                    if self.calm_n is None:
                        self.calm_n = len(balls)
                    elif len(balls) >= self.calm_n + self.cap * DUEL_LAST_BURST and t - self.cap_at >= 1.0:
                        self.ready = True
                if len(balls) >= self.cap * DUEL_OVER or t - self.cap_at > DUEL_OVER_SECS:
                    self.ready = True
        # ---- 粒をなめらかに小さくする
        if self.rad > self.target_rad + 0.01:
            self.rad = max(self.target_rad, self.rad - 0.03 * max(1.0, (self.rad - self.target_rad) * 2))
            for item in balls:
                item[1].unsafe_set_radius(self.rad)
        if self.burst_at is None:
            lim_r = R - 5 - self.rad
            lively = len(balls) < 250
            n = len(balls)
            for body, _c, _col, _n in balls:
                dx, dy = body.position.x - C[0], body.position.y - C[1]
                d = math.hypot(dx, dy)
                if d > lim_r + 1.5:                 # 押し出されかけた粒は内側へ戻す
                    body.position = (C[0] + dx / d * lim_r, C[1] + dy / d * lim_r)
                spd = body.velocity.length
                top = (950 if n >= 8 else 330) * k  # 最初の数個はゆっくり動かす（アームに捕まりやすい）
                if spd > top:
                    body.velocity = body.velocity * (top / spd)
                elif lively and spd < 240 * k:      # 数が少ないうちは止まらせない
                    a = math.atan2(body.velocity.y, body.velocity.x) if spd > 1 else rng.uniform(0, math.tau)
                    k_ = (300 if n < 8 else 360) * k
                    body.velocity = (math.cos(a) * k_, math.sin(a) * k_)
                # 端の玉を止まらせない（pull・swirl を指定した形だけ。QUALITY.md の 18）
                if (self.pull or self.swirl) and d > 140.0 and n > 100:
                    k_ = (d - 140.0) / (R - 140.0) * TICK * min(1.0, (n - 100) / 200.0)
                    body.velocity = (body.velocity.x - (dx * self.pull + dy * self.swirl) / d * k_,
                                     body.velocity.y - (dy * self.pull - dx * self.swirl) / d * k_)
        return born

    def stop(self, t):
        """負けが決まった: 歯車を止める。アームが動かないので、このあとは玉が潰されない（= 増えない）。
        相手が 500 個に届いたあとも増え続けると、負けた円の数字が 500 を超えて、どちらが勝ったのか分からなくなる。"""
        self.stopped_at = t
        for rotor, _pts, _a, _b in self.arms:
            rotor.angular_velocity = 0.0

    def burst(self, t):
        """円が割れる: 壁とアームを外して、玉を外へ飛ばす。"""
        self.burst_at = t
        for seg in self.ring:
            self.sp.remove(seg)
        for rotor, _pts, _a, _b in self.arms:
            self.sp.remove(*rotor.shapes)
        for body, _c, _col, _n in self.balls:
            dx, dy = body.position.x - self.C[0], body.position.y - self.C[1]
            d = math.hypot(dx, dy) or 1.0
            sp_ = self.rng.uniform(300, 1000) * (0.4 + d / self.R)
            body.velocity = (dx / d * sp_, dy / d * sp_)

    def still_share(self):
        """端のあたり（半径の 7 割より外）で、ほとんど動いていない玉の割合（QUALITY.md の 18 の確かめ用）。"""
        out = [b for b, _c, _col, _n in self.balls
               if math.hypot(b.position.x - self.C[0], b.position.y - self.C[1]) > 0.7 * self.R]
        if not out:
            return 0.0
        return sum(1 for b in out if b.velocity.length < 2 * self.rad) / len(out)

    def draw(self, v, t, flash_from=None):
        """絵は lux.py の部品で描く（2026-12-31 に描き直した。玉の動きと結果は、前と同じ）。"""
        if self.arena is None:
            self.arena = lux.Arena(self.C, self.R, self.pal, self.slot)
            self.arena.layer.tint = (28, 32, 46)    # 重ね絵にはアームを描く（ふちの色を、アームの輪郭の色にそろえる）
        ar, surf, C, k = self.arena, v.surf, self.C, self.k
        broke = None if self.burst_at is None else t - self.burst_at
        # 勝ちが決まってから割れるまで、枠の「進み具合の線」が明るく脈を打つ
        hot = 0.0 if flash_from is None or broke is not None else 0.5 + 0.5 * math.sin((t - flash_from) * 20.0)
        ar.draw_dish(surf, progress=len(self.balls) / float(self.cap), broke=broke, hot=hot)
        # ---- 玉（影を全部描いてから、玉）
        sh = lux.shadow(self.rad)
        ox, oy = 0.26 * self.rad - sh.get_width() / 2, 0.36 * self.rad - sh.get_height() / 2
        shadows, blits = [], []
        for body, _c, col, _n in self.balls:
            x, y = body.position.x, body.position.y
            if -20 < x < W + 20 and -20 < y < H + 20:
                spr = lux.ball(col, self.rad)
                shadows.append((sh, (x + ox, y + oy)))
                blits.append((spr, (x - spr.get_width() / 2, y - spr.get_height() / 2)))
        surf.blits(shadows)
        surf.blits(blits)
        # ---- アームと歯車（2 倍の大きさの重ね絵に描いて縮める）: 暗い輪郭・金属の胴・左上の明るい筋
        gone = 0.0 if broke is None else min(1.0, broke / 0.3)      # 割れたあと、アームは 0.3 秒で消える
        if gone < 1.0:
            lay = ar.layer
            lay.clear()
            s2 = 2.0 * k
            worlds = []
            for rotor, pts, _a, _b in self.arms:
                ca, sa = math.cos(rotor.angle), math.sin(rotor.angle)
                worlds.append([ar.to_layer((C[0] + x * ca - y * sa, C[1] + x * sa + y * ca)) for x, y in pts])
            # (色, 太さ, ずらし) を下から順に: 床に落ちる影 → 暗い輪郭 → 金属の胴 → 右下の暗い面 → 左上の明るい筋
            for colr, wd, off in (((0, 0, 0, 96), 23.0, (7.0, 10.0)), ((28, 32, 46, 255), 23.0, (0.0, 0.0)),
                                  ((140, 148, 178, 255), 16.0, (0.0, 0.0)), ((96, 104, 134, 255), 5.0, (2.6, 3.6)),
                                  ((226, 232, 248, 255), 4.6, (-2.6, -3.6))):
                for world in worlds:
                    lux.stroke(lay.big, colr, world, wd * s2, (off[0] * s2, off[1] * s2))
            ga = t * 1.6
            c2 = ar.to_layer(C)
            for colr, sc in (((28, 32, 46, 255), 1.17), ((216, 222, 240, 255), 1.0)):
                teeth = []
                for i in range(24):
                    a = ga + i * math.tau / 24
                    rr = (34 if i % 2 == 0 else 24) * s2 * sc
                    for da in (-0.07, 0.07):
                        teeth.append((c2[0] + math.cos(a + da) * rr, c2[1] + math.sin(a + da) * rr))
                pygame.draw.polygon(lay.big, colr, teeth)
            pygame.draw.circle(lay.big, (98, 106, 134, 255), c2, 15 * s2)
            pygame.draw.circle(lay.big, (238, 242, 252, 255), c2, 9 * s2)
            lay.put(surf, ar.org, alpha=int(255 * (1 - gone)))
        if self.stopped_at is not None:             # 負けた円は、0.4 秒かけて暗くする（勝った円に目が行くように）
            ar.dim(surf, (t - self.stopped_at) / 0.4)


def _first_squeeze(seed, C, shape, look, start):
    """その置き場所から始めたとき、最初に玉が潰される時刻（3 秒までに潰されなければ 99）。絵なし。"""
    cell = _GearCell(random.Random(seed), C, shape, look, start=start)
    if cell.blocked:
        return 99.0
    for n in range(1, 181):
        if cell.tick(n * TICK):
            return n * TICK
    return 99.0


def _best_start(seed, C, shape, look):
    """最初の 1 個の置き場所を選ぶ: 最初に潰されるのが 0.6 秒以降でいちばん早い場所（gear と同じ決まり）。
    2 つの円が、どちらも 1 秒前後で動きだす（片方だけ何秒も空のまま、にならない）。"""
    best = (99.0, (0, 0))
    for k_ in range(DUEL_TRIES):
        for j_ in range(len(DUEL_RADII)):
            t_first = _first_squeeze(seed, C, shape, look, (k_, j_))
            if 0.6 <= t_first < best[0]:
                best = (t_first, (k_, j_))
    return best[1]


# 回ごとに変える、条件の組（上下のどちらに置くかは、シードで決める）。
# 名前は画面と題名に出す。形の数字は、円の半径 330 に合わせた値（もとの gear の 0.7 倍）。
# slow（回る速さの倍率）は、まず末尾の試算で、どの形も 500 個まで約 20 秒になる値を探し、
#   そのあと対決を絵なしで 180 回（組ごと 60 回）まわして、勝ち方が五分になるように詰めた（2026-12-30）。
#   速い 2 本 1.17 / 遅い 4 本 0.39 / 大きい 2 本 0.92 / 小さい 2 本 1.74 → 勝ち 31:29・33:27・33:27、長さ 20.0〜25.4 秒。
#   数字を 0.1 変えると 1.5〜3 秒ずれて、勝ち方が片寄る。
# 増え方の形が違う: 小さくて速いアームは出だしが早く（100 個まで 8 秒）、玉が増えると伸びが鈍る。
#   大きいアーム・4 本は出だしが遅く（100 個まで 12 秒）、後半に追い上げる。途中の差がそのまま結果にならない。
# pull・swirl: アームの届かない端に玉が積もる形だけ、外側の玉を中心へ引き戻しつつ回す（QUALITY.md の 18）。
# 不採用: 6 本（小さいアーム 3 組）は、12 回のうち 3 回が 40 秒を超えた（玉がアームの外に出たまま戻らない）
_FAST2 = dict(pairs=1, rho=105.0, span=3.6, slow=1.17)
_SLOW4 = dict(pairs=2, rho=95.0, span=3.6, slow=0.39, pull=200.0, swirl=80.0)
_BIG2 = dict(pairs=1, rho=140.0, span=3.0, slow=0.92)
_SMALL2 = dict(pairs=1, rho=80.0, span=3.6, slow=1.74, pull=280.0, swirl=105.0)
DUEL_MATCHES = [
    dict(a=dict(_FAST2, name="2 FAST ARMS", ja="速い2本"), b=dict(_SLOW4, name="4 SLOW ARMS", ja="遅い4本")),
    dict(a=dict(_BIG2, name="BIG SLOW ARMS", ja="大きくて遅いアーム"), b=dict(_SMALL2, name="SMALL FAST ARMS", ja="小さくて速いアーム")),
    dict(a=dict(_BIG2, name="2 BIG ARMS", ja="大きい2本"), b=dict(_SLOW4, name="4 SMALL ARMS", ja="小さい4本")),
]


def run_gearduel(v, rng, match=None):
    """上下 2 つの円で、条件の違う歯車がそれぞれ玉を増やす。先に 500 個に届いた円が割れて勝ち。"""
    match = match or variants.pick(rng, DUEL_MATCHES)
    flip = rng.random() < 0.5                       # どちらを上に置くか
    sides = [match["b"], match["a"]] if flip else [match["a"], match["b"]]
    looks = [variants.pick(rng, SQUEEZE_LOOKS, shift=3), variants.pick(rng, SQUEEZE_LOOKS, shift=0)]
    pals = variants.pick(rng, lux.PAIRS, shift=1)   # 上の円と下の円の、色の並び（回ごとに変わる）
    cells = []
    for shape, C, look in zip(sides, (DUEL_TOP, DUEL_BOT), looks):
        seed = rng.randrange(1 << 30)
        cells.append(_GearCell(random.Random(seed), C, shape, look, start=_best_start(seed, C, shape, look),
                               pal=pals[len(cells)], slot=len(cells)))
    spots = tuple((C[0], C[1], 560.0, mix((70, 86, 150), lux.accent(pals[i]), 0.22)) for i, C in enumerate((DUEL_TOP, DUEL_BOT)))
    n_tick = 0
    winner = None                                   # 先に 500 個に届いた円の番号（0 = 上、1 = 下）
    behind = 0                                      # 勝ちが決まった瞬間の、負けたほうの個数
    still = [0.0, 0.0]                              # 同じ瞬間の、端で止まっている玉の割合（QUALITY.md の 18 の確かめ用）
    done_at = None
    seq = [0, 0]
    lead_changes, last_lead = 0, None
    while True:
        while n_tick * TICK < v.t + 1.0 / v.fps - 1e-9:        # このコマの終わりまで進める（60 コマ/秒なら 1 刻み）
            n_tick += 1
            t = n_tick * TICK
            for i, cell in enumerate(cells):
                born = cell.tick(t)
                if born and cell.burst_at is None:
                    # 上の円は高い音、下の円は 1 オクターブ低い音（どちらが増えたかが、耳でも分かる）
                    note = ARP_PROG[(seq[i] // 8) % 4][ARP_PAT[seq[i] % 8]] + (12 if i == 0 else 0)
                    if v.audio.note(t, note, 0.32, "marimba", channel=f"d{i}", min_gap=0.1):
                        seq[i] += 1
                if winner is None and cell.cap_at is not None:
                    winner = i
            if winner is not None and cells[1 - winner].stopped_at is None:
                # 勝ちが決まった瞬間: 負けた円の歯車を止めて、数字をそこで止める。勝った円は、ひと増えが済んでから割れる
                still = [round(c.still_share(), 2) for c in cells]      # 歯車を止める前に測る（止めたあとは、玉が落ち着くのが当たり前）
                cells[1 - winner].stop(t)
                behind = len(cells[1 - winner].balls)
                v.audio.note(t, 84, 0.7, "glock", dur=0.6)
                v.audio.note(t + 0.09, 88, 0.6, "glock", dur=0.6)
            if done_at is None:
                lead = 0 if len(cells[0].balls) > len(cells[1].balls) else 1 if len(cells[1].balls) > len(cells[0].balls) else last_lead
                if last_lead is not None and lead != last_lead and max(len(c.balls) for c in cells) >= 20:
                    lead_changes += 1
                last_lead = lead
            if winner is not None and done_at is None and cells[winner].ready:
                done_at = t
                cells[winner].burst(t)
                v.audio.play(t, 80, 1.0, "thud")
                for j, m in enumerate((45, 52, 57, 61, 64, 69)):
                    v.audio.note(t + 0.035 * j, m, 0.8, "piano")
        t = v.t
        if not v.dry:
            v.surf.blit(lux.backdrop(spots), (0, 0))
            for i, cell in enumerate(cells):
                cell.draw(v, t, flash_from=cell.cap_at if i == winner else None)
            lux.bloom(v.surf)                                   # 文字は、にじませたあとに描く（くっきり読める）
            lux.text(v.surf, f"FIRST TO {DUEL_CAP} WINS", 60, (CX, 108), track=3)
            for i, (cell, y) in enumerate(zip(cells, (182, 936))):
                # 勝ちが決まったら、勝ったほうの名前と数字を金色に、負けたほうを灰色にする
                col = lux.INK if winner is None else lux.GOLD if i == winner else lux.MUTE
                acc = lux.accent(pals[i]) if winner is None or i == winner else lux.MUTE
                lux.header(v.surf, CX, y, 336, sides[i]["name"], acc, col, f"{len(cell.balls)}", "BALLS")
            if done_at is not None:
                lux.text(v.surf, f"{sides[winner]['name']} WIN", 100, (CX, 1745), color=lux.GOLD, track=3)
        v.end(glow=0)
        if done_at is not None and v.t - done_at > v.hold(2.6):
            break
        if v.t > 75:
            break
    name = sides[winner]["name"] if winner is not None else "nobody"
    return {"result": f"{name} win ({DUEL_CAP} vs {behind})", "winner": name, "behind": behind,
            "where": "top" if winner == 0 else "bottom", "lead_changes": lead_changes,
            "first": [c.first_at for c in cells], "marks": [c.marks for c in cells], "arm_use": [c.arm_use for c in cells],
            "still": still,
            "at": [c.cap_at for c in cells],
            "fill": {"one": match["a"]["name"], "two": match["b"]["name"], "onej": match["a"]["ja"], "twoj": match["b"]["ja"],
                     "cap": f"{DUEL_CAP:,}"}}


def close_race(meta):
    """投稿に使う回の条件（registry.py の "accept"）: 最後まで勝ちが読めない回だけを選ぶ。
    ・勝ちが決まった瞬間に、負けたほうが 400〜499 個（差が 2 割以内。500 以上は、同じ刻みで両方が届いた回）
    ・どちらの円も、2 秒以内に最初の 1 回が起きる（片方だけ空のまま、にならない）
    ・端で止まった玉が 1 割以下（QUALITY.md の 18）、全部のアームが働いている（同 8）
    試算（2026-12-30、180 回）: 3 組とも 6〜7 割の回が当てはまり、その中の勝ち方は 24:19・19:25・18:17。
    「逆転が 1 回以上」は条件にしない（入れると、出だしの遅いほうが勝つ回ばかりが選ばれる。19:5 になった）。"""
    return (400 <= meta.get("behind", 0) < DUEL_CAP
            and max((x or 9.0) for x in (meta.get("first") or [9.0])) <= 2.0
            and max(meta.get("still") or [1.0]) <= 0.10
            and all(min(u) >= 0.4 * max(u) for u in (meta.get("arm_use") or [[0, 1]])))


# ---------------------------------------------------------------- 試算（絵なし）
def _time_to_cap(shape, seed):
    """その形の円 1 つだけを回して、500 個に届くまでの秒数と、途中の時刻（10・100・250・500 個）を返す。"""
    cell = _GearCell(random.Random(seed), DUEL_TOP, shape, SQUEEZE_LOOKS[0],
                     start=_best_start(seed, DUEL_TOP, shape, SQUEEZE_LOOKS[0]))
    n = 0
    while cell.cap_at is None and n < 60 * 70:
        n += 1
        cell.tick(n * TICK)
    return (cell.cap_at or 99.0), dict(cell.marks), cell.arm_use, cell.still_share()


if __name__ == "__main__":
    import sys
    seeds = range(1, int(sys.argv[1]) + 1 if len(sys.argv) > 1 else 13)
    for m in DUEL_MATCHES:
        got = {}
        for key in ("a", "b"):
            rows = [_time_to_cap(m[key], 1000 + s) for s in seeds]
            ts = sorted(r[0] for r in rows)
            got[key] = [r[0] for r in rows]
            t100 = sorted(r[1].get(100, 99.0) for r in rows)
            use = [sum(r[2][i] for r in rows) for i in range(len(rows[0][2]))]
            still = max(r[3] for r in rows)
            print(f"{m[key]['name']:<14} slow {m[key]['slow']:<4}  500 個まで: 中央 {ts[len(ts) // 2]:5.1f} 秒（{ts[0]:.1f}〜{ts[-1]:.1f}）"
                  f"  100 個まで: 中央 {t100[len(t100) // 2]:5.1f} 秒  アームの働き {use}  端で止まった玉 最大 {still:.0%}")
        wins = sum(1 for x in got["a"] for y in got["b"] if x < y)
        total = len(got["a"]) * len(got["b"])
        print(f"   → {m['a']['name']} が勝つ割合（総当たり）: {wins / total:.0%}\n")
