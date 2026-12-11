#!/usr/bin/env python3
"""Convert complete analog HDF5 PTRAC to ideal He3 count moments (Python 3.6+)."""
from pathlib import Path
import argparse, csv, hashlib, json, re
import numpy as np
import h5py
EVENT_DTYPE = np.dtype([('time_s','f8'),('energy_MeV','f8'),('history','i8')])

def run_info(case):
    info=json.loads((case/'case.json').read_text())
    deck=(case/'input.inp').read_bytes()
    if hashlib.sha256(deck).hexdigest()!=info['input_sha256']:
        raise ValueError('Run input differs from case.json: regenerate and rerun, do not relabel outputs')
    text=(case/'outp').read_text(errors='replace')
    done=re.findall(r'run terminated when\s+([\d.,eE+\-]+)\s+particle histories were done',text,re.I)
    if not done or int(float(done[-1].replace(',','')))!=info['nps']:
        raise ValueError('No complete normal NPS termination; partial runs cannot represent this acquisition')
    # Fail on actual diagnostics, not a harmless listing of the LOST card.
    if re.search(r'\blost particle\s+(?:no\.|number)|\bparticle\s+\d+\s+got lost|^\s*(?:fatal error|fatal message)',text,re.I|re.M):
        raise ValueError('MCNP reported a lost particle or fatal error; inspect outp')
    for count in re.findall(r'([\d,]+)\s+fatal errors?',text,re.I):
        if int(count.replace(',','')):raise ValueError('Nonzero fatal errors')
    for count in re.findall(r'([\d,]+)\s+particles?\s+(?:were\s+)?lost',text,re.I):
        if int(count.replace(',','')):raise ValueError('Nonzero lost particles')
    info['completed_nps']=info['nps']
    return info

def read_captures(path,info,dataset_path=None,chunk_size=200000,capture_mt='auto'):
    required={'cell_id','zaid','reaction_type','particle_type','nps','time','energy','weight'}
    pieces={101:[],103:[]}; scanned=0; reaction_counts={}
    with h5py.File(path,'r') as f:
        available=[]
        f.visititems(lambda name,obj: available.append((name,obj.dtype.names)) if isinstance(obj,h5py.Dataset) else None)
        if dataset_path is None:
            candidates=[n for n,fields in available if required<=set(fields or ()) and n.lower().split('/')[-1]=='collision']
            if len(candidates)!=1:
                raise ValueError(f'Cannot identify one Collision dataset; use --dataset. Available: {available}')
            dataset_path=candidates[0]
        ds=f[dataset_path]
        if ds.ndim!=1 or not required<=set(ds.dtype.names or ()):
            raise ValueError(f'Unexpected Collision schema: {ds.dtype}')
        for start in range(0,len(ds),chunk_size):
            rows=ds[start:start+chunk_size]; scanned+=len(rows)
            rows=rows[(rows['particle_type']==1)&(rows['cell_id']==info['detector_cell'])&
                      (rows['zaid']==info['detector_za'])]
            codes,counts=np.unique(rows['reaction_type'],return_counts=True)
            for code,count in zip(codes,counts):
                reaction_counts[int(code)]=reaction_counts.get(int(code),0)+int(count)
            rows=rows[np.isin(rows['reaction_type'],[101,103])]
            if not len(rows): continue
            if not np.allclose(rows['weight'],1,rtol=0,atol=1e-10):
                raise ValueError('Non-unit capture weights: raw-count Feynman statistics invalid')
            if np.any(~np.isfinite(rows['time'])) or np.any(rows['time']<0):
                raise ValueError('Invalid capture times')
            if np.any(~np.isfinite(rows['energy'])) or np.any(rows['energy']<0):
                raise ValueError('Invalid incident capture energies')
            if np.any(rows['nps']<1) or np.any(rows['nps']>info['completed_nps']) or np.any(rows['nps']!=np.floor(rows['nps'])):
                raise ValueError('Capture history IDs outside completed NPS')
            ev=np.empty(len(rows),dtype=EVENT_DTYPE)
            ev['time_s']=rows['time']*1e-8; ev['energy_MeV']=rows['energy']; ev['history']=rows['nps']
            for code in [101,103]:
                subset=ev[rows['reaction_type']==code]
                if len(subset): pieces[code].append(subset)
    observed=[code for code in [101,103] if pieces[code]]
    if capture_mt=='auto':
        if len(observed)>1:
            raise ValueError(f'Both aggregate MT101 and resolved MT103 are present: {reaction_counts}. '
                             'Inspect event conventions before choosing --capture-mt 101 or 103; not summing them.')
        selected_mt=observed[0] if observed else None
    else:
        selected_mt=int(capture_mt)
        if selected_mt not in [101,103]: raise ValueError('Capture MT must be auto, 101, or 103')
        if not pieces[selected_mt] and observed:
            raise ValueError(f'Requested MT{selected_mt} absent but capture-like codes {observed} exist. '
                             'Use --capture-mt auto or inspect the reaction-code audit.')
    chosen=pieces.get(selected_mt,[])
    events=np.concatenate(chosen) if chosen else np.empty(0,dtype=EVENT_DTYPE)
    events.sort(order='time_s')
    # Multiple captures from the same SF history are physically meaningful.
    definition={101:'He3 aggregate disappearance/absorption (not reaction-resolved n,p)',
                103:'He3 reaction-resolved n,p',None:'No MT101 or MT103 detector records found'}[selected_mt]
    return events,dict(dataset=dataset_path,collision_rows=scanned,selected_captures=len(events),
                       detector_reaction_counts=reaction_counts,capture_mt_selected=selected_mt,
                       capture_definition=definition,
                       ptrac_bytes=path.stat().st_size)


