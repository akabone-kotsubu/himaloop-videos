"""registry.py — 動画の種類の一覧と、投稿用テキスト（タイトル・説明・タグ）の生成"""

import engine
import sims_3d
import sims_arena
import sims_board
import sims_board2
import sims_course
import sims_fill
import sims_light
import sims_more
import sims_pack
import sims_party
import sims_bins
import sims_bridge
import sims_wreck
import sims_freeze
import sims_tug
import sims_dish
import sims_duel
import sims_ring
import sims_squeeze
import sims_swarm
import sims_threads
import sims_tower

SIMS = {
    "grow": {
        "run": sims_ring.run_grow, "length": (22, 45), "variants": True, "ja": "バウンドするたびに大きくなるボール（当たるたびに曲が進む。回ごとに入れ物の形と曲が変わる）",
        "titles": ["ボールが跳ねるたびに大きくなる", "Ball gets bigger every bounce"],
    },
    "rings": {
        "run": sims_ring.run_rings, "length": (20, 40), "ja": "回転するリングのすき間から脱出",
        "titles": ["このボールは脱出できるのか", "Can the ball escape 10 rings?"],
    },
    "multiply": {
        "run": sims_ring.run_multiply, "length": (20, 40), "ja": "脱出するたびにボールが 2 個増える",
        "titles": ["脱出するたびに2個増える", "Every escape = 2 new balls"],
    },
    "colorwar": {
        "run": sims_arena.run_colorwar, "length": (38, 39), "search": False, "ja": "4 色の陣取り合戦",
        "titles": ["どの色が勝つ？陣取り合戦", "Which color takes over?"],
    },
    "battle": {
        "run": sims_arena.run_battle, "length": (22, 42), "ja": "HP 制のボールバトル（最後の 1 個が勝ち）",
        "titles": ["最後まで残るのは何色？", "Last ball standing wins"],
    },
    "marble": {
        "run": sims_3d.run_marble, "length": (18, 40), "search": False, "heavy": True, "ja": "8 色の 3D マーブルレース（ギミックの並びは毎回変わる）",
        "titles": ["何色が1位になる？マーブルレース", "Pick a color! Marble race"],
    },
    "hammer": {
        "run": sims_squeeze.run_hammer, "length": (26, 40), "ja": "左右のピストンと壁にはさまれたボールが 2 個に増える",
        "titles": ["叩き潰されると2倍", "Smashed = x2"],
    },
    "cam": {
        "run": sims_squeeze.run_cam, "length": (20, 34), "ja": "3 つのローラーと壁にはさまれたボールが 2 個に増える。回転はだんだん速くなる",
        "titles": ["はさまれると2倍", "Pinched = x2"],
    },
    "chime": {
        "run": sims_3d.run_chime, "length": (15, 45), "search": False, "heavy": True, "ja": "3D。鉄琴の上をボールが跳ねて曲を鳴らす",
        "titles": ["ボールが鉄琴で「{song}」を弾く", "A ball plays {song} on a glockenspiel"],
    },
    "chime2": {
        "run": sims_3d.run_chime2, "length": (15, 45), "search": False, "heavy": True, "ja": "3D。鉄琴の 2 個版（銀と金のボールが 1 枚おきに踏んで追い越し合う）",
        "titles": ["2個のボールが交代で「{song}」を弾く", "2 balls take turns playing {song}"],
    },
    "towers": {
        "run": sims_tower.run_towers, "length": (30, 55), "search": False, "ja": "条件の違う 3 つの塔。10 階を最初に壊すのは？",
        "titles": ["3つの塔、10階を最初に壊すのは？", "3 towers, 3 rules - who breaks floor 10 first?"],
    },
    "bricks2": {
        "run": sims_more.run_bricks2, "length": (20, 40), "search": False, "ja": "条件の違うブロック掘りレース（強い 1 個／2 個／弱い 6 個）",
        "titles": ["強い1個か、弱い6個か。先に掘り抜くのは？", "1 strong ball vs 6 weak ones - who digs through first?"],
    },
    "hexarms": {
        "run": sims_squeeze.run_hexarms, "length": (24, 36), "ja": "六角形の中で 3 本のアームが回り、壁とのあいだで潰されたボールが 2 個に増える",
        "titles": ["六角形の中で、潰されると2倍", "Squeezed = x2 (hexagon)"],
    },
    "beams": {
        "run": sims_squeeze.run_beams, "length": (22, 42), "ja": "緑の光線に触れると 2 倍、赤の光線に触れると消える",
        "titles": ["緑で2倍、赤で消える", "GREEN = x2, RED = gone"],
    },
    "rps": {
        "run": sims_swarm.run_rps, "length": (20, 41), "ja": "グー・チョキ・パーの駒が追いかけ合い、触れた相手を仲間に変える",
        "titles": ["グー・チョキ・パー、最後に残るのは？", "Rock Paper Scissors - which one takes over?"],
    },
    "rps2": {
        "run": sims_swarm.run_rps2, "length": (20, 41), "ja": "rps の別バージョン。炎・水・葉の 3 すくみ",
        "titles": ["炎・水・葉、最後に残るのは？", "Fire, Water, Leaf - which one takes over?"],
    },
    "survive": {
        "run": sims_squeeze.run_survive, "length": (17, 30), "ja": "ローラーに潰されるたびにライフが減る生き残り戦（6 色）",
        "titles": ["潰されたらライフ-1。最後に残るのは？", "Squeezed = -1 life. Last ball wins"],
    },
    "smash": {
        "run": sims_squeeze.run_smash, "length": (20, 36), "ja": "ピストンに潰されるたびにライフが減る生き残り戦（6 色）",
        "titles": ["叩かれたらライフ-1。最後に残るのは？", "Smashed = -1 life. Last ball wins"],
    },
    "fillwave": {
        "run": sims_fill.run_fillwave, "length": (22, 40), "search": False, "ja": "形を埋め尽くしたあと、色の波が走る",
        "titles": ["いっぱいになったら、色の波", "Wait for the wave"],
    },
    "fillwave2": {
        "run": sims_fill.run_fillwave2, "length": (22, 40), "search": False, "ja": "fillwave の別の形（星・三角・十字）",
        "titles": ["星がいっぱいになったら、色の波", "Fill the shape, then wait for the wave"],
    },
    "blackhole": {
        "run": sims_fill.run_blackhole, "length": (24, 42), "ja": "育っていくブラックホールから逃げる生き残り戦（8 色）",
        "titles": ["吸い込まれたら脱落。最後に残るのは？", "Don't fall in - last ball wins"],
    },
    "chain": {
        "run": sims_party.run_chain, "length": (24, 38), "ja": "1 個のボールから 1,000 個の点へ連鎖が走り、最後に爆弾へ届く",
        "titles": ["1個のボールが、1,000個の点に火をつける", "1 ball, 1,000 dots, 1 bomb"],
    },
    "merge": {
        "run": sims_party.run_merge, "length": (26, 40), "ja": "同じ数字のボールが触れるとまとまって倍になる（1024 まで）",
        "titles": ["同じ数字がくっつくと倍。1024まで", "Same number = merge. Can it reach 1024?"],
    },
    "survive2": {
        "run": sims_squeeze.run_survive2, "length": (24, 42), "ja": "大きさとライフの違う生き残り戦（小 3・中 4・大 15）",
        "titles": ["小さくて弱いか、大きくて強いか。生き残るのは？", "Small with 3 lives or big with 15 - who survives?"],
    },
    "escape": {       # 2026-12-05 に作った。12/12 夜に合格（2 本とも）、12/13 に投稿の順番に入れた
        "run": sims_ring.run_escape, "length": (20, 40), "ja": "試作: 跳ねるたびに大きくなる玉が、大きくなりすぎる前にすき間から抜けられるか",
        "titles": ["大きくなりすぎる前に抜けられるか", "Can it escape before it gets too big?"],
    },
    "jackpot": {      # 試作（2026-12-09）。持ち主の参考動画「ゴールがあって、それを待つ」を受けて作った。投稿の順番には入れない
        "run": sims_dish.run_jackpot, "length": (26, 42), "variants": True,
        # 最後の皿で 3 回は外れてから当たる回だけを選ぶ（最初に来た玉がそのまま当たると、待つ面白さがない）
        "accept": lambda meta: meta.get("last_tries", 0) >= 4,
        "ja": "試作: 3 段の皿。金の穴を 3 回続けて通る玉が出るまで、玉を流し続ける",
        "titles": ["金の穴を3回続けて通るのは何個目？", "3 dishes, 1 gold hole each"],
    },
    "freeze": {       # 2026-12-12 に作った。「待つ型」の 3 つ目。時間切れの玉が固まって、じゃまになる。2026-12-12 夜に合格し、投稿の順番に入れた
        "run": sims_freeze.run_freeze, "length": (22, 40),
        # 6 個目より前に出てしまう回は選ばない（固まった玉が少ないと、見どころがない）
        "accept": lambda meta: meta.get("escaped") and meta.get("balls", 0) >= 7,
        "ja": "試作: 3 秒で輪のすき間から出られなかった玉は、その場で固まる。何個目で出られるか",
        "titles": ["3秒で出られなかった玉は、その場で固まる", "3 seconds to escape, or freeze"],
    },
    "tug": {          # 2026-12-12 に作った。`cannons` の「待つ型」版。2 つの砲台が陣地を押し合う。2026-12-12 夜に合格し、投稿の順番に入れた
        "run": sims_tug.run_tug, "length": (24, 42), "variants": True,
        # きわどい回だけを選ぶ: 勝った側が 8% まで追い込まれてから巻き返したか、負けた側が残り 1 段の所で 2 秒以上ねばった
        "accept": lambda meta: meta.get("low", 1) <= 0.08 or meta.get("stall", 0) >= 2.0,
        "ja": "試作: 綱引き。速さが倍々になる砲台と、門が多い砲台が、陣地を押し合う",
        "titles": ["陣地を全部取るのはどっち？", "Who takes the whole field?"],
    },
    "bridge": {       # 2026-12-12 に作った。「待つ型」。吊り橋に玉を落としていき、切れる瞬間を待つ。12/12 夜に 1 本合格・1 本保留（「同じ型が伸びれば投稿しても良いかな」）。12/13 に投稿の順番に入れた
        "run": sims_bridge.run_bridge, "length": (24, 38),
        "ja": "試作: 吊り橋に玉を 1 個ずつ落とす。何個目で切れるか",
        "titles": ["橋は何個まで耐えられる？", "How many balls until it breaks?"],
    },
    "wreck": {        # 2026-12-12 に作った。「待つ型」。振り子の鉄球が塔を打つ。てっぺんの王様が落ちたら終わり。12/12 夜に 1 本合格・1 本保留（「同じ型が伸びれば投稿しても良いかな」）。12/13 に投稿の順番に入れた
        "run": sims_wreck.run_wreck, "length": (22, 42),
        "accept": lambda meta: meta.get("down") and meta.get("hits", 0) >= 7,
        "ja": "試作: 鉄球が 1 回ごとに 15% ずつ重くなる。何回目で、塔の上の王様を落とせるか",
        "titles": ["何回目で王様が落ちる？", "Which hit knocks the king down?"],
    },
    "bins": {         # 2026-12-12 に作った。「待つ型」と「条件の違うレース」を合わせたもの。2026-12-12 夜に合格し、投稿の順番に入れた
        "run": sims_bins.run_bins, "length": (22, 36),
        "accept": lambda meta: meta.get("close", 99) <= 3,      # 2 位があと 3 個以内まで迫った回だけを選ぶ
        "ja": "試作: 釘の板の下に、深さの違う 7 つの箱。最初にいっぱいになるのは？",
        "titles": ["7つの箱、最初にいっぱいになるのは？", "7 bins, big and small - which fills up first?"],
    },
    "bins3d": {       # 試作（2026-12-12）。bins と同じ動きを、Blender で立体に描く。書き出しに約 1 時間。投稿の順番には入れない
        "run": sims_3d.run_bins3d, "length": (22, 36), "search": False, "heavy": True,
        "ja": "試作: bins の 3D 版（玉の動きは同じ計算。絵だけ Blender）",
        "titles": ["7つの箱、最初にいっぱいになるのは？", "7 bins, big and small - which fills up first?"],
    },
    "slice": {        # 試作（2026-12-12）。持ち主の参考動画 1 本目（切るたびに増える 3D）にならった型。投稿の順番には入れない
        "run": sims_3d.run_slice, "length": (20, 30), "search": False, "heavy": True,
        "ja": "試作・3D: 立方体を 15 回切る。切るたびに全部が半分になり、最後は 32,768 個の山になる",
        "titles": ["1個の立方体を15回切ると？", "1 cube, 15 cuts"],
    },
    "gear3d": {       # 試作（2026-12-12）。gear と同じ動きを、Blender で立体に描く。書き出しに約 1 時間。投稿の順番には入れない
        "run": sims_3d.run_gear3d, "length": (24, 42), "search": False, "heavy": True, "variants": True,
        "ja": "試作: gear の 3D 版（玉の動きは同じ計算。絵だけ Blender）",
        "titles": ["はさまれると2倍", "Squeezed = x2"],
    },
    "jackpot3d": {    # 試作（2026-12-09）。jackpot と同じ動きを、Blender で立体に描く。書き出しに約 1 時間。投稿の順番には入れない
        "run": sims_3d.run_jackpot3d, "length": (26, 42), "search": False, "heavy": True, "variants": True,
        "ja": "試作: jackpot の 3D 版（玉の動きは同じ計算。絵だけ Blender）",
        "titles": ["金の穴を3回続けて通るのは何個目？", "3 dishes, 1 gold hole each"],
    },
    "gear2": {
        "run": sims_pack.run_gear2, "length": (22, 40), "variants": True, "ja": "歯車の別バージョン（アーム 4 本か 6 本。挟まれて潰されると 2 個に増える。回ごとに形と色が変わる）",
        "titles": ["4本のアームに潰されるたび2倍", "Squeezed = x2 (4 arms)"],
    },
    "bomb": {
        "run": sims_party.run_bomb, "length": (24, 40), "search": False, "ja": "爆弾まわしの生き残り戦（触れると爆弾が移る。8 色）",
        "titles": ["爆弾を持ったまま時間切れで脱落。最後に残るのは？", "Hot potato - don't hold the bomb"],
    },
    "plinko": {
        "run": sims_party.run_plinko, "length": (26, 40), "search": False, "ja": "600 個のボールを釘の板に落とす（山の形ができる）",
        "titles": ["600個のボール、どこに落ちる？", "Where do 600 balls land?"],
    },
    "towers2": {
        "run": sims_tower.run_towers2, "length": (30, 50), "search": False, "ja": "3 つの塔の別バージョン（階ごとに 2〜3 倍／毎秒増える／増えない。回ごとに数字・階の数・色が変わる）",
        "titles": ["倍々か、毎秒増えるか、最初から大勢か", "x2 per floor vs +80 per second vs 1,500 from the start"],
    },
    "cannons": {
        "run": sims_tower.run_cannons, "length": (30, 50), "search": False, "ja": "条件の違う 3 つの砲台。壁を最初に壊すのは？",
        "titles": ["3つの砲台、壁を最初に壊すのは？", "3 cannons, 3 rules - who breaks the wall first?"],
    },
    "faces": {
        "run": sims_3d.run_faces, "length": (15, 30), "search": False, "heavy": True, "ja": "面の数が違う布を落として比べる（16 → 4096 面）",
        "titles": ["16面と4096面、布はどう変わる？", "16 faces vs 4096 faces"],
    },
    "music": {
        "run": sims_course.run_music, "length": (10, 60), "search": False, "ja": "曲に合わせて跳ねるボール（1 バウンド = 1 音）",
        "titles": ["ボールが跳ねると「{song}」になる", "{song} but every bounce is a note"],
    },
    "weapon": {
        "run": sims_more.run_weapon, "length": (18, 42), "ja": "武器を持ったボールの 1 対 1（当てるたびに強くなる）",
        "titles": ["{vs} どっちが勝つ？", "{vs} - who wins?"],
    },
    "bricks": {
        "run": sims_more.run_bricks, "length": (20, 42), "ja": "ブロックを掘り進むレース（4 色）",
        "titles": ["最初に掘り抜くのは何色？", "First to break through wins"],
    },
    # ここから下はボール同士が押し合う「ぎっしり系」。長さがほぼ一定なのでシード探しは不要
    "fill": {
        "run": sims_pack.run_fill, "length": (25, 40), "search": False, "ja": "1 個のボールが増え続けて円を埋め尽くす",
        "titles": ["1個のボールが円を埋め尽くすまで", "1 ball fills the whole circle"],
    },
    "gear": {
        "run": sims_pack.run_gear, "length": (27, 40), "variants": True, "ja": "歯車の2本のアームに挟まれて潰されたボールが2個に増える",
        "titles": ["挟まれると2倍", "Squeezed = x2"],
    },
    "arms": {
        "run": sims_pack.run_arms, "length": (24, 36), "ja": "四隅のアームと壁に挟まれて潰されたボールが2個に増える",
        "titles": ["潰されると2倍", "Squeezed = x2"],
    },
    "glass": {
        "run": sims_pack.run_glass, "length": (24, 40), "ja": "右の砲台がガラスを撃つ。当たったボールは消えてガラスが欠け、外れてくぼみに落ちたボールは倍率ぶん増えて撃ち直される",
        "titles": ["ガラス100%、いつ割れる？", "Glass 100% - how long does it last?"],
    },
    "walls": {
        "run": sims_board.run_walls, "length": (15, 40), "search": False, "ja": "王冠を目指して壁で邪魔し合う盤上ゲーム",
        "titles": ["あと1歩で壁を置かれる", "First to the crown wins"],
    },
    # walls の 1 対 1 版（2026-12-19 に合格）。2026-12-29 からは、順番の中の walls の番にこれを出す（next_post.SWAPS）
    "walls2": {
        "run": sims_board2.run_walls2, "length": (24, 42), "search": False,
        "ja": "1 対 1 で向こう岸を目指し、壁で邪魔し合う盤上ゲーム",
        "titles": ["あと1歩で壁を置かれる", "First to cross wins"],
    },
    "rays": {
        "run": sims_light.run_rays, "length": (30, 36), "search": False, "ja": "鏡の中で倍々に増える光線",
        "titles": ["光線が倍々に増えていく", "Light rays double every round"],
    },
    "gearduel": {     # 2026-12-30 に試作。「増えて埋まる」と「条件の違う対決」を 1 本にまとめた。
        # 見た目を作り直した版が 2027-01-02 に合格 → 同じ日に、bricks の番に入れた（next_post.SWAPS。最初は 1/13 夜）
        "run": sims_duel.run_gearduel, "length": (20, 40), "variants": True,
        "accept": sims_duel.close_race,       # 最後まで勝ちが読めない回だけを選ぶ（差が 2 割以内、など）
        "ja": "歯車の対決。上下 2 つの円で、条件の違う歯車（本数・大きさ・速さ）が玉を増やす。先に 500 個に届いた円の勝ち",
        "titles": ["先に500個になるのはどっち？", "First to 500 wins"],
    },
    "threads": {      # 2026-12-30 に試作。「糸を切る形」と「条件の違う対決」を 1 本にまとめた。
        # 見た目を作り直した版が 2027-01-02 に合格 → 同じ日に、hammer の番に入れた（next_post.SWAPS。最初は 1/8 朝）
        "run": sims_threads.run_threads, "length": (20, 40), "variants": True,
        "accept": sims_threads.close_cut,     # 最後まで勝ちが読めない回だけを選ぶ（負けたほうも 85% 以上を切り終えている）
        "ja": "糸切りの対決。上下 2 つの円で、玉が糸を切る。片方は切るたびに 2 個に増え、片方は切るたびに大きくなる。"
              "先に 3 ラウンドを切り終えた円の勝ち",
        "titles": ["増える玉 vs 大きくなる玉", "Cut = x2 vs Cut = bigger"],
    },
}

