"""Build an M2-matched PARTISN candidate, including the concrete pedestal.
Requires numpy. Reads config.json and public MCNP template; runs no solver.
This model-specific converter is not a general MCNP parser.
"""
from pathlib import Path
import math
import re
import hashlib
from itertools import product
import numpy as np

# ---------------------------------------------------------------------------
# 1. SETTINGS -- private library/solver additions go here.
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
MCNP_INPUT = ROOT / "templates/mcnp/m2_reduced/input.inp"
ONE_CELL_PER_COARSE = True
BASE_CELL_WIDTH_CM = 1.0
SN = 8
NGROUP = 30
BLOCK_1_EXTRA = ""
BLOCK_2_EXTRA = ""
BLOCK_3 = ""
BLOCK_4_EXTRA = ""
BLOCK_5 = ""
NUCLIDE_NAMES = {}

FUEL_SURFACES = list(range(11, 20)) + list(range(110, 133)) + list(range(31, 35))
LOCAL_SURFACES = FUEL_SURFACES + [21, 41, 51, 61, 71, 72]
ROOT_SURFACES = [81, 910, 911, 913, 914, 915, 916, 917, 918, 999]
MATERIAL_NAMES = ["fuel", "poly", "alum", "air", "steel", "concrete"]


# ---------------------------------------------------------------------------
# 2. READ MCNP RPP BOXES, MATERIALS, DENSITIES, AND LOADING.
# ---------------------------------------------------------------------------
def read_mcnp(path):
    cards = []
    for line in path.read_text().splitlines()[1:]:
        if not line.strip() or re.match(r"^\s*[cC](\s|$)", line):
            continue
        line = line.split("$")[0].rstrip()
        if not line.strip():
            continue
        if line[:5].isspace():
            cards[-1] += " " + line.strip()
        else:
            cards.append(line)
    boxes, materials, densities = {}, {}, {}
    for card in cards:
        fields = card.split()
        if len(fields) > 1 and fields[1].lower() == "rpp":
            boxes[int(fields[0])] = np.array(fields[2:], float).reshape(3, 2)
        elif re.fullmatch(r"m10[0-5]", fields[0], re.I):
            mat = int(fields[0][1:])
            pairs = []
            for zaid, fraction in zip(fields[1::2], fields[2::2]):
                pairs.append((str(int(zaid.split(".")[0])), float(fraction)))
            # The source uses weight fractions except monoisotopic aluminum.
            if len(pairs) > 1 and any(w >= 0 for _, w in pairs):
                raise ValueError("Expected MCNP negative weight fractions.")
            total = sum(abs(w) for _, w in pairs)
            materials[mat] = [(zaid, abs(w)/total) for zaid, w in pairs]
        elif len(fields) > 3 and fields[0].isdigit() and fields[1] in ["100", "101", "102", "103", "104", "105"]:
            mat, density = int(fields[1]), float(fields[2])
            if density >= 0:
                raise ValueError("Expected negative MCNP mass densities.")
            if mat in densities:
                assert densities[mat] == -density
            densities[mat] = -density
    text = "\n".join(cards)
    fill = re.search(r"fill\s*=\s*0:4\s+0:4\s+0:2(.*?)imp:n", text, re.S)
    loading = np.array(fill[1].split(), int).reshape(3, 5, 5)
    assert set(loading.ravel()) <= {2, 3, 4, 5}
    # Guard against accidentally using the old room/floor input.
    assert re.search(r"^999\s+0\s+999\s+imp:n=0", text, re.M)
    assert not re.search(r"^(403|998)\s", text, re.M)
    assert re.search(r"^402\s+105\s", text, re.M)
    assert np.isclose(np.diff(boxes[911][1])[0], 30.48)
    assert np.allclose(boxes[911][[0, 2]], boxes[918][[0, 2]])
    assert boxes[911][1, 1] == boxes[910][1, 0]
    assert np.allclose(boxes[910][[0, 2]], boxes[918][[0, 2]])
    assert np.allclose(boxes[999][:, 0], [boxes[918][0, 0], boxes[911][1, 0], boxes[918][2, 0]])
    assert np.allclose(boxes[999][:, 1], boxes[918][:, 1])
    assert boxes[910][1, 1] == boxes[918][1, 0]
    return boxes, materials, densities, loading


# ---------------------------------------------------------------------------
# 3. COARSE MESH: put every material face on a mesh plane.
# ---------------------------------------------------------------------------
def coarse_mesh(boxes):
    mesh = []
    for axis, number_of_blocks in enumerate([5, 5, 3]):
        pitch = boxes[72][axis, 1] - boxes[72][axis, 0]
        edges = []
        for block in range(number_of_blocks):
            for surface in LOCAL_SURFACES:
                edges.extend(boxes[surface][axis] + block*pitch)
        for surface in ROOT_SURFACES:
            edges.extend(boxes[surface][axis])
        edges = np.unique(np.round(edges, 12))
        lo, hi = boxes[999][axis]
        mesh.append(edges[(edges >= lo) & (edges <= hi)])
    return mesh


