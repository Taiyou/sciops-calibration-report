"""
API-Based Calibration Module
==============================
Fetches real-world data from public academic APIs (Crossref, OpenAlex,
Semantic Scholar) to calibrate simulation parameters with empirical values.

All API responses are cached locally to avoid redundant requests.
"""

import json
import os
import time
import statistics
from dataclasses import dataclass, field
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote


DEFAULT_CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "api_cache")
USER_AGENT = "SciOps-Sim/1.0 (https://github.com/Taiyou/sciops-sim; research calibration)"
CONTACT_EMAIL = "sciops-sim@example.com"


@dataclass
class ReviewMetrics:
    """Metrics derived from Crossref publication data."""

    median_review_days: float
    mean_review_days: float
    std_review_days: float
    iqr_review_days: float  # interquartile range
    sample_size: int
    subject: str
    raw_durations: list[float] = field(default_factory=list)


@dataclass
class ProductivityMetrics:
    """Metrics derived from OpenAlex publication counts."""

    yearly_counts: dict[int, int]
    pre_llm_avg: float  # 2020-2022 average
    post_llm_avg: float  # 2023-2025 average
    change_rate: float  # percentage change
    subject: str


@dataclass
class APICalibrationResult:
    """Aggregated calibration results from all API sources."""

    review_base_throughput: Optional[float] = None
    review_uncertainty: Optional[float] = None
    review_failure_rate: Optional[float] = None
    overall_productivity_change: Optional[float] = None
    analysis_ai_automatable: Optional[float] = None
    sources_used: list[str] = field(default_factory=list)
    raw_review_metrics: Optional[ReviewMetrics] = None
    raw_productivity_metrics: Optional[ProductivityMetrics] = None


# ============================================================
# CACHING UTILITIES
# ============================================================


def _get_cache_path(cache_dir: str, key: str) -> str:
    """Get file path for a cache entry."""
    safe_key = key.replace("/", "_").replace(":", "_").replace("?", "_")[:200]
    return os.path.join(cache_dir, f"{safe_key}.json")


def _load_cache(cache_dir: str, key: str, max_age_days: int = 7) -> Optional[dict]:
    """Load cached API response if fresh enough."""
    path = _get_cache_path(cache_dir, key)
    if not os.path.exists(path):
        return None

    try:
        with open(path, "r") as f:
            data = json.load(f)
        cached_at = datetime.fromisoformat(data.get("_cached_at", "2000-01-01"))
        age = (datetime.now() - cached_at).days
        if age <= max_age_days:
            return data.get("response")
    except (json.JSONDecodeError, KeyError, ValueError):
        pass
    return None


def _save_cache(cache_dir: str, key: str, response: dict):
    """Save API response to cache."""
    os.makedirs(cache_dir, exist_ok=True)
    path = _get_cache_path(cache_dir, key)
    with open(path, "w") as f:
        json.dump(
            {"_cached_at": datetime.now().isoformat(), "response": response},
            f,
            indent=2,
        )


def _api_get(
    url: str, cache_dir: str, cache_key: str, max_age_days: int = 7, retries: int = 3
) -> Optional[dict]:
    """Make a GET request with caching, rate limiting, and retry logic."""
    cached = _load_cache(cache_dir, cache_key, max_age_days)
    if cached is not None:
        return cached

    for attempt in range(retries):
        req = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            delay = 1.0 * (attempt + 1)  # Increasing backoff
            time.sleep(delay)
            with urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                _save_cache(cache_dir, cache_key, data)
                return data
        except HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                wait = 5.0 * (attempt + 1)
                print(f"  Rate limited (429), retrying in {wait:.0f}s...")
                time.sleep(wait)
                continue
            print(f"  API error for {url}: {e}")
            return None
        except (URLError, json.JSONDecodeError, TimeoutError) as e:
            print(f"  API error for {url}: {e}")
            return None
    return None


# ============================================================
# CROSSREF API - Review Stage Calibration
# ============================================================


