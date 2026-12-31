"""lux.py — 見た目の部品（背景・円の舞台・つやのある玉と影・光のにじみ・文字）

作った理由（2026-12-31、持ち主の指摘）: 試作の gearduel・threads が「全体的に安っぽい」。
真っ黒の背景に細い白線、のっぺりした玉、標準の文字で、光も影も奥行きもなかった。ここの部品で描き直す。

  ・背景        深い紺の濃淡と、円の後ろのぼんやりした明かり、四隅を暗く
  ・円の舞台    金属の枠（左上から光が当たる）と、少しへこんだ床。枠の溝が「進み具合の線」になる
  ・玉          左上に四角い明かりが映りこむ、つやのある球。床に影を落とす
  ・光のにじみ  明るい所だけが、まわりににじむ（画面全体を白っぽくしない）
  ・文字        Barlow Semi Condensed（video/assets/fonts/barlow。無ければ pygame の標準の文字で描く。落ちない）
  ・火花        短い線。輪（波紋）に見えないよう、速さをばらつかせて、すぐ減速して消える

足した部品（pip）はない。絵は numpy で 1 回だけ作って使い回す。いまは gearduel・threads だけが使う
（ほかの型は 1 コマも変わらない）。
"""

import math
import os

import numpy as np
import pygame
import pygame.gfxdraw

from engine import H, W, mix

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "assets", "fonts", "barlow")
FONT_FILES = {"x": "BarlowSemiCondensed-ExtraBold.ttf", "s": "BarlowSemiCondensed-SemiBold.ttf"}

# 明かりは左上の手前から（玉・枠・影の全部で同じ向き）
_L = np.array([-0.42, -0.58, 0.70], dtype=np.float32)
LIGHT = _L / np.linalg.norm(_L)
_HV = LIGHT + np.array([0.0, 0.0, 1.0], dtype=np.float32)
HALF = _HV / np.linalg.norm(_HV)

# 色の組（上の円, 下の円）。玉の色は、この並びを端まで進んで、同じ道を戻る（ramp）
WARM = [(255, 200, 64), (255, 140, 50), (255, 84, 96), (240, 70, 172)]
COOL = [(70, 240, 212), (56, 180, 255), (104, 118, 255), (180, 100, 250)]
LIME = [(196, 246, 70), (72, 228, 128), (40, 204, 192), (58, 152, 242)]
ROSE = [(255, 150, 150), (255, 96, 180), (214, 92, 240), (130, 108, 255)]
PAIRS = [(WARM, COOL), (ROSE, LIME), (COOL, WARM)]
GOLD = (255, 214, 92)
INK = (236, 240, 250)          # 文字の白（真っ白より少しだけ青い）
MUTE = (128, 136, 158)         # 小さな説明の文字、負けたほうの文字

DISH_PAD = 84                  # 舞台の絵の、円の外側の余白（影のぶん）
BEZEL_IN, BEZEL_OUT = -3.0, 15.0      # 枠の内側と外側（円の半径からの差）
TRACK = (4.0, 8.4)             # 進み具合の線を描く溝（同）
TEXT_PAD = 14

_CACHE = {}
_TXT = {}


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _rgba(rgb, alpha):
    """色（高さ, 幅, 3）と、すき通り具合（高さ, 幅。0〜1）から、絵を作る。"""
    h, w = alpha.shape
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    px = pygame.surfarray.pixels3d(s)
    px[:] = np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2)
    del px
    pa = pygame.surfarray.pixels_alpha(s)
    pa[:] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8).T
    del pa
    return s


def ramp(pal, g, steps=12):
    """段数 g の色。pal を steps 段かけて端まで進み、同じ道を戻る（色が急に飛ばない）。"""
    n = len(pal) - 1
    x = (g % (2 * steps)) / float(steps)
    if x > 1.0:
        x = 2.0 - x
    f = x * n
    i = min(n - 1, int(f))
    return mix(pal[i], pal[i + 1], f - i)


def accent(pal):
    """その円のしるしの色（糸・進み具合の線・名前の横の印）。"""
    return mix(pal[0], pal[1], 0.45)


