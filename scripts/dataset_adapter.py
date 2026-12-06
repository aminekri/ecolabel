"""Single schema adapter for EcoLabel raw datasets (old environmental CSV and new Artificial Analysis CSV).

Maps either:
  1. The organisers' environmental dataset (``data/raw/master_environmental_dataset.csv``), OR
  2. An updated Artificial Analysis cumulative scrape (e.g. ``data/raw/artificialanalysis_cumulative_*.csv``)
into the canonical schema expected by ``notebooks/02_build_tables.ipynb``.

Rules enforced here:
- Always read CSVs as UTF-8.
- Look up non-ASCII / awkward columns by substring (never retype ``τ²``).
- Never invent environmental factors: for raw Artificial Analysis scrapes without environmental
  columns, only rows whose provider maps to a host present in ``host_factors.json`` (derived from
  ``master_environmental_dataset.csv``) receive physical energy/CO2/water values via Jegham et al.
  Eq. 1-2. Other third-party API providers are excluded from footprint calculations.
- Backward-compatible: applying this adapter to ``master_environmental_dataset.csv`` reproduces
  ``data/derived/*.json`` identically.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

# Canonical output token counts per length bucket (CLAUDE.md §3)
LENGTHS = ["Short", "Medium", "Long"]
OUT_TOKENS = {"Short": 300, "Medium": 1000, "Long": 1500}

# Old CSV ID columns kept as strings in clean()
OLD_ID_COLS = ["Model", "API ID", "Company", "Size", "Hardware", "Host", "ContextWindow", "length"]

# Provider -> verified Host (from master_environmental_dataset.csv / host_factors.json)
# Third-party hosts without verified PUE/CIF/WUE/hardware factors are intentionally omitted.
PROVIDER_TO_HOST = {
    "OpenAI": "Azure",
    "Microsoft Azure": "Azure",
    "Anthropic": "Anthropic",
    "Google": "Google",
    "Google Vertex": "Google",
    "Google (AI Studio)": "Google",
    "Amazon Bedrock": "AWS",
    "DeepSeek": "DeepSeek",
    "xAI": "xAI",
    "SpaceXAI": "xAI",
}

# Primary (first-party) provider preference when a model is listed under multiple known hosts
PRIMARY_PROVIDER_PRIORITY = {
    "OpenAI": 0,
    "Anthropic": 0,
    "Google": 0,
    "DeepSeek": 0,
    "xAI": 0,
    "SpaceXAI": 0,
    "Google (AI Studio)": 1,
    "Google Vertex": 2,
    "Microsoft Azure": 3,
    "Amazon Bedrock": 4,
}

# Model-name parser vocabularies (extended for 2026 models, backward-compatible with v2)
OLD_LEVELS = ["minimal", "low", "medium", "high"]
ALL_LEVELS = ["non-reasoning", "minimal", "low", "medium", "high", "xhigh", "max"]
LEVEL_ALIASES = {
    "non-reasoning": "non-reasoning",
    "minimal": "minimal",
    "low": "low",
    "medium": "medium",
    "high": "high",
    "xhigh": "xhigh",
    "max": "max",
}
HOST_TAGS = {"DeepSeek", "Azure", "AWS", "Vertex", "AI Studio", "AI_Studio"}
MONTH_TAGS = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
              "January", "February", "March", "April", "June", "July", "August", "September", "October", "November", "December"}
QUANT_TAGS = {"FP8", "FP4", "NVFP4", "BF16", "FP16", "INT8", "INT4", "Q4", "Q8"}
TIER_TAGS = {"FAST", "Fast", "Ultrafast", "Flex", "ULTRA", "ULTRA CHAT", "Turbo", "Base", "Preview", "Chat", "Adaptive"}
VARIANT_TAGS = {"Vision", "ChatGPT"}
REASONING_NAMES = re.compile(r"\b(o1|o3|o4)(-mini|-pro)?\b|\bR1\b|Thinking|Reasoning|Speciale", re.I)
MONTH_YEAR_RE = re.compile(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|January|February|March|April|June|July|August|September|October|November|December)(\s+20\d{2})?$", re.I)


def find_col_by_substring(columns: list[str], *substrings: str) -> str | None:
    """Return the first column name containing any of the given substrings (case-sensitive)."""
    for sub in substrings:
        for c in columns:
            if sub in c:
                return c
    return None


def find_all_cols_by_substring(columns: list[str], *substrings: str) -> list[str]:
    """Return all column names containing any of the given substrings, preserving order."""
    out: list[str] = []
    for sub in substrings:
        for c in columns:
            if sub in c and c not in out:
                out.append(c)
    return out


def parse_model_name(name: str, strict_old: bool = False) -> dict[str, Any]:
    """Parse parenthetical and bracket tags from a model name without hand-picked model lists.

    When ``strict_old=True``, reproduces notebook 02 v2's exact behavior on the 82 old models.
    When ``strict_old=False``, also recognizes 2026 reasoning levels (``non-reasoning``, ``xhigh``,
    ``max``, ``<level> with fallback``), quantization tags, speed/tier tags, and month-year dates.
    """
    tags = re.findall(r"\(([^)]*)\)", name)
    brackets = re.findall(r"\[([^\]]*)\]", name)

    if strict_old:
        level = next((t for t in tags if t in OLD_LEVELS), None)
        host_tag = next((t for t in tags if t in HOST_TAGS), None)
        version_tag = next((t for t in tags if t in {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}), None)
        variant_tag = next((t for t in tags if t in VARIANT_TAGS), None)
        unknown = [t for t in tags if t not in OLD_LEVELS and t not in HOST_TAGS
                   and t not in {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}
                   and t not in VARIANT_TAGS]
        family = re.sub(r"\s*\((minimal|low|medium|high)\)", "", name)
        family = re.sub(r"\s*\[[^\]]*\]", "", family).strip()
        named_reasoning = bool(REASONING_NAMES.search(name)) or (level is not None and level != "minimal")
        return dict(
            model=name, family=family, reasoning_level=level, host_tag=host_tag,
            version_tag=version_tag, variant_tag=variant_tag,
            context_tag=brackets[0] if brackets else None,
            named_reasoning=named_reasoning, unknown_tags=unknown,
        )

    level = None
    has_fallback = False
    host_tag = None
    version_tag = None
    variant_parts: list[str] = []
    quant_tag = None
    tier_tag = None
    unknown: list[str] = []

    for raw_tag in tags:
        # Split comma-separated compound tags like "(FP4, FAST)" or "(Daybreak Blue, max)"
        parts = [p.strip() for p in raw_tag.split(",") if p.strip()]
        for p in parts:
            pl = p.lower()
            m_fb = re.fullmatch(r"(non-reasoning|minimal|low|medium|high|xhigh|max)\s+with\s+fallback", pl)
            m_eff = re.fullmatch(r"(minimal|low|medium|high|xhigh|max)\s+effort", pl)
            if m_fb:
                level = m_fb.group(1)
                has_fallback = True
            elif pl == "with fallback":
                has_fallback = True
            elif m_eff:
                if level is None:
                    level = m_eff.group(1)
                variant_parts.append(p)
            elif pl in LEVEL_ALIASES:
                level = LEVEL_ALIASES[pl]
            elif p in HOST_TAGS:
                host_tag = p
            elif MONTH_YEAR_RE.match(p):
                version_tag = p
            elif p in QUANT_TAGS:
                quant_tag = p
            elif p in TIER_TAGS:
                tier_tag = p
            elif p in VARIANT_TAGS:
                variant_parts.append(p)
            elif pl == "reasoning":
                # Explicit "(Reasoning)" tag without a level
                variant_parts.append("Reasoning")
            else:
                unknown.append(p)

    # Also detect trailing unparenthesized host markers like "Gemini 4 Argon (high) AI Studio"
    if host_tag is None:
        for ht in ("AI Studio", "AI_Studio", "Vertex"):
            if re.search(rf"\b{re.escape(ht)}\b", name):
                host_tag = ht
                break

    # Strip reasoning-level parens, fallback parens, and context brackets to get the model family
    family = re.sub(
        r"\s*\((?:non-reasoning|minimal|low|medium|high|xhigh|max)(?:\s+with\s+fallback)?\)",
        "", name, flags=re.I,
    )
    family = re.sub(r"\s*\[[^\]]*\]", "", family).strip()

    # Non-reasoning tag explicitly overrides Reasoning in the name
    is_explicit_non_reasoning = (level in ("non-reasoning", "minimal"))
    named_reasoning = (
        (bool(REASONING_NAMES.search(name)) and not is_explicit_non_reasoning)
        or (level is not None and level not in ("non-reasoning", "minimal"))
    )
    variant_tag = ", ".join(variant_parts) if variant_parts else None
    return dict(
        model=name,
        family=family,
        reasoning_level=level,
        has_fallback=has_fallback,
        host_tag=host_tag,
        version_tag=version_tag,
        variant_tag=variant_tag,
        quant_tag=quant_tag,
        tier_tag=tier_tag,
        context_tag=brackets[0] if brackets else None,
        named_reasoning=named_reasoning,
        unknown_tags=unknown,
    )


def detect_schema(csv_path: Path) -> str:
    """Inspect CSV header only and return ``'old_env'`` or ``'new_aa'``."""
    cols = pd.read_csv(csv_path, nrows=0, encoding="utf-8").columns.tolist()
    if "Mean Combined Energy (Wh)" in cols and "SnapshotDate" in cols:
        return "old_env"
    if "date" in cols and "query_size" in cols and "Model" in cols:
        return "new_aa"
    raise ValueError(f"Unrecognized CSV schema in {csv_path.name}: {cols[:10]}")


def _clean_numeric_series(s: pd.Series) -> pd.Series:
    if s.dtype == object or str(s.dtype) in ("str", "string"):
        cleaned = (
            s.astype("string")
            .str.strip()
            .replace({"--": pd.NA, "": pd.NA})
            .str.replace("%", "", regex=False)
            .str.replace(",", "", regex=False)
            .str.replace("$", "", regex=False)
            .str.replace("\u2212", "-", regex=False)
        )
        return pd.to_numeric(cleaned, errors="coerce").astype("float64")
    return pd.to_numeric(s, errors="coerce").astype("float64")


def _coalesce_numeric(df: pd.DataFrame, col_names: list[str]) -> pd.Series:
    out = pd.Series(np.nan, index=df.index, dtype="float64")
    for c in col_names:
        if c in df.columns:
            out = out.fillna(_clean_numeric_series(df[c]))
    return out


def _coalesce_string(df: pd.DataFrame, col_names: list[str]) -> pd.Series:
    out = pd.Series(pd.NA, index=df.index, dtype="string")
    for c in col_names:
        if c in df.columns:
            s = df[c].astype("string").str.strip().replace({"--": pd.NA, "": pd.NA})
            out = out.fillna(s)
    return out


def infer_company_from_model(model: str, provider: str | None) -> str:
    """Infer model creator company from model name (fallback: API provider)."""
    ml = model.lower()
    if ml.startswith(("gpt", "o1", "o3", "o4", "chatgpt")):
        return "OpenAI"
    if ml.startswith("claude"):
        return "Anthropic"
    if ml.startswith(("gemini", "gemma")):
        return "Google"
    if ml.startswith("deepseek"):
        return "DeepSeek"
    if ml.startswith("grok"):
        return "xAI"
    if ml.startswith("llama"):
        return "Meta"
    if ml.startswith(("mistral", "mixtral", "magistral", "ministral", "codestral", "devstral", "pixtral")):
        return "Mistral AI"
    if ml.startswith(("kimi", "moonshot")):
        return "Moonshot"
    if ml.startswith("qwen"):
        return "Alibaba"
    if ml.startswith(("nova", "titan")):
        return "Amazon"
    return str(provider or "Unknown")


def infer_size_from_old_convention(model: str, old_size_map: dict[str, str] | None = None) -> str:
    """Infer hardware server Size tier strictly following master_environmental_dataset.csv conventions.

    - Exact match in old dataset preserves its documented Size.
    - Parameter counts in name (if explicit): <= 4B -> Nano, <= 14B -> Micro, <= 35B -> Small,
      <= 75B -> Medium, > 75B -> Large.
    - Otherwise matches old dataset naming: ``nano`` / ``small`` / ``flash-lite`` -> Small;
      ``mini`` -> Medium; flagship/default -> Large.
    """
    if old_size_map and model in old_size_map:
        return old_size_map[model]
    ml = model.lower()
    m_b = re.search(r"\b(\d+(?:\.\d+)?)b\b", ml)
    if m_b:
        params = float(m_b.group(1))
        if params <= 4:
            return "Nano"
        if params <= 14:
            return "Micro"
        if params <= 35:
            return "Small"
        if params <= 75:
            return "Medium"
        return "Large"
    if re.search(r"\bnano\b|\bflash-lite\b|\bsmall\b", ml):
        return "Small"
    if re.search(r"\bmini\b", ml):
        return "Medium"
    return "Large"


def load_old_env_csv(csv_path: Path) -> pd.DataFrame:
    """Load ``master_environmental_dataset.csv`` identically to notebook 02's ``clean()``."""
    raw = pd.read_csv(csv_path, low_memory=False, encoding="utf-8")
    df = raw.copy()
    df["SnapshotDate"] = pd.to_datetime(df["SnapshotDate"], format="%m/%d/%Y")
    for c in df.columns:
        if c in OLD_ID_COLS or c == "SnapshotDate":
            continue
        if df[c].dtype == object or str(df[c].dtype) in ("str", "string"):
            s = (
                df[c].astype("string").str.strip()
                .replace({"--": pd.NA, "": pd.NA})
                .str.replace("%", "", regex=False)
                .str.replace(",", "", regex=False)
                .str.replace("\u2212", "-", regex=False)
            )
            df[c] = pd.to_numeric(s, errors="coerce")
    df = df.dropna(subset=["Mean Combined Energy (Wh)"])
    return df


