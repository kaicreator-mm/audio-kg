#!/bin/bash
# Prepare isolated candidate runtime + official local assets. NO GPU model load.
# Run only after source/license/supply-chain review. Pinned hashes obtained independently required.
set -euo pipefail
umask 077
ROOT="${1:?private absolute root}"; MODEL_SHA="${2:?approved full model SHA256}"; TOKEN_SHA="${3:?approved tokenizer SHA256}"
[[ "$ROOT" = /* && "$MODEL_SHA" =~ ^[0-9a-f]{64}$ && "$TOKEN_SHA" =~ ^[0-9a-f]{64}$ ]] || exit 2
mkdir -p "$ROOT"; cd "$ROOT"; chmod 700 "$ROOT"
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 31457280 ]] || { echo SETUP_DISK_GUARD; exit 1; }
mkdir -p cache work
export TMPDIR="$ROOT/work" PIP_NO_CACHE_DIR=1 CUDA_VISIBLE_DEVICES=""
PY="$HOME/miniconda3/envs/voxcpm/bin/python"
"$PY" -I -c 'import sys; assert sys.version_info[:2]==(3,10)'
[[ -x venv/bin/python ]] || "$PY" -m venv venv
venv/bin/python -m pip install --disable-pip-version-check torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu126
# Official fairseq2 wheel variant, verify actual matching binary in GPU preflight.
venv/bin/python -m pip install --disable-pip-version-check 'fairseq2[arrow]==0.5.2' --extra-index-url https://fair.pkg.atmeta.com/fairseq2/whl/pt2.7.1/cu126
venv/bin/python -m pip install --disable-pip-version-check 'omnilingual-asr @ git+https://github.com/facebookresearch/omnilingual-asr.git@81f51e224ce9e74b02cc2a3eaf21b2d91d743455' soundfile==0.13.1
venv/bin/python -m pip check
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 18874368 ]] || { echo MODEL_DISK_GUARD; exit 1; }
fetch() { local f="$1" hash="$2"; if [[ -f "cache/$f" ]]; then printf '%s  %s\n' "$hash" "cache/$f" | sha256sum -c -; return; fi; curl --fail --location --proto '=https' --max-time 1800 --output "cache/$f.part" "https://dl.fbaipublicfiles.com/mms/$f"; printf '%s  %s\n' "$hash" "cache/$f.part" | sha256sum -c -; mv "cache/$f.part" "cache/$f"; }
fetch omniASR-CTC-1B-v2.pt "$MODEL_SHA"
fetch omniASR_tokenizer_written_v2.model "$TOKEN_SHA"
venv/bin/python - "$MODEL_SHA" "$TOKEN_SHA" <<'PY'
import json,sys,importlib.metadata as m,pathlib
p={x:m.version(x) for x in ('torch','torchaudio','fairseq2','fairseq2n','omnilingual_asr','soundfile','numpy')}
if not p['torch'].startswith('2.7.1+cu126') or not p['torchaudio'].startswith('2.7.1+cu126') or p['fairseq2']!='0.5.2':raise SystemExit('runtime drift')
r={'model_card':'omniASR_CTC_1B_v2','device':'cuda','dtype':'float16','upstream_commit':'81f51e224ce9e74b02cc2a3eaf21b2d91d743455','packages':p,'files':[{'path':'omniASR-CTC-1B-v2.pt','sha256':sys.argv[1]},{'path':'omniASR_tokenizer_written_v2.model','sha256':sys.argv[2]}]}
pathlib.Path('omni-receipt.json').write_text(json.dumps(r,sort_keys=True))
PY
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 12582912 ]] || { echo DISK_GUARD; exit 1; }
echo PREPARED_NOT_GPU_VALIDATED
