# cro-review TODO

- [ ] [investigate] 2026-07-17 — Installed seo suite copy of `capture_screenshot.py`
      (`~/.claude/skills/seo/scripts/`) takes precedence over the vendored copy at
      install time; the mobile-emulation fix must be upstreamed there too or users
      with the seo suite never get it.
- [ ] [confirmed] 2026-07-17 — Screenshot filenames ignore query strings, so
      captures of query/state pages (e.g. `?variant=`) collide. Low priority:
      same-URL collisions produce near-identical pixels.
- [ ] [optimization] 2026-07-17 — Shared evidence manifest (pages captured,
      viewports, timestamps, failures) as primary agent evidence set; lightweight
      finding schema (ID, evidence refs, confidence, severity) for synthesis.
      Discussed as 1.2+ roadmap, not started.
- [ ] [investigate] 2026-07-17 — Ecommerce mode (funnel-specialist agents) as an
      additive mode; needs product-scope decision with Cody first.
