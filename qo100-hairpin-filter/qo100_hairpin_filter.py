# -----------------------------------------------------------------------------
# QO-100 S-BAND HAIRPIN BANDPASS FILTER SIMULATION
#
# This script designs and simulates a 3rd-order microstrip hairpin bandpass
# filter on Rogers RO4350B substrate for the QO-100 geostationary satellite
# S-band uplink (~2.4 GHz).
# -----------------------------------------------------------------------------
import argparse
import emerge as em
import numpy as np
import matplotlib.pyplot as plt

def run_simulation(s_hairpin, g1, g0, L_leg, L_feed_couple, parallel=False, n_workers=1, interactive=False, suffix=""):
    # --- Units and basic constants -----------------------------------------------
    mm = 0.001                      # meters per millimeter

    # --- Substrate Parameters ----------------------------------------------------
    th = 0.813                      # Substrate thickness in mm (Rogers RO4350B)
    mat = em.lib.DIEL_RO4350B       # Dk = 3.48, Df = 0.0037

    # --- Simulation Object -------------------------------------------------------
    model = em.Simulation('QO100_HairpinFilter')
    model.check_version("2.5.6")
    model.settings.check_ram = False

    # --- PCB Layouter -----------------------------------------------------------
    pcb = em.geo.PCBNew(th, unit=mm, material=mat)

    # --- Geometry Dimensions ----------------------------------------------------
    # 50 ohm trace width for feed lines, 70 ohm for narrower resonators to avoid overlaps
    w0 = pcb.calc.z0(50)
    w = pcb.calc.z0(70)

    d = s_hairpin + w               # Leg-to-leg center spacing of a hairpin
    S = d + w + g1                  # Resonator center-to-center spacing
    d_feed = w/2 + g0 + w0/2        # Outer leg to feed line center spacing

    # Center X coordinates for the 3 resonators
    x1 = 0.0
    x2 = S
    x3 = 2 * S

    # Feed line X coordinates (with input feed turn offset corrected!)
    x_feed_in = x1 - d/2 - d_feed - w0/2
    x_feed_out = x3 + d/2 + d_feed

    # --- Route Traces -----------------------------------------------------------
    print(f"Running simulation with parameters:")
    print(f"  s_hairpin={s_hairpin:.4f}, g1={g1:.4f}, g0={g0:.4f}, L_leg={L_leg:.4f}, L_feed_couple={L_feed_couple:.4f}")
    print(f"  50 ohm width (w0): {w0:.3f} mm")
    print(f"  70 ohm width (w): {w:.3f} mm")
    print(f"  Resonator spacing S: {S:.3f} mm")
    print(f"  x_feed_in: {x_feed_in:.3f} mm, x_feed_out: {x_feed_out:.3f} mm")

    # Route input feed line: start at x=-10, go right, turn up parallel to Resonator 1 (using turn(-90) for CCW)
    L_in_straight = x_feed_in - (-10.0)
    pcb.new(-10.0, 0, w0, (1, 0))['p1'].straight(L_in_straight).turn(-90).straight(L_feed_couple)

    # Route Resonator 1 (Left hairpin, open end pointing down, using turn(90) for CW)
    pcb.new(x1 - d/2, 0, w, (0, 1)).straight(L_leg).turn(90).straight(s_hairpin).turn(90).straight(L_leg)

    # Route Resonator 2 (Middle hairpin, open end pointing down, using turn(90) for CW)
    pcb.new(x2 - d/2, 0, w, (0, 1)).straight(L_leg).turn(90).straight(s_hairpin).turn(90).straight(L_leg)

    # Route Resonator 3 (Right hairpin, open end pointing down, using turn(90) for CW)
    pcb.new(x3 - d/2, 0, w, (0, 1)).straight(L_leg).turn(90).straight(s_hairpin).turn(90).straight(L_leg)

    # Route output feed line: start at x_feed_out, go down, turn right to x=23 (using turn(-90) for CCW, offset corrected)
    L_out_straight = 23.0 - x_feed_out - w0/2
    pcb.new(x_feed_out, L_feed_couple, w0, (0, -1)).straight(L_feed_couple).turn(-90).straight(L_out_straight)['p2']

    # --- Compile Geometry -------------------------------------------------------
    stripline = pcb.compile_paths(merge=True)

    # Determine board margins (bounds of dielectric substrate)
    pcb.determine_bounds(topmargin=5.0, bottommargin=5.0)

    # Generate PCB dielectric substrate and outer air box
    diel = pcb.generate_pcb()
    air = pcb.generate_air(4 * th)

    # Modal port geometry definition
    p1 = pcb.modal_port(pcb['p1'], width_multiplier=5, height=4 * th)
    p2 = pcb.modal_port(pcb['p2'], width_multiplier=5, height=4 * th)

    # --- Solver settings ---------------------------------------------------------
    # Sweep from  low freq to upper freq (GHz) (41 frequency points)
    freq_low = 2.3e9
    freq_up  = 2.55e9
    model.mw.set_frequency_range(freq_low, freq_up, 41)
    model.mw.set_resolution(1.0/3.0)    # Mesh density (fraction of wavelength)

    # Commit layout to the simulation
    model.commit_geometry()

    # --- Visual Inspection of Geometry -----------------------------------------
    if interactive:
        print("Opening geometry preview window. Please close the viewer window to proceed to meshing...")
        model.view()

    # --- Meshing Settings -------------------------------------------------------
    # Refine mesh size on paths and port faces
    model.mesher.set_boundary_size(stripline, 0.5 * mm)
    model.mesher.set_face_size(p1, 0.5 * mm)
    model.mesher.set_face_size(p2, 0.5 * mm)

    print("Generating 3D mesh...")
    model.generate_mesh()

    # --- Visual Inspection of Mesh ----------------------------------------------
    if interactive:
        print("Opening mesh preview window. Please close the viewer window to proceed to solver...")
        model.view(plot_mesh=True)

    # --- Boundary Conditions -----------------------------------------------------
    port1 = model.mw.bc.ModalPort(p1, 1, modetype='TEM')
    port2 = model.mw.bc.ModalPort(p2, 2, modetype='TEM')

    print("Running frequency sweep solver...")
    data = model.mw.run_sweep(parallel=parallel, n_workers=n_workers, frequency_groups=8)
    model.save()

    # --- Post-Processing & Plotting ---------------------------------------------
    print("Processing simulation results...")
    freq_raw = data.scalar.grid.freq
    S11_raw = data.scalar.grid.S(1, 1)
    S21_raw = data.scalar.grid.S(2, 1)

    # Perform Vector Fitting for smooth curve plotting
    f_dense = np.linspace(freq_low, freq_up, 1001)
    S11_fit = data.scalar.grid.model_S(1, 1, f_dense)
    S21_fit = data.scalar.grid.model_S(2, 1, f_dense)

    # --- Compute Mean S21 in QO-100 Uplink Range (2400.05 - 2409.50 MHz) ---
    uplink_low = 2400.05e6
    uplink_high = 2409.50e6

    # 1. Using the fitted S21 values (denser grid)
    uplink_mask_fit = (f_dense >= uplink_low) & (f_dense <= uplink_high)
    S21_db_fit = 20 * np.log10(np.abs(S21_fit))
    mean_S21_db_fit = np.mean(S21_db_fit[uplink_mask_fit])
    print(f"Mean S21 (fitted) in QO-100 uplink range [{uplink_low/1e6:.2f} - {uplink_high/1e6:.2f} MHz]: {mean_S21_db_fit:.3f} dB")

    # 2. Using the raw simulation points
    uplink_mask_raw = (freq_raw >= uplink_low) & (freq_raw <= uplink_high)
    S21_db_raw = 20 * np.log10(np.abs(S21_raw))
    if np.any(uplink_mask_raw):
        mean_S21_db_raw = np.mean(S21_db_raw[uplink_mask_raw])
        print(f"Mean S21 (raw) in QO-100 uplink range [{uplink_low/1e6:.2f} - {uplink_high/1e6:.2f} MHz]: {mean_S21_db_raw:.3f} dB")
    else:
        mean_S21_db_raw = -100.0
        print(f"No raw simulation points found in QO-100 uplink range [{uplink_low/1e6:.2f} - {uplink_high/1e6:.2f} MHz]")

    # Plot S-parameters and save to PNG
    plt.figure(figsize=(10, 6.5))
    plt.plot(f_dense / 1e9, 20 * np.log10(np.abs(S11_fit)), 'r-', linewidth=2, label='$S_{11}$ (Return Loss) - Fit')
    plt.plot(f_dense / 1e9, 20 * np.log10(np.abs(S21_fit)), 'b-', linewidth=2, label='$S_{21}$ (Insertion Loss) - Fit')
    plt.plot(freq_raw / 1e9, 20 * np.log10(np.abs(S11_raw)), 'ro', markersize=4, label='$S_{11}$ - Sim points')
    plt.plot(freq_raw / 1e9, 20 * np.log10(np.abs(S21_raw)), 'bo', markersize=4, label='$S_{21}$ - Sim points')

    plt.title('S-Parameters of Rogers 4350B Hairpin Filter (QO-100 Uplink)', fontsize=14, fontweight='bold')
    plt.xlabel('Frequency (GHz)', fontsize=12)
    plt.ylabel('Magnitude (dB)', fontsize=12)
    plt.grid(True, which='both', linestyle='--', alpha=0.7)
    plt.ylim(-45, 5)
    plt.xlim(freq_low / 1e9, freq_up / 1e9)
    plt.axvline(2.40005, color='green', linestyle=':', label='QO-100 Uplink (2400.05 MHz low NB)')
    plt.axvline(2.40950, color='green', linestyle=':', label='Q0-100 Uplink (2409.50 MHz high WB)')
    plt.legend(loc='lower left', fontsize=10)
    plt.tight_layout()

    # Save the plot
    plot_path = 'qo100_hairpin_filter_sp' + suffix + '.png'
    plt.savefig(plot_path, dpi=300)
    print(f"Saved S-parameters plot to {plot_path}")
    plt.close()

    # --- 3D Field Animation -----------------------------------------------------
    print("Preparing 3D field animation at center frequency...")
    # Find field solution closest to 2.4 GHz
    field = data.field.find(freq=2.4e9)

    model.display.add_portmode(port1, k0=field.k0)
    model.display.add_portmode(port2, k0=field.k0)
    model.display.add_object(diel, opacity=0.2)
    model.display.add_object(stripline, opacity=0.8)

    if interactive:
        print("Opening 3D interactive field visualization...")
        model.display.show()

    return mean_S21_db_raw

