#!/usr/bin/env python3
"""Run one case in an exclusive attempt directory, recording wall time and hashes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

STUDY=Path(__file__).resolve().parents[1]
ROOT=STUDY.parents[1]


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def save(path,record):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(record,indent=2)+'\n')
    temp.replace(path)


def run(study,resources,index,attempt):
    cfg=json.loads(resources.read_text())
    manifest=json.loads((study/'manifest.json').read_text())
    if not 0 <= index < len(manifest['cases']): raise ValueError('Invalid case index')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',attempt): raise ValueError('Invalid attempt label')
    case=manifest['cases'][index]
    folder=study/case['path']
    if sha(folder/'input.inp') != case['input_sha256']: raise ValueError('Input differs from manifest; generate a new study')
    exe=Path(cfg['executable'])
    if not exe.is_absolute(): exe=ROOT/exe
    exe=exe.resolve()
    run_dir=folder/'raw'/attempt
    run_dir.mkdir(parents=True,exist_ok=False)
    shutil.copy2(folder/'input.inp',run_dir/'input.inp')
    cmd=[*cfg['launcher'],'./partisn_ln',*cfg['arguments']]
    env=os.environ.copy(); env.update(cfg['environment'])
    metadata={'case_id':case['case_id'],'case':case,'attempt':attempt,'status':'running',
              'input_sha256':sha(run_dir/'input.inp'),'executable':str(exe),'executable_sha256':None,
              'command':cmd,'resources':cfg,'start_utc':datetime.now(timezone.utc).isoformat(),
              'slurm':{k:os.environ[k] for k in ('SLURM_JOB_ID','SLURM_ARRAY_JOB_ID','SLURM_ARRAY_TASK_ID',
                         'SLURM_JOB_NODELIST','SLURM_NNODES','SLURM_NTASKS','SLURM_CPUS_PER_TASK',
                         'SLURM_CLUSTER_NAME','SLURM_JOB_PARTITION','SLURM_JOB_ACCOUNT') if k in os.environ},
              'host':platform.node(),'platform':platform.platform(),'machine':platform.machine(),
              'loaded_modules':os.environ.get('LOADEDMODULES',''),
              'wall_seconds':None,'returncode':None,
              'timing_scope':'elapsed wall time around launcher + solver, including startup and solver I/O; excludes queue time'}
    save(run_dir/'run.json',metadata)
    started=None
    child=None
    def terminate(signum,frame):
        if child and child.poll() is None: child.send_signal(signum)
    for sig in (signal.SIGTERM,signal.SIGINT): signal.signal(sig,terminate)
    try:
        if not exe.is_file() or not os.access(exe,os.X_OK): raise FileNotFoundError(f'Executable missing/not executable: {exe}')
        # Check the supplied library directory early; do not inspect or copy its data.
        inp=(folder/'input.inp').read_text()
        match=re.search(r'\bgendir\s*=\s*"([^"]+)"',inp,re.I)
        if match and not os.access(match[1],os.R_OK): raise FileNotFoundError(f'Cannot read GENDIR: {match[1]}')
        (run_dir/'partisn_ln').symlink_to(exe)
        metadata['executable_sha256']=sha(exe)
        save(run_dir/'run.json',metadata)
        started=time.monotonic()
        with (run_dir/'stdout.txt').open('w') as out, (run_dir/'stderr.txt').open('w') as err:
            child=subprocess.Popen(cmd,cwd=run_dir,env=env,stdout=out,stderr=err)
            rc=child.wait()
        metadata.update(returncode=rc,status='finished' if rc==0 else 'failed')
    except Exception as exc:
        metadata.update(returncode=-1,status='failed',error=str(exc))
        raise
    finally:
        metadata.update(wall_seconds=time.monotonic()-started if started is not None else None,end_utc=datetime.now(timezone.utc).isoformat())
        save(run_dir/'run.json',metadata)
    print(f'{case["case_id"]}: exit={rc}, wall={metadata["wall_seconds"]:.3f} s')
    return rc

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=STUDY)
    p.add_argument('--resources',type=Path,default=STUDY/'slurm/resources.json')
    p.add_argument('--index',type=int,required=True)
    p.add_argument('--attempt',default='run_001')
    a=p.parse_args()
    raise SystemExit(run(a.study.resolve(),a.resources.resolve(),a.index,a.attempt))
