PARTISN GATE SWEEP AND CROSS-CODE PROFILE
Proceed after the parent 1000-shake checkpoint is accepted. Implement
scripts/generate_gates.py and scripts/compare_profile.py plus local job handling.
Use the same selected D2 geometry/data and moment controls at each gate; name
cases by a stable gate ID and record exact gate values/units in settings.json.
Choose the explicit gate list in gate_plan.json; no guessed sweep is pre-run.
The comparison script reads ../mcnp_master/ data and all PARTISN case outputs.
Compute F1(T), F2(T), Y(T), their differences and MCNP uncertainty/covariance.
Reuse the 1000-shake PARTISN result only when all definitions and settings match.
Produce shared moment-and-Y panels and a full-profile cost summary, charging
MCNP transport once. Read HANDOFF.txt for empty-gate and correlation handling.
