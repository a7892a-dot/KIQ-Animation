#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
tools_dir=${KIQ_COMPARE_TOOLS:-"$(dirname "$repo")/tools"}
mkdir -p "$tools_dir"
tools_dir=$(cd "$tools_dir" && pwd)
archive="$tools_dir/rife-20221029.zip"
if ! test -f "$archive"; then
  curl --fail --location --retry 2 -o "$archive" https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-ubuntu.zip
fi
printf '%s  %s\n' 1e2c7ee7fa7daa326542d50622f0afedc80cf6f1858bda411d16385ffa5cdf68 "$archive" | sha256sum -c
unzip -nq "$archive" '*rife-v4.6/*' '*/rife-ncnn-vulkan' '*/LICENSE' -d "$tools_dir/rife"
eb="$tools_dir/ebsynth"
if ! test -d "$eb/.git"; then
  git clone https://github.com/jamriska/ebsynth.git "$eb"
  git -C "$eb" checkout --detach 2f5c97c0c21a86bb7334dee61453623e6a3d41c3
fi
test "$(git -C "$eb" rev-parse HEAD)" = 2f5c97c0c21a86bb7334dee61453623e6a3d41c3
(cd "$eb" && sh build-linux-cpu_only.sh)
