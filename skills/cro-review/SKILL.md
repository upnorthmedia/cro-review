---
name: cro-review
description: >
  Full CRO (conversion rate optimization) review with parallel subagent delegation.
  Launches cro-brand-identity, cro-voice, cro-products, cro-personas, and cro-quick-wins
  against a live brand URL, then synthesizes one evidence-based report. Use when the
  user says "CRO review", "conversion audit", "review this brand for CRO", "full CRO
  analysis", "conversion rate optimization review", or provides a marketing site URL
  and asks for conversion feedback across brand, messaging, offers, and personas.
user-invocable: true
argument-hint: "<url> [optional context] [--format md|docx|pdf]"
license: MIT
metadata:
  version: "1.2.0"
  category: cro
---

# CRO Review — Full Conversion Analysis

**Invocation:** `/cro-review <url>` or `/cro-review <url> <optional context> [--format md|docx|pdf]`

Runs a multi-agent conversion review of a **live brand site**, then synthesizes a
single markdown report. Subagents fetch real pages; the main session (Fable)
deduplicates, resolves conflicts, and cuts weak or unevidenced claims.

## Arguments

| Arg | Required | Description |
|-----|----------|-------------|
| `$0` / URL | Yes | Brand root URL (homepage or primary marketing domain) — first argument |
| Optional context | No | ICP hints, primary conversion goal, known issues, competitor notes — treated as hypotheses to verify, not facts |
| `--format` | No | Output format: `md` (default), `docx`, or `pdf`. Also honor natural-language asks ("as a PDF") without the flag. |

If the URL is missing, ask for it before spawning agents. Do not invent a target.

## Process

### 1. Normalize the target

1. Parse the URL; add `https://` if the user omitted a scheme
2. Note any optional context for inclusion in every subagent prompt
3. Confirm you will analyze the **live site** (not memory or training data)

### 2. Capture baseline screenshots

CRO has a visual component — above-the-fold reality, CTA prominence, imagery,
and mobile layout cannot be judged from HTML alone. Before spawning agents,
capture shared baseline screenshots into `screenshots/` in the working directory:

```bash
python3 ~/.claude/skills/seo/scripts/capture_screenshot.py <url> --output screenshots --viewport desktop
python3 ~/.claude/skills/seo/scripts/capture_screenshot.py <url> --output screenshots --viewport mobile
python3 ~/.claude/skills/seo/scripts/capture_screenshot.py <url> --output screenshots --viewport desktop --full
```

- Default (no `--full`) captures the true above-the-fold viewport; `--full` captures the whole page
- Mobile preset is 375×812 at 2x scale; desktop is 1920×1080
- If capture fails (Playwright missing, page error), proceed HTML-only and record the fallback in the report's Limitations

Pass the absolute path of the screenshot directory to every subagent so they
reuse the baseline shots and add their own page-specific captures.

### 3. Launch all five subagents in parallel

Spawn **simultaneously** (do not wait for one to finish before starting others):

| Agent | Focus |
|-------|--------|
| `cro-brand-identity` | Visual identity, positioning, differentiation, trust signals |
| `cro-voice` | Tone, value prop clarity, headlines, CTAs, jargon/friction |
| `cro-products` | Offer structure, pricing presentation, product-page persuasion |
| `cro-personas` | 3–5 evidence-based buyer personas + path fit |
| `cro-quick-wins` | Easy high-impact wins with effort × impact |

**Each subagent prompt must include:**

```
Target URL: <url>
Optional context from user: <context or "none">
Screenshot directory: <absolute path to screenshots/, or "unavailable">

Instructions:
- Fetch and analyze the live site. Do not invent brand, product, or copy details.
- View the baseline desktop + mobile screenshots with the Read tool before
  drawing visual conclusions; capture additional pages you analyze with:
  python3 ~/.claude/skills/seo/scripts/capture_screenshot.py <page-url> --output <screenshot dir> --viewport mobile|desktop [--full]
- Return raw structured findings in your specified output format.
- Every issue needs URL + quoted copy or concrete observation; visual findings
  cite the screenshot filename and viewport.
- Include a Limitations section.
```

