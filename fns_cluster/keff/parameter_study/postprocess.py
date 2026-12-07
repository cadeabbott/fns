#!/usr/bin/env python3
"""Save case, k-effective and PARTISN runtime to one CSV, plus two simple plots."""

import argparse
import csv
import json
import math
from pathlib import Path

STUDY_DIRECTORY = Path(__file__).resolve().parent
MESH_NAMES = ('coarse', 'medium', 'fine')
ENERGY_GROUPS = (30, 70, 250)
QUADRATURE_ORDERS = (8, 16)

# Use the same group colors and quadrature styles as the previous study plots.
GROUP_COLORS = {30: '#2378A0', 70: '#B76824', 250: '#6B4DA0'}
QUADRATURE_STYLES = {8: 'o-', 16: 's--'}
OUTPUT_FILES = ('stdout.txt', 'stderr.txt', 'outp', 'output', '*.out', '*.log', '*.lst')
FAILURE_MESSAGES = ('not converged', 'failed to converge', 'fatal error',
                    'fatal input error', 'segmentation fault', 'mpi_abort',
                    'out of memory', 'oom-kill', 'time limit')


def check_run_finished(run_directory):
    """An exit code checks job completion, not numerical convergence."""
    exit_file = run_directory / 'exit_code.txt'
    old_metadata = run_directory / 'run.json'

    if exit_file.exists():
        exit_code = int(exit_file.read_text())
    elif old_metadata.exists():
        # Compatibility with jobs submitted before the repository cleanup.
        metadata = json.loads(old_metadata.read_text())
        exit_code = metadata.get('returncode')
        if metadata.get('status') == 'running':
            exit_code = None
    else:
        exit_code = None

    if exit_code is None:
        raise ValueError('not finished, or no exit status was recorded')
    if exit_code != 0:
        raise ValueError('solver exited with code {}'.format(exit_code))


def read_result(run_directory):
    """Read only the final integral-k-eff and solver iteration timing lines."""
    check_run_finished(run_directory)
    keff_values = set()
    runtime_values = set()
    output_paths = set()
    for pattern in OUTPUT_FILES:
        output_paths.update(run_directory.glob(pattern))

    for path in sorted(output_paths):
        if not path.is_file():
            continue
        with path.open(errors='replace') as stream:
            for line in stream:
                # Normalize whitespace so multiple spaces do not affect matching.
                text = ' '.join(line.lower().split())
                if any(message in text for message in FAILURE_MESSAGES):
                    raise ValueError('failure message in {}'.format(path.name))

                # Example: summary integral-k-eff = 0.950000
                words = text.replace('=', ' ').replace(':', ' ').split()
                if words[:2] == ['summary', 'integral-k-eff'] and len(words) >= 3:
                    keff_values.add(float(words[2].replace('d', 'e')))

                # Example: PARTISN solver iteration time = 99.093 seconds
                if text.startswith('partisn solver iteration time') and '=' in text:
                    value_and_unit = text.split('=', 1)[1].split()
                    if len(value_and_unit) == 2 and value_and_unit[1] == 'seconds':
                        runtime_values.add(float(value_and_unit[0]))

    # Repeated identical lines are fine. Different values need manual review.
    if len(keff_values) != 1:
        raise ValueError('missing or conflicting integral-k-eff values')
    keff = keff_values.pop()
    if not math.isfinite(keff) or keff <= 0:
        raise ValueError('invalid k-effective')

    runtime = None
    if len(runtime_values) == 1:
        runtime = runtime_values.pop()
        if not math.isfinite(runtime) or runtime < 0:
            runtime = None
    return keff, runtime


def collect_results(study_directory, run_label):
    rows = []
    for mesh in MESH_NAMES:
        for groups in ENERGY_GROUPS:
            for order in QUADRATURE_ORDERS:
                case_name = '{}_g{:03d}_s{:02d}'.format(mesh, groups, order)
                case_directory = study_directory / 'cases' / case_name
                run_directory = case_directory / 'raw' / run_label
                row = {'case': case_name, 'keff': None, 'runtime_seconds': None}

                try:
                    # Do not silently associate old output with a changed input.
                    current_input = case_directory / 'input.inp'
                    run_input = run_directory / 'input.inp'
                    if current_input.read_bytes() != run_input.read_bytes():
                        raise ValueError('input has changed since this run')
                    row['keff'], row['runtime_seconds'] = read_result(run_directory)
                    if row['runtime_seconds'] is None:
                        print('{}: missing or conflicting solver runtime'.format(case_name))
                except (OSError, ValueError) as error:
                    print('{}: {}'.format(case_name, error))
                rows.append(row)
    return rows


def save_csv(rows, output_file):
    with output_file.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['case', 'keff', 'runtime_seconds'])
        for row in rows:
            keff = '' if row['keff'] is None else '{:.9f}'.format(row['keff'])
            runtime = '' if row['runtime_seconds'] is None else '{:.3f}'.format(row['runtime_seconds'])
            writer.writerow([row['case'], keff, runtime])


def make_plots(rows, output_directory):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    # Keep figure formatting together so it is easy to inspect and adjust.
    plt.rcParams.update({'font.size': 10, 'axes.labelsize': 11, 'legend.fontsize': 9})
    results = {row['case']: row for row in rows}
    plot_labels = {'keff': 'Effective multiplication factor',
                   'runtime_seconds': 'PARTISN solver iteration time (s)'}

    for quantity, label in plot_labels.items():
        figure, axes = plt.subplots(figsize=(6.5, 4.5))
        for groups in ENERGY_GROUPS:
            for order in QUADRATURE_ORDERS:
                values = []
                for mesh in MESH_NAMES:
                    case_name = '{}_g{:03d}_s{:02d}'.format(mesh, groups, order)
                    value = results[case_name][quantity]
                    # NaNs leave gaps rather than connecting across missing cases.
                    values.append(float('nan') if value is None else value)
                axes.plot(range(3), values, QUADRATURE_STYLES[order],
                          color=GROUP_COLORS[groups], linewidth=1.2, markersize=5,
                          label='{} groups, S{}'.format(groups, order))

        axes.set_xticks(range(3))
        axes.set_xticklabels(['Coarse', 'Medium', 'Fine'])
        axes.set_xlabel('Spatial mesh')
        axes.set_ylabel(label)
        axes.grid(alpha=0.2)
        axes.legend(frameon=True, edgecolor='#566475', ncol=2)
        figure.tight_layout()
        for extension in ('png', 'pdf'):
            figure.savefig(str(output_directory / (quantity + '.' + extension)), dpi=300)
        plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', default='run_001', help='Run directory label')
    parser.add_argument('--study', type=Path, default=STUDY_DIRECTORY)
    parser.add_argument('--no-plots', action='store_true', help='Write the CSV only')
    arguments = parser.parse_args()

    output_directory = arguments.study / 'results' / arguments.attempt
    output_directory.mkdir(parents=True, exist_ok=True)
    rows = collect_results(arguments.study, arguments.attempt)
    save_csv(rows, output_directory / 'summary.csv')
    if not arguments.no_plots:
        make_plots(rows, output_directory)
    print('Saved results to {}'.format(output_directory))
    print('Review final solver convergence before using the parsed values.')


if __name__ == '__main__':
    main()
