# Revised FNS geometry

The M0/M1/M2 inputs and all 18 D2 study cases now use the same revised loading. M0 means the detailed cylindrical reference for this configuration; it is no longer an unchanged copy of Austin's original input. The `m0_original` directory name is retained for compatibility.

## Loading and boundaries

- 50 nominally full cassettes, 18 partial cassettes, and seven solid-polyethylene cassettes: 2,376 slug positions before substitutions.
- Only the black center column (B3/B8/B13/B18/B23) is rotated 180 degrees about y. Its horizontal channels face the black exterior; the other four black columns retain their original direction.
- B8/B13/B18/B23 each have the top-left horizontal channel replaced by a detector, viewed from the black exterior. Both axial slugs are removed: eight substituted slug positions total. B3 retains uranium.
- R3 has the second vertical slug from the left removed, viewed from the red exterior. All other source-ready positions retain uranium. The final inventory is **2,367 uranium slugs**.
- Front/rear slits extend from the steel-floor top (y = -1.27 cm) to the roof underside (y = 91.63 cm). They do not penetrate either. The outer width is 17.78 cm; retaining 0.635-cm aluminum side liners gives 16.51 cm clear width.
- The inner shield cavity is x = -4.27 to 91.63 cm and z = -4.27 to 85.55 cm. Its width and depth differ; all 75 cassette envelopes fit inside it.
- M2/D2 retain the steel base and 30.48-cm concrete pedestal, cropped to the shield footprint. Bounds are x = [-29.67,116.03], y = [-39.37,116.03], z = [-29.67,110.95] cm, with vacuum exterior boundaries.

## AmBe source position

The operator corrected the occupied cassette from R8 to **R3** on December 11, 2026. The same second-from-left vertical slug position is used. R8 is restored to uranium; the slot center moves upward by one 17.78-cm cassette pitch. Use a fresh run label (for example `r3_001`); earlier R8 inputs/results describe a different material configuration.

The complete removed clad-slug envelope in R3 is **air**. Neither the active AmBe material nor the capsule is represented. M0 uses the cylindrical air slot; M1/M2/D2 use its equal-volume square-prism counterpart. The surrounding polyethylene volume is preserved. This is a common material approximation for all four models; its transport effect has not been quantified.

No external neutron source is included in the eigenvalue inputs. The slot center is **(44.958, 81.280, 58.420) cm**, not a measured capsule-center elevation. The new [external-detector fixed-source case](detector_response/README.md) deliberately distributes isotropic AmBe emission uniformly over the complete removed M2 slug prism, with nominal integrated intensity 2.54e6 n/s. This finite source is chosen to match a future PARTISN volume source; it does not imply that the physical pellet fills the slot. The detector-response PARTISN input has not yet been created. Source-cell refinement remains to be checked. Do not infer a measured source emission rate from the geometry omission.

## He-3 detector surrogate and homogenization

The detector construction is an explicit approximation: pure He-3 at 4 atm **absolute**, 293.15 K, inside two independent aluminum-clad slug-sized segments per channel. The two segments include an internal pair of end caps; this is not a vendor geometry model.

For each segment, outer radius R = 1.27 cm, length L = 10.16 cm, gas radius r = 1.17 cm and gas length l = 9.96 cm. Aluminum density is 2.6989 g/cm³.

$$V=\pi R^2L,\qquad V_g=\pi r^2l,\qquad V_{Al}=V-V_g.$$

The ideal-gas calculation, with consistent SI units before conversion, gives

$$\rho_g=\frac{pM_{^3He}}{RT}=5.02\times10^{-4}\ \mathrm{g\,cm^{-3}}.$$

The equal-volume rectangular segment keeps L and uses square side

$$s=\sqrt{\pi}R=2.251\ \mathrm{cm}.$$

The gas and aluminum masses are preserved independently:

$$m_g=\rho_gV_g=0.02148\ \mathrm g,\qquad m_{Al}=\rho_{Al}V_{Al}=23.34\ \mathrm g.$$

$$\rho_h=\frac{m_g+m_{Al}}{V}=0.4538\ \mathrm{g\,cm^{-3}},\qquad w_i=\frac{m_i}{m_g+m_{Al}}.$$

The mixture mass fractions are He-3 = 0.00091951 and Al-27 = 0.99908049. For either isotope,

$$N_i=\frac{m_iN_A}{M_i}=\frac{\rho_h V w_iN_A}{M_i}.$$

Thus the cylinder-to-prism transformation conserves each isotope's atoms. Across eight segments, the modeled masses are 0.1719 g He-3 and 186.7 g aluminum. M0 resolves gas and cladding; M1/M2/D2 use a distinct He3–Al mixture. This mixture is not the U–Al fuel material.

## Checks and limitations

Local checks read the written input files, rather than schematic shapes. They found no gaps or overlaps at 433,013 M0, 164,628 M1 and 145,662 M2 partition probes, including probes on both sides of surfaces. Rectangular subregions are exhaustively partitioned; cylindrical models also use side/end-cap probes and random samples. These finite checks do not prove successful particle tracking.

M1 and M2 agree at 150,000 sampled points inside the reduced domain. Every D2 coarse-cell midpoint and eight inset corners per cell match M2 (190,785 cells; 1,526,280 corner probes). D2 material compositions and densities match M2, and integrated fuel/detector volumes reproduce their inventories. All KCODE starting points lie in fuel. The source location lies in air.

The spatial study contains 190,785 coarse, 322,091 medium and 862,190 fine cells. Each is run with 30/70/250 groups and S8/S16. D2 is not selected or optimized until the new study is evaluated.

MCNP and PARTISN are not installed in the local validation environment. Run a cluster pilot to check the actual parser, data availability (including He-3 in both libraries), lattice tracking and convergence before the full study. Use a new run label such as `measurement_001`; do not combine results from the earlier loading with these inputs. No transport results are included in this repository.
