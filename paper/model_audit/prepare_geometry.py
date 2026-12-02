"""Audit existing FNS decks and render report figures; no transport is run.

Run with a Python environment containing numpy and matplotlib:
  python prepare_geometry.py --workspace /path/to/Dissertation
The input decks remain unchanged. Outputs are relative to this report folder.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
from collections import Counter
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Circle, Rectangle, Patch

REPORT = Path(__file__).resolve().parents[1]
FUEL = list(range(11,20)) + list(range(110,133)) + list(range(31,35))
CLAD = {s:int('10'+str(s)) for s in FUEL}
NATURAL_U, HOMOGENIZED_U_AL = 1, 7  # Distinct rendering materials.
COLORS = ['#ffffff','#D8A230','#83B9AD','#B6C3D0','#F0F5F8','#566475','#CBB898','#B95B20']
LABELS = ['Outside','Natural uranium','Polyethylene','Aluminum','Air','Steel','Concrete','Homogenized U-Al']
CMAP = ListedColormap(COLORS)
NORM = BoundaryNorm(np.arange(-.5,len(COLORS)+.5),len(COLORS))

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

def audit(original,square):
    assert np.array_equal(original['loading'],square['loading'])
    for s,(typ,data) in original['surfaces'].items():
        if typ=='rpp': assert np.array_equal(data,square['surfaces'][s][1])
    for m in range(101,107): assert original['materials'][m]==square['materials'][m]
    rho_u=abs(float(original['cells'][11].split()[2]))
    rho_al=abs(float(original['cells'][CLAD[11]].split()[2]))
    rho_h=abs(float(square['cells'][11].split()[2]))
    wu=weights(original,100); wh=weights(square,100)
    errors=[]; volume_errors=[]; records=[]
    for s in FUEL:
        u=original['surfaces'][s][1]; c=original['surfaces'][CLAD[s]][1]
        axis=int(np.argmax(c[3:6])); other=[i for i in range(3) if i!=axis]
        L=float(np.linalg.norm(c[3:6])); ell=float(np.linalg.norm(u[3:6]))
        V=math.pi*c[6]**2*L; Vu=math.pi*u[6]**2*ell
        mass={i:rho_u*Vu*w for i,w in wu.items()}; mass[13027]=rho_al*(V-Vu)
        b=box(square,s); Vh=float(np.prod(b[:,1]-b[:,0]))
        assert np.allclose(b[axis],[c[axis],c[axis]+L],atol=1e-12,rtol=0)
        assert np.allclose(b[other].mean(axis=1),c[other],atol=1e-12,rtol=0)
        assert np.allclose(np.diff(b[other],axis=1),math.sqrt(math.pi)*c[6],atol=1e-12,rtol=0)
        # Entire original and replacement elements lie within their poly-block envelopes.
        poly=box(square,41 if s in range(31,35) else 21)
        assert np.all(b[:,0]>=poly[:,0]) and np.all(b[:,1]<=poly[:,1])
        for i in other:
            assert c[i]-c[6]>=poly[i,0] and c[i]+c[6]<=poly[i,1]
        assert c[axis]>=poly[axis,0] and c[axis]+L<=poly[axis,1]
        for isotope,m0 in mass.items(): errors.append((rho_h*Vh*wh[isotope]-m0)/m0)
        volume_errors.append((Vh-V)/V)
        records.append(dict(surface=s,volume_original=V,volume_square=Vh))
    # Verify the actual 68 material-100 cell definitions and disabled clad cells.
    converted=[c for c in square['cells'].values() if c.split()[1]=='100']
    assert len(converted)==68
    assert all(abs(float(c.split()[2]))==rho_h for c in converted)
    for cid,card in original['cells'].items():
        if re.search(r'\bu=[23]\b',card) and card.split()[1]=='102':
            # A clad cell has a positive inner-cylinder and negative outer-cylinder region.
            if re.search(r'\s\d+\s-10\d+\s',card): assert cid not in square['cells']
    for i,s in enumerate(FUEL):
        for t in FUEL[i+1:]:
            a=box(square,s); b=box(square,t)
            assert not np.all(np.minimum(a[:,1],b[:,1])-np.maximum(a[:,0],b[:,0])>1e-12)
    count=Counter(original['loading'].ravel().tolist()); nslug=36*count[2]+32*count[3]
    assert max(map(abs,errors))<1e-12
    assert max(map(abs,volume_errors))<1e-12
    u=original['surfaces'][11][1]; c=original['surfaces'][CLAD[11]][1]
    V=math.pi*c[6]**2*np.linalg.norm(c[3:6]); Vu=math.pi*u[6]**2*np.linalg.norm(u[3:6])
    out=dict(outer_radius=float(c[6]),fuel_radius=float(u[6]),outer_length=float(np.linalg.norm(c[3:6])),
        fuel_length=float(np.linalg.norm(u[3:6])),side=math.sqrt(math.pi)*float(c[6]),outer_volume=float(V),
        uranium_volume=float(Vu),aluminum_volume=float(V-Vu),uranium_mass=float(rho_u*Vu),
        aluminum_mass=float(rho_al*(V-Vu)),density=rho_h,uranium_density=rho_u,aluminum_density=rho_al,
        loading_counts=count,total_slugs=nslug,converted_cell_definitions=len(converted),
        max_relative_isotope_inventory_error=max(map(abs,errors)),max_relative_volume_error=max(map(abs,volume_errors)),
        source_uranium_weights=wu,homogeneous_weights=wh,per_surface=records,
        sources={str(d['path']):hashlib.sha256(d['path'].read_bytes()).hexdigest() for d in [original,square]})
    return out

def reduced_model(square):
    text=square['path'].read_text()
    b=box(square,918); replacements={}
    for s in [910,911]:
        current=box(square,s).copy(); current[0]=b[0]; current[2]=b[2]
        replacements[s]=current
    outer=b.copy(); outer[1,0]=box(square,911)[1,0]; replacements[999]=outer
    for s,new in replacements.items():
        text,n=re.subn(r'^'+str(s)+r'\s+rpp[^\n]*',str(s)+' rpp '+' '.join(f'{x:.12g}' for x in new.ravel()),text,flags=re.M)
        assert n==1
    text,n=re.subn(r'^998\s+[^\n]*\n','',text,flags=re.M); assert n==1
    text,n=re.subn(r'^403\s+[^\n]*\n','',text,flags=re.M); assert n==1
    text=text.replace(text.splitlines()[0], 'FNS square elements - reduced box with concrete pedestal',1)
    text=text.replace('\n','\nc Slab footprints cropped to the steel-shield footprint.\nc Concrete pedestal cell 402 retained; lower floor 403 and room air 998 removed.\nc Geometry derivative; no transport calculation performed.\n',1)
    path=REPORT/'models/FNS_squgs_trimmed_with_concrete.inp'; path.write_text(text)
    new=read_deck(path)
    assert np.array_equal(new['loading'],square['loading']) and new['materials']==square['materials']
    assert new['cells']=={k:v for k,v in square['cells'].items() if k not in [403,998]}
    for s in square['surfaces']:
        if s not in replacements: assert np.array_equal(new['surfaces'][s][1],square['surfaces'][s][1])
    # Root geometry is a stack of complete slabs plus the shield envelope.
    edges=[np.unique([v for s in [81,910,911,912,913,914,915,916,917,918,999] for v in box(new,s)[a]]) for a in range(3)]
    p=np.meshgrid(*[(e[:-1]+e[1:])/2 for e in edges],indexing='ij')
    whole=inside(p,box(new,999)); parts=sum(inside(p,box(new,s)).astype(int) for s in [910,911,918])
    assert np.all(parts==whole.astype(int))
    for s in [81,913,914,915,916,917]:
        assert np.all(box(new,s)[:,0]>=b[:,0]) and np.all(box(new,s)[:,1]<=b[:,1])
    new['partition_regions_checked']=int(whole.size)
    return new

def render_models(original,square,reduced):
    fig,axes=plt.subplots(2,3,figsize=(10.4,7.4),layout='constrained')
    details=[]
    for col,(deck,title) in enumerate([(original,'(a) Original geometry: M0'),(square,'(b) Homogenized geometry: M1'),(reduced,'(c) Reduced domain: M2')]):
        for row in range(2):
            a,b,fixed,cut=0,1,2,33.02
            ax=axes[row,col]
            lo,hi=(-100,200) if row==0 else (-1.27,16.51)
            e=np.linspace(lo,hi,1501 if row==0 else 1101); mid=(e[:-1]+e[1:])/2
            h,v=np.meshgrid(mid,mid)
            p=[None]*3; p[a]=h; p[b]=v; p[fixed]=np.full(h.shape,cut)
            img=classify(deck,p)
            # Preserve the native material raster in the PDF rather than
            # resampling it at Matplotlib's default figure DPI.
            ax.imshow(img,origin='lower',extent=(lo,hi,lo,hi),cmap=CMAP,norm=NORM,interpolation='none')
            limits=box(deck,999)
            if row==0:
                ax.add_patch(Rectangle((limits[a,0],limits[b,0]),np.diff(limits[a])[0],np.diff(limits[b])[0],fill=False,lw=1.05,ec='#A42E4C',ls='--'))
                ax.add_patch(Rectangle((-1.27,-1.27),17.78,17.78,fill=False,lw=1.2,ec='#145FA4'))
                ax.set_xticks([-100,0,100,200]);ax.set_yticks([-100,0,100,200])
                ax.text(.03,.97,'z = 33.02 cm',transform=ax.transAxes,va='top',fontsize=8)
                ax.set_title(title,fontsize=10)
            else:
                details.append(img)
                ax.set_xticks([0,5,10,15]);ax.set_yticks([0,5,10,15])
                ax.set_title(['(d) Clad cylinders','(e) Homogeneous U-Al prisms','(f) Homogeneous U-Al prisms'][col],fontsize=10)
            ax.set(xlim=(lo,hi),ylim=(lo,hi),xlabel='x (cm)',ylabel='y (cm)',aspect='equal')
            ax.tick_params(labelsize=8)
    assert np.array_equal(details[1],details[2]), 'Cassette geometry changed during trimming'
    probe=tuple(np.array([v]) for v in [43.,-50.,33.02])
    assert classify(reduced,probe)[0]==0, 'Removed floor still appears in renderer'
    probe=tuple(np.array([v]) for v in [43.,-25.,33.02])
    assert classify(reduced,probe)[0]==6, 'Pedestal is missing'
    assert NATURAL_U in details[0] and HOMOGENIZED_U_AL not in details[0]
    assert HOMOGENIZED_U_AL in details[1] and NATURAL_U not in details[1]
    handles=[Patch(facecolor=COLORS[i],edgecolor='#536070',label=LABELS[i]) for i in [NATURAL_U,HOMOGENIZED_U_AL,2,3,4,5,6]]
    fig.legend(handles=handles,loc='outside lower center',ncol=4,fontsize=9,frameon=False)
    fig.savefig(REPORT/'figures/model_comparison.pdf',dpi=600)
    fig.savefig(REPORT/'figures/model_comparison.png',dpi=600);plt.close(fig)

def render_element(a):
    fig,axes=plt.subplots(2,2,figsize=(7.0,6.1),layout='constrained')
    R=a['outer_radius'];r=a['fuel_radius'];L=a['outer_length'];ell=a['fuel_length'];s=a['side']
    axes[0,0].add_patch(Circle((0,0),R,facecolor=COLORS[3],edgecolor='#273849',lw=.8))
    axes[0,0].add_patch(Circle((0,0),r,facecolor=COLORS[1],edgecolor='#273849',lw=.8))
    axes[0,1].add_patch(Rectangle((-s/2,-s/2),s,s,facecolor=COLORS[HOMOGENIZED_U_AL],edgecolor='#273849',lw=.8))
    axes[0,1].add_patch(Circle((0,0),R,fill=False,ls='--',edgecolor='#59677C',lw=.8))
    for ax in axes[0]:
        ax.set(xlim=(-1.6,1.6),ylim=(-1.6,1.6),aspect='equal',xlabel='Transverse coordinate (cm)',ylabel='Transverse coordinate (cm)');ax.tick_params(labelsize=8)
    axes[0,0].set_title('(a) Uranium + aluminum cladding',fontsize=10)
    axes[0,1].set_title('(b) Homogeneous U-Al square',fontsize=10)
    axes[1,0].add_patch(Rectangle((0,-R),L,2*R,facecolor=COLORS[3],edgecolor='#273849',lw=.8))
    axes[1,0].add_patch(Rectangle(((L-ell)/2,-r),ell,2*r,facecolor=COLORS[1],edgecolor='#273849',lw=.8))
    axes[1,1].add_patch(Rectangle((0,-s/2),L,s,facecolor=COLORS[HOMOGENIZED_U_AL],edgecolor='#273849',lw=.8))
    for ax in axes[1]:
        ax.set(xlim=(-.3,L+.3),ylim=(-1.7,1.7),aspect='equal',xlabel='Axial coordinate (cm)',ylabel='Transverse coordinate (cm)');ax.tick_params(labelsize=8)
    axes[1,0].set_title('(c) Original axial section',fontsize=10)
    axes[1,1].set_title('(d) Homogeneous axial section',fontsize=10)
    handles=[Patch(facecolor=COLORS[i],edgecolor='#536070',label=LABELS[i]) for i in [NATURAL_U,HOMOGENIZED_U_AL,3]]
    fig.legend(handles=handles,loc='outside lower center',ncol=3,fontsize=9,frameon=False)
    fig.savefig(REPORT/'figures/element_conversion.pdf')
    fig.savefig(REPORT/'figures/element_conversion.png',dpi=220);plt.close(fig)

def isotope_label(za):
    names={1:'H',6:'C',7:'N',8:'O',11:'Na',12:'Mg',13:'Al',14:'Si',15:'P',16:'S',18:'Ar',19:'K',20:'Ca',25:'Mn',26:'Fe',92:'U'}
    return r'$^{'+str(za%1000)+r'}\mathrm{'+names[za//1000]+'}$'

def write_material_tables(original,square,a):
    lines=[]
    groups=[('Fuel and Structural Materials',[100,101,102,103,104]),('Concrete Composition',[105])]
    labels={100:'Homogeneous U-Al',101:'Polyethylene',102:'Aluminum',103:'Air',104:'Carbon steel',105:'ORNL concrete'}
    for title,mats in groups:
        lines += [r'\begin{table}[htbp]',r'\caption{'+title+' (Normalized Mass Fractions)}',r'\centering\small',r'\begin{tabular}{llr}',r'\toprule Material & Nuclide & Mass fraction\\\midrule']
        for mat in mats:
            w=weights(square,mat)
            for i,(za,value) in enumerate(w.items()):
                formatted=f'{value:.4g}'
                if 'e' in formatted:
                    mantissa,exponent=formatted.split('e')
                    formatted=r'$'+mantissa+r'\times10^{'+str(int(exponent))+'}$'
                lines.append((labels[mat] if i==0 else '')+' & '+isotope_label(za)+' & '+formatted+r'\\')
            if mat!=mats[-1]:lines.append(r'\addlinespace')
        lines += [r'\bottomrule\end{tabular}',r'\end{table}']
    (REPORT/'sections/material_tables.tex').write_text('\n'.join(lines)+'\n')
    isotope_rows=[]
    for za,w in weights(square,100).items():
        before=a['aluminum_mass'] if za==13027 else a['uranium_mass']*weights(original,100)[za]
        after=a['density']*a['outer_volume']*w
        isotope_rows.append(dict(nuclide=za,mass_original_g=before,mass_homogeneous_g=after,relative_atom_inventory_difference=(after-before)/before))
    a['isotope_mass_audit']=isotope_rows

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workspace',type=Path,required=True);args=parser.parse_args()
    original=read_deck(args.workspace/'fns_simple/output/reference/FNS_slugs.inp')
    square=read_deck(args.workspace/'FNS_squgs.inp')
    a=audit(original,square); reduced=reduced_model(square)
    a['reduced_domain_cm']=box(reduced,999).tolist()
    a['root_partition_regions_checked']=reduced['partition_regions_checked']
    a['concrete_depth_cm']=float(np.diff(box(reduced,911)[1])[0])
    write_material_tables(original,square,a)
    (REPORT/'model_audit/inventory_audit.json').write_text(json.dumps(a,indent=2)+'\n')
    render_models(original,square,reduced);render_element(a)
    print(json.dumps({k:v for k,v in a.items() if k not in ['sources','per_surface']},indent=2))

if __name__=='__main__': main()
