#!/usr/bin/env bash
# Only run in the main-branch publication job. No release is overwritten or retagged.
set -euo pipefail
repo='mikhaeelatefrizk/evidarium'
[[ "$GITHUB_REPOSITORY" == "$repo" && "$GITHUB_REF" == 'refs/heads/main' ]]
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
version="$(jq -er .version package.json)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
tag="v$version"
notes="docs/release-$version.md"
test -s "$notes"
jq -e --arg v "$version" --arg c "$GITHUB_SHA" '
  .version == $v and .commit == $c and
  ([.artifacts[].file] | sort) == ["evidarium-local.zip","evidarium-source.zip"]' release-output/checksums.json >/dev/null
(cd release-output && jq -r '.artifacts[] | "\(.sha256)  \(.file)"' checksums.json | sha256sum --check --strict)
# A newer release always wins. Never replace an existing tag, even on retry.
head="$(gh api "repos/$repo/commits/main" --jq .sha)"
[[ "$head" == "$GITHUB_SHA" ]] || { echo "The branch advanced. Recheck the current head."; exit 1; }
if git ls-remote --exit-code --refs "https://github.com/$repo.git" "refs/tags/$tag" >"$RUNNER_TEMP/evidarium-tag"; then
  [[ "$(cut -f1 "$RUNNER_TEMP/evidarium-tag")" == "$GITHUB_SHA" ]] || { echo "Existing tag targets a different commit."; exit 1; }
else
  rc=$?
  [[ "$rc" == 2 ]] || exit "$rc"
  gh release create "$tag" --repo "$repo" --target "$GITHUB_SHA" --title "Evidarium $version" \
    --notes-file "$notes" --latest release-output/{evidarium-local.zip,evidarium-source.zip,checksums.json}
fi

# Check the bytes served back by the release route, including the checksums.
test "$(gh api "repos/$repo/releases/latest" --jq .tag_name)" = "$tag"
dest="$(mktemp -d "$RUNNER_TEMP/released.XXXXXXXX")"
gh release download "$tag" --repo "$repo" -D "$dest" -p 'evidarium-*.zip' -p 'checksums.json'
for file in evidarium-local.zip evidarium-source.zip checksums.json; do
  if [[ "$file" == checksums.json ]]; then
    diff -u <(jq -S . "release-output/$file") <(jq -S . "$dest/$file")
  else
    cmp "release-output/$file" "$dest/$file"
  fi
done
echo "Verified the three downloads for $tag."
