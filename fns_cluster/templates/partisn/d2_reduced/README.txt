D2 EIGENVALUE REFERENCE TEMPLATE

input.inp matches the reduced MCNP geometry and all six materials including
concrete. Coarse dimensions: 69 x 79 x 31, or 168981 fine cells at one per
coarse interval. Seed settings are 30 groups, S8, ISCT=4, IITL=1000, OITM=1000,
IEVT=1, ITH=0 and vacuum boundaries. EPSI/EPSO are intentionally omitted.
The user-supplied endf8_ss binding, GENDIR, SSHIELD=1 and FISSNEUT=1 are set
in config.json and input.inp. GENDIR is in Block 1; LIB, LIBNAME, SSHIELD
and FISSNEUT are in Block 3. Verify availability/group structure and aliases
against the installed library; no transport has been performed here.

Rebuild from fns_cluster/ into a new file:
  python3 tools/build_partisn_template.py --output /your/new/input.inp
Check the canonical geometry:
  python3 tools/verify_geometry.py
For the requested 18-case study use keff/parameter_study/scripts/generate.py.
That generator implements the nested, cell-limited spatial profiles. The older
builder's optional nominal-width mode is not the 18-case study definition.
