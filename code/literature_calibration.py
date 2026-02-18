"""
Literature-Based Calibration Module
====================================
Calibrates simulation parameters using evidence from peer-reviewed
AI productivity studies. Maps empirical productivity multipliers
to simulation's ai_automatable and ai_boost_coefficient parameters.

References are encoded in LITERATURE_REGISTRY with study metadata,
enabling transparent and reproducible parameter derivation.
"""

import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from scientific_process import ProcessConfig, ProcessStep


class StudyType(Enum):
    RCT = "rct"
    OBSERVATIONAL = "observational"
    SURVEY = "survey"
    META_ANALYSIS = "meta_analysis"
    INDUSTRY_ESTIMATE = "industry_estimate"
    VALIDATION = "validation"


# Study type reliability weights for aggregation
STUDY_TYPE_WEIGHTS = {
    StudyType.RCT: 1.0,
    StudyType.META_ANALYSIS: 0.9,
    StudyType.OBSERVATIONAL: 0.7,
    StudyType.VALIDATION: 0.6,
    StudyType.SURVEY: 0.5,
    StudyType.INDUSTRY_ESTIMATE: 0.4,
}


@dataclass
class LiteratureSource:
    """A single research study with quantitative AI productivity findings."""

    study_id: str
    title: str
    authors: str
    year: int
    study_type: StudyType
    sample_size: Optional[int]
    productivity_multiplier: float  # e.g. 1.558 for 55.8% improvement
    confidence_interval: tuple[float, float]  # (lower, upper) for multiplier
    relevant_stages: list[str]  # pipeline stage names this applies to
    relevance_weight: float  # 0-1, how directly applicable
    notes: str


@dataclass
class CalibrationConfig:
    """Configuration for how to aggregate literature into parameters."""

    aggregation_method: str = "weighted_mean"  # "weighted_mean", "median", "conservative"
    use_uncertainty: bool = True
    recency_bonus_year: int = 2024  # studies from this year+ get slight boost
    recency_bonus_factor: float = 1.1
    default_boost_coefficient: float = 2.0


# ============================================================
# LITERATURE REGISTRY
# ============================================================

LITERATURE_REGISTRY: dict[str, LiteratureSource] = {
    "peng_2023_copilot": LiteratureSource(
        study_id="peng_2023_copilot",
        title="The Impact of AI on Developer Productivity: Evidence from GitHub Copilot",
        authors="Peng, Kalliamvakou, Cihon, Demirer",
        year=2023,
        study_type=StudyType.RCT,
        sample_size=95,
        productivity_multiplier=1.558,
        confidence_interval=(1.2, 2.0),
        relevant_stages=["Analysis", "Writing"],
        relevance_weight=0.7,
        notes="Coding tasks; not directly scientific analysis but relevant for computational work",
    ),
    "noy_zhang_2023": LiteratureSource(
        study_id="noy_zhang_2023",
        title="Experimental evidence on the productivity effects of generative AI",
        authors="Noy, Zhang",
        year=2023,
        study_type=StudyType.RCT,
        sample_size=444,
        productivity_multiplier=1.667,
        confidence_interval=(1.4, 2.0),
        relevant_stages=["Writing", "Hypothesis"],
        relevance_weight=0.9,
        notes="Professional writing tasks with ChatGPT; 40% time reduction, 18% quality improvement",
    ),
    "metr_2025": LiteratureSource(
        study_id="metr_2025",
        title="Measuring the Impact of Early-2025 AI on Experienced OSS Developer Productivity",
        authors="METR",
        year=2025,
        study_type=StudyType.RCT,
        sample_size=16,
        productivity_multiplier=0.84,
        confidence_interval=(0.60, 0.98),
        relevant_stages=["Analysis"],
        relevance_weight=0.3,
        notes="Experienced developers were 19% SLOWER with AI on complex, familiar codebases. "
        "Small sample (N=16), specific to OSS maintainers on familiar repos. "
        "Reduced weight: represents worst-case for expert users, not typical scientific analysis.",
    ),
    "rayyan_2024": LiteratureSource(
        study_id="rayyan_2024",
        title="Evaluation of Rayyan AI Tool for Systematic Literature Review Screening",
        authors="ISPOR",
        year=2024,
        study_type=StudyType.OBSERVATIONAL,
        sample_size=None,
        productivity_multiplier=1.835,
        confidence_interval=(1.3, 3.0),
        relevant_stages=["Survey"],
        relevance_weight=0.8,
        notes="40-50% time reduction in title/abstract screening for systematic reviews",
    ),
    "asreview_2020": LiteratureSource(
        study_id="asreview_2020",
        title="An open source machine learning framework for efficient and transparent systematic reviews",
        authors="van de Schoot et al.",
        year=2020,
        study_type=StudyType.VALIDATION,
        sample_size=None,
        productivity_multiplier=3.0,
        confidence_interval=(1.5, 10.0),
        relevant_stages=["Survey"],
        relevance_weight=0.5,
        notes="Up to 90% screening reduction under ideal conditions; upper bound estimate",
    ),
    "liang_2024_gpt4_review": LiteratureSource(
        study_id="liang_2024_gpt4_review",
        title="GPT-4 peer review overlap study",
        authors="Liang et al.",
        year=2024,
        study_type=StudyType.OBSERVATIONAL,
        sample_size=None,
        productivity_multiplier=1.40,
        confidence_interval=(1.15, 1.65),
        relevant_stages=["Review"],
        relevance_weight=0.7,
        notes="30.1-35.3% overlap with human reviewers; AI handles surface-level issues",
    ),
    "mckinsey_2023_pharma": LiteratureSource(
        study_id="mckinsey_2023_pharma",
        title="McKinsey pharma R&D automation estimate",
        authors="McKinsey",
        year=2023,
        study_type=StudyType.INDUSTRY_ESTIMATE,
        sample_size=None,
        productivity_multiplier=1.29,
        confidence_interval=(1.10, 1.50),
        relevant_stages=["Experiment"],
        relevance_weight=0.4,
        notes="~25% cost reduction through comprehensive R&D automation; estimate, not empirical",
    ),
    "llm_paper_output_2025": LiteratureSource(
        study_id="llm_paper_output_2025",
        title="LLM impact on scientific publication rates",
        authors="Various",
        year=2025,
        study_type=StudyType.OBSERVATIONAL,
        sample_size=2_000_000,
        productivity_multiplier=1.66,
        confidence_interval=(1.43, 1.89),
        relevant_stages=["Survey", "Writing"],
        relevance_weight=0.5,
        notes="43-89% more papers after LLM adoption; confounded across all stages",
    ),
}


