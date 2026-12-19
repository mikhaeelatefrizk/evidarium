#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
rev=8ac40b023e0a49f55cdd5b599841ea46d0503ec9
archive_sha=9399fbe222a83000dde64093b837a7eaa6d22c11b80e35c6fb724ec910a692a1
mkdir upstream
curl --fail --silent --show-error --retry 2 --max-time 120 \
  "https://codeload.github.com/StractOrg/stract/tar.gz/$rev" -o source.tar.gz
echo "$archive_sha  source.tar.gz" | sha256sum -c -
tar -xzf source.tar.gz --strip-components=1 --no-same-owner -C upstream
python3 "$here/prepare.py"
export SWAGGER_UI_DOWNLOAD_URL="file://$PWD/offline.zip"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_DEV_INCREMENTAL=false
export CARGO_PROFILE_DEV_DEBUG_ASSERTIONS=false CARGO_PROFILE_DEV_STRIP=symbols
export CARGO_PROFILE_DEV_OVERFLOW_CHECKS=true
export CARGO_NET_RETRY=3
rustup toolchain install 1.85.1 --profile minimal
(
  cd upstream
  cargo +1.85.1 build --locked -j 4 -p stract --bin research
)
cp upstream/target/debug/research .
du -h research
ldd research
test "$(stat -c %s research)" -lt 190000000
python3 "$here/check.py"
max="$(objdump -T research | grep -oE 'GLIBC_[0-9.]+' | sort -V | tail -n1)"
echo "Maximum required symbol $max"
test "$(printf '%s\n' "$max" GLIBC_2.34 | sort -V | tail -n1)" = GLIBC_2.34
sha256sum research > research.sha256
cat research.sha256
