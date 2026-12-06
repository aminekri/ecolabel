"""T19: build the WildChat sample used to train and test the two prompt models (task classifier and answer-length model).

    python scripts/get_wildchat.py                      20,000 rows, of which 1,800 are marked to_label
    python scripts/get_wildchat.py --rows 2000 --label 200 --groups-per-shard 1      a small trial run

Source: ``allenai/WildChat-1M`` on Hugging Face (about 838,000 real ChatGPT conversations, licence ODC-BY, see DATA_DISCLOSURE.md).
The 14 parquet shards are 3.3 GB in total and the script does NOT download them.  It reads only a few random row groups
(1,000 conversations each) of every shard, and only the columns it needs, through Hugging Face's file system (HTTP range
requests), so a default run transfers a few hundred MB and keeps nothing but the output files.

What is kept, for the FIRST turn of each conversation:  the user's prompt, and only the LENGTH of the assistant's answer.
    keep   language English or French, conversation not flagged toxic or redacted, first message from the user answered by the
           assistant, prompt of 1 to 6,000 words, non-empty answer, first occurrence of each distinct prompt
    drop   everything else.  The columns country, state, hashed_ip, header and the answer text are never read into the output.

Sampling is random but reproducible (``--seed``): ``--groups-per-shard`` row groups per shard, chosen at random, so the whole
2023-2024 period is covered; if that gives fewer rows than asked, more row groups are added.  The language mix is left
as it is in the data (no re-balancing), so French is a minority.

Output:  data/external/wildchat_sample.parquet        (git-ignored: re-create it with this script)
         data/external/wildchat_sample_info.json      (counts, committed: what was read, dropped and kept)
Columns: conversation_hash, shard, row_group, model, language, timestamp, prompt, prompt_words, prompt_chars,
         answer_chars, answer_words, answer_tokens_est, to_label

``answer_tokens_est`` = answer_chars / 4, the same rule of thumb as the engine (engine/measure.py CHARS_PER_TOKEN): the
dataset has no token counts, and an exact count would need a tokenizer dependency.  The length model works on its log, so a
constant factor does not change its ranking of prompts.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "allenai/WildChat-1M"
N_SHARDS = 14
LANGUAGES = ("English", "French")
MAX_PROMPT_WORDS = 6000  # CLAUDE.md 4.5: a longer input is the dataset's "Long" case and is handled by a rule, not learned
CHARS_PER_TOKEN = 4.0  # same convention as engine/measure.py
OUT = ROOT / "data" / "external" / "wildchat_sample.parquet"
INFO = ROOT / "data" / "external" / "wildchat_sample_info.json"

# only these leaf columns are read from the files
COLUMNS = [
    "conversation_hash", "model", "timestamp", "language", "toxic", "redacted",
    "conversation.list.element.content", "conversation.list.element.role",
]


def shard_path(i: int) -> str:
    return f"datasets/{REPO}/data/train-{i:05d}-of-{N_SHARDS:05d}.parquet"


def normalise(text: str) -> str:
    return " ".join(text.lower().split())


def cluster_key(text: str, n: int = 35) -> str:
    """First ``n`` letters / digits / spaces of the prompt, lower-cased: near-duplicates (one template used thousands of times,
    or one person's burst of similar prompts) share it.  ``wildchat_labels.csv`` stores its md5 as ``cluster_id``; the training
    notebook keeps few rows per cluster and never splits a cluster between train and test."""
    return "".join(c for c in " ".join(text.lower().split()) if c.isalnum() or c == " ")[:n]


def first_turn(conversation) -> tuple[str, str] | None:
    """(user prompt, assistant answer) of the first exchange, or None if the conversation does not start that way."""
    if not conversation or len(conversation) < 2:
        return None
    a, b = conversation[0], conversation[1]
    if a.get("role") != "user" or b.get("role") != "assistant":
        return None
    return (a.get("content") or ""), (b.get("content") or "")


def read_group(pf, row_group: int) -> list[dict]:
    table = pf.read_row_group(row_group, columns=COLUMNS)
    return table.to_pylist()


def build(rows: int, label: int, groups_per_shard: int, seed: int, shards: list[int], out=print) -> tuple[list[dict], dict]:
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    rng = random.Random(seed)
    fs = HfFileSystem()
    # open every shard's footer once and decide which row groups to read, in a fixed random order per shard
    plan: dict[int, list[int]] = {}
    handles = {}
    for i in shards:
        f = fs.open(shard_path(i), "rb")
        pf = pq.ParquetFile(f)
        order = list(range(pf.metadata.num_row_groups))
        rng.shuffle(order)
        plan[i], handles[i] = order, pf

    stats = Counter()
    seen: set[str] = set()
    kept: list[dict] = []
    taken = {i: 0 for i in shards}
    rounds = 0
    while True:
        progressed = False
        for i in shards:
            for _ in range(groups_per_shard if rounds == 0 else 1):
                if taken[i] >= len(plan[i]):
                    break
                g = plan[i][taken[i]]
                taken[i] += 1
                progressed = True
                for r in read_group(handles[i], g):
                    stats["rows_read"] += 1
                    if r["language"] not in LANGUAGES:
                        stats["dropped_language"] += 1
                        continue
                    if r["toxic"]:
                        stats["dropped_toxic"] += 1
                        continue
                    if r["redacted"]:
                        stats["dropped_redacted"] += 1
                        continue
                    ft = first_turn(r["conversation"])
                    if ft is None:
                        stats["dropped_not_user_assistant"] += 1
                        continue
                    prompt, answer = ft
                    prompt = prompt.strip()
                    if not prompt or not answer.strip():
                        stats["dropped_empty"] += 1
                        continue
                    words = len(prompt.split())
                    if words > MAX_PROMPT_WORDS:
                        stats["dropped_prompt_over_6000_words"] += 1
                        continue
                    key = normalise(prompt)
                    if key in seen:
                        stats["dropped_duplicate_prompt"] += 1
                        continue
                    seen.add(key)
                    ts = r["timestamp"]
                    kept.append({
                        "conversation_hash": r["conversation_hash"], "shard": i, "row_group": g, "model": r["model"],
                        "language": r["language"], "timestamp": ts.date().isoformat() if ts else None,
                        "prompt": prompt, "prompt_words": words, "prompt_chars": len(prompt),
                        "answer_chars": len(answer), "answer_words": len(answer.split()),
                        "answer_tokens_est": round(len(answer) / CHARS_PER_TOKEN, 1),
                    })
        out(f"  round {rounds}: {stats['rows_read']:,} rows read, {len(kept):,} kept")
        rounds += 1
        if len(kept) >= rows or not progressed:
            break
    stats["row_groups_read"] = sum(taken.values())
    stats["kept_before_sampling"] = len(kept)
    if len(kept) < rows:
        out(f"WARNING only {len(kept):,} rows available, fewer than the {rows:,} asked for")
    # random sample of the kept rows (deterministic), then the rows to label (a random subset of it)
    rng2 = random.Random(seed + 1)
    final = rng2.sample(kept, min(rows, len(kept)))
    final.sort(key=lambda r: (r["shard"], r["row_group"], r["conversation_hash"]))
    to_label = set(rng2.sample(range(len(final)), min(label, len(final))))
    for j, r in enumerate(final):
        r["to_label"] = j in to_label
    return final, dict(stats)


def summarise(final: list[dict], stats: dict, args) -> dict:
    import numpy as np

    tok = np.array([r["answer_tokens_est"] for r in final]) if final else np.array([0.0])
    return {
        "source": f"https://huggingface.co/datasets/{REPO}",
        "licence": "ODC-BY 1.0",
        "seed": args.seed,
        "groups_per_shard": args.groups_per_shard,
        "languages_kept": list(LANGUAGES),
        "max_prompt_words": MAX_PROMPT_WORDS,
        "answer_tokens_est_rule": f"answer_chars / {CHARS_PER_TOKEN:g}",
        "counts": stats,
        "rows": len(final),
        "to_label": sum(r["to_label"] for r in final),
        "by_language": dict(Counter(r["language"] for r in final)),
        "to_label_by_language": dict(Counter(r["language"] for r in final if r["to_label"])),
        "by_model": dict(Counter(r["model"] for r in final)),
        "by_shard": {str(k): v for k, v in sorted(Counter(r["shard"] for r in final).items())},
        "answer_tokens_est_quantiles": {q: round(float(np.quantile(tok, q / 100)), 1) for q in (5, 25, 50, 75, 95)},
        "prompt_words_median": float(np.median([r["prompt_words"] for r in final])) if final else None,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rows", type=int, default=20_000, help="rows to keep (default 20,000: the length model's training set)")
    ap.add_argument("--label", type=int, default=1_800, help="rows marked to_label, a random subset (default 1,800)")
    ap.add_argument("--groups-per-shard", type=int, default=4, help="random row groups (1,000 conversations each) read from every shard first")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--shards", type=int, nargs="+", default=list(range(N_SHARDS)), help="shard numbers to read (default: all 14)")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--info", type=Path, default=INFO)
    args = ap.parse_args(argv)
    if args.label > args.rows:
        ap.error("--label cannot exceed --rows")

    import pandas as pd

    print(f"reading random row groups of {len(args.shards)} shards of {REPO} (nothing is downloaded in full)")
    final, stats = build(args.rows, args.label, args.groups_per_shard, args.seed, args.shards)
    if not final:
        print("ERROR no rows kept")
        return 1
    df = pd.DataFrame(final)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.out, index=False)
    info = summarise(final, stats, args)
    args.info.write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out}: {len(df):,} rows "
          f"({info['to_label']:,} to label), {args.out.stat().st_size / 1e6:.1f} MB")
    print(f"languages {info['by_language']} · answer tokens (est.) quantiles {info['answer_tokens_est_quantiles']}")
    print(f"dropped: " + ", ".join(f"{k.removeprefix('dropped_')} {v:,}" for k, v in stats.items() if k.startswith("dropped_")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
