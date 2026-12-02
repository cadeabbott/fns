"""Independent model-specific reference classifier from the report geometry audit."""
from pathlib import Path
import re
import numpy as np
FUEL = list(range(11,20)) + list(range(110,133)) + list(range(31,35))
CLAD = {s:int("10"+str(s)) for s in FUEL}
NATURAL_U,HOMOGENIZED_U_AL=1,7

def read_deck(path):
    cards=[]
    for line in path.read_text().splitlines()[1:]:
        if not line.strip() or re.match(r'^\s*[cC](?:\s|$)',line): continue
        line=line.split('$')[0].rstrip()
        if line[:5].isspace(): cards[-1]+=' '+line.strip()
        else: cards.append(line.strip())
    surfaces={}; materials={}; cells={}
    for card in cards:
        f=card.split()
        if len(f)<2: continue
        if f[1].lower() in ['rpp','rcc']:
            surfaces[int(f[0])]=(f[1].lower(),np.array(f[2:],float))
        elif re.fullmatch(r'm\d+',f[0],re.I):
            materials[int(f[0][1:])]={int(z.split('.')[0]):float(w) for z,w in zip(f[1::2],f[2::2])}
        elif f[0].isdigit() and re.fullmatch(r'\d+',f[1]): cells[int(f[0])]=card
    loading=np.array(re.search(r'fill\s*=\s*0:4\s+0:4\s+0:2(.*?)imp:n','\n'.join(cards),re.S)[1].split(),int).reshape(3,5,5)
    return dict(path=path,cards=cards,surfaces=surfaces,materials=materials,cells=cells,loading=loading)

def weights(deck,mat):
    m=deck['materials'][mat]
    assert all(v<0 for v in m.values()) or len(m)==1
    total=sum(abs(v) for v in m.values())
    return {k:abs(v)/total for k,v in m.items()}

def box(deck,s): return deck['surfaces'][s][1].reshape(3,2)
def inside(p,b): return np.logical_and.reduce([(a>=lo)&(a<hi) for a,(lo,hi) in zip(p,b)])
def incylinder(p,c):
    start=c[:3]; vec=c[3:6]; axis=int(np.argmax(np.abs(vec))); length=vec[axis]
    assert length>0 and np.count_nonzero(vec)==1
    radial=sum((p[i]-start[i])**2 for i in range(3) if i!=axis)
    return (p[axis]>=start[axis])&(p[axis]<start[axis]+length)&(radial<c[6]**2)

def classify(deck,p):
    b={s:box(deck,s) for s in [81,910,911,912,913,914,915,916,917,918,999]}
    hit={s:inside(p,v) for s,v in b.items()}
    if 403 not in deck['cells']:
        hit[912]=np.zeros_like(hit[912])
    regions=[hit[910],hit[911],hit[912],hit[913]&~hit[81],hit[916],hit[917],
             hit[914]&~hit[916],hit[915]&~hit[917],hit[918]&~hit[913]&~hit[914]&~hit[915],hit[81]]
    assert np.all(np.sum(regions,axis=0)<=1)
    result=np.where(hit[999],4,0).astype(np.uint8)
    for region,mat in zip(regions,[5,6,6,4,4,4,3,3,5,4]): result[region]=mat
    mask=hit[81]
    pitch=np.diff(box(deck,72),axis=1).ravel()
    ijk=[np.floor((a[mask]-box(deck,72)[i,0])/pitch[i]).astype(int) for i,a in enumerate(p)]
    local=[a[mask]-i*d for a,i,d in zip(p,ijk,pitch)]
    univ=deck['loading'][ijk[2],ijk[1],ijk[0]]
    mat=np.full(local[0].shape,3,dtype=np.uint8)
    mat[inside(local,box(deck,61))]=4
    poly=inside(local,box(deck,21))|inside(local,box(deck,41))
    mat[poly]=np.where(univ[poly]==5,4,2)
    for s in FUEL:
        loaded=(univ==2)|((univ==3)&(s not in range(31,35)))
        typ,surf=deck['surfaces'][s]
        if typ=='rpp': mat[loaded&inside(local,surf.reshape(3,2))]=HOMOGENIZED_U_AL
        else:
            mat[loaded&incylinder(local,deck['surfaces'][CLAD[s]][1])]=3
            mat[loaded&incylinder(local,surf)]=NATURAL_U
    result[mask]=mat
    return result

