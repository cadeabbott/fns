#!/usr/bin/env python3
"""Collect one run label across the 18 cases into CSV tables, figures and a report."""
import argparse
import csv
import json
import math
from pathlib import Path
import re

STUDY = Path(__file__).resolve().parent
SOLVER_TIME_REGEX = r'^\s*PARTISN\s+solver\s+iteration\s+time\s*=\s*(?P<seconds>\d+\.\d+)\s+seconds\s*$'
PARSER = {'keff_regex': '^\\s*summary\\s+integral-k-eff\\s*(?:=|:)?\\s*(?P<keff>[+-]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[EeDd][+-]?\\d+)?)', 'convergence_regex': None, 'failure_regex': 'not\\s+converged|failed\\s+to\\s+converge|fatal\\s+(?:input\\s+)?error|segmentation\\s+fault|MPI_ABORT|out[ -]of[ -]memory|oom-kill|time limit|processor mesh \\.gt\\. problem mesh', 'output_globs': ['stdout.txt', 'stderr.txt', 'outp', 'output', 'input.out', 'input.inp.out', '*.out', '*.log', '*.lst'], 'max_text_file_bytes': 536870912, 'solver_iteration_time_regex': '^\\s*PARTISN\\s+solver\\s+iteration\\s+time\\s*=\\s*(?P<seconds>\\d+\\.\\d+)\\s+seconds\\s*$'}
FIELDS = ['case_id','mesh','energy_groups','quadrature_order','fine_cells','nx','ny','nz','attempt','status','keff','delta_k_pcm','wall_seconds','solver_iteration_seconds','solver_iteration_time_status','returncode','convergence','evidence','warnings']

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


def collect(study, attempt, reference):
    rows = []
    for mesh in ('coarse', 'medium', 'fine'):
        for groups in (30, 70, 250):
            for sn in (8, 16):
                case_id = '{}_g{:03d}_s{:02d}'.format(mesh, groups, sn)
                folder = study/'cases'/case_id
                run = folder/'raw'/attempt
                row = dict.fromkeys(FIELDS, '')
                row.update(case_id=case_id, mesh=mesh, energy_groups=groups,
                           quadrature_order=sn, attempt=attempt, status='not_run',
                           convergence='unverified', solver_iteration_time_status='not_scanned')
                source = run/'input.inp' if (run/'input.inp').exists() else folder/'input.inp'
                if source.exists():
                    text = source.read_text()
                    dims = [int(re.search(r'\b'+key+r'=(\d+)', text).group(1)) for key in ('it','jt','kt')]
                    row.update(zip(('nx','ny','nz'), dims))
                    row['fine_cells'] = dims[0]*dims[1]*dims[2]
                if run.exists():
                    code = None
                    # Also read runs submitted by the previous version of this repository.
                    if (run/'exit_code.txt').exists():
                        code = int((run/'exit_code.txt').read_text().strip())
                        if (run/'wall_seconds.txt').exists():
                            row['wall_seconds'] = float((run/'wall_seconds.txt').read_text().strip())
                    elif (run/'run.json').exists():
                        meta = json.loads((run/'run.json').read_text())
                        code = meta.get('returncode') if meta.get('status') != 'running' else None
                        row['wall_seconds'] = meta.get('wall_seconds') or ''
                    row['returncode'] = code if code is not None else ''
                    parsed = parse_outputs(run, PARSER)
                    row['convergence'] = parsed['convergence']
                    row['solver_iteration_seconds'] = parsed['solver_iteration_seconds'] if parsed['solver_iteration_seconds'] is not None else ''
                    row['solver_iteration_time_status'] = parsed['solver_iteration_time_status']
                    row['evidence'] = '; '.join('{}:{}'.format(m['file'],m['line']) for m in parsed['matches'])
                    row['warnings'] = '; '.join(parsed['warnings'])
                    if code is None: row['status'] = 'incomplete_or_missing_exit_status'
                    elif code != 0: row['status'] = 'failed_exit'
                    elif parsed['failures']: row['status'] = 'failure_or_nonconvergence_detected'
                    elif parsed['ambiguous']: row['status'] = 'ambiguous_keff'
                    elif parsed['warnings']: row['status'] = 'output_scan_incomplete'
                    elif parsed['keff'] is None: row['status'] = 'keff_not_found'
                    elif not (run/'input.inp').exists(): row['status'] = 'missing_run_input'
                    elif not (folder/'input.inp').exists() or (run/'input.inp').read_bytes() != (folder/'input.inp').read_bytes():
                        row['status'] = 'input_changed_since_run'
                    else:
                        row['keff'] = parsed['keff']
                        row['status'] = 'parsed_review_convergence'
                rows.append(row)
    anchor = next((r for r in rows if r['case_id'] == reference and r['keff'] != ''), None)
    if anchor:
        for row in rows:
            if row['keff'] != '': row['delta_k_pcm'] = 1e5*(row['keff']-anchor['keff'])
    return rows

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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, default=STUDY)
    parser.add_argument('--attempt', default='run_001')
    parser.add_argument('--reference', default='fine_g250_s16')
    parser.add_argument('--no-plots', action='store_true', help='CSV/report only; no third-party Python packages required')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.attempt):
        parser.error('Invalid run label')
    out = args.study/'results'/args.attempt
    out.mkdir(parents=True, exist_ok=True)
    rows = collect(args.study, args.attempt, args.reference)
    write_csv(out/'summary.csv', rows, FIELDS)
    write_csv(out/'pairwise_differences.csv', pairwise(rows), ['varied_parameter','from_case','to_case','delta_k_pcm','runtime_ratio','solver_iteration_time_ratio','convergence_review_needed'])
    for name in ('mesh_convergence','energy_and_cost','solver_iteration_time'):
        for ext in ('png','pdf'):
            try: (out/(name+'.'+ext)).unlink()
            except FileNotFoundError: pass
    figures = [] if args.no_plots else plot(rows, out, args.reference)
    good = [r for r in rows if r['keff'] != '']
    lines = ['# K-effective study', '', 'Run: `{}`. Parsed {}/18 cases.'.format(args.attempt, len(good)), '',
             'Anchor: `{}`. Differences are 100000*(k-k_anchor), not uncertainty bounds.'.format(args.reference), '',
             'Check final convergence in the solver output before using these values. Failed, incomplete, ambiguous, or changed-input cases are excluded.', '',
             'Wall time includes launcher startup and solver I/O, excluding queue time. Solver iteration time comes only from the PARTISN timing line.', '',
             '| Case | Status | k-effective | Wall seconds | Solver iteration seconds |',
             '|---|---|---:|---:|---:|']
    for r in rows:
        k = '{:.9f}'.format(r['keff']) if r['keff'] != '' else '—'
        wall = '{:.3f}'.format(r['wall_seconds']) if r['wall_seconds'] != '' else '—'
        solver = '{:.3f}'.format(r['solver_iteration_seconds']) if r['solver_iteration_seconds'] != '' else '—'
        lines.append('| {} | {} | {} | {} | {} |'.format(r['case_id'],r['status'],k,wall,solver))
    for path in figures:
        if path.endswith('.png'): lines += ['', '![Study comparison]({})'.format(Path(path).name)]
    (out/'report.md').write_text('\n'.join(lines)+'\n')
    print('Parsed {}/18 cases; saved {}'.format(len(good), out))


if __name__ == '__main__':
    main()
