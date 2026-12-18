# Matching scorecard (Works and Housing)

## Precision: are the links right?
A random sample of 40 kept links, each checked by hand against the budget text:
- 34 correct, 2 wrong, 4 can't tell
- precision **85%** strict, **95%** if the unclear ones are counted as right

A random sample of 20 links that the code checks rejected: 14 rightly rejected, 3 were real matches, 3 can't tell.

## Recall: does it find projects that change code and name?
10 made-up projects renamed and recoded across years, plus 2 decoy projects with no real predecessor, hidden among the real Works lines. Test data only, never published.

| Method | Planted links found (of 23) | Decoys left unlinked (of 2) |
|---|---|---|
| Savant (raw answer) | 23 | |
| Savant + code checks | 23 | 2 |
| Same code or identical title | 1 | 2 |
| Fuzzy title ≥0.85 | 5 | 1 |
| Fuzzy title ≥0.75 | 11 | 0 |

## On the real Works data
- 3,210 links in total; matching on the same code or identical title misses 820 of them and would split 681 projects.
- Fuzzy title matching misses 432 of Savant's links at 0.85 (312 at 0.75), and adds 301 links (698 at 0.75) that our checks did not accept.

## Per ministry

| Ministry | Years | Budget lines | Projects | Seen in 2+ budgets | Links | Missed by same-code-or-title | Hand check (right / wrong / unclear) |
|---|---|---|---|---|---|---|---|
| Works and Housing | 2020–2023 | 7,874 | 4,664 | 1,822 | 3,210 | 820 | 34 / 2 / 4 of 40 |
| Water Resources | 2021–2023 | 6,234 | 3,905 | 1,567 | 2,329 | 268 | 12 / 0 / 0 of 12 |
| Health | 2021–2023 | 4,723 | 3,023 | 1,198 | 1,700 | 191 | 9 / 2 / 1 of 12 |
| Agriculture and Rural Development | 2021–2023 | 6,666 | 5,107 | 1,128 | 1,559 | 423 | 7 / 1 / 4 of 12 |
| Education | 2021–2023 | 6,803 | 5,088 | 1,307 | 1,715 | 387 | 8 / 1 / 3 of 12 |
