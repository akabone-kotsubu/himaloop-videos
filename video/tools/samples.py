#!/usr/bin/env python3
"""samples.py — 見本を「確認ページ」に並べるための下ごしらえ

持ち主は見本をスマホで見る。会話に動画を 1 本ずつ貼ると、どれが何で、どれに返事をしたかが分からなくなる
（2026-12-06 の指摘「見本を効率的（システム的）に確認できるようにして欲しい」）。
そこで、見本は 1 枚の確認ページ（HANDOVER.md に場所がある）に並べ、持ち主はそこで動画を見て
「合格・直してほしい・保留」を押す。この道具は、そのページへ載せる材料を作る。

  python video/tools/samples.py 出力フォルダ 動画.mp4 [動画.mp4 ...]
      本番の動画（make.py が作った mp4。同じ場所の .json も読む）から、次の 3 つを作る:
        ・軽い動画（720×1280。1 本 20MB 以下でないとページへ載せられない）
        ・止め絵（再生する前に見える 1 コマ）
        ・rows/型-シード.json … ページへ入れる 1 本ぶんの記録（型・シード・出る日・長さ・結果・機械の点検・前回の動画）
      並べた順が、ページでの順になる。

  python video/tools/samples.py 出力フォルダ --urls 対応表.txt
      軽い動画と止め絵をページへ上げたあと、「ファイル名 URL」を 1 行ずつ書いた対応表を渡すと、
      rows/ の記録に URL を書き込む。

  --round 2026-12-06   どの回の見本か（省略すると今日。日本時間）
  --tag 文字           札（省略すると、出る日が決まっていれば「12/15 朝に出る」、なければ「別の組の例」）
  --first 11           並び順の最初の番号（同じ回に、あとから足すとき。0 以下にすると先頭に出る）
  --version 2          直した版を足すとき。記録の名前が「型-シード-v2」になり、前の版と返事を上書きしない。
                       前の版は、ページの記録に hidden: true を足して隠す。rows/ の "fixed" に「前回の指摘 → 直したところ」を書く
  --label end-short    同じ型・同じシードで、作り方の違う見本を並べて比べてもらうとき。記録の名前が「型-シード-end-short」になる

rows/ の "what"（前回との違い・見てほしい点）は、機械では書けない。作った人が書き足してから、ページへ入れる。
手順の全体は video/QUALITY.md の「見本を持ち主に見せる」。
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import next_post       # noqa: E402
import review          # noqa: E402

LIMIT_MB = 20          # ページに載せられる 1 本の大きさ（これを超えたら、画質を下げて作り直す）


def _ffmpeg(args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("ffmpeg が失敗した: " + r.stderr.strip()[-400:])


def light_copy(src, dst):
    """720×1280 の軽い動画を作る。大きすぎたら画質を 1 段ずつ下げる。"""
    for crf in (30, 33, 36):
        _ffmpeg(["-i", src, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                 "-maxrate", "2400k", "-bufsize", "4800k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
                 "-movflags", "+faststart", dst])
        if os.path.getsize(dst) <= (LIMIT_MB - 1) * 2 ** 20:
            return
    raise SystemExit(f"{dst}: 画質を下げても {LIMIT_MB}MB を超える")


def slot_text(kind, seed):
    """その型とシードが、これから出る回なら「12/15 朝」。そうでなければ空。"""
    for name, s, day in next_post.upcoming(80):
        if name == kind and s == seed:
            return f"{day.month}/{day.day} " + (next_post.slot_name(seed) if next_post.is_noon_seed(seed)
                                                else ("夜" if seed % 10 else "朝"))
    return ""


def previous_post(kind):
    """同じ型の、いちばん新しい投稿（見比べる相手）。"""
    with open(next_post.POSTS, "r", encoding="utf-8") as f:
        posts = [p for p in json.load(f) if p.get("type") == kind and p.get("youtube_url")]
    if not posts:
        return "", ""
    p = max(posts, key=lambda x: x.get("posted_at", ""))
    when = datetime.fromisoformat(p["posted_at"]).astimezone(next_post.JST)
    return p["youtube_url"], f"{when.month}/{when.day}"


def build(out, files, round_id, tag, first=1, version=1, label=""):
    os.makedirs(os.path.join(out, "rows"), exist_ok=True)
    for order, src in enumerate(files, first):
        meta_path = os.path.splitext(src)[0] + ".json"
        meta = {}
        if os.path.exists(meta_path):
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
        stem = os.path.splitext(os.path.basename(src))[0]
        kind = meta.get("type") or stem.rsplit("_", 1)[0]
        seed = int(meta.get("seed") or stem.rsplit("_", 1)[1])
        doc_id = f"{kind}-{seed}" + (f"-{label}" if label else "") + (f"-v{version}" if version > 1 else "")
        light_copy(src, os.path.join(out, doc_id + ".mp4"))
        r = review.review(src)
        _ffmpeg(["-ss", f"{r['duration'] * 0.55:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=540:960",
                 "-q:v", "4", os.path.join(out, doc_id + ".jpg")])
        slot = slot_text(kind, seed)
        prev_url, prev_date = previous_post(kind)
        row = {
            "round": round_id, "order": order, "type": kind, "seed": seed,
            "title": meta.get("title_ja") or meta.get("title") or kind,
            "slot": slot, "tag": tag or (f"{slot}に出る" if slot else "別の組の例"),
            "what": "", "fixed": "",
            "secs": round(float(meta.get("duration") or r["duration"]), 1),
            "result": meta.get("result", ""),
            "check": "注意なし" if not r["warn"] else " / ".join(r["warn"]),
            "prev_url": prev_url, "prev_date": prev_date,
            "video": doc_id + ".mp4", "poster": doc_id + ".jpg",
        }
        with open(os.path.join(out, "rows", doc_id + ".json"), "w", encoding="utf-8") as f:
            json.dump(row, f, ensure_ascii=False, indent=1)
        mb = os.path.getsize(os.path.join(out, doc_id + ".mp4")) / 2 ** 20
        print(f"{order:2}  {doc_id:22} {row['secs']:5.1f} 秒  {mb:4.1f}MB  {row['tag']:12} 点検: {row['check']}", flush=True)
    print(f"できた: {out}（軽い動画・止め絵・rows/）。rows/ の what を書き足してから、ページへ入れる")


def set_urls(out, table):
    urls = {}
    with open(table, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                urls[os.path.basename(parts[0])] = parts[1]
    rows = os.path.join(out, "rows")
    missing = []
    for name in sorted(os.listdir(rows)):
        path = os.path.join(rows, name)
        with open(path, "r", encoding="utf-8") as f:
            row = json.load(f)
        for key in ("video", "poster"):
            if row[key] in urls:
                row[key] = urls[row[key]]
            elif not row[key].startswith(("/", "https://")):
                missing.append(row[key])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(row, f, ensure_ascii=False, indent=1)
    if missing:
        print("URL がまだ無いもの: " + ", ".join(missing))
        return 1
    print("rows/ に URL を書き込んだ")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--urls", default=None)
    ap.add_argument("--round", default=datetime.now(next_post.JST).strftime("%Y-%m-%d"))
    ap.add_argument("--tag", default="")
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    if a.urls:
        return set_urls(a.out, a.urls)
    if not a.files:
        ap.error("動画を 1 本以上")
    build(a.out, a.files, a.round, a.tag, a.first, a.version, a.label)
    return 0


if __name__ == "__main__":
    sys.exit(main())