# ---------------------------------------------------------------- 背景と舞台
def backdrop(spots):
    """spots: ((中心 x, 中心 y, 広がり, 色), …) — 円の後ろの、ぼんやりした明かり。"""
    key = ("bg", tuple(spots))
    if key not in _CACHE:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        t = (yy / H)[..., None]
        img = np.array([18, 20, 36], np.float32) * (1 - t) + np.array([6, 7, 14], np.float32) * t
        for cx, cy, r, col in spots:
            d = np.hypot(xx - cx, yy - cy) / r
            img += np.exp(-d * d)[..., None] * np.array(col, np.float32) * 0.13
        vig = 1.0 - 0.55 * _ss(0.55, 1.5, np.hypot((xx - W / 2) / (W / 2), (yy - H * 0.47) / (H / 2)))
        img *= vig[..., None]
        img += np.random.default_rng(7).normal(0.0, 1.0, (H, W, 1)).astype(np.float32)      # 細かい粒（濃淡の段を消す）
        s = pygame.Surface((W, H))
        px = pygame.surfarray.pixels3d(s)
        px[:] = np.clip(img, 0, 255).astype(np.uint8).transpose(1, 0, 2)
        del px
        _CACHE[key] = s
    return _CACHE[key]


def dish(R):
    """円の舞台: 金属の枠と、少しへこんだ床。枠のまん中に、進み具合の線を描く溝がある。"""
    key = ("dish", int(R))
    if key not in _CACHE:
        n = int(2 * (R + DISH_PAD))
        c = n / 2.0
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        dx, dy = xx + 0.5 - c, yy + 0.5 - c
        d = np.hypot(dx, dy)
        ex, ey = dx / np.maximum(d, 1e-3), dy / np.maximum(d, 1e-3)
        r_in, r_out = R + BEZEL_IN, R + BEZEL_OUT
        l2 = LIGHT[:2] / np.linalg.norm(LIGHT[:2])
        side = ex * l2[0] + ey * l2[1]                     # 1 = 明かりの側（左上）
        depth = r_in - d
        # 床: まん中が少し明るい。明かりの側の壁ぎわは、枠の影で暗い
        q = (np.clip(d / r_in, 0, 1) ** 2)[..., None]
        floor = np.array([34, 38, 62], np.float32) * (1 - q) + np.array([17, 19, 34], np.float32) * q
        floor *= (1 - 0.66 * np.clip(side, 0, 1) * (1 - _ss(0.0, 52.0, depth)))[..., None]
        floor += (np.clip(-side, 0, 1) * (1 - _ss(0.0, 34.0, depth)) * 10.0)[..., None]
        floor *= (0.55 + 0.45 * _ss(0.0, 6.0, depth))[..., None]
        # 枠: 丸みのある金属の輪
        u = np.clip((d - r_in) / (r_out - r_in), 0, 1)
        nr, nz = -np.cos(np.pi * u), np.sin(np.pi * u)
        nx, ny = nr * ex, nr * ey
        ndl = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
        ndh = np.clip(nx * HALF[0] + ny * HALF[1] + nz * HALF[2], 0, 1)
        bez = np.array([104, 112, 140], np.float32) * (0.24 + 0.98 * ndl)[..., None] + (255.0 * 0.8 * ndh ** 40)[..., None]
        g0, g1 = (TRACK[0] - BEZEL_IN) / (BEZEL_OUT - BEZEL_IN), (TRACK[1] - BEZEL_IN) / (BEZEL_OUT - BEZEL_IN)
        groove = (_ss(g0 - 0.05, g0 + 0.02, u) * (1 - _ss(g1 - 0.02, g1 + 0.05, u)))[..., None]
        bez = bez * (1 - groove) + np.array([13, 15, 25], np.float32) * groove
        cov_in = np.clip(d - r_in + 0.5, 0, 1)[..., None]
        cov_out = np.clip(r_out - d + 0.5, 0, 1)
        rgb = floor * (1 - cov_in) + bez * cov_in
        sh = 0.66 * (1 - _ss(r_out - 16.0, r_out + 62.0, np.hypot(dx - 12.0, dy - 20.0)))     # 枠が下の面に落とす影
        alpha = cov_out + (1 - cov_out) * sh
        rgb = rgb * (cov_out / np.maximum(alpha, 1e-4))[..., None]
        _CACHE[key] = _rgba(rgb, alpha)
    return _CACHE[key]


