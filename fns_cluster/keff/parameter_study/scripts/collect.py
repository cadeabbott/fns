#!/usr/bin/env python3
"""Collect one attempt per case; preserve missing/failed cases and parsing evidence."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re

STUDY=Path(__file__).resolve().parents[1]
SOLVER_TIME_REGEX=r'^\s*PARTISN\s+solver\s+iteration\s+time\s*=\s*(?P<seconds>\d+\.\d+)\s+seconds\s*$'
FIELDS=['case_id','mesh','energy_groups','quadrature_order','fine_cells','nx','ny','nz',
        'attempt','status','keff','delta_k_pcm','wall_seconds','solver_iteration_seconds','solver_iteration_time_status','allocated_core_hours',
        'returncode','convergence','input_sha256','evidence','solver_iteration_evidence','warnings']


def parse_outputs(run_dir,config):
    pattern=re.compile(config['keff_regex'],re.I)
    time_pattern=re.compile(config.get('solver_iteration_time_regex',SOLVER_TIME_REGEX),re.I)
    fail=re.compile(config['failure_regex'],re.I)
    conv=re.compile(config['convergence_regex'],re.I) if config['convergence_regex'] else None
    files=sorted({p for glob in config['output_globs'] for p in run_dir.glob(glob) if p.is_file()})
    matches=[]; time_matches=[]; failures=[]; warnings=[]; converged=False
    for path in files:
        if path.stat().st_size > config['max_text_file_bytes']:
            warnings.append(f'Not scanned (size limit): {path.name}'); continue
        with path.open(errors='replace') as stream:
            for line_no,line in enumerate(stream,1):
                if '\x00' in line:
                    warnings.append(f'Binary data encountered: {path.name}'); break
                match=pattern.search(line)
                if match:
                    value=float(match['keff'].replace('D','E').replace('d','e'))
                    matches.append({'value':value,'file':path.name,'line':line_no,'text':line.strip()[:400]})
                timing=time_pattern.search(line)
                if timing:
                    time_matches.append({'value':float(timing['seconds']),'file':path.name,'line':line_no,'text':line.strip()[:400]})
                if fail.search(line): failures.append({'file':path.name,'line':line_no,'text':line.strip()[:400]})
                if conv and conv.search(line): converged=True
    values=[m['value'] for m in matches]
    ambiguous=bool(values) and not all(math.isclose(v,values[0],rel_tol=1e-10,abs_tol=1e-12) for v in values)
    value=values[-1] if values and not ambiguous else None
    if value is not None and (not math.isfinite(value) or value<=0):
        warnings.append('Nonpositive/nonfinite eigenvalue'); value=None
    times=[m['value'] for m in time_matches]
    time_status='not_found'
    solver_time=None
    if times:
        if not all(math.isfinite(t) and t>=0 for t in times): time_status='invalid'
        elif any(t!=times[0] for t in times): time_status='ambiguous'
        else: time_status='parsed'; solver_time=times[0]
    return {'solver_iteration_seconds':solver_time,'solver_iteration_time_status':time_status,
            'solver_iteration_matches':time_matches,'keff':value,'matches':matches,'failures':failures,'warnings':warnings,
            'ambiguous':ambiguous,'convergence':'failure_detected' if failures else ('confirmed_by_pattern' if converged else 'unverified')}


def collect(study,attempt,config,reference):
    manifest=json.loads((study/'manifest.json').read_text())
    rows=[]; audits={}
    for case in manifest['cases']:
        row={k:'' for k in FIELDS}
        row.update({k:case[k] for k in ['case_id','mesh','energy_groups','quadrature_order','fine_cells','input_sha256']})
        row.update(zip(['nx','ny','nz'],case['fine_dimensions']))
        row.update(attempt=attempt,status='not_run',convergence='unverified',solver_iteration_time_status='not_scanned')
        run_dir=study/case['path']/'raw'/attempt
        meta_path=run_dir/'run.json'
        if meta_path.exists():
            meta=json.loads(meta_path.read_text())
            row['returncode']=meta.get('returncode')
            wall=meta.get('wall_seconds')
            if wall is not None:
                row['wall_seconds']=wall
                resource=meta['resources']
                row['allocated_core_hours']=wall*resource['ntasks']*resource['cpus_per_task']/3600
            audit=parse_outputs(run_dir,config); audits[case['case_id']]=audit
            row['convergence']=audit['convergence']
            row['solver_iteration_seconds']=audit['solver_iteration_seconds'] if audit['solver_iteration_seconds'] is not None else ''
            row['solver_iteration_time_status']=audit['solver_iteration_time_status']
            row['solver_iteration_evidence']='; '.join(f'{m["file"]}:{m["line"]}' for m in audit['solver_iteration_matches'])
            row['evidence']='; '.join(f'{m["file"]}:{m["line"]}' for m in audit['matches'])
            row['warnings']='; '.join(audit['warnings'])
            snapshot=run_dir/'input.inp'
            valid_hash=snapshot.is_file() and hashlib.sha256(snapshot.read_bytes()).hexdigest()==case['input_sha256']==meta.get('input_sha256')
            if not valid_hash: row['status']='input_hash_mismatch'
            elif meta.get('status')=='running': row['status']='incomplete_or_interrupted'
            elif meta.get('returncode')!=0: row['status']='failed_exit'
            elif audit['failures']: row['status']='failure_or_nonconvergence_detected'
            elif audit['ambiguous']: row['status']='ambiguous_keff'
            elif audit['warnings']: row['status']='output_scan_incomplete'
            elif audit['keff'] is None: row['status']='keff_not_found'
            else:
                row['keff']=audit['keff']
                row['status']='parsed' if row['convergence']=='confirmed_by_pattern' else 'parsed_review_convergence'
        elif run_dir.exists(): row['status']='missing_run_metadata'
        rows.append(row)
    anchor=next((r for r in rows if r['case_id']==reference and r['keff']!=''),None)
    if anchor:
        for row in rows:
            if row['keff']!='': row['delta_k_pcm']=1e5*(row['keff']-anchor['keff'])
    return rows,audits


def write_csv(path,rows,fields):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for row in rows:
            formatted=dict(row)
            if formatted.get('solver_iteration_seconds','')!='':
                formatted['solver_iteration_seconds']=f'{formatted["solver_iteration_seconds"]:.3f}'
            w.writerow(formatted)


def pairwise(rows):
    pairs=[]
    sequences={'mesh':['coarse','medium','fine'],'energy_groups':[30,70,250],'quadrature_order':[8,16]}
    keys=list(sequences)
    valid=[r for r in rows if r['keff']!='']
    for dim,sequence in sequences.items():
        fixed=[k for k in keys if k!=dim]
        for first,second in zip(sequence,sequence[1:]):
            for a in valid:
                if a[dim]!=first: continue
                b=next((r for r in valid if r[dim]==second and all(r[k]==a[k] for k in fixed)),None)
                if b:
                    pairs.append({'varied_parameter':dim,'from_case':a['case_id'],'to_case':b['case_id'],
                                  'delta_k_pcm':1e5*(b['keff']-a['keff']),
                                  'runtime_ratio':b['wall_seconds']/a['wall_seconds'] if a['wall_seconds'] and b['wall_seconds'] else '',
                                  'solver_iteration_time_ratio':b['solver_iteration_seconds']/a['solver_iteration_seconds'] if a['solver_iteration_seconds']!='' and a['solver_iteration_seconds']>0 and b['solver_iteration_seconds']!='' else '',
                                  'convergence_review_needed':a['convergence']!='confirmed_by_pattern' or b['convergence']!='confirmed_by_pattern'})
    return pairs


def plot(rows,out,reference):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    valid=[r for r in rows if r['keff']!='']
    if not valid: return []
    out.mkdir(parents=True,exist_ok=True)
    files=[]
    colors={30:'#2378A0',70:'#B76824',250:'#6B4DA0'}
    mesh_names=['coarse','medium','fine']
    fig,axes=plt.subplots(1,2,figsize=(12,4.7))
    for groups in (30,70,250):
        for sn,style in ((8,'o-'),(16,'s--')):
            seq=sorted([r for r in valid if r['energy_groups']==groups and r['quadrature_order']==sn],key=lambda r:mesh_names.index(r['mesh']))
            if not seq: continue
            label=f'{groups} groups, S{sn}'
            axes[0].plot([mesh_names.index(r['mesh']) for r in seq],[r['keff'] for r in seq],style,color=colors[groups],label=label)
            timed=[r for r in seq if r['wall_seconds']!='' and r['wall_seconds']>0]
            axes[1].plot([mesh_names.index(r['mesh']) for r in timed],[r['wall_seconds']/60 for r in timed],style,color=colors[groups])
    for ax in axes:
        ax.set_xticks(range(3)); ax.set_xticklabels(['Coarse','Medium','Fine']); ax.grid(alpha=.2)
    axes[0].set_ylabel('Effective multiplication factor'); axes[1].set_ylabel('Launcher + solver wall time (min)'); axes[1].set_yscale('log')
    axes[0].legend(fontsize=8)
    fig.suptitle('Spatial discretization study')
    fig.text(.5,.015,'Exploratory comparison; inspect convergence flags in summary.csv. No statistical uncertainty implied.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.05,1,1))
    for ext in ('png','pdf'):
        path=out/f'mesh_convergence.{ext}'; fig.savefig(path,dpi=300); files.append(str(path))
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.7))
    for mi,name in enumerate(mesh_names):
        for sn,style in ((8,'o-'),(16,'s--')):
            seq=sorted([r for r in valid if r['mesh']==name and r['quadrature_order']==sn],key=lambda r:r['energy_groups'])
            if seq: axes[0].plot([r['energy_groups'] for r in seq],[r['keff'] for r in seq],style,color=f'C{mi}',label=f'{name}, S{sn}')
    axes[0].set(xlabel='Energy groups',ylabel='Effective multiplication factor',xticks=[30,70,250]); axes[0].legend(fontsize=8); axes[0].grid(alpha=.2)
    for r in valid:
        if r['delta_k_pcm']=='' or r['wall_seconds']=='' or r['wall_seconds']<=0: continue
        axes[1].scatter(r['wall_seconds']/60,abs(r['delta_k_pcm']),color=colors[r['energy_groups']],marker='o' if r['quadrature_order']==8 else 's')
        axes[1].annotate(r['case_id'],(r['wall_seconds']/60,abs(r['delta_k_pcm'])),xytext=(3,3),textcoords='offset points',fontsize=6)
    axes[1].set(xlabel='Launcher + solver wall time (min)',ylabel='Absolute difference from anchor (pcm)',xscale='log'); axes[1].grid(alpha=.2)
    fig.suptitle('Energy/angular comparison and computational cost')
    fig.text(.5,.015,f'Anchor: {reference} (not an exact solution). Differences are not uncertainty bounds.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.05,1,1))
    for ext in ('png','pdf'):
        path=out/f'energy_and_cost.{ext}'; fig.savefig(path,dpi=300); files.append(str(path))
    plt.close(fig)
    solver_rows=[r for r in valid if r['solver_iteration_seconds']!='' and r['solver_iteration_seconds']>0]
    if solver_rows:
        fig,axes=plt.subplots(1,2,figsize=(12,4.7))
        for groups in (30,70,250):
            for sn,style in ((8,'o-'),(16,'s--')):
                seq=sorted([r for r in solver_rows if r['energy_groups']==groups and r['quadrature_order']==sn],key=lambda r:mesh_names.index(r['mesh']))
                if not seq: continue
                axes[0].plot([mesh_names.index(r['mesh']) for r in seq],
                             [r['solver_iteration_seconds']/60 for r in seq],style,
                             color=colors[groups],label=f'{groups} groups, S{sn}')
        axes[0].set(xticks=range(3),xticklabels=['Coarse','Medium','Fine'],
                    ylabel='Reported solver iteration time (min)',yscale='log')
        axes[0].legend(fontsize=8)
        for r in solver_rows:
            if r['delta_k_pcm']=='': continue
            t=r['solver_iteration_seconds']/60
            axes[1].scatter(t,abs(r['delta_k_pcm']),color=colors[r['energy_groups']],marker='o' if r['quadrature_order']==8 else 's')
            axes[1].annotate(r['case_id'],(t,abs(r['delta_k_pcm'])),xytext=(3,3),textcoords='offset points',fontsize=6)
        axes[1].set(xlabel='Reported solver iteration time (min)',xscale='log',ylabel='Absolute difference from anchor (pcm)')
        for ax in axes: ax.grid(alpha=.2)
        fig.suptitle('PARTISN solver iteration time')
        fig.text(.5,.015,'Uses the solver-reported timing line only; missing/ambiguous times are omitted. Review convergence flags.',ha='center',fontsize=9)
        fig.tight_layout(rect=(0,.05,1,1))
        for ext in ('png','pdf'):
            path=out/f'solver_iteration_time.{ext}'; fig.savefig(path,dpi=300); files.append(str(path))
        plt.close(fig)
    return files


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=STUDY)
    p.add_argument('--attempt',default='run_001')
    p.add_argument('--config',type=Path,default=Path(__file__).with_name('parser_config.json'))
    p.add_argument('--output',type=Path,help='Default results/<attempt>; existing report is replaced')
    p.add_argument('--reference',default='fine_g250_s16')
    p.add_argument('--no-plots',action='store_true')
    a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',a.attempt): p.error('Invalid attempt label')
    config=json.loads(a.config.read_text()); out=a.output or a.study/'results'/a.attempt
    out.mkdir(parents=True,exist_ok=True)
    rows,audits=collect(a.study,a.attempt,config,a.reference)
    write_csv(out/'summary.csv',rows,FIELDS)
    pairs=pairwise(rows)
    write_csv(out/'pairwise_differences.csv',pairs,['varied_parameter','from_case','to_case','delta_k_pcm','runtime_ratio','solver_iteration_time_ratio','convergence_review_needed'])
    (out/'parsing_evidence.json').write_text(json.dumps(audits,indent=2)+'\n')
    (out/'parser_config_used.json').write_text(json.dumps(config,indent=2)+'\n')
    # Remove only this script's old plots before recreating them, avoiding stale
    # success plots after a rerun becomes incomplete or a parser rejects results.
    for name in ['mesh_convergence','energy_and_cost','solver_iteration_time']:
        for ext in ['png','pdf']:
            try:
                (out/f'{name}.{ext}').unlink()
            except FileNotFoundError:
                pass
    figures=[] if a.no_plots else plot(rows,out,a.reference)
    good=[r for r in rows if r['keff']!='']
    lines=['# K-effective study collection','',f'Attempt: `{a.attempt}`. Parsed {len(good)} of {len(rows)} cases.',
           '',f'Comparison anchor: `{a.reference}`. Δk (pcm) = 100000 × (k − k_anchor). This is a k difference, not a reactivity difference.',
           '', 'Wall time is measured around the launcher and solver, including startup and solver I/O, excluding queue time. Core-hours use allocated ranks × threads × wall time. Compare runs with the same hardware and resources.',
           '', 'Solver iteration seconds are parsed separately from the PARTISN solver iteration time line. Missing or conflicting timings remain blank; they do not invalidate an otherwise parsed eigenvalue. Repeated identical timing lines count once. The solver timer is not substituted for total wall time. Pairwise runtime_ratio uses total wall time; solver_iteration_time_ratio uses the reported solver timer.',
           '', 'The summary marker is recognized from public SENSMG. The installed PARTISN output format and final convergence must be checked on the pilot. `parsed_review_convergence` values are provisional, not validated transport results. Failed or ambiguous cases are excluded from comparisons.',
           '', 'Pairwise differences hold two discretization controls fixed and vary the third. They describe numerical sensitivity; no Monte Carlo standard deviation, nuclear-data uncertainty, Richardson extrapolation, or rigorous discretization bound is inferred. The meshes are nonuniform and selectively refined. No optimal model is automatically selected.',
           '', '| Case | Status | k-effective | Wall seconds | Solver iteration seconds | Timing status | Convergence |','|---|---|---:|---:|---:|---|---|']
    for r in rows:
        k=f'{r["keff"]:.9f}' if r['keff']!='' else '—'
        t=f'{r["wall_seconds"]:.3f}' if r['wall_seconds']!='' else '—'
        st=f'{r["solver_iteration_seconds"]:.3f}' if r['solver_iteration_seconds']!='' else '—'
        lines.append(f'| {r["case_id"]} | {r["status"]} | {k} | {t} | {st} | {r["solver_iteration_time_status"]} | {r["convergence"]} |')
    if good:
        span=1e5*(max(r['keff'] for r in good)-min(r['keff'] for r in good))
        lines += ['',f'Observed span over the {len(good)} parsed cases: {span:.3f} pcm. This range is descriptive, not an uncertainty estimate.']
    for path in figures:
        if path.endswith('.png'): lines += ['',f'![Study comparison]({Path(path).name})']
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    print(f'Parsed {len(good)}/{len(rows)}; outputs: {out}')

if __name__=='__main__': main()
