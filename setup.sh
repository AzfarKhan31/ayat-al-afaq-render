#!/bin/bash
# Same Chrome build and ffmpeg major version as the original workspace renderer.
set -euo pipefail
cd "$HOME"
npm init -y >/dev/null
npm i --silent puppeteer-core@25.14.0 @puppeteer/browsers@2
npx --yes @puppeteer/browsers install chrome-headless-shell@152.0.7977.30 --path "$HOME/chs" >/dev/null
CH=$(find "$HOME/chs" -type f -name chrome-headless-shell | head -1)
curl -fsSL -o ff.tar.xz https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz
mkdir ff && tar -xf ff.tar.xz -C ff --strip-components=1
echo "$HOME/ff/bin" >> "$GITHUB_PATH"
echo "CHROME_EXE=$CH" >> "$GITHUB_ENV"
echo "PUPPETEER_CORE=$HOME/node_modules/puppeteer-core" >> "$GITHUB_ENV"