def fetch_review_metrics(
    subject: str = "computer science",
    sample_size: int = 200,
    cache_dir: str = DEFAULT_CACHE_DIR,
) -> Optional[ReviewMetrics]:
    """Fetch publication review duration data from Crossref API.

    Computes the duration between DOI creation (proxy for submission)
    and accepted date to estimate peer review turnaround times.
    """
    print(f"Fetching review metrics from Crossref (subject={subject})...")

    # Use from-accepted-date filter to find papers with accepted dates
    filters = "type:journal-article,from-accepted-date:2023-01-01"
    params = urlencode({
        "filter": filters,
        "rows": min(sample_size, 1000),
        "select": "DOI,created,accepted,subject",
        "mailto": CONTACT_EMAIL,
        "query": subject,
    })
    url = f"https://api.crossref.org/works?{params}"
    cache_key = f"crossref_review_{subject}_{sample_size}"

    data = _api_get(url, cache_dir, cache_key)
    if data is None:
        print("  Failed to fetch Crossref data")
        return None

    items = data.get("message", {}).get("items", [])
    if not items:
        print("  No items returned from Crossref")
        return None

    durations = []
    for item in items:
        try:
            created_parts = item.get("created", {}).get("date-parts", [[]])[0]
            accepted_parts = item.get("accepted", {}).get("date-parts", [[]])[0]

            if not accepted_parts or len(accepted_parts) < 3:
                continue
            if not created_parts or len(created_parts) < 3:
                continue

            created_date = date(created_parts[0], created_parts[1], created_parts[2])
            accepted_date = date(accepted_parts[0], accepted_parts[1], accepted_parts[2])
            # accepted should be AFTER created (DOI registration ~ submission time)
            duration = (accepted_date - created_date).days

            # Negative or very short durations indicate created > accepted,
            # meaning DOI was registered after acceptance (common for some publishers)
            # In that case, use absolute value as a rough estimate
            if duration < 0:
                duration = abs(duration)

            # Filter: 7 days to 2 years
            if 7 <= duration <= 730:
                durations.append(float(duration))
        except (ValueError, IndexError, TypeError):
            continue

    if len(durations) < 5:
        print(f"  Only {len(durations)} valid durations found, insufficient")
        return None

    durations.sort()
    q1_idx = len(durations) // 4
    q3_idx = 3 * len(durations) // 4
    iqr = durations[q3_idx] - durations[q1_idx]

    metrics = ReviewMetrics(
        median_review_days=statistics.median(durations),
        mean_review_days=statistics.mean(durations),
        std_review_days=statistics.stdev(durations) if len(durations) > 1 else 0.0,
        iqr_review_days=iqr,
        sample_size=len(durations),
        subject=subject,
        raw_durations=durations,
    )

    print(f"  Found {metrics.sample_size} papers with review duration data")
    print(f"  Median review time: {metrics.median_review_days:.0f} days")
    print(f"  IQR: {metrics.iqr_review_days:.0f} days")
    return metrics


# ============================================================
# OPENALEX API - Publication Productivity
# ============================================================


def fetch_publication_productivity(
    concept: str = "computer science",
    years: tuple[int, int] = (2019, 2025),
    cache_dir: str = DEFAULT_CACHE_DIR,
) -> Optional[ProductivityMetrics]:
    """Fetch yearly publication counts from OpenAlex to measure LLM impact.

    Compares pre-LLM (2019-2022) vs post-LLM (2023-2025) publication rates.
    """
    print(f"Fetching publication productivity from OpenAlex (concept={concept})...")

    yearly_counts = {}
    for year in range(years[0], years[1] + 1):
        params = urlencode({
            "filter": f"publication_year:{year},type:article",
            "search": concept,
            "per_page": 1,
        })
        url = f"https://api.openalex.org/works?{params}"
        cache_key = f"openalex_productivity_{concept}_{year}"

        data = _api_get(url, cache_dir, cache_key)
        if data is not None:
            count = data.get("meta", {}).get("count", 0)
            yearly_counts[year] = count
            print(f"  {year}: {count:,} papers")

    if len(yearly_counts) < 4:
        print("  Insufficient yearly data")
        return None

    # Split into pre-LLM and post-LLM eras
    pre_llm = [c for y, c in yearly_counts.items() if 2019 <= y <= 2022 and c > 0]
    post_llm = [c for y, c in yearly_counts.items() if 2023 <= y <= 2025 and c > 0]

    if not pre_llm or not post_llm:
        print("  Cannot compute pre/post LLM comparison")
        return None

    pre_avg = statistics.mean(pre_llm)
    post_avg = statistics.mean(post_llm)
    change_rate = ((post_avg - pre_avg) / pre_avg) * 100 if pre_avg > 0 else 0.0

    metrics = ProductivityMetrics(
        yearly_counts=yearly_counts,
        pre_llm_avg=pre_avg,
        post_llm_avg=post_avg,
        change_rate=change_rate,
        subject=concept,
    )

    print(f"  Pre-LLM avg: {pre_avg:,.0f}, Post-LLM avg: {post_avg:,.0f}")
    print(f"  Change: {change_rate:+.1f}%")
    return metrics


