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
curl -fsSL --retry 3 -o ff.tar.xz https://github.com/AzfarKhan31/ayat-al-afaq-render/releases/download/inputs/ffmpeg-8.1-linux64-gpl.tar.xz
echo "f677b65bcfac45f9bb4e9bccef3394fccb516ca63fdc002e9256bd034dd5105d  ff.tar.xz" | sha256sum -c -
mkdir -p ff && tar -xf ff.tar.xz -C ff --strip-components=1 && echo "$PWD/ff/bin" >> "$GITHUB_PATH"
