"""sims_space.py — 名前のある出場者（惑星）の生き残り戦（試作）

  planethole  8 つの惑星と、まん中で育っていく穴。穴に落ちた惑星は脱落。最後まで残った 1 つが勝ち。

作った理由（2027-01-02 の調べ。KNOWHOW.md）: 同じ分野でいま続けて伸びている形は「名前のある出場者が 8 つほど出て、
どれが最後まで残るか」。うちの生き残り戦（blackhole・bomb・battle）は、出場者が「赤・青…」の色だけで、条件も全員同じだった。
決まりは blackhole（育つ穴に触れたら脱落）を借り、出場者を惑星にして、大きさ・重さ・速さを変えた。
絵は lux.py の部品（2027-01-02 に合格した見た目）。惑星の模様は、このファイルの中で計算して作る（よその素材は使わない）。

条件の違い（QUALITY.md の 3・4）:
  ・大きい惑星は重い（ぶつかると相手を弾き飛ばす。穴にも引かれにくい）。そのかわり、体が大きいぶん穴に触れやすい
  ・小さい惑星は速くて的が小さい。そのかわり軽く、ぶつかると飛ばされ、穴に強く引かれる
数字を変えたら、末尾の試算（python video/sims_space.py balance 240）で、勝ち方のかたよりと長さを確かめる。

出来事は物理の刻み（1/240 秒）ごとに決める（試し書き出しと本番で、同じ結果になる）。
"""

import math
import os
import sys

import numpy as np
import pygame

import lux
from engine import ARP_PROG, CX, H, W, Rng, Video, mix

# 名前, 半径, 模様の種類, しるしの色（火花・名前の横の印）
PLANETS = [
    ("MERCURY", 26.0, "mercury", (176, 170, 164)),
    ("VENUS", 37.0, "venus", (240, 206, 140)),
    ("EARTH", 39.0, "earth", (80, 150, 255)),
    ("MARS", 30.0, "mars", (236, 110, 70)),
    ("JUPITER", 72.0, "jupiter", (232, 190, 150)),
    ("SATURN", 61.0, "saturn", (240, 216, 160)),
    ("URANUS", 50.0, "uranus", (150, 230, 236)),
    ("NEPTUNE", 48.0, "neptune", (90, 130, 255)),
]
# 半径は、本物の比（木星は水星の 28 倍）をそのまま使わず、2.8 倍までに縮めてある（小さい惑星がスマホで見えるように）

HOLE_C = (CX, 860.0)          # 舞台の中心
HOLE_R = 450.0                # 舞台の半径
HOLE_START = 16.0             # 穴の最初の半径
HOLE_GROW = (5.6, 6.4)        # 穴が 1 秒に大きくなる量（回ごとに、この幅の中で決まる）
HOLE_ACCEL = 0.15             # 同じく、時間とともに速くなるぶん
HOLE_PULL = 2.4e7             # 引き寄せる強さ
HOLE_TOUCH = 0.0              # 落ちる決まり: 惑星の中心が、穴のふちより内側に入ったら落ちる（0 = ちょうど中心。大きさに関係なく同じ）
#   はじめは「ふち + 半径 × 0.25」にしていたが、出だしの小さい穴で「大きな惑星がかぶさっても落ちない」と
#   「穴より大きい惑星が吸い込まれる」の両方が起きて、決まりが 2 つあるように見えた（QUALITY.md の 14）。中心だけで決める
HOLE_LIGHT = 0.25             # 軽い惑星ほど強く引かれる（重さの比の、この乗数）。0 なら全員同じ
HOLE_SPEED = (660.0, 500.0)   # いちばん小さい惑星と、いちばん大きい惑星の、ふだんの速さ
# ↑ 数字は、絵なし 400 回の試算で決めた（2027-01-02）: 長さが 24〜42 秒に入る回が 55%、その中で勝つ割合は
#   水星 13・金星 15・地球 14・火星 16・木星 9・土星 11・天王星 11・海王星 11（%。8 つとも同じなら 12.5）。
#   最初の脱落は、まん中が 2.3 秒。引かれやすさを 0.45 にすると、水星が 7% まで下がる
HOLE_AIM = 0.3                # 最初の向きのばらつき（ラジアン。0 なら、きれいに円を描いて回りはじめる）
HOLE_MIX = 0.5                # 最初に逆向きへ進む惑星の割合
HOLE_PULL_FULL = 120.0        # 穴がこの半径に育つまでは、引く力も穴の大きさに比例して弱い（出だしで、いきなり誰かが落ちない）
SPIN_FRAMES = 36              # 自転の絵の枚数（1 周ぶん）
FALL_SECS = 0.32              # 穴に落ちていく絵の長さ


