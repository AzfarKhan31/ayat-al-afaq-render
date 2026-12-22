#!/bin/bash
set -euo pipefail
S=$1
P=${2:-}
sudo mkdir -p /home/user/workspace && sudo chown -R "$USER" /home/user
mkdir -p /home/user/workspace/qgen/cache /home/user/workspace/qgen/out/long /home/user/workspace/nufais/audio /home/user/workspace/nufais/timing
cp align2.py fetch.py align_shard.py rc.py repdetect.py repconfirm.py /home/user/workspace/qgen/
gh release download inputs -p "${P}audio-$S.mp3" -p "${P}timing-$S.json" -p "cache-s$S.json" -D in
# the runner is single-use: the selected reciter's files go in the standard path
cp in/${P}audio-$S.mp3 /home/user/workspace/nufais/audio/$S.mp3
cp in/${P}timing-$S.json /home/user/workspace/nufais/timing/$S.json
cp in/cache-s$S.json /home/user/workspace/qgen/cache/s$S.json
curl -fsSL -o ff.tar.xz https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz
mkdir -p ff && tar -xf ff.tar.xz -C ff --strip-components=1 && echo "$PWD/ff/bin" >> "$GITHUB_PATH"
