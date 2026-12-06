# DATA_DISCLOSURE.md — what data EcoLabel uses

EcoLabel's **numbers** (footprint, grades, thresholds, savings) come only from the organisers' dataset and the paper's formula.
**Prompt datasets** are used only to train and test the two small prompt models in the extension
(task classifier and answer-length model). T53 (README) will complete this file; the rows below are what is in use now.
**What is inside the shipped `extension/model.json`:** the classifier is trained on the 1,800 WildChat prompts labelled in T19L
(minus the 400 held-out ones) and the length model on WildChat answer lengths. The public datasets below and our templates were
**tried and not kept**: the grouped cross-validation of notebook 03 scored the WildChat-only mix highest, so no Dolly / GSM8K / MATH / MBPP text is in the shipped model.

## 1. The organisers' dataset

| | |
|---|---|
| File | `data/raw/master_environmental_dataset.csv` (75 MB, **not committed**: given by the organisers for MindShift 3.0) |
| Origin | An export of *How Hungry is AI?* (Jegham et al., arXiv:2505.09598); latency and benchmark columns scraped daily from Artificial Analysis, energy / carbon / water computed by the paper's model |
| Use | Every derived table in `data/derived/` (`notebooks/02_build_tables.ipynb`), the physical model, the skill imputer, the model grouping and the greener-models finder |

## 2. Public datasets used for the prompt models

| Dataset | Source | Licence | Used for |
|---|---|---|---|
| **WildChat-1M** | `allenai/WildChat-1M` on Hugging Face (Zhao, Ren, Hessel, Cardie, Choi, Deng, *WildChat: 1M ChatGPT Interaction Logs in the Wild*, ICLR 2024, arXiv:2405.01470) | **ODC-BY 1.0** (attribution required; the dataset card lists this licence) | A random sample of 20,000 first-turn prompts with the **length** of ChatGPT's answer (length model), and 1,800 of them to be labelled with a task (T19L; classifier training and a held-out test) |
| Dolly-15k | `databricks/databricks-dolly-15k` | CC-BY-SA-3.0 | Tried in notebook 03 (categories mapped to labels); not in the shipped model |
| GSM8K | `openai/gsm8k` | MIT | Tried in notebook 03 (`math`); not in the shipped model |
| MATH | `EleutherAI/hendrycks_math` | MIT | Tried in notebook 03 (`math`, levels 4-5); not in the shipped model |
| MBPP | `google-research-datasets/mbpp` | CC-BY-4.0 | Tried in notebook 03 (`code`, all splits pooled); not in the shipped model |

### WildChat sample (T19)

* Built by `scripts/get_wildchat.py` (random row groups of the 14 parquet shards, read over HTTP; the shards are never downloaded in full). Counts and settings: `data/external/wildchat_sample_info.json`.
* **Kept** for the first turn of each conversation: the user's prompt and only the *length* of the assistant's answer. English and French; conversations not flagged toxic or redacted by the WildChat authors; prompts of at most 6,000 words; one row per distinct prompt.
* **Never kept:** the answer text, `country`, `state`, `hashed_ip`, request headers.
* `data/external/wildchat_sample.parquet` (prompt text) is **git-ignored**: it is re-created by running the script. What is committed from WildChat is the counts file and the task labels (T19L) keyed by `conversation_hash`.
* **Task labels (T19L):** 1,800 of the prompts are labelled by Claude Code with the guide in `data/external/LABELING_GUIDE.md`; `data/external/wildchat_labels.csv` (committed) holds only `conversation_hash`, language, label and a hashed near-duplicate cluster id, never the prompt text.
* **Near-duplicates:** one Midjourney "prompt generator" template is 3,460 of the 20,000 rows (17 %), and 30 % of the rows belong to clusters of 5 or more near-identical prompts. Training must keep few rows per cluster and split by cluster (`cluster_id`).
* WildChat's own anonymisation was relied upon, not repeated: a few prompts still contain email-like or phone-like strings, which is why the prompt text is not committed.
* **Limits:** the conversations are from April 2023 to April 2024 with `gpt-3.5-turbo` and `gpt-4` models, so answer lengths describe those models, not today's ChatGPT. Answer tokens are estimated as characters / 4 (no tokenizer dependency).

### Our own prompts (notebook 03)

* `data/derived/handmade_prompts.csv`: 900 template prompts written by us (tried as extra training data; not in the shipped model).
* `data/derived/french_test_prompts.csv`: 56 hand-written French prompts (8 per label), written by Claude Code. They are **test data only**: never used for training or for choosing settings. They are cleaner than real prompts, so they flatter the model; the report shows it still gets only 41 % of them right.
* `data/derived/prompt_models_report.json`: every number of the training run (selection grid, held-out 400, French, length model).

## 3. Privacy of EcoLabel itself

Prompt text never leaves the browser. Only a task label, timings and numbers are sent to the local engine (`localhost:8000`). The engine stores no prompt text.
