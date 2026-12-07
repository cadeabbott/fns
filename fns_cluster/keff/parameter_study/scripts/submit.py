#!/usr/bin/env python3
"""Prepare or submit a Slurm array. Default is a printed command (no submission)."""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
import uuid
from datetime import datetime, timezone

STUDY=Path(__file__).resolve().parents[1]


def shell_join(arguments):
    """Quote command display safely on Python 3.6 (shlex.join needs 3.8)."""
    return ' '.join(shlex.quote(str(argument)) for argument in arguments)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=STUDY)
    p.add_argument('--resources',type=Path)
    p.add_argument('--pilot',action='store_true',help='Submit only coarse_g030_s08')
    p.add_argument('--indices',help='Comma-separated manifest indices; overrides all-case default')
    p.add_argument('--attempt',default='run_001',help='New label for reruns; existing runs are never overwritten')
    p.add_argument('--account'); p.add_argument('--partition')
    p.add_argument('--max-concurrent',type=int)
    p.add_argument('--submit',action='store_true',help='Actually call sbatch')
    p.add_argument('--remaining',action='store_true',help='Skip cases that already have this attempt directory')
    p.add_argument('--collect-after',action='store_true',help='Queue collection after the array ends, including failed cases')
    a=p.parse_args()
    study=a.study.resolve()
    resource_path=(a.resources or study/'slurm/resources.json').resolve()
    cfg=json.loads(resource_path.read_text())
    manifest=json.loads((study/'manifest.json').read_text())
    if a.pilot and a.indices:
        p.error('--pilot and --indices are mutually exclusive')
    indices=[int(i) for i in a.indices.split(',')] if a.indices else ([0] if a.pilot else list(range(len(manifest['cases']))))
    if not indices or len(set(indices))!=len(indices) or any(i<0 or i>=len(manifest['cases']) for i in indices):
        p.error('Invalid or duplicate manifest indices')
    import re
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',a.attempt):
        p.error('Attempt must be a simple directory name')
    if a.remaining:
        indices=[i for i in indices if not (study/manifest['cases'][i]['path']/'raw'/a.attempt).exists()]
        if not indices: p.error('No remaining cases for this attempt')
    for i in indices:
        target=study/manifest['cases'][i]['path']/'raw'/a.attempt
        if target.exists():
            p.error(f'{target} exists; choose a new --attempt')
    cfg['account']=a.account or cfg['account']
    cfg['partition']=a.partition or cfg['partition']
    if a.max_concurrent is not None: cfg['max_concurrent']=a.max_concurrent
    if any(int(cfg[k])<1 for k in ('nodes','ntasks','cpus_per_task','max_concurrent')):
        p.error('Resource counts must be positive')
    logs=study/'slurm/logs'
    array=','.join(map(str,indices))+'%'+str(cfg['max_concurrent'])
    # Snapshot the exact resource request on submission so edits while queued do
    # not change the runner command or its recorded provenance.
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    snapshot=logs/f'resources_{stamp}.json' if a.submit else resource_path
    cmd=['sbatch','--parsable',f'--chdir={study}',f'--array={array}',
         f'--output={logs}/%A_%a.out',f'--error={logs}/%A_%a.err']
    for key,flag in [('nodes','nodes'),('ntasks','ntasks'),('cpus_per_task','cpus-per-task'),('time','time'),('mem','mem'),('account','account'),('partition','partition')]:
        if cfg[key] is not None: cmd.append(f'--{flag}={cfg[key]}')
    cmd.extend([str(study/'slurm/job.sbatch'),str(study),str(snapshot),a.attempt,cfg['python']])
    print(shell_join(cmd),flush=True)
    if not a.submit:
        print('Dry run only. Add --submit to queue these jobs.')
        if a.collect_after: print('A dependent one-rank collection job will also be queued after the array.')
        return
    logs.mkdir(parents=True,exist_ok=True)
    snapshot.write_text(json.dumps(cfg,indent=2)+'\n')
    result=subprocess.run(cmd,universal_newlines=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    record={'command':cmd,'resources':cfg,'indices':indices,'attempt':a.attempt,
            'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr}
    (logs/f'submission_{stamp}.json').write_text(json.dumps(record,indent=2)+'\n')
    print(result.stdout,end=''); print(result.stderr,end='',file=sys.stderr)
    if result.returncode==0 and a.collect_after:
        jobid=result.stdout.strip().split(';')[0]
        if not jobid.isdigit(): raise RuntimeError('Cannot parse sbatch job ID; array submitted but collection not queued')
        post=['sbatch','--parsable',f'--dependency=afterany:{jobid}',f'--chdir={study}',
              f'--output={logs}/collect_%j.out',f'--error={logs}/collect_%j.err']
        for key in ('account','partition'):
            if cfg[key]: post.append(f'--{key}={cfg[key]}')
        post.extend([str(study/'slurm/collect.sbatch'),str(study),a.attempt,cfg['python']])
        print(shell_join(post),flush=True)
        post_result=subprocess.run(post,universal_newlines=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        record['collection']={'command':post,'returncode':post_result.returncode,'stdout':post_result.stdout,'stderr':post_result.stderr}
        (logs/f'submission_{stamp}.json').write_text(json.dumps(record,indent=2)+'\n')
        print(post_result.stdout,end=''); print(post_result.stderr,end='',file=sys.stderr)
        if post_result.returncode: raise SystemExit(post_result.returncode)
    raise SystemExit(result.returncode)

if __name__=='__main__': main()
