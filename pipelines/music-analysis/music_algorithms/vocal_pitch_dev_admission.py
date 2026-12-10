"""Scoped R3.1 DEV fixture admission, NOT a general vocal editor.
No implicit route; default bypass. Only reviewed known-offset PCM pins allowed.
"""
import hashlib
import numpy as np
from .vocal_pitch_render import render

# Exact source/injected PCM digests from PITCH-RENDER-ACTUAL-RESULT.json.
_FIXTURES = {
    "4834bd44159f1d09d9d9e6deab3536e38492596c8173b6ce886e2e1bf63ffdfe": 50,
    "65d608a353710bfa0cb51f715499b335f2ae4379c842b86833e7eeb7d1e82acc": -50,
    "3635369fdcab9df4b8d60354bc1962bfe2b3b51ee13f571008e325f26a472d86": 50,
    "2b3b57be061f0db980ad5255c53466f78ff183bf6d8eb3bd94b4ee74bf24a20f": -50,
    "3c2fb8b3308698b8c44a6ed50636ab88db463eb6f2e049692ae73fe83ef15127": 50,
    "21b3a6ef21f45b3f8a1a9b253a1744a2c586f9b8f7a5e0fa07581e80b1d18bb9": -50,
}

def render_dev_fixture(pcm, cents=0, *, explicit_dev_admission=False):
    """Caller must separately satisfy rights and pinned environment admission."""
    x = np.asarray(pcm)
    if x.dtype != np.dtype("<f4") or x.ndim != 1 or not 4800 <= len(x) <= 1440000 or not np.isfinite(x).all() or np.max(abs(x)) > 1:
        raise ValueError("bounded normalized 48kHz mono float PCM")
    if isinstance(cents, (bool, np.bool_)) or not isinstance(cents, (int, float, np.integer, np.floating)) or cents not in (-50, 0, 50):
        raise ValueError("DEV fixture only: -50, 0, +50 cents")
    if cents == 0:
        return x.copy(), {"route": "NO_CHANGE", "scope": "DEV_REUSE_ONLY"}
    if explicit_dev_admission is not True:
        raise ValueError("explicit DEV admission required")
    digest = hashlib.sha256(x.tobytes()).hexdigest()
    if _FIXTURES.get(digest) != cents:
        raise ValueError("unqualified PCM or direction")
    return render(x, cents, method="resample_atempo", preserve_formants=False)
