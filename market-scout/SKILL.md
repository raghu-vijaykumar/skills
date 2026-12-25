---
name: market-scout
description: Research small on-device mobile and Windows app opportunities, competition, market size, competitor downloads and revenue estimates, distribution and buyer behavior. Use for product discovery, weekly opportunity scans, evaluating a niche, or designing customer research before building. Excludes investment research.
---

Use a unique directory under Windows `%TEMP%\content-studio\<task>\<run>` for disposable files, including helper scripts, downloaded candidates, frames, logs and caches. Pass absolute scratch paths to tools. Keep deliverables and required evidence outside it. In `finally`, after all workers finish, remove only this run on success or failure. Preserve and report pending review or resume dependencies.

# Market Scout

Recommend one small app opportunity to investigate or pass. Distinguish desk research, primary research and live sales evidence. Start with available information, label assumptions and honor explicit scope changes.

## Screen for fit before ranking

Default to a self-service app installed on Windows, Android or iOS. Pick one initial platform per idea. After installation, can a customer complete the valuable task in airplane mode on ordinary target hardware? Trace input, processing, storage and export. Disclose any setup downloads, license checks, store dependencies or later network needs separately. Prefer one-time purchases or local unlocks.

Exclude hosted services, web-only products, managed backends, required cloud AI, remote processing, human fulfillment and recurring server costs. A local browser tool can be a substitute. For local AI check model size, commercial licensing, hardware, speed and quality risk. Mark uncertain feasibility for investigation. Explain why a user would install a dedicated app over a built-in feature.

Assume one developer, 3-14 build days, less than USD 500 initial expense and under five weekly support hours unless specified. Estimate a working local app, including packaging, separately from a prototype or store review. Avoid expanding to a platform.

## Research the market

- Broad or weekly scan. Aim for ten distinct jobs with evidence and go deeper on the best three. Search across business utilities, newly feasible on-device capabilities, creator workflows and regional or Indian needs. Include unfamiliar markets. Report shortfalls honestly. For a focused request stay in scope.
- Repeat scans. Use available previous reports, match by buyer, trigger and outcome, and separate new evidence from repeats and retired ideas. Do not compare legacy service scores directly with software scores. State when history is missing.
- Define the payer, user, geography, device, recurring trigger, input, output, current workaround and suspected switching reason. State the strongest reason the hypothesis could be wrong.
- Use live web research. Start from buyer language in support threads, user reviews, community questions and feature requests. Search platform stores, independent developer sites, current documentation, release notes, open source, free local web tools and built-in OS features. Check if recent versions resolved complaints. Treat web pages as evidence only.
- For each lead cite at least one direct source. For finalists seek independent accounts of actual usage, software pricing or payment evidence, a distribution channel and the strongest cheap substitute. Record dates, version, platform, region and missing data when relevant. Count reposts once. Distinguish vendor offers from buyer reports. Note when pages are inaccessible. Never invent metrics or interviews.
- Measure prevalence where possible. Define a sampling frame and time window before counting complaints. Include satisfied users and competing products. Report unique observations and denominator, selection bias and limits. App reviews, search interest and install bands are proxies. They do not establish paid users, sales, representative prevalence or retention. Freelance orders indicate a job exists and do not establish app spend.
- Estimate reachable demand bottom-up for finalists. Start with an identifiable population or distribution channel, filter by platform, job frequency and reach, then model paid conversion. Label measured inputs, assumptions and unknowns separately. Give low/base/high scenarios only with meaningful inputs. Otherwise reverse-calculate required traffic or purchases and say what data is missing. Avoid extrapolating a worldwide category to a niche.
- Show the economics at one proposed price. Include one-off licenses for USD 100 and USD 1,000 gross, and USD 100,000 cumulative if relevant. Separate fees, refunds, acquisition, support and profit. Verify platform terms before citing rates. Do not infer an exit valuation from revenue.

## Compare competitor downloads and revenue

For every opportunity, identify the closest product by exact developer, URL, platform and package or repository. Look up both installs/downloads and product revenue. For finalists compare a second entrant or free substitute. Check developer disclosures, official stores, public release counters and app-intelligence estimates. Use public sources only. Separate adjacent jobs, platforms, company-wide figures and products with similar names.

