#!/usr/bin/env python3
"""Collect M0/M1/M2 final keff, one-sigma uncertainty, and MCNP computer time."""

import argparse
import csv
import math
from pathlib import Path
import re

DIRECTORY = Path(__file__).resolve().parent
MODELS = ('M0', 'M1', 'M2')
NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?'
KEFF = re.compile(
    r'the final estimated combined collision/absorption/track-length\s+'
    r'keff\s*=\s*(' + NUMBER + r')\s+with an?\s+'
    r'estimated standard deviation of\s+(' + NUMBER + r')', re.I)
COMPUTER_TIME = re.compile(
    r'^\s*computer time\s*=\s*(' + NUMBER + r')\s+(minutes?|seconds?)\b',
    re.I | re.M)
COMPLETED_CYCLES = re.compile(r'run terminated when\s+(\d+)\s+kcode cycles were done', re.I)


def number(text):
    return float(text.lower().replace('d', 'e'))


def check_for_failure(text):
    """Reject geometry failures even if the executable returned exit code zero."""
    for line in text.lower().splitlines():
        if any(word in line for word in ('bad trouble', 'fatal error',
                                         'mpi_abort', 'segmentation fault',
                                         'geometry error', 'particles got lost')):
            raise ValueError('MCNP reported a failure')
        if 'lost particle' in line or 'particles lost' in line:
            # Some output versions print a zero count even on successful runs.
            zero_count = re.search(r'\b0\s+(?:lost particles?|particles lost)\b', line)
            zero_total = re.search(r'\blost particles?\s*=\s*0\b', line)
            if not (zero_count or zero_total):
                raise ValueError('MCNP reported lost particles; inspect outp')


def read_result(run_directory):
    exit_file = run_directory / 'exit_code.txt'
    if not exit_file.exists():
        raise ValueError('not finished, or no exit status was recorded')
    if int(exit_file.read_text().strip()) != 0:
        raise ValueError('solver exited with a nonzero status')

    output = (run_directory / 'outp').read_text(errors='replace')
    check_for_failure(output)
    for name in ('stdout.txt', 'stderr.txt'):
        path = run_directory / name
        if path.exists():
            check_for_failure(path.read_text(errors='replace'))

    # Check against the input actually run, not an input updated by git pull.
    input_text = (run_directory / 'input.inp').read_text()
    kcode = re.search(r'^\s*kcode\s+\S+\s+\S+\s+\S+\s+(\d+)\b', input_text, re.I | re.M)
    cycles = COMPLETED_CYCLES.findall(output)
    if not kcode or not cycles or int(cycles[-1]) != int(kcode.group(1)):
        raise ValueError('requested KCODE cycle count was not completed')

    estimates = KEFF.findall(output)
    if not estimates:
        raise ValueError('final combined keff and standard deviation were not found')
    keff, deviation = [number(value) for value in estimates[-1]]
    if not math.isfinite(keff) or keff <= 0 or not math.isfinite(deviation) or deviation < 0:
        raise ValueError('invalid keff or standard deviation')

    # MCNP computer time is reported in minutes; store seconds in the CSV.
    # This is NOT automatically equivalent to PARTISN solver iteration time.
    runtime = None
    timings = COMPUTER_TIME.findall(output)
    if timings:
        value, unit = timings[-1]
        runtime = number(value) * (60 if unit.lower().startswith('minute') else 1)
        if not math.isfinite(runtime) or runtime < 0:
            runtime = None
    return keff, deviation, runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', default='run_001', help='run label used with sbatch')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.attempt):
        parser.error('--attempt must contain only letters, digits, underscores or hyphens')

    rows = []
    for model in MODELS:
        row = [model, '', '', '']
        try:
            model_directory = DIRECTORY / model
            run_directory = model_directory / 'raw' / args.attempt
            if (model_directory / 'input.inp').read_bytes() != (run_directory / 'input.inp').read_bytes():
                raise ValueError('input has changed since this run')
            keff, deviation, runtime = read_result(run_directory)
            row = [model, keff, deviation, '' if runtime is None else runtime]
            if runtime is None:
                print('{}: no recognized MCNP computer time; runtime left blank'.format(model))
        except (OSError, ValueError) as error:
            print('{}: {}; row left blank'.format(model, error))
        rows.append(row)

    result_directory = DIRECTORY / 'results' / args.attempt
    result_directory.mkdir(parents=True, exist_ok=True)
    csv_path = result_directory / 'summary.csv'
    with csv_path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['case', 'keff', 'standard_deviation', 'runtime_seconds'])
        writer.writerows(rows)
    print('Saved {}'.format(csv_path))


if __name__ == '__main__':
    main()