def _disc(r, alpha):
    key = ("disc", int(r))
    if key not in _CACHE:
        s = pygame.Surface((2 * int(r), 2 * int(r)), pygame.SRCALPHA)
        pygame.draw.circle(s, (4, 5, 10, 255), (int(r), int(r)), int(r))
        _CACHE[key] = s
    s = _CACHE[key]
    s.set_alpha(alpha)
    return s


def arc(surface, color, center, r_in, r_out, a0, a1):
    """a0 → a1（ラジアン）の太い円弧を塗る。"""
    steps = max(4, int(abs(a1 - a0) * r_out / 6))
    pts = [(center[0] + math.cos(a0 + (a1 - a0) * i / steps) * r_out, center[1] + math.sin(a0 + (a1 - a0) * i / steps) * r_out)
           for i in range(steps + 1)]
    pts += [(center[0] + math.cos(a0 + (a1 - a0) * i / steps) * r_in, center[1] + math.sin(a0 + (a1 - a0) * i / steps) * r_in)
            for i in range(steps, -1, -1)]
    pts = [(int(round(x)), int(round(y))) for x, y in pts]
    pygame.draw.polygon(surface, color, pts)
    pygame.gfxdraw.aapolygon(surface, pts, color)       # ふちのギザギザを消す


def stroke(surface, color, pts, width, offset=(0.0, 0.0)):
    """折れ線を、太さのそろった帯として塗る（pygame の太い線は、斜めのとき太さがふぞろいになって、がたついて見える）。"""
    p = np.asarray(pts, dtype=np.float64) + np.asarray(offset, dtype=np.float64)
    d = np.gradient(p, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], axis=1)
    n /= np.maximum(np.hypot(n[:, 0], n[:, 1])[:, None], 1e-6)
    h = width / 2.0
    pygame.draw.polygon(surface, color, np.concatenate([p + n * h, (p - n * h)[::-1]]).tolist())
    for q in p:                                         # 角と両端を、丸でうめる
        pygame.draw.circle(surface, color, (float(q[0]), float(q[1])), h)


# ---------------------------------------------------------------- 玉
def _sphere_maps(n, ss, r):
    """一辺 n の絵に、半径 r の球を描くための下絵（明るさ・映りこみ・床の照り返し・形）。ss 倍の細かさで作って縮める。"""
    key = ("maps", n, ss, int(round(r * 4)))
    if key not in _CACHE:
        m = n * ss
        c = m / 2.0
        yy, xx = np.mgrid[0:m, 0:m].astype(np.float32)
        x, y = (xx + 0.5 - c) / (r * ss), (yy + 0.5 - c) / (r * ss)
        rr = x * x + y * y
        inside = (rr < 1.0).astype(np.float32)
        z = np.sqrt(np.clip(1.0 - rr, 0.0, 1.0))
        ndl = x * LIGHT[0] + y * LIGHT[1] + z * LIGHT[2]
        wrap = np.clip((ndl + 0.30) / 1.30, 0.0, 1.0)
        shade = 0.19 + 0.96 * wrap ** 1.35
        # 左上の明かりの映りこみ: 玉のふちに沿って少し横長の、やわらかい楕円（小さい玉は、大きめ・丸め）
        hx, hy = -0.36, -0.44
        hn = math.hypot(hx, hy)
        ex, ey = hx / hn, hy / hn
        along, across = (x - hx) * -ey + (y - hy) * ex, (x - hx) * ex + (y - hy) * ey
        su, sw = (0.25, 0.15) if r >= 40 else (0.34, 0.26)
        key_l = np.exp(-(((along / su) ** 2 + (across / sw) ** 2) ** 1.5))
        fres = (1.0 - z) ** 3                                                                             # ふちの明るさ
        rim = fres * np.clip(x * 0.6 + y * 0.8, 0, 1) ** 2                                                # 影の側のふちに回りこむ光
        spec = 0.80 * key_l + 0.34 * rim + 0.22 * fres * np.clip(0.6 - 0.7 * y, 0, 1)
        bounce = 0.30 * np.clip(y, 0, 1) * (1.0 - z) ** 1.2                                               # 床からの照り返し

        def down(a):
            return a.reshape(n, ss, n, ss).mean(axis=(1, 3))

        cov = down(inside)
        k = 1.0 / np.maximum(cov, 1e-4)
        out = []
        for a in (shade, spec, bounce):
            got = down(a * inside) * k
            out.append(np.where(cov > 1e-4, got, down(a)))      # 形の外も近い色で埋めておく（縮めたとき、ふちが黒ずまない）
        _CACHE[key] = (out[0], out[1], out[2], cov)
    return _CACHE[key]


