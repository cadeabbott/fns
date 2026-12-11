# M2 external He-3 detector response

This fixed-source case adds the measured external detector and its square aluminum support to revised M2. The eigenvalue templates and parameter study are unchanged. `prepared/input.inp` is the 10-second case; `pilot/input.inp` is a short diagnostic case. Inputs have passed local geometry/source construction checks, **not an MCNP transport run**.

## Geometry and editable assumptions

Edit `settings.json`, then run `python3 generate.py`. Generation needs NumPy. The written inputs and `case.json` are supplied, so generation is optional when running the defaults.

| Quantity | Default |
|---|---:|
| Support inside width and depth | 6 7/16 in = 16.35125 cm |
| Support wall | 1/4 in = 0.635 cm |
| Support outside width and depth | 6 15/16 in = 17.62125 cm |
| Open-ended support height | 20 in = 50.8 cm |
| Detector outer diameter / total length | 1 in / 9 in |
| Lower end above steel-platform-top datum | 11 in |
| Aluminum tube wall and end caps | 1 mm, assumed |
| Gas radius / length | 1.17 cm / 22.66 cm |
| Pure He-3 pressure / temperature | 4 atm absolute / 293.15 K, assumed |
| Gas density / volume | 0.00050151979 g/cm3 / 97.4499233 cm3 |

The tube is vertical (y axis), centered laterally on the front slit. Its shielding-facing wall is tangent to the exterior plane z = -29.67 cm. Its opposite wall is tangent to the support's rear face. These zero stand-offs are editable assumptions. The tube axis is x = 43.18, z = -30.94 cm; its body spans y = 26.67 to 49.53 cm. The entire gas cavity is provisionally active. The photograph reads **LND, Inc., 252106**; construction and active length are not verified vendor specifications. Tape, connector, wire and electronics are omitted.

The previous M2 kill boundary becomes an internal air interface. A new vacuum boundary encloses both M2 and the apparatus with 10 cm of extra air. M2's cropped steel base/concrete footprint is retained: **the full experimental platform and room return are not restored**. Polyethylene retains M2's free-gas treatment; `poly_sab` can specify a locally available thermal-scattering table when that physics change is deliberately made consistently. Boundary margin, platform/room return, thermal treatment and detector parameters require sensitivity checks before quantitative experimental validation.

## Mixed physical source and duration

The occupied cassette is **R3**, corrected from R8 on December 11, 2026. R8's removed slug is restored to fuel. This moves the source and its air slot up 17.78 cm without changing source strength, fuel inventory, or NPS. Use new run labels such as `r3_pilot01` and `r3_acquisition01`; retain earlier R8 run snapshots separately.

AmBe emission is isotropic and uniform throughout the **one removed R3 slug prism**, not throughout R3. Its bounds are x = [43.832491804675,46.083508195325], y = [76.20,86.36], z = [57.294491804675,59.545508195325] cm. The slot remains air; volume = 51.4814798763 cm3. Other R3 fuel is retained. The nominal rate is **2.54e6 n/s**, or **49338.1310 n/cm3/s** inside that volume. This is the reported reference estimate, not a calibrated December 2026 emission rate. The finite source is a modeling choice for matching a future PARTISN volume source, not a measured pellet distribution.

