# EcoLabel — Team Playbook

**The Nutri-Score for AI prompts.**
MindShift 3.0 · GDSC ENET'Com · 24-hour Data Science & AI Hackathon · IIT Sfax · Dec 5–6, 2026

> **Read this first, all of you.** This document is everything we know: the rules, the data, the idea, the architecture, who does what, in which order, and how we pitch. If you're lost at any moment during the hackathon, come back here. If something isn't in here, ask the team lead (who works with Claude, our AI assistant; AI use is fully allowed in this hackathon).

---

## Table of contents

0. [The 2-minute version](#0-the-2-minute-version)
1. [The hackathon: what they want and how they score](#1-the-hackathon-what-they-want-and-how-they-score)
2. [The problem and what the data tells us](#2-the-problem-and-what-the-data-tells-us)
3. [Our idea: EcoLabel](#3-our-idea-ecolabel)
4. [How it works: architecture](#4-how-it-works-architecture)
5. [The core logic, explained](#5-the-core-logic-explained)
6. [Team roles and task split](#6-team-roles-and-task-split)
7. [The timeline](#7-the-timeline)
8. [Step-by-step build guide](#8-step-by-step-build-guide)
9. [Evaluation: proving it works](#9-evaluation-proving-it-works)
10. [Submission checklist](#10-submission-checklist)
11. [The pitch](#11-the-pitch)
12. [Q&A preparation](#12-qa-preparation)
13. [Business side](#13-business-side)
14. [Risks and backup plans](#14-risks-and-backup-plans)
15. [Glossary for beginners](#15-glossary-for-beginners)
16. [Sources](#16-sources)

---

## 0. The 2-minute version

**The challenge.** Build something that helps people use AI language models (LLMs like ChatGPT, Claude, DeepSeek) more sustainably, without losing the quality they need. It must use the dataset `master_environmental_dataset.csv` and show improvement against a clear baseline.

**Our idea: EcoLabel.** A Nutri-Score (A to E grade) for every AI prompt, **in real time**, in a Chrome extension on the chat website:

- **while you type:** a predicted grade, plus one-click **tweak chips** ("switch to Instant: −86 % CO₂, ~7× faster", "ask for only the translation: −X %");
- **while the answer is generated:** a **live meter** (seconds, Wh, g CO₂, mL water, grade climbing live);
- **after the reply:** the **measured** grade, sent to a live dashboard.

It also tells you when **"thinking mode" is a waste** for your task. **Four ML models trained on the organisers' dataset** power the advice (section 5.8). A Python SDK for developers (E) is optional. Example: translating a paragraph doesn't need deep reasoning, yet deep reasoning costs 3–4× more carbon and makes you wait much longer.

**Why it can win.**

- It's built on a peer-reviewed footprint model (the paper the dataset comes from).
- It gives a **decision at the moment the user decides**, not just a counter.
- Its key insight is backed by data: **greener = faster**. The footprint *is* time × power, so cutting wasted thinking saves both.

**The product in one picture.**

```
            ┌───────────────── Eco-Engine (Python) ─────────────────┐
            │ footprint formula · A–E grade · task & thinking       │
            │ classifier · greener alternatives · event log         │
            └──────┬────────────────────┬───────────────────┬───────┘
                   │                    │                   │
           Chrome extension        Python SDK      Live Eco Dashboard
           (everyday users)       (developers)     (both, one screen)
         label before & after  label per API call   totals & savings
```

**The team (3 people).**

- **P1, the Lead** (engine, data, ML, evaluation; works with Claude).
- **P2, the Extension builder** (JavaScript, the Chrome extension).
- **P3, the Product & Pitch owner** (dashboard page, README, slides, demo video, leads the pitch; helps P2 with the popup; SDK only if E is approved).

**Decisions log** (latest first):

- **Dec 6, 00:33:** **primary site = chatgpt.com** (not DeepSeek). ChatGPT's models are hosted on **Azure** in the dataset, and the dataset has **GPT-5 at every reasoning level**, so the thinking advice maps directly: *Instant* ≈ GPT-5 (minimal), *Thinking* ≈ GPT-5 (medium), extended thinking ≈ GPT-5 (high). Short query: Instant **B** (0.37 g, ~5 s) vs Thinking **E** (2.74 g, ~40 s): **−86 % CO₂, ~7× faster**. DeepSeek/Claude stay as backups. Where this playbook still says DeepSeek in the extension context, read ChatGPT. **Claude Code works from `CLAUDE.md` + `TASKS.md` in the repo root.** The API key is separate from the extension (only for the optional SDK/evaluation; an OpenAI key now fits best).
- **Dec 6, 00:09:** the grade is real-time at every stage (typing → live meter during generation → measured). Tweak chips are built **without an LLM** (ML + ready-made phrases).
- **Dec 6, 00:05:** the jury wants **AI working on their dataset** → 4 ML components trained on the CSV (section 5.8). A local open-source LLM is **allowed** but optional ("Ask EcoLabel").
- **Dec 5, 23:48:** prompt tweak tip promoted above E.
- **Dec 5, 23:45:** build **B + D first**; E (SDK) optional, decided at Checkpoint 2.

---

## 1. The hackathon: what they want and how they score

### 1.1 The brief in plain words

- **Theme:** AI and environmental sustainability. LLMs consume electricity, water and emit CO₂. Models differ hugely in quality, speed and footprint.
- **Goal:** a solution that makes LLM use **more sustainable while keeping the quality users need**.
- **The organisers' key message:** it's *not* a race to build the most powerful AI. A well-framed problem, a credible solution and **results you can explain and defend** beat complexity for its own sake.
- **Your solution must:**
  1. tackle a concrete problem linked to AI's resource consumption;
  2. build on the provided data;
  3. show better decisions or lower estimated impact **compared with a clearly defined baseline**.
- **Choosing your target** (what you optimise) is itself graded. You must **justify it, define a success metric, and compare with a baseline.**
- **We don't need to train a model from scratch.** Using existing models and tools is fine.

### 1.2 Deliverables (what we hand in)

| Deliverable | Minimum content | Who owns it |
|---|---|---|
| **Prototype** | A working demo / proof of concept | P1 + P2 |
| **Source code repository** | README, how to run/reproduce, dependencies, licence | P3 (P1 checks) |
| **Presentation** | Problem, target users, approach, architecture, results | P3 |
| **Data disclosure** | List of any external data used | P1 |

### 1.3 Pre-selection: 8 yes/no checks before the jury even looks

**If any one of these is "No", we may be eliminated.** Tick them off as we go.

| # | Check | What it means for us |
|---|---|---|
| 1 | **GitHub repository** accessible via its link | **Public** repo. Test the link in a private/incognito window. |
| 2 | **README** describing the project and how to run/reproduce it | Step-by-step install and run instructions (section 8.8) |
| 3 | **Dependencies + licence** | `requirements.txt` and a `LICENSE` file (MIT) |
| 4 | **Working prototype** | It launches and works on someone else's laptop |
| 5 | **Recorded demo** | A video. **Record it as soon as the demo works once**, not at the end. |
| 6 | **Presentation** submitted | Slides (PDF export too) |
| 7 | **Fits the challenge** | AI's footprint / trade-offs between impact, quality, performance ✅ |
| 8 | **Uses the dataset** | Our whole engine is built from `master_environmental_dataset.csv` ✅ |

### 1.4 Judging grid: 100 points

| Category | Sub-criterion | Pts | What the jury looks for | What we do about it |
|---|---|---|---|---|
| **Idea, Innovation & Usefulness (35)** | Relevance & usefulness | 15 | Real need, clear audience, strong link to theme | Two clear users: students/everyday users (extension), developers (SDK) |
| | Innovation & originality | 20 | Original angle, real difference from what exists | Decision *before* sending + thinking-budget advice + time-based measurement (section 3.4) |
| **Technical Execution (40)** | Technical choices & stack | 15 | Justified tools, sensible trade-offs for 24 h, clean design | One engine, two surfaces; every choice has a "because" (section 4.3) |
| | **Implementation & demo** | **25** | **Works end-to-end, real results, not mock-ups** | Live demo + measured evaluation numbers |
| **Pitch (25)** | Storytelling | 10 | Problem → Solution → Tech → Demo, confident Q&A | Persona story + rehearsed Q&A (sections 11–12) |
| | Slides | 5 | Clean, readable, smooth handover to demo | ~12 slides, big numbers, little text |
| | Presence & energy | 10 | Confidence, eye contact, voice, enthusiasm | Rehearse 3 times minimum |

> **The single biggest item is "Implementation & demo" (25 pts).** A working, end-to-end flow beats a beautiful idea with fake screens. **We never fake numbers.**

### 1.5 Hour-0 questions to ask the organisers

Ask these right away and write the answers here:

- [ ] Exact **submission deadline** (date + time): `__________`
- [ ] **Pitch length** and Q&A length: `______ min + ______ min`
- [ ] **Where/how** to submit (form? email? link?): `__________`
- [ ] Is the **recorded demo** a separate upload? Max length? `__________`
- [ ] Can we use **our own API keys** / paid APIs? `__________`
- [ ] Will the venue Wi-Fi allow chat websites and APIs? `__________`

**What the jury already told us (Dec 5, ~23:55):**

- They want **AI that works on the dataset we were given.** → Our answer: section 5.8 (4 ML components trained on the CSV, each with a score).
- We **may bring an open-source LLM from outside.** → Optional "Ask EcoLabel" assistant, running locally (section 5.10).

---

## 2. The problem and what the data tells us

### 2.1 The problem, for humans

Every time someone sends a prompt to an AI chatbot, a server in a data centre runs for some seconds. That uses **electricity** (→ **CO₂** depending on the local power grid) and **water** (for cooling the data centre, and at the power plants). One query is small, but there are **billions per day**.

Users see **none of this**. They don't know that:

- switching on "Thinking / DeepThink" mode can make the same answer cost **several times more**;
- the same task can cost **10×–60× more** depending on the model and where it runs;
- for many everyday tasks (translate, rewrite, summarise), the expensive option gives **no meaningful quality gain**.

**People can't make good choices about something invisible.** Food has the Nutri-Score, appliances have energy labels, and AI prompts have nothing.

### 2.2 Where the dataset comes from

The CSV is an export of the research project **"How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference"** (Jegham, Abdelatti, Koh, Elmoubarki, Hendawi; University of Rhode Island, **University of Tunis**, Providence College; arXiv 2505.09598).

- They scrape **performance data daily from Artificial Analysis** (a public LLM benchmarking site): speed, latency and benchmark scores.
- They estimate each model's **hardware** and **data-centre factors**.
- They compute energy, carbon and water per query, and publish it on a live **Power BI dashboard**.
- The paper checks its estimates against industry figures. Sam Altman said GPT-4o uses 0.34 Wh per query; their estimate is 0.42 ± 0.085 Wh. Mistral's lifecycle report says Mistral Large 2 emits 1.14 gCO₂e per 400-token query; their estimate is 1.09 ± 0.1.

> **Why this matters for us:** a co-author is from the University of Tunis. **Assume the jury may know this paper well.** Our pitch line: *"How Hungry is AI **measures** the footprint. EcoLabel **acts on it**, for every prompt, at the moment the user decides."*

### 2.3 The dataset at a glance

- **59,926 rows × 109 columns.** One row = one **day** × one **model** × one **length category**.
- **402 daily snapshots** (10 Sep 2025 → 18 Nov 2026), **82 models**, **8 providers**, **6 hosts**.
- **Length categories** fix both prompt (input) and answer (output) size:

| Category | Input tokens | Output tokens |
|---|---|---|
| Short | 100 | 300 |
| Medium | 1,000 | 1,000 |
| Long | 10,000 | 1,500 |
| Extra Long | (not in paper) | 2,000. Only exists Apr–Jul 2026 |

- **Column families:** identification (10), quality benchmarks (22), performance (11), infrastructure (9), per-query impact (30: energy/carbon/water × min/max/combined × mean/std), projections at 1B/50B/100B queries (9), real-world equivalents such as flights and Olympic pools (18).

### 2.4 The formula behind everything (we verified it on the data)

Energy per query, in watt-hours:

```
                 ( TTFT  +  output_tokens / tokens_per_second )
Energy (Wh) =   ──────────────────────────────────────────────  ×  Server power (kW)  ×  PUE  ×  1000
                                     3600

Server power = GPU power × GPU utilisation  +  non-GPU power × non-GPU utilisation
Carbon (g)   = Energy × CIF                       (grid carbon intensity)
Water (mL)   = Energy / PUE × WUE_site  +  Energy × WUE_source
"Combined"   = average of the Min and Max utilisation scenarios
```

- **TTFT** = time to first token (includes the "thinking" phase of reasoning models).
- **PUE** = data-centre overhead (cooling and so on).
- **WUE** = water per kWh.
- **CIF** = grams of CO₂ per kWh of electricity.

**In plain words: footprint = how long the server works for you × how much power your share of the server draws × the data centre's overheads.**

This explains our biggest insight: **every extra second of "thinking" is wasted energy AND wasted user time.**

Per second of generation (Large model, values from the dataset):

| Where the model runs | Energy | CO₂ | Water |
|---|---|---|---|
| DeepSeek's own servers (H800 GPUs, dirty grid 0.6 kg/kWh) | 0.23 Wh/s | **0.138 g/s** | 1.60 mL/s |
| Anthropic (Claude) | 0.21 Wh/s | 0.062 g/s | 1.09 mL/s |
| Google (TPU, clean grid) | 0.07 Wh/s | 0.016 g/s | 0.09 mL/s |

Our Python version of this formula reproduces the dataset's energy values to within about 5%.

### 2.5 Key findings (these go on slides)

**Finding 1: The "thinking tax".** GPT-5 at different reasoning levels, Medium query (1,000-token answer):

| Level | Intelligence Index | CO₂ / query | Time to first token |
|---|---|---|---|
| minimal | 24 | 1.09 g | 0.8 s |
| low | 39 | 1.70 g | 7.9 s |
| medium | 42 | 3.81 g | 46 s |
| high | 45 | **7.39 g** | **97 s** |

Going from medium to high reasoning gains **+3 points** for **2× the carbon** and **2× the waiting**.

**Finding 2: Thinking only pays off for some tasks.** GPT-5 benchmark scores by reasoning level (Medium query):

| Task (benchmark) | minimal | low | medium | high | Cheapest level keeping ≥ 95 % of best |
|---|---|---|---|---|---|
| Math (AIME 2025) | 32 | 83 | 92 | 94 | **medium**: thinking is essential |
| Coding (LiveCodeBench + SciCode) | 48 | 58 | 56 | 64 | **high**: thinking helps |
| Science reasoning (GPQA) | 67 | 81 | 84 | 85 | **low** is enough |
| Tool use (τ²-Bench) | 67 | 84 | 87 | 85 | **low** is enough |
| Instruction following (IFBench) | 46 | 67 | 71 | 73 | **medium** |
| Long context (AA-LCR) | 25 | 59 | 73 | 76 | **medium** |
| CO₂ per query | 1.09 g | 1.70 g | 3.81 g | 7.39 g | |

> **Honesty note:** the dataset has **no benchmark for translation, rewriting, summarising or casual chat**. For those we **measure it ourselves** in our evaluation (section 9). That's a strength: "we tested what the data couldn't tell us."

**Finding 3: Greener = Faster.** Approximate total answer time for a 1,000-token answer:

| Mode | Time to first token | Total answer time | CO₂ |
|---|---|---|---|
| GPT-5 high | 97 s | ≈ 108 s | 7.4 g |
| GPT-5 low | 7.9 s | ≈ 22 s | 1.7 g |
| GPT-5 mini high | 78 s | ≈ 88 s | 3.6 g |
| GPT-5 mini medium | 14 s | ≈ 24 s | 1.0 g |

**Finding 4: Where the model runs matters as much as which model.** For DeepSeek on its own servers (Short query):

- DeepSeek V3.2, which behaves like thinking mode with ~54 s to first token: **8.5 g CO₂ and 99 mL water**.
- DeepSeek V3 without thinking (1.8 s to first token): **1.4 g**, which is **84 % less**.

Google's TPU data centres emit about **9× less CO₂ per second** than DeepSeek's.

**Finding 5: The quality-vs-carbon Pareto front** (models nobody beats on both): Claude 4.5 Sonnet, Kimi K2 Thinking, GPT-5 mini (medium), Gemini 2.5 Pro, Gemini 2.5 Flash, Llama 4 Maverick, Llama 3.1 8B, GPT-5 (high). **Claude 4.5 Sonnet scores only 2 points below GPT-5 (high) with about 75 % less CO₂.**

**Finding 6: Thinking is a fixed overhead; writing costs the same.** A regression fitted on the dataset (section 5.8) splits each model's energy into a fixed cost per query and a cost per answer token:

| Model | Fixed cost per query ("thinking") | Cost per 100 answer tokens ("writing") |
|---|---|---|
| GPT-5 (high) | **18.1 Wh** | 0.25 Wh |
| GPT-5 (minimal) | **0.37 Wh** | 0.27 Wh |
| DeepSeek V3.2 (thinking) | **12.3 Wh** | 0.68 Wh |
| DeepSeek V3 (no thinking) | **0.39 Wh** | 0.61 Wh |

Same model, same cost to write each word. High reasoning adds a fixed overhead **about 50× larger** (chart: `docs/figures/finding6_thinking_vs_writing.png`). On DeepSeek, thinking adds about **12 Wh ≈ 7.4 g CO₂ per query** before a single word is written. That's why a **short** answer in thinking mode can still be expensive.

**Finding 7: Models fall into 4 eco-profiles** (k-means clustering on the dataset, Medium query, medians per profile; chart: `docs/figures/finding7_eco_profiles.png`):

| Profile | CO₂ | Time to first token | Intelligence Index | Examples |
|---|---|---|---|---|
| ⚡ Quick & light | 0.15 g | 0.6 s | 14 | GPT-4.1 nano, GPT-5 nano (minimal), Claude 3 Haiku |
| 💬 Instant all-rounders | 1.11 g | 0.7 s | 19 | GPT-4.1, DeepSeek V3, Claude 3.5 Haiku |
| ⚖️ Balanced thinkers | 1.24 g | 18 s | 32 | Claude 4.5 Haiku, Gemini 2.5 Flash, GPT-5 mini (medium) |
| 🧠 Heavy thinkers | 3.36 g | 41 s | 41 | GPT-5 (high), Claude 4.5 Sonnet, DeepSeek V3.2 |

### 2.6 Data traps (know them; the jury may test you)

| Trap | What happened | What we do |
|---|---|---|
| Quality scores stored as text | `"76%"`, missing = `"--"`, Unicode minus `"−11"`, `"1,079"` | Cleaning function converts formats only. **No values changed.** |
| **Intelligence Index rescaled on 2026-01-07** | GPT-5 (high) jumps from 68 to 44 overnight (a methodology change at Artificial Analysis) | Never compare scores across that date. We use the latest window only. |
| **172 of 402 snapshots are exact copies** | Real updates mostly stop on 2026-05-18 (two updates after: Jul 18, Oct 20) | No trend or forecasting claims on the last 6 months |
| Benchmarks appear and disappear | MMLU-Pro, HumanEval, Math 500, AIME 2024 vanish after Jan; Chatbot Arena and APEX-Agents are empty | Use only the new-era benchmarks |
| Host factors change once | AWS / Azure / Anthropic carbon and water factors changed on 2025-10-26 | Use the latest values |
| The dataset's models are older than today's | DeepSeek's API now runs **V4** models (old names retired July 2026); the dataset has V3.2 | **Our live measurement only needs the host and size class**, not the exact model (section 5.1) |
| "Length" includes the input size | "Long" means a 10,000-token prompt plus a 1,500-token answer | Pasting long documents pushes a prompt into "Long" |

### 2.7 What exists already (be ready; the jury may know these)

| Existing thing | What it does | How EcoLabel differs |
|---|---|---|
| **How Hungry is AI dashboard** | Research dashboard: average footprint per model | We act **per prompt, at decision time**, with advice |
| **Carbon-tracker browser extensions** (e.g. InferenceCarbon, AI Wattch, My AI Impact, GreenQuery, Eco Prompt, the GPTFootprint research prototype) | Mostly **counters after the fact**, usually estimated from **text length / token counts** | (1) **Before-sending prediction**; (2) **thinking-budget advice backed by benchmark data**; (3) **time-based measurement** that captures hidden thinking time, which token counting misses; (4) A–E label with an uncertainty range |
| **EcoLogits** (open-source Python library) | Estimates impact of API calls from model size | Our SDK adds the **grade, task-aware advice and thinking budget**, uses **measured latency** and the paper's method, and shares one engine with the browser |
| **LLM routers** (RouteLLM, Not Diamond, Martian…) | Automatically pick models to save **money** | We keep the **user in control** and optimise **carbon, water and time** with a quality guarantee |

> **Never say "nobody has done a carbon extension before".** Someone in the room may know one. Say: *"Existing trackers count after the fact. EcoLabel advises **before** you send, tells you **when thinking is worth it** using benchmark data, and **measures real time**, which catches hidden reasoning that token counting misses."*

---

## 3. Our idea: EcoLabel

### 3.1 One sentence

**EcoLabel is a real-time Nutri-Score for AI prompts: an A–E label that predicts a prompt's footprint while you type, tracks it live while the answer is generated, measures it after, and gives one-click tips (like when "thinking mode" is worth it), all powered by ML trained on the organisers' dataset.**

### 3.2 Who it's for (personas)

| | **Amira, the student** (main persona for the demo) | **Youssef, the developer** |
|---|---|---|
| Who | Engineering student, uses DeepSeek/Claude all day for homework, translations, code | Builds an app that calls an LLM API thousands of times a day |
| Pain | Has no idea what each prompt costs; leaves "Thinking" mode on for everything; waits a long time for answers | No visibility on the footprint of his app's AI calls; no idea which calls are wasteful |
| What EcoLabel gives | A label before and after each prompt, plus "thinking isn't needed here" tips | A per-call label, a log and a report, plus tips on which calls to downgrade |
| Where | Chrome extension | Python SDK (`pip install`) |

Both feed the same **Live Eco Dashboard**, which can be shown to a club, a university or a company ("our AI footprint this week").

### 3.3 Features: must-have vs nice-to-have

**MVP (we must ship these):**

- [ ] Engine: footprint from measured time (section 5.1), A–E grade with range (5.3), task classifier (5.4), thinking policy (5.5), tips (5.7)
- [ ] **ML on the dataset (jury requirement, never cut):** thinking-vs-writing cost regression, skill imputer, eco-profile clustering, greener-alternative recommender (section 5.8)
- [ ] Extension on **one site**, **all real-time**: predicted grade + **tweak chips** while typing, **live meter** during generation (section 5.9), **measured** grade after the reply
- [ ] Extension popup: paste a prompt, get a label (works even if the site breaks)
- [ ] Live Eco Dashboard: events from the extension, totals, savings
- [ ] README, LICENSE, requirements, data disclosure, recorded demo, slides

**Part of the MVP chips (built without an LLM):**

- [ ] **Prompt tweak chips:** "add a length limit", "only the translation", "remove 'in great detail'" with the saving computed by the cost regression; applied with one click (section 5.7)

**Optional extra (only if the laptop runs it fast enough):**

- [ ] **"Ask EcoLabel":** a small local open-source LLM that answers questions by querying the dataset tables (section 5.10)

**Strongly recommended:**

- [ ] Evaluation: measured CO₂/time saved and quality kept vs baseline. With an API key: a minimal script (section 9). Without one: 10–15 prompts tested by hand on the chat site with the extension measuring.

**Optional, decided at Checkpoint 2 (E):**

- [ ] SDK: `EcoClient.chat()` wraps one provider (DeepSeek API), prints grade and tips, logs events, plus demo Scene 2

**Nice-to-have (only if time allows):**

- [ ] Second site (Claude.ai if DeepSeek is primary, or the reverse)
- [ ] Weekly summary in the popup; equivalents ("= N km by car")
- [ ] SDK support for a second provider
- [ ] French keyword support in the classifier

**Out of scope (say "roadmap" if asked):** automatic routing, mobile apps, full multilingual model, organisation accounts.

### 3.4 What makes it original (memorise these four points)

1. **Before, not after.** We predict the grade while you type, so you can change your choice *before* spending energy. Most trackers only count afterwards.
2. **Thinking budget backed by data.** We use benchmark data per task to say when deep thinking pays off (math, hard code) and when it's waste (translation, rewriting). It works both ways: it also says "turn thinking ON, it's worth it" for hard math.
3. **Measured, not guessed.** We time the real response (time to first token, generation time) and apply the peer-reviewed formula. This catches **hidden thinking time** that word-counting trackers miss.
4. **Real-time at every stage.** Predicted while typing, a live meter while the model "thinks", measured after. The user *watches* the cost climb.
5. **AI trained on the dataset.** Four ML components (cost decomposition, skill imputer, eco-profiles, recommender) turn the organisers' data into advice.

### 3.5 Target, baseline and success metric (the brief requires all three)

- **Target we optimise:** carbon per prompt (gCO₂e), with **water** (mL) and **waiting time** (s) as co-metrics, under a quality constraint.
- **Quality constraint:** keep **≥ 95 %** of the baseline's quality on each task.
- **Baseline:** the user's default behaviour, **thinking mode ON for every prompt** (the most expensive habit, and the default effort level in DeepSeek's API is "high").
- **Success metrics:**
  1. **% CO₂ / water / time avoided** when following EcoLabel's advice, on our test set (measured with real API calls);
  2. **Quality retention** vs baseline (math: exact answer accuracy; text tasks: LLM-judge "as good or better" rate);
  3. **Classifier accuracy** for task type;
  4. **Harmful-advice rate**: how often our advice would have cost quality. Target ≤ 5 %.
- **Why this target?** The data shows the biggest *controllable* lever for a user is the thinking mode. It multiplies footprint and waiting time, often for little quality gain. Users can't change data centres, but they can change this, today, in one click.

---

## 4. How it works: architecture

### 4.1 The big picture

```
 ┌─────────────────────── OFFLINE: built once from the CSV ────────────────────────┐
 │ master_environmental_dataset.csv ─► notebooks ─► derived tables (JSON)          │
 │   host factors · grade thresholds · thinking table · 4 ML models (JSON)         │
 │ public prompt datasets ─► train task classifier ─► model weights (JSON)         │
 └─────────────────────────────────────────┬───────────────────────────────────────┘
                                           │ JSON files copied into each part
             ┌─────────────────────────────┼─────────────────────────────┐
             ▼                             ▼                             ▼
 ┌──────────────────────┐      ┌──────────────────────┐      ┌──────────────────────┐
 │ Chrome extension (JS)│ POST │ Eco-Engine (FastAPI) │ POST │ Python SDK (optional)│
 │ content.js: reads    │─────►│ localhost:8000       │◄─────│ EcoClient.chat()     │
 │   prompt, times reply│      │ /api/predict         │      │ times the API call,  │
 │ classifier.js: runs  │      │ /api/measure         │      │ prints grade + tips  │
 │   in the browser     │      │ /api/stats           │      │                      │
 │                      │      │ SQLite event log     │      │                      │
 └───────────┬──────────┘      └───────────┬──────────┘      └───────────┬──────────┘
             │ runs on                     │ serves                      │ calls
             ▼                             ▼                             ▼
        chatgpt.com               Live Eco Dashboard           OpenAI API (optional)
```

### 4.2 The flow of one prompt in the browser

1. Amira types. After a **400 ms pause**, `content.js` reads the text and the current mode (ChatGPT Instant / Thinking / Auto).
2. `classifier.js` (in the browser, ~5 ms) predicts the **task** and **answer length**. The thinking policy decides the **recommended mode**. The cost regression gives the **predicted grade** and the saving of each **tweak chip**. The badge and chips show next to the send button. Clicking a chip applies it and the grade recalculates instantly.
3. Amira presses Enter (**never blocked**). `content.js` records the send time.
4. **Live meter:** every 0.5 s it shows elapsed seconds × the host's cost per second (Wh, g CO₂, mL, grade climbing). It watches the reply appear: **first text** gives the time to first token; **text stops changing** gives the end time.
5. It sends `{site, mode, ttft_s, total_s, output_chars, task}` to the engine (`/api/measure`) through `background.js`.
6. The engine computes the **measured footprint and grade**, stores the event, and replies. The badge updates to the measured grade.
7. The dashboard (polling `/api/stats` every 2 s) shows the new event.

If the engine isn't running, the extension computes the footprint itself (the same formula exists in JavaScript), so **the extension still works alone**. That's important if a judge installs it.

### 4.3 Technology choices (and why: the jury scores the "why")

| Piece | Choice | Why (say this to the jury) |
|---|---|---|
| Data analysis and ML | **Python, pandas, scikit-learn** | Standard, fast to iterate, team knows it |
| Engine API | **FastAPI** + **uvicorn** | A few lines per endpoint, auto docs at `/docs`, async-friendly |
| Storage | **SQLite** (built into Python) | Zero setup, one file, enough for a demo |
| Dashboard | **One HTML page served by FastAPI + Chart.js** (from a CDN) | Same process as the engine, so only one thing to start; no build step |
| Extension | **Chrome Manifest V3, plain JavaScript (no React, no bundler)** | Nothing to compile; load the folder directly. Fewer moving parts in 24 h. |
| Classifier | **TF-IDF character n-grams + logistic regression**, exported to JSON | Trains in seconds, ~5 ms in the browser, no ML library in the extension, explainable, **prompt never leaves the browser** |
| Footprint | **The paper's formula**, not ML | It's a validated physical model. Training ML to imitate an equation would be pointless. |
| LLM provider for SDK and evaluation | **DeepSeek API** (OpenAI-compatible) | Cheap, has a thinking on/off switch and effort levels; its hosting is in the dataset |
| Licence | **MIT** | Simple, permissive, standard |

### 4.4 Repository structure

```
ecolabel/
├── README.md                 ← how to install & run (P3)
├── LICENSE                   ← MIT
├── requirements.txt
├── DATA_DISCLOSURE.md        ← every external dataset + licence (P1)
├── .gitignore                ← includes data/raw/ and .env
├── .env.example              ← DEEPSEEK_API_KEY=your-key-here
├── data/
│   ├── raw/                  ← put master_environmental_dataset.csv here (NOT committed)
│   └── derived/              ← small JSON tables built from the CSV (committed)
├── notebooks/
│   ├── 01_profiling.ipynb          ← already done (16 profiling steps)
│   ├── 02_build_tables.ipynb       ← host factors, grade thresholds, thinking table
│   ├── 03_train_classifier.ipynb   ← task classifier → JSON
│   └── 04_evaluation.ipynb         ← results for the slides
├── engine/                   ← P1
│   ├── footprint.py   grading.py   policy.py   classifier.py   tips.py
│   ├── store.py              ← SQLite event log
│   ├── api.py                ← FastAPI app
│   └── static/dashboard.html ← P3
├── sdk/                      ← P3 (P1 reviews)
│   ├── ecolabel_sdk/client.py
│   └── examples/study_bot.py
├── extension/                ← P2
│   ├── manifest.json  background.js  content.js  classifier.js
│   ├── popup.html  popup.js  styles.css  model.json  icons/
├── eval/                     ← P1
│   ├── prompts.jsonl   run_eval.py   results/
└── docs/
    ├── PLAYBOOK.md           ← this file
    ├── slides.pdf
    └── demo.mp4 (or a link)
```

> **The CSV is 75 MB.** GitHub warns above 50 MB, and it's the organisers' file. **Don't commit it.** The README says "download it and put it in `data/raw/`", and we commit only the small derived JSON tables.

### 4.5 Engine API contract (P1 builds it; P2 and P3 code against it)

**`POST /api/predict`**: used by the popup and the SDK *before* a call.

```json
// request
{ "text": "Translate this paragraph into French: ...", "site": "chatgpt", "mode": "thinking" }
// response
{
  "task": "rewrite_translate", "task_confidence": 0.91,
  "length_class": "Short",
  "recommended_mode": "no_thinking", "advice_confidence": "high",
  "predicted": { "grade": "E", "grade_range": ["E","E"], "co2_g": 2.74, "water_ml": 37, "seconds": 40 },
  "if_recommended": { "grade": "B", "co2_g": 0.37, "water_ml": 5, "seconds": 5.4 },
  "tips": ["Thinking isn't needed for translation: switch to Instant, −86% CO₂, answer ~7× faster."]
}
```

**`POST /api/measure`**: after a reply (extension or SDK).

```json
// request
{ "source": "browser", "site": "chatgpt", "mode": "thinking",
  "ttft_s": 41.2, "total_s": 55.8, "output_chars": 1350, "task": "rewrite_translate" }
// response
{ "grade": "E", "grade_range": ["D","E"], "co2_g": 7.7, "water_ml": 89, "energy_wh": 12.8,
  "saving_if_recommended": { "co2_g": 6.4, "pct": 0.83 }, "tips": ["..."] }
```

**`GET /api/stats`**: for the dashboard. Totals, last 50 events, savings, equivalents.

**`POST /api/ask`** *(optional, section 5.10)*: `{ "question": "..." }` → an answer from the local LLM, with the numbers it used from the dataset tables.

**`GET /dashboard`**: the live dashboard page. **`GET /docs`**: automatic API documentation (FastAPI gives it for free; good to show the jury).

---

## 5. The core logic, explained

### 5.1 Footprint from a measured response

We only need **how long the server worked** (seconds) and **where/what it runs on** (host + size class):

```python
# engine/footprint.py  (values from master_environmental_dataset.csv, latest snapshot)
HOSTS = {
  "DeepSeek":  dict(pue=1.27, cif=0.600, wue_site=1.20, wue_source=6.016),
  "Anthropic": dict(pue=1.14, cif=0.300, wue_site=0.18, wue_source=5.120),
  "Google":    dict(pue=1.09, cif=0.231, wue_site=0.30, wue_source=1.100),
  "Azure":     dict(pue=1.12, cif=0.340, wue_site=0.30, wue_source=4.350),
  "AWS":       dict(pue=1.14, cif=0.300, wue_site=0.18, wue_source=5.120),
  "xAI":       dict(pue=1.50, cif=0.385, wue_site=0.36, wue_source=3.142),
}
GPU_NODE = dict(gpu_kw=5.6, non_kw=4.6)       # 8-GPU DGX node
TPU_NODE = dict(gpu_kw=1.2, non_kw=0.96)      # Google TPU v6e
UTIL = {  # your share of the node, per size class (min / max scenario)
  "Large":  dict(u_min=0.055,  u_max=0.075,  u_non=0.0625),
  "Medium": dict(u_min=0.030,  u_max=0.045,  u_non=0.03125),
  "Small":  dict(u_min=0.017,  u_max=0.025,  u_non=0.016),
  "Micro":  dict(u_min=0.0075, u_max=0.0125, u_non=0.0087),
  "Nano":   dict(u_min=0.0055, u_max=0.010,  u_non=0.0087),
}
TPU_UTIL_LARGE = dict(u_min=0.100, u_max=0.1125, u_non=0.100)

def footprint(seconds, host, size="Large"):
    h = HOSTS[host]
    node, u = (TPU_NODE, TPU_UTIL_LARGE) if host == "Google" else (GPU_NODE, UTIL[size])
    kw_min = node["gpu_kw"] * u["u_min"] + node["non_kw"] * u["u_non"]
    kw_max = node["gpu_kw"] * u["u_max"] + node["non_kw"] * u["u_non"]
    e_min = seconds / 3600 * kw_min * h["pue"] * 1000      # Wh
    e_max = seconds / 3600 * kw_max * h["pue"] * 1000
    e = (e_min + e_max) / 2                                 # "Combined" = 50/50, like the paper
    water = lambda en: en / h["pue"] * h["wue_site"] + en * h["wue_source"]
    return dict(energy_wh=e, energy_range=(e_min, e_max),
                co2_g=e * h["cif"], co2_range=(e_min * h["cif"], e_max * h["cif"]),
                water_ml=water(e), water_range=(water(e_min), water(e_max)))
```

**Check:** `footprint(61.6, "DeepSeek")` gives 14.2 Wh, 8.5 g CO₂, 99 mL. The dataset says 14.2 Wh / 8.5 g / 99 mL for DeepSeek V3.2 Short. ✅

**Site mapping** (which host and size class each chat site uses):

| Site | Host | Size class | Note |
|---|---|---|---|
| **chatgpt.com** / OpenAI API (**primary**) | **Azure** | Large | OpenAI models are hosted on Azure in the dataset: 0.2027 Wh, 0.0689 g CO₂, 0.936 mL per second |
| chat.deepseek.com / DeepSeek API (backup) | DeepSeek | Large | Served by DeepSeek's own data centres |
| claude.ai / Anthropic API | Anthropic | Large | All Claude models are "Large" in the dataset |
| gemini.google.com | Google | Large (TPU) | Optional |

> **Why the newer models don't break us:** the footprint uses the **measured time** plus the **host's factors**, not a per-model lookup. Even if DeepSeek now serves V4, we still measure exactly how long it worked, on DeepSeek's hardware and grid.

**Browser timing caveat (be honest about it):** the browser's time includes network delay and page rendering, so it slightly **over-estimates** server time. The SDK uses streaming API timing, which is more precise. Say this if asked.

### 5.2 Predicted footprint before sending

Before sending, we don't know the time yet, so we **predict** it:

```
predicted_seconds = reference_TTFT[site][mode]  +  expected_output_tokens[length_class] / reference_TPS[site][mode]
expected_output_tokens = { Short: 300, Medium: 1000, Long: 1500 }
```

Reference values come from the dataset, and are **re-calibrated with our own measurements** during the build:

| Site / mode | Reference TTFT | Reference speed | Source |
|---|---|---|---|
| **ChatGPT, Instant** | ~1.4 s | ~74 tokens/s | GPT-5 (minimal) on Azure (dataset) |
| **ChatGPT, Thinking** | ~37 s | ~94 tokens/s | GPT-5 (medium) on Azure (dataset) |
| **ChatGPT, extended thinking** | ~85 s | ~86 tokens/s | GPT-5 (high) on Azure (dataset) |
| ChatGPT, **Auto** | unknown before sending | | Show the range Instant–Thinking; resolve after the reply ("Thought for N s") |
| DeepSeek, thinking ON | ~54 s | ~38 tokens/s | DeepSeek V3.2 on DeepSeek host (dataset) |
| DeepSeek, thinking OFF | ~1.8 s | ~39 tokens/s | DeepSeek V3 on DeepSeek host (dataset) |
| Claude, thinking OFF | ~9 s | ~50 tokens/s | Claude 4.5 Sonnet (dataset, API latency) |
| Claude, thinking ON | **measure it** | **measure it** | Not in the dataset; average of our own test runs |

> **Calibration step (P1, Phase 3):** run 10 prompts per mode through the SDK and replace the reference values with our measured medians. Say so in the slides: "calibrated with our own measurements".

### 5.3 The A–E grade (a transparent rule, like the real Nutri-Score)

The real Nutri-Score isn't machine learning. It's a published points system. Ours too.

**Step 1: impact points.** The thresholds are the **quintiles** (20/40/60/80 %) of the latest values of all model × length pairs in the dataset (191 pairs), so they're data-driven (`data/derived/grade_thresholds.json`):

| Points | 0 (A) | 1 (B) | 2 (C) | 3 (D) | 4 (E) |
|---|---|---|---|---|---|
| CO₂ per query | ≤ 0.26 g | ≤ 0.70 g | ≤ 1.34 g | ≤ 2.44 g | > 2.44 g |
| Water per query | ≤ 3.2 mL | ≤ 9.4 mL | ≤ 19.5 mL | ≤ 38.1 mL | > 38.1 mL |

`base_points = round_half_up( (co2_points + water_points) / 2 )`

**Step 2: waste penalty.** If a choice keeping ≥ 95 % quality for this task saves ≥ 50 % CO₂, add **+1 point**. If it saves ≥ 80 %, add **+2 points**. The cap is 4 (E).

**Step 3: uncertainty range.** Compute the grade with the **min** and **max** utilisation scenarios. Show "D (C–E)" when they differ.

**Worked example (ChatGPT, Short query, primary site):**

- Thinking: 2.74 g (4 pts), 37 mL (3 pts) → 3.5 rounds up to 4 → **E**.
- Instant: 0.37 g (1 pt), 5 mL (1 pt) → **B**.
- Tip: *"Thinking isn't needed for translation: switch to Instant: E → B, −86 % CO₂, ~7× faster."*

**Worked example (DeepSeek, Short query, backup site):**

- Thinking ON: 8.5 g (4 pts), 99 mL (4 pts) → **E**.
- Thinking OFF: 1.3 g (2 pts), 15 mL (2 pts) → **C**.
- Tip: *"Turn off DeepThink: E → C, −84 % CO₂, answer ~6× faster."*
- Other references (Short query): Claude 4.5 Sonnet **C**, Gemini 2.5 Flash **B**, Llama 3.1 8B **A**.
- **Note:** on DeepSeek, a **Medium** answer (1,000 tokens) is **E even without thinking** (3.7 g; slow speed on a carbon-heavy grid). The grade saturates there, so the live meter and the "−X %" savings carry the message.
- Second tip, for the same task on a cleaner host: *"Gemini Flash would be grade A/B."*

> **Be honest in the demo:** DeepSeek runs on a carbon-heavy grid, so even its cheapest mode rarely gets an A. That's a *real* finding and a good talking point ("where your AI runs matters"). **We never tune thresholds to make the demo look better.**

### 5.4 Task classifier (ML on public prompt data)

**What it predicts:** one of 6 task types:

| Label | Examples | Training data source |
|---|---|---|
| `math` | word problems, equations, proofs | GSM8K (MIT), MATH competition dataset (MIT) |
| `code` | write/fix/explain code | MBPP (CC-BY-4.0) + ~150 hand-written prompts with code/errors |
| `rewrite_translate` | translate, rephrase, fix grammar, change tone | **~300 written by us** (templates + an LLM; disclosed) |
| `summarize_extract` | summarise, extract fields, TL;DR | Dolly-15k `summarization`, `information_extraction` (CC-BY-SA-3.0) |
| `writing_brainstorm` | essays, emails, ideas, stories | Dolly-15k `creative_writing`, `brainstorming` |
| `factual_qa` | questions, explanations, classification | Dolly-15k `open_qa`, `general_qa`, `closed_qa`, `classification` |

**How:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), max_features=20000, sublinear_tf=True)` + `LogisticRegression`. Balance the classes (≈ 500–1,000 examples each), split 80/20, and report accuracy plus a confusion matrix.

**Export to the browser:** save the vocabulary, IDF weights, coefficients and intercepts to `model.json`. Re-implement the same steps in `classifier.js` (lower-case, char n-grams with word padding, TF-IDF, L2 normalise, dot product, softmax).

> **Parity test (mandatory):** 20 test prompts must give the **same top label** in Python and JavaScript, with probabilities within 0.01. If they don't, the JS preprocessing differs from Python's. Fix it before moving on.

### 5.5 Thinking policy (turns task + signals into advice)

Rule table, derived from Finding 2 in section 2.5:

| Task | Default advice (on/off sites like DeepSeek, Claude) | API effort (SDK) | Based on |
|---|---|---|---|
| `math` | **ON** | medium | AIME: 32 → 92 with thinking |
| `code` | **ON** if the prompt has code > 15 lines, an error trace, or "algorithm/optimise/debug"; else OFF | low → high | Coding benchmark gains from thinking |
| `factual_qa` | OFF, unless difficulty cues ("prove", "derive", "why exactly", multi-part) | low | GPQA: low ≈ high |
| `rewrite_translate` | **OFF** | none | Our own evaluation (section 9) |
| `summarize_extract` | **OFF** (ON only for very long inputs plus analysis words) | none / low | Our own evaluation |
| `writing_brainstorm` | **OFF** | none | Our own evaluation |

**Only show a tip when confident:** task probability ≥ 0.70 **and** the current mode differs from the advice. Otherwise show only the predicted grade.

### 5.6 Answer-length prediction (small ML model + rule overrides)

**Model:** a ridge regression on the same TF-IDF features, trained on Dolly-15k **instruction → log(response length)**. It predicts the expected answer tokens, which are mapped to Short / Medium / Long. **Report:** median error in tokens, and accuracy of the Short/Medium/Long bucket on held-out prompts. Expect it to be modest; that's normal for this task, so say so honestly.

**Rule overrides** (applied on top of the model, because explicit instructions beat statistics):

- **Long** if the pasted input is > ~6,000 words (≈ 8k tokens) **or** the prompt says "detailed / essay / full report / complete code".
- **Short** if "briefly / one sentence / in N words / yes or no / translate this sentence", or the task is `rewrite_translate` with a short input.
- **Medium** otherwise.

### 5.7 Tips and tweak chips (no LLM needed)

While the user types, the extension shows up to **2 clickable chips**, in priority order. Each chip shows its saving, and clicking it applies it.

| Chip | When it appears | What clicking does | Saving computed by |
|---|---|---|---|
| 🧠 **Turn thinking off** (or **on** for hard math) | Thinking policy (5.5) disagrees with the current mode, confidence ≥ 0.70 | Shows where to click the site's toggle (we never click it for the user) | Thinking-cost regression (5.8) |
| ➕ **Add a length limit**: "Answer in 5 bullet points" | Simple task **and** predicted answer length is Medium/Long | Appends the phrase to the prompt | Writing-cost regression × predicted tokens saved |
| 🎯 **Only the output**: "Only give the translation, no explanation" | Task = `rewrite_translate` | Appends the phrase | Same |
| ✂️ **Remove a verbosity phrase**: "in great detail", "explain step by step" | Phrase detected in a simple-task prompt | Removes the phrase | Same |
| 🌍 **Cleaner option** (shown in the popup, not as a chip) | A model with a similar skill profile is ≥ 50 % greener | Nothing (information only) | Recommender (5.8) |

**How "append the phrase" works:** focus the prompt box, then `document.execCommand("insertText", false, " Answer in 5 bullet points.")`, which works in most rich text boxes. **If the site blocks it, the chip copies the phrase to the clipboard instead** and says "Copied, paste it at the end". After applying, the predicted grade recalculates instantly.

**The ML behind the chips:** the task classifier (5.4) + an **answer-length predictor** (a small regression trained on Dolly-15k instruction → response lengths; public data) + the **cost regression trained on our dataset** (5.8) for the savings.

### 5.8 ML trained on the dataset (the jury asked for this)

All four are built in `notebooks/02_build_tables.ipynb`, exported as JSON, and **each has a score to show the jury**. We tested all four on the real data before choosing them.

| # | Component | Method | Score (tested) | Powers |
|---|---|---|---|---|
| 1 | **Thinking-vs-writing cost decomposition** | Linear regression per model: energy = fixed cost + cost per answer token, using the dataset's 3–4 answer lengths per model | Median **R² = 0.96** over 61 models | Thinking chip savings, length-chip savings, live predictions (Finding 6) |
| 2 | **Skill imputer** | Iterative imputation (Bayesian ridge) over the 9 new-era benchmarks | Fills **65 missing scores in 19 models**; error **7.3 pts** vs 16.3 for a simple average (**55 % lower**) | Thinking advice and recommender cover more models |
| 3 | **Eco-profile clustering** | K-means (k = 4) on log CO₂, log time to first token, log speed, intelligence | 4 interpretable profiles (Finding 7); silhouette 0.39 | Profile badge in the extension and dashboard |
| 4 | **Greener-alternative recommender** | Cosine similarity on the (imputed) skill profiles + footprint constraint | A greener alternative with ≥ 95 % of the task score exists for **91 %** of (model, task) pairs; median saving of the top pick **46 %** | "Cleaner option" in the popup and dashboard |

**Honest negative result (great for Q&A):** we also tried predicting the footprint of **models the predictor never saw**, from their traits (provider, size, host, reasoning level). Gradient boosting reached **59 % typical error vs 63 % for a simple baseline**, and was within 2× of the truth less often (50 % vs 53 %): **no real gain**. Speed depends on each provider's servers, not on model traits, **which is exactly why EcoLabel measures live instead of guessing.**

**Jury one-liner:** *"Four ML components are trained on your dataset: a regression that separates thinking cost from writing cost (R² 0.96), an imputer that fills its missing scores (55 % lower error than a simple average), a clustering into eco-profiles, and a similarity-based recommender. Each one powers a feature of the extension."*

### 5.9 The live meter (real-time grade during generation)

From the moment the user presses Enter, every **0.5 s**:

```
footprint_so_far = footprint(elapsed_seconds, host, size)     # same formula as 5.1
grade_so_far     = grade(footprint_so_far)                     # same A–E scale as 5.3
```

The badge shows: `🧠 Thinking… 18 s · ⚡ 4.1 Wh · ☁ 2.5 g CO₂ · 💧 29 mL · Grade: C` with the grade **climbing live**. Cost per second (Large model) is 0.23 Wh / 0.138 g / 1.6 mL on DeepSeek, and 0.21 Wh / 0.062 g / 1.09 mL on Anthropic.

- **No server call** is needed (the formula runs in the extension), so there's no lag.
- **Live and final always agree**, because it's the same formula; the final value just stops the clock.
- **Caveat:** browser time includes a little network delay, so the meter slightly over-counts. Say so if asked.
- **Demo moment:** the jury watches the CO₂ climb while DeepSeek "thinks" about a simple translation, then sees it barely move with thinking off.

### 5.10 Optional: "Ask EcoLabel" (local open-source LLM)

The jury allows an open-source LLM from outside. **Only if the core is done and the laptop runs it fast enough:**

- Run a **small instruct model with tool-calling support** (about 3–8B parameters) locally with **Ollama**. Check the Ollama library for current options, e.g. small Qwen or Llama models. Fallback: the same open model through Hugging Face's hosted inference, which needs internet.
- The LLM **never answers numbers from memory.** It calls tools that query our dataset tables: `find_models(task, max_co2)`, `thinking_cost(site)`, `explain_grade(event_id)`.
- **Story bonus:** *"Our assistant runs on a small open model and gets an A. We practise what we preach."*
- Endpoint: `POST /api/ask` (section 4.5). It runs on click, never while typing.

---

## 6. Team roles and task split

> **Decisions:** build **B + D first**, **all real-time** (typing → live meter → measured). **P1 adds the 4 ML components trained on the dataset** (section 5.8; never cut). E (the SDK) is optional, decided at Checkpoint 2, so P3 owns the **dashboard, README and slides** and helps P2 with the popup and chips. "Ask EcoLabel" (local LLM) is an optional extra after the core. Where the table below still mentions the SDK, read it as "only if E is approved".

**Rule #1: each person owns folders.** Nobody edits someone else's folder without asking, so we never get Git conflicts.

| | **P1, Lead: Data, Engine & ML** | **P2, Extension builder** | **P3, Product, SDK & Pitch** |
|---|---|---|---|
| Skills | Python, pandas, some ML | JavaScript, browser DevTools | Python basics, writing, presenting |
| Owns folders | `notebooks/`, `engine/` (except `static/`), `eval/`, `data/derived/` | `extension/` | `sdk/`, `engine/static/`, `README.md`, `docs/`, slides |
| Phase 1 | Build tables **+ the 4 ML components** (5.8), `footprint.py`, `grading.py`, API skeleton | **Site test** (DeepSeek vs Claude); extension skeleton with a static badge | DeepSeek API key test; SDK skeleton that times one real call; dashboard page with fake data |
| Phase 2 | Task classifier + length predictor → JSON; `policy.py`, `tips.py` (chips), `/api/predict` | Typing listener, badge + **chips**, **live meter**, reply timing, send to engine | SDK → engine, live dashboard, `study_bot.py` example |
| Phase 3 | JS parity test with P2, calibration, evaluation run, results notebook | Popup "paste a prompt" mode, offline fallback, polish | README, LICENSE, DATA_DISCLOSURE, slides draft |
| Phase 4 | Bug fixes, final numbers to P3, Q&A drill | Bug fixes, demo-proofing | Demo video, final slides, fresh-laptop install test |
| Pitch role | **Tech + results + Q&A anchor** | **Live demo driver** | **Opens (problem + story) and closes** |

**Working with Claude.** P1 is the bridge. When you need code, ask P1 (or Claude directly, if you have access). When something fails, **copy the full error message** (not a screenshot of half of it) plus what you did. Claude writes first versions; **you run, test and report.**

### 6.1 Git for beginners (exact commands)

One-time setup (P3 creates the repo on GitHub as **public**, then adds P1 and P2 as collaborators):

```bash
git clone https://github.com/<team>/ecolabel.git
cd ecolabel
```

Every time you work:

```bash
git pull --rebase            # 1. get everyone's latest work FIRST
# ... edit files in YOUR folder only ...
git add extension/           # 2. add your folder (use your own folder name)
git commit -m "extension: badge shows predicted grade"
git pull --rebase            # 3. pull again just before pushing
git push                     # 4. share
```

- Commit **small and often** (every 30–60 min when something works).
- **Never commit** `.env` (API keys) or `data/raw/` (the CSV). They're in `.gitignore`.
- If `git pull --rebase` shows a conflict and you're unsure, **stop and call P1**. Don't force-push.

### 6.2 Team rhythm

- **Stand-up every 2 hours (5 minutes max), standing:** each person says (1) what works now, (2) what's next, (3) what blocks them.
- **Blocked for more than 30 minutes? Say it.** Asking costs 2 minutes; hiding it costs 2 hours.
- **Checkpoints** (section 7) are go / no-go moments. If we're behind, we cut features (section 7.2) instead of skipping sleep entirely.

---

## 7. The timeline

**H0 = when we start building** (tonight, around 23:00 on Dec 5). Adjust to the real deadline once the organisers confirm it. The plan assumes about 20 hours until submission.

| Time | P1: Lead | P2: Extension | P3: Product & Pitch |
|---|---|---|---|
| **H0 → H1**, setup | Everyone reads sections 0–3 of this playbook (20 min). Setup (section 8.0). Ask the organisers the Hour-0 questions. | | |
| **H1 → H4**, foundations | Notebook 02 (tables **+ cost regression, imputer, clustering, recommender**), `footprint.py`, `grading.py`, `/api/measure` | Site test (8.6.1), then manifest + static badge on the chosen site | API key works; `client.py` times one real call; `dashboard.html` with fake data |
| ✅ **Checkpoint 1 (H4)** | `curl` to `/api/measure` returns a grade | Badge visible next to the send button | SDK prints real timing |
| **H4 → H8**, core features | Task classifier + length predictor → `model.json`; `policy.py`, `tips.py` (chips), `/api/predict` | Debounced typing → `classify()` → badge + chips; **live meter**; reply timing → engine | SDK → `/api/measure`; dashboard reads `/api/stats` live |
| ✅ **Checkpoint 2 (H8)** | **Full flow works once:** type → badge → send → measured grade → dashboard. **P3 records a rough demo video right now** (insurance). | | |
| **H8 → H12**, sleep in shifts | Runs the evaluation (it runs on its own), then sleeps **H10–H13** | Sleeps **H8–H11**, then popup mode + offline fallback | Sleeps **H8–H11**, then README + DATA_DISCLOSURE + LICENSE |
| **H12 → H15**, results & polish | Results notebook → numbers for the slides; calibration values; *optional:* "Ask EcoLabel" if the core is solid | Robustness: no flicker, no crash when the page changes | Slides draft with real numbers |
| ✅ **Checkpoint 3 (H15)**, **FEATURE FREEZE** | No new features after this. Only bug fixes, slides, demo, rehearsal. | | |
| **H15 → H18**, ship | Bug fixes; Q&A drill for the team | Demo-proofing; backup plan ready (section 14) | **Final demo video**; fresh-laptop install test; pre-selection checklist |
| **H18 → H20**, submit & rehearse | **Submit at least 1 hour before the deadline.** Rehearse the pitch 3× with a timer. | | |

### 7.1 Sleep matters

Tired people write bugs and pitch badly (10 points go to presence and energy). Everyone gets **~3 hours** of sleep in shifts; **someone is always awake**. Set alarms.

### 7.2 Cut list: what to drop if we're behind (in this order)

1. "Ask EcoLabel" (local LLM) → skip it
2. E (the SDK) → skip it; run the evaluation with a minimal script or by hand
3. Second chat site → keep one site only
4. Cleaner-option display in the popup (keep the recommender in the notebook and on a slide)
5. Popup weekly summary
6. Dashboard charts → a simple table of events + totals is enough
7. Chip "apply" by inserting text → keep "copy to clipboard" only
8. Prompt tweak chips → keep only the thinking chip (drop this late; the jury will like the chips)

**Never cut:** the measured footprint, the A–E grade, the **live meter**, **the 4 ML components on the dataset** (jury requirement), the evaluation numbers, README / LICENSE / requirements, the recorded demo.

---

## 8. Step-by-step build guide

### 8.0 Setup (everyone, first hour)

1. Install: **Python 3.11+**, **Git**, **Google Chrome**, **VS Code**.
2. Clone the repo (section 6.1).
3. Create the Python environment:

```bash
python -m venv .venv
# Windows:   .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt`:

```
pandas
numpy
pyarrow
scikit-learn
datasets
fastapi
uvicorn
pydantic
openai
python-dotenv
matplotlib
jupyter
```

4. Put the CSV in `data/raw/master_environmental_dataset.csv`.
5. Copy `.env.example` to `.env` and paste the API key. **Never commit `.env`.**
6. **API key (P3):** create an account at the DeepSeek platform (api-docs.deepseek.com), top up a few dollars (our whole evaluation costs well under $5), and create a key.

> **DeepSeek API note (checked Dec 2026):** the old model names `deepseek-chat` / `deepseek-reasoner` were retired on 24 July 2026. Current models are the **V4** family, and thinking is switched with `"thinking": {"type": "enabled" | "disabled"}`, with effort levels (`low` / `high` / `max`). **Check the "Models & Pricing" page for the exact model name before coding.** Put it in one constant so it's easy to change.

### 8.1 P1: Build the tables (notebook `02_build_tables.ipynb`)

Start from `01_profiling.ipynb` (already done: cleaning function, 16 profiling steps). Produce these files in `data/derived/`:

| File | Contents | How |
|---|---|---|
| `host_factors.json` | PUE, CIF, WUE site/source per host; power and utilisation per size class | Latest snapshot, `groupby("Host")` / `groupby(["Host","Size"])` |
| `grade_thresholds.json` | CO₂ and water quintiles | Latest 30-day window, median per model × length, `quantile([.2,.4,.6,.8])` |
| `thinking_value.json` | Per task: score per reasoning level and CO₂ per level | GPT-5 family table (Finding 2) |
| `site_reference.json` | Reference TTFT and speed per site × mode | Section 5.2, later replaced by our measured values |
| `model_table.json` | Per model: host, size, quality per task (**after imputation**), CO₂/water per length, **eco-profile** | Recommender + profile badge |
| `cost_regression.json` | Per model/host: fixed "thinking" cost + cost per 100 answer tokens, R² | Linear regression per model (5.8 #1) |
| `ml_report.json` | Scores of the 4 ML components + the negative result | For the slides and README |

**Also in this notebook, the 4 ML components (section 5.8):**

```python
# 1) Thinking-vs-writing cost decomposition
from sklearn.linear_model import LinearRegression
E = recent.groupby(["Model", "Query Length"])["Mean Combined Energy (Wh)"].median().reset_index()
cost = {}
for model, g in E.groupby("Model"):
    if g["Query Length"].nunique() >= 3:
        lr = LinearRegression().fit(g[["Query Length"]], g["Mean Combined Energy (Wh)"])
        cost[model] = dict(fixed_wh=lr.intercept_, wh_per_100_tokens=lr.coef_[0] * 100,
                           r2=lr.score(g[["Query Length"]], g["Mean Combined Energy (Wh)"]))

# 2) Skill imputer (fill missing benchmark scores) — validate by hiding 20 % of known cells
from sklearn.experimental import enable_iterative_imputer  # noqa
from sklearn.impute import IterativeImputer
from sklearn.linear_model import BayesianRidge
skills_filled = IterativeImputer(estimator=BayesianRidge(), max_iter=20, random_state=0).fit_transform(skills)

# 3) Eco-profiles
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
Z = StandardScaler().fit_transform(np.column_stack([np.log(F.co2), np.log(F.ttft), np.log(F.tps), F.ii]))
F["profile"] = KMeans(4, n_init=20, random_state=0).fit_predict(Z)   # then name the 4 clusters by hand

# 4) Recommender: cosine similarity on skill vectors, keep candidates with ≥ 95 % task score and lower CO₂
```

**Done when:** the files exist, `footprint(61.6, "DeepSeek")` returns ≈ 8.5 g CO₂, and `ml_report.json` contains the 4 scores (R² ≈ 0.96, imputer error ≈ 7.3 vs 16.3, 4 named profiles, recommender coverage ≈ 91 %). **Status: ✅ built** (`notebooks/02_build_tables.ipynb`).

### 8.2 P1: The engine

Files: `footprint.py` (section 5.1 code), `grading.py` (section 5.3), `policy.py` (5.5), `tips.py` (5.7), `store.py` (SQLite), `api.py`.

```python
# engine/api.py  (skeleton)
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from .footprint import footprint
from .grading import grade
from .store import save_event, stats
from .policy import advise          # predict task, length, recommended mode
from .tips import make_tips

app = FastAPI(title="EcoLabel Engine")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SITES = {"deepseek": ("DeepSeek", "Large"), "claude": ("Anthropic", "Large")}

class MeasureIn(BaseModel):
    source: str                 # "browser" or "sdk"
    site: str                   # "deepseek" or "claude"
    mode: str                   # "thinking" or "no_thinking"
    ttft_s: float
    total_s: float
    output_chars: int = 0
    task: str | None = None

class PredictIn(BaseModel):
    text: str
    site: str
    mode: str

@app.post("/api/measure")
def measure(m: MeasureIn):
    host, size = SITES[m.site]
    fp = footprint(m.total_s, host, size)
    g = grade(fp, task=m.task, site=m.site, mode=m.mode)
    event = {**m.model_dump(), **fp, **g}
    save_event(event)
    return {**fp, **g, "tips": make_tips(m.task, m.site, m.mode, fp)}

@app.post("/api/predict")
def predict(p: PredictIn):
    return advise(p.text, p.site, p.mode)

@app.get("/api/stats")
def get_stats():
    return stats()

@app.get("/dashboard")
def dashboard():
    return FileResponse(Path(__file__).parent / "static" / "dashboard.html")
```

Run it:

```bash
uvicorn engine.api:app --reload --port 8000
```

Open http://localhost:8000/docs to test every endpoint in the browser, with no extra tool needed.

**Done when:** `/api/measure` with `{"source":"sdk","site":"deepseek","mode":"thinking","ttft_s":54,"total_s":62}` returns ≈ 8.5 g and grade **E**.

### 8.3 P1: Train and export the classifier (notebook `03_train_classifier.ipynb`)

1. **Load data** (the `datasets` library downloads from Hugging Face):

```python
from datasets import load_dataset
dolly = load_dataset("databricks/databricks-dolly-15k", split="train").to_pandas()
gsm   = load_dataset("openai/gsm8k", "main", split="train").to_pandas()
mbpp  = load_dataset("google-research-datasets/mbpp", "full", split="train").to_pandas()
# MATH (has difficulty levels 1-5): EleutherAI/hendrycks_math, configs: algebra, geometry, ...
```

2. **Map to our 6 labels** (section 5.4) and **write ~300 `rewrite_translate` and ~150 extra `code` prompts** with Claude's help (vary the wording; include some French). Save them as `data/derived/handmade_prompts.csv` and **list them in DATA_DISCLOSURE.md**.
3. **Balance** to ≈ 600–1,000 per class, split 80/20 with `stratify=y`.
4. **Train**, then report accuracy and the confusion matrix (it goes on a slide).
5. **Export** to `extension/model.json` with this function (tested, it matches the JavaScript below exactly):

```python
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True,
                      sublinear_tf=True, max_features=20000)
clf = LogisticRegression(max_iter=2000, class_weight="balanced")
clf.fit(vec.fit_transform(X_train), y_train)

def export(vec, clf, path):
    json.dump({
        "ngram_range": list(vec.ngram_range),
        "vocabulary": {k: int(v) for k, v in vec.vocabulary_.items()},
        "idf": [round(float(x), 6) for x in vec.idf_],
        "classes": [str(c) for c in clf.classes_],
        "coef": [[round(float(x), 6) for x in row] for row in clf.coef_],
        "intercept": [round(float(x), 6) for x in clf.intercept_],
    }, open(path, "w"))

export(vec, clf, "extension/model.json")
```

6. **Answer-length predictor (section 5.6):** on the same TF-IDF features, train `Ridge()` on Dolly-15k with target `log(number of words in "response")`. Export its coefficients to `model.json` too, under a `"length"` key. The JavaScript runner computes it with the same features (a dot product + intercept).
7. **Parity test with P2** (section 5.4): 20 prompts, same top label in Python and JavaScript.

**Done when:** accuracy is reported (aim for ≥ 85 %), `model.json` exists, and parity passes.

### 8.4 P3: The SDK

```python
# sdk/ecolabel_sdk/client.py  (skeleton)
import os, time, requests
from openai import OpenAI

DEEPSEEK_MODEL = "deepseek-v4-flash"     # ← CHECK the current name on api-docs.deepseek.com
ENGINE = "http://localhost:8000"

class EcoClient:
    def __init__(self, api_key=None):
        self.client = OpenAI(api_key=api_key or os.environ["DEEPSEEK_API_KEY"],
                             base_url="https://api.deepseek.com")

    def chat(self, prompt, thinking=False, verbose=True):
        t0 = time.perf_counter(); first = None; parts = []; usage = None
        stream = self.client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            stream=True,
            stream_options={"include_usage": True},
            extra_body={"thinking": {"type": "enabled" if thinking else "disabled"}},
        )
        for chunk in stream:
            if chunk.choices:
                d = chunk.choices[0].delta
                piece = getattr(d, "content", None) or getattr(d, "reasoning_content", None)
                if piece:
                    if first is None:
                        first = time.perf_counter()
                    if getattr(d, "content", None):
                        parts.append(d.content)
            if getattr(chunk, "usage", None):
                usage = chunk.usage
        total = time.perf_counter() - t0
        text = "".join(parts)
        result = requests.post(f"{ENGINE}/api/measure", json={
            "source": "sdk", "site": "deepseek",
            "mode": "thinking" if thinking else "no_thinking",
            "ttft_s": (first or time.perf_counter()) - t0, "total_s": total,
            "output_chars": len(text)}).json()
        if verbose:
            print(f"🏷  Grade {result['grade']} | {result['co2_g']:.2f} gCO₂e · "
                  f"{result['water_ml']:.0f} mL water · {total:.1f} s")
            for tip in result.get("tips", []):
                print(f"💡 {tip}")
        return text, result
```

`sdk/examples/study_bot.py` makes 3 calls (a translation with thinking ON, the same with thinking OFF, a math problem with thinking ON). This is Scene 2 of the demo.

**Done when:** `python sdk/examples/study_bot.py` prints 3 grades, and they appear on the dashboard.

### 8.5 P3: The live dashboard (`engine/static/dashboard.html`)

One HTML page, served at http://localhost:8000/dashboard, that **fetches `/api/stats` every 2 seconds** and shows:

- **Top cards:** total CO₂, water, energy; **CO₂ saved by following tips**; number of prompts.
- **Event table:** time, source icon (🌐 browser / 💻 SDK), task, mode, grade (coloured A–E badge), CO₂, water, seconds.
- **Scale-up box:** "If 1 million students followed these tips for a year → N tCO₂e = N transatlantic flights / M Olympic pools". Use the dataset's equivalence columns to get the conversion factors.
- **One chart** (Chart.js from `cdn.jsdelivr.net`): CO₂ per prompt, coloured by grade.

Use the Nutri-Score colours: A dark green `#038141`, B light green `#85BB2F`, C yellow `#FECB02`, D orange `#EE8100`, E red `#E63E11`.

**Done when:** an event sent from the SDK appears on the page within 2 seconds, without a manual refresh.

### 8.6 P2: The Chrome extension

#### 8.6.1 The site test (first 45 minutes; decides DeepSeek vs Claude)

For **chatgpt.com** (primary; claude.ai only if we add a second site). **`CLAUDE.md` §6 lists historical ChatGPT selectors to try first** (e.g. `#prompt-textarea`, `button[data-testid="send-button"]`, `button[data-testid="stop-button"]`, `[data-message-author-role="assistant"]`); confirm each one, and record them in `extension/SELECTORS.md`:

1. Open the site, log in, press **F12** (DevTools) → **Elements** tab → click the "select element" arrow.
2. Click on: (a) the **prompt box**, (b) the **send button**, (c) the **thinking toggle**, (d) a **reply message**. For each, write down a **stable selector**. Prefer `id`, `aria-label`, `data-*` attributes or `role` over long random class names like `.x7f3a`.
3. In the **Console** tab, test each selector: `document.querySelector('YOUR_SELECTOR')`. It must return the element.
4. Toggle thinking on/off: **which attribute changes?** (e.g. `aria-pressed="true"`, a class name). Write it down.
5. Send a prompt and watch the reply grow in the Elements tab: **what element contains the new reply text?**

**Pick the site where all 5 steps worked cleanly.** If both work, pick **DeepSeek** (its numbers are more striking and its thinking toggle is a simple on/off). Write the selectors into the top of `content.js`.

#### 8.6.2 Files

```json
// extension/manifest.json
{
  "manifest_version": 3,
  "name": "EcoLabel – Nutri-Score for AI prompts",
  "version": "0.1.0",
  "description": "See the carbon & water grade of your AI prompt before you send it.",
  "permissions": ["storage"],
  "host_permissions": ["https://chatgpt.com/*", "http://localhost:8000/*"],
  "background": { "service_worker": "background.js" },
  "content_scripts": [{
    "matches": ["https://chatgpt.com/*"],
    "js": ["classifier.js", "content.js"],
    "css": ["styles.css"]
  }],
  "action": { "default_popup": "popup.html" },
  "web_accessible_resources": [{
    "resources": ["model.json"],
    "matches": ["https://chatgpt.com/*"]
  }]
}
```

```javascript
// extension/classifier.js — runs the exported model in the browser (tested against Python: identical results)
function charWbNgrams(text, minN, maxN) {
  const words = text.toLowerCase().replace(/\s\s+/g, " ").split(/\s+/).filter(Boolean);
  const out = [];
  for (const raw of words) {
    const w = Array.from(" " + raw + " ");
    for (let n = minN; n <= maxN; n++) {
      let offset = 0;
      out.push(w.slice(offset, offset + n).join(""));
      while (offset + n < w.length) { offset++; out.push(w.slice(offset, offset + n).join("")); }
      if (offset === 0) break;
    }
  }
  return out;
}

function classify(model, text) {
  const [minN, maxN] = model.ngram_range;
  const counts = new Map();
  for (const g of charWbNgrams(text, minN, maxN)) {
    const idx = model.vocabulary[g];
    if (idx !== undefined) counts.set(idx, (counts.get(idx) || 0) + 1);
  }
  const feats = []; let norm = 0;
  for (const [idx, c] of counts) {
    const v = (1 + Math.log(c)) * model.idf[idx];
    feats.push([idx, v]); norm += v * v;
  }
  norm = Math.sqrt(norm) || 1;
  const scores = model.coef.map((row, k) =>
    feats.reduce((s, [idx, v]) => s + row[idx] * (v / norm), model.intercept[k]));
  const m = Math.max(...scores);
  const exps = scores.map(s => Math.exp(s - m));
  const z = exps.reduce((a, b) => a + b, 0);
  const probs = exps.map(e => e / z);
  const best = probs.indexOf(Math.max(...probs));
  return { label: model.classes[best], confidence: probs[best], probs };
}
```

```javascript
// extension/content.js  (skeleton — fill SELECTORS from the site test)
const SITE = location.host.includes("deepseek") ? "deepseek" : "claude";
const SELECTORS = {
  deepseek: { promptBox: "TODO", sendButton: "TODO", thinkToggle: "TODO", thinkOnAttr: "TODO" },
  claude:   { promptBox: "TODO", sendButton: "TODO", thinkToggle: "TODO", thinkOnAttr: "TODO" },
}[SITE];

let MODEL = null;
fetch(chrome.runtime.getURL("model.json")).then(r => r.json()).then(m => (MODEL = m));

// 1) Prediction while typing (debounced; never blocks sending)
let typingTimer = null;
document.addEventListener("input", (e) => {
  const box = e.target.closest?.(SELECTORS.promptBox);
  if (!box || !MODEL) return;
  clearTimeout(typingTimer);
  typingTimer = setTimeout(() => {
    const text = box.innerText || box.value || "";
    if (text.trim().length < 15) return hideBadge();
    const { label, confidence } = classify(MODEL, text);
    const mode = currentMode();
    showBadge(predictGrade(label, text, mode), adviceFor(label, confidence, mode, text));
  }, 400);
}, true);

// 2) Measure the reply after sending
let sendTime = null, firstTime = null, lastChange = null, observer = null, lastTask = null;
function onSend() {
  sendTime = performance.now(); firstTime = null; lastChange = null;
  const box = document.querySelector(SELECTORS.promptBox);
  lastTask = MODEL && box ? classify(MODEL, box.innerText || box.value || "").label : null;
  observer?.disconnect();
  observer = new MutationObserver(() => {
    const now = performance.now();
    if (firstTime === null) firstTime = now;    // first change after send ≈ first token
    lastChange = now;
  });
  observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  waitForEnd();
}
function waitForEnd() {
  const timer = setInterval(() => {
    if (lastChange && performance.now() - lastChange > 2000) {   // 2 s of silence = done
      clearInterval(timer); observer.disconnect();
      chrome.runtime.sendMessage({ type: "measure", payload: {
        source: "browser", site: SITE, mode: currentMode(), task: lastTask,
        ttft_s: (firstTime - sendTime) / 1000, total_s: (lastChange - sendTime) / 1000 }},
        (res) => showMeasured(res));             // res comes from the engine (or offline fallback)
    }
  }, 500);
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && e.target.closest?.(SELECTORS.promptBox)) onSend();
}, true);
document.addEventListener("click", (e) => {
  if (e.target.closest?.(SELECTORS.sendButton)) onSend();
}, true);

function currentMode() { /* read SELECTORS.thinkToggle + thinkOnAttr → "thinking" | "no_thinking" */ }
// TODO: showBadge, hideBadge, showMeasured, predictGrade, adviceFor (copy the rules from engine/policy.py)
```

```javascript
// extension/background.js — talks to the engine (content scripts can't reliably call localhost themselves)
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "measure") {
    fetch("http://localhost:8000/api/measure", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(msg.payload) })
      .then(r => r.json()).then(sendResponse)
      .catch(() => sendResponse(offlineFootprint(msg.payload)));   // engine not running → local formula
    return true;   // keep the channel open for the async response
  }
});
// TODO: offlineFootprint() = the same formula as engine/footprint.py, in JavaScript
```

```javascript
// extension/content.js — live meter (add inside onSend, after observer.observe(...))
const RATE = { deepseek: { wh: 0.2298, co2: 0.1379, ml: 1.60 },     // per second, Large model, from the dataset
               claude:   { wh: 0.2063, co2: 0.0619, ml: 1.09 } }[SITE];
const meter = setInterval(() => {
  const t = (performance.now() - sendTime) / 1000;
  const fp = { energy_wh: t * RATE.wh, co2_g: t * RATE.co2, water_ml: t * RATE.ml };
  showLive(t, fp, gradeOf(fp));          // gradeOf = the same A–E rule as engine/grading.py
}, 500);
// stop it in waitForEnd():  clearInterval(meter)  → then show the measured grade
```

```javascript
// extension/content.js — applying a tweak chip
function applyChip(phrase) {
  const box = document.querySelector(SELECTORS.promptBox);
  box.focus();
  const ok = document.execCommand("insertText", false, " " + phrase);   // works in most rich text boxes
  if (!ok) { navigator.clipboard.writeText(phrase); toast("Copied: paste it at the end of your prompt"); }
  box.dispatchEvent(new Event("input", { bubbles: true }));             // → the predicted grade recalculates
}
```

> **Known simplification:** the MutationObserver watches the whole page, so other page changes (e.g. a spinner) can trigger "first change". Once the site test shows **which element holds the reply**, observe that element instead. It's more accurate.

#### 8.6.3 Load and debug

1. Chrome → `chrome://extensions` → switch on **Developer mode** (top right) → **Load unpacked** → select the `extension/` folder.
2. After **every** code change: click the **reload ↻** icon on the extension card, **then reload the chat page**.
3. Where errors show up:
   - `content.js` → DevTools **Console** of the chat page;
   - `background.js` → the "**service worker**" link on the extension card;
   - the popup → right-click the popup → **Inspect**.
4. Use `console.log("[EcoLabel]", ...)` everywhere, and filter the console by `EcoLabel`.

**Done when:** typing shows a predicted badge **and chips**; clicking a chip updates the grade; **the live meter climbs during generation**; after the reply, the badge shows the measured grade; the event appears on the dashboard.

#### 8.6.4 The popup (backup that always works)

`popup.html`: a text area, a site selector (DeepSeek / Claude), a mode toggle and a **"Get label"** button. It runs `classify()` locally and shows grade + tips. **If the chat site breaks on stage, we demo from the popup.**

### 8.7 P1: Evaluation

See section 9. Script: `eval/run_eval.py`. Output: `eval/results/*.csv` + `notebooks/04_evaluation.ipynb` charts for the slides.

### 8.8 P3: README template

```markdown
# EcoLabel — the Nutri-Score for AI prompts 🟢🟡🔴
One-line description + screenshot/GIF.

## The problem (3 lines)
## What EcoLabel does (3 bullets: before / after / thinking advice)
## Results (the 3 headline numbers from our evaluation + baseline definition)
## Architecture (the diagram from section 4.1)
## Quick start
1. Requirements: Python 3.11+, Chrome
2. git clone ... && cd ecolabel
3. python -m venv .venv && activate && pip install -r requirements.txt
4. Put master_environmental_dataset.csv in data/raw/
5. cp .env.example .env  (add your DeepSeek API key, only needed for the SDK/evaluation)
6. uvicorn engine.api:app --port 8000      → dashboard at http://localhost:8000/dashboard
7. Chrome → chrome://extensions → Developer mode → Load unpacked → extension/
8. Open chatgpt.com and start typing
9. SDK demo: python sdk/examples/study_bot.py
## Reproduce our results
notebooks/01 → 02 → 03 → 04 (in order), eval/run_eval.py
## Data & methodology
Built on master_environmental_dataset.csv (How Hungry is AI?, Jegham et al., arXiv:2505.09598). External data: see DATA_DISCLOSURE.md
## Limitations (be honest: browser timing includes network delay, dataset models are older, etc.)
## Team · Licence (MIT)
```

**Fresh-laptop test (P3, Phase 4):** follow the README **exactly** on a laptop that has never run the project. Every step that fails gets fixed in the README.

### 8.9 P3: Recording the demo video

- Tool: **OBS Studio** (free) or Windows **Win + Alt + R** (Xbox Game Bar) or Mac **Cmd + Shift + 5**.
- 1080p, close notifications, zoom the browser to 125 % so text is readable, mouse movements slow.
- **2–3 minutes**, following the demo script (section 11.3), with voice-over or captions.
- Upload to YouTube (unlisted) or Google Drive (anyone with the link), and put the link in the README.
- **Record a rough version at Checkpoint 2, and the final version in Phase 4.**

---

## 9. Evaluation: proving it works

This section produces the **"Results"** slide, the numbers that earn the 25 implementation points and answer the brief's "compared with a clearly defined baseline".

### 9.1 Test set (`eval/prompts.jsonl`, about 80 prompts)

| Task group | # | Source | How quality is judged |
|---|---|---|---|
| Math (grade-school) | 20 | GSM8K **test** split | **Automatic:** the final number must match the answer after `####` |
| Rewrite / translate | 20 | Our handmade prompts (**not** used in classifier training) | LLM judge, pairwise |
| Summarise | 20 | Dolly-15k `summarization` (with context) | LLM judge, pairwise |
| Factual Q&A | 20 | Dolly-15k `closed_qa` (with context) | LLM judge, pairwise |

> Use prompts the classifier **never saw in training** (hold them out first). Otherwise the results are inflated, and a sharp judge will ask.

### 9.2 Procedure

1. Run **every** prompt twice through the SDK: **thinking ON** and **thinking OFF**. Store the answer, time, tokens, CO₂, water. **Save after each call**, so a crash doesn't lose everything.
2. **Quality:**
   - Math: exact match against GSM8K's answer.
   - Text tasks: a **pairwise LLM judge**. Show both answers in **random order** (to avoid position bias), then ask: *"Which answer better fulfils the request? Reply A, B, or TIE."* "OFF kept quality" = OFF wins or ties.
3. Compare **policies** on the same prompts:
   - **Baseline:** always thinking ON.
   - **EcoLabel:** the mode our classifier + policy recommends for each prompt.
   - *(Optional)* **Always OFF**, to show that blindly turning thinking off hurts math, so advice matters.

### 9.3 Metrics to report (fill in this table; it goes on the slides)

| Metric | Baseline (always ON) | EcoLabel policy | Change |
|---|---|---|---|
| Total CO₂ (g) | | | **−__ %** |
| Total water (mL) | | | **−__ %** |
| Total waiting time (s) | | | **−__ %** |
| Math accuracy | | | |
| Text tasks: quality kept (OFF ≥ ON) | — | __ % | |
| **Harmful-advice rate** (advice lowered quality) | — | __ % | target ≤ 5 % |
| Classifier accuracy (held-out) | — | __ % | |

### 9.3b Without an API key: the by-hand version

If we don't get an API key, run **10–15 prompts by hand** on chatgpt.com (a mix of translation, summary and math), each in **Thinking** and in **Instant**. The extension measures time, CO₂ and water automatically, and the dashboard stores the events. Judge quality by reading the answers side by side; write the verdict in a sheet. It's a smaller sample, so say so on the slide, but **the numbers are real measurements.**

### 9.4 Practical notes

- **Cost:** about 160 generation calls + about 60 judge calls. Typically **a few dollars at most** (check current pricing). The evaluation is also how we **calibrate** the reference times in section 5.2.
- **Time:** run it in the background during the sleep shift (H8–H12). Use `time.sleep(1)` between calls to avoid rate limits.
- **Be honest:** if OFF loses quality on some task, **say so and show it.** "Our advice says keep thinking ON for math, and the data proves why" is a *strength*.

---

## 10. Submission checklist

**Pre-selection (all must be ✅):**

- [ ] Public GitHub repo; the link opens in an incognito window
- [ ] README: description, install, run, reproduce, results, limitations
- [ ] `requirements.txt` + `LICENSE` (MIT)
- [ ] Prototype launches on a fresh laptop following the README
- [ ] **Recorded demo** uploaded; link in the README and in the submission
- [ ] Slides submitted (PPTX/Google Slides **and** a PDF export)
- [ ] Theme fit is obvious in the first slide and the README
- [ ] The README states we use `master_environmental_dataset.csv` and how

**Quality checks:**

- [ ] `DATA_DISCLOSURE.md` lists: Dolly-15k (CC-BY-SA-3.0; task classifier + length predictor), GSM8K (MIT), MATH (MIT) if used, MBPP (CC-BY-4.0), our handmade prompts, the open-source LLM's name and licence if "Ask EcoLabel" is built, and the How Hungry is AI paper as the methodology source
- [ ] No API keys in the repo (search the code for `sk-`)
- [ ] Every number on the slides is traceable to a notebook or results file
- [ ] Repo has a clear first screen: title, one-line pitch, screenshot/GIF, results
- [ ] **Submitted at least 1 hour before the deadline**

---

## 11. The pitch

### 11.1 Structure (adjust to the real pitch length; assume about 6 min + Q&A)

| Time | Part | Speaker | Content |
|---|---|---|---|
| 0:00–0:45 | **Hook + problem** | P3 | "Every prompt has a footprint you can't see." The thinking tax in one number. |
| 0:45–1:15 | **Insight** | P3 | Footprint = time × power → **Greener = Faster** |
| 1:15–1:45 | **Solution** | P3 | EcoLabel: before / after / thinking advice; two users |
| 1:45–4:00 | **Live demo** | **P2** drives, P3 narrates | Scenes 1–3 (section 11.3) |
| 4:00–5:00 | **How it works + AI on the dataset + results** | **P1** | Architecture, the 4 ML components with their scores, evaluation numbers vs baseline |
| 5:00–5:40 | **Impact + business** | P3 | Scale-up equivalents, who pays, next steps |
| 5:40–6:00 | **Close** | P3 | "How Hungry is AI measured it. EcoLabel acts on it." |

### 11.2 Slides (about 12, plus backups)

1. **Title.** EcoLabel: the Nutri-Score for AI prompts. Team names. Visual: the A–E label.
2. **The invisible cost.** One big number: *"Same question on ChatGPT: Thinking = 2.7 g CO₂ and ~40 s. Instant = 0.37 g and ~5 s."* (GPT-5 levels on Azure, from the dataset)
3. **The insight: Greener = Faster.** The GPT-5 levels table (Finding 3) as a simple bar chart.
4. **Thinking only pays off sometimes.** Math: huge gain. Science, tool use: low effort is enough. (Finding 2, simplified)
5. **EcoLabel.** Screenshots: predicted grade + chips while typing, the live meter, the measured grade. Three bullets.
6. **Who it's for.** Amira (extension) and Youssef (SDK). One line each.
7. **→ LIVE DEMO** (a single slide with just "Demo" so the switch is smooth)
8. **How it works.** Architecture diagram (section 4.1, simplified). Peer-reviewed formula; the prompt never leaves the browser.
9. **AI trained on your dataset.** The 4 ML components as 4 tiles, each with its score: cost decomposition (R² 0.96), imputer (−55 % error), eco-profiles (4 profiles), recommender (alternative for 91 % of cases, −46 % CO₂). Plus Finding 6 as a mini chart: "thinking = fixed 18 Wh, writing = same cost per word".
10. **Results vs baseline.** The section 9.3 table as 3 big numbers + quality kept + harmful-advice rate.
11. **Impact & business.** "1 million students × 20 prompts/day following the tips = N tCO₂e/year = N flights." Business model in 3 lines.
12. **Close.** Tagline + GitHub QR code + "Thank you".

**Backup slides** (after "Thank you", only for Q&A): methodology formula; data traps we handled; comparison with existing tools (section 2.7); limitations; classifier confusion matrix; **the negative result** (unseen-model prediction ≈ baseline); eco-profiles table.

**Slide rules:** max 15 words of text per slide, big numbers, Nutri-Score colours, one idea per slide, the same font everywhere.

### 11.3 Demo script (Amira's story)

**Setup before going on stage:**

- Engine running.
- Dashboard open in one window.
- Chat site logged in, in a second window, side by side.
- Thinking mode ON.
- Terminal ready with `python sdk/examples/study_bot.py` typed but not run.
- The prompts copied into a notepad file.
- **Phone hotspot ready in case the Wi-Fi fails.**

**Scene 1: the student in the browser (about 75 s)**

1. *"Meet Amira, an engineering student who uses AI all day."* She types: *"Translate this paragraph into French: …"*
2. **While she types:** predicted **E**, profile badge 🧠 *Heavy thinker*, and two chips: *"Switch to Instant: −86 % CO₂, ~7× faster"* and *"Only the translation: −X %"*.
3. She sends anyway. **The live meter climbs** while ChatGPT thinks: seconds, grams, millilitres, grade going C → D → E. *(Pause and let the jury watch it.)* The **measured grade** appears, and the **dashboard updates live**.
4. She switches to Instant and clicks the "only the translation" chip and the predicted grade improves instantly. She sends: the meter **barely moves**, and the answer arrives in seconds. The dashboard shows the saving.
5. She types a hard math problem: the badge says *"This is hard math: thinking is worth it here."* → *"EcoLabel isn't anti-AI. It's pro-smart-AI."*

**Scene 2: the AI behind it (about 45 s)**: pick ONE version

- **Default (no SDK):** on the dashboard, show the "AI on your dataset" panel: the thinking-vs-writing cost chart (*"thinking adds a fixed 18 Wh; writing costs the same per word"*), Amira's model's eco-profile, and the greener alternative the recommender found.
- **If E was built:** *"Amira is building a study-bot for her club."* Run `study_bot.py`: 3 grades + tips print in the terminal, and the **same dashboard** fills with 💻 entries.
- **If "Ask EcoLabel" was built:** type *"Which model is greenest for coding?"* and the local LLM answers with numbers pulled from the dataset.

**Scene 3: the impact (about 30 s)**

7. Dashboard totals, then the results slide: *"On 80 test prompts, following EcoLabel cut CO₂ by X % and waiting time by Y %, while keeping Z % of quality."*

**If something breaks:**

- Chat site broken → use the **popup** (paste the prompt).
- Engine down → the extension's offline mode still grades.
- Everything broken → play the **recorded demo video**.

**Never debug live on stage.** Say *"let me show you the recording"* and move on.

### 11.4 Presence & energy (10 points; cheap to win)

- Stand up straight, look at the judges (not the screen), speak **slower and louder** than feels natural.
- **Smile** when you say the tagline. Show you care about the problem.
- Each speaker knows their part **by heart** and the hand-over sentence to the next person.
- **Rehearse 3 times with a timer**, at least once in front of someone outside the team.
- Hands: hold the clicker, or keep them still. No pockets.

---

## 12. Q&A preparation

**P1 answers technical questions, P3 answers business/impact, P2 answers extension/demo questions.** Answer in 2–3 sentences, then stop.

| Likely question | Answer |
|---|---|
| **Is this data reliable?** | It comes from a peer-reviewed framework ("How Hungry is AI?"). They check their numbers against industry figures: GPT-4o 0.42 Wh estimated vs 0.34 Wh stated by OpenAI's CEO, and Mistral Large 2 1.09 g vs 1.14 g in Mistral's own lifecycle report. Close, not exact. We show uncertainty ranges on the label for that reason. |
| **Where is the AI working on our dataset?** | Four ML components trained on it: a regression that splits each model's energy into thinking cost and writing cost (R² 0.96); an imputer that fills its 65 missing benchmark scores (55 % lower error than a simple average); a clustering into 4 eco-profiles; and a similarity-based recommender for greener alternatives. Each powers a feature. |
| **Did anything not work?** | Yes: predicting the footprint of models we never saw, from their traits, gave no real gain over a simple baseline (59 % vs 63 % typical error). Speed depends on the provider's servers, which is why we measure live instead of guessing. |
| **Why not use an LLM for the tips?** | Speed and cost. The chips run in about 5 ms in the browser with small ML models plus phrases; an LLM would take seconds and use energy itself. An LLM is only used, optionally, for open questions ("Ask EcoLabel"), running a small open model locally. |
| **Why not train an ML model to predict the grade?** | The footprint is already a validated physical formula. Training ML to imitate an equation would add error and no value. The grade is a transparent points rule, like the real Nutri-Score. We use ML only where information is missing before sending: the task type. |
| **Doesn't the extension slow users down?** | No. It never blocks Enter, and the label is ready before they finish typing (about 5 ms). Following the advice makes them **faster**: GPT-5 high takes 97 s to start answering vs 8 s in low mode. Greener = faster. |
| **How is this different from existing carbon trackers?** | Existing trackers count **after** the fact, usually from text length. We advise **before** sending, we tell users **when thinking is worth it** using benchmark data, and we **measure real response time**, which catches hidden thinking that token counting misses. |
| **And from EcoLogits?** | EcoLogits estimates API-call impact for developers. We add the A–E grade, task-aware thinking advice and measured latency, and we cover everyday users in the browser, not only developers. |
| **The models in the dataset are older than today's.** | Our live footprint only needs measured time and the host's factors (grid, PUE, water), not a per-model lookup. So it stays valid when DeepSeek ships V4. Where we use dataset benchmarks (the thinking-value table), we say so. |
| **How accurate is the browser timing?** | It includes network delay, so it slightly over-estimates server time. That's a known, conservative bias. The SDK uses API streaming timing, which is more precise. |
| **How did you validate the advice doesn't hurt quality?** | 80 held-out prompts, each run with thinking on and off: math graded automatically, text tasks by a blind pairwise judge. Harmful-advice rate: X %. (Use the real number.) |
| **Why A–E thresholds at those values?** | They're the quintiles of all model × length combinations in the dataset. Data-driven, not chosen by us. |
| **Privacy?** | The prompt is classified **inside the browser**; only timing and the task label go to the engine, never the text. |
| **What about French/Arabic prompts?** | Character-based features handle some French; we added French examples. Full multilingual support (a multilingual embedding model) is our next step. |
| **Why would people care?** | The same reasons people read Nutri-Scores and energy labels: it's quick, visual, and saves them time. For developers and companies, fewer thinking tokens also means a **lower API bill**, since reasoning tokens are billed. |
| **Rebound effect: people just use AI more?** | Possible. Labels make the cost visible, which is the precondition for any reduction. The dashboard lets organisations track total use, not just per-prompt efficiency. |
| **Why ChatGPT?** | It's the most used AI chat, its Instant/Thinking switch matches the dataset's GPT-5 reasoning levels exactly (minimal → high), and its hosting (Azure) is in the dataset. On a short query, Thinking is 2.7 g CO₂ vs 0.37 g for Instant. Adding other sites only means mapping their host (DeepSeek and Claude are already mapped). |
| **What would you do with more time?** | More sites, multilingual classifier, user study measuring behaviour change, organisation accounts, publishing on the Chrome Web Store. |
| **How do you make money?** | Free extension for adoption; paid team dashboard for universities/companies that need to report and reduce AI-related emissions; the SDK is open source with a paid hosted analytics tier. (Section 13) |

---

## 13. Business side

### 13.1 Value proposition

- **Users:** *"Know the cost of your prompt before you send it, and get answers faster."*
- **Developers:** *"See which API calls waste carbon, time and money, in one line of code."*
- **Organisations:** *"Measure and reduce your AI footprint, with numbers you can report."*

### 13.2 Model (keep it simple and believable)

| Tier | For | Price idea | What they get |
|---|---|---|---|
| **Free** | Students, everyday users | Free | Extension, personal stats |
| **Open-source SDK** | Developers | Free | Labels + logs locally |
| **Team / Campus** | Universities, companies | Per seat per month | Shared dashboard, monthly report for sustainability reporting, policy settings (e.g. "thinking OFF by default for rewrite tasks") |

**Why organisations pay:** reasoning tokens are billed, so cutting unnecessary thinking **cuts API costs too**. Plus growing pressure to report emissions (e.g. EU sustainability reporting rules), and AI usage is a new, unmeasured category.

### 13.3 Go-to-market

1. **GDSC and university clubs** (start with the hackathon community itself) → students install the extension.
2. Universities adopt the **Campus** dashboard for their sustainability reports.
3. Developers find the SDK on GitHub/PyPI; companies upgrade to **Team**.

### 13.4 Impact KPIs we'd track

CO₂, water and time avoided per user per month; % prompts where advice was followed; quality complaints (harmful-advice rate).

---

## 14. Risks and backup plans

| Risk | Likelihood | Backup plan |
|---|---|---|
| Chat site changes its page / selectors break | Medium | Popup mode; recorded video; prefer stable attributes (`aria-*`, `data-*`) |
| Engine not running on a judge's laptop | Medium | Extension has an **offline mode** (formula in JS) |
| API key / credits / rate limits | Low–Medium | Top up early; run the evaluation early; cache results; `time.sleep` between calls |
| Venue Wi-Fi blocks sites or is slow | Medium | Phone hotspot; recorded video |
| Classifier wrong on odd prompts | Medium | Only show tips when confidence ≥ 0.70; report the harmful-advice rate honestly |
| Running out of time | High (it's a hackathon) | Cut list (section 7.2); **feature freeze at H15** |
| A teammate stuck for hours | Medium | 30-minute rule; stand-ups every 2 h |
| Demo laptop issues on stage | Low | Two laptops ready with everything installed; video on a USB stick |

---

## 15. Glossary for beginners

| Term | Meaning |
|---|---|
| **LLM** | Large Language Model: the AI behind ChatGPT, Claude, DeepSeek |
| **Prompt** | What you type to the AI |
| **Token** | A piece of a word (~4 characters in English). Models read and write in tokens. |
| **Thinking / reasoning mode** | The model "thinks" (writes hidden reasoning) before answering. Better on hard tasks, slower and more energy-hungry. |
| **TTFT** | Time To First Token: how long until the answer starts appearing (includes thinking) |
| **Tokens per second (TPS)** | How fast the answer is written |
| **Wh** | Watt-hour, a unit of energy. A phone charge is about 10–15 Wh. |
| **gCO₂e** | Grams of CO₂-equivalent emissions |
| **PUE** | Power Usage Effectiveness: data-centre overhead. 1.2 means 20 % extra for cooling and so on. |
| **WUE** | Water Usage Effectiveness: litres of water per kWh (on site for cooling; at source for power plants) |
| **CIF** | Carbon Intensity Factor: kg CO₂ per kWh of the local electricity grid |
| **Baseline** | What we compare against (here: thinking always ON) |
| **Pareto front** | The models nobody beats on both quality and carbon at the same time |
| **Quintile** | Splitting values into 5 equal-sized groups (→ grades A–E) |
| **Classifier** | An ML model that puts text into categories (here: task type) |
| **Regression** | An ML model that predicts a number (here: energy from answer length; answer length from the prompt) |
| **R²** | How well a regression fits: 1 = perfect, 0 = no better than the average |
| **Imputation** | Filling in missing values with predictions from the other values |
| **Clustering (k-means)** | Grouping similar items automatically without labels (here: models into 4 eco-profiles) |
| **Cosine similarity** | A measure of how alike two lists of numbers are (here: two models' skill profiles) |
| **Live meter** | The footprint counter that ticks up every 0.5 s while the answer is generated |
| **Ollama** | Free tool to run open-source LLMs on your own laptop |
| **TF-IDF** | A way to turn text into numbers based on how distinctive its character patterns are |
| **Logistic regression** | A simple, fast, explainable classifier |
| **API** | A way for programs to talk to each other (e.g. our SDK calls DeepSeek's API) |
| **SDK** | Software Development Kit: a library developers install to use a service |
| **FastAPI** | A Python library to build web APIs quickly |
| **Chrome extension (Manifest V3)** | A small program added to Chrome. MV3 is the current format. |
| **Content script** | The part of an extension that runs inside a web page |
| **Service worker / background script** | The part of an extension that runs in the background (used to call our engine) |
| **DOM / selector** | The page's structure / a "search query" that finds one element on it |
| **Debounce** | Waiting for a pause (e.g. 400 ms) before reacting, instead of reacting to every keystroke |
| **MutationObserver** | Browser feature that tells us when the page changes (used to time the reply) |
| **LLM judge** | Using an AI model to compare two answers (blind, in random order) |
| **Harmful-advice rate** | % of cases where following our advice would have lowered quality |

---

## 16. Sources

- Jegham, N., Abdelatti, M., Koh, C. Y., Elmoubarki, L., Hendawi, A. *How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference.* arXiv:2505.09598 (v6, Nov 2025). https://arxiv.org/abs/2505.09598
- MindShift 3.0 Challenge Brief (GDSC ENET'Com), `Cahier_des_charges_MindShift3.0_GDSC_EN.pdf`
- Artificial Analysis (the upstream source of the performance and benchmark data). https://artificialanalysis.ai
- DeepSeek API documentation: models, thinking mode, deprecation of old model names. https://api-docs.deepseek.com
- Training data (Hugging Face): `databricks/databricks-dolly-15k` (CC-BY-SA-3.0), `openai/gsm8k` (MIT), `EleutherAI/hendrycks_math` (MIT), `google-research-datasets/mbpp` (CC-BY-4.0)
- EcoLogits (GenAI Impact): https://github.com/genai-impact/ecologits
- Existing carbon-tracker extensions (Chrome Web Store / Firefox Add-ons): InferenceCarbon, AI Wattch, My AI Impact, GreenQuery, Eco Prompt; research prototypes GPTFootprint (arXiv:2505.24107) and PromptFootprint
- Our profiling notebook: `notebooks/01_profiling.ipynb` (all dataset numbers in this playbook come from it or from the same cleaned data)

---

*Last updated: Dec 6, 2026, 00:50 (ChatGPT as primary site; Claude Code handover in CLAUDE.md / TASKS.md). Update sections 7 and 9.3 as the hackathon goes on.*
