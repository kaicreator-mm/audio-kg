#!/usr/bin/env bash
# R27 seal on V100 for the admitted-content candidate: a fresh local clone of
# the r25 clone (no network), the r27 commits by bundle, then the full test
# suites under the qualified interpreters, the long-360 config and plan sealed
# from real bytes at the exact commit, and the CPU-side validation of the
# synthetic long fixtures under that contract. CPU only; no GPU; no model load;
# no real song.
# The four public locks are held read-only, non-blocking, around the tests and
# the config build only; cpu-validate runs afterwards WITHOUT outer locks
# because the entry takes the same locks itself.
# Sealing is not an admission.
#   usage: akg-v100-r27-clone.sh <code head> <code tree> <bundle name> <bundle sha256>
set -ux
HEAD_SHA="${1:?code head}"; TREE_SHA="${2:?code tree}"; BUNDLE="${3:?bundle name}"; BSHA="${4:?bundle sha256}"
R27=/home/cc/audio-kg-full-two-r10/operator/research-r27
umask 077
abort () { echo "ABORT: $* ($(date -u +%FT%TZ))"; exit 2; }
[ "$(sha256sum "$R27/incoming/$BUNDLE" | cut -c1-64)" = "$BSHA" ] || abort "bundle sha differs"
if [ ! -d "$R27/repo" ]; then
  mkdir -m 700 "$R27/scratch"
  git clone -q /home/cc/audio-kg-full-two-r10/operator/research-r25/repo "$R27/repo" || abort "local clone"
fi
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || abort "clone not clean before the fetch"
( cd "$R27/incoming" && git -C "$R27/repo" fetch -q "$PWD/$BUNDLE" HEAD ) || abort "bundle fetch"
git -C "$R27/repo" checkout -q --detach "$HEAD_SHA" || abort checkout
[ "$(git -C "$R27/repo" rev-parse HEAD)" = "$HEAD_SHA" ] && [ "$(git -C "$R27/repo" rev-parse 'HEAD^{tree}')" = "$TREE_SHA" ] || abort identity
[ -z "$(git -C "$R27/repo" status --porcelain)" ] || abort "clone not clean"
echo "identity ok: head=$HEAD_SHA tree=$TREE_SHA bundle=$BUNDLE sha=$BSHA"
echo "executable diff since the last V100-tested head ed1a422b0271ab604f1e200aeca2ac09ca3a47cc:"; git -C "$R27/repo" diff --stat ed1a422b0271ab604f1e200aeca2ac09ca3a47cc HEAD -- '*.py' '*.json' | tail -14; echo "(end)"
git -C "$R27/repo" log --oneline -3