def _footprint_arrays(seconds: np.ndarray, hosts_arr: np.ndarray, sizes_arr: np.ndarray,
                      host_factors: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized Jegham et al. Eq. 1-2 using verified host_factors.json parameters."""
    hosts_meta = host_factors["hosts"]
    power_meta = host_factors["power"]
    n = len(seconds)
    e_wh = np.full(n, np.nan, dtype="float64")
    co2_g = np.full(n, np.nan, dtype="float64")
    water_ml = np.full(n, np.nan, dtype="float64")

    for i in range(n):
        sec = seconds[i]
        h_name = hosts_arr[i]
        sz = sizes_arr[i]
        if not np.isfinite(sec) or sec <= 0 or h_name not in hosts_meta:
            continue
        h = hosts_meta[h_name]
        key = f"{h['hardware']}|{sz}"
        if key not in power_meta:
            key = f"{h['hardware']}|Large"
        p = power_meta[key]
        u_mid = (p["u_min"] + p["u_max"]) / 2.0
        kw = (p["gpu_kw"] * u_mid + p["non_kw"] * p["u_non"]) * h["pue"]
        en = sec / 3600.0 * kw * 1000.0
        e_wh[i] = en
        co2_g[i] = en * h["cif"]
        water_ml[i] = en / h["pue"] * h["wue_site"] + en * h["wue_source"]
    return e_wh, co2_g, water_ml


def load_new_aa_csv(
    csv_path: Path,
    host_factors_path: Path = ROOT / "data" / "derived_prev" / "host_factors.json",
    old_csv_path: Path | None = ROOT / "data" / "raw" / "master_environmental_dataset.csv",
    expand_lengths: bool = True,
) -> pd.DataFrame:
    """Adapt an Artificial Analysis cumulative CSV into canonical notebook-02 columns.

    - Coalesces all 4 Artificial Analysis schema eras into canonical column names (lookup by
      substring for non-ASCII columns like ``Bench Telecom`` and ``Banking``).
    - Keeps only rows whose ``API Provider`` maps to one of the 6 hosts with verified physical
      factors in ``host_factors.json`` (never invents host factors for third-party providers).
    - Deduplicates multi-provider listings per ``(SnapshotDate, Model, query_size)`` by preferring
      the first-party provider (e.g. ``OpenAI`` over ``Microsoft Azure``, ``Anthropic`` over
      ``Amazon Bedrock``) among rows with valid latency.
    - Computes physical ``Mean Combined Energy (Wh)``, ``Mean Combined Carbon (gCO2e)``, and
      ``Mean Combined Water (Site & Source, mL)`` via Jegham et al. Eq. 1-2.
    - When ``expand_lengths=True``, projects each daily ``(Model, SnapshotDate)`` latency snapshot
      onto ``Short`` (300 out tokens), ``Medium`` (1,000), and ``Long`` (1,500) using actual
      ``medium`` rows where present (Era 1) and ``long`` rows otherwise, so notebook 02's
      per-length tables and grade quintiles work consistently.
    """
    raw = pd.read_csv(csv_path, low_memory=False, encoding="utf-8")
    cols = list(raw.columns)
    host_factors = json.loads(host_factors_path.read_text(encoding="utf-8"))

    old_size_map: dict[str, str] = {}
    if old_csv_path is not None and old_csv_path.exists():
        old_meta = pd.read_csv(old_csv_path, usecols=["Model", "Size"], encoding="utf-8")
        old_size_map = old_meta.groupby("Model")["Size"].agg(lambda s: s.mode().iloc[0]).to_dict()

    out = pd.DataFrame(index=raw.index)
    out["SnapshotDate"] = pd.to_datetime(raw["date"])
    out["Model"] = raw["Model"].astype("string").str.strip()
    out["query_size_raw"] = raw["query_size"].astype("string").str.strip().str.lower()
    out["API Provider"] = _coalesce_string(raw, ["API Provider", "APIProvider"])
    out["API ID"] = _coalesce_string(raw, ["API ID", "APIID"])
    out["ContextWindow"] = _coalesce_string(raw, ["Context Window", "ContextWindow"])
    out["Host"] = out["API Provider"].map(PROVIDER_TO_HOST)

    # Drop providers with no verified environmental host factors
    out = out[out["Host"].notna()].copy()
    r = raw.loc[out.index]

    out["Company"] = [infer_company_from_model(m, p) for m, p in zip(out["Model"], out["API Provider"])]
    out["Hardware"] = out["Host"].map(lambda h: host_factors["hosts"][h]["hardware"])
    out["Size"] = [infer_size_from_old_convention(m, old_size_map) for m in out["Model"]]
    for field, col in [("pue", "PUE"), ("cif", "CIF"), ("wue_site", "WUE (Site)"), ("wue_source", "WUE (Source)")]:
        out[col] = out["Host"].map(lambda h: host_factors["hosts"][h][field])

    # Coalesce latency columns across Eras 1-4
    out["First AnswerToken (s)"] = _coalesce_numeric(r, ["First AnswerToken (s)", "FirstAnswerToken (s)", "FirstToken (s)"])
    out["MedianTokens/s"] = _coalesce_numeric(r, ["MedianTokens/s", "Averagetok/s"])
    out["P5Tokens/s"] = _coalesce_numeric(r, ["P5Tokens/s"])
    out["P25Tokens/s"] = _coalesce_numeric(r, ["P25Tokens/s"])
    out["P75Tokens/s"] = _coalesce_numeric(r, ["P75Tokens/s"])
    out["P95Tokens/s"] = _coalesce_numeric(r, ["P95Tokens/s"])
    out["MedianFirst Chunk (s)"] = _coalesce_numeric(r, ["MedianFirst Chunk (s)"])
    out["P5First Chunk (s)"] = _coalesce_numeric(r, ["P5First Chunk (s)"])
    out["P25First Chunk (s)"] = _coalesce_numeric(r, ["P25First Chunk (s)"])
    out["P75First Chunk (s)"] = _coalesce_numeric(r, ["P75First Chunk (s)"])
    out["P95First Chunk (s)"] = _coalesce_numeric(r, ["P95First Chunk (s)"])
    out["ReasoningTime (s)"] = _coalesce_numeric(r, ["ReasoningTime (s)"])
    out["TotalResponse (s)"] = _coalesce_numeric(r, ["TotalResponse (s)"])
    out["has_percentiles"] = out["P25First Chunk (s)"].notna() & out["P75Tokens/s"].notna()

    # Coalesce benchmarks (both legacy 10 + new 2026 suite, always looking up non-ASCII by substring)
    tau2_cols = find_all_cols_by_substring(cols, "Bench Telecom", "BenchTelecom")
    tau3_cols = find_all_cols_by_substring(cols, "Banking")

    bench_sources = {
        "Artificial Analysis Intelligence Index": ["Artificial Analysis Intelligence Index", "ArtificialAnalysisIntelligence Index"],
        # Legacy 10 canonical names (matching notebook 02)
        "LiveCodeBench (Coding)": ["LiveCodeBench", "LiveCodeBenchCoding"],
        "SciCode (Coding)": ["SciCode", "SciCodeCoding"],
        "Terminal-Bench Hard (Agentic Coding & Terminal Use)": ["Terminal-Bench Hard", "Terminal-BenchHard", "Terminal-Bench HardAgentic coding & terminal use"],
        "AIME 2025 (Competition Math)": ["AIME 2025", "AIME2025", "AIME 2025Competition math"],
        "GPQA Diamond (Scientific Reasoning)": ["GPQA Diamond", "GPQADiamond", "GPQA DiamondScientific reasoning"],
        "Humanity's Last Exam (Reasoning & Knowledge)": ["Humanity's Last Exam", "Humanity'sLastExam", "Humanity's Last ExamReasoning & knowledge"],
        "AA-OmniscienceAccuracy": ["AA-Omniscience Accuracy", "AA-OmniscienceAccuracy", "AA-Omniscience AccuracyKnowledge", "AA-Omniscience v1.1 AccuracyKnowledge"],
        "IFBench (Instruction Following)": ["IFBench", "IFBenchInstruction following"],
        "AA-LCR (Long Context Reasoning)": ["AA-LCR", "AA-LCR v1.1Long context reasoning"],
        # Non-ASCII τ²-Bench Telecom preserved under canonical substring name
        "tau2-Bench Telecom (Agentic Tool Use)": tau2_cols,
        # New 2026 Artificial Analysis benchmark columns (0-100 % scale)
        "HLE-Unified": ["HLE-DiamondReasoning & knowledge", "Humanity's Last Exam", "Humanity'sLastExam", "Humanity's Last ExamReasoning & knowledge"],
        "CritPt-Unified": ["CritPt v2 (Hard Subset)Physics reasoning", "CritPt", "CritPtPhysics reasoning"],
        "Terminal-Bench 4.0": ["Terminal-Bench 4.0", "Terminal-Bench v4.0", "Terminal-Bench 4.0Agentic coding & terminal use"],
        "Terminal-Bench-Unified": [
            "Terminal-Bench 4.0", "Terminal-Bench v4.0", "Terminal-Bench 4.0Agentic coding & terminal use",
            "Terminal-Bench 2.1", "Terminal-Bench v2.1", "Terminal-Benchv2.1", "Terminal-Bench 2.1Agentic coding & terminal use",
            "Terminal-Bench Hard", "Terminal-BenchHard", "Terminal-Bench HardAgentic coding & terminal use",
        ],
        "FrontierCode 2.0": [
            "FrontierCode 2.0Agentic software engineering in open-source repositories",
            "FrontierCode-AA 2.0Agentic software engineering in open-source repositories",
            "FrontierCode 1.1Agentic software engineering in open-source repositories",
        ],
        "AutomationBench-AA": ["AutomationBench-AA", "AutomationBench-AAAgentic SaaS workflows"],
        "Terminal-Bench-Science 0.1": ["Terminal-Bench-Science 0.1Agentic scientific research workflows in a terminal"],
        "GDP.pdf": ["GDP.pdfProfessional document reasoning, All-pass"],
        "tau3-Banking": tau3_cols,
    }
    for canon, src_cols in bench_sources.items():
        out[canon] = _coalesce_numeric(r, src_cols)

    # Require valid positive latency & speed
    out = out[out["First AnswerToken (s)"].notna() & out["MedianTokens/s"].notna() & (out["MedianTokens/s"] > 0)].copy()

    # Deduplicate (SnapshotDate, Model, query_size_raw) preferring the model's own first-party provider
    # (e.g. Anthropic for Claude*, OpenAI for GPT*, Google for Gemini*, DeepSeek for DeepSeek*, xAI/SpaceXAI for Grok*)
    def _prov_priority(company: str, provider: str) -> int:
        p = str(provider)
        c = str(company)
        if p == c or (c == "xAI" and p == "SpaceXAI"):
            return 0
        if c == "Google" and p in ("Google (AI Studio)", "Google Vertex"):
            return 1 if "AI Studio" in p else 2
        if c == "OpenAI" and p == "Microsoft Azure":
            return 1
        return 10 + PRIMARY_PROVIDER_PRIORITY.get(p, 99)

    out["_prio"] = [_prov_priority(c, p) for c, p in zip(out["Company"], out["API Provider"])]
    out = (
        out.sort_values(["SnapshotDate", "Model", "query_size_raw", "_prio"])
        .drop_duplicates(subset=["SnapshotDate", "Model", "query_size_raw"], keep="first")
        .drop(columns=["_prio"])
    )

    # Build Short / Medium / Long rows
    if expand_lengths:
        # Prefer actual 'medium' row for Medium when present (Era 1), else fall back to 'long'
        long_rows = out[out["query_size_raw"] == "long"].copy()
        med_rows = out[out["query_size_raw"] == "medium"].copy()
        med_keys = set(zip(med_rows["SnapshotDate"], med_rows["Model"]))
        long_for_med = long_rows[~pd.Series(list(zip(long_rows["SnapshotDate"], long_rows["Model"])), index=long_rows.index).isin(med_keys)]
        med_combined = pd.concat([med_rows, long_for_med], ignore_index=True)

        # For Short: prefer 'medium' where present (closest input size), else 'long'
        short_combined = med_combined.copy()
        short_combined["length"] = "Short"
        short_combined["Query Length"] = OUT_TOKENS["Short"]

        med_combined = med_combined.copy()
        med_combined["length"] = "Medium"
        med_combined["Query Length"] = OUT_TOKENS["Medium"]

        # For Long: prefer 'long', else 'medium' (e.g. GPT-4 only had medium in Era 1)
        long_keys = set(zip(long_rows["SnapshotDate"], long_rows["Model"]))
        med_for_long = med_rows[~pd.Series(list(zip(med_rows["SnapshotDate"], med_rows["Model"])), index=med_rows.index).isin(long_keys)]
        long_combined = pd.concat([long_rows, med_for_long], ignore_index=True)
        long_combined["length"] = "Long"
        long_combined["Query Length"] = OUT_TOKENS["Long"]

        df = pd.concat([short_combined, med_combined, long_combined], ignore_index=True)
    else:
        qmap = {"medium": ("Medium", 1000), "long": ("Long", 1500), "extra_long": ("Extra Long", 2000)}
        df = out[out["query_size_raw"].isin(qmap)].copy()
        df["length"] = df["query_size_raw"].map(lambda q: qmap[q][0])
        df["Query Length"] = df["query_size_raw"].map(lambda q: qmap[q][1])

    # Compute expected seconds: 5-percentile average when percentiles exist, else point TTFT + out/tok_s
    pct_pairs = [
        ("P5First Chunk (s)", "P95Tokens/s"),
        ("P25First Chunk (s)", "P75Tokens/s"),
        ("MedianFirst Chunk (s)", "MedianTokens/s"),
        ("P75First Chunk (s)", "P25Tokens/s"),
        ("P95First Chunk (s)", "P5Tokens/s"),
    ]
    point_sec = df["First AnswerToken (s)"].to_numpy(dtype="float64") + df["Query Length"].to_numpy(dtype="float64") / df["MedianTokens/s"].to_numpy(dtype="float64")
    pct_sec = np.zeros(len(df), dtype="float64")
    for a, b in pct_pairs:
        pct_sec += df[a].to_numpy(dtype="float64") + df["Query Length"].to_numpy(dtype="float64") / df[b].to_numpy(dtype="float64")
    pct_sec /= len(pct_pairs)
    has_pct = df["has_percentiles"].to_numpy(dtype=bool) & np.isfinite(pct_sec)
    exp_sec = np.where(has_pct, pct_sec, point_sec)
    df["expected_seconds_computed"] = exp_sec

    e_wh, co2_g, water_ml = _footprint_arrays(
        exp_sec,
        df["Host"].to_numpy(),
        df["Size"].to_numpy(),
        host_factors,
    )
    df["Mean Combined Energy (Wh)"] = e_wh
    df["Mean Combined Carbon (gCO2e)"] = co2_g
    df["Mean Combined Water (Site & Source, mL)"] = water_ml
    df = df.dropna(subset=["Mean Combined Energy (Wh)"]).reset_index(drop=True)
    return df


def load_canonical(
    csv_path: Path,
    host_factors_path: Path = ROOT / "data" / "derived_prev" / "host_factors.json",
    old_csv_path: Path | None = ROOT / "data" / "raw" / "master_environmental_dataset.csv",
    expand_lengths: bool = True,
) -> tuple[str, pd.DataFrame]:
    """Auto-detect schema and return ``(schema_kind, canonical_df)``."""
    kind = detect_schema(csv_path)
    if kind == "old_env":
        return kind, load_old_env_csv(csv_path)
    return kind, load_new_aa_csv(csv_path, host_factors_path=host_factors_path, old_csv_path=old_csv_path, expand_lengths=expand_lengths)
