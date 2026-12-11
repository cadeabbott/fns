#!/usr/bin/env python3
"""Inspect actual MCNP HDF5 PTRAC content without assuming MT=101 or 103.

Example (run from the directory containing these files):
  python inspect_ptrac.py probe_ptrac.h5 --input pu_he3_probe.inp \
      --mcnp-output probe.out --report ptrac_report.txt

Read-only, chunked HDF5 inspection. No MCNPTools dependency. Reports
datasets, field types/enums, code counts, detector records, and example
histories in RecordLog order. It does NOT turn records into detections.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

try:
    import h5py
    import numpy as np
except ImportError:
    raise SystemExit("Install dependencies: python -m pip install h5py numpy")


CODE_FIELDS = ("cell_id", "particle_type", "zaid", "reaction_type",
               "termination_type", "bank_type")
VALUE_FIELDS = ("time", "energy", "weight", "nps")
EVENT_NAMES = {1000: "Source", 2000: "Bank", 3000: "SurfaceCrossing",
               4000: "Collision", 5000: "Termination"}


def native(value):
    """Make HDF5/numpy values printable, retaining integer precision."""
    if isinstance(value, dict):
        return {str(k): native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native(v) for v in value]
    if isinstance(value, np.void) and value.dtype.names:
        return {k: native(value[k]) for k in value.dtype.names}
    if isinstance(value, np.ndarray):
        return [native(x) for x in value] if value.ndim else native(value[()])
    if isinstance(value, np.generic):
        return native(value.item())
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, float) and not np.isfinite(value):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def compact(value, limit=1800):
    result = json.dumps(native(value), ensure_ascii=True)
    return result if len(result) <= limit else result[:limit] + " ... [truncated]"


def chunks(ds, size):
    for start in range(0, len(ds), size):
        yield start, ds[start:start + size]


def update_counter(counter, values):
    keys, counts = np.unique(values, return_counts=True)
    counter.update({int(k): int(v) for k, v in zip(keys, counts)})


def update_stats(stats, values):
    valid = np.isfinite(values)
    stats["nonfinite"] += int((~valid).sum())
    if valid.any():
        low, high = native(values[valid].min()), native(values[valid].max())
        stats["min"] = low if stats["min"] is None else min(low, stats["min"])
        stats["max"] = high if stats["max"] is None else max(high, stats["max"])


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ptrac", type=Path)
    parser.add_argument("--cell", type=int, default=10, help="active gas cell (default: 10)")
    parser.add_argument("--input", type=Path, help="input deck to include in report")
    parser.add_argument("--mcnp-output", type=Path, help="MCNP text output to summarize")
    parser.add_argument("--report", type=Path, default=Path("ptrac_report.txt"))
    parser.add_argument("--chunk-size", type=int, default=100000)
    parser.add_argument("--histories", type=int, default=3)
    parser.add_argument("--history-events", type=int, default=100)
    args = parser.parse_args()
    if min(args.chunk_size, args.histories, args.history_events) < 1:
        parser.error("chunk-size, histories and history-events must be positive")
    for source in (args.ptrac, args.input, args.mcnp_output):
        if source is not None and source.resolve() == args.report.resolve():
            parser.error("report must not overwrite an input file")
    lines = []

    def emit(message=""):
        lines.append(str(message))

    emit("MCNP HDF5 PTRAC DIAGNOSTIC REPORT")
    emit(f"File: {args.ptrac.resolve()}")
    emit(f"Detector gas cell: {args.cell}")
    emit(f"Python {sys.version.split()[0]}; h5py {h5py.__version__}; numpy {np.__version__}")
    emit("Counts below are RECORD counts, not independent detections.")
    emit("Collision and termination may describe the SAME physical absorption.")
    emit("No reaction code is discarded or relabeled. No list-mode conversion is performed.")
    emit("MCNP time is in shakes (1e-8 s); energy is in MeV.")
    emit("Recorded collision/termination energies are not detector pulse energies.")
    candidates, fallback = [], []
    detector_counts = {}
    detector_reactions = Counter()

    with h5py.File(args.ptrac, "r") as handle:
        datasets = {}
        emit("\n=== HDF5 inventory and metadata ===")
        emit(f"Root attributes: {compact(dict(handle.attrs))}")

        def inventory(name, obj):
            if obj.attrs:
                emit(f"/{name} attributes: {compact(dict(obj.attrs))}")
            if not isinstance(obj, h5py.Dataset):
                return
            datasets[name] = obj
            emit(f"/{name}: shape={obj.shape}; dtype={obj.dtype}")
            if obj.dtype.names:
                for field in obj.dtype.names:
                    dt = obj.dtype.fields[field][0]
                    enum = h5py.check_enum_dtype(dt)
                    emit(f"  {field}: {dt}" + (f"; enum={enum}" if enum else ""))
            elif obj.shape is not None and obj.size and obj.size <= 64:
                emit(f"  metadata preview: {compact(obj[()])}")

        handle.visititems(inventory)
        event_datasets = {name: ds for name, ds in datasets.items()
                          if ds.ndim == 1 and ds.dtype.names
                          and "cell_id" in ds.dtype.names}
        emit("\n=== Event datasets: all records and detector-only records ===")
        for name, ds in event_datasets.items():
            fields = ds.dtype.names
            codes = [k for k in CODE_FIELDS if k in fields]
            values = [k for k in VALUE_FIELDS if k in fields
                      and ds.dtype.fields[k][0].kind in "iuf"]
            all_codes = {k: Counter() for k in codes}
            gas_codes = {k: Counter() for k in codes}
            stats = {k: {"min": None, "max": None, "nonfinite": 0} for k in values}
            gas_stats = {k: {"min": None, "max": None, "nonfinite": 0} for k in values}
            combinations, examples = Counter(), {}
            gas_count, nonunit = 0, 0
            for start, rows in chunks(ds, args.chunk_size):
                for key in codes:
                    update_counter(all_codes[key], rows[key])
                for key in values:
                    update_stats(stats[key], rows[key])
                mask = rows["cell_id"] == args.cell
                gas = rows[mask]
                gas_count += len(gas)
                for key in codes:
                    update_counter(gas_codes[key], gas[key])
                for key in values:
                    update_stats(gas_stats[key], gas[key])
                if "weight" in fields:
                    nonunit += int((~np.isclose(gas["weight"], 1, rtol=1e-12, atol=0)).sum())
                if len(gas):
                    matrix = np.column_stack([gas[k] for k in codes])
                    unique, first, counts = np.unique(matrix, axis=0, return_index=True,
                                                     return_counts=True)
                    indices = np.flatnonzero(mask)
                    for key, row_i, count in zip(unique, first, counts):
                        signature = tuple(int(x) for x in key)
                        combinations[signature] += int(count)
                        if signature not in examples:
                            examples[signature] = {"dataset_row": int(start + indices[row_i]),
                                                   "record": native(gas[row_i])}
                if name.rsplit("/", 1)[-1].lower() == "collision" and "reaction_type" in fields:
                    if "zaid" in fields:
                        update_counter(detector_reactions, gas["reaction_type"][gas["zaid"] == 2003])
                if "nps" in fields:
                    # Choose informative histories, but do not classify these as detections.
                    for row in gas:
                        nps = int(row["nps"])
                        if nps not in fallback and len(fallback) < args.histories:
                            fallback.append(nps)
                        special = ("termination_type" in fields or
                                   ("reaction_type" in fields and int(row["reaction_type"]) != 2))
                        if special and nps not in candidates and len(candidates) < args.histories:
                            candidates.append(nps)
            detector_counts[name] = gas_count
            emit(f"\n/{name}: total={len(ds)}, detector={gas_count}")
            emit("Fields present: " + ", ".join(fields))
            for key in codes:
                emit(f"  ALL {key}: {all_codes[key].most_common(30)}")
                emit(f"  GAS {key}: {gas_codes[key].most_common(30)}")
            emit(f"  ALL ranges: {stats}")
            emit(f"  GAS ranges: {gas_stats}")
            if "weight" in fields:
                emit(f"  GAS non-unit/nonfinite weight records: {nonunit}")
            emit("  Detector combinations: " + ", ".join(codes) + " -> count")
            for key, count in combinations.most_common():
                emit(f"    {key} -> {count}")
            emit("  First raw detector record for each combination (up to 40):")
            for key, _ in combinations.most_common(40):
                emit("    " + compact(examples[key], limit=6000))

        selected = (candidates + [n for n in fallback if n not in candidates])[:args.histories]
        emit(f"\n=== Example history records: NPS {selected} ===")
        emit("RecordLog order is MCNP processing order, NOT physical-time order.")
        emit("The node field is not assumed to be a unique particle/parent identifier.")
        logs = {name: ds for name, ds in datasets.items()
                if name.rsplit("/", 1)[-1].lower() == "recordlog"}
        for name, log in logs.items():
            needed = {"nps", "type", "event_array_index"}
            if log.ndim != 1 or not needed <= set(log.dtype.names or ()):
                emit(f"/{name}: unsupported RecordLog fields; see inventory.")
                continue
            parent = name.rsplit("/", 1)[0] if "/" in name else ""
            counts, shown = Counter(), Counter()
            enum = h5py.check_enum_dtype(log.dtype.fields["type"][0]) or {}
            type_names = {int(value): key for key, value in enum.items()} or EVENT_NAMES
            normalize = lambda value: re.sub(r"[^a-z]", "", value.lower())
            lookup = {normalize(path.rsplit("/", 1)[-1]): ds
                      for path, ds in event_datasets.items()
                      if (path.rsplit("/", 1)[0] if "/" in path else "") == parent}
            for start, rows in chunks(log, args.chunk_size):
                for offset in np.flatnonzero(np.isin(rows["nps"], selected)):
                    row = rows[offset]
                    nps = int(row["nps"])
                    counts[nps] += 1
                    if shown[nps] >= args.history_events:
                        continue
                    shown[nps] += 1
                    event_name = type_names.get(int(row["type"]), str(int(row["type"])))
                    ds = lookup.get(normalize(event_name))
                    index = int(row["event_array_index"])
                    detail = native(ds[index]) if ds is not None and 0 <= index < len(ds) else "unresolved event reference"
                    emit(compact({"recordlog": name, "log_row": int(start + offset),
                                  "nps": nps, "event": event_name, "dataset_row": index,
                                  "record": detail}, limit=6000))
            emit(f"/{name}: matching records={dict(counts)}; shown={dict(shown)}")
        if not logs:
            emit("No RecordLog dataset found; event samples above remain available.")
        emit("\n=== Findings to bring back ===")
        emit(f"Detector record counts by dataset: {detector_counts}")
        emit(f"He-3 detector COLLISION reaction_type counts: {dict(sorted(detector_reactions.items()))}")
        if not sum(detector_counts.values()):
            emit("NO DETECTOR RECORDS: check cell number, filters, run completion, and statistics.")
        if detector_reactions[103]:
            emit("103 IS PRESENT in He-3 collision records in this file.")
        else:
            emit("103 NOT OBSERVED in He-3 collision records in this file; not a universal claim.")
        if detector_reactions[101] and detector_reactions[103]:
            emit("Both 101 and 103 occur: inspect histories before counting or combining them.")
        emit("No universal reaction mapping or detector efficiency is inferred by this script.")

    if args.input:
        emit("\n=== Input used (provided by user; verify it matches the run) ===")
        emit(args.input.read_text(errors="replace"))
    if args.mcnp_output:
        emit("\n=== Selected MCNP output lines ===")
        pattern = re.compile(r"mcnp|version|fatal|warning|bad trouble|lost particle|"
                             r"terminated|histories|multiplicity|94240|2003|poly\.|"
                             r"source rate|cutoff|ptrac", re.I)
        matches = 0
        with args.mcnp_output.open(errors="replace") as stream:
            for number, line in enumerate(stream, 1):
                if pattern.search(line):
                    emit(f"{number}: {line.rstrip()[:500]}")
                    matches += 1
                    if matches >= 200:
                        emit("[output excerpts limited to 200 matches; retain full MCNP output]")
                        break
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Report written: {args.report.resolve()}")
    print(f"Detector records: {detector_counts}")
    print(f"He-3 collision reaction codes: {dict(sorted(detector_reactions.items()))}")
    print("Send ptrac_report.txt back; retain the HDF5 file and full MCNP output.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Inspection failed: {exc}")
