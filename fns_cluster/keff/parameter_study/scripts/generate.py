#!/usr/bin/env python3
"""Generate the complete mesh × group × quadrature study without running transport."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / 'keff/parameter_study'
sys.path.insert(0, str(ROOT / 'tools'))
import build_partisn_template as builder
from partisn_io import read_partisn, input_cards


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profiles(mesh, boxes, rules):
    coarse = [np.ones(len(e)-1, dtype=int) for e in mesh]
    medium = [np.maximum(1, np.ceil(np.diff(e)/rules['medium_max_width_cm'] - 1e-10)).astype(int) for e in mesh]
    fine = [c * np.maximum(1, np.ceil(np.diff(e)/c/rules['fine_max_width_cm'] - 1e-10)).astype(int) for e, c in zip(mesh, medium)]
    if rules['fine_split_full_fuel_transverse_intervals']:
        for axis in (0, 1):
            mask = np.isclose(np.diff(mesh[axis]), np.diff(boxes[11][axis])[0], rtol=0, atol=1e-8)
            fine[axis][mask] = medium[axis][mask] * np.maximum(2, fine[axis][mask] // medium[axis][mask])
    for a, b in ((coarse, medium), (medium, fine)):
        if any(np.any(y % x) for x, y in zip(a, b)):
            raise ValueError('Profiles must be nested.')
    return dict(coarse=coarse, medium=medium, fine=fine)


def generate(destination):
    plan = json.loads((STUDY / 'study_plan.json').read_text())
    config = json.loads((ROOT / 'templates/partisn/d2_reduced/config.json').read_text())
    boxes, materials, densities, loading = builder.read_mcnp(builder.MCNP_INPUT)
    mesh = builder.coarse_mesh(boxes)
    zones = builder.zone_map(mesh, boxes, loading)
    options = profiles(mesh, boxes, plan['mesh_rule'])
    builder.BLOCK_1_EXTRA = config['block_1_extra']
    builder.BLOCK_2_EXTRA = config['block_2_extra']
    builder.BLOCK_3 = config['block_3']
    builder.BLOCK_4_EXTRA = config['block_4_extra']
    builder.BLOCK_5 = config['block_5']
    builder.NUCLIDE_NAMES = config['nuclide_names']
    manifest = {'schema_version': 1, 'status': 'generated_not_run',
                'mcnp_sha256': digest(builder.MCNP_INPUT),
                'template_config_sha256': digest(ROOT / 'templates/partisn/d2_reduced/config.json'),
                'study_plan_sha256': digest(STUDY / 'study_plan.json'), 'cases': []}
    # Build all content in a temporary directory; detect conflicting existing files
    # before writing anything into the destination. Existing run directories survive.
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td)
        for level, name in enumerate(plan['mesh_profiles'], 1):
            counts = options[name]
            dims = [int(c.sum()) for c in counts]
            total = dims[0]*dims[1]*dims[2]
            if total >= plan['max_fine_cells_exclusive']:
                raise ValueError(f'{name}: {total} exceeds the cell limit')
            for groups in plan['energy_groups']:
                for sn in plan['quadrature_orders']:
                    case_id = f'{name}_g{groups:03d}_s{sn:02d}'
                    folder = stage / 'cases' / case_id
                    folder.mkdir(parents=True)
                    builder.NGROUP, builder.SN = groups, sn
                    builder.write_input(folder/'input.inp', mesh, counts, zones, materials, densities, level)
                    wm, wc, wz = read_partisn(folder/'input.inp')
                    assert all(np.array_equal(a,b) for a,b in zip(counts,wc))
                    assert all(np.allclose(a,b,rtol=0,atol=1e-11) for a,b in zip(mesh,wm))
                    assert np.array_equal(zones,wz)
                    cards = input_cards(folder/'input.inp')
                    assert not {'epsi','epso'} & cards.keys()
                    assert int(cards['ngroup']) == groups and int(cards['isn']) == sn
                    case = {'index':len(manifest['cases']), 'case_id':case_id, 'mesh':name,
                            'energy_groups':groups, 'quadrature_order':sn,
                            'fine_dimensions':dims, 'fine_cells':total,
                            'coarse_dimensions':[len(e)-1 for e in mesh],
                            'subdivisions':[c.tolist() for c in counts],
                            'input_sha256':digest(folder/'input.inp'),
                            'path':f'cases/{case_id}', 'status':'generated_not_run'}
                    (folder/'case.json').write_text(json.dumps(case,indent=2)+'\n')
                    manifest['cases'].append(case)
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        for src in files:
            dest = destination / src.relative_to(stage)
            if dest.exists() and dest.read_bytes() != src.read_bytes():
                raise FileExistsError(f'Conflicting generated file: {dest}. Use --output for a new study; do not overwrite run provenance.')
        for src in files:
            dest = destination / src.relative_to(stage)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                dest.write_bytes(src.read_bytes())
    print(f'Generated/verified {len(manifest["cases"])} cases in {destination}')
    for name, counts in options.items():
        dims=[int(c.sum()) for c in counts]
        print(f'{name}: {dims} = {dims[0]*dims[1]*dims[2]:,} cells')
    return manifest


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=STUDY)
    a=p.parse_args()
    generate(a.output.resolve())
