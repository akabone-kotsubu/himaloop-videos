#!/usr/bin/env python3
"""prepare.py — 投稿する動画を、先に GitHub 側で作っておく（作り置き）

なぜ: 同じ「型 + シード」でも、作る機械が違うと玉の動きが少し変わる型がある。持ち主に見てもらう見本を
作業用の PC で作り、投稿のときに GitHub の機械で作り直していたので、見てもらった動画と投稿される動画が別物だった
（勝者や玉の数が違うことがある）。そこで、これから出る回を先に GitHub 側で作って置いておき、
投稿のときは、その動画そのものを上げる。見本も、その置いてある動画から作る
（2026-12-13、持ち主の指示「見てもらった動画と、投稿される動画をそろえる…を実施して」）。

置き場: このリポジトリの Releases の「prepared」。1 回ぶんが 2 つのファイル:
    型_シード.tar   動画（mp4）と、投稿用の文面（txt・json）をまとめた物
    型_シード.json  札（いつ・どのコードで作ったか、長さ、結果、関門の結果、ファイルの指紋）
  「シード」は、その回に割り当てられたシード（next_post.py が出す数）。関門に当たって作り直した回は、
  中の動画の名前（実際に使ったシード）が違う。札の used_seed に書いてある。

  python video/tools/prepare.py --plan              これから出る回と、作り置きの状態を一覧にする
  python video/tools/prepare.py --make              足りない回・古くなった回を作って、置き場へ上げる。出終わった回は消す
  python video/tools/prepare.py --make --redo gear2,merge    その型は、状態にかかわらず作り直す（all で全部）
  python video/tools/prepare.py --fetch 型 シード --out フォルダ
        投稿のとき（post-video.yml）。使える作り置きがあればフォルダへ出して終了コード 0。なければ 1（その場で作る）
  python video/tools/prepare.py --get 型 シード --out フォルダ
        手元で見本を作るとき。状態にかかわらず取り出す

作り置きが「使える」とは:
  ・今のコードで作った物（その型が読み込むファイル・共通の部品・素材の指紋が、作ったときと同じ）。
    直しを main に入れると、関係する回は自動で作り直される（prepare-videos.yml が push で動く）。
  ・または、持ち主が見て合格を出した物（video/approved.txt に、ファイルの指紋が書いてある）。
    こちらは、あとでコードが変わっても作り直さず、合格した動画そのものを投稿する。
    合格のあとでその型を直したら、approved.txt の行を消すか --redo で作り直す（古い形のまま出てしまうため）。
  使えないときは、今までどおり投稿のときに作る。作り置きの仕組みが止まっても、投稿は止まらない。

確かめるとき（GitHub に触らずに動かす）: 環境変数 HIMALOOP_PREPARE_DIR にフォルダを指定すると、そこを置き場に使う。
"""

import argparse
import ast
import fnmatch
import glob
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.dirname(HERE)
sys.path.insert(0, VIDEO)

import next_post       # noqa: E402

RELEASE = "prepared"
APPROVED = os.path.join(VIDEO, "approved.txt")
COUNT = 16                  # 何回先まで作っておくか（1 日 2 回なので、16 回 = 8 日ぶん。持ち主の指示、2026-12-13。それまでは 8 回）
KEEP_HOURS = 6              # 出終わった回の作り置きを、投稿の時刻から何時間残すか（投稿の最中に消さないため）
# どの型の動画にも関わるファイル。変わったら、全部の回を作り直す
COMMON = ["make.py", "engine.py", "registry.py", "variants.py", "next_post.py", "requirements.txt"]