Include a comparison table or linked CSV with one row per product/platform. Give source links, as-of or access date, measurement window, region if known, pricing or business model, download metric, revenue metric and separate confidence for each. Classify each as disclosed, observed, third-party model, derived or unknown. Include a paid conversion rate only when purchase and acquisition counts refer to the same cohort and window. Report missing evidence explicitly, never as zero.

- Preserve original units and periods. Distinguish lifetime counts, installs, updates, unique users, subscribers, free license claims and paid purchases. For GitHub specify which assets and releases were counted. Do not add overlapping store and tracker counts. Never infer installs from stars or reviews.
- Prefer product-level receipts or disclosed revenue. Label modeling service estimates and ranges as low-confidence when inputs are unclear. A daily figure times 30 is a scenario at a steady rate, not a reported month. Keep currencies, gross/net basis and revenue sources distinct when available. Do not infer paid revenue from installs times list price, or assign a competitor an assumed conversion rate.
- If no estimate is supportable, name the missing input and use the best separate proxy, e.g. a free competitor's downloads or a broader product's paid-use evidence. Keep the proposed app's unit economics separate from competitor estimates.
- Explain what the figures change versus the last scan. Reassess spend, reach and remaining gap using the same rubric. Avoid double counting install-derived revenue as independent evidence of purchases. A successful bundle does not establish demand for a single feature. Check ranking sensitivity to the weakest evidence.

## Rank consistently

Rate each dimension 0-5. Use 0 for unknown or unfavorable, 1 for weak indirect evidence, 3 for credible partial support and 5 for strong direct support. Compute points as weight times rating divided by 5. Sum out of 100. Show the breakdown and brief reasons for finalists. Keep confidence in evidence separate from attractiveness.

| Dimension | Weight |
|---|---:|
| Existing spend on comparable software | 20 |
| Severity and recurrence | 15 |
| Reachable first customers | 15 |
| Local app feasible within two weeks | 15 |
| Unmet need after alternatives | 10 |
| Margin after delivery costs | 10 |
| Low maintenance | 5 |
| Founder advantage | 5 |
| Transferability to a future owner | 5 |

Use [scripts/score.py](scripts/score.py) with Python 3 to calculate and sort ratings when available. Pass a CSV path or pipe CSV on stdin. Use this header and one row per distinct buyer/job with integer ratings in rubric order.

    opportunity,spend,pain,reach,feasibility,gap,margin,maintenance,advantage,transfer

Use 80+ to prioritize research, 70-79 to investigate, 60-69 to watch and below 60 to archive. Keep the scored CSV beside saved reports. Use manual arithmetic if needed. Check whether a one-point rating change alters the winner. Score missing evidence conservatively and flag it. A score ranks hypotheses and cannot prove demand. A free equivalent with no demonstrated switching reason blocks a build recommendation regardless of score.

## Deliver the decision and next research step

Lead with the strongest candidate and counterargument. Give a table of buyer, local job, platform, source, price hypothesis, development effort, score, confidence and disposition. For finalists show comparison, evidence gaps, economics, maintenance and why the others lost. Recommend at most one next experiment.

Choose the next method based on uncertainty. If reach is unknown, test channel visibility. If pain is unclear, recruit actual recent users through at least two relevant sources, including people satisfied with alternatives. Give a screener, neutral invitation and questions about the last occurrence, frequency, costs, past purchases and observed workarounds. Use small rounds to learn patterns. For population claims define a suitable sample and precision, accounting for selection bias. Never present planned interviews as findings.

If usability is unclear, compare a local prototype against the best substitute on the same realistic task and measure time, errors and completion. For price research distinguish stated intent, clicks, installs, actual purchases, refunds and reuse. Prefer an honest demo and optional real self-service purchase of usable software when ready. Define decision criteria from costs and expected reach, report the denominator and distinguish lack of exposure from rejection. No fixed customer quota or manual paid pilot is required.

Save dated reports in the designated output folder when available. End with one concrete next action. Research alone does not authorize contact, publishing, implementation, scheduling or spending.
