"""T19L: the 100-prompt spot-check of the task labels (P2 / P3 label blind, this script computes the agreement).

    python scripts/check_labels.py --make                       write data/external/wildchat_spotcheck_blank.csv
    python scripts/check_labels.py FILLED.csv [FILLED2.csv ...]   agreement of the filled sheet(s) with data/external/wildchat_labels.csv

How to run the check
  1. ``--make`` writes a sheet of 100 prompts (id, conversation_hash, language, prompt, your_label).  It does NOT contain
     Claude's labels, so the check is blind.  It needs data/external/wildchat_sample.parquet (``python scripts/get_wildchat.py``).
  2. P2 and P3 read data/external/LABELING_GUIDE.md, then fill ``your_label`` (a name such as factual_hard, or its letter:
     M C H S R U W O).  They may split the rows between them, or both fill all 100 (then pass both files: each is scored).
  3. Run this script on the filled sheet(s).  Target (TASKS.md T19L): at least 90 % agreement; if lower, refine the definitions
     in the guide and relabel the disagreeing classes.

The sheet is stratified by label (so the rare classes are looked at too) and has one prompt per near-duplicate cluster, because
17 % of the sample is one Midjourney template and plain random sampling would check the same prompt many times.  The overall
agreement of a stratified sheet is not the agreement over the whole set: the per-label table is the useful part, and the
script also prints the agreement weighted back to the distribution of distinct prompts.

The sheet holds prompt text (public WildChat prompts, ODC-BY) and is git-ignored.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "data" / "external"
LABELS = EXT / "wildchat_labels.csv"
SAMPLE = EXT / "wildchat_sample.parquet"
BLANK = EXT / "wildchat_spotcheck_blank.csv"

CLASSES = ["math", "code", "factual_hard", "factual_simple", "rewrite_translate", "summarize_extract", "writing_brainstorm", "other"]
LETTERS = dict(zip("MCHSRUWO", CLASSES))
# how many prompts of each label go into the sheet (100 in all)
QUOTA = {"writing_brainstorm": 20, "factual_simple": 15, "code": 15, "rewrite_translate": 12, "factual_hard": 12,
         "summarize_extract": 10, "math": 10, "other": 6}
TARGET = 0.90
HEAD, TAIL = 600, 200  # characters shown of a long prompt (Claude labelled from 200 + 70)


def normalise_label(raw: str) -> str | None:
    s = (raw or "").strip()
    if not s:
        return None
    if s.upper() in LETTERS and len(s) == 1:
        return LETTERS[s.upper()]
    s = s.lower().replace("-", "_").replace(" ", "_")
    return s if s in CLASSES else "?" + s


def read_labels() -> dict[str, dict]:
    with LABELS.open(encoding="utf-8", newline="") as f:
        return {r["conversation_hash"]: r for r in csv.DictReader(f)}


def shown(prompt: str) -> str:
    p = prompt.strip()
    return p if len(p) <= HEAD + TAIL + 40 else p[:HEAD] + "\n[... " + str(len(p) - HEAD - TAIL) + " characters left out ...]\n" + p[-TAIL:]


def make(out: Path, seed: int = 0) -> int:
    import pandas as pd

    if not SAMPLE.exists():
        print(f"ERROR {SAMPLE} is missing: run python scripts/get_wildchat.py first")
        return 1
    labels = read_labels()
    df = pd.read_parquet(SAMPLE)
    df = df[df.conversation_hash.isin(labels)].copy()
    df["label"] = df.conversation_hash.map(lambda h: labels[h]["label"])
    df["cluster_id"] = df.conversation_hash.map(lambda h: labels[h]["cluster_id"])
    rng = random.Random(seed)
    rows = []
    for label, n in QUOTA.items():
        pool = df[df.label == label].drop_duplicates("cluster_id")
        idx = list(pool.index)
        rng.shuffle(idx)
        rows += [df.loc[i] for i in idx[:n]]
    rng.shuffle(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:  # BOM so that Excel reads the accents
        w = csv.writer(f)
        w.writerow(["id", "conversation_hash", "language", "prompt", "your_label"])
        for n, r in enumerate(rows, 1):
            w.writerow([n, r.conversation_hash, r.language, shown(r.prompt), ""])
    print(f"wrote {out}: {len(rows)} prompts; fill the last column (names or letters {' '.join(LETTERS)}), see data/external/LABELING_GUIDE.md")
    return 0


def check(paths: list[Path], min_agreement: float = TARGET) -> int:
    labels = read_labels()
    pairs = []  # (hash, human, claude, prompt)
    for p in paths:
        with p.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                human = normalise_label(r.get("your_label", ""))
                if human is None:
                    continue
                h = r["conversation_hash"]
                if h not in labels:
                    print(f"ERROR {p.name}: id {r.get('id')} has an unknown conversation_hash")
                    return 1
                pairs.append((h, human, labels[h]["label"], r["prompt"]))
    bad = [x for x in pairs if x[1].startswith("?")]
    if bad:
        print("ERROR unknown labels:", sorted({x[1] for x in bad}), "- use one of", ", ".join(CLASSES), "or the letters", " ".join(LETTERS))
        return 1
    if not pairs:
        print("ERROR no filled rows found (column your_label is empty)")
        return 1

    n = len(pairs)
    agree = sum(h == c for _, h, c, _ in pairs)
    print(f"agreement: {agree}/{n} = {agree / n:.1%} on {len(set(x[0] for x in pairs))} distinct prompts")
    by = defaultdict(lambda: [0, 0])
    for _, h, c, _ in pairs:
        by[c][1] += 1
        by[c][0] += h == c
    print("\nper Claude label (agreement of the human with it):")
    for c in CLASSES:
        if c in by:
            a, t = by[c]
            print(f"  {c:20s} {a:3d}/{t:<3d} {a / t:6.1%}")
    # weighted back to the distribution of distinct prompts over the whole labelled set
    weights = Counter(r["label"] for r in {r["cluster_id"]: r for r in labels.values()}.values())
    w_total = sum(weights[c] for c in by)
    weighted = sum(weights[c] * by[c][0] / by[c][1] for c in by) / w_total
    print(f"\nweighted to the label mix of distinct prompts: {weighted:.1%}")
    conf = Counter((c, h) for _, h, c, _ in pairs if h != c)
    if conf:
        print("\nmost frequent disagreements (Claude -> human):")
        for (c, h), k in conf.most_common(8):
            print(f"  {c} -> {h}: {k}")
        print("\ndisagreements:")
        for hh, h, c, prompt in pairs:
            if h != c:
                print(f"  [{hh[:8]}] Claude {c} / human {h}: {' '.join(prompt.split())[:110]}")
    ok = agree / n >= min_agreement
    print(f"\n{'PASS' if ok else 'BELOW TARGET'}: {agree / n:.1%} vs the {min_agreement:.0%} target of T19L")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("sheets", nargs="*", type=Path, help="filled spot-check sheet(s)")
    ap.add_argument("--make", action="store_true", help="write the blank spot-check sheet")
    ap.add_argument("--out", type=Path, default=BLANK)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--min", type=float, default=TARGET, help="agreement needed to pass (default 0.90)")
    args = ap.parse_args(argv)
    if args.make:
        return make(args.out, args.seed)
    if not args.sheets:
        ap.error("give the filled sheet(s), or --make")
    return check(args.sheets, args.min)


if __name__ == "__main__":
    sys.exit(main())