def _paint(col, maps):
    shade, spec, bounce, cov = maps
    c = np.array(col, np.float32)
    deep = c * np.array([0.80, 0.76, 1.0], np.float32)          # 影の側は、黒に落とすだけでなく、少し青みに寄せる
    lit = np.clip(shade, 0, 1)[..., None]
    rgb = (deep * (1 - lit) + c * lit) * shade[..., None] + (c * 0.5 + 40.0) * bounce[..., None] + 255.0 * spec[..., None]
    return rgb, cov


def ball(col, r):
    """つやのある球（色と半径ごとに 1 回だけ作って使い回す）。半径 40 までの玉に使う。"""
    key = ("ball", col, int(round(r * 2)))
    if key not in _CACHE:
        r = max(1.0, key[2] / 2.0)
        n = int(math.ceil(r)) * 2 + 2
        rgb, cov = _paint(col, _sphere_maps(n, 4, r))
        _CACHE[key] = _rgba(rgb, cov)
    return _CACHE[key]


def big_ball(col, r, slot=0):
    """大きな球。大きな下絵に色を付けて、その大きさに縮める（映りこみの四角までくっきり出る）。"""
    d = max(4, int(round(2.0 * r * 512.0 / 510.0)))
    if _CACHE.get(("bigm_key", slot)) != col:
        rgb, cov = _paint(col, _sphere_maps(512, 2, 255.0))
        _CACHE[("bigm", slot)] = _rgba(rgb, cov)
        _CACHE[("bigm_key", slot)] = col
        _CACHE[("big_key", slot)] = None
    if _CACHE.get(("big_key", slot)) != d:
        _CACHE[("big", slot)] = pygame.transform.smoothscale(_CACHE[("bigm", slot)], (d, d))
        _CACHE[("big_key", slot)] = d
    return _CACHE[("big", slot)]


def shadow(r):
    """玉が床に落とす影（やわらかい黒い丸）。玉の中心から (0.26r, 0.36r) ずらして、玉より先に描く。"""
    key = ("shadow", int(round(min(r, 128.0) * 2)))
    if key not in _CACHE:
        q = key[1] / 2.0
        n = int(q * 3.4) + 6
        c = n / 2.0
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        d = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
        _CACHE[key] = _rgba(np.zeros((n, n, 3), np.float32) + 2.0, 0.52 * np.exp(-(d / (0.86 * q)) ** 2.6))
    s = _CACHE[key]
    if r > 128.0:
        d = int(s.get_width() * r / 128.0)
        k2 = ("shadow_big", d)
        if k2 not in _CACHE:
            _CACHE.pop(_CACHE.get("shadow_big_last"), None)
            _CACHE[k2] = pygame.transform.smoothscale(s, (d, d))
            _CACHE["shadow_big_last"] = k2
        s = _CACHE[k2]
    return s


def put_ball(blits, shadows, col, x, y, r, slot=0):
    """玉 1 個ぶんの「影」と「玉」を、描く一覧に足す（影を全部描いてから、玉を描く）。"""
    sh = shadow(r)
    shadows.append((sh, (x + 0.26 * r - sh.get_width() / 2, y + 0.36 * r - sh.get_height() / 2)))
    spr = ball(col, r) if r <= 40 else big_ball(col, r, slot)
    blits.append((spr, (x - spr.get_width() / 2, y - spr.get_height() / 2)))


