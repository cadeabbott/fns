#!/usr/bin/env python3
"""Create the 18 PARTISN inputs. Only mesh subdivisions, groups and S_N change."""

import argparse
import math
from pathlib import Path
import re

STUDY_DIRECTORY = Path(__file__).resolve().parent
TEMPLATE_FILE = STUDY_DIRECTORY.parents[1] / 'templates/partisn/d2_reduced/input.inp'

# Study settings. All dimensions are in cm.
MESH_NAMES = ('coarse', 'medium', 'fine')
ENERGY_GROUPS = (30, 70, 250)
QUADRATURE_ORDERS = (8, 16)
MEDIUM_MAX_WIDTH = 5.08
FINE_MAX_WIDTH = 2.54
FUEL_WIDTH = 2.25101639065
CELL_LIMIT = 1000000


def find_array(lines, name):
    """Locate an explicit numeric array, such as xmesh or xints."""
    start = lines.index(name + '=') + 1
    end = start
    while end < len(lines):
        words = lines[end].split()
        if not words:
            break
        try:
            for word in words:
                float(word)
        except ValueError:
            break
        end += 1
    return start, end


def read_edges(template, axis):
    lines = template.splitlines()
    start, end = find_array(lines, axis + 'mesh')
    numbers = ' '.join(lines[start:end]).split()
    return [float(number) for number in numbers]


def mesh_subdivisions(edges, axis, mesh_name):
    """Refine within existing material boundaries; never move those boundaries."""
    counts = []
    for left, right in zip(edges, edges[1:]):
        width = right - left
        if width <= 0:
            raise ValueError('Mesh coordinates must increase.')

        # The small subtraction prevents roundoff from adding an extra cell.
        medium_count = max(1, math.ceil(width / MEDIUM_MAX_WIDTH - 1e-10))
        fine_per_medium = max(1, math.ceil(width / medium_count / FINE_MAX_WIDTH - 1e-10))
        fine_count = medium_count * fine_per_medium

        # Bisect full fuel-width intervals in x and y for the fine mesh.
        if axis in ('x', 'y') and abs(width - FUEL_WIDTH) < 1e-8:
            fine_count = medium_count * max(2, fine_per_medium)

        if mesh_name == 'coarse':
            counts.append(1)
        elif mesh_name == 'medium':
            counts.append(medium_count)
        else:
            counts.append(fine_count)
    return counts


def replace_integer(text, card, value):
    """Replace one scalar card, for example ngroup=30 or it=69."""
    pattern = r'\b' + card + r'=\d+'
    updated, replacements = re.subn(pattern, '{}={}'.format(card, value), text)
    if replacements != 1:
        raise ValueError('Expected exactly one {} card.'.format(card))
    return updated


def replace_subdivisions(text, axis, counts):
    lines = text.splitlines()
    start, end = find_array(lines, axis + 'ints')
    new_lines = []
    for index in range(0, len(counts), 4):
        numbers = [str(value) for value in counts[index:index + 4]]
        new_lines.append('    ' + ' '.join(numbers))
    lines[start:end] = new_lines
    return '\n'.join(lines) + '\n'


def generate_inputs(output_directory):
    template = TEMPLATE_FILE.read_text()
    prepared_inputs = []

    for level, mesh_name in enumerate(MESH_NAMES, start=1):
        lines = template.splitlines()
        lines[0] = '1     0     0'
        lines[1] = 'FNS revised loading - D2 candidate - mesh level {}'.format(level)
        mesh_input = '\n'.join(lines) + '\n'
        dimensions = []

        for axis, total_card in zip(('x', 'y', 'z'), ('it', 'jt', 'kt')):
            edges = read_edges(template, axis)
            counts = mesh_subdivisions(edges, axis, mesh_name)
            dimensions.append(sum(counts))
            mesh_input = replace_subdivisions(mesh_input, axis, counts)
            mesh_input = replace_integer(mesh_input, total_card, sum(counts))

        nx, ny, nz = dimensions
        cells = nx * ny * nz
        if cells >= CELL_LIMIT:
            raise ValueError('{} exceeds the cell limit.'.format(mesh_name))
        print('{}: {} x {} x {} = {:,} cells'.format(mesh_name, nx, ny, nz, cells))

        for groups in ENERGY_GROUPS:
            for order in QUADRATURE_ORDERS:
                case_name = '{}_g{:03d}_s{:02d}'.format(mesh_name, groups, order)
                case_input = replace_integer(mesh_input, 'ngroup', groups)
                case_input = replace_integer(case_input, 'isn', order)
                prepared_inputs.append((case_name, case_input))

    # Write inputs only after all mesh sizes have passed the cell-limit check.
    # Existing raw run directories are never changed.
    for case_name, case_input in prepared_inputs:
        case_directory = output_directory / 'cases' / case_name
        case_directory.mkdir(parents=True, exist_ok=True)
        input_file = case_directory / 'input.inp'
        input_file.write_text(case_input)
    print('Generated {} inputs.'.format(len(prepared_inputs)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=STUDY_DIRECTORY)
    arguments = parser.parse_args()
    generate_inputs(arguments.output)
