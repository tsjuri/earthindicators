#!/usr/bin/env bash
# The share links and preview images (og/, s/, c/ and the language links fr/, es/, nl/ ...) are made by the card
# workflows and live on their own branch, "cards", which always holds exactly one commit: each update replaces it.
# So old images never pile up in the repository's history. The site is published from main plus the cards branch
# (.github/workflows/deploy.yml).
#
#   bash scripts/cards.sh pull              put the current cards into this folder (over any older copies)
#   bash scripts/cards.sh push "message" PATH...
#                                           on the cards branch, replace PATH (folders, files or patterns such as
#                                           'og/*.png') with the copies here and keep everything else; patterns in quotes
#   bash scripts/cards.sh langs             the languages besides English (i18n.js READY), e.g. "fr es nl"
# Run from the repo root.
set -euo pipefail
shopt -s nullglob

case "${1:-}" in
  langs)
    python3 -c "import re; r=re.search(r'READY = \[([^\]]*)\]', open('i18n.js', encoding='utf-8').read()).group(1); print(' '.join(l for l in re.findall(r\"'(\w+)'\", r) if l != 'en'))"
    ;;
  pull)
    if git fetch -q --depth=1 origin cards 2>/dev/null; then
      git archive FETCH_HEAD | tar -x
      echo "cards: $(git rev-parse --short FETCH_HEAD)"
    else
      echo "no cards branch yet"
    fi
    ;;
  push)
    msg=$2; shift 2
    export GIT_AUTHOR_NAME=github-actions GIT_AUTHOR_EMAIL=actions@users.noreply.github.com
    export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL
    root=$PWD
    for try in 1 2 3 4 5; do
      tmp=$(mktemp -d); old=""
      if git fetch -q --depth=1 origin cards 2>/dev/null; then
        old=$(git rev-parse FETCH_HEAD); git archive FETCH_HEAD | tar -x -C "$tmp"
      fi
      for p in "$@"; do
        (cd "$tmp" && for x in $p; do rm -rf "$x"; done)           # the old version of this path
        for x in $p; do cp -a --parents "$x" "$tmp/"; done          # the new one
      done
      idx=$(mktemp -u)
      tree=$(cd "$tmp" && GIT_INDEX_FILE=$idx git --git-dir="$root/.git" --work-tree="$tmp" add -A . &&
             GIT_INDEX_FILE=$idx git --git-dir="$root/.git" write-tree)
      rm -f "$idx"
      if [ -n "$old" ] && [ "$tree" = "$(git rev-parse "$old^{tree}")" ]; then
        echo "cards: nothing changed"; rm -rf "$tmp"; exit 0
      fi
      commit=$(git commit-tree "$tree" -m "$msg")
      # only if nobody replaced the branch meanwhile (another card workflow); otherwise start again from theirs
      if git push -q --force-with-lease="refs/heads/cards:$old" origin "$commit:refs/heads/cards"; then
        echo "cards: $(git rev-parse --short "$commit") ($msg)"; rm -rf "$tmp"; exit 0
      fi
      rm -rf "$tmp"; echo "cards branch changed meanwhile; trying again ($try)"; sleep $((try * 10))
    done
    echo "could not update the cards branch"; exit 1
    ;;
  *)
    sed -n '2,13p' "$0"; exit 2
    ;;
esac
