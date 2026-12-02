MASTER MCNP ACQUISITION — INPUT TO BE PREPARED INTERNALLY
Geometry source: ../../../templates/mcnp/m2_reduced/input.inp.
This is an eigenvalue source deck; build input.inp here by replacing KCODE/KSRC/
KOPTS with the installed analog spontaneous-fission source and PTRAC controls.
Use uranium's intrinsic SF, not AmBe. Verify isotope inventory, event-rate data,
spatial source, multiplicity, energy spectrum and induced-fission treatment.
Set source acquisition duration, warm-up and analysis windows deliberately.
Record outward leakage across the outer boundary with timestamps and history/
event IDs. Verify secondary particles and unit weights in a short pilot.
Store raw/ on project storage or link to scratch; record URI/path and hash in
run.json. Keep derived/ leakage events only if needed; prefer chunked processing.
A single completed acquisition feeds both the 1000-shake checkpoint and profile.
No SF source rate, library choice, acquisition duration or completed result is
invented in this package. See source_plan.json and ../../../HANDOFF.txt.
