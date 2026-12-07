K-EFFECTIVE DISCRETIZATION STUDY — 18 GENERATED CASES

All combinations of 3 spatial meshes x {30,70,250} groups x S{8,16}.
No transport has been run here. Inputs and mesh renderings are already generated.
The physical geometry/materials and coarse interfaces are identical in all cases.

MESHES (strictly fewer than 1,000,000 fine cells)
  coarse:  69 x  79 x 31 = 168981; one fine cell per coarse interval.
  medium:  77 x  89 x 45 = 308385; subdivide each interval to <=5.08 cm.
  fine:   109 x 113 x 69 = 849873; subdivide each medium cell to <=2.54 cm,
          additionally bisect x/y coarse intervals spanning a full 2.251-cm
          fuel width. Other fuel sections already intersect multiple coarse
          planes. Counts multiply the medium counts, so meshes remain nested.
The 10.16-cm axial fuel intervals receive 1, 2, and 4 cells respectively.
All profiles share 69 x 79 x 31 COARSE intervals; XINTS/YINTS/ZINTS refine them.
The fine-cell cap does not imply a 64-GB memory guarantee: groups, angles,
flux moments, MPI decomposition and solver work arrays also consume memory.
mesh_previews/ contains 600-dpi PNGs, PDFs and exact counts. Solid dark lines = coarse planes;
red dashed lines at 70 percent opacity = new fine planes. Every rendered section is checked independently against M2.

DATA AND SOLVER SETTINGS
  Block 1:
  gendir="/usr/projects/data/nuclear/ndi/special/endf8_ss/gendir.ss"
  Block 3:
  lib=ndilib
  libname=endf8_ss
  sshield=1
  fissneut=1
The same user-supplied NDI library binding is requested at all three NGROUP
values. The installed library must actually support those group structures and
ZAID names. No nuclear-data library is distributed in this repository.
K-eigenvalue Block 5 retains IEVT=1, ITH=0, ISCT=4, IITL=1000, OITM=1000 and
vacuum boundaries. EPSI/EPSO are omitted: installed defaults apply and should
be recorded from the output. Leakage controls are stored separately, not applied.
Angular quadrature family follows the installed default (ISN=8 or 16).

CLUSTER QUICK START (commands from fns_cluster/)
1. Place the executable at ./partisn_ln and make it executable if necessary.
   Python 3.6.15 is supported by the workflow code. For Python 3.6 use
   NumPy 1.19.5 and Matplotlib 3.3.4; requirements.txt selects compatible
   versions by Python version. Use available cluster modules/environments.
   Submission and the runner require only the Python standard library.
   Configure module loads in keff/parameter_study/slurm/site_env.sh if needed.
   Set account/partition in slurm/resources.json if the site requires them.
   Defaults: 1 node, 112 MPI ranks, 1 thread/rank, 8 hours, 64G, one concurrent job.
2. Optional reproducibility checks (generation is idempotent):
     python3 keff/parameter_study/scripts/generate.py
     python3 tools/verify_geometry.py
     python3 keff/parameter_study/scripts/render_meshes.py
3. Print the pilot submission command:
     python3 keff/parameter_study/scripts/submit.py --pilot
   Submit it:
     python3 keff/parameter_study/scripts/submit.py --pilot --submit
   Commands accept --account NAME and --partition NAME; no values are invented.
4. Inspect pilot stdout/outp and run.json, including effective code defaults,
   library/groups, convergence, parallel launch and memory before the full grid.
   The runner executes srun ./partisn_ln input.inp in a separate run directory.
   The executable is symlinked there; its hash and the input hash are recorded.
5. Submit cases without existing run_001 directories, then collect automatically:
     python3 keff/parameter_study/scripts/submit.py --remaining --collect-after --submit
   Use --max-concurrent N to run N cases at once. Runtime comparisons use the
   same per-case resource request. The default does not launch 18 nodes at once.
   --remaining skips ANY existing attempt, including failed or interrupted runs;
   inspect the collection status and retry failures under a NEW attempt label.
6. Collect manually at any time (including partial or failed runs):
     python3 keff/parameter_study/scripts/collect.py
   Outputs: results/run_001/summary.csv, pairwise_differences.csv,
   parsing_evidence.json, parser_config_used.json, report.md and plots (PNG/PDF).
   A dependent collection job uses one rank, 4G, 15 minutes and afterany so
   failed cases are included in its report. Re-run collection after fixing parsing.

PARSING AND INTERPRETATION
The default parser recognizes 'summary integral-k-eff', following public SENSMG
src/rddantk.F. The installed PARTISN output must be verified on the pilot.
Update scripts/parser_config.json locally if its filenames or final marker differ.
Custom keff_regex must have a named capture group called keff. Fortran D exponents
are supported. Multiple differing summary values are flagged as ambiguous rather
than silently choosing one. Iteration-table values are not used as final results.
A zero exit and parsed summary without an explicit final convergence pattern gets
status parsed_review_convergence. These values appear in exploratory plots but
must be checked before use in the paper or model selection. Set convergence_regex
only to an observed final success marker, not an intermediate iteration message.
Failure messages, incomplete runs, input hash mismatches and missing eigenvalues
are recorded and excluded from comparisons. Missing results remain blank.
The collector also reads the user-confirmed line:
  PARTISN solver iteration time    =    99.093 seconds
into solver_iteration_seconds (three decimals in CSV/report), independently
of wall_seconds. Flexible whitespace is accepted. Missing/conflicting timings
remain blank with an explicit timing status; valid eigenvalues are preserved.
Duplicate identical timing lines are accepted once, never summed. Evidence is
recorded in parsing_evidence.json and solver_iteration_evidence. Separate solver
iteration timing plots are generated when usable values exist. Pairwise
solver_iteration_time_ratio complements runtime_ratio (total wall time).

Total wall time is measured externally around srun + solver, excluding queue wait. It
includes launch and solver I/O; it is not an extracted solver-only timer.
Record the node/hardware and effective convergence tolerances before reporting.

The fine/250-group/S16 case is a comparison ANCHOR, not a proven exact solution
or an automatically selected configuration. Delta k (pcm) = 1e5*(k-k_anchor),
not a reactivity difference. Pairwise tables isolate one control at a time.
Observed spreads are numerical sensitivities, not statistical confidence bounds
or nuclear-data uncertainty. Select the final model only after reviewing all
convergence/cost evidence, then fill ../selected_model/selection.json.

REPRODUCIBILITY AND RERUNS
The PARTISN control header is exactly "1     0     0" (five spaces between
entries), as confirmed by the user on the installed executable.
Repository input fixes include regenerated inputs and updated hashes. After a
clean Git pull, running generate.py is optional: matching files are left as-is.
If tracked case inputs were edited locally, Git may stop the pull; preserve
those changes before resolving the affected files. Do not delete cases/ to
update inputs, because it can contain raw runs. The generator refuses conflicting
content rather than overwriting it. Existing raw/<attempt>/input.inp snapshots
are not changed by a pull or regeneration; new executions need new attempt IDs.

manifest.json records ordered indices, input hashes, counts and settings. The
runner copies the input into cases/<case_id>/raw/<attempt>/ and refuses to reuse
an attempt directory. For a rerun use --attempt run_002; collect the same label.
Generation refuses to replace conflicting inputs; --output /new/study writes a
fresh set of cases and manifest. Keep the original scripts/configuration beside
any alternate study, or pass --study /new/study to the existing scripts with an
explicit --resources path for submission. Do not edit completed inputs in place.
Raw outputs, executable and Slurm logs are ignored by Git. Results must stay in
the internal workspace; .gitignore is not an access-control mechanism.