# 出だしの見直し（engine.new_open）で、長さの目標も変わる型。新しい出だしのときだけ差し替える
#   hammer … 早く増え始めるので、全体も短い（48 回の試算で 21.9〜29.4 秒、中央 24.9 秒）
#   colorwar … 勝負の時間を 36 秒 → 25 秒に縮めた
#   bricks … 跳ねるのが速いので早く掘り抜く（96 回の試算で 18.6〜28.6 秒、中央 23.6 秒）
#   rps2 … 駒が大きいので早く決着する。時間切れ（36.4 秒）で終わる回は選ばない
OPEN_LENGTH = {"hammer": (21, 30), "colorwar": (27, 28), "bricks": (19, 29), "rps2": (20, 33)}
for _name, _length in OPEN_LENGTH.items():
    if engine.new_open(_name):
        SIMS[_name]["length"] = _length

# ---------------------------------------------------------------- 投稿用の文面
# タイトルは動画ごとに言い回しを変える（同じ題名の連投は、検索でも量産判定でも不利）。
# 先頭に「何の動画か」が分かる語を置き、結果は書かない（最後まで見てもらうため）。
COPY = {
    "weapon": {
        "en": ["{A} vs {B} - who wins?", "{A} or {B}? Pick one before it starts",
               "{A} vs {B} but every hit makes them stronger"],
        "ja": ["{Aj} vs {Bj} どっちが勝つ？", "{Aj}と{Bj}、強いのはどっち？", "当てるたび強くなる {Aj} vs {Bj}"],
        "rule_en": "Two balls, two weapons. Every hit powers up the weapon. First to 0 HP loses.",
        "rule_ja": "武器を持ったボールの1対1。当てるたびに武器が強くなり、HPが0になった方が負け。",
        "ask_en": "Who did you pick? Tell me the next matchup in the comments.",
        "ask_ja": "どっちを選んだ？次に見たい対戦カードはコメントで。",
        "hash": ["#ballbattle", "#weaponball"], "keys": ["ball battle", "weapon ball", "1v1", "ボール バトル"],
    },
    "colorwar": {
        "en": ["9 balls now, or x2 every 8.5 seconds?", "More balls or faster growth - which one wins?",
               "Each color starts with a different rule"],
        "ja": ["最初から9個か、8.5秒ごとに2倍か", "数が多い色と、増えるのが速い色。勝つのは？", "色ごとに条件が違う陣取り合戦"],
        "rule_en": "Each ball paints the tiles it touches. Every color starts with a different rule: "
                   "9 balls that never grow, 5 balls +1 every 7s, 2 balls +1 every 4s, or 1 ball that doubles every 8.5s. "
                   "The biggest territory when the timer ends wins.",
        "rule_ja": "ボールが触れたマスを自分の色に塗り替える陣取り合戦。色ごとに条件が違います："
                   "9個で増えない／5個で7秒ごとに+1／2個で4秒ごとに+1／1個で8.5秒ごとに2倍。時間切れで一番広い色が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#territorywar", "#colorbattle"], "keys": ["territory war", "color battle", "陣取り", "陣取り合戦"],
    },
    "bricks": {
        "en": ["First to break through wins", "Which color digs through first?", "Pick a color - brick breaker race"],
        "ja": ["最初に掘り抜くのは何色？", "ブロック崩しレース、何色が勝つ？", "色を選んで。ブロック掘りレース"],
        "rule_en": "Four balls, same wall of bricks. The first one to dig to the bottom wins.",
        "rule_ja": "4色のボールが同じ並びのブロックを掘り進むレース。最初に下まで抜けた色が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#brickbreaker", "#ballrace"], "keys": ["brick breaker", "ball race", "ブロック崩し", "レース"],
    },
    "marble": {
        "en": ["Pick a color! Marble race", "8 marbles, 1 winner - which color?", "Marble race - did your color win?"],
        "ja": ["何色が1位？マーブルレース", "8色のマーブルレース、勝つのは？", "色を選んでから見て。マーブルレース"],
        "rule_en": "Eight marbles race down a course of ramps, pegs, spinners, hammers and a big wheel. "
                   "The course is different every time. First across the line wins.",
        "rule_ja": "8色のビー玉が、坂・釘・回る羽根・ハンマー・水車のコースを下るレース。コースは毎回変わります。最初にゴールした色が勝ち。",
        "ask_en": "Did your color win?", "ask_ja": "選んだ色は勝った？",
        "hash": ["#marblerace", "#marbles"], "keys": ["marble race", "marble run", "マーブルレース", "ビー玉"],
    },
    "hammer": {
        "en": ["Smashed = x2", "1 ball, 2 pistons", "How fast does 1 ball become 320?"],
        "ja": ["叩き潰されると2倍", "ボール1個と、2本のピストン", "1個が320個になるまで"],
        "rule_en": "Two pistons take turns slamming the side walls: top, middle, bottom. "
                   "A ball caught between a piston and the wall splits in two.",
        "rule_ja": "2本のピストンが、上・中・下の順に左右の壁を交互に叩きます。ピストンと壁にはさまれたボールは2個に増えます。",
        "ask_en": "How many seconds did you guess?", "ask_ja": "何秒かかると思った？",
        "hash": ["#ballsimulation", "#asmr"], "keys": ["ball simulation", "asmr", "multiply", "ボール 増える"],
    },
    "cam": {
        "en": ["Pinched = x2", "1 ball, 3 rollers, and they keep getting faster", "How fast does 1 ball become 320?"],
        "ja": ["はさまれると2倍", "ボール1個と、だんだん速くなる3つのローラー", "1個が320個になるまで"],
        "rule_en": "Three rollers run around the inside of the ring, faster and faster. "
                   "A ball pinched between a roller and the wall splits in two.",
        "rule_ja": "3つのローラーが壁すれすれを回り、だんだん速くなります。ローラーと壁にはさまれたボールは2個に増えます。",
        "ask_en": "How many seconds did you guess?", "ask_ja": "何秒かかると思った？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "multiply", "ボール 増える"],
    },
    "chime": {
        "en": ["A ball plays {song} on a glockenspiel", "{song}, one bounce at a time", "{song} but every bounce is a note"],
        "ja": ["ボールが鉄琴で「{songj}」を弾く", "1バウンド1音で「{songj}」", "鉄琴の上を跳ねて「{songj}」"],
        "rule_en": "Every bar is tuned to one note. The ball lands on the next bar exactly on the beat.",
        "rule_ja": "鍵盤は1枚ずつ音が決まっています。ボールは拍に合わせて、次の鍵盤へちょうど着地します。",
        "ask_en": "Which song should the ball play next?", "ask_ja": "次に弾いてほしい曲はコメントで。",
        "hash": ["#satisfying", "#classicalmusic"], "keys": ["glockenspiel", "music ball", "marble music", "鉄琴 ボール"],
    },
    "chime2": {
        "en": ["2 balls take turns playing {song}", "{song}, played by 2 balls", "Silver and gold play {song}"],
        "ja": ["2個のボールが交代で「{songj}」を弾く", "銀と金のボールで「{songj}」", "2個で弾く「{songj}」"],
        "rule_en": "Every bar is tuned to one note. The silver ball and the gold ball take turns: each lands on every "
                   "second bar, exactly on the beat, leaping over the other.",
        "rule_ja": "鍵盤は1枚ずつ音が決まっています。銀と金のボールが交代で、1枚おきの鍵盤へ拍ちょうどに着地し、"
                   "お互いを飛び越えながら進みます。",
        "ask_en": "Which song should they play next?", "ask_ja": "次に弾いてほしい曲はコメントで。",
        "hash": ["#satisfying", "#classicalmusic"], "keys": ["glockenspiel", "music ball", "marble music", "鉄琴 ボール"],
    },
    "towers": {
        "en": ["3 towers, 3 rules - who breaks floor 10 first?", "x3 per floor vs x2 per floor vs a huge head start",
               "Few balls that triple, or hundreds from the start?"],
        "ja": ["3つの塔、10階を最初に壊すのは？", "階ごとに3倍か、2倍か、最初から大勢か", "少数で3倍ずつ増えるか、最初から数百個か"],
        "rule_en": "Every hit takes 1 HP off the floor, and each floor is tougher than the one above. "
                   "The towers start with different numbers of balls and grow by different rules each time a floor breaks.",
        "rule_ja": "ボールが床に当たるたびに床の体力が1減り、下の階ほど固くなります。"
                   "塔ごとに最初の個数と、床を壊したときの増え方が違います。",
        "ask_en": "Which tower did you pick?", "ask_ja": "どの塔を選んだ？",
        "hash": ["#simulation", "#satisfying"], "keys": ["simulation race", "exponential growth", "tower", "倍々"],
    },
    "bricks2": {
        "en": ["1 strong ball vs 6 weak ones - who digs through first?", "Same bricks, different rules",
               "6 damage x1, 3 damage x2, or 1 damage x6?"],
        "ja": ["強い1個か、弱い6個か。先に掘り抜くのは？", "同じブロック、違う条件", "6ダメージ1個・3ダメージ2個・1ダメージ6個"],
        "rule_en": "Every lane has the same bricks. One lane gets a single ball that hits for 6, one gets two balls "
                   "that hit for 3, and one gets six balls that hit for 1. The first ball to reach the bottom wins.",
        "rule_ja": "どのレーンもブロックの並びは同じ。6ダメージのボール1個、3ダメージのボール2個、1ダメージのボール6個の3レーンで、"
                   "最初に下まで掘り抜いた色が勝ち。",
        "ask_en": "Which lane did you pick?", "ask_ja": "どのレーンを選んだ？",
        "hash": ["#brickbreaker", "#ballrace"], "keys": ["brick breaker", "ball race", "ブロック崩し", "レース"],
    },
    "hexarms": {
        "en": ["Squeezed = x2", "1 ball, 3 arms, 6 walls", "How fast does 1 ball become 320?"],
        "ja": ["潰されると2倍", "ボール1個、アーム3本、壁6枚", "1個が320個になるまで"],
        "rule_en": "Three arms spin on the corners of a hexagon. A ball squeezed between an arm and a wall splits in two.",
        "rule_ja": "六角形の角で3本のアームが回っています。アームと壁のあいだに挟まれて潰されたボールは2個に増えます。",
        "ask_en": "How many seconds did you guess?", "ask_ja": "何秒かかると思った？",
        "hash": ["#ballsimulation", "#asmr"], "keys": ["ball simulation", "asmr", "multiply", "ボール 増える"],
    },
    "beams": {
        # "title_by": "turn" = 題名を、シードでなく「その型が出た回数」（variants.turn_of）で選ぶ。続けて出る 2 本が同じ題名にならない。
        # 2026-12-31 から battle の番にも beams を出すので（next_post.SWAPS）、シードで選ぶと同じ題名が続く回が出る
        # （1/9 朝と 1/14 夜、1/17 昼・1/25 朝・1/30 夜）
        "title_by": "turn",
        "en": ["GREEN = x2, RED = gone", "Can 1 ball reach 300 before the red beam gets it?", "One beam doubles, one beam deletes"],
        "ja": ["緑で2倍、赤で消える", "赤い光線に消される前に、300個まで増える？", "増やす光線と、消す光線"],
        "rule_en": "Every time a ball crosses the green beam, it splits in two. A ball that touches the red beam disappears. "
                   "The red beam comes out once there are 10 balls, and the beams spin in opposite directions.",
        "rule_ja": "ボールが緑の光線を横切るたびに、必ず2個に増えます。赤の光線に触れたボールは消えます。"
                   "赤の光線はボールが10個になると伸びてきます。2本の光線は逆向きに回っています。",
        "ask_en": "Did you think it would make it?", "ask_ja": "300個まで行けると思った？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "multiply", "ボール 増える"],
    },
    "rps": {
        "en": ["Rock Paper Scissors - which one takes over?", "34 rocks, 34 papers, 34 scissors. One survives",
               "Everyone chases what they beat"],
        "ja": ["グー・チョキ・パー、最後に残るのは？", "グー34・チョキ34・パー34、残るのは1種類", "みんな、勝てる相手を追いかける"],
        "rule_en": "Every piece chases what it beats and runs from what beats it. A touch converts the loser. "
                   "It ends when only one kind is left.",
        "rule_ja": "どの駒も、勝てる相手を追いかけ、負ける相手から逃げます。触れられた側は相手の仲間に変わり、1種類だけになったら終わり。",
        "ask_en": "Which one did you pick?", "ask_ja": "どれを選んだ？",
        "hash": ["#simulation", "#rockpaperscissors"], "keys": ["rock paper scissors", "simulation", "battle", "じゃんけん"],
    },
    "rps2": {
        "en": ["Fire, Water, Leaf - which one takes over?", "Fire burns leaf, leaf drinks water, water stops fire",
               "34 flames, 34 drops, 34 leaves. One survives"],
        "ja": ["炎・水・葉、最後に残るのは？", "炎は葉を燃やし、葉は水を吸い、水は炎を消す", "炎34・水34・葉34、残るのは1種類"],
        "rule_en": "Fire burns leaf, leaf drinks water, water puts out fire. Every piece chases what it beats and runs from "
                   "what beats it. A touch converts the loser. It ends when only one kind is left.",
        "rule_ja": "炎は葉を燃やし、葉は水を吸い、水は炎を消します。どの駒も、勝てる相手を追いかけ、負ける相手から逃げます。"
                   "触れられた側は相手の仲間に変わり、1種類だけになったら終わり。",
        "ask_en": "Which one did you pick?", "ask_ja": "どれを選んだ？",
        "hash": ["#simulation", "#elements"], "keys": ["fire water leaf", "simulation", "battle", "3すくみ"],
    },
    "survive": {
        "en": ["Squeezed = -1 life. Last ball wins", "6 balls, 5 lives each, 3 rollers", "Pick a color before the rollers speed up"],
        "ja": ["潰されたらライフ-1。最後に残るのは？", "6個のボール、ライフ5、ローラー3つ", "ローラーが速くなる前に色を選んで"],
        "rule_en": "Three rollers run around the ring, faster and faster. A ball pinched between a roller and the wall "
                   "loses a life. The last ball left wins.",
        "rule_ja": "3つのローラーが壁ぎわを回り、だんだん速くなります。ローラーと壁にはさまれたボールはライフが1減り、最後に残った1個が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#ballrace", "#satisfying"], "keys": ["ball race", "last ball standing", "survival", "ボール サバイバル"],
    },
    "smash": {
        "en": ["Smashed = -1 life. Last ball wins", "6 balls, 4 lives each, 2 pistons", "Pick a color - who survives the pistons?"],
        "ja": ["叩かれたらライフ-1。最後に残るのは？", "6個のボール、ライフ4、ピストン2本", "色を選んで。ピストンから生き残るのは？"],
        "rule_en": "Two pistons take turns slamming the side walls. A ball caught between a piston and the wall "
                   "loses a life. The last ball left wins.",
        "rule_ja": "2本のピストンが左右の壁を交互に叩きます。ピストンと壁にはさまれたボールはライフが1減り、最後に残った1個が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#ballrace", "#satisfying"], "keys": ["ball race", "last ball standing", "survival", "ボール サバイバル"],
    },
    "fillwave": {
        "en": ["Wait for the wave", "Fill it up, then watch the colors line up", "Every wall hit = +1... until it's full"],
        "ja": ["いっぱいになったら、色の波", "埋め尽くしたあと、色がそろう", "壁に当たるたびに+1、いっぱいになるまで"],
        "rule_en": "Every ball that hits the wall adds one more. When the shape is full, a wave sorts the colors.",
        "rule_ja": "壁に当たるたびにボールが1個増えます。形がいっぱいになると、色の波が走って虹色に並びます。",
        "ask_en": "Which shape should be next?", "ask_ja": "次はどんな形がいい？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "fill", "ボール 増える"],
    },
    "fillwave2": {
        "en": ["Fill the shape, then wait for the wave", "Every wall hit = +1... until it's full", "1 ball fills the whole shape"],
        "ja": ["いっぱいになったら、色の波", "壁に当たるたびに+1、いっぱいになるまで", "ボール1個が形を埋め尽くす"],
        "rule_en": "Every ball that hits the wall adds one more. When the shape is full, a wave sorts the colors.",
        "rule_ja": "壁に当たるたびにボールが1個増えます。形がいっぱいになると、色の波が走って虹色に並びます。",
        "ask_en": "Which shape should be next?", "ask_ja": "次はどんな形がいい？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "fill", "ボール 増える"],
    },
    "blackhole": {
        "en": ["Don't fall in - last ball wins", "8 balls vs a growing black hole", "Pick a color before the hole gets bigger"],
        "ja": ["吸い込まれたら脱落。最後に残るのは？", "8個のボール対、育つブラックホール", "穴が大きくなる前に色を選んで"],
        "rule_en": "The black hole in the middle keeps growing and pulling. A ball that touches it is out. The last ball left wins.",
        "rule_ja": "まん中のブラックホールが育ちながらボールを引き寄せます。触れたボールは脱落。最後に残った1個が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#ballrace", "#blackhole"], "keys": ["ball race", "black hole", "survival", "ブラックホール"],
    },
    "bomb": {
        "en": ["Hot potato - don't hold the bomb", "Touch to pass the bomb - last ball wins", "8 balls, 1 bomb, 7 explosions"],
        "ja": ["爆弾を持ったまま時間切れで脱落。最後に残るのは？", "触れたら爆弾が移る。8個の生き残り戦", "8個のボールと1個の爆弾"],
        "rule_en": "There is one bomb. The ball holding it passes it on by touching another ball. "
                   "When the fuse runs out, the holder is out, and the bomb flies to the nearest ball. The last ball left wins.",
        "rule_ja": "爆弾は1個だけ。持っているボールが別のボールに触れると爆弾が移ります。"
                   "導火線が尽きたとき持っていた色が脱落し、爆弾は一番近いボールへ飛びます。最後に残った1個が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#ballrace", "#hotpotato"], "keys": ["ball race", "hot potato", "bomb", "survival", "爆弾"],
    },
    "plinko": {
        "en": ["Where do 600 balls land?", "600 balls, 12 rows of pegs", "Drop 600 balls and watch the shape appear"],
        "ja": ["600個のボール、どこに落ちる？", "600個のボールと12段の釘", "600個落とすと、形が現れる"],
        "rule_en": "600 balls drop from the same spot. Every peg sends a ball left or right, and they pile up in 13 slots. "
                   "At the end a color wave counts each slot.",
        "rule_ja": "600個のボールを同じ場所から落とします。釘に当たるたびに左右へ分かれ、下の13個の仕切りに積もります。"
                   "最後に色の波が1列ずつ数えます。",
        "ask_en": "Did you guess the shape?", "ask_ja": "どんな形になると思った？",
        "hash": ["#plinko", "#galtonboard"], "keys": ["plinko", "galton board", "satisfying", "ピンボール", "確率"],
    },
    "towers2": {
        "en": ["x{mul} per floor vs +{per} per second vs {big} from the start", "3 towers, 3 rules - who breaks floor {floors} first?",
               "x{mul} every floor, +{per} every second, or {big} from the start?"],
        "ja": ["{mul}倍ずつか、毎秒増えるか、最初から大勢か", "3つの塔、{floors}階を最初に壊すのは？", "{mul}倍ずつ・毎秒{per}個・最初から{big}個"],
        "rule_en": "Every hit takes 1 HP off the floor, and each floor is tougher than the one above. "
                   "One tower multiplies by {mul} on every floor, one gains {per} balls every second, "
                   "and one starts with {big} but never grows.",
        "rule_ja": "ボールが床に当たるたびに床の体力が1減り、下の階ほど固くなります。"
                   "階ごとに{mul}倍になる塔、毎秒{per}個ずつ増える塔、最初から{big}個で増えない塔の3つです。",
        "ask_en": "Which tower did you pick?", "ask_ja": "どの塔を選んだ？",
        "hash": ["#simulation", "#satisfying"], "keys": ["simulation race", "exponential growth", "tower", "倍々"],
    },
    "cannons": {
        "en": ["3 cannons, 3 rules - who breaks the wall first?", "x2 speed vs +1 cannon vs a head start",
               "One cannon that keeps doubling, or a whole row from the start?"],
        "ja": ["3つの砲台、壁を最初に壊すのは？", "速さ2倍か、1門ずつ増えるか、最初から多いか", "倍々で速くなる1門か、最初からずらりと並ぶか"],
        "rule_en": "Every shot takes 1 HP off the wall. One cannon doubles its fire rate on a timer, "
                   "one lane adds a cannon on a timer, and one lane starts with a full row that never grows.",
        "rule_ja": "1発で壁の体力が1減ります。1門だけで撃つ速さが倍々になる砲台、一定時間ごとに1門ずつ増える砲台、"
                   "最初から何門もあって増えない砲台の3つです。",
        "ask_en": "Which lane did you pick?", "ask_ja": "どのレーンを選んだ？",
        "hash": ["#simulation", "#satisfying"], "keys": ["simulation race", "exponential growth", "cannon", "倍々"],
    },
    "faces": {
        "en": ["16 faces vs 4096 faces", "Same cloth, more faces every time", "How many faces until it looks like cloth?"],
        "ja": ["16面と4096面、布はどう変わる？", "同じ布、面の数だけを増やしていく", "何面あれば布に見える？"],
        "rule_en": "The same square sheet is dropped five times. Only the number of faces changes: 16, 64, 256, 1024, 4096.",
        "rule_ja": "同じ大きさの四角い布を5回落とします。変えているのは面の数だけ（16・64・256・1024・4096）。",
        "ask_en": "Which one looked best to you?", "ask_ja": "どれが一番気持ちよかった？",
        "hash": ["#clothsimulation", "#3danimation"], "keys": ["cloth simulation", "3d simulation", "blender", "布 シミュレーション"],
    },
    "music": {
        "en": ["{song} but every bounce is a note", "A ball plays {song}", "{song} played by a bouncing ball"],
        "ja": ["ボールが跳ねると「{songj}」になる", "ボールが演奏する「{songj}」", "1バウンド1音で「{songj}」"],
        "rule_en": "Every time the ball hits a bar, it plays the next note.",
        "rule_ja": "ボールが板に当たるたびに、曲が1音ずつ進みます。",
        "ask_en": "Which song should the ball play next?", "ask_ja": "次に弾いてほしい曲はコメントで。",
        "hash": ["#bouncingball", "#classicalmusic"], "keys": ["bouncing ball music", "music ball", "ボール 演奏"],
    },
    "battle": {
        "en": ["Last ball standing wins", "6 balls, 1 survivor - pick one", "Which color survives?"],
        "ja": ["最後まで残るのは何色？", "6個のボール、生き残るのは1個だけ", "色を選んで。ボールのサバイバル"],
        "rule_en": "Six balls lose HP every time they collide. The arena keeps shrinking. Last one alive wins.",
        "rule_ja": "ぶつかるたびにHPが減る6個のボール。枠はだんだん狭くなり、最後に残った1個が勝ち。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#ballbattle", "#battleroyale"], "keys": ["ball battle", "battle royale", "ボール バトル", "サバイバル"],
    },
    "multiply": {
        # 題名は、その型が出た回数で選ぶ（beams の説明）。2026-12-31 から colorwar の番にも multiply を出すので、
        # シードで選ぶと 2 日おきに同じ題名が続く回が出る（12/31 昼と 1/2 昼）
        "title_by": "turn",
        "en": ["Every escape = 2 new balls", "1 ball becomes 220", "Each ball that escapes adds 2 more"],
        "ja": ["脱出するたびに2個増える", "1個のボールが220個になるまで", "逃げるたびに増えるボール"],
        "rule_en": "Every ball that escapes the ring spawns two more inside. It starts with one.",
        "rule_ja": "リングから1個脱出するたびに、中に2個増えます。最初は1個だけ。",
        "ask_en": "How many did you expect?", "ask_ja": "何個まで増えると思った？",
        "hash": ["#bouncingball", "#ballescape"], "keys": ["bouncing ball", "ball escape", "ボール 増殖", "増える"],
    },
    "rings": {
        "en": ["Can the ball escape 10 rings?", "10 spinning rings, 1 ball", "How long until it escapes?"],
        "ja": ["このボールは脱出できる？", "回るリング10枚から脱出", "脱出まで何秒かかる？"],
        "rule_en": "One ball, ten spinning rings, one gap in each.",
        "rule_ja": "回転する10重のリング。すき間を抜けるたびにリングが1枚消えます。",
        "ask_en": "Guess the time before it ends.", "ask_ja": "脱出まで何秒か、予想してから見て。",
        "hash": ["#ballescape", "#bouncingball"], "keys": ["ball escape", "bouncing ball", "ボール 脱出", "リング"],
    },
    "grow": {
        "en": ["Ball gets bigger every bounce ({shape})", "It grows until it fills the {shape}",
               "{song} but the ball keeps growing"],
        "ja": ["跳ねるたびに大きくなるボール（{shapej}）", "{shapej}いっぱいになるまで大きくなる", "跳ねるたびに「{songj}」が進む"],
        "rule_en": "The ball grows with every bounce, and every bounce plays the next note.",
        "rule_ja": "跳ねるたびにボールが大きくなり、当たるたびに曲が1音進みます。",
        "ask_en": "How many bounces did you guess?", "ask_ja": "何回で埋まると思った？",
        "hash": ["#bouncingball", "#oddlysatisfying"], "keys": ["bouncing ball", "growing ball", "ボール 大きくなる"],
    },
}
COPY.update({
    "fill": {
        "en": ["1 ball fills the whole circle", "It multiplies until the circle bursts",
               "How many balls fit in one circle?"],
        "ja": ["1個のボールが円を埋め尽くすまで", "増え続けて円が弾ける", "この円にボールは何個入る？"],
        "rule_en": "Every ball keeps splitting in two. The wedge grows until the circle can't hold them.",
        "rule_ja": "ボールが2個に分かれ続け、扇形が広がっていきます。円に入りきらなくなると弾けます。",
        "ask_en": "Guess the final count before it bursts.", "ask_ja": "弾けるまでに何個になるか、予想してから見て。",
        "hash": ["#ballsimulation", "#asmr"], "keys": ["ball simulation", "asmr", "multiply", "ボール 増える"],
    },
    "gear": {
        # "title_by": "cycle" = 題名を、シードでなく回の番号（variants.cycle_of）で選ぶ。続けて出る 2 本が同じ題名にならない。
        # 2026-12-29 から bomb の番にも gear を出すので（next_post.SWAPS）、シードで選ぶと同じ題名が続く回が出た
        # （12/17 夜と 12/29 昼、1/2 夜と 1/6 朝）。持ち主の返事（2026-12-25）:「直す」
        "title_by": "cycle",
        "en": ["Squeezed = x2", "1 ball, 2 arms, and a circle that fills up", "Every squeeze makes it worse"],
        "ja": ["挟まれると2倍", "ボール1個と2本のアーム、いっぱいになる円", "潰されるたびに増えていく"],
        "rule_en": "Two arms spin in opposite directions. A ball squeezed between them splits in two, "
                   "and the new balls take the color of that moment.",
        "rule_ja": "2本のアームが逆向きに回っています。すれ違うアームに挟まれて潰されたボールは2個に増え、その瞬間の色になります。",
        "ask_en": "Which color took over the most?", "ask_ja": "一番広がったのは何色？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "multiply", "ボール 増える"],
    },
    "chain": {
        "en": ["1 ball, 1,000 dots, 1 bomb", "One spark sets off 1,000 dots", "Watch the chain reaction reach the bomb"],
        "ja": ["1個のボールが、1,000個の点に火をつける", "火花1つで1,000個が連鎖", "連鎖が爆弾に届くまで"],
        "rule_en": "One ball drops onto the first dot. A dot that is hit pops and throws sparks, and every spark sets off the "
                   "dot it touches. The chain runs down the winding track until it reaches the bomb.",
        "rule_ja": "1個のボールが最初の点に落ちます。当たった点は弾けて火花を飛ばし、火花が触れた点も弾けます。"
                   "連鎖は折り返す帯をたどって、最後に爆弾へ届きます。",
        "ask_en": "Did you watch it to the end?", "ask_ja": "最後まで見た？",
        "hash": ["#chainreaction", "#satisfying"], "keys": ["chain reaction", "satisfying", "domino", "連鎖"],
    },
    "merge": {
        "en": ["Same number = merge. Can it reach 1024?", "2 + 2 = 4, 4 + 4 = 8 ... all the way to 1024", "Every merge doubles the number"],
        "ja": ["同じ数字がくっつくと倍。1024まで", "2と2で4、4と4で8…1024までいける？", "くっつくたびに数字が倍"],
        "rule_en": "Numbered balls drop from a nozzle that moves left and right. Two balls with the same number merge into one "
                   "with double the number. When 1024 appears, everything else bursts.",
        "rule_ja": "左右に動く口から、数字の付いたボールが落ちてきます。同じ数字どうしが触れると1個にまとまり、数字が倍になります。"
                   "1024ができたら、ほかの全部が弾けます。",
        "ask_en": "How long did you think it would take?", "ask_ja": "何秒かかると思った？",
        "hash": ["#satisfying", "#merge"], "keys": ["merge balls", "satisfying", "number merge", "数字 合体"],
    },
    "survive2": {
        "en": ["Small with 3 lives or big with 15 - who survives?", "Small, medium or big?", "3 lives vs 4 lives vs 15 lives"],
        "ja": ["小さくて弱いか、大きくて強いか。生き残るのは？", "小・中・大、どれが残る？", "ライフ3・4・15の生き残り戦"],
        "rule_en": "A ball squeezed between a roller and the wall loses 1 life. Small balls have 3 lives, medium 4, big 15 - "
                   "but the bigger the ball, the easier it is to catch. The last ball left wins.",
        "rule_ja": "ローラーと壁に挟まれるたびにライフが1減ります。小はライフ3、中は4、大は15。"
                   "ただし大きいほど挟まれやすい。最後に残った1個が勝ち。",
        "ask_en": "Which size did you pick?", "ask_ja": "どの大きさを選んだ？",
        "hash": ["#ballrace", "#survival"], "keys": ["ball race", "survival", "last one standing", "生き残り"],
    },
    "jackpot": {
        "en": ["3 dishes, 1 gold hole each - wait for the jackpot", "Which ball makes it through all 3 gold holes?",
               "Every ball gets 3 chances to miss"],
        "ja": ["3枚の皿、金の穴は1つずつ。大当たりを待つ", "金の穴を3回続けて通るのは何個目？", "どの玉にも、外れる機会が3回ある"],
        "rule_en": "Balls drop onto the top dish and circle down to a ring of holes. Only the gold hole leads to the next dish; "
                   "every other hole is a miss. A ball that finds the gold hole on all 3 dishes is the jackpot.",
        "rule_ja": "玉は上の皿に落ち、回りながら穴の輪へ下りていきます。次の皿へ進めるのは金の穴だけで、ほかの穴は外れ。"
                   "3枚とも金の穴に入った玉が大当たりです。",
        "ask_en": "How many balls did you think it would take?", "ask_ja": "何個目で当たると思いましたか？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "jackpot", "pachinko", "ボール 大当たり"],
    },
    "freeze": {
        "en": ["3 seconds to escape, or freeze", "Too slow = frozen. Which ball gets out?", "Every frozen ball gets in the way"],
        "ja": ["3秒で出られなかった玉は、その場で固まる", "遅い玉は固まる。何個目で出られる？", "固まった玉が、次の玉のじゃまをする"],
        "rule_en": "Each ball has 3 seconds to get out through the gap in the turning ring. "
                   "If it is too slow, it freezes right where it is and the next ball has to get past it.",
        "rule_ja": "玉は3秒のあいだに、回る輪のすき間から外へ出ないといけません。"
                   "間に合わなかった玉はその場で固まり、次の玉はそれをよけて進むことになります。",
        "ask_en": "Which ball did you think would make it?", "ask_ja": "何個目で出られると思った？",
        "hash": ["#bouncingball", "#oddlysatisfying"], "keys": ["bouncing ball", "escape", "frozen", "ボール 脱出"],
    },
    "tug": {
        "en": ["Who takes the whole field?", "x2 speed vs more cannons - tug of war", "Down to the last row - can it come back?"],
        "ja": ["陣地を全部取るのはどっち？", "速さ2倍 vs 門が多い。綱引き", "最後の1段まで押されて、巻き返せるか"],
        "rule_en": "Two sides shoot at each other. Every hit turns one cell of the field to the shooter's color. "
                   "One side starts slow but doubles its speed again and again; the other has more cannons. "
                   "Whoever takes the whole field wins.",
        "rule_ja": "上下の砲台が撃ち合います。1発当たるごとに、相手の陣地のマスが1つ自分の色に変わります。"
                   "片方は最初は遅く、撃つ速さが何度も2倍になります。もう片方は門の数が多い。陣地を全部取ったほうの勝ち。",
        "ask_en": "Did you think it would come back?", "ask_ja": "巻き返せると思った？",
        "hash": ["#simulation", "#satisfying"], "keys": ["simulation", "tug of war", "cannons", "綱引き シミュレーション"],
    },
    "bridge": {
        "en": ["How many balls until it breaks?", "Every 8th ball is a heavy one - will the bridge hold?", "Watch the load bar"],
        "ja": ["橋は何個まで耐えられる？", "8個に1個は重い玉。橋は耐えられるか", "上の目盛りが100%になったら切れる"],
        "rule_en": "Balls drop onto a hanging bridge one by one. Every 8th ball is a big heavy one. "
                   "The bar shows the strongest pull on the joints - at 100% the bridge snaps.",
        "rule_ja": "吊り橋に玉を1個ずつ落としていきます。8個に1個は大きくて重い玉。"
                   "上の目盛りは、つなぎ目にかかるいちばん強い力。100%になると橋が切れます。",
        "ask_en": "How many did you guess?", "ask_ja": "何個だと思った？",
        "hash": ["#physics", "#satisfying"], "keys": ["physics simulation", "bridge", "satisfying", "橋 シミュレーション"],
    },
    "wreck": {
        "en": ["Which hit knocks the king down?", "The wrecking ball gets 15% heavier every swing", "How long can the king stay on top?"],
        "ja": ["何回目で王様が落ちる？", "鉄球は1回ごとに15%ずつ重くなる", "王様はいつまで塔の上にいられるか"],
        "rule_en": "A wrecking ball swings into a brick tower. Every swing it gets 15% heavier. "
                   "The golden king sits on top - when he falls off, it is over.",
        "rule_ja": "振り子の鉄球が、れんがの塔にぶつかります。鉄球は1回ごとに15%ずつ重くなります。"
                   "てっぺんの金色の王様が塔から落ちたら終わり。",
        "ask_en": "Which hit did you guess?", "ask_ja": "何回目だと思った？",
        "hash": ["#physics", "#satisfying"], "keys": ["physics simulation", "wrecking ball", "satisfying", "鉄球 シミュレーション"],
    },
    "slice": {
        "en": ["1 cube, 15 cuts", "Every cut doubles the pieces", "15 cuts = 32,768 pieces"],
        "ja": ["立方体を15回切ると何個になる？", "切るたびに2倍。15回で32,768個", "1個の立方体を15回切る"],
        "rule_en": "A cube is cut 15 times. Every cut slices all pieces in half, so the count doubles each time: "
                   "2, 4, 8 ... 32,768. Then it all falls apart.",
        "rule_ja": "立方体を15回切ります。1回切るたびに、全部のかけらが半分になるので、数は2倍ずつ増えます。"
                   "2、4、8 … 32,768個。最後は崩れて山になります。",
        "ask_en": "Did you guess the final number?", "ask_ja": "最後の数、当てられた？",
        "hash": ["#3d", "#satisfying"], "keys": ["3d animation", "satisfying", "cube", "slicing", "立方体 切る"],
    },
    "escape": {
        "en": ["Can it escape before it gets too big?", "It grows every bounce - will it fit through the gap?",
               "Escape or too big?"],
        "ja": ["大きくなりすぎる前に抜けられるか", "跳ねるたびに大きくなる。すき間を通れる？", "抜けるか、大きくなりすぎるか"],
        "rule_en": "The ball grows with every bounce. The ring has one gap that keeps turning. "
                   "If the ball gets wider than the gap before it slips through, it is stuck.",
        "rule_ja": "ボールは跳ねるたびに大きくなります。輪には回り続けるすき間が1つ。"
                   "すき間を抜ける前にボールがすき間より大きくなったら、もう出られません。",
        "ask_en": "Escape or too big - what did you guess?", "ask_ja": "抜ける？大きくなりすぎる？どっちだと思った？",
        "hash": ["#bouncingball", "#oddlysatisfying"], "keys": ["bouncing ball", "growing ball", "escape", "ボール 脱出"],
    },
    "gear2": {
        "en": ["Squeezed = x2 ({arms} arms)", "1 ball, {arms} arms, {cap} balls", "More arms, more squeezing ({arms} arms)"],
        "ja": ["{arms}本のアームに潰されるたび2倍", "ボール1個と{arms}本のアーム、{cap}個まで", "アームが増えれば、潰される回数も増える（{arms}本）"],
        "rule_en": "{arms} arms spin, half of them each way. A ball squeezed between two arms that pass each other splits in two. "
                   "Every squeeze moves the color one step, so the color shows how often a ball was squeezed. "
                   "At {cap} balls the circle breaks.",
        "rule_ja": "{arms}本のアームが半分ずつ逆向きに回っています。すれ違うアームに挟まれて潰されたボールは2個に増えます。"
                   "潰されるたびに色が1段進むので、色を見ると何回潰されたかが分かります。{cap}個になると円が割れます。",
        "ask_en": "Which color took over the most?", "ask_ja": "一番広がったのは何色？",
        "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "multiply", "ボール 増える"],
    },
    "arms": {
        "en": ["Squeezed = x2", "1 ball, 4 spinning arms", "How fast does 1 ball become 320?"],
        "ja": ["潰されると2倍", "ボール1個と、回る4本のアーム", "1個が320個になるまで"],
        "rule_en": "Four arms spin on the corners of the box. A ball squeezed between an arm and a wall splits in two.",
        "rule_ja": "箱の四隅でアームが回っています。アームと壁のあいだに挟まれて潰されたボールは2個に増えます。",
        "ask_en": "How many seconds did you guess?", "ask_ja": "何秒かかると思った？",
        "hash": ["#ballsimulation", "#asmr"], "keys": ["ball simulation", "asmr", "multiply", "ボール 増える"],
    },
    "walls": {
        "en": ["First to the crown wins", "One step away... then a wall", "4 balls, 1 crown, and a lot of walls"],
        "ja": ["王冠に最初に着くのは何色？", "あと1歩で壁を置かれる", "4色のボールと1つの王冠"],
        "rule_en": "Each turn a ball either moves one square or places a wall. "
                   "Walls can slow rivals down but can never seal the crown off completely.",
        "rule_ja": "自分の番では「1マス進む」か「壁を1枚置く」。壁で相手を遠回りさせられますが、道を完全にふさぐことはできません。",
        "ask_en": "Which color did you pick?", "ask_ja": "何色を選んだ？",
        "hash": ["#boardgame", "#satisfying"], "keys": ["board game", "maze", "strategy", "壁 ゲーム"],
    },
    "walls2": {
        "en": ["First to cross wins", "One step away... then a wall", "Red vs Blue, 10 walls each"],
        "ja": ["先に渡りきるのは赤？青？", "あと1歩で壁を置かれる", "赤と青、壁は10枚ずつ"],
        "rule_en": "Each turn a ball either moves one square or places a wall. Red must reach the bottom edge, "
                   "Blue the top. Walls can force a detour but can never seal the path off completely.",
        "rule_ja": "自分の番では「1マス進む」か「壁を1枚置く」。赤は下の端、青は上の端を目指します。"
                   "壁で相手を遠回りさせられますが、道を完全にふさぐことはできません。",
        "ask_en": "Red or Blue - who did you pick?", "ask_ja": "赤と青、どっちを選んだ？",
        "hash": ["#boardgame", "#satisfying"], "keys": ["board game", "maze", "strategy", "壁 ゲーム"],
    },
    "rays": {
        "en": ["Light rays double every round", "1 light ray becomes 2048", "2048 light rays inside a mirror"],
        "ja": ["光線が倍々に増えていく", "1本の光が2048本になるまで", "鏡の中で2048本の光が作る模様"],
        "rule_en": "A pulse of light bounces around inside a mirrored shape. Every round doubles the number of rays.",
        "rule_ja": "鏡でできた器の中で、光が反射を繰り返します。回を重ねるごとに光線の数が2倍になります。",
        "ask_en": "Which round looked best?", "ask_ja": "何本のときが一番きれいだった？",
        "hash": ["#lightrays", "#oddlysatisfying"], "keys": ["light rays", "reflection", "caustics", "光 反射"],
    },
    "glass": {
        "en": ["Glass 100% - how long does it last?", "1 cannon vs a wall of glass",
               "Every miss comes back x2, x3, x4... or x10"],
        "ja": ["ガラス100%、いつ割れる？", "砲台1つ対ガラスの壁", "外れた弾は x2・x3・x4、ときどき x10 で戻ってくる"],
        "rule_en": "One cannon, always in the same spot. A ball that hits the glass breaks off a piece and disappears. "
                   "A ball that misses falls into a pocket, multiplies by its number, and gets fired again.",
        "rule_ja": "砲台はいつも同じ場所。ガラスに当たったボールは、かけらを削って消えます。"
                   "外れたボールはくぼみに落ち、その数字の分だけ増えて、もう一度撃たれます。",
        "ask_en": "How many balls at the end?", "ask_ja": "最後は何個になる？",
        "hash": ["#ballsimulation", "#asmr"], "keys": ["ball simulation", "asmr", "multiplier", "ガラス"],
    },
})
COMMON_HASH = ["#shorts", "#satisfying", "#simulation", "#物理演算", "#シミュレーション"]
COMMON_KEYS = ["shorts", "satisfying", "simulation", "physics simulation", "物理演算", "シミュレーション"]
WEAPON_JA = {"SWORD": "剣", "DAGGER": "短剣", "SPEAR": "槍", "HAMMER": "ハンマー"}