`ambe_spectrum.json` supplies integrated histogram probabilities from the legacy ISO 8529 AmBe spectrum tabulated in [SAND2014-16188, pp. 117–118](https://www.osti.gov/servlets/purl/1177068). The generated histogram has mean energy approximately 4.1554 MeV. Capsule transport is omitted; this is an effective emitted-neutron spectrum.

Spontaneous-fission intensity is recomputed from the **2,367 remaining fuel slugs** and isotope masses, using `N_i * ln(2) / half_life_i * SF_branch_i`. The inherited inventory reference constants and isotope contributions are recorded in `generate.py` and `case.json`. Default intensity is **12,927.8437 SF events/s**, with an informational reference neutron rate of **25,984.8715 n/s**. Each fuel prism is sampled in proportion to its mass. `PAR=-SF` invokes native MCNP isotope/multiplicity/spectrum sampling. PRINT table 38 must be checked against the inventory reference data; the informational mean neutron rate is not an imposed multiplicity override.

One history is either one AmBe neutron or one spontaneous-fission event, including zero-neutron fissions. Thus:

```
source event rate = 2,540,000 + 12,927.8437 = 2,552,927.8437 /s
expected histories in 10 s = 25,529,278.4369
prepared NPS = 25,525,308
SI5 H 0 1000000000
SP5 D 0 1
```

The supplied NPS is a reproducible **Poisson draw** (count seed 20261210), and source times are independently uniform over 1e9 shakes. This constructs a Poisson source stream without conditioning every repeat on an identical total count. Source type is sampled at the physical event-rate ratio. All neutrons of an SF event inherit its source time. Change **both** `count_seed` and the positive odd `mcnp_seed` for independent acquisitions. `poisson_history_count=false` instead conditions the source on a fixed rounded total and is not the preferred fluctuation default. NPS is not the sum of all emitted SF neutrons.

The default begins with no neutron prehistory. It represents a 10-second **startup acquisition**, not a demonstrated stationary experiment. For a steady-state comparison, choose and test `warmup_seconds`; generation extends the source interval, and processing retains only the following 10 seconds. Histories finish naturally after the source interval; no 10-second transport cutoff discards late descendants. The analysis window excludes captures outside the acquisition.

## Analog transport and recording

The controls follow the [MCNP 6.3.1 manual](https://mcnp.lanl.gov/pdf_files/TechReport_2024_LANL_LA-UR-24-24602Rev.1_KuleszaAdamsEtAl.pdf):

```
CUT:N 2J 0 0
FMULT METHOD=3 DATA=3 SHIFT=1
TOTNU
PTRAC FILE=HDF5 TYPE=N EVENT=COL FILTER=9701,CEL
      FLUSHNPS=1000
```

No splitting, roulette or implicit-capture estimator is introduced. `TOTNU` retains natural prompt and delayed emission. Gas cell **9701** is recorded; collisions are filtered offline by neutron type, He-3 target and reaction. The pilot additionally records source/bank/collision/termination events throughout the model. It uses 10,000 mixed histories over 0.00391707115 s at the same nominal source intensity; it is not a 10-second measurement.

## Cluster workflow

Requires an MCNP 6.3+ build with HDF5 PTRAC and available He-3/other requested cross sections. The launcher follows this repository's `module load mcnp6`, `mcnp6.mpi`, 112-rank convention; adjust account/partition/module/executable for the cluster. It snapshots inputs into a fresh run directory and refuses overwrites.

```bash
cd fns_cluster/detector_response
python3 -m pip install -r requirements.txt  # in your analysis environment
sbatch run.sbatch pilot pilot01

# After the pilot finishes; replace the filename with MCNP's HDF5 output name:
python3 inspect_events.py raw/pilot01/ptrac.h5 --cell 9701 \
  --input raw/pilot01/input.inp --mcnp-output raw/pilot01/outp \
  --report raw/pilot01/event_inspection.txt
python3 postprocess.py raw/pilot01 --audit-only
```

Review normal completion, zero lost particles, source tables 38/110, SF multiplicity tables 115/117, unit weights, source times/locations, and HDF5 write completeness. Confirm that SF sibling neutrons share an emission time and that MPI produced the complete merged event file. A short pilot may contain very few detector captures; increase `pilot_histories` if needed. Source-table coordinates should match the selected lattice path. If using per-rank output files, combine them correctly before processing; never analyze one rank as the whole run.

Then submit separately:

```bash
sbatch run.sbatch prepared acquisition01
# After normal completion:
python3 postprocess.py raw/acquisition01
```

`--ptrac PATH` and `--dataset PATH` handle other output names/layouts. `postprocess.py` checks the input hash and completed NPS, rejects nonunit capture weights and invalid history IDs, sorts absolute times, and preserves multiple captures from the same fission history. It writes `results/audit.json`, `captures.npy`, `feynman_y.csv`, and `feynman_y.png` beneath the run. Outputs stay Git-ignored. A raw-count curve cannot be inferred from source intensity alone; no transport result is supplied here.

MCNP/library versions may record He-3 absorption as aggregate **MT101** or resolved **MT103 (n,p)**. Automatic selection accepts one convention and refuses to sum mixed conventions. Inspect the pilot before explicitly choosing `--capture-mt 101` or `103`. Aggregate absorption is labeled as such. Integrated F4/MT103 and F14/MT101 track-length reaction tallies provide independent all-time response comparisons with the corresponding PTRAC counts per source event; their statistical estimates need not agree exactly.

## Count definition and Feynman-Y

A selected gas absorption is one ideal detector count. This does **not** yet model pulse-height threshold, wall effects, dead time, or the digitizer selection used experimentally. Collision incident energy is not a pulse-height measurement.

For each gate width, all full nonoverlapping gates in the known observation interval are included, including empty gates. Only the final partial gate is omitted. The CSV reports mean count, second factorial moment `E[n(n-1)]`, and `Y = E[n(n-1)]/E[n] - E[n]`. It also reports the sample-variance convention and an approximate 10-block jackknife standard error. Widths share data and are correlated; these errors do not establish steady state or replace acquisition-level replication. No automatic die-away fit is made.
