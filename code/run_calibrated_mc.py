"""
Monte Carlo Calibrated Simulation
====================================
Runs N simulations with parameters sampled from literature-derived
Beta distributions. Provides confidence intervals on the calibrated
AI-SciOps improvement rate.
"""

import os
import json
import statistics
from functools import partial

from scientific_process import create_default_pipeline, create_calibrated_pipeline
from simulator import Simulator, SimulationResult
from optimizers import BaselineOptimizer, TOCPDCAOptimizer, AISciOpsOptimizer
from literature_calibration import (
    calibrate_pipeline_params,
    sample_calibrated_params,
    CalibrationConfig,
    STAGE_NAMES,
)


def run_single_seed(
    seed: int,
    pipeline_factory=None,
    time_steps: int = 100,
    total_resources: float = 6.0,
    input_rate: float = 2.0,
) -> dict[str, float]:
    """Run all 3 strategies for a single seed, return total outputs."""
    optimizers = [
        BaselineOptimizer(),
        TOCPDCAOptimizer(pdca_cycle_length=10),
        AISciOpsOptimizer(),
    ]

    results = {}
    for opt in optimizers:
        factory = pipeline_factory if pipeline_factory else create_default_pipeline
        sim = Simulator(
            optimizer=opt,
            total_resources=total_resources,
            input_rate=input_rate,
            seed=seed,
            pipeline_factory=factory,
        )
        result = sim.run(time_steps=time_steps)
        results[opt.name] = result.total_output

    return results


def run_monte_carlo(
    n_seeds: int = 100,
    time_steps: int = 100,
    use_calibrated: bool = True,
    config: CalibrationConfig = None,
) -> dict:
    """Run Monte Carlo simulations with optional calibrated parameters.

    When use_calibrated=True, each seed samples different ai_automatable
    values from literature-derived Beta distributions.
    """
    if config is None:
        config = CalibrationConfig()

    all_results = {
        "Baseline (No Optimization)": [],
        "TOC + PDCA": [],
        "AI-SciOps (Autonomous Optimization)": [],
    }
    improvements_toc = []
    improvements_ai = []

    label = "CALIBRATED" if use_calibrated else "ORIGINAL"
    print(f"\nRunning {label} Monte Carlo ({n_seeds} seeds)...")

    for seed in range(n_seeds):
        if use_calibrated:
            # Sample parameters from Beta distributions
            sampled = sample_calibrated_params(seed=seed, config=config)
            # Build calibration dict in the format expected by create_calibrated_pipeline
            calibration = {
                stage: {"ai_automatable": val} for stage, val in sampled.items()
            }
            factory = partial(create_calibrated_pipeline, calibration=calibration)
        else:
            factory = create_default_pipeline

        outputs = run_single_seed(seed=seed, pipeline_factory=factory, time_steps=time_steps)

        for name, output in outputs.items():
            all_results[name].append(output)

        baseline = outputs["Baseline (No Optimization)"]
        if baseline > 0:
            toc_imp = ((outputs["TOC + PDCA"] - baseline) / baseline) * 100
            ai_imp = ((outputs["AI-SciOps (Autonomous Optimization)"] - baseline) / baseline) * 100
            improvements_toc.append(toc_imp)
            improvements_ai.append(ai_imp)

        if (seed + 1) % 20 == 0:
            print(f"  Completed {seed + 1}/{n_seeds} seeds")

    return {
        "outputs": all_results,
        "improvements_toc": improvements_toc,
        "improvements_ai": improvements_ai,
        "n_seeds": n_seeds,
        "calibrated": use_calibrated,
    }


def compute_ci(values: list[float], confidence: float = 0.95) -> tuple[float, float]:
    """Compute confidence interval using percentile method."""
    values = sorted(values)
    n = len(values)
    alpha = 1 - confidence
    lower_idx = max(0, int(n * alpha / 2))
    upper_idx = min(n - 1, int(n * (1 - alpha / 2)))
    return values[lower_idx], values[upper_idx]