def mesh_counts(mesh, level):
    if ONE_CELL_PER_COARSE:
        return [[1] * (len(edges)-1) for edges in mesh]
    # Count separately for each interval. Long steel intervals get more cells;
    # thin aluminum intervals keep at least one. No common factor is needed.
    counts = []
    for edges in mesh:
        axis_counts = []
        for left, right in zip(edges[:-1], edges[1:]):
            base = max(1, math.floor((right-left)/BASE_CELL_WIDTH_CM + 0.5))
            axis_counts.append(base * 2**(level-1))
        counts.append(axis_counts)
    return counts


# ---------------------------------------------------------------------------
# 4. MATERIAL MAP: apply the original cells and universe loading.
# ---------------------------------------------------------------------------
def inside(points, box):
    mask = np.ones(points[0].shape, dtype=bool)
    for coordinate, limits in zip(points, box):
        mask &= (coordinate >= limits[0]) & (coordinate < limits[1])
    return mask


def material_at(points, boxes, loading):
    hit = {surface: inside(points, boxes[surface]) for surface in ROOT_SURFACES}
    masks = [hit[911], hit[910], hit[81], hit[913] & ~hit[81],
             hit[916], hit[917], hit[914] & ~hit[916], hit[915] & ~hit[917],
             hit[918] & ~hit[913] & ~hit[914] & ~hit[915]]
    assert np.all(np.sum(masks, axis=0) == hit[999].astype(int)), "Root-cell gap/overlap"
    result = np.zeros(points[0].shape, dtype=np.uint8)
    for mask, mat in zip(masks, [6, 5, 4, 4, 4, 4, 3, 3, 5]):
        result[mask] = mat
    # Translate each array point into its local cassette coordinates.
    array = hit[81]
    pitch = np.diff(boxes[72], axis=1).ravel()
    indices = []
    local = []
    for axis, coordinate in enumerate(points):
        index = np.floor((coordinate[array]-boxes[72][axis, 0])/pitch[axis]).astype(int)
        indices.append(index)
        local.append(coordinate[array]-index*pitch[axis])
    universe = loading[indices[2], indices[1], indices[0]]
    mat = np.full(local[0].shape, 3, dtype=np.uint8)  # Aluminum frame/cassette.
    mat[inside(local, boxes[61])] = 4
    poly = inside(local, boxes[21]) | inside(local, boxes[41])
    mat[poly] = np.where(universe[poly] == 5, 4, 2)
    for surface in FUEL_SURFACES:
        present = (universe == 2) | ((universe == 3) & (surface not in range(31, 35)))
        mat[inside(local, boxes[surface]) & present] = 1
    # Universe 5's nominal foil also uses air: its RCC boundary changes no material.
    result[array] = mat
    return result


def zone_map(mesh, boxes, loading, fraction=0.5):
    coordinates = [edges[:-1] + fraction*np.diff(edges) for edges in mesh]
    z, y, x = np.meshgrid(coordinates[2], coordinates[1], coordinates[0], indexing="ij")
    return material_at((x, y, z), boxes, loading)  # Stored as [k, j, i].


# ---------------------------------------------------------------------------
# 5. WRITE FIVE PARTISN BLOCKS. No blank lines between blocks.
# ---------------------------------------------------------------------------
def write_text(file, text):
    for line in text.strip().splitlines():
        if line.strip():
            file.write(line.rstrip() + "\n")


def write_array(file, name, values):
    file.write(name + "=\n")
    for start in range(0, len(values), 4):
        file.write("    " + " ".join(f"{v:.15g}" for v in values[start:start+4]) + "\n")