# ============================================================
# CALIBRATION LOGIC
# ============================================================

# Target stages and their default ai_automatable values
STAGE_NAMES = ["Survey", "Hypothesis", "Experiment", "Analysis", "Writing", "Review"]


def _compute_study_weight(
    source: LiteratureSource, stage: str, config: CalibrationConfig
) -> float:
    """Compute aggregate weight for a study's contribution to a stage."""
    type_weight = STUDY_TYPE_WEIGHTS.get(source.study_type, 0.5)
    relevance = source.relevance_weight

    # Recency bonus
    recency = 1.0
    if source.year >= config.recency_bonus_year:
        recency = config.recency_bonus_factor

    # Sample size factor (log scale, capped)
    size_factor = 1.0
    if source.sample_size is not None and source.sample_size > 0:
        size_factor = min(2.0, math.log10(max(source.sample_size, 1)) / 3.0 + 0.5)

    return type_weight * relevance * recency * size_factor


def _multiplier_to_ai_automatable(
    multiplier: float, boost_coefficient: float = 2.0, observed_ai_level: float = 0.5
) -> float:
    """Back-calculate ai_automatable from an observed productivity multiplier.

    From the formula: multiplier = 1.0 + (ai_level * ai_automatable * boost_coeff)
    Solving: ai_automatable = (multiplier - 1) / (ai_level * boost_coeff)

    Note: observed_ai_level represents the typical AI assistance level in the
    study context. Real-world studies measure partial AI usage (~0.3-0.5),
    not the simulation's theoretical max of 1.0. Using 0.5 as default gives
    values consistent with the planned calibration targets.
    """
    if multiplier <= 1.0:
        return 0.0
    raw = (multiplier - 1.0) / (observed_ai_level * boost_coefficient)
    return max(0.0, min(1.0, raw))


def get_studies_for_stage(stage: str) -> list[LiteratureSource]:
    """Return all studies relevant to a given pipeline stage."""
    return [
        s for s in LITERATURE_REGISTRY.values()
        if stage in s.relevant_stages
    ]


