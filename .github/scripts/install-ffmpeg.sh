#!/usr/bin/env bash
# ffmpeg を入れる（投稿の post-video.yml と、作り置きの prepare-videos.yml が使う）。
#
# なぜ: 毎回 apt-get で取り寄せていたら、配布元の混み具合で数分〜18 分待たされ、投稿が遅れた
#       （2026-12-15 に 8 分、12/23 夜に 18 分、12/24 朝に 4 分）。
# どうする: 一度取り寄せた物（.deb）を ~/ffmpeg-debs に残し、ワークフロー側の actions/cache が次の実行へ渡す。
#           次からは、その .deb を通信なしで入れる。
#   ・取っておいた物がない、または入れられなかったときは、今までどおり apt-get で取り寄せる（遅くなるだけで、止まらない）
#   ・最後に、ffmpeg と ffprobe が動くことを確かめる。動かなければ 0 以外で終わる
set -u
export DEBIAN_FRONTEND=noninteractive
DEBS="${FFMPEG_DEBS:-$HOME/ffmpeg-debs}"

works() { ffmpeg -version >/dev/null 2>&1 && ffprobe -version >/dev/null 2>&1; }

if works; then
  echo "ffmpeg: もう入っている"
  exit 0
fi

if ls "$DEBS"/*.deb >/dev/null 2>&1; then
  n=$(ls "$DEBS"/*.deb | wc -l)
  if sudo -E dpkg -i "$DEBS"/*.deb >/tmp/ffmpeg-dpkg.log 2>&1 && works; then
    echo "ffmpeg: 前に取り寄せた物を入れた（${n} 個。通信なし）"
    exit 0
  fi
  echo "::warning::取っておいた ffmpeg を入れられなかったので、取り寄せ直します"
  tail -n 5 /tmp/ffmpeg-dpkg.log || true
  sudo rm -rf "$DEBS"
fi

mkdir -p "$DEBS/partial"
sudo apt-get update -qq
# --fix-broken: 上で入れかけて止まった物があっても、そろえ直す。Dir::Cache::archives: 取り寄せた .deb を $DEBS に残す
sudo -E apt-get install -y -qq --fix-broken \
  -o Dir::Cache::archives="$DEBS/" -o APT::Sandbox::User=root ffmpeg
sudo rm -rf "$DEBS/partial" "$DEBS/lock"
sudo chown -R "$(id -u):$(id -g)" "$DEBS" 2>/dev/null || true

if ! works; then
  echo "::error::ffmpeg を入れられませんでした"
  exit 1
fi
echo "ffmpeg: 取り寄せて入れた（$(ls "$DEBS"/*.deb 2>/dev/null | wc -l) 個を、次のために残した）"
