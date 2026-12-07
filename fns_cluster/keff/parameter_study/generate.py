#!/usr/bin/env python3
"""Generate all 18 k-effective inputs from the prepared PARTISN template (Python 3.6+)."""
import argparse
import math
from pathlib import Path
import re

STUDY = Path(__file__).resolve().parent
TEMPLATE = STUDY.parents[1] / 'templates/partisn/d2_reduced/input.inp'
GROUPS = (30, 70, 250)
ORDERS = (8, 16)
# The template already contains the geometry, materials, library and solver cards.
MEDIUM_MAX_WIDTH = 5.08  # cm
FINE_MAX_WIDTH = 2.54    # cm
FUEL_WIDTH = 2.25101639065  # cm; transverse width of a homogenized element


def array_pattern(name):
    return r'(?m)^' + name + r'=\n(?:[ \t]+[-+0-9.eE ]+\n)+'


def replace_card(text, name, value):
    text, n = re.subn(r'\b' + name + r'=\S+', name + '=' + str(value), text)
    if n != 1:
        raise ValueError('Expected one ' + name + ' card')
    return text


def make_inputs(template):
    widths = []
    for axis in 'xyz':
        match = re.search(array_pattern(axis + 'mesh'), template)
        if not match:
            raise ValueError('Expected explicit ' + axis + 'mesh array')
        edges = [float(v) for v in match.group().split('=', 1)[1].split()]
        width = [b-a for a, b in zip(edges, edges[1:])]
        if not width or min(width) <= 0:
            raise ValueError('Mesh edges must increase')
        widths.append(width)
    generated = []
    for level, mesh in enumerate(('coarse', 'medium', 'fine'), 1):
        counts = []
        for axis, width in enumerate(widths):
            medium = [max(1, math.ceil(w/MEDIUM_MAX_WIDTH-1e-10)) for w in width]
            fine = [m*max(1, math.ceil(w/m/FINE_MAX_WIDTH-1e-10)) for w, m in zip(width, medium)]
            for i, w in enumerate(width):
                if axis < 2 and abs(w-FUEL_WIDTH) < 1e-8:
                    fine[i] = medium[i]*max(2, fine[i]//medium[i])
            counts.append([1]*len(width) if mesh == 'coarse' else medium if mesh == 'medium' else fine)
        dims = [sum(c) for c in counts]
        cells = dims[0]*dims[1]*dims[2]
        if cells >= 1000000:
            raise ValueError('Mesh exceeds the one-million-cell limit')
        text = template.replace(template.splitlines()[0], '1     0     0', 1)
        text = re.sub(r'mesh level \d+', 'mesh level ' + str(level), text, count=1)
        for axis, card, count, dim in zip('xyz', ('it','jt','kt'), counts, dims):
            text = replace_card(text, card, dim)
            array = axis + 'ints=\n' + ''.join('    ' + ' '.join(str(v) for v in count[i:i+4]) + '\n' for i in range(0, len(count), 4))
            text, n = re.subn(array_pattern(axis+'ints'), lambda m: array, text)
            if n != 1:
                raise ValueError('Expected one ' + axis + 'ints array')
        for groups in GROUPS:
            for sn in ORDERS:
                name = '{}_g{:03d}_s{:02d}'.format(mesh, groups, sn)
                content = replace_card(replace_card(text, 'ngroup', groups), 'isn', sn)
                generated.append((name, content))
        print('{}: {} x {} x {} = {:,} cells'.format(mesh, *dims, cells))
    return generated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=STUDY, help='Study directory; inputs go under cases/')
    args = parser.parse_args()
    generated = make_inputs(TEMPLATE.read_text())
    for name, content in generated:
        folder = args.output / 'cases' / name
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'input.inp'
        if not path.exists() or path.read_text() != content:
            temporary = folder / 'input.inp.tmp'
            temporary.write_text(content)
            temporary.replace(path)
    print('Wrote/verified {} inputs. Existing raw runs are untouched.'.format(len(generated)))


if __name__ == '__main__':
    main()
