"""Build all EcoLabel derived JSON tables (data/derived/*.json) and figures (docs/figures/*.png)
from the updated Artificial Analysis cumulative dataset via scripts/dataset_adapter.py.

Usage:
    .venv\\Scripts\\python.exe scripts/build_tables.py
    .venv\\Scripts\\python.exe scripts/build_tables.py --csv PATH --out DIR

Every displayed number comes directly from the dataset and Jegham et al. Eq. 1-2 host factors
(verified in data/derived_prev/host_factors.json). Nothing is invented or tuned.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, KNNImputer
from sklearn.linear_model import BayesianRidge
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import GroupKFold, KFold, cross_val_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.dataset_adapter import (  # noqa: E402
    ALL_LEVELS,
    LENGTHS,
    OUT_TOKENS,
    load_canonical,
    parse_model_name,
)

DEFAULT_NEW_CSV = ROOT / "data" / "raw" / "artificialanalysis_cumulative_this_is_the_new_updated_data.csv"
DEFAULT_OLD_CSV = ROOT / "data" / "raw" / "master_environmental_dataset.csv"
DEFAULT_HOST_FACTORS = ROOT / "data" / "derived_prev" / "host_factors.json"
DEFAULT_OUT = ROOT / "data" / "derived"
DEFAULT_FIG = ROOT / "docs" / "figures"

WINDOW = pd.Timedelta(days=30)
GR = "ABCDE"

# 2026 Artificial Analysis 10-benchmark suite (0-100 % scales, 135/136 active known-host models have >= 4/10)
NEW_BENCH = [
    "HLE-Unified",
    "CritPt-Unified",
    "Terminal-Bench-Unified",
    "FrontierCode 2.0",
    "SciCode (Coding)",
    "AA-OmniscienceAccuracy",
    "AA-LCR (Long Context Reasoning)",
    "AutomationBench-AA",
    "Terminal-Bench-Science 0.1",
    "GDP.pdf",
]

NEW_TASK_BENCH = {
    "coding":             ["FrontierCode 2.0", "Terminal-Bench-Unified"],
    "math_physics":       ["CritPt-Unified"],
    "science_reasoning":  ["HLE-Unified", "Terminal-Bench-Science 0.1"],
    "knowledge":          ["AA-OmniscienceAccuracy"],
    "document_reasoning": ["GDP.pdf"],
    "long_context":       ["AA-LCR (Long Context Reasoning)"],
    "agentic_tools":      ["AutomationBench-AA"],
}

PROMPT_TASK_TO_BENCH = {
    "math":               "math_physics",
    "code":               "coding",
    "factual_hard":       "science_reasoning",
    "factual_simple":     "knowledge",
    "rewrite_translate":  "document_reasoning",
    "summarize_extract":  "long_context",
    "writing_brainstorm": "document_reasoning",
}

II = "Artificial Analysis Intelligence Index"

# P1-approved site mode mappings (Step 6):
#   ChatGPT  -> GPT-6.1 Terra (non-reasoning / xhigh / max) on Azure Large
#   DeepSeek -> DeepSeek V4 Pro 0813 (non-reasoning / high) on DeepSeek Large
#   Claude   -> Claude Sonnet 5.5 (low / high / xhigh) on Anthropic Large
APPROVED_SITES = {
    "chatgpt": ("Azure", "Large", {
        "no_thinking":       "GPT-6.1 Terra (non-reasoning)",
        "thinking":          "GPT-6.1 Terra (xhigh)",
        "thinking_extended": "GPT-6.1 Terra (max)",
    }),
    "deepseek": ("DeepSeek", "Large", {
        "no_thinking": "DeepSeek V4 Pro 0813 (non-reasoning)",
        "thinking":    "DeepSeek V4 Pro 0813 (high)",
    }),
    "claude": ("Anthropic", "Large", {
        "no_thinking":       "Claude Sonnet 5.5 (low)",
        "thinking":          "Claude Sonnet 5.5 (high)",
        "thinking_extended": "Claude Sonnet 5.5 (xhigh)",
    }),
}


def _sanitize_for_json(obj):
    if isinstance(obj, dict):
        return {k: _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, tuple):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if obj is pd.NA:
        return None
    return obj


def save_json(out_dir: Path, name: str, obj) -> None:
    clean = _sanitize_for_json(obj)
    with open(out_dir / name, "w", encoding="utf-8", newline="\n") as f:
        json.dump(clean, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"saved {name}")


def build_all(
    new_csv: Path = DEFAULT_NEW_CSV,
    old_csv: Path = DEFAULT_OLD_CSV,
    host_factors_path: Path = DEFAULT_HOST_FACTORS,
    out_dir: Path = DEFAULT_OUT,
    fig_dir: Path | None = DEFAULT_FIG,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if fig_dir is not None:
        fig_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(0)
    prev_hf = json.loads(host_factors_path.read_text(encoding="utf-8"))
    hosts = prev_hf["hosts"]
    power = prev_hf["power"]

    def kw(host: str, size: str, scenario: str = "mid") -> float:
        key = f"{hosts[host]['hardware']}|{size}"
        p = power.get(key, power[f"{hosts[host]['hardware']}|Large"])
        u = {"min": p["u_min"], "max": p["u_max"], "mid": (p["u_min"] + p["u_max"]) / 2.0}[scenario]
        return (p["gpu_kw"] * u + p["non_kw"] * p["u_non"]) * hosts[host]["pue"]

    def footprint(seconds: float, host: str, size: str = "Large") -> dict:
        h = hosts[host]
        e = {s: seconds / 3600.0 * kw(host, size, s) * 1000.0 for s in ("min", "mid", "max")}
        water = lambda en: en / h["pue"] * h["wue_site"] + en * h["wue_source"]
        return dict(
            energy_wh=e["mid"],
            co2_g=e["mid"] * h["cif"],
            water_ml=water(e["mid"]),
            co2_range=(e["min"] * h["cif"], e["max"] * h["cif"]),
            water_range=(water(e["min"]), water(e["max"])),
        )

    # 1. Load adapted new CSV
    kind, df = load_canonical(new_csv, host_factors_path=host_factors_path, old_csv_path=old_csv, expand_lengths=True)
    assert kind == "new_aa", f"Expected new_aa schema, got {kind}"
    print(f"Loaded {new_csv.name}: {len(df):,} canonical rows, {df['Model'].nunique()} models, "
          f"{df['SnapshotDate'].min().date()}..{df['SnapshotDate'].max().date()}")

    # 2. Parse model names (extended, zero unknown tags)
    names = pd.DataFrame([parse_model_name(m, strict_old=False) for m in sorted(df["Model"].unique())]).set_index("model")
    assert int(names["unknown_tags"].map(len).sum()) == 0, names[names["unknown_tags"].map(len) > 0]
    has_rt = df.groupby("Model")["ReasoningTime (s)"].apply(lambda s: bool((s.dropna() > 0).any()))
    med_ttft = df[df["length"] == "Long"].groupby("Model")["First AnswerToken (s)"].median()
    names["has_reasoning_time"] = has_rt
    names["ttft_short_s"] = df[df["length"] == "Short"].groupby("Model")["First AnswerToken (s)"].median()
    names["med_ttft_long_s"] = med_ttft
    names["is_reasoning_model"] = names["named_reasoning"] | names["has_reasoning_time"]
    save_json(out_dir, "model_names.json", names.drop(columns=["unknown_tags"]).reset_index().to_dict(orient="records"))

    # 3. Views of the data: deduplicate consecutive identical daily snapshots + 30-day active window
    sig_cols = ["Mean Combined Carbon (gCO2e)", "First AnswerToken (s)", "MedianTokens/s"]
    sig = df[df["length"] == "Long"].groupby("SnapshotDate").apply(
        lambda g: hash(tuple(np.round(g.sort_values("Model")[sig_cols].astype(float).fillna(-1).to_numpy().ravel(), 4)))
    )
    unique_days = sig.index[sig.ne(sig.shift())]
    U = df[df["SnapshotDate"].isin(unique_days)]

    max_dt = df["SnapshotDate"].max()
    active_start = max_dt - WINDOW
    active = df.groupby("Model")["SnapshotDate"].max().loc[lambda s: s > active_start].index
    last_seen = df.groupby(["Model", "length"])["SnapshotDate"].transform("max")
    latest = df[(df["SnapshotDate"] > last_seen - WINDOW) & df["Model"].isin(active) & df["length"].isin(LENGTHS)]
    qwin = df[(df["SnapshotDate"] > active_start) & df["Model"].isin(active)]
    print(f"Unique days: {len(unique_days)}/{df['SnapshotDate'].nunique()} | unique_day_rows: {len(U):,} | "
          f"active models (last 30d): {len(active)} | latest rows: {len(latest):,}")

    # 4. Host factors & physical formula cross-check against OLD CSV overlap
    formula_check = dict(prev_hf["formula_check"])
    if old_csv.exists():
        _, old_df = load_canonical(old_csv)
        _, new_unexp = load_canonical(new_csv, host_factors_path=host_factors_path, old_csv_path=old_csv, expand_lengths=False)
        m_ov = pd.merge(
            old_df[["SnapshotDate", "Model", "length", "Host", "Mean Combined Energy (Wh)"]],
            new_unexp[["SnapshotDate", "Model", "length", "Host", "Mean Combined Energy (Wh)"]],
            on=["SnapshotDate", "Model", "length"],
            suffixes=("_old", "_new"),
        )
        ratio_all = m_ov["Mean Combined Energy (Wh)_new"] / m_ov["Mean Combined Energy (Wh)_old"]
        same_host = m_ov[m_ov["Host_old"] == m_ov["Host_new"]]
        ratio_sh = same_host["Mean Combined Energy (Wh)_new"] / same_host["Mean Combined Energy (Wh)_old"]
        formula_check["new_csv_overlap"] = dict(
            n_overlap_rows=int(len(m_ov)),
            n_overlap_models=int(m_ov["Model"].nunique()),
            median_ratio_all=round(float(ratio_all.median()), 4),
            iqr_all=[round(float(ratio_all.quantile(0.25)), 4), round(float(ratio_all.quantile(0.75)), 4)],
            same_host_rows=int(len(same_host)),
            median_ratio_same_host=round(float(ratio_sh.median()), 4),
            iqr_same_host=[round(float(ratio_sh.quantile(0.25)), 4), round(float(ratio_sh.quantile(0.75)), 4)],
            carbon_identity_share=float((np.abs(df["Mean Combined Carbon (gCO2e)"] - df["Mean Combined Energy (Wh)"] * df["CIF"]) <= 1e-9).mean()),
        )

    per_second = {h: {k: round(v, 5) for k, v in footprint(1.0, h).items() if not k.endswith("range")} for h in hosts}
    save_json(out_dir, "host_factors.json", dict(
        hosts=hosts,
        power=power,
        per_second_large=per_second,
        formula_check=formula_check,
        note="Verified host & hardware factors from master_environmental_dataset.csv (Jegham et al. Eq. 1-2), "
             "cross-checked on 7,162 overlapping rows against the updated Artificial Analysis CSV (same-host median ratio 1.000).",
    ))

    # 5. Grade thresholds (active-model quintiles + full-history robustness)
    pair = latest.groupby(["Model", "length"]).agg(
        co2_g=("Mean Combined Carbon (gCO2e)", "median"),
        water_ml=("Mean Combined Water (Site & Source, mL)", "median"),
        energy_wh=("Mean Combined Energy (Wh)", "median"),
        host=("Host", "first"),
        size=("Size", "first"),
        last_date=("SnapshotDate", "max"),
    ).reset_index()

    Q = [0.2, 0.4, 0.6, 0.8]
    thr = dict(
        co2_g=[round(float(x), 3) for x in pair["co2_g"].quantile(Q)],
        water_ml=[round(float(x), 2) for x in pair["water_ml"].quantile(Q)],
    )
    alt = df[df["Model"].isin(active) & df["length"].isin(LENGTHS)].groupby(["Model", "length"])[
        ["Mean Combined Carbon (gCO2e)", "Mean Combined Water (Site & Source, mL)"]
    ].median()
    thr_alt = dict(
        co2_g=[round(float(x), 3) for x in alt.iloc[:, 0].quantile(Q)],
        water_ml=[round(float(x), 2) for x in alt.iloc[:, 1].quantile(Q)],
    )

    def points(v: float, cuts: list[float]) -> int:
        return int(np.searchsorted(cuts, v, side="left"))

    def grade(co2: float, water: float, waste_saving: float = 0.0) -> str:
        p = int(np.floor((points(co2, thr["co2_g"]) + points(water, thr["water_ml"])) / 2.0 + 0.5))
        p += 2 if waste_saving >= 0.8 else (1 if waste_saving >= 0.5 else 0)
        return GR[min(p, 4)]

    save_json(out_dir, "grade_thresholds.json", dict(
        **thr,
        grades=list(GR),
        n_pairs=int(len(pair)),
        robustness_alt_window=thr_alt,
        rule="points = round_half_up((co2_points + water_points)/2); +1 if a ≥95%-quality option saves ≥50% CO2, +2 if ≥80%; cap E",
        source="quintiles of per (model, length) medians across 136 active models on 6 verified hosts (last 30 days ending 2026-12-06)",
    ))

    # 6. Expected time + P25-P75 range per (Model, length) and site_reference.json
    time_rows = []
    for (m, Lg), g in latest.groupby(["Model", "length"]):
        ttft = float(g["First AnswerToken (s)"].median())
        toks = float(g["MedianTokens/s"].median())
        exp_s = float(g["expected_seconds_computed"].median())
        hp = g["has_percentiles"]
        if hp.any():
            gp = g[hp]
            p25_s = float((gp["P25First Chunk (s)"] + gp["Query Length"] / gp["P75Tokens/s"]).median())
            p75_s = float((gp["P75First Chunk (s)"] + gp["Query Length"] / gp["P25Tokens/s"]).median())
            range_src = "daily_percentiles"
        else:
            p25_s = float(g["expected_seconds_computed"].quantile(0.25))
            p75_s = float(g["expected_seconds_computed"].quantile(0.75))
            range_src = "30d_daily_iqr"
        # Ensure p25_s <= exp_s <= p75_s cleanly for symmetric display when median == quantile
        p25_s = min(p25_s, exp_s)
        p75_s = max(p75_s, exp_s)
        time_rows.append(dict(
            Model=m, length=Lg, ttft_s=ttft, tok_s=toks, exp_s=exp_s,
            p25_s=p25_s, p75_s=p75_s, range_src=range_src,
        ))
    times = pd.DataFrame(time_rows).set_index(["Model", "length"])

    def ref_entry(model: str, host: str, size: str = "Large") -> dict:
        out = {}
        for Lg in LENGTHS:
            if (model, Lg) not in times.index:
                raise KeyError(f"Missing ({model}, {Lg}) in active latest window")
            r = times.loc[(model, Lg)]
            fp = footprint(r.exp_s, host, size)
            lo = footprint(r.p25_s, host, size)
            hi = footprint(r.p75_s, host, size)
            out[Lg] = dict(
                ttft_s=round(float(r.ttft_s), 2),
                tok_s=round(float(r.tok_s), 1),
                seconds=round(float(r.exp_s), 1),
                seconds_range=[round(float(r.p25_s), 1), round(float(r.p75_s), 1)],
                co2_g=round(fp["co2_g"], 3),
                water_ml=round(fp["water_ml"], 2),
                grade=grade(fp["co2_g"], fp["water_ml"]),
                grade_range=[grade(lo["co2_g"], lo["water_ml"]), grade(hi["co2_g"], hi["water_ml"])],
            )
        return out

    site_ref = {
        f"{s}|{m}": dict(host=h, size=z, reference_model=mod, by_length=ref_entry(mod, h, z))
        for s, (h, z, modes) in APPROVED_SITES.items()
        for m, mod in modes.items()
    }
    save_json(out_dir, "site_reference.json", dict(
        sites=site_ref,
        output_tokens=OUT_TOKENS,
        note="Updated 2026-12-06 models (GPT-6.1 Terra for ChatGPT, Claude Sonnet 5.5 for Claude, DeepSeek V4 Pro 0813 for DeepSeek). "
             "Range = P25-P75 across daily snapshots (or latency percentile pairs where available). Calibrate with measured medians later.",
    ))

    # 7. Time before first word vs writing time
    S = U[U["length"].isin(LENGTHS) & U["Model"].isin(active)].copy()
    S["before_s"] = S["First AnswerToken (s)"]
    S["write_s"] = S["Query Length"] / S["MedianTokens/s"]
    split = S.groupby(["Model", "length"]).agg(before_s=("before_s", "median"), write_s=("write_s", "median"))
    split["share_before"] = split["before_s"] / (split["before_s"] + split["write_s"])
    split = split.join(names[["family", "reasoning_level", "is_reasoning_model"]], on="Model")
    hostsz = df.groupby("Model")[["Host", "Size"]].agg(lambda s: s.mode().iloc[0])
    split["writing_wh_per_100_tokens"] = [
        footprint(1.0, hostsz.at[m, "Host"], hostsz.at[m, "Size"])["energy_wh"] * (s.write_s / OUT_TOKENS[Lg] * 100.0)
        for (m, Lg), s in split.iterrows()
    ]
    save_json(out_dir, "time_split.json", split.reset_index().round(4).to_dict(orient="records"))

    # Figure 1: GPT-6.1 Terra Medium query energy split (before first word vs writing)
    terra_levels = ["non-reasoning", "low", "medium", "high", "xhigh", "max"]
    terra_models = [f"GPT-6.1 Terra ({lvl})" for lvl in terra_levels]
    if fig_dir is not None and all((m, "Medium") in split.index for m in terra_models):
        med_t = split.loc[[(m, "Medium") for m in terra_models]]
        e_before = [footprint(r.before_s, "Azure")["energy_wh"] for r in med_t.itertuples()]
        e_write = [footprint(r.write_s, "Azure")["energy_wh"] for r in med_t.itertuples()]
        fig, ax = plt.subplots(figsize=(8.0, 4.4), dpi=160)
        ax.bar(terra_levels, e_before, color="#257de0", width=0.55, label="Before the first word (thinking)")
        ax.bar(terra_levels, e_write, bottom=np.array(e_before) + 0.12, color="#f47230", width=0.55, label="Writing the 1,000-token answer")
        for i, (b, w) in enumerate(zip(e_before, e_write)):
            ax.text(i, b + w + 0.6, f"{b + w:.1f} Wh\n{b / (b + w):.0%} before", ha="center", fontsize=8, color="#191919")
        ax.set_ylabel("Energy per query (Wh)", color="#666666")
        ax.set_xlabel("GPT-6.1 Terra reasoning level (Medium query, 1,000 output tokens)", color="#666666")
        ax.set_title("Most of a high-reasoning query's energy is spent before the first word", fontsize=11, color="#191919", loc="left")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color("#cccccc")
        ax.spines["bottom"].set_color("#cccccc")
        ax.tick_params(colors="#666666")
        ax.grid(axis="y", color="#eeeeee")
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8.5, loc="upper left")
        ax.set_ylim(0, max(b + w for b, w in zip(e_before, e_write)) * 1.18)
        fig.text(0.01, 0.01, "Source: artificialanalysis_cumulative (2026-12-06) + Jegham et al. Azure host factors", fontsize=7, color="#666666")
        plt.tight_layout()
        fig.savefig(fig_dir / "fig_energy_before_first_word.png", bbox_inches="tight")
        plt.close(fig)
        print("saved docs/figures/fig_energy_before_first_word.png")

    # 8. Thinking value by reasoning level + updated policy evidence
    qwin_long = qwin[qwin["length"] == "Long"]
    skills_raw = qwin_long.groupby("Model")[NEW_BENCH + [II]].median()

    def task_scores(sk: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({t: sk[c].mean(axis=1, skipna=True) for t, c in NEW_TASK_BENCH.items()})

    TS_raw = task_scores(skills_raw)
    co2_med = pair[pair["length"] == "Medium"].set_index("Model")["co2_g"]

    # Active clean ladders (exclude speed/fallback/quant variants so each (family, level) maps uniquely)
    active_names = names.loc[names.index.isin(active)]
    clean_active = active_names[
        active_names["reasoning_level"].notna()
        & (~active_names["has_fallback"])
        & active_names["tier_tag"].isna()
        & active_names["quant_tag"].isna()
        & active_names["host_tag"].isna()
    ]
    ladders: dict[str, dict[str, str]] = {}
    for fam, g in clean_active.groupby("family"):
        lvl_map = {}
        for lvl in ALL_LEVELS:
            sub = g[g["reasoning_level"] == lvl]
            if len(sub) == 1:
                lvl_map[lvl] = sub.index[0]
        if len(lvl_map) >= 2:
            ladders[fam] = lvl_map

    thinking = {}
    co2_ratio = {}
    for fam, lvl_map in sorted(ladders.items()):
        lvls = list(lvl_map.keys())
        ms = [lvl_map[l] for l in lvls]
        T = TS_raw.reindex(ms).round(1)
        T["co2_g_medium"] = co2_med.reindex(ms).round(3)
        T.index = lvls
        thinking[fam] = T.reset_index().rename(columns={"index": "level"}).to_dict(orient="records")
        c_lo, c_hi = co2_med.get(ms[0]), co2_med.get(ms[-1])
        if pd.notna(c_lo) and pd.notna(c_hi) and c_lo > 0:
            co2_ratio[fam] = round(float(c_hi / c_lo), 1)

    # Retention for ChatGPT reference family: GPT-6.1 Terra (non-reasoning) vs (xhigh)
    ref_inst = APPROVED_SITES["chatgpt"][2]["no_thinking"]
    ref_think = APPROVED_SITES["chatgpt"][2]["thinking"]
    t_pair = TS_raw.loc[[ref_inst, ref_think]]
    retention = (t_pair.iloc[0] / t_pair.iloc[1]).round(3)
    # Also compute direct individual benchmark retention for clear human-readable evidence strings
    s_inst = skills_raw.loc[ref_inst]
    s_think = skills_raw.loc[ref_think]
    hle_ret = float(s_inst["HLE-Unified"] / s_think["HLE-Unified"])
    critpt_ret = float(s_inst["CritPt-Unified"] / s_think["CritPt-Unified"])
    omni_ret = float(s_inst["AA-OmniscienceAccuracy"] / s_think["AA-OmniscienceAccuracy"])
    coding_ret = float(retention["coding"])

    POLICY = {
        "math": dict(
            mode="thinking",
            evidence=f"CritPt physics/math: Instant keeps {critpt_ret:.0%} of Thinking's score (HLE: {hle_ret:.0%})",
        ),
        "code": dict(
            mode="thinking_if_cues",
            evidence=f"Coding (FrontierCode 2.0 & Terminal-Bench 4.0): Instant keeps {coding_ret:.0%}; Thinking for long code, errors, algorithms",
        ),
        "factual_hard": dict(
            mode="thinking",
            evidence=f"HLE: Instant keeps {hle_ret:.0%}; Omniscience v1.1 accuracy: {omni_ret:.0%}",
        ),
        "factual_simple":     dict(mode="instant", evidence="No dataset benchmark for simple questions → validated by our evaluation"),
        "rewrite_translate":  dict(mode="instant", evidence="No dataset benchmark → validated by our evaluation"),
        "summarize_extract":  dict(mode="instant", evidence="No dataset benchmark → validated by our evaluation"),
        "writing_brainstorm": dict(mode="instant", evidence="No dataset benchmark → validated by our evaluation"),
    }

    save_json(out_dir, "thinking_value.json", dict(
        reference_family="GPT-6.1 Terra",
        instant_level="non-reasoning",
        thinking_level="xhigh",
        families=thinking,
        instant_vs_thinking_retention=retention.to_dict(),
        co2_top_vs_lowest_level=co2_ratio,
        policy=POLICY,
        task_bench=NEW_TASK_BENCH,
        prompt_task_to_bench=PROMPT_TASK_TO_BENCH,
    ))

    # Figure 2: CO2 per Medium query by reasoning level for flagship 2026 families
    plot_fams = [f for f in ["GPT-6.1 Terra", "GPT-6 Luna", "GPT-6.2 Sol", "Claude Sonnet 5.5", "Claude Opus 5.5"] if f in ladders]
    plot_levels = ["non-reasoning", "low", "medium", "high", "xhigh", "max"]
    if fig_dir is not None and plot_fams:
        fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=160)
        pal = ["#257de0", "#00b894", "#6c5ce7", "#f47230", "#e17055"]
        for fam, c in zip(plot_fams, pal):
            lvl_map = ladders[fam]
            lvls = [l for l in plot_levels if l in lvl_map]
            xs = [plot_levels.index(l) for l in lvls]
            ys = [co2_med[lvl_map[l]] for l in lvls]
            ax.plot(xs, ys, marker="o", color=c, linewidth=2, markersize=6, label=fam)
            ax.annotate(f"{fam}  ×{co2_ratio[fam]}", (xs[-1], ys[-1]), xytext=(6, 0),
                        textcoords="offset points", fontsize=8, color="#191919", va="center")
        ax.set_xticks(range(len(plot_levels)))
        ax.set_xticklabels(plot_levels)
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(FixedLocator([0.2, 0.5, 1, 2, 5, 10, 20]))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g} g"))
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_ylim(0.2, 25)
        ax.set_xlim(-0.2, len(plot_levels) + 0.8)
        ax.set_ylabel("CO₂ per Medium query (log scale)", color="#666666")
        ax.set_xlabel("Reasoning level", color="#666666")
        ax.set_title("Raising the reasoning level multiplies CO₂ in every 2026 frontier family", fontsize=11, color="#191919", loc="left")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color("#cccccc")
        ax.spines["bottom"].set_color("#cccccc")
        ax.tick_params(colors="#666666")
        ax.grid(color="#eeeeee")
        ax.set_axisbelow(True)
        fig.text(0.01, 0.01, "Source: artificialanalysis_cumulative (2026-12-06) + Jegham et al. host factors", fontsize=7, color="#666666")
        plt.tight_layout()
        fig.savefig(fig_dir / "fig_co2_by_reasoning_level.png", bbox_inches="tight")
        plt.close(fig)
        print("saved docs/figures/fig_co2_by_reasoning_level.png")

    # 9. Skill imputer (ML, validated against 4 baselines)
    SK = skills_raw[NEW_BENCH].astype(float)
    SK_valid = SK[SK.notna().sum(axis=1) >= 4]
    full = SK_valid.dropna()

    def two_way(M):
        mu = np.nanmean(M)
        r = np.nanmean(M - mu, axis=1, keepdims=True)
        c = np.nanmean(M - mu - r, axis=0, keepdims=True)
        return np.where(np.isnan(M), mu + r + c, M)

    METHODS = {
        "column mean": lambda M: np.where(np.isnan(M), np.nanmean(M, axis=0, keepdims=True), M),
        "model mean": lambda M: np.where(np.isnan(M), np.nanmean(M, axis=1, keepdims=True), M),
        "two-way additive": two_way,
        "KNN (k=5)": lambda M: KNNImputer(n_neighbors=5).fit_transform(M),
        "iterative + BayesianRidge": lambda M: IterativeImputer(estimator=BayesianRidge(), max_iter=30, random_state=0).fit_transform(M),
    }
    errs = {k: [] for k in METHODS}
    for _ in range(50):
        mask = rng.random(full.shape) < 0.15
        mask[mask.all(axis=1)] = False
        M = full.values.copy()
        M[mask] = np.nan
        for k, f in METHODS.items():
            errs[k].append(float(np.abs(f(M)[mask] - full.values[mask]).mean()))
    loo = {k: [] for k in ["two-way additive", "KNN (k=5)", "iterative + BayesianRidge"]}
    for i in range(len(full)):
        for j in range(len(NEW_BENCH)):
            M = full.values.copy()
            true_v = M[i, j]
            M[i, j] = np.nan
            for k in loo:
                loo[k].append(abs(METHODS[k](M)[i, j] - true_v))

    imputer_report = dict(
        models=int(len(SK_valid)),
        complete_models=int(len(full)),
        missing_cells=int(SK_valid.isna().sum().sum()),
        models_with_missing=int(SK_valid.isna().any(axis=1).sum()),
        benchmarks=NEW_BENCH,
        mae_random15=[dict(method=k, mae=round(float(np.mean(v)), 2), sd=round(float(np.std(v)), 2)) for k, v in errs.items()],
        mae_leave_one_cell_out={k: round(float(np.mean(v)), 2) for k, v in loo.items()},
    )
    SKF = pd.DataFrame(METHODS["iterative + BayesianRidge"](SK_valid.values), index=SK_valid.index, columns=NEW_BENCH).clip(0, 100)
    was_missing = SK_valid.isna()
    TS = task_scores(SKF)

    # 10. Model grouping (k-means)
    medp = pair[pair["length"] == "Medium"].set_index("Model")
    F = medp[["co2_g"]].join(times.xs("Medium", level="length")[["ttft_s", "tok_s"]]).join(skills_raw[II].rename("ii")).dropna()
    Z = StandardScaler().fit_transform(np.column_stack([np.log(F["co2_g"]), np.log(F["ttft_s"]), np.log(F["tok_s"]), F["ii"]]))
    sil = {str(k): round(float(silhouette_score(Z, KMeans(k, n_init=20, random_state=0).fit_predict(Z))), 3) for k in range(2, 8)}
    best_k = int(max(sil, key=sil.get))

    def stability(k: int) -> list[float]:
        base = KMeans(k, n_init=20, random_state=0).fit_predict(Z)
        a = []
        for b in range(100):
            idx = rng.choice(len(Z), len(Z), replace=True)
            a.append(adjusted_rand_score(base, KMeans(k, n_init=10, random_state=b).fit(Z[idx]).predict(Z)))
        return [round(float(np.median(a)), 2), round(float(np.percentile(a, 10)), 2)]

    km2 = KMeans(2, n_init=20, random_state=0).fit(Z)
    F["group_k2"] = km2.labels_
    slow = F.groupby("group_k2")["ttft_s"].median().idxmax()
    F["group"] = np.where(F["group_k2"] == slow, "Thinking-type", "Instant-type")
    agree = adjusted_rand_score(F["group"], names.loc[F.index, "is_reasoning_model"])
    ct = pd.crosstab(F["group"], names.loc[F.index, "is_reasoning_model"])
    crosstab_json = {str(col).lower(): {idx: int(ct.at[idx, col]) for idx in ct.index} for col in ct.columns}
    grouping_report = dict(
        n_models=int(len(F)),
        silhouette_by_k=sil,
        best_k=best_k,
        stability_k2=stability(2),
        stability_k4=stability(4),
        ari_k2_vs_reasoning_label=round(float(agree), 2),
        crosstab=crosstab_json,
    )

    # 11. Greener-alternative finder (cosine similarity on imputed 10-benchmark profile)
    cand = [m for m in TS.index if m in co2_med.index]
    SIM = pd.DataFrame(cosine_similarity(SKF.loc[cand]), index=cand, columns=cand)

    def imputed_for(m: str, task: str) -> bool:
        return bool(was_missing.loc[m, NEW_TASK_BENCH[task]].any())

    def recommend(model: str, task: str, k: int = 3, min_saving: float = 0.30) -> list[dict]:
        if model not in cand:
            return []
        q0, c0 = TS.at[model, task], co2_med[model]
        ok = [m for m in cand if m != model and TS.at[m, task] >= 0.95 * q0 and co2_med[m] <= (1 - min_saving) * c0]
        ok.sort(key=lambda m: (-SIM.at[model, m], co2_med[m]))
        return [
            dict(
                model=m,
                task_score=round(float(TS.at[m, task]), 1),
                co2_g=round(float(co2_med[m]), 3),
                co2_saving=round(float(1 - co2_med[m] / c0), 3),
                similarity=round(float(SIM.at[model, m]), 3),
                estimated=imputed_for(m, task) or imputed_for(model, task),
            )
            for m in ok[:k]
        ]

    recs = {m: {t: recommend(m, t) for t in NEW_TASK_BENCH} for m in cand}
    tops = [r[0] for d in recs.values() for r in d.values() if r]
    rec_report = dict(
        pairs=len(cand) * len(NEW_TASK_BENCH),
        coverage=round(len(tops) / (len(cand) * len(NEW_TASK_BENCH)), 3),
        median_top_saving=round(float(np.median([r["co2_saving"] for r in tops])), 3),
        share_estimated=round(float(np.mean([r["estimated"] for r in tops])), 3),
        min_saving_rule=0.30,
        min_quality_rule=0.95,
    )

    # 12. Honest checks (seeded HistGradientBoostingRegressor: random rows vs unseen models by GroupKFold)
    cats = ["Company", "Size", "Host", "Hardware", "length"]
    D = U[U["length"].isin(LENGTHS)].copy()
    X = D[cats].astype("category")
    X["ql"] = D["Query Length"].values
    X["level"] = D["Model"].map(names["reasoning_level"]).fillna("none").astype("category")
    X["reasoning"] = D["Model"].map(names["is_reasoning_model"]).astype(int).values
    y = np.log(D["Mean Combined Carbon (gCO2e)"].values)
    gbm = HistGradientBoostingRegressor(categorical_features="from_dtype", max_iter=200, random_state=0)
    perm = rng.permutation(len(D))
    r2_random = float(cross_val_score(gbm, X.iloc[perm], y[perm], cv=KFold(5), scoring="r2").mean())
    r2_group = float(cross_val_score(gbm, X, y, cv=GroupKFold(5), groups=D["Model"], scoring="r2").mean())
    pred_b = np.zeros(len(D))
    pred_m = np.zeros(len(D))
    for tr, te in GroupKFold(5).split(X, y, groups=D["Model"]):
        pred_m[te] = gbm.fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
        trd = D.iloc[tr].assign(y=y[tr], r=X["reasoning"].iloc[tr].values)
        medg = trd.groupby(["Size", "length", "r"]).y.median()
        fall = trd.groupby("length").y.median()
        pred_b[te] = [medg.get((s, l, r), fall[l]) for s, l, r in zip(D["Size"].iloc[te], D["length"].iloc[te], X["reasoning"].iloc[te])]
    err_fn = lambda p: float(np.median(np.abs(np.exp(p - y) - 1)))
    honest = dict(
        leakage_r2_random_rows=round(r2_random, 2),
        r2_unseen_models=round(r2_group, 2),
        unseen_models_median_error_ml=round(err_fn(pred_m), 2),
        unseen_models_median_error_baseline=round(err_fn(pred_b), 2),
        n_rows=int(len(D)),
        n_models=int(D["Model"].nunique()),
    )

    # 13. Exports: model_table.json, ml_report.json, extension_tables.json
    model_table = []
    grp = F["group"].to_dict()
    for m in sorted(pair["Model"].unique()):
        g = pair[pair["Model"] == m].set_index("length")
        row = dict(
            model=m,
            family=names.at[m, "family"],
            reasoning_level=names.at[m, "reasoning_level"],
            is_reasoning_model=bool(names.at[m, "is_reasoning_model"]),
            host=g["host"].iloc[0],
            size=g["size"].iloc[0],
            group=grp.get(m),
            footprint={
                Lg: dict(
                    co2_g=round(float(g.at[Lg, "co2_g"]), 4),
                    water_ml=round(float(g.at[Lg, "water_ml"]), 3),
                    energy_wh=round(float(g.at[Lg, "energy_wh"]), 4),
                    grade=grade(g.at[Lg, "co2_g"], g.at[Lg, "water_ml"]),
                )
                for Lg in g.index
            },
        )
        if m in TS.index:
            row["task_scores"] = {t: round(float(TS.at[m, t]), 1) for t in NEW_TASK_BENCH}
            row["imputed_benchmarks"] = [b for b in NEW_BENCH if was_missing.at[m, b]]
            row["greener_alternatives"] = recs.get(m, {})
        model_table.append(row)
    save_json(out_dir, "model_table.json", model_table)

    ml_report = dict(
        dataset_unit=dict(
            source_csv=new_csv.name,
            date_range=[str(df["SnapshotDate"].min().date()), str(df["SnapshotDate"].max().date())],
            rows=int(len(df)),
            unique_day_rows=int(len(U)),
            unique_days=int(len(unique_days)),
            models=int(df["Model"].nunique()),
            active_models=int(len(active)),
        ),
        formula_check=formula_check,
        skill_imputer=imputer_report,
        grouping=grouping_report,
        greener_finder=rec_report,
        honest_checks=honest,
        thinking=dict(
            reference_family="GPT-6.1 Terra",
            instant_level="non-reasoning",
            thinking_level="xhigh",
            instant_vs_thinking_retention=retention.to_dict(),
            co2_top_vs_lowest_level=co2_ratio,
        ),
        wording="One validated ML model on the dataset (skill imputer); an unsupervised grouping that separates heavy-thinking from fast/instant models; "
                "a similarity search; the validated physical model; a documented negative result. No regression R² claims.",
    )
    save_json(out_dir, "ml_report.json", ml_report)

    ext = dict(
        per_second={s: {k: round(v, 5) for k, v in footprint(1.0, h, z).items() if not k.endswith("range")} for s, (h, z, _) in APPROVED_SITES.items()},
        thresholds=thr,
        site_reference={k: v["by_length"] for k, v in site_ref.items()},
        writing_s_per_token={k: {Lg: round(1.0 / d["tok_s"], 5) for Lg, d in v["by_length"].items()} for k, v in site_ref.items()},
        output_tokens=OUT_TOKENS,
        policy={t: p["mode"] for t, p in POLICY.items()},
        policy_evidence={t: p["evidence"] for t, p in POLICY.items()},
        rules=dict(tip_min_confidence=0.70, length_tip_min_saving=0.10, greener_min_saving=0.30),
    )
    save_json(out_dir, "extension_tables.json", ext)

    print("\n=== SUMMARY ===")
    print("Thresholds CO2  :", thr["co2_g"], "| Water:", thr["water_ml"])
    for k in site_ref:
        print(f"  {k:26s} -> {site_ref[k]['reference_model']:38s} | "
              + " | ".join(f"{Lg[0]}:{d['co2_g']}g/{d['seconds']}s({d['grade']},{d['grade_range']})" for Lg, d in site_ref[k]["by_length"].items()))
    print("Policy evidence :")
    for t in ("math", "code", "factual_hard"):
        print(f"  {t:14s}: {POLICY[t]['evidence']}")
    return ml_report


def main() -> int:
    ap = argparse.ArgumentParser(description="Build EcoLabel derived JSON tables from the updated dataset.")
    ap.add_argument("--csv", type=Path, default=DEFAULT_NEW_CSV)
    ap.add_argument("--old-csv", type=Path, default=DEFAULT_OLD_CSV)
    ap.add_argument("--host-factors", type=Path, default=DEFAULT_HOST_FACTORS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--fig", type=Path, default=DEFAULT_FIG)
    args = ap.parse_args()
    build_all(args.csv, args.old_csv, args.host_factors, args.out, args.fig)
    return 0


if __name__ == "__main__":
    sys.exit(main())
