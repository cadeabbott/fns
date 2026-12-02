PARTISN EIGENVALUE PARAMETER STUDY
Implement generate_cases.py, submit_cases.py, collect_results.py and plot_results.py
in scripts/. The study_plan.json is a proposed plan, not an executable sweep.
Vary coarse mesh layouts, fine subdivisions/widths, angular quadrature and energy
groups. Retain material interfaces; distinguish geometry changes from refinement.
30/250/618 groups and S4/S8/S16 are candidates subject to installed data/options.
Record all cases, including failures/nonconvergence, in results/summary.csv.
Each cases/<case_id>/ contains input.inp, settings.json, run.json, job script,
raw/ solver output and derived/ small parsed data. Never overwrite a completed case.
Use source templates/partisn/d2_reduced; set local library bindings first.

Required plots: keff vs each resolution control; Delta-k vs runtime; combined
refinement; mark the chosen cost/accuracy configuration with its selection rationale.
Keep nuclear-data changes visible instead of treating all group effects as pure
energy-discretization effects. Freeze the chosen case in ../selected_model/.
