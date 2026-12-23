#!/usr/bin/env bash
# Publishes a version. Run by .github/workflows/publish.yml, which checks the code first.
#
#   publish.sh beta             a pre-release from the beta branch, numbered automatically
#   publish.sh release X.Y.Z    a normal release from main
#
# CHANGELOG (optional) replaces the list of changes made from the commits.
set -euo pipefail
cd "$(dirname "$0")/.."

kind="$1"
integration=custom_components/notification_history
latest="$(git tag -l 'v*' | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -n 1 || true)"

if [[ "$kind" == beta ]]; then
  # The next patch version plus the commit count, such as 0.1.1b24: newer than the latest
  # release, older than whichever release comes next.
  count="$(git rev-list --count HEAD)"
  if [[ -n "$latest" ]]; then
    IFS=. read -r a b c <<< "${latest#v}"
    version="$a.$b.$((c + 1))b$count"
  else
    version="$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["version"])' "$integration/manifest.json")b$count"
  fi
  if git rev-parse -q --verify "refs/tags/v$version" > /dev/null; then
    echo "v$version is already published."
    exit 0
  fi
elif [[ "$kind" == release ]]; then
  version="${2:-}"
  if [[ ! "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "::error::The version must look like 1.2.3, got: $version"
    exit 1
  fi
  if [[ -n "$latest" && "$(printf '%s\n' "$latest" "v$version" | sort -V | tail -n 1)" != "v$version" || "$latest" == "v$version" ]]; then
    echo "::error::$version must be higher than the latest release, ${latest#v}."
    exit 1
  fi
else
  echo "Usage: publish.sh beta | release X.Y.Z" >&2
  exit 2
fi
tag="v$version"

# The changelog comes first, so it doesn't include the version commit below
notes="${CHANGELOG:-}"
if [[ -z "$notes" ]]; then
  since="$latest"
  if [[ "$kind" == beta ]]; then since=origin/main; fi
  notes="$(python3 -I scripts/changelog.py --since "$since" --path custom_components)"
fi

# Home Assistant reads the version from the tagged files
sed -i -E "s/(\"version\": \")[^\"]+/\1$version/" "$integration/manifest.json"
sed -i -E "s/^(VERSION: Final = \")[^\"]+/\1$version/" "$integration/const.py"
grep -qF "\"version\": \"$version\"" "$integration/manifest.json"
grep -qF "VERSION: Final = \"$version\"" "$integration/const.py"
if ! git diff --quiet; then
  git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
    commit -qam "Version $version" -m "Changelog: none"
fi

git tag "$tag"
if [[ "$kind" == beta ]]; then
  # Only the tag: the beta branch keeps the commits that were pushed to it
  git push origin "$tag"
  gh release create "$tag" --verify-tag --title "$version (beta)" --notes "$notes" --prerelease --latest=false
else
  git push --atomic origin HEAD:main "$tag"
  gh release create "$tag" --verify-tag --title "$version" --notes "$notes" --latest
  latest="$tag"
fi

# From 1.0 on, everything before 1.0 counts as a beta too, so mark those as pre-releases.
if [[ -n "$latest" && "$latest" != v0.* ]]; then
  gh release list --limit 1000 --json tagName,isPrerelease --jq '.[] | select(.isPrerelease | not) | .tagName' |
    { grep -E '^v0\.|^v[0-9.]+b[0-9]+$' || true; } |
    while read -r old; do
      gh release edit "$old" --prerelease < /dev/null
      echo "Marked $old as a pre-release."
    done
fi
echo "Published $tag."
