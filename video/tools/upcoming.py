#!/usr/bin/env python3
"""upcoming.py — これから投稿される動画の一覧（日付・枠・型・シード・何周目か）

  python video/tools/upcoming.py          次の 14 本
  python video/tools/upcoming.py 30       次の 30 本

見本を作るときに使う: ここに出たシードで作れば、その回に実際に出る「形・色・数字の組」になる
（例: python video/make.py gear2 --seed 202612150）。「周」は variants.py が組を選ぶのに使う番号。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import next_post       # noqa: E402
import variants        # noqa: E402


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    for name, seed, day in next_post.upcoming(n):
        print(f"{day}  {next_post.slot_name(seed)}  {name:10} シード {seed:<10}  周 {variants.cycle_of(seed, name)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