# ---------------------------------------------------------------- コードの指紋
def _module_of(name):
    """その型を作る関数が入っているファイル（registry.py を、読み込まずに文字として調べる。
    読み込むと pygame などが要り、作る物があるかを見るだけの時に重い）。分からなければ None。"""
    with open(os.path.join(VIDEO, "registry.py"), "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and k.value == name and isinstance(v, ast.Dict):
                for kk, vv in zip(v.keys, v.values):
                    if (isinstance(kk, ast.Constant) and kk.value == "run" and isinstance(vv, ast.Attribute)
                            and isinstance(vv.value, ast.Name)):
                        return vv.value.id + ".py"
    return None


def _imports(fname):
    """video/ の中のファイルが読み込んでいる、video/ の中のファイル。"""
    with open(os.path.join(VIDEO, fname), "r", encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return sorted(m + ".py" for m in found if os.path.exists(os.path.join(VIDEO, m + ".py")))


def deps(name):
    """その型の動画の中身を決めるファイルの一覧（video/ からの相対）。
    型のファイルと、そこから読み込まれるファイル、共通の部品、素材。ほかの型のファイルは入れない
    （1 つの型を直しただけで、全部の回を作り直さないように）。分からない型は、全部のファイルを入れる（安全な側）。"""
    files = set(COMMON)
    mod = _module_of(name)
    if mod is None:
        files.update(os.path.basename(p) for p in glob.glob(os.path.join(VIDEO, "*.py")))
    else:
        todo = [mod]
        while todo:
            f = todo.pop()
            if f in files:
                continue
            files.add(f)
            todo.extend(_imports(f))
        if mod == "sims_3d.py":                 # 3D の型は、Blender の台本を別のプログラムとして呼ぶ
            files.update(os.path.basename(p) for p in glob.glob(os.path.join(VIDEO, "blender_*.py")))
    for root, _dirs, names in os.walk(os.path.join(VIDEO, "assets")):
        for n in names:
            files.add(os.path.relpath(os.path.join(root, n), VIDEO).replace(os.sep, "/"))
    return sorted(f for f in files if os.path.exists(os.path.join(VIDEO, f)))


def deps_hash(name):
    h = hashlib.sha256()
    for rel in deps(name):
        with open(os.path.join(VIDEO, rel), "rb") as f:
            data = f.read()
        if rel.endswith((".py", ".txt")):       # 改行の違い（Windows と Linux）で指紋が変わらないように
            data = data.replace(b"\r\n", b"\n")
        h.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()[:16]


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- 合格の印
def approved():
    """video/approved.txt → {(型, シード): 動画ファイルの指紋の先頭}。"""
    out = {}
    if os.path.exists(APPROVED):
        with open(APPROVED, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split("#")[0].split()
                if len(parts) >= 3:
                    out[(parts[0], parts[1])] = parts[2].lower()
    return out


def status(meta, name, seed):
    """作り置きの状態。("none" | "ok" | "pinned" | "stale", 説明)。投稿に使えるのは ok と pinned。"""
    if not meta:
        return "none", "作り置きがない"
    pin = approved().get((name, str(seed)))
    fresh = meta.get("code") == deps_hash(name)
    if pin and len(pin) >= 8 and str(meta.get("sha256", "")).startswith(pin):
        return "pinned", "合格ずみ" + ("" if fresh else "（そのあとコードが変わった。合格した動画そのものを使う）")
    if fresh:
        return "ok", "今のコードで作った物"
    return "stale", "作ったあとでコードが変わった" + ("（合格の印は、別のファイルのもの）" if pin else "")


# ---------------------------------------------------------------- 置き場
class Store:
    """作り置きの置き場。ふだんは GitHub の Releases（gh コマンド）。HIMALOOP_PREPARE_DIR があれば、そのフォルダ。"""

    def __init__(self):
        self.local = os.environ.get("HIMALOOP_PREPARE_DIR", "")
        if self.local:
            os.makedirs(self.local, exist_ok=True)

    def _gh(self, *args):
        return subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")

    def sizes(self):
        """置いてあるファイルの {名前: 大きさ}。置き場がまだなければ None。"""
        if self.local:
            return {n: os.path.getsize(os.path.join(self.local, n)) for n in os.listdir(self.local)}
        r = self._gh("release", "view", RELEASE, "--json", "assets", "--jq", '.assets[] | "\\(.name)\\t\\(.size)"')
        if r.returncode != 0:
            return None
        out = {}
        for line in r.stdout.splitlines():
            name, _, size = line.partition("\t")
            if name.strip():
                out[name.strip()] = int(size) if size.strip().isdigit() else -1
        return out

    def names(self):
        """置いてあるファイルの名前。置き場がまだなければ None。"""
        sizes = self.sizes()
        return None if sizes is None else sorted(sizes)

    def ensure(self):
        if self.local or self.names() is not None:
            return
        r = self._gh("release", "create", RELEASE, "--prerelease", "--title", "作り置きの動画",
                     "--notes", "これから投稿する動画を、先に作って置いておく場所です（video/tools/prepare.py）。"
                                "投稿が済んだ回は自動で消えます。")
        if r.returncode != 0:
            raise RuntimeError("置き場を作れなかった: " + r.stderr.strip())

    def download(self, patterns, dest):
        """名前（* が使える）に合うファイルを dest へ。置き場にあるのに取れなかったら、やり直す（4 回まで）。
        それでも取れなければ RuntimeError。合うファイルが置き場に 1 つもないのは、失敗ではない。

        取りこぼしを「ない」と読むと、ある物を作り直してしまう（2026-12-13 に、手元の一覧で 7 件中 5 件を取りこぼした。
        ほかの作業が置き場を書き換えている最中だった。gh は、一部だけ落として失敗で終わることがある）。"""
        os.makedirs(dest, exist_ok=True)
        if self.local:
            for n in os.listdir(self.local):
                if any(fnmatch.fnmatch(n, p) for p in patterns):
                    shutil.copy2(os.path.join(self.local, n), os.path.join(dest, n))
            return
        args = ["release", "download", RELEASE, "-D", dest, "--clobber"]
        for p in patterns:
            args += ["-p", p]
        missing = []
        for attempt in range(4):
            if attempt:
                time.sleep(3 * attempt)
            sizes = self.sizes()
            if sizes is None and attempt < 3:
                continue                        # 一覧が取れない。置き場がまだないか、通信の失敗。少し待ってもう一度
            want = [n for n in sizes or {} if any(fnmatch.fnmatch(n, p) for p in patterns)]
            if not want:
                return
            self._gh(*args)
            # 途中で切れたファイル（大きさが足りない）も「取れていない」に数える
            missing = [n for n in want if not os.path.exists(os.path.join(dest, n))
                       or (sizes[n] >= 0 and os.path.getsize(os.path.join(dest, n)) != sizes[n])]
            if not missing:
                return
        raise RuntimeError("置き場から取り出せなかった: " + ", ".join(missing))

    def upload(self, path):
        if self.local:
            shutil.copy2(path, os.path.join(self.local, os.path.basename(path)))
            return
        r = self._gh("release", "upload", RELEASE, path, "--clobber")
        if r.returncode != 0:
            raise RuntimeError(f"上げられなかった（{os.path.basename(path)}）: " + r.stderr.strip())

    def delete(self, name):
        if self.local:
            if os.path.exists(os.path.join(self.local, name)):
                os.remove(os.path.join(self.local, name))
            return
        self._gh("release", "delete-asset", RELEASE, name, "-y")

    def metas(self):
        """置いてある札をまとめて読む → {"型_シード": 札}。"""
        out = {}
        with tempfile.TemporaryDirectory() as tmp:
            self.download(["*.json"], tmp)
            for p in glob.glob(os.path.join(tmp, "*.json")):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        out[os.path.splitext(os.path.basename(p))[0]] = json.load(f)
                except (OSError, ValueError):
                    pass
        return out


# ---------------------------------------------------------------- これから出る回
def slots(n, now=None):
    """これから投稿される n 回を [(型, シード, 日付, 枠)] で返す（next_post.upcoming と同じ順。枠は 0 = 朝、1 = 夜）。"""
    now = (now or datetime.now(timezone.utc)).astimezone(next_post.JST)
    day, idx = next_post.slot(now)
    _, entries = next_post.read_queue()
    out = []
    for i in range(n):
        idx += 1
        if idx >= len(next_post.POST_TIMES):
            day, idx = day + timedelta(days=1), 0
        if i < len(entries):
            parts = entries[i][1]
            out.append((parts[0], int(parts[1]) if len(parts) > 1 else 1, day, idx))
        else:
            out.append((*next_post.rotation_pick(day, idx), day, idx))
    return out


def _slot_time(seed):
    """日替わりのシード（年月日 + 枠）なら、その回の投稿の時刻。そうでなければ None。"""
    d, idx = divmod(int(seed), 10)
    try:
        h, m = next_post.POST_TIMES[min(idx, len(next_post.POST_TIMES) - 1)]
        return datetime(d // 10000, d // 100 % 100, d % 100, h, m, tzinfo=next_post.JST)
    except ValueError:
        return None


def _label(day, idx):
    return f"{day.month}/{day.day} {'朝夜'[idx] if idx < 2 else idx}"


def plan(store, count, redo=()):
    """[(型, シード, 日付, 枠, 状態, 説明, 札)]。redo に名前のある型（all で全部）は、作り直す扱い。"""
    metas = store.metas()
    rows = []
    for name, seed, day, idx in slots(count):
        meta = metas.get(f"{name}_{seed}")
        st, why = status(meta, name, seed)
        if st != "none" and (name in redo or "all" in redo):
            st, why = "stale", "作り直しの指定"
        rows.append((name, seed, day, idx, st, why, meta))
    return rows


def show(rows):
    for name, seed, day, idx, st, why, meta in rows:
        mark = {"ok": "○", "pinned": "◎", "stale": "△", "none": "×"}[st]
        extra = ""
        if meta:
            gate = meta.get("gate")
            extra = (f"  {meta.get('duration')} 秒  {meta.get('result', '')}  関門: {'OK' if not gate else ' / '.join(gate)}"
                     f"  指紋 {str(meta.get('sha256', ''))[:12]}")
            if str(meta.get("used_seed")) != str(seed):
                extra += f"  （シード {meta.get('used_seed')} で作った）"
        print(f"{mark} {_label(day, idx):8} {name:10} {seed}  {why}{extra}", flush=True)


# ---------------------------------------------------------------- 作る
def make_slot(store, name, seed, work):
    """1 回ぶんを作って、置き場へ上げる。作れなければ False。"""
    import make
    import registry
    sys.path.insert(0, HERE)
    import review
    if registry.SIMS[name].get("heavy"):
        print(f"  {name}: 3D の型は作り置きしない（1 本に 1〜3 時間かかる）", flush=True)
        return True
    key = f"{name}_{seed}"
    out = os.path.join(work, key)
    path = make.make_checked(name, seed, out)
    if path is None:
        return False
    base = os.path.splitext(path)[0]
    with open(base + ".json", "r", encoding="utf-8") as f:
        info = json.load(f)
    tar = os.path.join(work, key + ".tar")
    with tarfile.open(tar, "w") as tf:
        for ext in (".mp4", ".txt", ".json"):
            tf.add(base + ext, arcname=os.path.basename(base) + ext)
    meta = {"type": name, "slot_seed": seed, "used_seed": info.get("seed"), "file": os.path.basename(path),
            "duration": info.get("duration"), "result": info.get("result", ""), "title": info.get("title", ""),
            "gate": review.gate(path, strict=True), "sha256": file_sha(path), "tar_sha256": file_sha(tar),
            "code": deps_hash(name), "commit": os.environ.get("GITHUB_SHA", ""),
            "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "machine": platform.platform()}
    card = os.path.join(work, key + ".json")
    with open(card, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    # 札を先に消し、動画を上げてから、札を上げる（途中で止まっても「札はあるのに動画が古い」にならない。
    # 取り出す側は、札と動画の指紋が合わなければ使わない）
    store.delete(key + ".json")
    store.upload(tar)
    store.upload(card)
    shutil.rmtree(out, ignore_errors=True)
    os.remove(tar)
    return True


def clean(store, keep):
    """出終わった回と、順番が変わって出なくなった回の作り置きを消す。keep（これから出る回）は残す。"""
    now = datetime.now(timezone.utc)
    metas = store.metas()
    for n in store.names() or []:
        key, ext = os.path.splitext(n)
        if ext not in (".tar", ".json") or key in keep or "_" not in key:
            continue
        seed = key.rsplit("_", 1)[1]
        when = _slot_time(seed) if seed.isdigit() else None
        if when is not None and now - timedelta(hours=KEEP_HOURS) < when <= now:
            continue                            # 出たばかりの回。投稿の最中かもしれないので残す
        if when is None and key in metas:       # 手で付けたシード（予約リスト）。いつ出たか分からないので、古い物だけ消す
            try:
                if now - datetime.fromisoformat(metas[key].get("made_at", "")) < timedelta(days=10):
                    continue
            except (TypeError, ValueError):
                pass
        print(f"  消す: {n}", flush=True)
        store.delete(n)


def do_make(store, count, redo):
    store.ensure()
    rows = plan(store, count, redo)
    show(rows)
    failed = []
    with tempfile.TemporaryDirectory() as work:
        for name, seed, day, idx, st, _why, _meta in rows:
            if st in ("ok", "pinned"):
                continue
            print(f"\n== {_label(day, idx)} {name} {seed} を作る", flush=True)
            try:
                ok = make_slot(store, name, seed, work)
            except Exception as e:              # 1 回ぶんの失敗で、残りの回を止めない
                print(f"  失敗: {e!r}", flush=True)
                ok = False
            if not ok:
                failed.append(f"{name} {seed}")
    clean(store, {f"{name}_{seed}" for name, seed, _d, _i in slots(max(count, 2 * COUNT))})
    print("\n== できあがり", flush=True)
    show(plan(store, count))
    if failed:
        print("作れなかった回: " + ", ".join(failed) + "（投稿のときに、その場で作る）", flush=True)
    return 1 if failed else 0


# ---------------------------------------------------------------- 取り出す
def fetch(store, name, seed, out, any_state=False):
    """作り置きを out へ取り出す。使えたら 0。使えない・壊れているときは 1（out には何も置かない）。"""
    key = f"{name}_{seed}"
    with tempfile.TemporaryDirectory() as tmp:
        store.download([key + ".json", key + ".tar"], tmp)
        card, tar = os.path.join(tmp, key + ".json"), os.path.join(tmp, key + ".tar")
        meta = None
        if os.path.exists(card):
            with open(card, "r", encoding="utf-8") as f:
                meta = json.load(f)
        st, why = status(meta, name, seed)
        print(f"作り置き {key}: {why}", flush=True)
        if st == "none" or (st == "stale" and not any_state):
            return 1
        if not os.path.exists(tar) or file_sha(tar) != meta.get("tar_sha256"):
            print("  動画のファイルが札と合わない（上げている途中か、壊れている）。使わない", flush=True)
            return 1
        stem = os.path.splitext(meta["file"])[0]
        got = os.path.join(tmp, "x")
        os.makedirs(got)
        with tarfile.open(tar) as tf:
            for m in tf.getmembers():           # 決まった名前のファイルだけを取り出す
                if m.isfile() and m.name in (stem + ".mp4", stem + ".txt", stem + ".json"):
                    tf.extract(m, got, filter="data")
        mp4 = os.path.join(got, stem + ".mp4")
        if not os.path.exists(mp4) or file_sha(mp4) != meta.get("sha256"):
            print("  中の動画が札と合わない。使わない", flush=True)
            return 1
        os.makedirs(out, exist_ok=True)
        for n in os.listdir(got):
            shutil.move(os.path.join(got, n), os.path.join(out, n))
        print(f"  取り出した: {meta['file']}（{meta.get('duration')} 秒、{meta.get('made_at')} に作った物、"
              f"指紋 {meta['sha256'][:12]}）", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--make", action="store_true")
    ap.add_argument("--fetch", nargs=2, metavar=("型", "シード"))
    ap.add_argument("--get", nargs=2, metavar=("型", "シード"))
    ap.add_argument("--out", default=os.path.join(VIDEO, "out"))
    ap.add_argument("--count", type=int, default=COUNT, help=f"何回先まで（既定 {COUNT}）")
    ap.add_argument("--redo", default="", help="作り直す型（カンマ区切り。all で全部）")
    args = ap.parse_args()
    store = Store()
    redo = {s.strip() for s in args.redo.split(",") if s.strip()}
    if args.fetch or args.get:
        name, seed = args.fetch or args.get
        try:
            return fetch(store, name, seed, args.out, any_state=bool(args.get))
        except Exception as e:                  # 取り出しの失敗で、投稿を止めない（その場で作る）
            print(f"作り置きを取り出せなかった: {e!r}", flush=True)
            return 1
    try:
        if args.make:
            return do_make(store, args.count, redo)
        rows = plan(store, args.count, redo)
    except RuntimeError as e:                   # 置き場が読めない。「ない」と決めつけて作り直さず、ここで止まる
        print(f"やめた: {e}", flush=True)
        return 2
    show(rows)
    todo = sum(1 for r in rows if r[4] not in ("ok", "pinned"))
    if os.environ.get("GITHUB_OUTPUT"):         # 作る物がなければ、部品を入れずに終わるため（prepare-videos.yml）
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"todo={todo}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
