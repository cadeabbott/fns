LEAKAGE STUDY — DEFERRED UNTIL K-EFFECTIVE MODEL SELECTION

block5_reference.txt preserves the user-supplied time-dependent moment controls.
library_reference.txt preserves the supplied ENDF/B-VIII self-shielding binding.
Neither is a complete executable input. Geometry, source, quadrature and group
structure will be inherited from the selected k-effective model later.
No leakage sweep, input decks or submission scripts are generated at this stage.

The saved timeline extends to 101000 shakes, with the final gate from 100000
to 101000 shakes (1000 shakes). Preserve the supplied GTIMES/GAMP exactly;
verify the installed moment implementation's interpretation when building the
complete leakage problem. EFACT, step sizes and iteration caps remain controls
for a later study. The k-effective run has its own controls, not this block.