COPY["gearduel"] = {
    "en": ["{one} vs {two} - first to {cap} wins", "Which gear fills its circle first?", "Squeezed = x2. Two gears, one winner"],
    "ja": ["{onej} vs {twoj}、先に{cap}個になるのは？", "先に円をいっぱいにする歯車はどっち？", "挟まれると2倍。歯車2つの対決"],
    "rule_en": "Two circles, two gears. A ball squeezed between the arms splits in two. "
               "The gears differ in arm count, size and speed. The first circle to reach {cap} balls bursts and wins.",
    "rule_ja": "上下の円に、歯車が1つずつ。アームに挟まれて潰されたボールは2個に増えます。"
               "歯車は、アームの本数・大きさ・速さが違います。先に{cap}個に届いた円が割れて、勝ちです。",
    "ask_en": "Which one did you pick?", "ask_ja": "どっちを選んだ？",
    "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "gear", "race", "ボール 増える", "対決"],
}

COPY["threads"] = {
    "en": ["Split in two or grow bigger - which cuts faster?", "Every cut: x2 balls vs 1 bigger ball", "{rounds} rounds of strings. Many small balls or 1 big one?"],
    "ja": ["増える玉 vs 大きくなる玉、糸を先に切り終えるのは？", "切るたびに2個に増える vs 切るたびに大きくなる", "糸切り{rounds}ラウンド。小さい玉たくさん vs 大きい玉1個"],
    "rule_en": "Two circles with the same strings. A ball that touches a string cuts it and bounces off. "
               "In one circle the ball splits in two with every cut. In the other, a single ball grows with every cut "
               "(it moves about 3 times faster). "
               "Cut them all to start the next round. The first to clear {rounds} rounds wins.",
    "rule_ja": "上下の円に、同じ本数の糸。玉が糸に触れると、糸が切れて、玉は跳ね返ります。"
               "片方は切るたびに玉が2個に増え、もう片方は1個の玉が切るたびに大きくなります（こちらの玉は約3倍の速さで動きます）。"
               "全部切ると次のラウンド。先に{rounds}ラウンドを切り終えた円の勝ちです。",
    "ask_en": "Which one did you pick?", "ask_ja": "どっちを選んだ？",
    "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "cut the string", "race", "ボール 増える", "対決"],
}

