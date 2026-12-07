#!/usr/bin/env python3
"""Render material sections and actual fine/coarse grid lines from generated inputs."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

STUDY=Path(__file__).resolve().parents[1]
ROOT=STUDY.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from partisn_io import read_partisn
from reference_geometry import read_deck, classify, box

# Match paper/model_audit/prepare_geometry.py, in PARTISN zone order.
COLORS=['#B95B20','#83B9AD','#B6C3D0','#F0F5F8','#566475','#CBB898']
LEGEND_EDGE='#536070'
COARSE_LINE=dict(color='#253342',linewidth=.35,linestyle='-',alpha=.75)
FINE_LINE=dict(color='#536070',linewidth=.40,linestyle='--',alpha=.70)


def fine_line_style(detail=False):
    style=dict(FINE_LINE)
    if detail:
        style.update(linewidth=.50,alpha=.80)
    style['path_effects']=[
        pe.Stroke(linewidth=1.2 if detail else 1.0,foreground='white',
                  alpha=.65 if detail else .55),
        pe.Normal()]
    return style

LABELS=['Homogenized U-Al','Polyethylene','Aluminum','Air','Steel','Concrete']
CMAP=ListedColormap(COLORS)
NORM=BoundaryNorm(np.arange(.5,7),6)


def fine_edges(edges,counts):
    return np.concatenate([np.linspace(l,r,int(n)+1)[:-1] for l,r,n in zip(edges[:-1],edges[1:],counts)]+[edges[-1:]])


def section(mesh,counts,zones,view,deck):
    h,v,n,pos=view
    idx=np.searchsorted(mesh[n],pos,side='right')-1
    data=zones[idx,:,:] if n==2 else (zones[:,:,idx].T if n==0 else zones[:,idx,:])
    data=np.repeat(np.repeat(data,counts[v],axis=0),counts[h],axis=1)
    hf,vf=fine_edges(mesh[h],counts[h]),fine_edges(mesh[v],counts[v])
    hh,vv=np.meshgrid((hf[1:]+hf[:-1])/2,(vf[1:]+vf[:-1])/2)
    pts=[None]*3; pts[h]=hh; pts[v]=vv; pts[n]=np.full_like(hh,pos)
    expected=classify(deck,pts); expected[expected==7]=1
    assert np.array_equal(expected,data), 'Fine section differs from independent MCNP classifier'
    return hf,vf,data


def draw(ax,mesh,counts,zones,view,deck,limits=None):
    h,v,n,pos=view
    hf,vf,data=section(mesh,counts,zones,view,deck)
    ax.pcolormesh(hf,vf,data,cmap=CMAP,norm=NORM,shading='flat',rasterized=True)
    # Solid coarse planes; fine dashes have a translucent white halo for
    # contrast on steel as well as the light materials.
    fh=hf[~np.isclose(hf[:,None],mesh[h][None,:],rtol=0,atol=1e-9).any(axis=1)]
    fv=vf[~np.isclose(vf[:,None],mesh[v][None,:],rtol=0,atol=1e-9).any(axis=1)]
    ax.vlines(mesh[h],vf[0],vf[-1],**COARSE_LINE)
    ax.hlines(mesh[v],hf[0],hf[-1],**COARSE_LINE)
    fine_style=fine_line_style(detail=limits is not None)
    ax.vlines(fh,vf[0],vf[-1],**fine_style)
    ax.hlines(fv,hf[0],hf[-1],**fine_style)
    ax.set(xlim=(hf[0],hf[-1]),ylim=(vf[0],vf[-1]),aspect='equal',
           xlabel='xyz'[h]+' (cm)',ylabel='xyz'[v]+' (cm)')
    if limits: ax.set(xlim=limits[0],ylim=limits[1])
    ax.tick_params(labelsize=8)


def legend(fig):
    handles=[Patch(facecolor=c,edgecolor=LEGEND_EDGE,label=l) for c,l in zip(COLORS,LABELS)]
    handles += [Line2D([0],[0],**COARSE_LINE,label='Coarse planes'),Line2D([0],[0],**fine_line_style(),label='Added fine planes')]
    fig.legend(handles=handles,loc='lower center',ncol=4,frameon=False,fontsize=9,bbox_to_anchor=(.5,.015))


def cassette_views(deck):
    bounds=box(deck,72)
    views=[(0,1,2,float(box(deck,11)[2].mean())),
           (2,1,0,float(box(deck,11)[0].mean())),
           (0,2,1,float(box(deck,117)[1].mean()))]
    limits=[(tuple(bounds[h]),tuple(bounds[v])) for h,v,_,_ in views]
    return views,limits


def render(study,out):
    manifest=json.loads((study/'manifest.json').read_text())
    deck=read_deck(ROOT/'templates/mcnp/m2_reduced/input.inp')
    out.mkdir(parents=True,exist_ok=True)
    # Derive full lattice-element bounds from MCNP surface 72. Cropping at
    # z=22.86 cuts the rear vertical fuel; starting at zero hides the frame.
    # Central fuel cuts show the 4x4 front array and complete rear elements.
    views,zooms=cassette_views(deck)
    fig,axs=plt.subplots(3,3,figsize=(10.4,11.7))
    fig.subplots_adjust(left=.065,right=.985,bottom=.10,top=.95,hspace=.36,wspace=.30)
    rows=[]
    for col,name in enumerate(['coarse','medium','fine']):
        case=next(c for c in manifest['cases'] if c['mesh']==name)
        mesh,counts,zones=read_partisn(study/case['path']/'input.inp')
        dims=case['fine_dimensions']; count=case['fine_cells']
        title=f'{name.capitalize()} | {count:,} cells\n{dims[0]} × {dims[1]} × {dims[2]}'
        draw(axs[0,col],mesh,counts,zones,views[0],deck)
        axs[0,col].set_title(f'({chr(97+col)}) '+title,fontsize=10)
        draw(axs[1,col],mesh,counts,zones,views[0],deck,zooms[0])
        axs[1,col].set_title(f'({chr(100+col)}) Cassette front\nz = {views[0][3]:.2f} cm',fontsize=10)
        draw(axs[2,col],mesh,counts,zones,views[1],deck,zooms[1])
        axs[2,col].set_title(f'({chr(103+col)}) Cassette side\nx = {views[1][3]:.3f} cm',fontsize=10)
        detail,dax=plt.subplots(2,3,figsize=(10.4,7.4))
        detail.subplots_adjust(left=.065,right=.985,bottom=.13,top=.84,hspace=.32,wspace=.30)
        for j,view in enumerate(views):
            for row,limits in enumerate([None,zooms[j]]):
                draw(dax[row,j],mesh,counts,zones,view,deck,limits)
                dax[row,j].set_title(f'({chr(97+row*3+j)}) {"xyz"[view[0]]}–{"xyz"[view[1]]}: {"xyz"[view[2]]} = {view[3]:.2f} cm'+('\nComplete cassette' if row else ''),fontsize=10)
        detail.suptitle('Reduced FNS — '+title,fontsize=11)
        legend(detail)
        for ext in ('png','pdf'): detail.savefig(out/f'mesh_{name}.{ext}',dpi=600)
        plt.close(detail)
        rows.append({'mesh':name,'dimensions':dims,'cells':count,'input':case['path']+'/input.inp',
                     'max_cell_width_cm':[float(np.max(np.diff(e)/c)) for e,c in zip(mesh,counts)]})
    legend(fig)
    for ext in ('png','pdf'): fig.savefig(out/f'mesh_comparison.{ext}',dpi=600)
    plt.close(fig)
    (out/'mesh_summary.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('Rendered three profiles and comparison:',out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=STUDY)
    p.add_argument('--output',type=Path,default=STUDY/'mesh_previews')
    a=p.parse_args(); render(a.study,a.output)
