#!/usr/bin/env bash
set -euo pipefail

tag=${1:?Expected an npm-v tag}
repo=${GITHUB_REPOSITORY:?Missing GitHub repository}
[[ "$tag" =~ ^npm-v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]] || { echo "Invalid npm tag: $tag" >&2; exit 1; }
version=${tag#npm-v}
git show "refs/tags/$tag:package.json" | jq -e --arg v "$version" '.name == "pstack-orca" and .version == $v' >/dev/null
if gh release view "$tag" --repo "$repo" --json url; then
  exit 0
fi

# Public registry metadata can lag a successful publish by several minutes.
for attempt in {1..20}; do
  if latest=$(curl -fsS --max-time 10 "https://registry.npmjs.org/pstack-orca?check=$(date +%s)" |
      jq -er --arg v "$version" 'select(.versions[$v].version == $v) | ."dist-tags".latest'); then
    break
  fi
  echo "Waiting for pstack-orca@$version on npm ($attempt/20)"
  sleep 15
done
[[ -n "$latest" ]] || { echo "Version unavailable on npm" >&2; exit 1; }

notes=".github/releases/$version.md"
title="pstack-orca $version"
previous=$(git describe --tags --match 'npm-v[0-9]*' --abbrev=0 "$tag^" 2>/dev/null || true)
body=$(mktemp)
trap 'rm -f "$body"' EXIT
if [[ -s "$notes" ]]; then
  heading=$(head -n 1 "$notes")
  title+=" · ${heading#\# }"
  tail -n +2 "$notes" > "$body"
else
  git log --first-parent --format='- %s (%h)' "${previous:+$previous..}$tag" > "$body"
fi
{
  printf '\n### 安装此版本\n\n    npx --yes pstack-orca@%s install\n\n' "$version"
  printf '[npm 包](https://www.npmjs.com/package/pstack-orca/v/%s)' "$version"
  if [[ -n "$previous" ]]; then
    printf ' · [完整变更](https://github.com/%s/compare/%s...%s)' "$repo" "$previous" "$tag"
  fi
  printf '\n'
} >> "$body"

flags=(--latest=false)
if [[ "$version" == *-* ]]; then
  flags+=(--prerelease)
elif [[ "$version" == "$latest" ]]; then
  flags=(--latest)
fi
gh release create "$tag" --repo "$repo" --verify-tag --title "$title" --notes-file "$body" "${flags[@]}"
