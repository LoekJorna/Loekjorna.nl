#!/bin/zsh
# Dubbelklik om je website te beheren. Sluit dit venster om te stoppen.
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
lsof -ti tcp:8765 | xargs kill 2>/dev/null
python3 beheer/server.py