COPY["bins"] = {
    "en": ["7 bins, big and small - which fills up first?", "Big bins get more balls. Small bins need fewer.", "Pick a bin before it fills up"],
    "ja": ["7つの箱、最初にいっぱいになるのは？", "深い箱ほど玉がよく入る。先にいっぱいになるのは？", "箱を1つ選んで、いっぱいになるのを待つ"],
    "rule_en": "Balls bounce down through the pegs into 7 bins. The middle bins catch the most balls but are the deepest; "
               "the edge bins rarely get one but are shallow. The first bin to fill up wins.",
    "rule_ja": "玉は釘の板を跳ねながら落ちて、7つの箱にたまります。まん中の箱ほど玉がよく入りますが、そのぶん深い。"
               "端の箱はめったに入りませんが浅い。最初にいっぱいになった箱の勝ちです。",
    "ask_en": "Which bin did you pick?", "ask_ja": "どの箱を選びましたか？",
    "hash": ["#ballsimulation", "#satisfying"], "keys": ["ball simulation", "satisfying", "galton board", "plinko", "ボール 箱"],
}
COPY["bins3d"] = COPY["bins"]
if engine.new_open("colorwar"):            # 新しい出だしは条件の数字が違う（sims_arena.TRAITS_FAST）。文面も合わせる
    COPY["colorwar"] = dict(
        COPY["colorwar"],
        en=["8 balls now, or x2 every 6 seconds?", "More balls or faster growth - which one wins?",
            "Each color starts with a different rule"],
        ja=["最初から8個か、6秒ごとに2倍か", "数が多い色と、増えるのが速い色。勝つのは？", "色ごとに条件が違う陣取り合戦"],
        rule_en="Each ball paints the tiles it touches. Every color starts with a different rule: "
                "8 balls that never grow, 5 balls +1 every 6s, 2 balls +1 every 3s, or 1 ball that doubles every 6s. "
                "The biggest territory when the timer ends wins.",
        rule_ja="ボールが触れたマスを自分の色に塗り替える陣取り合戦。色ごとに条件が違います："
                "8個で増えない／5個で6秒ごとに+1／2個で3秒ごとに+1／1個で6秒ごとに2倍。時間切れで一番広い色が勝ち。",
    )