# ---------------------------------------------------------------- 惑星の絵（計算で作る）
_LAT = {}
_MAPS = {}
_SPR = {}


def _lattice(seed):
    if seed not in _LAT:
        _LAT[seed] = np.random.default_rng(seed).random((32, 32, 32)).astype(np.float32)
    return _LAT[seed]


def _vnoise(p, lat):
    """なめらかな雑音（0〜1）。p: (…, 3)"""
    pi = np.floor(p).astype(np.int32)
    f = (p - pi).astype(np.float32)
    f = f * f * (3.0 - 2.0 * f)
    x0, y0, z0 = pi[..., 0] & 31, pi[..., 1] & 31, pi[..., 2] & 31
    x1, y1, z1 = (x0 + 1) & 31, (y0 + 1) & 31, (z0 + 1) & 31
    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    c00 = lat[x0, y0, z0] * (1 - fx) + lat[x1, y0, z0] * fx
    c10 = lat[x0, y1, z0] * (1 - fx) + lat[x1, y1, z0] * fx
    c01 = lat[x0, y0, z1] * (1 - fx) + lat[x1, y0, z1] * fx
    c11 = lat[x0, y1, z1] * (1 - fx) + lat[x1, y1, z1] * fx
    return (c00 * (1 - fy) + c10 * fy) * (1 - fz) + (c01 * (1 - fy) + c11 * fy) * fz


