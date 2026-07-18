# cro-review

**Multi-agent conversion-rate-optimization reviews for Claude Code & Codex CLI.**

Five specialist AI research agents fetch a live brand site — pages *and* screenshots, desktop *and* mobile — in parallel, then a synthesis pass dedupes, verifies, and cuts anything without evidence. Out comes one practitioner-grade CRO report, grounded in published research (Baymard, NN/g, Unbounce, CXL, Kohavi), delivered as Markdown, Word, or PDF.

![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Works with: Claude Code](https://img.shields.io/badge/works%20with-Claude%20Code-blueviolet)
![Works with: Codex CLI](https://img.shields.io/badge/works%20with-Codex%20CLI-black)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

## Install

One line — auto-detects Claude Code and/or Codex CLI:

```bash
curl -fsSL https://raw.githubusercontent.com/upnorthmedia/cro-review/main/install.sh | bash
```

Target one tool explicitly:

```bash
curl -fsSL https://raw.githubusercontent.com/upnorthmedia/cro-review/main/install.sh | bash -s -- --claude
curl -fsSL https://raw.githubusercontent.com/upnorthmedia/cro-review/main/install.sh | bash -s -- --codex
```

Or clone / [grab the zip](cro-review-1.2.0.zip) and run `./install.sh`.

For screenshots and PDF output (optional — degrades gracefully without):

```bash
pip install -r requirements.txt && playwright install chromium
```

(`requirements.txt` = `requests` + `playwright`; the screenshot capturer's
SSRF-safety module needs `requests` even though page fetching happens in
Chromium.)

Restart Claude Code so the agents register, then:

```bash
/cro-review https://yourbrand.com
/cro-review https://yourbrand.com "DTC skincare, goal is subscriptions" --format docx
```

## What You Get

- 🔍 **Five parallel specialists** — brand identity, voice & messaging, products & pricing, buyer personas, quick wins
- 📱 **Real visual analysis** — desktop + mobile screenshots, above-the-fold verified per viewport, not guessed from HTML order
- 📚 **Research-grounded findings** — ~65 heuristics with source tags from Baymard, NN/g, Unbounce's 57M-conversion benchmark, CXL/Speero, Spiegel, GoodUI
- 🧪 **Calibrated recommendations** — framed as tests with expected direction (only ~⅓ of changes win, per Kohavi); cargo-cult tactics are on a banned list
- 🧾 **Evidence or it doesn't ship** — every finding cites a URL + verbatim quote or screenshot + viewport; unevidenced claims are cut at synthesis
- 📄 **Three output formats** — `--format md | docx | pdf`

## How It Works

```
/cro-review <url>
      │
      ▼
1. NORMALIZE ─── parse URL, note optional context, confirm site is reachable
      │
      ▼
2. SCREENSHOT ── baseline captures into screenshots/:
      │            desktop above-fold (1920×1080) · mobile above-fold (375×812 @2x)
      │            full-page desktop
      ▼
3. FAN OUT ───── five agents launch IN PARALLEL, each with the target URL,
      │          user context, and the screenshot directory:
      │
      │   ┌─ cro-brand-identity   positioning, differentiation, trust, visual identity
      │   ├─ cro-voice            tone, value prop, headlines, CTAs, jargon
      │   ├─ cro-products         offer model, pricing, PDP persuasion, buy path
      │   ├─ cro-personas         3–5 evidence-based buyer personas + path fit
      │   └─ cro-quick-wins       shippable-in-a-week fixes, effort × impact
      │
      ▼
4. SYNTHESIZE ── the main session (not another agent):
      │            reads all five outputs · dedupes overlapping findings ·
      │            re-fetches disputed URLs to resolve conflicts ·
      │            cuts anything without evidence · normalizes severity ·
      │            ranks quick wins by impact-to-effort
      ▼
5. DELIVER ───── CRO-REVIEW-<domain>-<date>.md (always written)
                 + optional .docx / .pdf via convert_report.py
```

**Why this architecture.** Research and judgment are separated: the five agents return *raw structured findings* under a fixed template, and the synthesis session acts as an editor with veto power. Seeing all five outputs side by side, it catches contradictions no single agent can (two agents reporting different stats for the same claim) and has killed real false positives in practice by re-checking raw HTML before publishing. Parallel fan-out keeps wall-clock time near the slowest single agent (~3–6 min).

> **Codex CLI note:** the installer places a self-contained skill edition ([`codex/cro-review/SKILL.md`](codex/cro-review/SKILL.md) — orchestrator + all five agent specs inlined) at `~/.agents/skills/cro-review/`. Codex runs the five analyses as parallel subagents (`multi_agent`); invoke with `$cro-review <url>` or just ask for a CRO review. Falls back to sequential inline execution if subagents are unavailable.

## The Evidence Contract

Every agent operates under the same hard rules, enforced again at synthesis:

| Rule | Enforcement |
|------|-------------|
| Fetch before you judge | Only pages actually retrieved are analyzed; unreachable = reported failure, never guessed content |
| Every finding cites evidence | URL + verbatim quote, or screenshot filename + viewport. No citation → cut |
| Prices quoted exactly | Never estimated or rounded |
| No invented metrics | Impact is qualitative with rationale; vendor-reported lifts are cited as directional |
| "Missing" ≠ "couldn't verify" | A page that failed to load is a limitation, not an absence finding |
| Mandatory Limitations section | Every agent declares what it could not see (JS-rendered content, auth walls, checkout) |

## The Five Agents

All agents share one skeleton: Critical Rules → Execution Steps → Evidence-Based Heuristics → Screenshots → fixed Output Format → Severity Guide → Error Handling → Pre-Delivery Checklist. The fixed output templates are what make five independent outputs synthesizable.

<details>
<summary><strong>cro-brand-identity</strong> — Can a first-time visitor tell what this is, why choose it, and why trust it?</summary>

Fetches the homepage plus trust-carrying pages. Extracts the category claim, primary benefit, and differentiation — flagging positioning that could belong to any competitor. Inventories trust signals by type with page-level evidence and checks consistency across pages and viewports: palette, CTA contrast, logo usage, imagery authenticity (bespoke vs stock).

Research built in: review-distribution presentation and the 4.0–4.7 sweet spot (negative reviews are a credibility *feature* — Spiegel), the testimonial credibility ladder, recognized-badges-only near payment, and the inverted-U on trust stacking (1–3 signal types help; 7+ hurt — so it proposes removals, not just additions).
</details>

<details>
<summary><strong>cro-voice</strong> — Do the words earn attention, communicate value, reduce anxiety, and move visitors to act?</summary>

Records exact strings (title, meta, H1, subhead, every CTA label), runs the NN/g 5-second value-prop test on the hero, a heading-only scan (layer-cake pattern), a full CTA inventory, and a language-friction hunt. Screenshots verify what's actually above the fold per viewport and catch copy baked into images.

Research built in: heading front-loading (first 2–3 words must carry meaning), readability grade bands (5th–7th grade converts ~56% better — Unbounce 2024), we/you subject ratio, CTA "click triggers" adjacent to buttons, first-person CTA phrasing as a test hypothesis. Rewrite suggestions are labeled as suggestions — never presented as site copy.
</details>

<details>
<summary><strong>cro-products</strong> — Is the offer structured and presented so that buying is easy and compelling?</summary>

Detects the offer model (SaaS tiers / e-commerce PDP / services / marketplace) and adapts. Maps the catalog with exact displayed prices, verifies discount arithmetic, audits each high-intent page for persuasion completeness, and traces visible purchase-path friction.

Research built in: Baymard's abandonment-cause data as checks — shipping cost near the CTA (#1 abandonment cause), delivery dates, returns on the PDP, review histograms with merchant responses, Rule-of-100 anchoring, 3–4 tier design with decoy, unit pricing, wallets early, total-cost-before-payment. Flags fake urgency as a trust/FTC risk, never recommends it.
</details>

<details>
<summary><strong>cro-personas</strong> — Who are the plausible buyers, and how well does the site serve each?</summary>

Personas are grounded inference, not fiction: every trait traces to observable evidence — testimonial roles, tier names, use-case pages, and (via screenshots) who is pictured. Builds 3–5 personas with JTBD, objections (explicit vs inferred), and Land → Evaluate → Compare → Decide path maps marked serves/partial/fails. Padding with invented personas is banned.

Research built in: Wynter's five message-testing dimensions, stage-of-awareness matching (blog→PDP handoffs that drop the entry topic are a classic mismatch), the JTBD four-forces audit, and review mining (customer vocabulary vs hero copy).
</details>

<details>
<summary><strong>cro-quick-wins</strong> — What could a small team ship in under a week that plausibly moves conversion?</summary>

Sweeps the conversion path against an evidence-based checklist: above-the-fold audited per viewport from screenshots, CTA placement and label consistency, form friction field-by-field, trust near money moments, mobile friction (sticky ATC, touch targets, popup behavior). Every win ships with effort, qualitative impact, evidence, and the specific change; redesigns are explicitly parked.

Research built in: carousel/false-bottom/ghost-button flags, the below-fold-CTA nuance (correct for complex offers — recommend repetition, not relocation), PXL-style binary evidence scoring, friction-before-persuasion ordering, and the banned-generics list.
</details>

## Research Grounding

v1.1.0 embeds ~65 heuristics from published CRO/UX research, each carrying its source tag in the agent prompts:

| Source | What it contributes |
|--------|--------------------|
| **Baymard Institute** | Checkout abandonment causes, PDP benchmarks, mobile UX, perceived security, trust-seal recognition |
| **Nielsen Norman Group** | 5-second test, scanning patterns & heading front-loading, user-centric language, photos-as-content, touch targets |
| **Unbounce 2024 Benchmark** (57M conversions) | Readability grade bands, copy-length bands |
| **CXL / Speero / Wynter** | PXL evidence-weighted prioritization, message-testing dimensions, stages of awareness, JTBD forces, review mining |
| **Spiegel Research Center** | Review-score sweet spot (4.0–4.7), first-5-reviews effect |
| **GoodUI + Kohavi** | Replication base rates, removal-test parity, calibration rules |

Two guardrails come straight from the replication literature and are enforced at both the agent and synthesis layers: recommendations are framed as **tests with an expected direction** (only ~⅓ of well-designed changes win), and a **banned-generics list** (CTA color swaps, fake urgency, social-proof popups, carousels, best-practice copying) prevents confident recommendations of patterns with poor or negative replication records.

## Output Formats

`--format md` (default) always writes `CRO-REVIEW-<domain>-<date>.md`. `--format docx|pdf` additionally converts via [`skills/cro-review/scripts/convert_report.py`](skills/cro-review/scripts/convert_report.py):

- **docx** — python-docx: styled Word headings, accent-colored sections, tables with shaded headers + zebra striping
- **pdf** — headless Chromium print-to-PDF: A4, page-break-aware headings and tables

The converter bootstraps its own venv (python-docx + playwright) next to itself on first run; later runs are instant. If conversion fails, the markdown is delivered and the error reported — never silently dropped.

## Repository Structure

```
install.sh                                  one-command installer (local or curl-piped)
requirements.txt                            screenshot-capture dependencies
skills/cro-review/SKILL.md                  orchestrator (invoked by /cro-review)
skills/cro-review/scripts/convert_report.py md → docx/pdf converter
agents/                                     the five specialist agents (Claude Code)
codex/cro-review/SKILL.md                   merged skill edition (Codex CLI, parallel subagents)
vendor/seo-scripts/                         screenshot capture (Playwright, SSRF-safe)
tests/                                      converter, emulation, packaging tests
cro-review-1.2.0.zip                        everything above, zipped
```

## Known Limitations

- JS-rendered content (dynamic FAQ accordions, review widgets) can't be fully extracted by fetch; screenshots partially compensate, and agents must declare the gap under Limitations.
- Checkout flows are traced only as far as fetchable pages allow — no real purchases are made.
- This is a qualitative expert review, not A/B test results; the report says so itself.

## Changelog

- **1.2.0** — Codex edition repackaged as an Agent Skill (`~/.agents/skills/`) running the five analyses as **parallel subagents** (custom prompts are deprecated upstream); converter rebuilt on markdown-it-py (clickable links, embedded screenshots, nested lists, soft-wrap merging); real mobile/tablet device emulation in screenshot capture (UA, touch, `is_mobile`); `requirements.txt` ships the previously undeclared `requests` dependency; skill frontmatter corrected (`user-invocable`, 0-based args); test suite added (converter output fidelity, emulation, packaging consistency).
- **1.1.0** — Research-grounded heuristics (~65, sourced) in all five agents; calibration + banned-generics guardrails; PXL-style prioritization and finding-type tags; screenshot filename collision fixed; one-command installer with Codex CLI support.
- **1.0.0** — Initial release: five agents, orchestrator skill, screenshot capture, md/docx/pdf output.

## License

[MIT](LICENSE)
