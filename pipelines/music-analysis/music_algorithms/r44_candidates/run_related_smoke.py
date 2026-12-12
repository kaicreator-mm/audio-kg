"""Replay only representative, existing source-free unit methods in pinned folders."""
from collections import defaultdict
import argparse, os, subprocess, sys
from candidate_catalog import load_related, ROOT

def main():
    groups=defaultdict(list)
    for r in load_related().values():
        t=r['test'];groups[t['cwd']].append(t['command'][-1])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, choices=range(1,(len(groups)+6)//7+1), help="Fixed seven-folder replay groups")
    args=parser.parse_args()
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    selected=list(groups.items())
    if args.batch is not None: selected=selected[(args.batch-1)*7:args.batch*7]
    for folder,methods in selected:
        print(f'=== {folder} : {len(methods)} representative routes ===',flush=True)
        subprocess.run([sys.executable,'-m','unittest','-v',*methods],cwd=ROOT/folder,env=env,timeout=120,check=True)
    print(f'{sum(len(m) for _,m in selected)} representative routes completed',flush=True)
if __name__=='__main__':main()
