LEAKAGE NUMERICAL-CONTROL STUDY
Prerequisite: an actual keff selected_model/selection.json and selected input.
Use its geometry, materials, group data, angular quadrature and spatial mesh.
Convert to the installed PARTISN leakage-moment mode internally; do not run the
K-eigenvalue input and call its outputs count moments.
At 1000 shakes vary EFACT=0.5 or 1, maximum time step, inner/outer iteration caps,
and convergence tolerances. The remaining numeric ranges must be chosen using
the author's existing internal study and the installed code documentation.
Implement generation, submission, collection and plotting scripts in scripts/.
Each case has settings.json, input.inp, run.json, raw/ and derived/.
Record actual time-step histories/residuals/cap hits and the semantics of each card.
Compare F1/F2/Y and runtime to a tighter/time-refined reference; flag failed,
incomplete and cap-limited runs. Also check moment sensitivity to resolution.
Promote justified settings to ../selected_model/; no optimum is encoded here.
