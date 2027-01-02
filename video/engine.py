"""engine.py — 物理シミュレーション動画の共通部品（描画・音・書き出し）

縦 1080x1920 / 60fps の動画を pygame で 1 コマずつ描き、ffmpeg に流し込んで mp4 にします。
音はすべてこのファイル内で合成するので、外部の音源・素材は使いません。
物理は常に 240Hz で進めるため、プレビュー(30fps)でも本番(60fps)でも同じ展開になります。
"""

import colorsys
import math
import os
import random
import subprocess
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np          # noqa: E402
import pygame               # noqa: E402
from pygame import gfxdraw  # noqa: E402

W, H = 1080, 1920
SR = 44100
PHYS_HZ = 240
CX, CY = W // 2, 930        # 画面下はアプリのUIに隠れるので、中心を少し上に置く

# ---- 終わり方（2026-12-13 から、持ち主の指示で投稿に入れて様子を見ている。経緯は video/FEEDBACK.md）
# 「結果が出たあとの 2〜3 秒で人がいちばん離れる」（docs/stats/retention.md）への手当て。
# 効くのは、Video.hold と Video.cta を呼んでいる型だけ: bomb・gear・gear2。ほかの型は 1 コマも変わらない。
# 2026-12-24: コメントを促す文字（END_CTA）はやめた（持ち主の了承）。文字ありの 4 本・約 32,900 回でコメントが 0 件だった。
#   「終わりを 1 秒短く」（END_TRIM）は残してある。文字を出して作るとき: 環境変数 HIMALOOP_END_CTA=1 を付ける。
# 前の形（短くしない・文字なし）で作るとき: 環境変数 HIMALOOP_END_TRIM=0 を付ける。
# 短くするのもやめるとき: END_TRIM の既定を "0" にして、smoke.py --update。
END_TRIM = float(os.environ.get("HIMALOOP_END_TRIM", "1.0") or 0)   # 結果が出たあとの時間を、この秒数だけ短くする
END_CTA = os.environ.get("HIMALOOP_END_CTA", "0") == "1"            # 終わりの場面に、コメントを促す文字を重ねる（既定は出さない）

# ---- 出だしの見直し（2026-12-13。持ち主の指示「出だしの見直し…も実施して」。経緯は video/FEEDBACK.md）
# 最初の 4 分の 1 で人が大きく減る型（docs/stats/retention.md）の出だしを、型ごとに直す。順番待ちの中身が変わるので、
# 持ち主が見本に「合格」を出した型だけを OPEN_ON に入れる。それまでは、環境変数で名前を挙げた型だけ新しい出だしになる:
#   HIMALOOP_NEW_OPEN=merge,hammer   （見本を作るとき。all で全部）
#   merge … 2026-12-13 に合格（確認ページの「② 新しい出だし」）。12/18 朝の回から
#   colorwar … 2026-12-14 に合格（「① 今の出だし」も合格。見本に書いたとおり、新しいほうにした）。12/23 夜の回から
#   bricks … 2026-12-14。見本は保留「様子見で投稿しても良い」→ 会話で聞いて「新しい出だしで出そう」。12/28 夜の回から
#   hammer・rps2 … 2026-12-14 の返事では、新しい出だしは保留（合格ではない）。入れない
OPEN_ON = {"merge", "colorwar", "bricks"}
_OPEN_TRY = {s.strip() for s in os.environ.get("HIMALOOP_NEW_OPEN", "").split(",") if s.strip()}


def new_open(name):
    """この型を、見直した出だしで作るか。"""
    return name in OPEN_ON or name in _OPEN_TRY or "all" in _OPEN_TRY


# ---------------------------------------------------------------- colors
class Rng(random.Random):
    """シードを覚えている乱数。出てくる数は random.Random(seed) とまったく同じ。
    型の側が「何周目の動画か」を知るために使う（variants.py）。"""

    def __init__(self, seed=None):
        super().__init__(seed)
        self.seed_value = seed


