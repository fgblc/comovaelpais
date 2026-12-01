# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary user: a low-awareness citizen who does not follow the news and does not know what PP or Vox proposed in their election programmes. They arrive without political vocabulary and want to understand, in plain language, what was promised and what has actually happened.

Secondary audiences are not yet confirmed as primary: researchers and journalists may use the same evidence, but the product is not designed around them.

## Product Purpose

Help a person understand the gap between political promises and reality without requiring prior knowledge. The product makes every statement traceable to an official source, a verbatim quote and a saved snapshot. Success means the visitor leaves knowing **what was promised, what has happened, and how we know** — not merely feeling informed.

## Positioning

This is an evidence ledger with a public interface, not a news site or a political scoreboard. A neighbouring product could copy the layout; it could not truthfully copy the rule that nothing is published without a primary official source, a highlighted literal quote and an immutable snapshot whose hash is checked. The interface never produces factual prose of its own.

## Operating Context

- Visitors arrive on a static Astro site currently served inside a Tailscale network at `comovaelpais.es` and `.com`; public exposure is an open decision, not a captured product principle.
- Evidence is accumulated by agents from official Spanish and EU sources into `corpus/`, `ledger/` and `media/`, indexed into SQLite, and exported to generated DTOs.
- A media backlog of headlines exists strictly as context, never as evidence.
- PP and Vox programme documents are planned sources but are **not yet registered or verified**; no comparison block can be published.

## Capabilities and Constraints

- Confirmed: topic-first explainer (`/explicador/`), verified facts, commitments, indicators, an immutable change history, expandable evidence, and a neutral status vocabulary.
- Terminology used in the product: propuesta, actuación, resultado, objetivo, plazo, campo, evidencia, instantánea, sin datos.
- Durable evidence rule: no point without `source` + `highlight` + saved snapshot; the validator blocks anything else.
- Editorial constraint: neutral and non-evaluative. No rankings, traffic lights, scores, totals of promises, winners, losers, generated conclusions, causal claims or inferred absence.
- Language constraint: plain Spanish, lowest-awareness reader first; jargon must be explained or avoided.
- The frozen contract lives in `docs/architecture-v1.md`; visual work may not quietly add routes, claims or comparison metrics.
- Open decisions: public vs tailnet-only access; whether fuller programme comparison moves to v2.

## Brand Commitments

Name: "¿Cómo va el país?". Voice: descriptive, restrained, sourced. The masthead carries only the clean open V5.2 lockup with no tagline clutter; the non-official disclaimer ("No es un canal del Gobierno ni de la UE.") lives in the footer. "Evidencia, no opinión" remains an internal editorial shorthand, not a masthead slogan.

**Canonical Logo Standard (Open V5.2 Lockup):**
- **Emblem (`site/public/mark.svg` and `assets/icon.svg`)**: 4 smooth concentric proportional semicircular arcs representing the Congreso Hemiciclo (`#e6b13c` amber, `#c43c35` crimson, `#2662a8` cobalt, `#4c9455` green; zero radial gaps, zero dots, zero flags, zero coats of arms).
- **Horizontal Lockup (`assets/logo.png`, `site/public/og-image.png`, site masthead)**: open, unboxed layout on warm paper (`#f5f4ef`) — Hemiciclo mark on the left, vertical Filing Ink (`#141b24`) separator bar, stacked wordmark on the right (`¿CÓMO VA` in self-hosted Barlow Condensed 700 over `el país?` in self-hosted Fraunces 800 with a descender-breaking butter-gold `#ebba42` underline).
- **Strict Colour Carve-out**: The four parliamentary seat hues live strictly inside the Hemiciclo brand emblem/icons and are never used on statuses, rows, badges, actors, or evaluations anywhere in the interface.

## Evidence on Hand

- `docs/architecture-v1.md` — frozen v1 contract; `AGENTS.md` — project constitution.
- `config/sources.yaml` — 36 official sources plus 3 media-backlog feeds; 4 endpoints verified (BOE, BOPV, Comisión Europea, Eurostat).
- `corpus/` — 293 immutable official snapshots with canonical text and hashes.
- `ledger/` — one verified BOE-derived claim with literal quote and verification block.
- `site/src/data/` — generated DTOs; `config/mission.yaml` and `config/explainer.yaml` — canonical interface content.
- Absences that must not be fabricated: no T0 date, no baseline observations, no commitments, no PP/Vox programme snapshots, no audited human review, no public-access decision.

## Product Principles

1. **Show the chain, not the verdict.** Every claim leads to its source, quote and snapshot; the interface does not decide what it means.
2. **Meet the reader where they are.** Start from everyday topics and plain words, not parties, institutions or statistical jargon.
3. **Separate promise from action from result.** A party programme, a government act and an observed datum are different things and are never visually merged.
4. **Make uncertainty visible.** "No hay datos todavía" is a legitimate, permanent state; absence of a mention is never proof of absence of a proposal.
5. **Neutrality is structural.** Symmetry of fields, order and language — not balance invented by the interface.

## Accessibility & Inclusion

The reader may have no political background and may be on a small screen. Content must be readable without prior vocabulary, with clear status wording, sufficient contrast, keyboard-accessible disclosure controls, and no reliance on colour alone to convey meaning.