# ============================================================
# SEMANTIC SCHOLAR API - Analysis Stage
# ============================================================


def fetch_analysis_complexity(
    field_of_study: str = "Computer Science",
    sample_size: int = 100,
    cache_dir: str = DEFAULT_CACHE_DIR,
) -> Optional[dict]:
    """Fetch research type distribution from Semantic Scholar.

    Estimates the proportion of empirical vs theoretical work to
    inform the ai_automatable parameter for the Analysis stage.
    """
    print(f"Fetching analysis complexity from Semantic Scholar ({field_of_study})...")

    params = urlencode({
        "query": f"{field_of_study} data analysis",
        "limit": min(sample_size, 100),
        "fields": "title,fieldsOfStudy,publicationTypes,influentialCitationCount,year",
        "year": "2023-2025",
    })
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?{params}"
    cache_key = f"semanticscholar_analysis_{field_of_study}_{sample_size}"

    data = _api_get(url, cache_dir, cache_key)
    if data is None:
        print("  Failed to fetch Semantic Scholar data")
        return None

    papers = data.get("data", [])
    if not papers:
        print("  No papers returned")
        return None

    # Classify papers by type
    empirical = 0
    theoretical = 0
    review_type = 0
    total = len(papers)

    for paper in papers:
        pub_types = paper.get("publicationTypes") or []
        if "JournalArticle" in pub_types or "Conference" in pub_types:
            empirical += 1
        elif "Review" in pub_types:
            review_type += 1
        else:
            theoretical += 1

    result = {
        "total_papers": total,
        "empirical_fraction": empirical / total if total > 0 else 0.5,
        "theoretical_fraction": theoretical / total if total > 0 else 0.3,
        "review_fraction": review_type / total if total > 0 else 0.2,
        "field": field_of_study,
    }

    print(f"  Papers analyzed: {total}")
    print(f"  Empirical: {result['empirical_fraction']:.1%}, "
          f"Theoretical: {result['theoretical_fraction']:.1%}")
    return result


# ============================================================
# INTEGRATED CALIBRATION
# ============================================================


def _review_days_to_throughput(median_days: float, max_throughput: float = 10.0) -> float:
    """Convert median review days to simulation throughput parameter.

    The simulation runs in abstract timesteps. We normalize review throughput
    relative to the pipeline: if review takes ~90 days on median and the
    fastest stage (Survey) takes ~14 days, the ratio is ~0.15.

    We use a simple inverse scaling: shorter review → higher throughput.
    Reference: 60 days → 1.0 throughput (moderate pace)
    """
    reference_days = 60.0
    raw = reference_days / max(median_days, 1.0)
    return max(0.1, min(max_throughput, raw))


def _review_iqr_to_uncertainty(iqr_days: float, median_days: float) -> float:
    """Convert IQR of review durations to uncertainty parameter.

    Higher relative variability → higher uncertainty.
    """
    if median_days <= 0:
        return 0.3
    coefficient_of_variation = iqr_days / median_days
    # Map CV to 0-1 range: CV=0.5 → uncertainty=0.3, CV=1.5 → uncertainty=0.7
    return max(0.1, min(0.9, coefficient_of_variation * 0.4 + 0.1))


