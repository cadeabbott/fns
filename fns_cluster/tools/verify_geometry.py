"""Validate the packaged D2 geometry against M2; no solver or library is used."""
from pathlib import Path
from itertools import product
import json, shlex
import numpy as np
from partisn_io import read_partisn, input_cards
from reference_geometry import read_deck, classify, box, weights, FUEL

ROOT=Path(__file__).resolve().parents[1]

def main():
    mcnp=ROOT/'templates/mcnp/m2_reduced/input.inp'
    partisn=ROOT/'templates/partisn/d2_reduced/input.inp'
    d=read_deck(mcnp)
    mesh,counts,zones=read_partisn(partisn)
    assert 402 in d['cells'] and 403 not in d['cells'] and 998 not in d['cells']
    assert np.allclose([[e[0],e[-1]] for e in mesh],box(d,999),rtol=0,atol=1e-11)
    assert np.isclose(np.diff(box(d,911)[1])[0],30.48)
    checks=0
    for fractions in [(0.5,0.5,0.5),*product([0.01,0.99],repeat=3)]:
        coords=[e[:-1]+f*np.diff(e) for e,f in zip(mesh,fractions)]
        z,y,x=np.meshgrid(coords[2],coords[1],coords[0],indexing='ij')
        expected=classify(d,(x,y,z))
        expected[expected==7]=1 # Reference plot's U-Al color -> transport zone 1.
        assert np.array_equal(expected,zones), 'Written PARTISN material mapping differs from M2'
        checks+=zones.size
    widths=[np.diff(e) for e in mesh]
    volumes=widths[2][:,None,None]*widths[1][None,:,None]*widths[0][None,None,:]
    assert np.isclose(volumes.sum(),np.prod(np.diff(box(d,999),axis=1)))
    fuel_volume=sum(np.prod(np.diff(box(d,s),axis=1)) for u in d['loading'].ravel() for s in FUEL if u==2 or (u==3 and s not in range(31,35)))
    assert np.isclose(volumes[zones==1].sum(),fuel_volume,rtol=1e-11)
    assert np.isclose(volumes[zones==6].sum(),np.prod(np.diff(box(d,911),axis=1)),rtol=1e-11)
    cards=input_cards(partisn)
    config=json.loads((ROOT/'templates/partisn/d2_reduced/config.json').read_text())
    aliases={name:int(zaid) for zaid,name in config['nuclide_names'].items()}
    data=[]
    for zone,(material,assignment) in enumerate(zip(cards['matls'].split(';'),cards['assign'].split(';')),1):
        fields=shlex.split(material)
        written={int(aliases.get(n,n)):float(w) for n,w in zip(fields[1::2],fields[2::2])}
        expected=weights(d,99+zone)
        assert written.keys()==expected.keys()
        assert all(np.isclose(written[n],w,rtol=1e-13,atol=0) for n,w in expected.items())
        density=float(assignment.split()[2])
        densities={-float(c.split()[2]) for c in d['cells'].values() if int(c.split()[1])==99+zone}
        assert densities=={density}
        volume=float(volumes[zones==zone].sum())
        data.append({'zone':zone,'material':fields[0],'volume_cm3':volume,'density_g_cm3':density,'mass_g':volume*density})
    probes=[((43,-25,33.02),6),((43,-50,33.02),0)]
    for coords,expected in probes:
        assert classify(d,tuple(np.array([v]) for v in coords))[0]==expected
    report={'status':'geometry_and_material_checks_passed','transport_run':False,
            'local_library_binding_required':True,'source':'templates/mcnp/m2_reduced/input.inp',
            'target':'templates/partisn/d2_reduced/input.inp','boundary_cm':box(d,999).tolist(),
            'coarse_intervals':[len(e)-1 for e in mesh],'fine_intervals':[int(sum(c)) for c in counts],
            'coarse_cells':int(zones.size),'point_classifications_checked':int(checks),
            'concrete_pedestal_cm':30.48,'fuel_element_count':2360,'materials':data}
    (ROOT/'provenance/d2_geometry_check.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
