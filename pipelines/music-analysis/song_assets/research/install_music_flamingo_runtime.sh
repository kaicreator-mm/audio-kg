set -euo pipefail
umask 077
D="$HOME/audio-kg-full-two-r10/operator/music-flamingo-qualification-v1"
cd "$D"
exec 9>>"$D/install.lock";flock -n 9 || exit 20
P="$D/venv/bin/python"
"$P" -m pip install --disable-pip-version-check --index-url https://pypi.org/simple --retries 2 --timeout 45 'transformers==5.7.0' 'accelerate==1.11.0' 'bitsandbytes==0.48.2' 'soundfile>=0.12.0' 'librosa==0.11.0'
CUDA_VISIBLE_DEVICES="" "$P" -B - <<'PY'
import torch,transformers,accelerate,bitsandbytes,librosa
from transformers import MusicFlamingoForConditionalGeneration,AutoProcessor,AutoConfig
print("RUNTIME_READY",torch.__version__,transformers.__version__,accelerate.__version__,bitsandbytes.__version__,librosa.__version__)
print("TORCH_ORIGIN",torch.__file__)
PY
"$P" -m pip freeze > "$D/runtime-freeze.txt"
