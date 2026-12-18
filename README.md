# Budget Déjà Vu

**Tracking 21,787 federal budget projects across Nigeria's 2020–2023 budgets with SubQ Savant, to flag patterns worth asking about. The open-source pipeline can be run on any country, state or city.**

Live demo: [https://budget-dejavu.apps.grok.bot](https://budget-dejavu.apps.grok.bot)

> **A flag is a question with evidence, not an accusation. An allocation is not money spent.**
> Budget Déjà Vu only reads what the official budget documents say. A flagged project may have a perfectly ordinary explanation, such as funding moving to another source.

---

## The problem, in plain words

Every year the federal budget lists thousands of projects: roads, dams, hospitals, schools. Many of them come back year after year, but often with a **new project code**, a **reworded title** or a **very different amount**. For example, in Works and Housing only 65 of the 1,845 project codes in 2021 were carried over from 2020, and only 8 carried over from 2021 to 2022.

So if a journalist or citizen searches for a project by its code or its exact name, they lose the trail. Budget Déjà Vu follows each project across the four budgets and puts its full history on one page, with **every figure linked to the exact page of the official PDF** it came from. It then points out patterns that are worth a question, for example:

- a project marked ONGOING in every budget whose allocation falls by more than 90%
- a project that disappears for a year and then comes back
- a project whose allocation suddenly jumps

### Who uses this

Journalists, civic budget watchdogs (such as BudgIT or Tracka), lawmakers, and ordinary citizens can search any road, school, hospital, or state and get its 4-year funding trail with exact official PDF page receipts in seconds — instead of spending weeks digging through thousands of budget pages by hand. Because the pipeline is open source, reporters and researchers in any other country, state, or city can run it on their own government's multi-year budgets too.

## How SubQ Savant's long context is used

**Savant does the matching itself.** It is not just writing summaries of matches found by code.

**Why one large context beats small pieces.** The hard part is that the same project can look different from one year to the next. If you split the budgets into small chunks, or first fetch a shortlist of "similar" lines with search or embeddings, the right earlier line may never be in front of the model, and a look-alike (a different section of the same road, a different phase) may be. So instead:

1. For each ministry, **every budget year of that ministry goes into one prompt**: up to **7,874 lines and 540,505 tokens per call** for Works and Housing.
2. Each call asks about a batch of 250 "anchor" lines: *which line in an earlier year, if any, is this the same project as?* Every answer is made with the whole ministry, across all years, in view, so Savant can follow a chain of predecessors without anyone guessing search queries.
3. Savant repeats the first words of both titles in each answer. Plain code then checks that echo, checks that the IDs exist and that the years make sense, and rejects answers that do not hold up. Code also parses the PDFs and links lines whose code is unchanged. **The cross-year matching across changed codes and titles is done by Savant.**
4. Because every call shares the same context, it is cached: about 81% of prompt tokens were cache hits.

### Receipts (from `site-src/data/meta.json`, also shown on the site's Methods page)

| Ministry | Years | Budget lines | Context per call (tokens) | Calls | Prompt tokens | Links missed by exact code-or-title matching |
|---|---|---|---|---|---|---|
| Works and Housing | 2020–2023 | 7,874 | 540,505 | 31 | 16,768,103 | 820 |
| Water Resources | 2021–2023 | 6,234 | 397,194 | 22 | 8,735,193 | 268 |
| Health | 2021–2023 | 4,723 | 271,455 | 16 | 4,340,567 | 191 |
| Agriculture and Rural Development | 2021–2023 | 6,666 | 449,067 | 17 | 7,631,902 | 423 |
| Education | 2021–2023 | 6,803 | 356,619 | 17 | 6,060,138 | 387 |
| **Total** | | **32,300** | | **103** | **43,535,903** | **2,089** |

All calls used `subq-savant-1.4` at `https://api.subq.ai/v1` with streaming. Works includes reruns of shards that hit the output limit and the planted-test run.

### Planted-test and retrieval benchmark

To measure recall, we hid **10 made-up projects** that are renamed and recoded each year (**23 links**), plus **2 decoys** with no real predecessor, among the real Works and Housing lines (7,909 records in the context). The question for each method: given a later-year line, does it find the right earlier line?

| Method | Planted links found (of 23) |
|---|---|
| **SubQ Savant (full 4-year context)** | **23 / 23** |
| Gemini `embedding-001` retrieval (top-1) | 20 / 23 |
| TF-IDF word cosine retrieval (top-1) | 19 / 23 |
| OpenAI `text-embedding-3-small` retrieval (top-1) | 17 / 23 |
| Fuzzy title matching (≥ 0.85) | 5 / 23 |
| Exact code or exact title | 1 / 23 |

Savant also left both decoys unlinked. Every retrieval method's top pick for a decoy was a look-alike real project (a different phase or section of the same road), which is exactly the mistake a shortlist-based approach can make. Script: `eval_retrieval_baseline.py`. Full per-line results: `results/retrieval_baseline_results.json`. The planted projects are test data only and never appear on the site.

### Hand-checked accuracy

A random sample of **40 kept links** was checked by hand against the budget text: **34 right (85%)**, 4 unclear (95% if the unclear ones count as right), 2 wrong. Smaller checks of 12 Savant links each in the other ministries: Water 12 right, Health 9 right / 2 wrong / 1 unclear, Agriculture 7 / 1 / 4, Education 8 / 1 / 3. Most errors are generic lines (for example "procurement of medical equipment") linked across different agencies or communities. Details: `results/scorecard.md`.

## A verified example: Ilorin–Jebba Road Section I

*Dualization of Ilorin–Jebba–Mokwa/Bokani Junction Road Section I: Ilorin–Jebba, Kwara State* (Works and Housing). Every row was checked against the source PDF page.

| Year | Allocation | Project code | Status | PDF page | Linked to the year before by |
|---|---|---|---|---|---|
| 2020 | ₦3,461,800,000 | ERGP12141382 | ONGOING | 7 | |
| 2021 | ₦280,000,000 | ERGP12154258 | ONGOING | 836 | Savant |
| 2022 | ₦50,000,000 | ERGP12172805 | ONGOING | 867 | Savant |
| 2023 | ₦1,000,000 | ERGP12172805 | ONGOING | 11 | same code |

The code changed twice, the allocation fell from ₦3.46bn to ₦1M, and the project is still marked ONGOING in all four budgets. The budget lines carry no funding note. **Questions worth asking:** why did the allocation fall so far while the project stayed open, and was the work funded from somewhere else? On the site: `#p/wo00122`.

## Usefulness and originality

- **For journalists, researchers and citizens:** open a project and see its whole funding history in seconds, with the PDF page for every figure, instead of searching four long PDFs by hand.
- **For oversight:** the flags give a ranked starting list of projects whose history raises a fair question.
- **Works for any country:** Savant is reading ordinary budget tables, so the same pipeline works on any country's, state's or city's multi-year budgets, and on aid reports or public procurement lists.
- As far as we found, no other public tool follows Nigerian federal budget projects across years through changing codes and titles.

## The explorer

`site-src/` is a static site (plain HTML, CSS and JavaScript, no build step) with all 21,787 projects. Search, filters and the state map filter the real data live; nothing is hardcoded. Each project page shows its trail, a chart, the flags as questions, and the PDF page for each year.

Preview it locally:

```bash
python3 -m http.server 8799 --directory site-src
# then open http://localhost:8799/
```

## Run this on any country's budget

1. **Get the documents.** Download several years of budget PDFs (or aid reports / procurement lists) from the official source, and turn them into text with `pdftotext -layout file.pdf` (Poppler). Put the `.txt` files in `data/txt/`, or point `BUDGET_TXT_DIR` at them.
2. **Extract the project lines.** `parse.py` reads Nigerian ERGP-coded project lines with their amounts, status and PDF page. For another country, adjust the line pattern in `parse.py` to that country's project codes or table layout. Output: `data/records.jsonl`.
3. **Let Savant link across years.** Set your own key as `SUBQ_API_KEY`, then for each ministry or department run `savant_links2.py`, `repair2.py` and `analyse2.py`. Each Savant call carries all years of that department together.
4. **Export and explore.** Run `export_site.py` to write `site-src/data/`, set the app name in `site-src/config.js`, and serve `site-src/`.

```bash
pip install requests
python3 parse.py
python3 savant_links2.py 0234 works        # <ministry prefix> <tag>; resumable
python3 repair2.py works                   # verify Savant's answers
python3 analyse2.py 0234 works             # build projects and flags
python3 export_site.py works water health agri edu
python3 build_scorecard.py                 # scorecard
python3 top_nationwide.py 25               # top flagged projects, each figure checked against the source text
python3 eval_retrieval_baseline.py         # retrieval baselines (embeddings need OPENROUTER_API_KEY)
```

## Repository layout

| Path | What it is |
|---|---|
| `site-src/` | The explorer and its verified data (`data/meta.json` holds the receipts) |
| `parse.py` | PDF text → project lines (plain code, no AI) |
| `savant_links2.py` | SubQ Savant cross-year linking, full ministry context in every call |
| `repair2.py`, `merge_repairs.py` | Check and verify Savant's answers |
| `analyse2.py` | Build projects, compare with baselines, raise flags |
| `export_site.py` | Write the compact JSON the site loads |
| `plants.py` | The synthetic planted test projects |
| `fuzzy_baseline.py`, `eval_retrieval_baseline.py`, `score_dense.py` | Fuzzy and retrieval baselines |
| `build_scorecard.py`, `top_nationwide.py`, `common.py` | Scorecard, top flags, shared helpers |
| `results/` | Scorecard, hand-check records and retrieval baseline results |
| `runs/works_v2_links/` | Planted-test truth and the Works prompt context used by the baseline scripts |

The raw Savant run outputs and the source PDFs are not included because of their size. The PDFs are public on budgetoffice.gov.ng (links in `site-src/data/meta.json`).

## Honest limits

- **Allocations are not spending.** The figures are what the budget set aside, not what was released or spent.
- **2024** is a scanned copy of the paper document; OCR garbled codes and amounts, so it is left out for now. Newer years can be added once clean text is available.
- **Missing 2020 files.** For Water Resources, Health, Agriculture and Education, the files the Budget Office lists as 2020 are really other budgets (a 2014 Act, a 2017 proposal and 2022 documents), so those ministries start in 2021.
- **States are inferred from titles** and are only a guide; about a quarter of Works projects, and more in other ministries, do not name a state.
- **Links are "most likely the same project"**, based on the budget text alone. Some lump-sum lines are hard to follow year to year.
- In 2023 many projects get exactly ₦1,000,000, which may be a placeholder while funding comes from elsewhere (for example Sukuk or tax-credit deals). When the budget text says so, the site shows a funding note.

## Licence

MIT © 2026 Hauwa Ibrahim. Budget data is published by the Budget Office of the Federation.
