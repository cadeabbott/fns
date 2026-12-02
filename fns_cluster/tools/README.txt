GEOMETRY TOOLS
build_partisn_template.py: model-specific M2 -> D2 input generator; numpy only.
partisn_io.py: independent read-back of explicit mesh/zone/material cards.
reference_geometry.py: separate MCNP-derived material classifier from report audit.
verify_geometry.py: centers and eight interior corners per coarse cell, boundary,
fuel/concrete volumes, all isotope weights/densities, and pedestal/floor probes.
These checks establish geometry/material consistency, not transport correctness,
self-shielding, library compatibility, or convergence. No code is downloaded.