def calibrate_stage(
    stage: str, config: CalibrationConfig
) -> tuple[float, float, list[str]]:
    """Calibrate ai_automatable for a single stage.

    Returns:
        (calibrated_value, confidence_width, source_ids)
    """
    studies = get_studies_for_stage(stage)
    if not studies:
        return 0.5, 0.5, []

    boost_coeff = config.default_boost_coefficient
    source_ids = [s.study_id for s in studies]

    # Observed AI level in real studies (partial AI usage, not max)
    observed_ai = 0.5

    if config.aggregation_method == "weighted_mean":
        weighted_sum = 0.0
        weight_total = 0.0
        for s in studies:
            w = _compute_study_weight(s, stage, config)
            ai_auto = _multiplier_to_ai_automatable(
                s.productivity_multiplier, boost_coeff, observed_ai
            )
            weighted_sum += ai_auto * w
            weight_total += w

        calibrated = weighted_sum / weight_total if weight_total > 0 else 0.5

    elif config.aggregation_method == "median":
        values = sorted(
            _multiplier_to_ai_automatable(s.productivity_multiplier, boost_coeff, observed_ai)
            for s in studies
        )
        n = len(values)
        calibrated = values[n // 2] if n % 2 == 1 else (values[n // 2 - 1] + values[n // 2]) / 2

    elif config.aggregation_method == "conservative":
        # Use 25th percentile
        values = sorted(
            _multiplier_to_ai_automatable(s.productivity_multiplier, boost_coeff, observed_ai)
            for s in studies
        )
        idx = max(0, len(values) // 4)
        calibrated = values[idx]

    else:
        raise ValueError(f"Unknown aggregation method: {config.aggregation_method}")

    # Compute confidence width from CI range
    ci_values = []
    for s in studies:
        low_ai = _multiplier_to_ai_automatable(s.confidence_interval[0], boost_coeff, observed_ai)
        high_ai = _multiplier_to_ai_automatable(s.confidence_interval[1], boost_coeff, observed_ai)
        ci_values.append(high_ai - low_ai)
    avg_ci_width = sum(ci_values) / len(ci_values) if ci_values else 0.5

    return max(0.0, min(1.0, calibrated)), avg_ci_width, source_ids


def calibrate_pipeline_params(
    config: Optional[CalibrationConfig] = None,
) -> dict[str, dict]:
    """Calibrate all pipeline stages from literature.

    Returns:
        dict mapping stage name to {ai_automatable, ci_width, sources}
    """
    if config is None:
        config = CalibrationConfig()

    results = {}
    for stage in STAGE_NAMES:
        ai_auto, ci_width, sources = calibrate_stage(stage, config)
        results[stage] = {
            "ai_automatable": round(ai_auto, 3),
            "ci_width": round(ci_width, 3),
            "sources": sources,
        }
    return results


def _fit_beta_params(mean: float, ci_width: float) -> tuple[float, float]:
    """Fit Beta distribution parameters from mean and CI width.

    Uses method of moments with variance estimated from CI width.
    """
    mean = max(0.01, min(0.99, mean))
    # Estimate variance from CI width (assume ~95% CI ≈ 4 sigma for Beta)
    variance = max(0.001, min(0.2, (ci_width / 4) ** 2))

    # Method of moments for Beta distribution
    common = (mean * (1 - mean) / variance) - 1
    if common <= 0:
        common = 2.0  # fallback

    alpha = mean * common
    beta = (1 - mean) * common

    return max(0.5, alpha), max(0.5, beta)


def sample_calibrated_params(
    seed: int, config: Optional[CalibrationConfig] = None
) -> dict[str, float]:
    """Sample ai_automatable values from literature-derived Beta distributions.

    For use in Monte Carlo simulations.
    """
    if config is None:
        config = CalibrationConfig()

    rng = random.Random(seed)
    calibrated = calibrate_pipeline_params(config)
    sampled = {}

    for stage, data in calibrated.items():
        mean = data["ai_automatable"]
        ci_width = data["ci_width"]
        alpha, beta = _fit_beta_params(mean, ci_width)
        value = rng.betavariate(alpha, beta)
        sampled[stage] = max(0.0, min(1.0, round(value, 4)))

    return sampled


def print_calibration_report(config: Optional[CalibrationConfig] = None):
    """Print a formatted calibration comparison report."""
    if config is None:
        config = CalibrationConfig()

    # Original values from create_default_pipeline
    original = {
        "Survey": 0.80,
        "Hypothesis": 0.60,
        "Experiment": 0.30,
        "Analysis": 0.90,
        "Writing": 0.70,
        "Review": 0.40,
    }

    calibrated = calibrate_pipeline_params(config)

    print("=" * 75)
    print("LITERATURE CALIBRATION REPORT")
    print("=" * 75)
    print(
        f"{'Stage':<14} {'Original':>10} {'Calibrated':>12} {'CI Width':>10}  Sources"
    )
    print("-" * 75)

    for stage in STAGE_NAMES:
        orig = original.get(stage, 0.0)
        cal = calibrated[stage]["ai_automatable"]
        ci = calibrated[stage]["ci_width"]
        sources = ", ".join(s.split("_")[0] for s in calibrated[stage]["sources"])
        delta = cal - orig
        print(
            f"{stage:<14} {orig:>10.2f} {cal:>12.3f} ({delta:+.3f}) {ci:>6.3f}  {sources}"
        )

    print("=" * 75)
    print(f"Aggregation: {config.aggregation_method}")
    print(f"Studies: {len(LITERATURE_REGISTRY)}")


if __name__ == "__main__":
    print_calibration_report()

    print("\n\nSample from distributions (seed=42):")
    sampled = sample_calibrated_params(seed=42)
    for stage, val in sampled.items():
        print(f"  {stage}: {val:.4f}")
