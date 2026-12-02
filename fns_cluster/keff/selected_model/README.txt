FINAL EIGENVALUE COMPARISON
mcnp_original/, mcnp_homogenized/, mcnp_reduced/ contain M0/M1/M2 run inputs.
partisn/ contains a candidate seed only until promotion from the parameter study.
selection.json must record the actual selected case, numerical settings, input hash,
reference comparison, tolerances, rationale and local data/build identifiers.
The four-model table goes in results/comparison.csv. Compare M1-M0, M2-M1,
M2-M0 and D2-M2; distinguish MC sampling errors from deterministic convergence.
Report runtime at stated accuracy/resource targets. No selected result is assumed.
