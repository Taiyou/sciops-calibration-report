"""
Calibrated Simulation Runner
==============================
Runs the simulation with literature-calibrated and API-calibrated
parameters, comparing results against the original (default) parameters.
"""

import os
import sys
import json
import random
from dataclasses import asdict
from functools import partial

from scientific_process import create_default_pipeline, create_calibrated_pipeline
from simulator import Simulator, run_experiment, SimulationResult
from optimizers import BaselineOptimizer, TOCPDCAOptimizer, AISciOpsOptimizer
from literature_calibration import (
    calibrate_pipeline_params,
    CalibrationConfig,
    print_calibration_report,
    STAGE_NAMES,
)
from api_calibration import calibrate_from_api, print_api_calibration_report


def run_with_pipeline(
    pipeline_factory,
    label: str,
    time_steps: int = 100,
    total_resources: float = 6.0,
    input_rate: float = 2.0,
    seed: int = 42,
) -> dict[str, SimulationResult]:
    """Run all three strategies with a given pipeline factory."""
    optimizers = [
        BaselineOptimizer(),
        TOCPDCAOptimizer(pdca_cycle_length=10),
        AISciOpsOptimizer(),
    ]

    results = {}
    for opt in optimizers:
        sim = Simulator(
            optimizer=opt,
            total_resources=total_resources,
            input_rate=input_rate,
            seed=seed,
            pipeline_factory=pipeline_factory,
        )
        result = sim.run(time_steps=time_steps)
        results[opt.name] = result

    return results


def print_comparison(
    original_results: dict[str, SimulationResult],
    calibrated_results: dict[str, SimulationResult],
    label: str = "Calibrated",
):
    """Print side-by-side comparison of original vs calibrated results."""
    print(f"\n{'='*70}")
    print(f"SIMULATION RESULTS: Original vs {label}")
    print(f"{'='*70}")
    print(f"{'Strategy':<45} {'Original':>10} {label:>12} {'Delta':>8}")
    print(f"{'-'*75}")

    orig_baseline = None
    cal_baseline = None

    for name in original_results:
        orig = original_results[name].total_output
        cal = calibrated_results[name].total_output
        delta = cal - orig
        print(f"{name:<45} {orig:>10.2f} {cal:>12.2f} {delta:>+8.2f}")

        if "Baseline" in name:
            orig_baseline = orig
            cal_baseline = cal

    if orig_baseline and cal_baseline:
        print(f"\n{'Improvement over Baseline:'}")
        for name in original_results:
            if "Baseline" not in name:
                orig_imp = ((original_results[name].total_output - orig_baseline) / orig_baseline) * 100
                cal_imp = ((calibrated_results[name].total_output - cal_baseline) / cal_baseline) * 100
                print(f"  {name}:")
                print(f"    Original: {orig_imp:+.1f}%")
                print(f"    {label}:  {cal_imp:+.1f}%")


def main():
    seed = 42
    time_steps = 100
    output_dir = os.path.join(os.path.dirname(__file__), "..", "results", "calibrated")

    # ---- Step 1: Literature calibration ----
    print("\n" + "=" * 70)
    print("STEP 1: LITERATURE CALIBRATION")
    print("=" * 70)
    lit_config = CalibrationConfig()
    print_calibration_report(lit_config)
    lit_params = calibrate_pipeline_params(lit_config)

    # ---- Step 2: API calibration ----
    print("\n" + "=" * 70)
    print("STEP 2: API CALIBRATION")
    print("=" * 70)
    cache_dir = os.path.join(os.path.dirname(__file__), "..", "data", "api_cache")
    api_result = calibrate_from_api(cache_dir=cache_dir)
    print_api_calibration_report(api_result)

    # ---- Step 3: Build API overrides dict ----
    api_overrides = {
        "review_base_throughput": api_result.review_base_throughput,
        "review_uncertainty": api_result.review_uncertainty,
        "review_failure_rate": api_result.review_failure_rate,
        "analysis_ai_automatable": api_result.analysis_ai_automatable,
    }

    # ---- Step 4: Run original simulation ----
    print("\n" + "=" * 70)
    print("STEP 3: RUNNING SIMULATIONS")
    print("=" * 70)
    print("\nRunning with ORIGINAL parameters...")
    original_results = run_with_pipeline(
        pipeline_factory=create_default_pipeline,
        label="Original",
        seed=seed,
        time_steps=time_steps,
    )

    # ---- Step 5: Run literature-only calibrated ----
    print("Running with LITERATURE-CALIBRATED parameters...")
    lit_factory = partial(create_calibrated_pipeline, calibration=lit_params)
    lit_results = run_with_pipeline(
        pipeline_factory=lit_factory,
        label="Literature",
        seed=seed,
        time_steps=time_steps,
    )

    # ---- Step 6: Run integrated (literature + API) calibrated ----
    print("Running with INTEGRATED (Literature + API) parameters...")
    integrated_factory = partial(
        create_calibrated_pipeline, calibration=lit_params, api_overrides=api_overrides
    )
    integrated_results = run_with_pipeline(
        pipeline_factory=integrated_factory,
        label="Integrated",
        seed=seed,
        time_steps=time_steps,
    )

    # ---- Step 7: Print comparisons ----
    print_comparison(original_results, lit_results, label="Literature")
    print_comparison(original_results, integrated_results, label="Integrated")

    # ---- Step 8: Show parameter comparison table ----
    original_defaults = {
        "Survey": 0.80, "Hypothesis": 0.60, "Experiment": 0.30,
        "Analysis": 0.90, "Writing": 0.70, "Review": 0.40,
    }

    print(f"\n{'='*70}")
    print("PARAMETER COMPARISON: ai_automatable")
    print(f"{'='*70}")
    print(f"{'Stage':<14} {'Original':>10} {'Literature':>12} {'Integrated':>12} {'Sources'}")
    print("-" * 70)

    for stage in STAGE_NAMES:
        orig = original_defaults.get(stage, 0)
        lit_val = lit_params.get(stage, {}).get("ai_automatable", orig)
        # For integrated, API may override Analysis
        int_val = lit_val
        if stage == "Analysis" and api_overrides.get("analysis_ai_automatable") is not None:
            int_val = api_overrides["analysis_ai_automatable"]
        sources = ", ".join(
            s.split("_")[0] for s in lit_params.get(stage, {}).get("sources", [])
        )
        print(f"{stage:<14} {orig:>10.2f} {lit_val:>12.3f} {int_val:>12.3f}  {sources}")

    # ---- Step 9: Save results ----
    os.makedirs(output_dir, exist_ok=True)
    summary = {
        "seed": seed,
        "time_steps": time_steps,
        "original": {n: r.total_output for n, r in original_results.items()},
        "literature_calibrated": {n: r.total_output for n, r in lit_results.items()},
        "integrated_calibrated": {n: r.total_output for n, r in integrated_results.items()},
        "literature_params": {
            s: lit_params[s]["ai_automatable"] for s in STAGE_NAMES
        },
        "api_overrides": {k: v for k, v in api_overrides.items() if v is not None},
    }
    summary_path = os.path.join(output_dir, "calibration_comparison.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nResults saved to: {summary_path}")


if __name__ == "__main__":
    main()
