"""Run only fixed, local, source-free unit suites in separate interpreters."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUITES = ('p01', 'p02_p03', 'p04_fir_eq', 'p04_peak_compressor', 'p04_spectral_dynamic_eq', 'p03_anchored_pv', 'p04_multiband', 'p02_reference_timbre', 'p04_relative_deess', 'p04_local_deplosive', 'p04_breath_target', 'p04_block_truepeak', 'p02_lpc_transfer', 'p03_anchored_wsola', 'p05_repair', 'p05_alternatives', 'p01_p04_diverse', 'p01_p04_events', 'p01_p05_composition', 'p01_p05_alignment', 'p01_p05_conditioning', 'p01_p05_utilities', 'p01_p05_workflow', 'p01_p05_editing', 'p01_p05_render_support', 'p01_p05_adaptive', 'p02_p05_mix', 'p01_p05_context', 'p01_p05_spatial', 'p01_p05_practical', 'p01_p05_extended', 'p01_p05_mature', 'p01_p05_library', 'p01_p05_focused', 'p04_p05_focused', 'p04_production', 'p04_p01_mixcraft', 'use_lab')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',type=int,choices=range(1,(len(SUITES)+6)//7+1),help='Run a fixed subset to avoid outer invocation timeouts')
    args=parser.parse_args()
    selected=SUITES if args.batch is None else SUITES[(args.batch-1)*7:args.batch*7]
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    for name in selected:
        print(f'=== {name} ===', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-v', '-s', '.', '-p', 'test_*.py'], cwd=ROOT / name, env=env, timeout=120, check=True)
    if args.batch is None or args.batch == (len(SUITES)+6)//7:
        print('=== catalog and related content ===', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_candidate_catalog', 'test_related', 'test_cross_folder_composition'], cwd=ROOT, env=env, timeout=30, check=True)
        print('=== experience successor ===', flush=True)
        subprocess.run([sys.executable, '-m', 'unittest', '-v', 'test_experience_index', 'test_experience_successor'], cwd=ROOT / 'experience', env=env, timeout=30, check=True)


if __name__ == '__main__':
    main()
