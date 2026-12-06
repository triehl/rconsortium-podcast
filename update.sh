#!/usr/bin/env bash
# Update the R Consortium + posit::conf podcast feed: download new videos from
# each source, rebuild the feed (20 newest per source), sync the GitHub release,
# and push docs/feed.xml.
# Usage: ./update.sh [--cookies firefox|chrome]
set -euo pipefail

OWNER=triehl
REPO=rconsortium-podcast
# Sources. build_feed.py tells them apart by playlist_id (see PLAYLIST_SOURCES).
SOURCES=(
  https://www.youtube.com/@rconsortium/videos
  "https://www.youtube.com/playlist?list=PLNjMehEh2qT0"   # posit::conf(2026)
)
KEEP=20

cd "$(dirname "$(readlink -f "$0")")"
export PATH="$HOME/.local/bin:$PATH"

cookies=()
if [[ "${1:-}" == "--cookies" && -n "${2:-}" ]]; then
  cookies=(--cookies-from-browser "$2")
fi

echo "==> Updating yt-dlp"
pipx upgrade yt-dlp >/dev/null 2>&1 || echo "    (yt-dlp upgrade skipped)"

echo "==> Downloading new videos"
mkdir -p audio
yt-dlp --playlist-end "$KEEP" \
  --match-filter "live_status != is_upcoming & live_status != is_live" \
  -f bestaudio -x --audio-format mp3 --audio-quality 96K \
  --postprocessor-args "ExtractAudio:-ac 1" \
  --write-info-json --download-archive audio/archive.txt \
  --sleep-interval 3 --max-sleep-interval 8 \
  "${cookies[@]}" \
  -o "audio/%(id)s.%(ext)s" \
  "${SOURCES[@]}"

echo "==> Building feed"
python3 build_feed.py "$OWNER" "$REPO"

echo "==> Syncing release assets"
existing=$(gh release view episodes --json assets -q '.assets[].name')
for f in audio/*.mp3; do
  n=$(basename "$f")
  if ! grep -qxF "$n" <<<"$existing"; then
    echo "    uploading $n"
    gh release upload episodes "$f"
  fi
done
for n in $existing; do
  if [[ ! -f "audio/$n" ]]; then
    echo "    deleting $n"
    gh release delete-asset episodes "$n" -y
  fi
done

echo "==> Publishing feed"
git add docs
if git diff --cached --quiet; then
  echo "    No new episodes. Feed unchanged."
else
  git commit -q -m "Update feed $(date +%F)"
  git push -q
  echo "    Pushed. Feed: https://$OWNER.github.io/$REPO/feed.xml"
fi
