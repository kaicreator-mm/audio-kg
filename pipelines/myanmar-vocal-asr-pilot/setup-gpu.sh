#!/bin/bash
# Downloads only; no CUDA inference. Explicit execution after storage/rights review.
set -euo pipefail
umask 077
cd "${1:?root}"; ROOT=$PWD
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 18874368 ]] || { echo INSUFFICIENT_SETUP_DISK; exit 1; }
mkdir -p work models
export TMPDIR="$ROOT/work" PIP_NO_CACHE_DIR=1
PY="$HOME/miniconda3/envs/voxcpm/bin/python"
"$PY" -I -c 'import sys; assert sys.version_info[:2]==(3,10)'
[[ -x venv/bin/python ]] || "$PY" -m venv venv
venv/bin/python -m pip install --disable-pip-version-check torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cu118
venv/bin/python -m pip install --disable-pip-version-check -r requirements-gpu.txt
venv/bin/python -m pip check
# Keep at least 12 GiB AFTER model downloads; no eviction of other projects.
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 15728640 ]] || { echo INSUFFICIENT_MODEL_DISK; exit 1; }
# Official pinned origins. Demucs provides an 8-hex SHA256 prefix; record full SHA256 locally.
curl --fail --location --max-time 900 --output models/955717e8-8726e21a.th.part https://dl.fbaipublicfiles.com/demucs/hybrid_transformer/955717e8-8726e21a.th
curl --fail --location --max-time 1800 --output models/large-v3.pt.part https://openaipublic.azureedge.net/main/whisper/models/e5b1a55b89c1367dacf97e3e19bfd829a01529dbfdeefa8caeb59b3f1b81dadb/large-v3.pt
venv/bin/python - <<'PY'
from pathlib import Path
import hashlib,json,importlib.metadata as m
from gpu_pipeline import sha,WHISPER_SHA,DEM_NAME
p=Path('models');d=p/(DEM_NAME+'.part');w=p/'large-v3.pt.part';a,b=sha(d),sha(w)
assert a.startswith('8726e21a') and b==WHISPER_SHA
# No model deserialization in setup.
d.replace(p/DEM_NAME);w.replace(p/'large-v3.pt')
r={'demucs_sha256':a,'whisper_sha256':b,'demucs_upstream_sha_prefix':'8726e21a','whisper_model':'large-v3','packages':{x:m.version(x) for x in ['torch','torchaudio','demucs','openai-whisper','numpy']}}
Path('model-receipt.json').write_text(json.dumps(r,sort_keys=True))
PY
venv/bin/python -m unittest -v test_gpu_pipeline.py
[[ $(df -Pk "$ROOT" | awk 'NR==2{print $4}') -ge 12582912 ]] || { echo DISK_GUARD; exit 1; }
printf 'SETUP_COMPLETE_NOT_GPU_VALIDATED\n'
