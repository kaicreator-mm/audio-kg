#!/usr/bin/env bash
# Create the R28 clone on V100 from a full bundle (no network): the clone at
# the integration head in its own directory, no remote afterwards, every pin
# re-hashed from real bytes. Reads only outside its own directory.
#   usage: ssh cc@192.168.100.200 'bash -s -- <head> <tree> <bundle name> <bundle sha256>' < this script
set -ux
HEAD_SHA="${1:?head}"; TREE_SHA="${2:?tree}"; BUNDLE="${3:?bundle name}"; BSHA="${4:?bundle sha256}"
R=/home/cc/audio-kg-full-two-r10/operator/research-r28
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
umask 077
[ -e "$R/repo" ] && abort "clone exists; this script only creates it"
mkdir -m 700 -p "$R" "$R/incoming"
[ "$(sha256sum "$R/incoming/$BUNDLE" | cut -c1-64)" = "$BSHA" ] || abort "bundle sha differs"
git clone --quiet --no-checkout "$R/incoming/$BUNDLE" "$R/repo" || abort clone
git -C "$R/repo" checkout --quiet --detach "$HEAD_SHA" || abort checkout
git -C "$R/repo" remote remove origin || abort "remote removal"
[ "$(git -C "$R/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$R/repo" status --porcelain)" ] && [ -z "$(git -C "$R/repo" remote)" ] || abort "clone not clean or has a remote"
echo "identity ok: head=$HEAD_SHA tree=$TREE_SHA"
echo "harness_sha256=$(sha256sum "$R/repo/tools/music-analysis/research/engine_gpu_differential.py" | cut -c1-64)"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
ls "$R" | tr '\n' ' '; echo