COPY["gear3d"] = COPY["gear"]
COPY["jackpot3d"] = COPY["jackpot"]        # 3D 版は、題名と説明を 2D 版と共有する


def _fill(text, meta):
    song = meta.get("song") or {}
    a, _, b = (meta.get("title_extra") or " vs ").partition(" vs ")
    for key, val in (meta.get("fill") or {}).items():      # 回ごとに変わる数字（アームの本数、塔の条件など）
        text = text.replace("{" + key + "}", str(val))
    return (text.replace("{A}", a).replace("{B}", b)
            .replace("{Aj}", WEAPON_JA.get(a, a)).replace("{Bj}", WEAPON_JA.get(b, b))
            .replace("{song}", song.get("title", "")).replace("{songj}", song.get("title_ja", song.get("title", ""))))


def title_index(name, seed):
    """題名の一覧（COPY の "en"・"ja"）の何番目を使うか。ふつうは「シードを題名の数で割った余り」。
    "title_by": "cycle" を付けた型は、回の番号（variants.cycle_of。型の入れ替えで入った回は、前後と別の番号）で選ぶ。
    同じ型の続けて出る 2 本は番号が違うので、題名が 3〜5 個あれば、同じ題名が続かない。
    "title_by": "turn" を付けた型は、その型が出た回数（variants.turn_of）で選ぶ。続けて出る 2 本は必ず 1 つ違う。
    同じ型が、型の入れ替えで 2 つの番に出るときは、こちらが確実（昼の枠どうしが同じ周に入っても重ならない）。
    手で付けた小さいシード（1, 2, 3 …）は、その数が番号なので、どの選び方でも同じ題名になる。"""
    c = COPY[name]
    by = c.get("title_by")
    if by == "cycle":
        import variants
        return variants.cycle_of(seed, name) % len(c["en"])
    if by == "turn":
        import variants
        return variants.turn_of(seed, name) % len(c["en"])
    return int(seed) % len(c["en"])


