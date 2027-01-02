# himaloop-videos — 作業の案内

物理シミュレーションの縦動画（1080×1920、20〜45 秒）を作り、YouTube（主）・TikTok・X へ自動投稿するリポジトリです。
チャンネル名は HimaLoop。やりとりは日本語で、専門用語を避けて平易に書きます。

**前のセッションからの引継ぎが `HANDOVER.md` にあります。最初にそれを読み、「最初にやること」から始めてください。**

## 最初に読むもの

| ファイル | 中身 |
|---|---|
| `HANDOVER.md` | **引継ぎ。** いまの状態、最初にやること、やりかけの作業、持ち主との進め方 |
| `video/QUALITY.md` | **良い動画の基準と、作るときの手順。** 新しい型を作る前・直す前に必ず読む |
| `video/FEEDBACK.md` | 型ごとの、これまでの評価と指摘。もらった指摘はここへ足す |
| `video/IDEAS.md` | これから作る型の候補と、直したい点 |
| `video/README.md` | 型の一覧と、ファイルの役割 |
| `video/POSTING.md` | 自動投稿の仕組みと設定 |
| `video/KNOWHOW_3D.md` | 3D（Blender）の作り方 |
| `video/KNOWHOW.md` | 動画づくりの知識（YouTube の決まりと不具合・同じ分野のいま・情報を集める場所・道具）。新しい型を考える前に読む |
| `video/ASSETS.md` | 素材（音・光・質感）の入手先と決まり。公開リポジトリなので CC0 だけ |
| `docs/stats/README.md` | 再生数（1 日 1 回、自動で更新） |
| `docs/stats/retention.md` | 動画のどこで人が離れたか（同じく 1 日 1 回） |

## 道具

```
python video/make.py 型 --seed 1 --preview     試し書き出し（30 コマ/秒）
python video/make.py 型 --seed 1               本番
python video/tools/balance.py 型 --seeds 1-64  絵なしで回して、長さと勝ち方のかたよりを見る
python video/tools/review.py 動画.mp4          機械で点検し、コマの一覧画像を作る
python video/tools/smoke.py --golden           直したあと: 落ちないか、順番待ちの動画が変わっていないか
python video/tools/upcoming.py 30             これから出る回の一覧（日付・朝昼夜・型・シード）。見本はこのシードで作る
python video/tools/test_slots.py              投稿の枠（朝・昼・夜）の決まりを直したあと: どの時刻に何が出るか
python video/tools/prepare.py --plan          作り置き（先に GitHub 側で作ってある、これから出る回の動画）の状態
python video/tools/prepare.py --get 型 シード --out 出力先   実際に投稿される動画そのものを取り出す（見本はこれで作る）
python video/tools/samples.py 出力先 動画.mp4…  見本を「確認ページ」に並べる材料を作る（手順は QUALITY.md §2）
python video/tools/gear_still.py              歯車の型で、端の玉が止まったままになっていないかを測る
```

新しい型は `video/tools/template_sim.py`（そのまま動く骨組み）を写して始める。本番の書き出しのあとは、点検結果が自動で出る。

入れておくもの: `pip install -r video/requirements.txt` と ffmpeg。3D の型だけ `video/requirements-3d.txt`（約 430MB、Python 3.13）。

## 守ること

- **新しい型は、持ち主が「良い」と言うまで投稿の順番（`post_queue.txt`・`ROTATION`）に入れない。**
- **順番待ちの動画の中身を、知らないうちに変えない。** 共通の部品を直したら `smoke.py --golden`。
- **自分で見直してから送る。** `review.py` と、`QUALITY.md` の「目で見る項目」。
- **見本は、会話に 1 本ずつ貼らず、確認ページ「HimaLoop 見本の確認」に並べる**（持ち主の希望。手順は `QUALITY.md` §2）。
- **確認してほしい物があるとき（新しい動画を作った・既存の動画を手直しした）は、報告のいちばん最後に、確認ページの URL を書く**
  （持ち主の指示、2026-12-12:「確認が必要な時は最後にurlを提示して」）。URL は Artifact の一覧から題名で探す。
  このリポジトリは公開なので、URL そのものはファイルに書かない。
- 鍵や合言葉（YouTube・Buffer など）は GitHub の Secrets にだけ置く。会話・ファイル・ログに書かない、表示しない。
- 他人の映像・音楽・キャラクター・ロゴ・実在の人物を使わない。
- TikTok・X を画面操作や読み取りで自動化しない（投稿は Buffer 経由だけ）。
  例外: 持ち主に「成果」と言われたときは、ページを開いて数字を見るだけならよい（2026-12-14 に許可。`HANDOVER.md` §10）。
- プルリクエストは、頼まれたときだけ作る。
- **このリポジトリは公開。** コミットに作業セッションの URL や共同作成者の行を入れない（持ち主の希望）。
  作者のアドレスは GitHub の匿名アドレス（`289170110+akabone-kotsubu@users.noreply.github.com`）を使う。
- 試し書き出し（30 コマ/秒）と本番（60 コマ/秒）は結果が変わる型がある。勝者や長さは本番で確かめる。
- 書き出しの途中で `git stash`・`git checkout` をしない（古いコードで動画ができる）。

## 投稿の仕組み（要点）

- 毎日 7:10 と 23:10（日本時間）に 1 本ずつ。外の時計（cron-job.org）が `post-video.yml` を呼ぶ。GitHub 自身の予定実行は数時間遅れるので、予備。
- 2026-12-22 から 2027-01-04 までは、試しに昼 12:10 を足して 1 日 3 本だった。**2027-01-05 から昼を止めて、1 日 2 本に戻した**
  （持ち主の指示、2027-01-02。`video/next_post.py` の `NOON_END`。12:10 の呼び出しは、来ても何もせず終わる）。
  朝と夜の型・シード・順番は、昼があってもなくても同じ。枠の決まりを直したら `python video/tools/test_slots.py`。
- これから出る 24 回ぶん（1 日 2 本なら 12 日ぶん）は、先に GitHub 側で作って置いてある（作り置き。`prepare-videos.yml`）。投稿は、その動画そのものを上げる。
  **これから出る回の見本は、この PC で作り直さず、作り置きから取り出す**（型によっては、機械が違うと勝者や玉の数が変わる）。
  持ち主が合格を出した回は `video/approved.txt` に書く（合格のあとでその型を直したら、行を消す）。
- YouTube に上げた 10 分後に、Buffer 経由で TikTok と X へ。
- 次に何が投稿されるか: `python video/next_post.py`。止めたいとき: `video/post_config.json` の `hold_until`。
- `.github/workflows/check.yml` が、コードを変えるたびに全部の型を絵なしで回す。失敗したら、その日の投稿の前に直す。