def profile(times,start,stop,widths,blocks=10):
    """Full nonoverlapping gates, including zeros; omit only final partial gate."""
    rows=[]
    for width in widths:
        gates=int(np.floor((stop-start)/width+1e-10))
        if gates<max(50,2*blocks):continue
        end=min(stop,start+gates*width)
        t=times[(times>=start)&(times<end)]
        indices=np.minimum(np.floor((t-start)/width).astype(np.int64),gates-1)
        occupied,counts=np.unique(indices,return_counts=True)
        counts=counts.astype(float);total=counts.sum();squares=np.dot(counts,counts)
        mean=total/gates;factorial=(squares-total)/gates
        y=factorial/mean-mean if total else float('nan')
        # Bessel-corrected variance/mean - 1; not claimed to remove all ratio bias.
        sample_y=(squares-total*total/gates)/((gates-1)*mean)-1 if total else float('nan')
        b=occupied*blocks//gates
        edges=(np.arange(blocks+1,dtype=np.int64)*gates+blocks-1)//blocks
        bg=np.diff(edges);bt=np.bincount(b,weights=counts,minlength=blocks)
        bs=np.bincount(b,weights=counts*counts,minlength=blocks)
        dg=gates-bg;dt=total-bt;ds=squares-bs
        with np.errstate(invalid='ignore',divide='ignore'):
            deleted=(ds-dt)/dt-dt/dg
        se=float(np.sqrt((blocks-1)/blocks*np.sum((deleted-deleted.mean())**2))) if np.all(np.isfinite(deleted)) else float('nan')
        rows.append(dict(gate_seconds=float(width),gates=gates,counts=int(total),
                         mean_count=float(mean),second_factorial_moment=float(factorial),
                         feynman_y=float(y),sample_variance_y=float(sample_y),
                         block_jackknife_se=se,gate_window_end_seconds=float(end)))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run',type=Path,help='Run directory containing input.inp, case.json, outp')
    p.add_argument('--ptrac',type=Path,help='Explicit single merged HDF5 file')
    p.add_argument('--dataset',help='Collision dataset path for nonstandard layouts')
    p.add_argument('--capture-mt',choices=['auto','101','103'],default='auto')
    p.add_argument('--audit-only',action='store_true',help='Required for the short pilot')
    p.add_argument('--gate-min',type=float,default=1e-6)
    p.add_argument('--gate-max',type=float,default=1e-2)
    p.add_argument('--gate-count',type=int,default=50)
    args=p.parse_args();info=run_info(args.run)
    if info['pilot'] and not args.audit_only:p.error('Pilot is diagnostic only; use --audit-only')
    if not 0<args.gate_min<=args.gate_max or args.gate_count<1:p.error('Invalid gate range')
    ptrac=args.ptrac
    if ptrac is None:
        candidates=sorted(set(args.run.glob('*.h5'))|set(args.run.glob('*.hdf5')))
        if len(candidates)!=1:p.error('Expected one merged PTRAC HDF5 file; supply --ptrac and verify MPI completeness')
        ptrac=candidates[0]
    events,audit=read_captures(ptrac,info,args.dataset,capture_mt=args.capture_mt)
    start=info['observation_start_seconds'];stop=info['observation_end_seconds']
    times=events['time_s'];selected=(times>=start)&(times<stop)
    audit.update(completed_nps=info['nps'],input_sha256=info['input_sha256'],
                 source_seconds=info['source_duration_seconds'],observation_seconds=[start,stop],
                 captures_in_window=int(selected.sum()),captures_before_window=int((times<start).sum()),
                 captures_after_window=int((times>=stop).sum()),
                 observed_rate_cps=float(selected.sum()/(stop-start)),
                 all_time_captures_per_source_event=float(len(events)/info['nps']),
                 detector_response='Ideal gas absorption count; no discriminator, wall-effect, dead-time or electronics model',
                 startup=(info['settings']['warmup_seconds']==0),
                 statistical_note='Nonoverlapping full gates, including zeros. Block jackknife is approximate; widths are correlated.')
    dest=args.run/'results';dest.mkdir(exist_ok=True)
    (dest/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    np.save(dest/'captures.npy',events,allow_pickle=False)
    print(json.dumps(audit,indent=2))
    if args.audit_only:return
    rows=profile(times,start,stop,np.geomspace(args.gate_min,args.gate_max,args.gate_count))
    if not rows:raise ValueError('No gate widths leave at least 50 full gates')
    with (dest/'feynman_y.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,3,figsize=(13,4))
    for ax,key,label in zip(axs,['mean_count','second_factorial_moment','feynman_y'],['Mean count','Second factorial moment','Feynman Y']):
        ax.plot([r['gate_seconds'] for r in rows],[r[key] for r in rows],'.-')
        ax.set(xscale='log',xlabel='Gate width (s)',ylabel=label);ax.grid(alpha=.2)
    axs[2].axhline(0,c='gray',lw=.7)
    fig.suptitle('Ideal external He-3 response' + (' — startup acquisition' if audit['startup'] else ''))
    fig.tight_layout();fig.savefig(dest/'feynman_y.png',dpi=180);plt.close(fig)

if __name__=='__main__':main()