def write_input(path, mesh, counts, zones, materials, densities, level):
    im, jm, km = [len(edges)-1 for edges in mesh]
    it, jt, kt = [sum(axis) for axis in counts]
    with path.open("w") as f:
        f.write(f"1 0 0\nFNS M2 pedestal - D2 candidate - mesh level {level}\n")
        f.write("/ BLOCK 1\nigeom=x-y-z mt=6 nzone=6 niso=0\n")
        f.write(f"im={im} it={it} jm={jm} jt={jt} km={km} kt={kt}\n")
        f.write(f"isn={SN} ngroup={NGROUP}\n")
        write_text(f, BLOCK_1_EXTRA)
        f.write("T\n/ BLOCK 2: original MCNP coordinates, cm\n")
        for axis, edges, subdivisions in zip("xyz", mesh, counts):
            write_array(f, axis+"mesh", edges)
            write_array(f, axis+"ints", subdivisions)
        f.write("/ Each row advances x; rows advance y, then z.\nzones=\n")
        for layer in zones:
            for row in layer:
                # Wrap long rows; semicolon only at the end of each x row.
                for start in range(0, len(row), 24):
                    end = ";" if start+24 >= len(row) else ""
                    f.write("    " + " ".join(str(v) for v in row[start:start+24]) + end + "\n")
        write_text(f, BLOCK_2_EXTRA)
        f.write("T\n/ BLOCK 3: confirm installed data and isotope names\n")
        write_text(f, BLOCK_3)
        f.write("T\n/ BLOCK 4: normalized MCNP weight fractions; densities in g/cm3\n")
        f.write("matspec=wtfrac\nmatls=\n")
        for number, name in enumerate(MATERIAL_NAMES, 100):
            entries = materials[number]
            for i, (isotope, weight) in enumerate(entries):
                prefix = name if i == 0 else " "*len(name)
                last = i == len(entries)-1
                end = ";" if last and number != 105 else ""
                zaid = NUCLIDE_NAMES.get(isotope, isotope)
                f.write(f'    {prefix} "{zaid}" {weight:.16g}{end}\n')
        f.write("assign=\n")
        for zone, name in enumerate(MATERIAL_NAMES, 1):
            end = ";" if zone < 6 else ""
            f.write(f"    zone{zone} {name} {densities[99+zone]:.16g}{end}\n")
        write_text(f, BLOCK_4_EXTRA)
        f.write("T\n/ BLOCK 5: vacuum at the simplified box boundary\n")
        write_text(f, BLOCK_5)
        f.write("T\n")


# ---------------------------------------------------------------------------
# 6. GENERATE AND CHECK. Rendering reads the WRITTEN PARTISN input again.
# ---------------------------------------------------------------------------
def main():
    import argparse
    import json
    from partisn_io import read_partisn
    global ONE_CELL_PER_COARSE, BASE_CELL_WIDTH_CM, SN, NGROUP
    global BLOCK_1_EXTRA, BLOCK_2_EXTRA, BLOCK_3, BLOCK_4_EXTRA, BLOCK_5, NUCLIDE_NAMES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT/"templates/partisn/d2_reduced/config.json")
    parser.add_argument("--output", type=Path, default=ROOT/"templates/partisn/d2_reduced/input.inp")
    parser.add_argument("--force", action="store_true", help="Replace the specified input only; never use on a completed run")
    args = parser.parse_args()
    if args.output.exists() and not args.force:
        parser.error("Output exists; choose a new --output or explicitly use --force")
    c = json.loads(args.config.read_text())
    ONE_CELL_PER_COARSE = c["mesh"]["one_fine_cell_per_coarse_interval"]
    BASE_CELL_WIDTH_CM = c["mesh"]["target_fine_width_cm"]
    level = c["mesh"]["refinement_level"]
    SN, NGROUP = c["quadrature_order"], c["energy_groups"]
    assert SN > 0 and NGROUP > 0 and level >= 1 and BASE_CELL_WIDTH_CM > 0
    BLOCK_1_EXTRA = c["block_1_extra"]
    BLOCK_2_EXTRA = c["block_2_extra"]
    BLOCK_3 = c["block_3"]
    BLOCK_4_EXTRA = c["block_4_extra"]
    BLOCK_5 = c["block_5"]
    NUCLIDE_NAMES = c["nuclide_names"]
    boxes, materials, densities, loading = read_mcnp(MCNP_INPUT)
    mesh = coarse_mesh(boxes)
    zones = zone_map(mesh, boxes, loading)
    for fractions in product([0.01, 0.99], repeat=3):
        coords = [e[:-1]+f*np.diff(e) for e,f in zip(mesh, fractions)]
        z,y,x = np.meshgrid(coords[2],coords[1],coords[0],indexing="ij")
        assert np.array_equal(material_at((x,y,z),boxes,loading),zones)
    assert set(np.unique(zones)) == {1,2,3,4,5,6}
    counts = mesh_counts(mesh,level)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    write_input(args.output,mesh,counts,zones,materials,densities,level)
    wm,wc,wz = read_partisn(args.output)
    assert all(np.allclose(a,b,rtol=0,atol=1e-11) for a,b in zip(mesh,wm))
    assert all(np.array_equal(a,b) for a,b in zip(counts,wc))
    assert np.array_equal(zones,wz)
    print("Written:", args.output)
    print("Fine dimensions:", [sum(x) for x in counts])
    print("Geometry/material template only; bind and verify local libraries and code options before transport.")

if __name__ == "__main__":
    main()