def hsv(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return int(r * 255), int(g * 255), int(b * 255)


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def midi_hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


PENTA = [0, 2, 4, 7, 9]


def penta(i, base=60):
    """ペンタトニック音階の i 番目（どう鳴らしても濁らない）。"""
    return base + 12 * (i // 5) + PENTA[i % 5]


# ---------------------------------------------------------------- audio
def _env(n, attack=0.004):
    a = max(1, int(attack * SR))
    e = np.ones(n, dtype=np.float32)
    e[:a] = np.linspace(0, 1, a, dtype=np.float32)
    return e


def synth_pluck(freq):
    n = int(0.9 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    w = (np.sin(2 * np.pi * freq * t) * np.exp(-5.0 * t)
         + 0.5 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-9.0 * t)
         + 0.22 * np.sin(2 * np.pi * 4 * freq * t) * np.exp(-16.0 * t))
    return (w * _env(n)).astype(np.float32) / 1.4


def synth_piano(freq):
    n = int(1.6 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    w = np.zeros(n, dtype=np.float32)
    for k, amp in enumerate([1.0, 0.55, 0.3, 0.18, 0.1, 0.06], start=1):
        w += amp * np.sin(2 * np.pi * freq * k * t * (1 + 0.0004 * k * k)) * np.exp(-(2.2 + 0.9 * k) * t)
    return (w * _env(n, 0.003)).astype(np.float32) / 1.9


def synth_marimba(freq):
    """木琴のような丸い音（倍音は 1 : 4 : 10）。跳ねる音を続けて鳴らしても耳に刺さらない。"""
    n = int(1.0 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    w = (np.sin(2 * np.pi * freq * t) * np.exp(-4.2 * t)
         + 0.22 * np.sin(2 * np.pi * 4 * freq * t) * np.exp(-15.0 * t)
         + 0.06 * np.sin(2 * np.pi * 10 * freq * t) * np.exp(-34.0 * t))
    return (w * _env(n, 0.006)).astype(np.float32) / 1.25


# 跳ねる音に使う分散和音（C → G → Am → F）。でたらめな高さで鳴らすより、曲の伴奏のように聞こえる。
ARP_PROG = [[60, 64, 67, 72, 76], [55, 59, 62, 67, 71], [57, 60, 64, 69, 72], [53, 57, 60, 65, 69]]
ARP_PAT = [0, 1, 2, 3, 4, 3, 2, 1]


def synth_glock(freq):
    """鉄琴の澄んだ音（倍音は 1 : 2.76 : 5.4。金属の棒の鳴り方）。"""
    n = int(1.5 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    w = (np.sin(2 * np.pi * freq * t) * np.exp(-3.2 * t)
         + 0.42 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-7.0 * t)
         + 0.16 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-14.0 * t))
    return (w * _env(n, 0.002)).astype(np.float32) / 1.5


def synth_wood(freq):
    """木のコースに玉が当たる「コツッ」という短い音。"""
    n = int(0.12 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(int(freq))
    noise = rng.standard_normal(n).astype(np.float32) * np.exp(-220 * t) * 0.25
    w = (np.sin(2 * np.pi * freq * t) * np.exp(-55 * t)
         + 0.45 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-90 * t) + noise)
    return (w * _env(n, 0.001)).astype(np.float32) / 1.4


def synth_thud(freq):
    n = int(0.22 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = freq * (0.45 + 0.55 * np.exp(-28 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    rng = np.random.default_rng(int(freq))
    noise = rng.standard_normal(n).astype(np.float32) * np.exp(-90 * t) * 0.35
    return ((np.sin(phase) * np.exp(-16 * t) + noise) * _env(n, 0.002)).astype(np.float32)


def synth_pop(freq):
    n = int(0.16 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = freq * (1 + 1.2 * np.minimum(t / 0.05, 1.0))
    phase = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(phase) * np.exp(-26 * t) * _env(n, 0.002)).astype(np.float32)


def synth_click(freq):
    n = int(0.07 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    return (np.sin(2 * np.pi * freq * t) * np.exp(-70 * t) * _env(n, 0.001)).astype(np.float32)


def synth_slice(freq):
    """刃が通る「シュッ」という音（高さが上がっていく、息のような雑音）。"""
    n = int(0.24 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = freq * (1 + 2.2 * t / 0.24)
    phase = 2 * np.pi * np.cumsum(f) / SR
    rng = np.random.default_rng(int(freq))
    noise = rng.standard_normal(n).astype(np.float32)
    w = (0.35 * np.sin(phase) + 0.65 * noise * np.sin(phase)) * np.sin(np.pi * t / 0.24) ** 2
    return (w * 0.8).astype(np.float32)


SYNTH = {"slice": synth_slice, "pluck": synth_pluck, "marimba": synth_marimba, "glock": synth_glock, "wood": synth_wood, "piano": synth_piano, "thud": synth_thud, "pop": synth_pop, "click": synth_click}


class Audio:
    def __init__(self):
        self.events = []      # (時刻, 種類, 周波数, 音量, 長さ)
        self._last = {}

    def play(self, t, freq, vol=0.5, kind="pluck", channel=None, min_gap=0.0, dur=None):
        """channel を指定すると、そのチャンネルで min_gap 秒以内の連打を間引く。
        dur を指定すると、その秒数のあと音をすばやく消す（旋律で前の音が残って濁らないように）。"""
        if channel is not None:
            if t - self._last.get(channel, -99.0) < min_gap:
                return False
            self._last[channel] = t
        self.events.append((float(t), kind, float(freq), float(vol), dur))
        return True

    def note(self, t, midi, vol=0.5, kind="pluck", **kw):
        return self.play(t, midi_hz(midi), vol, kind, **kw)

    def render(self, duration):
        n = int((duration + 2.0) * SR)
        buf = np.zeros(n, dtype=np.float32)
        cache = {}
        for t, kind, freq, vol, dur in self.events:
            key = (kind, round(freq, 1))
            if key not in cache:
                cache[key] = SYNTH[kind](freq)
            wv = cache[key]
            if dur is not None and int(dur * SR) < len(wv):
                k = int(dur * SR)
                wv = wv.copy()
                wv[k:] *= np.exp(-np.arange(len(wv) - k, dtype=np.float32) / (0.07 * SR))
            i = int(t * SR)
            if i >= n or i < 0:
                continue
            j = min(n, i + len(wv))
            buf[i:j] += wv[: j - i] * vol
        buf = buf[: int(duration * SR)]
        ref = float(np.percentile(np.abs(buf), 99.9)) if len(buf) else 0.0
        if ref > 1e-6:
            buf = np.tanh(buf * (0.9 / ref)) * 0.85     # 重なりすぎた部分だけやわらかく潰す
        return buf


# ---------------------------------------------------------------- 音の大きさをそろえる
# 2027-01-02、持ち主の指示「適正な音量を検討して揃える」。調べた中身と決め方は video/KNOWHOW.md の §8。
# それまでは「いちばん大きい山の高さ」だけをそろえていたので、音の詰まり方によって、聞こえる大きさが型ごとに違った
# （新しい 10 本で −20.4〜−14.7 LUFS、まん中 −17.7）。ここで「全体の聞こえる大きさ」を LOUD_TARGET にそろえる。
#   −14 LUFS にした理由: YouTube は −14 あたりを基準に、大きい動画を下げる（小さい動画は上げない）と広く測られている。
#   −14 より小さいと、ほかの動画より小さく聞こえたままになる。−14 より大きくしても下げられるだけで、山を強く潰すぶん音が荒れる。
#   公式に公表された数字はない（TikTok も同じ）。山の上限は −2.5 dB。圧縮（AAC）のあとで測ると、山が最大 1.1 dB 伸びた
#   （28 型を測って、いちばん伸びたのは weapon）。広く使われている目安「圧縮のあとの山は −1 dB まで」に収まるよう、余裕を取ってある。
# 音の中身（どの音がいつ鳴るか）は変えない。全体を同じ倍率で上げ下げし、上限を超える山だけを短い時間おさえる。
# 前の形で作るとき（聞き比べ用）: 環境変数 HIMALOOP_LOUD=0
LOUD_TARGET = float(os.environ.get("HIMALOOP_LOUD", "-14") or 0)    # 全体の大きさ（LUFS）。0 なら、そろえない
LOUD_CEIL = 10 ** (-2.5 / 20)                                       # 山の上限（1.0 が、記録できるいちばん大きい値）
LOUD_MAX_GAIN = 12.0                                                # 上げる幅の上限（dB）。ほとんど音のない回を、むりに上げない


def _k_weight(x):
    """人の耳の感じ方に合わせた重み（高い音を少し持ち上げ、ごく低い音を切る）をかけた波形。ITU-R BS.1770 の決まり。"""
    n = len(x)
    m = n + SR                                      # 後ろに 1 秒の無音を足して計算する（終わりの音が頭へ回りこまないように）
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(m))

    def biquad(b, a):
        return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)

    k = math.tan(math.pi * 1681.974450955533 / SR)          # 高い音の持ち上げ（約 +4 dB）
    vh, q = 10 ** (3.999843853973347 / 20), 0.7071752369554196
    vb = vh ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = biquad([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
                   [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    k = math.tan(math.pi * 38.13547087602444 / SR)           # ごく低い音を切る
    q = 0.5003270373238773
    a0 = 1 + k / q + k * k
    high = biquad([1.0, -2.0, 1.0], [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    return np.fft.irfft(np.fft.rfft(x, m) * shelf * high, m)[:n]


def loudness(x, channels=2):
    """全体の聞こえる大きさ（LUFS）。測り方は ITU-R BS.1770（0.4 秒ずつ測り、静かすぎる所は数えない）。
    同じ波形を左右から出すので channels=2。音がほとんどなければ None。"""
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    if len(x) < blk:
        return None
    y = _k_weight(np.asarray(x, dtype=np.float64))
    c = np.concatenate(([0.0], np.cumsum(y * y)))
    starts = np.arange(0, len(y) - blk + 1, hop)
    power = (c[starts + blk] - c[starts]) / blk * channels
    level = -0.691 + 10 * np.log10(np.maximum(power, 1e-12))
    keep = level > -70.0
    if not keep.any():
        return None
    keep &= level > -0.691 + 10 * math.log10(float(power[keep].mean())) - 10.0
    if not keep.any():
        return None
    return -0.691 + 10 * math.log10(float(power[keep].mean()))


def _limit(x, ceil):
    """上限を超える山だけを、その前後 12 ミリ秒ずつをかけて、なめらかにおさえる（ほかの所は 1 つも変えない）。
    幅が短いと、低い音（80 ヘルツの「ドン」は 1 往復が 12.5 ミリ秒）の 1 往復ごとに倍率が揺れて、音が濁る。"""
    need = np.minimum(1.0, ceil / np.maximum(np.abs(x), 1e-9))
    if float(need.min()) >= 1.0:
        return x
    n, w = len(x), int(0.012 * SR)
    k = 2 * w + 1
    pad = np.concatenate((np.ones(w), need, np.ones(w + k)))
    pad = np.concatenate((pad, np.ones(-len(pad) % k))).reshape(-1, k)
    fwd = np.minimum.accumulate(pad, axis=1).ravel()
    bwd = np.minimum.accumulate(pad[:, ::-1], axis=1)[:, ::-1].ravel()
    low = np.minimum(bwd[:n], fwd[k - 1:k - 1 + n])         # 前後 12 ミリ秒の中で、いちばん強くおさえる倍率
    c = np.concatenate(([0.0], np.cumsum(np.concatenate((np.full(w, low[0]), low, np.full(w, low[-1]))))))
    return x * np.minimum(1.0, (c[k:k + n] - c[:n]) / k)    # その倍率を、同じ幅でならす（急に変えると、音が割れる）


def level_audio(buf):
    """全体の聞こえる大きさを LOUD_TARGET にそろえた波形を返す。山をおさえると少し小さくなるので、測り直して合わせる。"""
    if not LOUD_TARGET or not len(buf):
        return buf
    x, total = np.asarray(buf, dtype=np.float64), 0.0
    for _ in range(4):
        now = loudness(x)
        if now is None:
            break
        step = min(LOUD_TARGET - now, LOUD_MAX_GAIN - total)
        if abs(step) < 0.05:
            break
        total += step
        x = _limit(x * 10 ** (step / 20), LOUD_CEIL)
    return x.astype(np.float32)


# ---------------------------------------------------------------- video
class Video:
    def __init__(self, out_path, fps=60, preview=False, dry=False):
        self.out_path = out_path
        self.fps = fps
        self.sub = PHYS_HZ // fps          # 1 コマあたりの物理ステップ数
        self.dt = 1.0 / PHYS_HZ
        self.dry = dry                     # True: 物理だけ回して長さを測る（描画・書き出しなし）
        self.frames = 0
        self.cut = 0.0                     # 終わりを短くした秒数（hold を呼んだ型だけ。0 なら短くしていない）
        self.audio = Audio()
        self.proc = None
        if dry:
            return
        pygame.font.init()
        self.surf = pygame.Surface((W, H))
        self.trail = pygame.Surface((W, H))
        self.trail.fill((0, 0, 0))
        self._fonts = {}
        self._tmp_video = out_path + ".v.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an"]
        if preview:
            cmd += ["-vf", "scale=540:960", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17"]
        cmd += ["-pix_fmt", "yuv420p", self._tmp_video]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    @property
    def t(self):
        return self.frames / self.fps

    # ---- 終わり方（上の END_TRIM・END_CTA）
    def hold(self, secs):
        """結果が出てから動画を終えるまでの秒数。END_TRIM のぶん短くする（1.2 秒より短くはしない）。"""
        if END_TRIM <= 0:
            return secs
        out = max(1.2, secs - END_TRIM)
        self.cut = secs - out
        return out

    def cta(self, since, line, y, sub="Comment your idea  -  like & subscribe for more"):
        """終わりの場面に重ねる、コメントを促す 2 行。since: 出しはじめた時刻（None なら出さない）、y: 1 行目の高さ。
        動画の長さは変えない。0.35 秒かけて、少し下から浮かび上がる。吹き出しのしるしを 1 行目の左に付ける。"""
        if self.dry or not END_CTA or since is None or self.t < since:
            return
        k = min(1.0, (self.t - since) / 0.35)
        k = 1 - (1 - k) ** 2
        layer = pygame.Surface((W, 150), pygame.SRCALPHA)
        f = self.font(64)
        tw = f.size(line)[0]
        bw, bh, gap = 58, 44, 20                      # 吹き出しの大きさと、文字とのすき間
        x0 = (W - (bw + gap + tw)) // 2
        pygame.draw.rect(layer, (0, 0, 0), (x0 - 4, 44 - bh // 2 - 4, bw + 8, bh + 8), border_radius=16)
        pygame.draw.polygon(layer, (0, 0, 0), [(x0 + 6, 44 + bh // 2 - 8), (x0 + 34, 44 + bh // 2 - 8), (x0 + 6, 44 + bh // 2 + 22)])
        pygame.draw.rect(layer, (255, 214, 92), (x0, 44 - bh // 2, bw, bh), border_radius=13)
        pygame.draw.polygon(layer, (255, 214, 92), [(x0 + 12, 44 + bh // 2 - 4), (x0 + 30, 44 + bh // 2 - 4), (x0 + 11, 44 + bh // 2 + 14)])
        for i in range(3):
            pygame.draw.circle(layer, (40, 34, 12), (x0 + 15 + i * 14, 44), 4)
        self.text(line, 64, (x0 + bw + gap + tw // 2, 46), outline=4, target=layer)
        self.text(sub, 40, (W // 2, 108), color=(200, 205, 220), outline=3, target=layer)
        layer.set_alpha(int(255 * k))
        self.surf.blit(layer, (0, int(y - 46 + 18 * (1 - k))))

    # ---- frame lifecycle
    def begin(self, bg=(0, 0, 0), fade=None):
        """1 コマの描き始め。fade を指定すると残像レイヤーを薄めてから背景に重ねる。"""
        if self.dry:
            return
        self.surf.fill(bg)
        if fade is not None:
            k = int(255 * fade)
            self.trail.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            # 掛け算だけだと暗い色が 0 まで下がりきらず、通った跡がうっすら残り続ける。少し引いて完全に消す
            self.trail.fill((3, 3, 3), special_flags=pygame.BLEND_RGB_SUB)
            self.surf.blit(self.trail, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def end(self, glow=0.5):
        """1 コマを書き出す。glow は光のにじみの強さ（0 でなし）。"""
        self.frames += 1
        if self.dry:
            return
        out = self.surf
        if glow > 0:
            small = pygame.transform.smoothscale(self.surf, (W // 8, H // 8))
            small = pygame.transform.smoothscale(small, (W // 16, H // 16))
            blur = pygame.transform.smoothscale(small, (W, H))
            k = int(255 * glow)
            blur.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            out = self.surf.copy()
            out.blit(blur, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.proc.stdin.write(pygame.image.tobytes(out, "RGB"))

    def finish(self):
        duration = self.frames / self.fps
        if self.dry:
            return duration
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError("ffmpeg (video) failed")
        buf = self.audio.render(duration)
        if self.cut > 0:                    # 終わりを短くした型は、余韻の途中で切れる。最後の 0.2 秒でなめらかに消す
            k = min(len(buf), int(0.2 * SR))
            buf[len(buf) - k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)
        pcm = (level_audio(buf) * 32767).astype(np.int16)
        if LOUD_TARGET:                     # 左右に同じ波形を書く（1 本だけ渡すと、ffmpeg が左右へ分けるときに 3 dB 下げる）
            pcm = np.repeat(pcm[:, None], 2, axis=1)
        wav_path = self.out_path + ".a.wav"
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(2 if LOUD_TARGET else 1)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", self._tmp_video, "-i", wav_path,
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest",
                        "-movflags", "+faststart", self.out_path], check=True)
        os.remove(self._tmp_video)
        os.remove(wav_path)
        return duration

    # ---- drawing helpers (dry のときは何もしない)
    def font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(None, size)
        return self._fonts[size]

    def text(self, s, size, center, color=(255, 255, 255), outline=4, target=None, alpha=255):
        """白文字＋黒フチの字幕。"""
        if self.dry:
            return
        target = target or self.surf
        f = self.font(size)
        img = f.render(s, True, color)
        rect = img.get_rect(center=(int(center[0]), int(center[1])))
        if outline:
            dark = f.render(s, True, (0, 0, 0))
            for dx in (-outline, 0, outline):
                for dy in (-outline, 0, outline):
                    if dx or dy:
                        target.blit(dark, rect.move(dx, dy))
        if alpha < 255:
            img.set_alpha(alpha)
        target.blit(img, rect)

    def circle(self, color, pos, r, target=None, outline=None, width=0):
        if self.dry:
            return
        target = target or self.surf
        x, y, r = int(pos[0]), int(pos[1]), int(r)
        if r < 1 or x < -r - 50 or x > W + r + 50 or y < -r - 50 or y > H + r + 50:
            return
        if width:                       # 輪郭だけ
            pygame.draw.circle(target, color, (x, y), r, width)
            gfxdraw.aacircle(target, x, y, r, color)
            return
        gfxdraw.filled_circle(target, x, y, r, color)
        gfxdraw.aacircle(target, x, y, r, color)
        if outline:
            gfxdraw.aacircle(target, x, y, r, outline)
            if r > 3:
                gfxdraw.aacircle(target, x, y, r - 1, outline)

    def arc_band(self, color, center, r_in, r_out, a0, a1, target=None):
        """a0→a1（ラジアン）の太い円弧。すき間のあるリングに使う。"""
        if self.dry:
            return
        target = target or self.surf
        steps = max(6, int(abs(a1 - a0) * r_out / 10))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((center[0] + math.cos(a) * r_out, center[1] + math.sin(a) * r_out))
        for i in range(steps, -1, -1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((center[0] + math.cos(a) * r_in, center[1] + math.sin(a) * r_in))
        gfxdraw.filled_polygon(target, pts, color)
        gfxdraw.aapolygon(target, pts, color)

    def line(self, color, p1, p2, width=1, target=None):
        if self.dry:
            return
        target = target or self.surf
        if width <= 1:
            pygame.draw.aaline(target, color, p1, p2)
        else:
            pygame.draw.line(target, color, p1, p2, width)


# ---------------------------------------------------------------- particles
class Particles:
    def __init__(self):
        self.items = []     # [x, y, vx, vy, life, max_life, color, size]

    def burst(self, rng, pos, color, n=14, speed=420, life=0.6, size=5, gravity=True):
        for _ in range(n):
            a = rng.uniform(0, math.tau)
            s = rng.uniform(0.3, 1.0) * speed
            self.items.append([pos[0], pos[1], math.cos(a) * s, math.sin(a) * s,
                               life * rng.uniform(0.6, 1.0), life, color, size * rng.uniform(0.6, 1.2), gravity])

    def step(self, dt):
        alive = []
        for p in self.items:
            p[4] -= dt
            if p[4] <= 0:
                continue
            if p[8]:
                p[3] += 900 * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            alive.append(p)
        self.items = alive

    def draw(self, v, target=None, offset=(0, 0)):
        if v.dry:
            return
        for p in self.items:
            k = p[4] / p[5]
            v.circle(mix((0, 0, 0), p[6], k), (p[0] - offset[0], p[1] - offset[1]), max(1, p[7] * k), target=target)


def wrap_angle(a):
    return (a + math.pi) % math.tau - math.pi