def post_meta(name, meta, seed=0):
    """投稿に使う文面一式。

    タイトルは英語を基本にし、日本語版は YouTube の「翻訳」機能（localizations）で日本の視聴者にだけ出す。
    ハッシュタグは種類を表すものを先頭に置く（YouTube は先頭 3 個をタイトルの上に表示する）。"""
    c = COPY[name]
    k = title_index(name, seed)
    en, ja = _fill(c["en"][k], meta), _fill(c["ja"][k], meta)
    song = meta.get("song")
    credit_en = f"Music: {song['title']} / {song['composer']} (public domain, synthesized)" if song else ""
    credit_ja = f"曲: {song.get('title_ja', song['title'])}（{song['composer']}、著作権切れ。音は自作の合成音）" if song else ""
    tags_line = " ".join(dict.fromkeys(c["hash"] + COMMON_HASH))       # 同じタグを 2 回書かない
    desc_en = "\n".join(x for x in [_fill(c["rule_en"], meta), c["ask_en"], credit_en, "", tags_line] if x is not None)
    desc_ja = "\n".join(x for x in [_fill(c["rule_ja"], meta), c["ask_ja"], credit_ja, "", tags_line] if x is not None)
    desc_en = desc_en.replace("\n\n\n", "\n\n")
    desc_ja = desc_ja.replace("\n\n\n", "\n\n")
    # TikTok と X は世界向けに英語のみ。
    # X はタイムラインで動画の上に出る 1 行だけにする（ハッシュタグは X では効果が薄く、宣伝っぽく見える）
    tiktok = f"{en}\n{' '.join(dict.fromkeys(c['hash'] + ['#satisfying', '#simulation', '#fyp']))}"
    x_post = en
    return {"type": name, "label_ja": SIMS[name]["ja"], "title": en, "description": desc_en,
            "title_ja": ja, "description_ja": desc_ja, "tags": list(dict.fromkeys(c["keys"] + COMMON_KEYS)),
            "tiktok_caption": tiktok, "x_post": x_post}


def post_text(name, meta, duration, seed=0):
    m = post_meta(name, meta, seed)
    lines = ["【YouTube タイトル】", m["title"], "", "【YouTube 説明文】", m["description"], "",
             "【日本語版のタイトル】", m["title_ja"], "", "【日本語版の説明文】", m["description_ja"], "",
             "【TikTok の説明欄】", m["tiktok_caption"], "", "【X の投稿文】", m["x_post"], "",
             f"長さ: {duration:.1f}秒 / 結果: {meta.get('result', '-')}", ""]
    return "\n".join(lines)