def _fbm(p, seed, octaves=4):
    lat = _lattice(seed)
    out = np.zeros(p.shape[:-1], np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * _vnoise(p * (2.0 ** o) + 11.7 * o + 40.0, lat)
        tot += amp
        amp *= 0.5
    return out / tot


def _mixc(a, b, t):
    return np.asarray(a, np.float32) * (1 - t[..., None]) + np.asarray(b, np.float32) * t[..., None]


def _spot(lat, lon, at_lat, at_lon, w_lon, w_lat):
    d = (lon - at_lon + math.pi) % math.tau - math.pi
    return np.exp(-((d / w_lon) ** 2 + ((lat - at_lat) / w_lat) ** 2) ** 1.5)


def _planet_map(kind):
    """惑星の表面の色の地図（緯度 96 × 経度 192）。1 回だけ作る。"""
    if kind in _MAPS:
        return _MAPS[kind]
    hh, ww = 96, 192
    lat = (np.arange(hh, dtype=np.float32) + 0.5) / hh * math.pi - math.pi / 2          # −90°（上）〜 +90°（下）
    lon = (np.arange(ww, dtype=np.float32) + 0.5) / ww * math.tau
    la, lo = np.meshgrid(lat, lon, indexing="ij")
    p = np.stack([np.cos(la) * np.cos(lo), np.sin(la), np.cos(la) * np.sin(lo)], axis=-1)
    s = np.sin(la)
    if kind == "mercury":
        n = _fbm(p * 3.0, 1)
        col = _mixc((92, 88, 86), (206, 200, 192), n)
        pit = np.clip((_fbm(p * 7.0, 2) - 0.60) * 7.0, 0, 1)
        col = col * (1 - 0.45 * pit[..., None])
    elif kind == "venus":
        n = _fbm(p * np.array([1.6, 4.2, 1.6], np.float32) + _fbm(p * 2.0, 3)[..., None] * 1.3, 4)
        col = _mixc((188, 132, 70), (250, 226, 170), n)
    elif kind == "earth":
        land = np.clip((_fbm(p * 2.2, 5) - 0.50) * 9.0, 0, 1)
        sea = _mixc((22, 62, 170), (52, 128, 232), _fbm(p * 3.0, 6))
        soil = _mixc((46, 140, 72), (168, 140, 88), _fbm(p * 5.0, 7))
        col = sea * (1 - land[..., None]) + soil * land[..., None]
        cap = np.clip((np.abs(s) - 0.86) * 12.0, 0, 1)
        col = col * (1 - cap[..., None]) + np.array([244, 248, 255], np.float32) * cap[..., None]
        cloud = np.clip((_fbm(p * 3.4 + 9.0, 8) - 0.56) * 6.0, 0, 1) * 0.8
        col = col * (1 - cloud[..., None]) + np.array([250, 252, 255], np.float32) * cloud[..., None]
    elif kind == "mars":
        n = _fbm(p * 2.6, 9)
        col = _mixc((128, 50, 32), (238, 130, 76), n)
        dark = np.clip((_fbm(p * 1.7, 10) - 0.58) * 6.0, 0, 1)
        col = col * (1 - 0.4 * dark[..., None])
        cap = np.clip((-s - 0.88) * 14.0, 0, 1)
        col = col * (1 - cap[..., None]) + np.array([248, 240, 236], np.float32) * cap[..., None]
    elif kind == "jupiter":
        turb = _fbm(p * np.array([3.0, 1.0, 3.0], np.float32), 11) - 0.5
        band = 0.5 + 0.5 * np.sin((la * 5.2 + turb * 1.5) * 2.0)
        col = _mixc((150, 96, 64), (242, 222, 190), band)
        col = col * (0.9 + 0.2 * _fbm(p * 6.0, 12)[..., None])
        red = _spot(la, lo, 0.36, 2.2, 0.34, 0.15)
        col = col * (1 - red[..., None]) + np.array([200, 78, 50], np.float32) * red[..., None]
    elif kind == "saturn":
        turb = _fbm(p * np.array([2.0, 1.0, 2.0], np.float32), 13) - 0.5
        band = 0.5 + 0.5 * np.sin((la * 6.5 + turb * 0.6) * 2.0)
        col = _mixc((190, 156, 104), (246, 228, 180), band)
    elif kind == "uranus":
        band = 0.5 + 0.5 * np.sin(la * 7.0)
        col = _mixc((128, 214, 226), (176, 240, 242), band * 0.5 + 0.5 * _fbm(p * 1.5, 14))
    else:                                            # neptune
        n = _fbm(p * np.array([2.0, 4.5, 2.0], np.float32), 15)
        col = _mixc((30, 56, 190), (84, 136, 250), n)
        dk = _spot(la, lo, -0.30, 1.6, 0.36, 0.17)
        col = col * (1 - 0.55 * dk[..., None])
        wh = _spot(la, lo, -0.52, 1.75, 0.30, 0.04)
        col = col * (1 - wh[..., None]) + np.array([236, 244, 255], np.float32) * wh[..., None]
    _MAPS[kind] = np.clip(col, 0, 255).astype(np.float32)
    return _MAPS[kind]


def _planet_sprite(kind, r, frame):
    """自転の frame 枚目の絵（半径 r）。明かりは lux.py と同じ左上。つやは玉より弱い。"""
    key = (kind, int(round(r * 2)), frame % SPIN_FRAMES)
    if key in _SPR:
        return _SPR[key]
    r = key[1] / 2.0
    ss = 3
    n = int(math.ceil(r)) * 2 + 6
    m = n * ss
    c = m / 2.0
    yy, xx = np.mgrid[0:m, 0:m].astype(np.float32)
    x, y = (xx + 0.5 - c) / (r * ss), (yy + 0.5 - c) / (r * ss)
    rr = x * x + y * y
    inside = (rr < 1.0).astype(np.float32)
    z = np.sqrt(np.clip(1.0 - rr, 0.0, 1.0))
    tilt = 0.32                                       # 自転の軸を少し傾ける
    ct, st = math.cos(tilt), math.sin(tilt)
    xr, yr = x * ct + y * st, -x * st + y * ct
    lat = np.arcsin(np.clip(yr, -1, 1))
    lon = np.arctan2(xr, z) + math.tau * (frame % SPIN_FRAMES) / SPIN_FRAMES
    tex = _planet_map(kind)
    th, tw = tex.shape[:2]
    iy = np.clip(((lat + math.pi / 2) / math.pi * th).astype(np.int32), 0, th - 1)
    ix = ((lon % math.tau) / math.tau * tw).astype(np.int32) % tw
    col = tex[iy, ix]
    L = lux.LIGHT
    ndl = x * L[0] + y * L[1] + z * L[2]
    shade = 0.13 + 1.02 * np.clip((ndl + 0.22) / 1.22, 0.0, 1.0) ** 1.25
    fres = (1.0 - z) ** 3
    air = np.asarray(next(p[3] for p in PLANETS if p[2] == kind), np.float32)
    hx, hy = -0.36, -0.44
    spec = 0.30 * np.exp(-((((x - hx) / 0.30) ** 2 + ((y - hy) / 0.24) ** 2) ** 1.5))
    rgb = col * shade[..., None] + air * (0.55 * fres * np.clip(ndl + 0.35, 0, 1))[..., None] + 255.0 * spec[..., None]

    def down(a):
        return a.reshape(n, ss, n, ss).mean(axis=(1, 3))

    cov = down(inside)
    k = 1.0 / np.maximum(cov, 1e-4)
    out = np.stack([np.where(cov > 1e-4, down(rgb[..., i] * inside) * k, down(rgb[..., i])) for i in range(3)], axis=-1)
    _SPR[key] = lux._rgba(out, cov)
    return _SPR[key]


def _ring_sprites(r):
    """土星の輪（奥の半分, 手前の半分）。惑星の絵の下と上に重ねる。"""
    key = ("ring", int(round(r * 2)))
    if key not in _SPR:
        ss = 3
        n = int(r * 1.75) * 2 + 6
        m = n * ss
        c = m / 2.0
        yy, xx = np.mgrid[0:m, 0:m].astype(np.float32)
        x, y = (xx + 0.5 - c) / (r * ss), (yy + 0.5 - c) / (r * ss)
        tilt = -0.32
        ct, st = math.cos(tilt), math.sin(tilt)
        u, w = x * ct + y * st, -x * st + y * ct
        rho = np.hypot(u, w / 0.30)
        a = lux._ss(1.22, 1.27, rho) * (1 - lux._ss(1.62, 1.68, rho))
        a *= 1 - 0.75 * lux._ss(1.415, 1.43, rho) * (1 - lux._ss(1.455, 1.47, rho))          # 輪のすき間
        tone = 0.78 + 0.22 * np.sin(rho * 46.0)
        rgb = np.array([226, 204, 156], np.float32)[None, None, :] * tone[..., None]

        def down(q):
            return q.reshape(n, ss, n, ss).mean(axis=(1, 3))

        halves = []
        for front in (False, True):
            part = a * ((w > 0) if front else (w <= 0)) * 0.86
            cov = down(part)
            k = 1.0 / np.maximum(cov, 1e-4)
            out = np.stack([np.where(cov > 1e-4, down(rgb[..., i] * part) * k, down(rgb[..., i])) for i in range(3)], axis=-1)
            halves.append(lux._rgba(out, cov))
        _SPR[key] = tuple(halves)
    return _SPR[key]


def _stars():
    """舞台のまわりの星（1 回だけ作る。背景に足し合わせる）。"""
    if "stars" not in _SPR:
        s = pygame.Surface((W, H))
        g = np.random.default_rng(21)
        for _ in range(170):
            x, y = int(g.integers(20, W - 20)), int(g.integers(60, H - 120))
            b = int(g.integers(50, 170))
            pygame.draw.circle(s, (b, b, min(255, b + 24)), (x, y), 1 if g.random() < 0.8 else 2)
        _SPR["stars"] = s
    return _SPR["stars"]


def _glow(size, col):
    """やわらかい丸い光（足し合わせ用）。"""
    key = ("glow", size, col)
    if key not in _SPR:
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
        d = np.hypot(xx + 0.5 - size / 2, yy + 0.5 - size / 2) / (size / 2)
        g = np.clip(1 - d, 0, 1) ** 2.2
        s = pygame.Surface((size, size))
        px = pygame.surfarray.pixels3d(s)
        px[:] = np.clip(np.asarray(col, np.float32)[None, None, :] * g[..., None], 0, 255).astype(np.uint8).transpose(1, 0, 2)
        del px
        _SPR[key] = s
    return _SPR[key]


def _pit():
    """穴の絵（大きな下絵を 1 回だけ作り、使うときに縮める）: まん中は真っ黒、ふちの内側は紫がかった壁。
    明かり（左上）の当たる右下の壁だけ、少し明るい。"""
    if "pit" not in _SPR:
        n = 640
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        x, y = (xx + 0.5 - n / 2) / (n / 2), (yy + 0.5 - n / 2) / (n / 2)
        d = np.hypot(x, y)
        wall = lux._ss(0.72, 1.0, d) ** 2
        lit = np.clip((x * 0.58 + y * 0.81) / np.maximum(d, 1e-3), 0, 1) * lux._ss(0.84, 1.0, d)
        rgb = (np.array([5, 4, 12], np.float32)[None, None, :] + np.array([58, 34, 128], np.float32)[None, None, :] * wall[..., None]
               + np.array([70, 60, 130], np.float32)[None, None, :] * lit[..., None])
        _SPR["pit"] = lux._rgba(rgb, np.clip((1.0 - d) * (n / 2) + 0.5, 0, 1))
    return _SPR["pit"]


def _place(k):
    """順位の書き方（1ST・2ND・3RD・4TH…）。"""
    return f"{k}{'ST' if k == 1 else 'ND' if k == 2 else 'RD' if k == 3 else 'TH'}"


# ---------------------------------------------------------------- planethole
def run_planethole(v, rng, grow=None):
    """8 つの惑星と、まん中で育っていく穴。穴に落ちた惑星は脱落。最後まで残った 1 つが勝ち。"""
    C = np.array(HOLE_C, dtype=float)
    R = HOLE_R
    n = len(PLANETS)
    rad = np.array([p[1] for p in PLANETS])
    mass = rad ** 2
    m_ref = float(np.mean(mass))
    size_k = (rad - rad.min()) / (rad.max() - rad.min())             # 0 = いちばん小さい、1 = いちばん大きい
    cruise = HOLE_SPEED[0] + (HOLE_SPEED[1] - HOLE_SPEED[0]) * size_k
    light = (m_ref / mass) ** HOLE_LIGHT                              # 軽いほど、穴に強く引かれる
    order = list(range(n))
    rng.shuffle(order)                                                # 円のどこから始めるか
    P = np.zeros((n, 2))
    V = np.zeros((n, 2))
    a0 = rng.uniform(0, math.tau)
    turn = rng.choice((-1, 1))                                        # 最初は、全員が同じ向きに穴のまわりを回る
    for slot, i in enumerate(order):
        a = a0 + slot * math.tau / n + rng.uniform(-0.12, 0.12)
        d = rng.uniform(300.0, 350.0)
        P[i] = C + np.array([math.cos(a), math.sin(a)]) * d
        way = -turn if rng.random() < HOLE_MIX else turn              # 何個かは逆向き（全員が同じ向きだと、壁ぎわを回り続けて誰も落ちない）
        va = a + math.pi / 2 * way + rng.uniform(-HOLE_AIM, HOLE_AIM)
        V[i] = np.array([math.cos(va), math.sin(va)]) * cruise[i]
    alive = np.ones(n, dtype=bool)
    out_order = []                                  # 落ちた順（惑星の番号）
    out_at = {}                                     # 番号 → (落ちた時刻, 落ちた場所)
    grow = grow if grow is not None else rng.uniform(*HOLE_GROW)
    rh = HOLE_START
    sparks = lux.Sparks()
    arena = None
    hits = np.zeros(n, dtype=int)                   # ぶつかった回数（確かめ用）
    done_at = None
    while True:
        t = v.t
        for _ in range(v.sub):
            if done_at is not None:
                break
            dt = v.dt
            left = int(alive.sum())
            # だんだん速く育つ。残りが少なくなると当たりにくくなって間延びするので、3 個以下ではさらに速く育てる
            rh += (grow + HOLE_ACCEL * t + (9.0 if left <= 2 else 5.0 if left <= 3 else 0.0)) * dt
            D = C - P
            d = np.hypot(D[:, 0], D[:, 1]) + 1e-6
            acc = HOLE_PULL * min(1.0, rh / HOLE_PULL_FULL) / (d * d + 160.0 ** 2) * light
            V += D / d[:, None] * acc[:, None] * dt
            sp_ = np.hypot(V[:, 0], V[:, 1]) + 1e-6
            V *= (np.clip(sp_, 0.82 * cruise, 1.18 * cruise) / sp_)[:, None]        # 速さは、惑星ごとの幅に保つ（止まらせない）
            P += V * dt
            # ---- 壁
            D = P - C
            d = np.hypot(D[:, 0], D[:, 1]) + 1e-6
            N = D / d[:, None]
            vn = (V * N).sum(axis=1)
            hit = alive & (d + rad > R - 3.0) & (vn > 0)
            if hit.any():
                V[hit] -= 2 * vn[hit, None] * N[hit]
                P[hit] = C + N[hit] * (R - 3.0 - rad[hit, None])
                i = int(hit.argmax())
                v.audio.note(t, ARP_PROG[len(out_order) % 4][i % 5] - (12 if rad[i] > 45 else 0), 0.36, "marimba", channel="w", min_gap=0.09)
            # ---- 惑星どうし（重さの違うぶつかり方）
            dx = P[None, :, 0] - P[:, None, 0]
            dy = P[None, :, 1] - P[:, None, 1]
            dist = np.hypot(dx, dy)
            near = (dist < rad[:, None] + rad[None, :]) & alive[:, None] & alive[None, :]
            for i, j in zip(*np.nonzero(np.triu(near, 1))):
                dd = float(dist[i, j]) or 1e-6
                nx, ny = dx[i, j] / dd, dy[i, j] / dd
                rel = (V[i, 0] - V[j, 0]) * nx + (V[i, 1] - V[j, 1]) * ny
                mi, mj = mass[i], mass[j]
                if rel > 0:
                    k = 2.0 * rel / (mi + mj)
                    V[i] -= k * mj * np.array([nx, ny])
                    V[j] += k * mi * np.array([nx, ny])
                    hits[i] += 1
                    hits[j] += 1
                    big = max(rad[i], rad[j])
                    v.audio.play(t, 190.0 - 1.2 * big, 0.36 + 0.004 * big, "wood", channel="c", min_gap=0.06)
                    sparks.burst(rng, (float(P[i, 0] + nx * rad[i]), float(P[i, 1] + ny * rad[i])), (255, 236, 200), n=3, speed=240, life=0.22, size=2.4)
                push = rad[i] + rad[j] - dd
                P[i] -= push * mj / (mi + mj) * np.array([nx, ny])
                P[j] += push * mi / (mi + mj) * np.array([nx, ny])
            # ---- 穴に落ちる
            d = np.hypot(P[:, 0] - C[0], P[:, 1] - C[1])
            for i in np.nonzero(alive & (d < rh + rad * HOLE_TOUCH))[0]:
                if alive.sum() <= 1:
                    break
                alive[i] = False
                out_order.append(int(i))
                out_at[int(i)] = (t, (float(P[i, 0]), float(P[i, 1])))
                sparks.burst(rng, (float(P[i, 0]), float(P[i, 1])), PLANETS[i][3], n=26, speed=430, life=0.5, size=3.4)
                v.audio.play(t, 170, 0.6, "thud")
                v.audio.note(t + 0.03, 43 + 2 * len(out_order), 0.5, "piano", dur=0.8)
                P[i] = (-9999.0, -9999.0)
                V[i] = 0.0
            if alive.sum() <= 1 and done_at is None:
                done_at = t
                for k_, mm in enumerate((60, 64, 67, 72, 76, 79)):
                    v.audio.note(t + 0.07 * k_, mm, 0.8, "piano")
                for _k in range(5):                 # 勝ちが決まった: 穴のふちが弾ける
                    a = rng.uniform(0, math.tau)
                    sparks.burst(rng, (C[0] + math.cos(a) * rh, C[1] + math.sin(a) * rh), (200, 150, 255), n=16, speed=620, life=0.6, size=3.6)
        sparks.step(1 / v.fps)

        if not v.dry:
            if arena is None:
                arena = lux.Arena(HOLE_C, R, lux.COOL)
            surf = v.surf
            surf.blit(lux.backdrop(((C[0], C[1], 720.0, (96, 70, 190)),)), (0, 0))
            surf.blit(_stars(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            arena.draw_dish(surf)
            # ---- 穴: 勝ちが決まったあとは、0.5 秒でふさがる
            k_close = 0.0 if done_at is None else min(1.0, (t - done_at) / 0.5)
            hr = rh * (1 - k_close) ** 2
            if hr > 2:
                pulse = 0.5 + 0.5 * math.sin(t * 5.0)
                g = _glow(256, (120, 80, 230))
                gs = int(hr * 2.0 + 150 + 16 * pulse)
                surf.blit(pygame.transform.smoothscale(g, (gs, gs)), (C[0] - gs / 2, C[1] - gs / 2), special_flags=pygame.BLEND_RGB_ADD)
                ps = max(4, int(2 * hr))
                surf.blit(pygame.transform.smoothscale(_pit(), (ps, ps)), (C[0] - ps / 2, C[1] - ps / 2))
                lux.dot(surf, mix((150, 110, 250), (230, 210, 255), pulse), C, hr + 2, width=4 if hr < 150 else 5)
            # ---- 落ちていく惑星（穴の上に、小さく暗くなりながら）
            frame = int(t * 11.0)
            for i, (t0, p0) in out_at.items():
                k = (t - t0) / FALL_SECS
                if 0 <= k < 1:
                    e = k * k
                    spr = _planet_sprite(PLANETS[i][2], rad[i], frame + 5 * i)
                    s2 = max(4, int(spr.get_width() * (1 - 0.8 * e)))
                    img = pygame.transform.smoothscale(spr, (s2, s2))
                    img.fill((int(255 * (1 - 0.85 * e)),) * 3, special_flags=pygame.BLEND_RGB_MULT)
                    x, y = p0[0] + (C[0] - p0[0]) * e, p0[1] + (C[1] - p0[1]) * e
                    surf.blit(img, (x - s2 / 2, y - s2 / 2))
            # ---- 惑星（影 → 土星の輪の奥 → 本体 → 輪の手前）
            shadows, under, bodies, over = [], [], [], []
            for i in range(n):
                if not alive[i]:
                    continue
                x, y, r = float(P[i, 0]), float(P[i, 1]), float(rad[i])
                sh = lux.shadow(r)
                shadows.append((sh, (x + 0.26 * r - sh.get_width() / 2, y + 0.36 * r - sh.get_height() / 2)))
                spr = _planet_sprite(PLANETS[i][2], r, frame + 5 * i)
                bodies.append((spr, (x - spr.get_width() / 2, y - spr.get_height() / 2)))
                if PLANETS[i][2] == "saturn":
                    back, front = _ring_sprites(r)
                    under.append((back, (x - back.get_width() / 2, y - back.get_height() / 2)))
                    over.append((front, (x - front.get_width() / 2, y - front.get_height() / 2)))
            surf.blits(shadows)
            surf.blits(under)
            surf.blits(bodies)
            surf.blits(over)
            sparks.draw(surf)
            lux.bloom(surf, strength=0.7)
            # ---- 文字（にじませたあとに描く）
            for i in range(n):                       # 惑星のすぐ下に、小さく名前
                if alive[i]:
                    lux.text(surf, PLANETS[i][0], 26, (P[i, 0], P[i, 1] + rad[i] + 20), color=lux.INK, weight="s", track=1, shade=0.9)
            lux.text(surf, "WHICH PLANET SURVIVES?", 76, (CX, 118), track=2)
            lux.text(surf, "FALL INTO THE HOLE AND YOU ARE OUT", 34, (CX, 192), color=lux.MUTE, weight="s", track=3)
            left = int(alive.sum())
            last = out_order[-1] if out_order else None
            if done_at is not None:
                lux.text(surf, f"{PLANETS[int(np.nonzero(alive)[0][0])][0]} WINS", 96, (CX, 1398), color=lux.GOLD, track=3)
            elif last is not None and t - out_at[last][0] < 0.9:      # 落ちた直後の 0.9 秒は、だれが落ちたかを出す
                lux.text(surf, f"{PLANETS[last][0]} IS OUT", 84, (CX, 1398), color=PLANETS[last][3], track=3)
            else:
                lux.text(surf, f"{left} LEFT", 84, (CX, 1398), track=3)
            # ---- 出場者の一覧（2 段 × 4）。落ちた惑星は暗くして、落ちた順を出す
            for idx in range(n):
                col_, row_ = idx % 4, idx // 4
                x0, y0 = 88 + col_ * 236, 1512 + row_ * 96
                icon = _planet_sprite(PLANETS[idx][2], 28.0, 0)
                gone = idx in out_at
                if gone:
                    icon = icon.copy()
                    icon.fill((70, 70, 84), special_flags=pygame.BLEND_RGB_MULT)
                surf.blit(icon, (x0 - icon.get_width() / 2, y0 - icon.get_height() / 2))
                name_col = lux.MUTE if gone else lux.GOLD if done_at is not None else lux.INK
                lux.text(surf, PLANETS[idx][0], 31, (x0 + 40, y0 - (12 if gone else 0)), color=name_col, weight="s", align="left", track=1)
                if gone:
                    place = n - out_order.index(idx)
                    lux.text(surf, _place(place), 24, (x0 + 40, y0 + 18), color=lux.MUTE, weight="s", align="left", track=2)
        v.end(glow=0)
        if done_at is not None and v.t - done_at > 2.4:
            break
        if v.t > 70:
            break
    w_ = int(np.nonzero(alive)[0][0]) if alive.sum() == 1 else None
    name = PLANETS[w_][0] if w_ is not None else "nobody"
    gaps = [round(out_at[b][0] - out_at[a][0], 2) for a, b in zip(out_order[:-1], out_order[1:])]
    return {"result": f"{name} survives ({', '.join(PLANETS[i][0] for i in out_order)} out)", "winner": name,
            "order": [PLANETS[i][0] for i in out_order], "first_out": round(out_at[out_order[0]][0], 2) if out_order else None,
            "last_gap": gaps[-1] if gaps else None, "hits": hits.tolist(),
            "fill": {"winner": name.title(), "n": str(n)}}


def good_match(meta):
    """投稿に使う回の条件（registry.py に入れるときの "accept"）:
    ・最初の脱落が 2.5 秒より後（見る人が、応援する惑星を選ぶ時間がある）
    ・最後の 2 つの勝負が 1.5 秒以上続く（残り 2 つになった瞬間に終わらない）
    試算（2027-01-02）: シード 60 個のうち、長さも合って条件に当てはまるのは 1〜2 割。"""
    return (meta.get("first_out") or 0) >= 2.5 and (meta.get("last_gap") or 0) >= 1.5


def write_meta(path, seed, secs, meta):
    """動画のとなりに、型・シード・長さ・結果を書いた .json を置く（tools/samples.py が読む）。
    registry.py に入れたあとは make.py が同じ物を書くので、これは試作のあいだだけ使う。"""
    import json
    row = {"type": "planethole", "seed": seed, "duration": secs, "title_ja": "どの惑星が最後まで残る？",
           "result": f"{meta['winner']} が残った（落ちた順: {' → '.join(meta['order'])}）"}
    with open(os.path.splitext(path)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(row, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- 試算と、見本の書き出し
if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "balance"
    if mode == "balance":
        n_seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 120
        wins, firsts, lens, ok = {}, {}, [], 0
        for seed in range(1, n_seeds + 1):
            vid = Video("", dry=True)
            meta = run_planethole(vid, Rng(seed))
            secs = vid.finish()
            lens.append(secs)
            if 24 <= secs <= 42:
                ok += 1
                wins[meta["winner"]] = wins.get(meta["winner"], 0) + 1
            firsts[meta["order"][0]] = firsts.get(meta["order"][0], 0) + 1
        lens.sort()
        print(f"長さ: まん中 {lens[len(lens) // 2]:.1f} 秒（{lens[0]:.1f}〜{lens[-1]:.1f}）  24〜42 秒に入る回 {ok}/{n_seeds}")
        print("勝ち（長さが合う回だけ）:", "  ".join(f"{p[0]} {wins.get(p[0], 0)}" for p in PLANETS))
        print("最初に落ちた:", "  ".join(f"{p[0]} {firsts.get(p[0], 0)}" for p in PLANETS))
    elif mode == "scan":                            # scan 先頭のシード 個数: 見本に向く回を探す
        for seed in range(int(sys.argv[2]), int(sys.argv[2]) + int(sys.argv[3])):
            vid = Video("", dry=True)
            meta = run_planethole(vid, Rng(seed))
            secs = vid.finish()
            if good_match(meta) and 24 <= secs <= 42:
                print(f"{seed:>10}  {secs:4.1f} 秒  最初の脱落 {meta['first_out']:4.1f} 秒  最後の 2 つ {meta['last_gap']:4.1f} 秒  "
                      f"{meta['winner']:<8} ← {' '.join(x[:3] for x in meta['order'])}")
    else:                                           # render 出力フォルダ シード [--preview]
        out_dir, seed = sys.argv[2], int(sys.argv[3])
        os.makedirs(out_dir, exist_ok=True)
        pre = "--preview" in sys.argv
        path = os.path.join(out_dir, f"planethole_{seed}{'_pre' if pre else ''}.mp4")
        vid = Video(path, fps=30 if pre else 60, preview=pre)
        meta = run_planethole(vid, Rng(seed))
        secs = round(vid.finish(), 1)
        write_meta(path, seed, secs, meta)
        print(path, secs, "秒", meta["result"])