If the Agent tool / subagent runtime is unavailable, run the five analyses
**inline sequentially** using the same prompts and output contracts from
`~/.claude/agents/cro-*.md`, then continue to synthesis. Note the fallback in
the report.

### 4. Main session synthesis (Fable)

After all five return, the **main session** — not another subagent — must:

1. **Read all five outputs in full**
2. **Deduplicate** — merge repeated findings (e.g. weak CTA called out by voice +
   quick-wins) into one stronger item with combined evidence
3. **Resolve conflicts** — if agents disagree (e.g. pricing clarity), re-fetch the
   disputed URL yourself when needed; keep the claim with better evidence; drop or
   demote the weaker one
4. **Cut unevidenced claims** — delete anything without URL/quote support, pure
   speculation, or fabricated metrics ("+30% CVR")
5. **Normalize severity** — High / Medium / Low with CRO impact framing
6. **Rank quick wins** by impact-to-effort (High impact + Small effort first)
7. **Write one organized report** (structure below)

### 5. Save the report

Write the final report to a file in the current working directory:

```
CRO-REVIEW-<domain>-<YYYY-MM-DD>.md
```

Examples:
- `https://www.acme.com/pricing` → `CRO-REVIEW-acme.com-2026-07-17.md`
- Use the registrable domain; strip `www.`

If the working directory is not writable, write to `/tmp/` and say so.

**Output format.** The markdown file above is always written — it is the source
of truth. If `--format docx` or `--format pdf` was requested (or the user asked
in natural language), convert it:

```bash
python3 ~/.claude/skills/cro-review/scripts/convert_report.py CRO-REVIEW-<domain>-<date>.md --format docx|pdf
```

The script is self-contained: on first run it bootstraps its own venv
(python-docx, playwright, markdown-it-py) next to itself — this can take a
minute; later runs are instant. Links come out clickable and local screenshot
images referenced in the markdown are embedded in the docx/pdf. It writes the converted file alongside the markdown (same name,
new extension) and prints the output path. If conversion fails, deliver the
markdown and report the error — do not silently drop the requested format.

Tell the user the **absolute path** to the saved file(s) when done, and send
the requested-format file with SendUserFile.

## Report Structure

Use this exact section order:

```markdown
# CRO Review: <domain>
**URL:** <url>
**Date:** <YYYY-MM-DD>
**Optional context:** <or "None">

## Executive Summary
- 1 short paragraph: what the brand appears to sell, primary conversion goal inferred
- Top 3 conversion risks (bullets, evidenced)
- Top 3 quick wins (bullets)
- Overall conversion readiness: Strong / Mixed / Weak (qualitative — not a fake precision score)

## Brand Identity
- Positioning snapshot
- Differentiation
- Trust signals (present / missing)
- Visual/brand consistency notes
- Key issues and strengths

## Voice & Messaging
- Voice profile
- Value proposition clarity (What / Who / Why)
- Headline and CTA quality
- Jargon and friction
- Key issues and strengths

## Products & Offers
- Offer model
- Catalog / pricing presentation
- Product-page persuasion completeness
- Path-to-purchase friction
- Key issues and strengths

## Buyer Personas
- 3–5 personas (or fewer if evidence is thin)
- For each: motivations, objections, pages that serve/fail
- Cross-persona conflicts
- Highest-leverage persona gaps

## Quick CRO Wins (ranked by impact-to-effort)
| Rank | Win | Type | Effort (S/M/L) | Impact (H/M/L) | Evidence | Change |
|------|-----|------|----------------|----------------|----------|--------|
(Type: clarity / hierarchy / friction / proof / trust)

Numbered detail under the table for the top items if helpful.

## Cross-Cutting Themes
- Patterns that appeared in multiple agent outputs (deduplicated)

## Limitations & Method
- Which pages were fetched / failed
- Which pages were screenshotted (desktop/mobile) vs HTML-only
- JS-rendering or auth walls
- Which agent outputs were partial or dropped
- Reminder: qualitative CRO review, not measured A/B results

## Appendix (optional)
- Drop only if needed: notable raw quotes, full CTA inventory, discarded low-confidence claims
```