def calibrate_from_api(
    cache_dir: str = DEFAULT_CACHE_DIR,
    subject: str = "computer science",
) -> APICalibrationResult:
    """Run all API-based calibrations and return integrated results."""
    print("=" * 60)
    print("API-BASED CALIBRATION")
    print("=" * 60)

    result = APICalibrationResult()

    # 1. Crossref: Review stage
    review = fetch_review_metrics(subject=subject, cache_dir=cache_dir)
    if review is not None:
        result.review_base_throughput = round(
            _review_days_to_throughput(review.median_review_days), 3
        )
        result.review_uncertainty = round(
            _review_iqr_to_uncertainty(review.iqr_review_days, review.median_review_days),
            3,
        )
        # Failure rate estimated from literature (not directly from API)
        result.review_failure_rate = 0.10  # conservative estimate
        result.sources_used.append("crossref")
        result.raw_review_metrics = review

    print()

    # 2. OpenAlex: Overall productivity
    productivity = fetch_publication_productivity(concept=subject, cache_dir=cache_dir)
    if productivity is not None:
        result.overall_productivity_change = round(productivity.change_rate, 2)
        result.sources_used.append("openalex")
        result.raw_productivity_metrics = productivity

    print()

    # 3. Semantic Scholar: Analysis stage
    complexity = fetch_analysis_complexity(cache_dir=cache_dir)
    if complexity is not None:
        # Higher empirical fraction → more data-driven → higher AI automatability
        # But tempered by the METR study showing complexity matters
        empirical_fraction = complexity["empirical_fraction"]
        # Map: 100% empirical → 0.7 ai_auto, 0% empirical → 0.3 ai_auto
        result.analysis_ai_automatable = round(
            0.3 + empirical_fraction * 0.4, 3
        )
        result.sources_used.append("semantic_scholar")

    return result


def print_api_calibration_report(
    result: Optional[APICalibrationResult] = None,
    cache_dir: str = DEFAULT_CACHE_DIR,
):
    """Print formatted report of API-based calibration."""
    if result is None:
        result = calibrate_from_api(cache_dir=cache_dir)

    print("\n" + "=" * 60)
    print("API CALIBRATION RESULTS")
    print("=" * 60)

    original = {
        "Review base_throughput": (0.6, result.review_base_throughput),
        "Review uncertainty": (0.2, result.review_uncertainty),
        "Review failure_rate": (0.1, result.review_failure_rate),
        "Analysis ai_automatable": (0.9, result.analysis_ai_automatable),
    }

    print(f"{'Parameter':<28} {'Original':>10} {'API-Based':>10} {'Source':<15}")
    print("-" * 65)
    for name, (orig, calibrated) in original.items():
        if calibrated is not None:
            delta = calibrated - orig
            source = "crossref" if "Review" in name else "semantic_scholar"
            print(f"{name:<28} {orig:>10.3f} {calibrated:>10.3f} ({delta:+.3f})  {source}")
        else:
            print(f"{name:<28} {orig:>10.3f} {'N/A':>10}  no data")

    if result.overall_productivity_change is not None:
        print(f"\nOverall LLM productivity change (OpenAlex): "
              f"{result.overall_productivity_change:+.1f}%")

    if result.raw_review_metrics is not None:
        rm = result.raw_review_metrics
        print(f"\nReview duration details ({rm.subject}):")
        print(f"  Median: {rm.median_review_days:.0f} days")
        print(f"  Mean: {rm.mean_review_days:.0f} days")
        print(f"  Std: {rm.std_review_days:.0f} days")
        print(f"  IQR: {rm.iqr_review_days:.0f} days")
        print(f"  Sample size: {rm.sample_size}")

    print(f"\nSources used: {', '.join(result.sources_used)}")


if __name__ == "__main__":
    result = calibrate_from_api()
    print_api_calibration_report(result)
