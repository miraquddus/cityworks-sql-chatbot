# Evaluation results

Model: `claude-sonnet-5-5`  
Strict execution accuracy (final query returns exactly the gold rows): **11/20 (55%)**  
Gold answer contained in the bot's query results: **18/20 (90%)**  
Mean model calls per question: 2.1 · mean tokens: 1,214

| ID | Strict | Contained | Question | Queries (failed) |
|---|---|---|---|---|
| q01 | ✅ | ✅ | How many work orders are in the dataset? | 1 (0) |
| q02 | ✅ | ✅ | How many work orders are in the open backlog? | 1 (0) |
| q03 | ❌ | ❌ | How many open work orders are more than a year old? | 1 (0) |
| q04 | ✅ | ✅ | How many work orders were marked completed but never closed? | 1 (0) |
| q05 | ✅ | ✅ | How many work orders were canceled? | 1 (0) |
| q06 | ❌ | ✅ | What is the median number of days to close a pothole street repair? | 1 (0) |
| q07 | ❌ | ✅ | Which ward has the most work orders, and how many? | 1 (0) |
| q08 | ✅ | ✅ | What are the 5 most common work types and their counts? | 1 (0) |
| q09 | ✅ | ✅ | What percentage of closed work orders were closed within 7 days? Give one overall number. | 1 (0) |
| q10 | ❌ | ✅ | How many work orders were initiated in each fiscal year? | 2 (0) |
| q11 | ✅ | ✅ | What percentage of work orders are missing a priority? | 1 (0) |
| q12 | ❌ | ✅ | Which work-order category has the most orders? | 1 (0) |
| q13 | ✅ | ✅ | How many pruning work orders are there in Ward 3? | 1 (0) |
| q14 | ✅ | ✅ | What is the median days to close for closed orders in each fiscal year? | 1 (0) |
| q15 | ❌ | ✅ | Among work types with at least 1,000 closed orders, which has the longest median days to close? | 2 (0) |
| q16 | ❌ | ❌ | How many vendor utility marking orders are there, and what share of them are completed but never closed (percent)? | 1 (0) |
| q17 | ✅ | ✅ | How many work orders have coordinates outside DC? | 2 (0) |
| q18 | ✅ | ✅ | How many open orders does each priority level have, including missing priority? | 1 (0) |
| q19 | ❌ | ✅ | On which weekday are the most work orders initiated? | 1 (0) |
| q20 | ❌ | ✅ | How many tree removal orders were initiated in FY2025? | 2 (0) |