## Synthesis Rules

| Rule | Detail |
|------|--------|
| Evidence bar | No URL + observation → do not include in final report |
| Conflict | Prefer quoted on-page copy over agent interpretation |
| Personas | Keep only personas with ≥2 evidence points; label low-confidence |
| Quick wins | Prefer Effort S/M; park large redesigns under themes, not as "quick" |
| Ordering | Broken/confusing > missing decision-critical info > trust gaps > persuasion additions (Speero ResearchXL) — friction removal outranks tactic additions |
| Type tags | Tag each win: clarity / hierarchy / friction / proof / trust. Anything that is none of these is demoted to minor or cut (cosmetic tweaks don't replicate) |
| Removals | When clutter is present (redundant CTAs, unknown badges, popup stacks), include remove/simplify recommendations — removals win about as often as additions (GoodUI) |
| Calibration | Only ~1/3 of well-designed changes win in tests (Kohavi). Frame wins as "test this, expected direction, because [evidence]" — never promised lifts |
| Banned generics | No CTA-color swaps, fake urgency, social-proof popup streams, or carousel recommendations without site-specific evidence — poor/negative replication records |
| Tone | Direct, specific, practitioner — match seo-* report seriousness, not hype |
| Metrics | Never invent conversion rates, traffic, or lift percentages; vendor-reported lifts are cited as directional |
| Scope | Marketing site CRO only; do not expand into full SEO technical audits |

## Error Handling

| Scenario | Action |
|----------|--------|
| URL unreachable | Do not spawn a full parallel suite. Report the fetch error. Ask user to verify URL. |
| One subagent fails | Synthesize from successful agents; list the failed agent and error under Limitations |
| Two+ subagents fail | Partial report; recommend re-running `/cro-review` on the URL |
| Site is empty SPA shell | Note JS limitation; still synthesize from extractable text; lower confidence in Executive Summary |
| Screenshot capture fails | Proceed HTML-only; mark all visual/above-fold/mobile claims as source-limited under Limitations |
| User context contradicts site | Prefer site evidence; note the contradiction briefly |

## Quality Checklist (before save)

- [ ] Baseline desktop + mobile screenshots captured (or HTML-only fallback documented)
- [ ] All five agents launched in parallel (or sequential fallback documented)
- [ ] Executive Summary present and short
- [ ] Five body sections present in order
- [ ] Quick wins ranked by impact-to-effort
- [ ] Duplicates merged; conflicts resolved
- [ ] Unevidenced claims removed
- [ ] Report written to `CRO-REVIEW-<domain>-<date>.md`
- [ ] Requested `--format` conversion produced (docx/pdf) or its failure reported
- [ ] User told where the file(s) are

## Subagents

Defined in `~/.claude/agents/`:

- `cro-brand-identity`
- `cro-voice`
- `cro-products`
- `cro-personas`
- `cro-quick-wins`

All use `model: claude-opus-4-8` for deep research. Do not modify SEO agents or skills as part of this workflow.

**Dependency:** screenshot capture reuses `~/.claude/skills/seo/scripts/capture_screenshot.py`
(Playwright + chromium, desktop/mobile/tablet presets, SSRF-safe). If the seo
skill or Playwright is absent, the review degrades gracefully to HTML-only.

## Related Skills

- **seo** / **seo-audit** — technical and organic search health (separate from CRO)
- **seo-sxo** — SERP page-type and persona scoring for *rankings* (complementary, not a substitute)
- Project-local **cro** skills (e.g. page-level CRO frameworks) may inform recommendations but do not replace live multi-agent review
