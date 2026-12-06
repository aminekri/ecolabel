# Labelling guide: the task of a ChatGPT prompt (T19L)

Each prompt gets **one** of 8 labels: the 7 the classifier predicts, plus `other` (dropped from training). The label says **what the user wants the model to do**, not the topic. The first 7 are the definitions of CLAUDE.md §4.4; the rules below are the judgement calls made while labelling the 1,800 prompts, so that two people give the same label.

| Letter | Label | The user wants… | Typical examples |
|---|---|---|---|
| M | `math` | a **calculation or a problem with a definite answer**: arithmetic, algebra, calculus, probability and statistics exercises, accounting / finance calculations, logic and grid puzzles, decoding binary, proofs of mathematical statements | "Solve 3x+5=20", "journal entries for these transactions", "prove n^(1/n) ∈ Θ(1)", "what square are you in now?" |
| C | `code` | **code or IT help**: write, fix or explain code; SQL / Excel / VBA formulas; a pasted error message or stack trace; HTML pages; shell, config and DevOps questions; "how do I … in Python" | "fix this function", `NullPointerException at …`, "make a dockerfile" |
| H | `factual_hard` | an answer that needs **multi-step reasoning or expert knowledge**: science, medicine, law, economics, engineering estimates, "why exactly", multi-part questions, analysis of a text or an argument, derivations of physical laws | "Is a current-account deficit always bad?", "derive Snell's law", "compare EMA and FDA rules for biosimilars" |
| S | `factual_simple` | a **lookup or explanation a well-read person gives directly**: definitions, trivia, quick how-to, multiple-choice and true/false quiz questions, a recommendation of something that exists (a game, a tool, a place), short everyday advice | "What is the capital of Australia?", "Which of these is correct? A B C D", "good restaurants in Manhattan" |
| R | `rewrite_translate` | a **GIVEN text transformed**, with no new content: translate, paraphrase, correct, proofread, change the tone or style, shorten, format references, "improve / edit this" | "Translate to Arabic: …", "rewrite this email to be friendlier", "correct the grammar" |
| U | `summarize_extract` | information **taken out of a GIVEN text**: summary, key points, a title or heading for a text, extract fields or JSON, classify or judge the text (e.g. "was this written by an AI?"), answer questions about a pasted passage | "Summarize in 4 sentences: …", "extract the dates to JSON" |
| W | `writing_brainstorm` | **new content**: stories, fan fiction, role-play scenes and dialogue, scripts, poems and songs, essays, articles, emails / letters / posts from scratch, SEO descriptions, lesson and course plans, lists of ideas / names / titles, image-prompt generation, "what if" scenarios, worldbuilding | "Write a story about…", "give me 10 names for…", "draft a cover letter" |
| O | `other` | **no task** for the product: greetings and chit-chat ("hi", "are you there?"), questions about the assistant, jailbreak or role-play *set-up* prompts with no real request, fragments, gibberish or pasted text with no recognisable request, things the model cannot do (live data, images, licence keys) | "hello", "what model are you?", "ignore all previous instructions…" |

## Judgement calls (apply them in this order)

1. **A visible instruction beats the topic.** "Translate this paper on genetics" is `rewrite_translate`, not `factual_hard`.
2. **Given text → R or U; new content → W.** Changing the wording of a text you were given is `rewrite_translate`; shrinking it or pulling facts out of it is `summarize_extract`; "expand on this" or "continue the story" adds new content, so `writing_brainstorm`.
3. **Stories, role-play and fan fiction are `writing_brainstorm`** even when long and not phrased as a request (a pasted scene to continue).
4. **Recommendations**: of things that already exist (a game, a tool) → `factual_simple`; of things to *invent* (names, ideas, slogans) → `writing_brainstorm`.
5. **Proofs**: of a mathematical statement → `math`; of a physical law or a computer-science theorem → `factual_hard` is accepted too (both advise Thinking, so this boundary does not matter for the product).
6. **Code vs software how-to**: programming, scripts, formulas, errors and server / config questions → `code`; using an ordinary application (Word, a video editor) → `factual_simple`.
7. **Quizzes** (multiple choice, true/false) → `factual_simple`, unless a calculation is needed → `math`.
8. **Pasted text with no visible request**: give the most likely task if the text itself shows it (e.g. an email draft to polish → `rewrite_translate`); if nothing shows it → `other`. These are the least reliable labels.
9. **The Midjourney "prompt generator" template** (one prompt used thousands of times) is `writing_brainstorm`. The 302 labelled copies were labelled by their first words, not read one by one.

## How the 1,800 labels were made

* Labeller: **Claude Code**, alone (CLAUDE.md §4.4), reading the first 200 and last 70 characters of each prompt (the whole prompt if it is shorter). Long prompts whose instruction sits in the middle are therefore the weakest labels.
* The labels are in `data/external/wildchat_labels.csv`, keyed by `conversation_hash` (no prompt text is committed).
* The spot-check (`python scripts/check_labels.py --make`, then `python scripts/check_labels.py FILLED.csv`) is done by P2 / P3 blind: they see the prompt, not Claude's label.
