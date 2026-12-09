#!/bin/sh
# Regenera los links de YouTube de lista.m3u y los sube a GitHub.
# Lo dispara el crontab del host: docker compose run --rm refresh
set -eu
REPO_URL="git@github.com:MauroDanielCaruso/iptv.git"
export GIT_SSH_COMMAND="ssh -i /secrets/deploy_key -o IdentitiesOnly=yes"

echo "== $(date -Iseconds)"
# YouTube cambia seguido: siempre la última versión de yt-dlp.
pip install -q --no-cache-dir --root-user-action=ignore -U "yt-dlp[default]" || true

if [ ! -d /repo/.git ]; then
  git clone -q "$REPO_URL" /repo
fi
cd /repo
git config user.name "iptv-refresh (LXC)"
git config user.email "iptv-refresh@users.noreply.github.com"
git fetch -q origin main
git reset -q --hard origin/main

python3 scripts/iptv_refresh_youtube.py --apply

if git diff --quiet -- lista.m3u; then
  echo "sin cambios"
  exit 0
fi
git add lista.m3u
git commit -q -m "chore(iptv): refresh YouTube live URLs"
git push -q origin HEAD:main
echo "push ok"
