#!/usr/bin/env bash
# Advance the R27 clone on V100 to a successor head from a bundle: no network,
# verified at both ends. Read-only for everything else on the host.
#   usage: akg-v100-r27-advance.sh <head> <tree> <bundle name> <bundle sha256>
set -ux
HEAD_SHA="${1:?head}"; TREE_SHA="${2:?tree}"; BUNDLE="${3:?bundle name}"; BSHA="${4:?bundle sha256}"
R27=/home/cc/audio-kg-full-two-r10/operator/research-r27
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || abort "clone not clean before the fetch"
[ "$(sha256sum "$R27/incoming/$BUNDLE" | cut -c1-64)" = "$BSHA" ] || abort "bundle sha differs"
echo "before: head=$(git -C "$R27/repo" rev-parse HEAD) tree=$(git -C "$R27/repo" rev-parse 'HEAD^{tree}')"
( cd "$R27/incoming" && git -C "$R27/repo" fetch -q "$PWD/$BUNDLE" HEAD ) || abort "bundle fetch"
git -C "$R27/repo" checkout -q --detach "$HEAD_SHA" || abort checkout
[ "$(git -C "$R27/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R27/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || abort "clone not clean"
echo "identity ok: head=$HEAD_SHA tree=$TREE_SHA"
echo "gpu=$(nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader | tr -d ' ') akg_units=$(systemctl --user list-units --type=service --all --no-legend --plain 2>/dev/null | grep -c 'akg-integrated')"
ls "$R27" | tr '\n' ' '; echo