# ---------------------------------------------------------------- 光のにじみ
def bloom(surf, strength=0.8, threshold=140):
    """明るい所だけを、まわりににじませる（暗い所は持ち上げない）。"""
    a = pygame.transform.smoothscale(surf, (W // 4, H // 4))
    a.fill((threshold, threshold, threshold), special_flags=pygame.BLEND_RGB_SUB)
    b = pygame.transform.smoothscale(a, (W // 8, H // 8))
    c = pygame.transform.smoothscale(b, (W // 16, H // 16))
    d = pygame.transform.smoothscale(c, (W // 32, H // 32))
    c.blit(pygame.transform.smoothscale(d, c.get_size()), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    b.blit(pygame.transform.smoothscale(c, b.get_size()), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    out = pygame.transform.smoothscale(b, (W, H))
    if strength < 1.0:
        k = int(255 * strength)
        out.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
    surf.blit(out, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


# ---------------------------------------------------------------- 文字
def font(size, weight="x"):
    key = ("font", size, weight)
    if key not in _CACHE:
        pygame.font.init()
        path = os.path.join(FONT_DIR, FONT_FILES[weight])
        _CACHE[key] = pygame.font.Font(path, size) if os.path.exists(path) else pygame.font.Font(None, int(size * 1.2))
    return _CACHE[key]


def _run(s, size, color, weight, track):
    f = font(size, weight)
    if not track:
        return f.render(s, True, color)
    glyphs = [f.render(ch, True, color) for ch in s]
    out = pygame.Surface((max(1, sum(g.get_width() for g in glyphs) + track * (len(s) - 1)), f.get_height()), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        out.blit(g, (x, 0))
        x += g.get_width() + track
    return out


def text_img(s, size, color=INK, weight="x", track=0, shade=0.7):
    """文字の絵（下に、やわらかい影つき）。まわりに TEXT_PAD の余白がある。"""
    key = (s, size, color, weight, track, shade)
    img = _TXT.get(key)
    if img is None:
        if len(_TXT) > 1200:
            _TXT.clear()
        run = _run(s, size, color, weight, track)
        w, h = run.get_width() + 2 * TEXT_PAD, run.get_height() + 2 * TEXT_PAD
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        if shade:
            tmp = pygame.Surface((w, h), pygame.SRCALPHA)
            tmp.blit(_run(s, size, (0, 0, 0), weight, track), (TEXT_PAD, TEXT_PAD + max(2, size // 20)))
            soft = pygame.transform.smoothscale(pygame.transform.smoothscale(tmp, (max(1, w // 4), max(1, h // 4))), (w, h))
            soft.set_alpha(int(255 * shade))
            img.blit(soft, (0, 0))
            img.blit(soft, (0, 0))
        img.blit(run, (TEXT_PAD, TEXT_PAD))
        _TXT[key] = img
    return img


def text(surf, s, size, pos, color=INK, weight="x", align="center", track=0, shade=0.7, alpha=255):
    """文字を描く。pos は、align が center なら中心、left なら左端、right なら右端（高さは、どれも行のまん中）。幅を返す。"""
    img = text_img(s, size, color, weight, track, shade)
    w, h = img.get_size()
    x = pos[0] - (w / 2 if align == "center" else TEXT_PAD if align == "left" else w - TEXT_PAD)
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    surf.blit(img, (int(x), int(pos[1] - h / 2)))
    return w - 2 * TEXT_PAD


def digit_cell(size, weight="x"):
    """数字 1 桁ぶんの、ますの幅。"""
    f = font(size, weight)
    return int(max(f.size(ch)[0] for ch in "0123456789") * 0.94)


def center_y(size, baseline, weight="x"):
    """文字の下の線（ベースライン）を baseline にそろえたいときの、行のまん中の高さ。大きさの違う文字を 1 行に並べるのに使う。"""
    f = font(size, weight)
    return baseline - f.get_ascent() + f.get_height() / 2.0


def dot(surf, color, pos, r, width=0):
    """なめらかなふちの丸（width を付けると輪）。"""
    x, y, r = int(pos[0]), int(pos[1]), int(r)
    if width:
        pygame.draw.circle(surf, color, (x, y), r, width)
    else:
        pygame.gfxdraw.filled_circle(surf, x, y, r, color)
    pygame.gfxdraw.aacircle(surf, x, y, r, color)


def header(surf, cx, y, half, name, acc, col, value, caption, pips=None):
    """円の上の 1 行: 左に「その円の色の印 + 名前」、右に「数字 + 小さな説明」。pips = (済んだ数, いまの番号, 全部の数) を渡すと、
    数字の左に丸を並べる。y は、名前の大文字のまん中の高さ。half は、行の幅の半分。"""
    base = y + 19
    pygame.draw.rect(surf, acc, (cx - half, y - 21, 9, 42), border_radius=4)
    w = text(surf, caption, 26, (cx + half, center_y(26, base, "s")), color=MUTE, weight="s", align="right", track=2)
    nx = cx + half - w - 10
    number(surf, value, 78, (nx, center_y(78, base)), color=col)
    # 名前は、右の数字（3 桁ぶん）や丸に近づきすぎるなら、文字を小さくする
    room = nx - 3 * digit_cell(78) - (36 + 34 * pips[2] if pips else 44) - (cx - half + 24)
    size = next((s for s in (52, 46, 40) if text_img(name, s, col, "x", 2).get_width() - 2 * TEXT_PAD <= room), 40)
    text(surf, name, size, (cx - half + 24, center_y(size, y + 19 - (52 - size) * 0.18)), color=col, align="left", track=2)
    if pips:
        done, cur, total = pips
        px = nx - 3 * digit_cell(78) - 26
        for j in range(total - 1, -1, -1):
            if j < done:
                dot(surf, acc, (px, y), 11)
            else:
                dot(surf, acc if j == cur else (78, 84, 108), (px, y), 11, width=4)
            px -= 34


def number(surf, s, size, pos, color=INK, align="right", weight="x"):
    """数字を、1 桁ずつ同じ幅のますに入れて描く（数が変わっても、ほかの桁が左右に揺れない）。幅を返す。"""
    cell = digit_cell(size, weight)
    total = cell * len(s)
    x0 = pos[0] - (total if align == "right" else total / 2 if align == "center" else 0)
    for i, ch in enumerate(s):
        img = text_img(ch, size, color, weight)
        gw = img.get_width() - 2 * TEXT_PAD
        surf.blit(img, (int(x0 + i * cell + (cell - gw) / 2 - TEXT_PAD), int(pos[1] - img.get_height() / 2)))
    return total


# ---------------------------------------------------------------- 火花と、重ね絵
class Sparks:
    """短い火花。輪（波紋）に見えないよう、速さを大きくばらつかせて、すぐ減速して消える。
    乱数の使い方は engine.Particles.burst と同じ（1 個につき 4 回）。差し替えても、型の中の乱数の進み方は変わらない。"""

    def __init__(self):
        self.items = []

    def burst(self, rng, pos, color, n=6, speed=420.0, life=0.35, size=3.0):
        for _ in range(n):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(0.3, 1.0)
            lf = life * rng.uniform(0.6, 1.0)
            sz = size * rng.uniform(0.6, 1.2)
            s = speed * 1.7 * ((s - 0.3) / 0.7) ** 2.0 + speed * 0.12
            self.items.append([pos[0], pos[1], math.cos(a) * s, math.sin(a) * s, lf, lf, color, sz])

    def step(self, dt):
        k = math.exp(-5.0 * dt)
        for p in self.items:
            p[4] -= dt
            p[2] *= k
            p[3] *= k
            p[0] += p[2] * dt
            p[1] += p[3] * dt
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, surf):
        """やわらかく光る粒として描く（光として足し合わせるので、玉の上を通っても玉を暗くしない）。
        短い線で描くと、ギザギザのかけらに見えて安っぽかった（2026-12-31）。"""
        seq = []
        add = pygame.BLEND_RGB_ADD
        for x, y, vx, vy, life, mx, col, sz in self.items:
            k = life / mx
            rad = max(3, int(round(sz * (1.3 + 1.9 * k))))            # 消えぎわに、小さく暗くなる
            level = max(1, min(6, int(math.ceil(k * 6))))
            seq.append((_ember(col, rad, level), (x - rad - 0.5, y - rad - 0.5), None, add))
            if vx * vx + vy * vy > 160.0 ** 2:                        # 速いうちは、後ろに小さな尾を引く
                r2 = max(2, rad - 2)
                seq.append((_ember(col, r2, max(1, level - 2)), (x - vx * 0.016 - r2 - 0.5, y - vy * 0.016 - r2 - 0.5), None, add))
        if seq:
            surf.blits(seq)


_EMBERS = {}


def _ember(col, rad, level):
    """やわらかく光る粒の絵（黒地に、色の光と白い芯）。level: 1〜6（明るさ）。"""
    key = (col, rad, level)
    spr = _EMBERS.get(key)
    if spr is None:
        if len(_EMBERS) > 4000:
            _EMBERS.clear()
        n = 2 * rad + 1
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        d = np.hypot(xx - rad, yy - rad) / rad
        glow = np.exp(-(d * 2.3) ** 2) * (1 - _ss(0.8, 1.0, d))
        core = np.exp(-(d * 5.0) ** 2)
        rgb = (np.array(col, np.float32) * (0.95 * glow)[..., None] + 255.0 * (0.8 * core)[..., None]) * (level / 6.0)
        spr = pygame.Surface((n, n))
        px = pygame.surfarray.pixels3d(spr)
        px[:] = np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2)
        del px
        _EMBERS[key] = spr
    return spr


class Layer:
    """2 倍の大きさで描いて縮める、透明な重ね絵（線のギザギザを消す）。tint: 線の色（ふちが黒ずまないように、透明な所もこの色にしておく）。"""

    def __init__(self, size, tint=(0, 0, 0)):
        self.size, self.tint = size, tint
        self.big = pygame.Surface((2 * size, 2 * size), pygame.SRCALPHA)

    def clear(self):
        self.big.fill((self.tint[0], self.tint[1], self.tint[2], 0))

    def put(self, surf, topleft, alpha=255):
        small = pygame.transform.smoothscale(self.big, (self.size, self.size))
        if alpha < 255:
            small.set_alpha(alpha)
        surf.blit(small, topleft)


class Arena:
    """円 1 つぶんの絵の道具: 舞台、進み具合の線、重ね絵、火花、割れるときの絵、負けたときの暗さ。"""

    def __init__(self, C, R, pal, slot=0):
        self.C, self.R, self.pal, self.slot = (float(C[0]), float(C[1])), float(R), pal, slot
        self.accent = accent(pal)
        self.size = int(2 * (R + 40))
        self.org = (int(C[0] - self.size / 2), int(C[1] - self.size / 2))
        self.layer = Layer(self.size, tint=self.accent)
        self.sparks = Sparks()

    def to_layer(self, p):
        """画面の座標 → 重ね絵（2 倍）の座標。"""
        return ((p[0] - self.org[0]) * 2.0, (p[1] - self.org[1]) * 2.0)

    def draw_dish(self, surf, progress=0.0, marks=(), broke=None, hot=0.0):
        """舞台を描く。progress: 進み具合（0〜1。枠の溝を、上から時計回りに塗る）。marks: 溝に付ける区切り（0〜1）。
        broke: 円が割れてからの秒数（None なら割れていない）。割れたら、床は 0.25 秒で消え、枠は 14 個のかけらになって飛ぶ。
        hot: 0〜1。進み具合の線を白く光らせる（勝ちが決まった合図）。"""
        C, R = self.C, self.R
        d = dish(R)
        pos = (int(C[0] - d.get_width() / 2), int(C[1] - d.get_height() / 2))
        if broke is None:
            surf.blit(d, pos)
            r0, r1 = R + TRACK[0], R + TRACK[1]
            if progress > 0:
                a1 = -math.pi / 2 + math.tau * min(1.0, progress)
                arc(surf, mix(mix(self.accent, (255, 255, 255), 0.25), (255, 255, 255), 0.7 * hot), C, r0 - 1.5 * hot, r1 + 1.5 * hot, -math.pi / 2, a1)
            for m in marks:
                a = -math.pi / 2 + math.tau * m
                arc(surf, (150, 158, 184), C, r0 - 1.5, r1 + 1.5, a - 0.006, a + 0.006)
            return
        if broke < 0.25:
            ghost = d.copy()
            ghost.set_alpha(int(255 * (1 - broke / 0.25)))
            surf.blit(ghost, pos)
        if broke < 0.7:
            k = 1 - broke / 0.7
            col = mix((10, 12, 22), (150, 160, 190), k)
            n = 14
            for i in range(n):
                a = (i + 0.5) * math.tau / n
                sp = 620.0 + 260.0 * math.sin(i * 2.4)
                off = sp * broke * (1.0 - 0.45 * broke)
                cc = (C[0] + math.cos(a) * off, C[1] + math.sin(a) * off)
                spin = 1.3 * math.sin(i * 1.7) * broke
                arc(surf, col, cc, R + BEZEL_IN, R + BEZEL_OUT, a - 0.19 + spin, a + 0.19 + spin)

    def dim(self, surf, k):
        """負けた円を暗くする（k: 0〜1）。"""
        if k > 0:
            s = _disc(self.R + BEZEL_OUT + 2, int(165 * min(1.0, k)))
            surf.blit(s, (self.C[0] - s.get_width() / 2, self.C[1] - s.get_height() / 2))
