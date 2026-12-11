#!/usr/bin/env python3
"""Build M2 + external He-3 detector and mixed timed source. Python 3.6+.

Run from this directory: python3 generate.py
No solver execution. Change settings.json and regenerate prepared inputs.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import re
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'templates/mcnp/m2_reduced/input.inp'
GAS, WALL, SUPPORT, AIR, HOLLOW, WORLD = 9701, 9702, 9703, 9704, 9705, 9900
# Same inventory reference data as the existing spontaneous-fission study.
# ZA, molar mass g/mol, half-life years, SF branch percent, reference nu.
# Native MCNP PRINT 38 data determine sampled isotope/multiplicity/spectrum.
ISOTOPES = [(92234,234.0409523,2.455e5,1.64e-9,1.81),
            (92235,235.0439301,7.04e8,7.0e-9,1.86),
            (92238,238.0507884,4.468e9,5.45e-5,2.01)]

def cards(block):
    result = []
    for raw in block.splitlines():
        if not raw.strip() or re.match(r'^\s*[cC](\s|$)', raw):
            continue
        line = raw.split('$')[0].rstrip()
        if not line:
            continue
        if line[:5].isspace():
            if not result:
                raise ValueError('Orphan continuation')
            result[-1] += ' ' + line.strip()
        else:
            result.append(line.strip())
    return result

def split_deck(text):
    sections = re.split(r'\n[ \t]*\n', text.strip())
    if len(sections) != 3:
        raise ValueError('Expected title/cells, surfaces, data')
    return cards(sections[0].split('\n',1)[1]), cards(sections[1]), cards(sections[2])

def wrap(card):
    lines, line = [], ''
    for word in card.split():
        if line and len(line)+len(word)+1 > 78:
            lines.append(line); line = '     '+word
        else:
            line += (' ' if line else '')+word
    return '\n'.join(lines+[line])

def fmt(values):
    return ' '.join('{:.14g}'.format(float(v)) for v in values)

def inventory(cell, surface, data):
    boxes = {int(c.split()[0]):np.array(c.split()[2:],float).reshape(3,2)
             for c in surface if c.split()[1].lower()=='rpp'}
    pitch = boxes[72][:,1]-boxes[72][:,0]
    lat = next(c for c in cell if c.startswith('91 '))
    match = re.search(r'fill=0:4\s+0:4\s+0:2\s+(.*?)\s+imp:n',lat,re.I)
    loading = np.array(match[1].split(),int).reshape(3,5,5)
    local = {}
    for c in cell:
        m = re.fullmatch(r'(\d+) (100|103) (-[\d.eE+-]+) -(\d+) u=(\d+) imp:n=1',c)
        if m:
            cid,mat,density,surf,u=m.groups()
            local.setdefault(int(u),[]).append((int(cid),int(mat),-float(density),int(surf)))
    slugs, sources = [], []
    for k in range(3):
        for j in range(5):
            for i in range(5):
                u=int(loading[k,j,i]);offset=np.array([i,j,k])*pitch
                for cid,mat,density,surf in local.get(u,[]):
                    b=boxes[surf];vol=float(np.prod(b[:,1]-b[:,0]))
                    row=dict(cell=cid,material=mat,universe=u,surface=surf,ijk=[i,j,k],
                             path='({}<91[{} {} {}]<81)'.format(cid,i,j,k),
                             local_box=b.tolist(),global_box=(b+offset[:,None]).tolist(),
                             volume_cm3=vol,mass_g=vol*density)
                    if mat==100:slugs.append(row)
                    elif u==9:sources.append(row)
    if len(slugs)!=2367 or len(sources)!=1 or sources[0]['ijk']!=[2,4,2]:
        raise ValueError('Unexpected revised fuel inventory / R3 source slot')
    material=next(c for c in data if c.lower().startswith('m100 ')).split()[1:]
    fractions={int(z.split('.')[0]):-float(w) for z,w in zip(material[::2],material[1::2])}
    norm=sum(fractions.values());fractions={z:w/norm for z,w in fractions.items()}
    if not all(w>0 for w in fractions.values()):raise ValueError('Expected mass fractions')
    total_mass=sum(s['mass_g'] for s in slugs)
    rates=[]
    for za,molar,half,branch,nu in ISOTOPES:
        isotope_mass=total_mass*fractions[za]
        rate=isotope_mass/molar*6.02214076e23*math.log(2)/(half*365.25*86400)*branch/100
        rates.append(dict(za=za,mass_g=isotope_mass,half_life_years=half,
                          sf_branch_percent=branch,sf_events_per_s=rate,reference_nu=nu,
                          reference_neutrons_per_s=rate*nu))
    return boxes, slugs, sources[0], rates

def dimensions(boxes,s):
    r=s['tube_outer_diameter_cm']/2;w=s['tube_wall_and_end_cap_cm']
    length=s['tube_total_length_cm'];inside=s['support_inside_width_depth_cm'];t=s['support_wall_cm']
    if not(0<w<r and length>2*w and inside>0 and t>0):raise ValueError('Invalid apparatus dimensions')
    for key in ['he3_pressure_atm_absolute','gas_temperature_K','support_height_cm','outside_air_margin_cm']:
        if not math.isfinite(s[key]) or s[key]<=0:raise ValueError('Invalid '+key)
    for key in ['tube_to_shield_plane_gap_cm','tube_to_support_gap_cm','tube_bottom_above_platform_cm']:
        if not math.isfinite(s[key]) or s[key]<0:raise ValueError('Invalid '+key)
    x=float(boxes[917][0].mean());base=float(boxes[918][1,0]);front=float(boxes[918][2,0])
    z=front-r-s['tube_to_shield_plane_gap_cm'];yb=base+s['tube_bottom_above_platform_cm']
    tube=[x,yb,z,0,length,0,r];gas=[x,yb+w,z,0,length-2*w,0,r-w]
    outer=inside+2*t;back=z-r-s['tube_to_support_gap_cm']
    support=np.array([[x-outer/2,x+outer/2],[base,base+s['support_height_cm']],[back-outer,back]])
    hollow=support.copy();hollow[[0,2],0]+=t;hollow[[0,2],1]-=t
    world=boxes[999].copy();margin=s['outside_air_margin_cm']
    tube_box=np.array([[x-r,x+r],[yb,yb+length],[z-r,z+r]])
    world[:,0]=np.minimum(np.minimum(world[:,0],support[:,0]),tube_box[:,0])-margin
    world[:,1]=np.maximum(np.maximum(world[:,1],support[:,1]),tube_box[:,1])+margin
    rho=s['he3_pressure_atm_absolute']*101325*.0030160293/(8.314462618*s['gas_temperature_K'])/1000
    return dict(tube_rcc=tube,gas_rcc=gas,support_rpp=support.ravel().tolist(),
                support_hollow_rpp=hollow.ravel().tolist(),world_rpp=world.ravel().tolist(),
                gas_density_g_cm3=rho,gas_volume_cm3=math.pi*(r-w)**2*(length-2*w),
                support_outside_width_depth_cm=outer,platform_top_y_cm=base,
                gas_atoms_barn_cm=rho/3.0160293*6.02214076e23*1e-24)

def build(template,s,spectrum,pilot=False):
    cell,surfaces,data=split_deck(template)
    boxes,slugs,source,rates=inventory(cell,surfaces,data);d=dimensions(boxes,s)
    if any(int(c.split()[0]) in [GAS,WALL,SUPPORT,AIR,HOLLOW,WORLD] for c in cell+surfaces):
        raise ValueError('New geometry IDs collide with M2')
    cell=[c if not c.startswith('999 ') else '999 0 {} imp:n=0'.format(WORLD) for c in cell]
    cell += ['c External detector and open-ended square aluminum support.',
             '{} 200 -{:.16g} -{} imp:n=1 vol={:.14g}'.format(GAS,d['gas_density_g_cm3'],GAS,d['gas_volume_cm3']),
             '{} 102 -2.6989 -{} {} imp:n=1'.format(WALL,WALL,GAS),
             '{} 102 -2.6989 -{} {} imp:n=1'.format(SUPPORT,SUPPORT,HOLLOW),
             '{} 103 -0.001205 -{} 999 #{} #{} #{} imp:n=1'.format(AIR,WORLD,GAS,WALL,SUPPORT)]
    surfaces += ['{} rcc {}'.format(GAS,fmt(d['gas_rcc'])),'{} rcc {}'.format(WALL,fmt(d['tube_rcc'])),
                 '{} rpp {}'.format(SUPPORT,fmt(d['support_rpp'])),'{} rpp {}'.format(HOLLOW,fmt(d['support_hollow_rpp'])),
                 '{} rpp {}'.format(WORLD,fmt(d['world_rpp']))]
    # Existing physical geometry and material cards are retained. 999 now
    # separates the former M2 envelope from surrounding air, not a kill face.
    data=[c for c in data if c.split()[0].lower() not in ['kcode','ksrc','kopts']]
    if any(re.match(r'^(sdef|ptrac|nps|cut:n|fmult|rand)\b',c,re.I) for c in data):
        raise ValueError('Unexpected existing source/physics controls')
    sf=sum(r['sf_events_per_s'] for r in rates) if s['include_fuel_spontaneous_fission'] else 0.
    ambe=float(s['ambe_neutrons_per_second']);duration=float(s['acquisition_seconds']);warm=float(s['warmup_seconds'])
    if not(ambe>0 and duration>0 and warm>=0):raise ValueError('Invalid source rate or duration')
    event_rate=ambe+sf;source_seconds=duration+warm
    expected=event_rate*source_seconds
    nps=int(np.random.RandomState(s['count_seed']).poisson(expected)) if s['poisson_history_count'] else int(round(expected))
    if pilot:
        nps=int(s['pilot_histories']);source_seconds=nps/event_rate;duration=source_seconds;warm=0.
    if nps<=0 or s['mcnp_seed']<=0 or s['mcnp_seed']%2!=1:raise ValueError('Invalid histories or seed')
    selected=slugs if sf else []
    entries=selected+[source]
    sum_mass=sum(r['mass_g'] for r in selected)
    probabilities=[sf*r['mass_g']/sum_mass for r in selected]+[ambe]
    source_cards=['c One mixed history = one AmBe neutron OR one SF event.',
                  'c Uniform absolute times; native SF multiplicity/spectrum.',
                  'sdef cel=d1 par=fcel=d6 x=fcel=d2 y=fcel=d3 z=fcel=d4',
                  '     tme=d5 erg=fcel=d7 wgt=1',
                  'si1 L '+' '.join(e['path'] for e in entries),
                  'sp1 D '+fmt(probabilities),
                  'ds6 L '+' '.join(['-SF']*len(selected)+['N']),
                  'ds7 S '+' '.join(['0']*len(selected)+['90']),
                  'si5 H 0 {:.14g}'.format(source_seconds*1e8),'sp5 D 0 1']
    # The independent CEL path selects the physical lattice instance.
    # Each X/Y/Z interval is local to that path's source universe.
    intervals=[];number=10
    for axis in range(3):
        lookup={};choices=[]
        for row in entries:
            interval=tuple(row['local_box'][axis])
            if interval not in lookup:
                lookup[interval]=number
                intervals += ['si{} H {}'.format(number,fmt(interval)),'sp{} D 0 1'.format(number)]
                number+=1
            choices.append(str(lookup[interval]))
        source_cards += ['ds{} S '.format(axis+2)+' '.join(choices)]
    if number>=90:raise ValueError('Too many interval distributions')
    edges=np.array(spectrum['energy_edges_MeV']);weights=np.array(spectrum['bin_weights'])
    if len(edges)!=len(weights)+1 or np.any(np.diff(edges)<=0) or np.any(weights<0) or weights.sum()<=0:
        raise ValueError('Invalid AmBe histogram')
    source_cards+=intervals+['c Effective emitted AmBe spectrum: SAND2014-16188 pp117-118.',
                            'si90 H '+fmt(edges),'sp90 D '+fmt(np.r_[0,weights])]
    data += ['m200 2003.00c -1','c Analog unweighted capture and standard fission multiplicity.',
             'cut:n 2j 0 0','fmult method=3 data=3 shift=1',
             'c Explicit total nu: natural prompt and delayed sampling, no bias.', 'totnu']
    if s['poly_sab']:
        if not re.fullmatch(r'[A-Za-z0-9_.-]+',s['poly_sab']):raise ValueError('Invalid S(a,b) identifier')
        data += ['mt101 '+s['poly_sab']]
    data+=['fc4 Integrated He3(n,p) reactions per mixed source event',
           'f4:n {}'.format(GAS),'fm4 -1 200 103','sd4 1',
           'fc14 Integrated He3 absorption reactions per mixed source event',
           'f14:n {}'.format(GAS),'fm14 -1 200 101','sd14 1']
    data+=source_cards
    if pilot:
        data+=['c Pilot records all source/bank/collision/termination events.',
               'ptrac file=hdf5 type=n event=src,bnk,col,ter flushnps=100']
    else:
        data+=['c Capture selection is performed offline; scattering is also logged.',
               'ptrac file=hdf5 type=n event=col filter={},cel'.format(GAS),
               '     flushnps={}'.format(int(s['ptrac_flush_histories']))]
    data+=['print 10 38 110 115 117','prdmp 1000000 1000000 1 2 100000',
           'rand seed={}'.format(s['mcnp_seed']+(2000000 if pilot else 0)),
           'nps {}'.format(nps),'c No time cutoff: descendants may finish after the source stops.']
    text='FNS M2 external He3 - mixed volumetric AmBe and SF - '+('pilot' if pilot else '10s default')+'\n'
    text+='\n'.join(wrap(c) for c in cell)+'\n\n'+'\n'.join(wrap(c) for c in surfaces)+'\n\n'
    # Source continuation strings above are intentionally joined before wrapping.
    text+='\n'.join(wrap(c) if not c.startswith('     ') else c for c in data)+'\n'
    meta=dict(pilot=pilot,settings=s,dimensions=d,nps=nps,expected_source_events=expected if not pilot else nps,
              source_duration_seconds=source_seconds,source_duration_shakes=source_seconds*1e8,
              observation_start_seconds=warm,observation_end_seconds=warm+duration,
              acquisition_seconds=duration,ambe_neutrons_per_s=ambe,sf_events_per_s=sf,
              total_source_events_per_s=event_rate,realized_total_events_per_s=nps/source_seconds,
              reference_sf_neutrons_per_s=sum(r['reference_neutrons_per_s'] for r in rates) if sf else 0,
              isotope_rates=rates,fuel_slug_count=len(slugs),ambe_slot=source,
              ambe_volume_emission_density_n_cm3_s=ambe/source['volume_cm3'],
              spectrum_mean_MeV=float(np.sum(weights*(edges[:-1]+edges[1:])/2)/weights.sum()),
              detector_cell=GAS,detector_material=200,detector_za=2003,
              template_sha256=hashlib.sha256(template.encode()).hexdigest(),
              input_sha256=hashlib.sha256(text.encode()).hexdigest(),
              count_convention='Poisson N with iid uniform times' if s['poisson_history_count'] and not pilot else 'Fixed total count with iid uniform times',
              source_notes=['R3 uniform volume is the entire removed M2 prism; capsule remains omitted.',
                            'SF absolute rate uses inventory decay data; MCNP native PRINT 38 determines isotope selection and emitted multiplicity.',
                            'Reference SF neutron rate is not an imposed override of native MCNP multiplicity.',
                            'No prehistory at default warmup=0: startup acquisition, not proven stationary response.',
                            'Gas cavity minus 1-mm aluminum walls/end caps is entirely active by assumption.',
                            'M2 cropped steel base/concrete retained; no room or full platform extension added.',
                            'Thermal scattering is inherited from M2 (free gas) unless poly_sab is supplied.'])
    return text,meta,slugs

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--settings',type=Path,default=HERE/'settings.json')
    args=p.parse_args();s=json.loads(args.settings.read_text());spectrum=json.loads((HERE/'ambe_spectrum.json').read_text())
    template=BASE.read_text()
    for pilot in [False,True]:
        text,meta,slugs=build(template,s,spectrum,pilot)
        dest=HERE/('pilot' if pilot else 'prepared');dest.mkdir(exist_ok=True)
        (dest/'input.inp').write_text(text);(dest/'case.json').write_text(json.dumps(meta,indent=2)+'\n')
        print('{}: NPS={:,}; duration={:.9g} s; AmBe={:.9g} n/s; SF={:.9g} events/s'.format(dest.name,meta['nps'],meta['source_duration_seconds'],meta['ambe_neutrons_per_s'],meta['sf_events_per_s']))
    with (HERE/'prepared/source_inventory.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(['cell_path','universe','mass_g','volume_cm3'])
        w.writerows([r['path'],r['universe'],r['mass_g'],r['volume_cm3']] for r in slugs)

if __name__=='__main__':main()
