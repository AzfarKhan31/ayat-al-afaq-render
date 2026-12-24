#!/bin/bash
# Same Chrome build and ffmpeg major version as the original workspace renderer.
set -euo pipefail
cd "$HOME"
npm init -y >/dev/null
npm i --silent puppeteer-core@25.14.0 @puppeteer/browsers@2
npx --yes @puppeteer/browsers install chrome-headless-shell@152.0.7977.30 --path "$HOME/chs" >/dev/null
CH=$(find "$HOME/chs" -type f -name chrome-headless-shell | head -1)
curl -fsSL --retry 3 -o ff.tar.xz https://github.com/AzfarKhan31/ayat-al-afaq-render/releases/download/inputs/ffmpeg-8.1-linux64-gpl.tar.xz
echo "f677b65bcfac45f9bb4e9bccef3394fccb516ca63fdc002e9256bd034dd5105d  ff.tar.xz" | sha256sum -c -
mkdir ff && tar -xf ff.tar.xz -C ff --strip-components=1
echo "$HOME/ff/bin" >> "$GITHUB_PATH"
echo "CHROME_EXE=$CH" >> "$GITHUB_ENV"
echo "PUPPETEER_CORE=$HOME/node_modules/puppeteer-core" >> "$GITHUB_ENV"