def print_mc_report(original: dict, calibrated: dict):
    """Print comparison between original and calibrated Monte Carlo results."""
    print(f"\n{'='*75}")
    print("MONTE CARLO COMPARISON: Original vs Literature-Calibrated")
    print(f"{'='*75}")
    print(f"Seeds: {original['n_seeds']}")

    strategies = [
        "Baseline (No Optimization)",
        "TOC + PDCA",
        "AI-SciOps (Autonomous Optimization)",
    ]

    print(f"\n{'Strategy':<45} {'Original':>15} {'Calibrated':>15}")
    print(f"{'':45} {'Mean ± Std':>15} {'Mean ± Std':>15}")
    print("-" * 75)

    for name in strategies:
        orig_vals = original["outputs"][name]
        cal_vals = calibrated["outputs"][name]
        orig_mean = statistics.mean(orig_vals)
        orig_std = statistics.stdev(orig_vals) if len(orig_vals) > 1 else 0
        cal_mean = statistics.mean(cal_vals)
        cal_std = statistics.stdev(cal_vals) if len(cal_vals) > 1 else 0
        short_name = name[:40]
        print(f"{short_name:<45} {orig_mean:>6.1f} ± {orig_std:>4.1f} {cal_mean:>8.1f} ± {cal_std:>4.1f}")

    # Improvement analysis
    print(f"\n{'='*75}")
    print("IMPROVEMENT OVER BASELINE (% change)")
    print(f"{'='*75}")
    print(f"{'Metric':<30} {'Original':>20} {'Calibrated':>20}")
    print("-" * 70)

    for label, orig_key, cal_key in [
        ("TOC+PDCA", "improvements_toc", "improvements_toc"),
        ("AI-SciOps", "improvements_ai", "improvements_ai"),
    ]:
        orig_vals = original[orig_key]
        cal_vals = calibrated[cal_key]

        orig_mean = statistics.mean(orig_vals)
        cal_mean = statistics.mean(cal_vals)
        orig_ci = compute_ci(orig_vals)
        cal_ci = compute_ci(cal_vals)

        print(f"{label} Mean:{'':15} {orig_mean:>+8.1f}%{'':12} {cal_mean:>+8.1f}%")
        print(f"{label} 95% CI:{'':13} [{orig_ci[0]:>+6.1f}, {orig_ci[1]:>+6.1f}]"
              f"{'':6} [{cal_ci[0]:>+6.1f}, {cal_ci[1]:>+6.1f}]")

    # Win rate analysis
    print(f"\n{'='*75}")
    print("AI-SciOps WIN RATE (beats Baseline)")
    print(f"{'='*75}")
    orig_wins = sum(1 for imp in original["improvements_ai"] if imp > 0)
    cal_wins = sum(1 for imp in calibrated["improvements_ai"] if imp > 0)
    n = original["n_seeds"]
    print(f"  Original:   {orig_wins}/{n} ({orig_wins/n*100:.0f}%)")
    print(f"  Calibrated: {cal_wins}/{n} ({cal_wins/n*100:.0f}%)")


def main():
    n_seeds = 100
    time_steps = 100
    output_dir = os.path.join(os.path.dirname(__file__), "..", "results", "calibrated_mc")
    config = CalibrationConfig()

    # Run original Monte Carlo
    original = run_monte_carlo(
        n_seeds=n_seeds, time_steps=time_steps, use_calibrated=False, config=config
    )

    # Run calibrated Monte Carlo
    calibrated = run_monte_carlo(
        n_seeds=n_seeds, time_steps=time_steps, use_calibrated=True, config=config
    )

    # Print report
    print_mc_report(original, calibrated)

    # Save results
    os.makedirs(output_dir, exist_ok=True)
    summary = {
        "n_seeds": n_seeds,
        "original": {
            "mean_outputs": {
                name: round(statistics.mean(vals), 2)
                for name, vals in original["outputs"].items()
            },
            "mean_ai_improvement": round(statistics.mean(original["improvements_ai"]), 2),
            "ai_improvement_ci": list(compute_ci(original["improvements_ai"])),
        },
        "calibrated": {
            "mean_outputs": {
                name: round(statistics.mean(vals), 2)
                for name, vals in calibrated["outputs"].items()
            },
            "mean_ai_improvement": round(statistics.mean(calibrated["improvements_ai"]), 2),
            "ai_improvement_ci": list(compute_ci(calibrated["improvements_ai"])),
        },
    }
    summary_path = os.path.join(output_dir, "mc_calibration_comparison.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nResults saved to: {summary_path}")


if __name__ == "__main__":
    main()
