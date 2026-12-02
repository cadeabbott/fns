D2 GEOMETRY/MATERIAL TEMPLATE — LOCAL DATA SETUP REQUIRED
input.inp matches M2 and contains all six materials, including concrete.
69 x 79 x 31 coarse intervals = 168981 cells with one fine cell per interval.
30 groups, S8, ISCT=4, IITL=1000, OITM=1000, EPSI=EPSO=1e-6 are seed settings,
not selected or validated performance settings. All external boundaries vacuum.
LIBNAME=__LOCAL_30G_SELF_SHIELDED_LIBRARY__ is intentionally unresolved.
Set a compatible library, isotope names and thermal/upscatter treatment locally.
config.json is the generator configuration; do not just edit NGROUP in the deck.
The internal model should verify exact installed-code card meanings before use.

Reproduce into a new file from the package root:
  python tools/build_partisn_template.py --output /your/new/case/input.inp
Use --config to choose another configuration JSON. Existing outputs are refused
unless --force is supplied. No solver is invoked. The converter is model-specific.
Coarse planes retain material interfaces; fine counts can be generated from a
nominal width by setting one_fine_cell_per_coarse_interval=false. Thin regions
remain thinner than the nominal width. Separate coarse-layout studies need to
be implemented internally without discarding physical material interfaces.
  python tools/verify_geometry.py
checks the canonical template. See provenance/d2_geometry_check.json.
