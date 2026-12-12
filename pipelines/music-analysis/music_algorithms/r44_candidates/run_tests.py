"""Run only fixed, local, source-free unit suites in separate interpreters."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUITES = ('p01', 'p02_p03', 'p04_fir_eq', 'p04_peak_compressor', 'p04_spectral_dynamic_eq', 'p03_anchored_pv', 'p04_multiband', 'p02_reference_timbre', 'p04_relative_deess', 'p04_local_deplosive', 'p04_breath_target', 'p04_block_truepeak', 'p02_lpc_transfer', 'p03_anchored_wsola', 'p05_repair', 'p05_alternatives', 'p01_p04_diverse', 'p01_p04_events', 'p01_p05_composition', 'p01_p05_alignment', 'p01_p05_conditioning')


def main():
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    for name in SUITES:
        print(f'=== {name} ===', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-v', '-s', '.', '-p', 'test_*.py'], cwd=ROOT / name, env=env, timeout=120, check=True)
    print('=== catalog ===', flush=True)
    subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_candidate_catalog'], cwd=ROOT, env=env, timeout=30, check=True)


if __name__ == '__main__':
    main()