# --- Helper to create optimization levels -------------------------------------
def make_levels(center, step=0.1, count=5):
    half = count // 2
    return [round(center + (i - half) * step, 7) for i in range(count)]

# --- Command Line Arguments --------------------------------------------------
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Simulate/Optimize QO-100 S-band hairpin bandpass filter.')
    parser.add_argument('-i', '--interactive', action='store_true', help='Display interactive views')
    parser.add_argument('-f', '--force', action='store_true', help='Force recomputation (not leveraging cache)')
    parser.add_argument('-p', '--parallel', action='store_true', help='Use parallel solver')
    parser.add_argument('-n', '--n-workers', type=int, default=1, metavar='N', help='Number of workers for parallel solver')
    parser.add_argument('--optimize', action='store_true', help='Search for highest raw mean of S21 using BayBE')
    parser.add_argument('--n-iterations', type=int, default=10, help='Number of optimization iterations (default: 10)')
    parser.add_argument('--batch-size', type=int, default=1, help='Number of recommendations per iteration (default: 1)')
    args = parser.parse_args()

    parallel_solver = args.parallel
    if args.n_workers == 1:
        parallel_solver = False

    if args.optimize:
        from baybe import Campaign
        from baybe.parameters import NumericalDiscreteParameter
        from baybe.searchspace import SearchSpace
        from baybe.targets import NumericalTarget
        from baybe.objectives import SingleTargetObjective

        # Create discrete numerical parameters with 5 levels centered on default values, 0.1 mm step
        s_hairpin_levels = make_levels(3.6)
        g1_levels = make_levels(0.99)
        g0_levels = make_levels(0.7777777)
        L_leg_levels = make_levels(16.9)
        L_feed_couple_levels = make_levels(13.0)

        parameters = [
            NumericalDiscreteParameter("s_hairpin", s_hairpin_levels),
            NumericalDiscreteParameter("g1", g1_levels),
            NumericalDiscreteParameter("g0", g0_levels),
            NumericalDiscreteParameter("L_leg", L_leg_levels),
            NumericalDiscreteParameter("L_feed_couple", L_feed_couple_levels),
        ]

        searchspace = SearchSpace.from_product(parameters)
        target = NumericalTarget(name="S21_mean", minimize=False)
        objective = SingleTargetObjective(target=target)
        campaign = Campaign(searchspace=searchspace, objective=objective)

        print("Starting BayBE optimization loop...")
        print(f"Search space parameters:")
        for p in parameters:
            print(f"  {p.name}: {p.values}")

        for iteration in range(args.n_iterations):
            print(f"\n=== Optimization Iteration {iteration + 1} / {args.n_iterations} ===")
            recommendations = campaign.recommend(batch_size=args.batch_size)
            print("Recommended design parameters:")
            print(recommendations)

            results = []
            for idx, row in recommendations.iterrows():
                raw_mean = run_simulation(
                    s_hairpin=row["s_hairpin"],
                    g1=row["g1"],
                    g0=row["g0"],
                    L_leg=row["L_leg"],
                    L_feed_couple=row["L_feed_couple"],
                    parallel=parallel_solver,
                    n_workers=args.n_workers,
                    interactive=args.interactive,
		    suffix=str(idx)
                )
                results.append(raw_mean)

            recommendations["S21_mean"] = results
            campaign.add_measurements(recommendations)

        print("\n=== Optimization Complete ===")
        df_measurements = campaign.measurements
        best_idx = df_measurements["S21_mean"].idxmax()
        best_row = df_measurements.loc[best_idx]
        print("\nBest parameters found:")
        print(f"  s_hairpin: {best_row['s_hairpin']:.4f} mm")
        print(f"  g1: {best_row['g1']:.4f} mm")
        print(f"  g0: {best_row['g0']:.4f} mm")
        print(f"  L_leg: {best_row['L_leg']:.4f} mm")
        print(f"  L_feed_couple: {best_row['L_feed_couple']:.4f} mm")
        print(f"  Best S21 Mean: {best_row['S21_mean']:.3f} dB")

    else:
        # Run a single simulation with the default parameters
        raw_mean = run_simulation(
            s_hairpin=3.6,
            g1=0.99,
            g0=0.7777777,
            L_leg=16.9,
            L_feed_couple=13.0,
            parallel=parallel_solver,
            n_workers=args.n_workers,
            interactive=args.interactive
        )
        print(f"\nSimulation complete.")
        print(f"Mean S21 (raw) in range: {raw_mean:.3f} dB")
