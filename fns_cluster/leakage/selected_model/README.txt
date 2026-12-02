SELECTED LEAKAGE MODEL AND UNIFIED PROFILE
mcnp_master/: one analog intrinsic-SF/PTRAC acquisition supports the checkpoint
and every gate in the profile; do not duplicate MCNP transport per gate.
partisn_single_gate/: selected moment controls, T=1000 shakes.
partisn_feynman_y/: additional PARTISN gates and MCNP/PARTISN comparison script.
selection.json links the eigenvalue selection and moment-control selection.
Record the one-gate checkpoint before enabling the profile. If unresolved, retain
the failed status and diagnostics. A profile can share the same figures/result
section as the moments. Compare Y explicitly with its statistical uncertainty.
Runtime for the profile counts the master MCNP simulation once, plus processing,
and all PARTISN gate solves. Distinguish summed cost from concurrent elapsed time.
