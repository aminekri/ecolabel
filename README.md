# EcoLabel — the Nutri-Score for AI prompts 🟢🟡🔴

A real-time A–E label for prompts on **chatgpt.com**: predicted while you type, tracked live while the answer is generated, measured after — with tips such as "Thinking isn't needed for translation: switch to Instant, −87 % CO₂, ~7× faster". Built for MindShift 3.0 (GDSC ENET'Com) on `master_environmental_dataset.csv`.

**🎥 Demo video:** https://drive.google.com/file/d/18f5dXHyyxVTsgtVrkzIeqkW-xnHgzJ_4/view?usp=sharing

> 🚧 Work in progress during the hackathon. The full README is task T53 in `TASKS.md`.

## What's here so far
- `notebooks/01_profiling.ipynb` — data profiling and cleaning checks
- `notebooks/02_build_tables.ipynb` — **v2 (audited)**: model-name parsing, validated footprint model, grade cut-offs, reference times, time split, thinking value by reasoning level, skill imputer, model grouping, greener-models finder, honest checks
- `data/derived/` — the tables the engine and extension load (rebuilt by notebook 02)
- `docs/figures/` — slide charts
- `docs/SPECIFICATION.md` — the audited project specification · `docs/PLAYBOOK.md` — the team plan
- `CLAUDE.md` + `TASKS.md` — build brief and prioritized backlog

## Reproduce the tables
1. `pip install -r requirements.txt`
2. Put `master_environmental_dataset.csv` in `data/raw/` (read as UTF-8)
3. Run `notebooks/02_build_tables.ipynb` top to bottom

Data & methodology: *How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference* (Jegham et al., arXiv:2505.09598). Licence: MIT.
