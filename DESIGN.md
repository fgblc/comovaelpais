---
name: "¿Cómo va el país?"
description: "Promesas, actuaciones y datos, con fuente, cita y fecha — a filed public statement"
colors:
  paper: "#f5f4ef"
  paper-tint: "#ebe9e1"
  plate: "#fffefb"
  ink: "#141b24"
  muted: "#59616b"
  rule: "#d4d1c7"
  rule-strong: "#9b978c"
  active: "#1b4f72"
  active-tint: "#e6ecf0"
  accent: "#f4cc56"
  accent-soft: "#fcf6df"
  accent-rule: "#ebba42"
typography:
  headline:
    fontFamily: "Fraunces, Georgia, serif"
    fontSize: "clamp(1.65rem, 3.4vw, 2.25rem)"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.025em"
  brand-kicker:
    fontFamily: "Barlow Condensed, Archivo, Arial, sans-serif"
    fontSize: "0.98rem"
    fontWeight: 700
    lineHeight: 0.95
    letterSpacing: "0.24em"
  title:
    fontFamily: "Archivo, Arial, sans-serif"
    fontSize: "1.08rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Source Serif 4, Georgia, serif"
    fontSize: "1.01rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Archivo, Arial, sans-serif"
    fontSize: "0.78rem"
    fontWeight: 400
    lineHeight: 1.5
  mono:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "0.76rem"
rounded:
  none: "0px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "32px"
components:
  statement-row:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    padding: "18px 0 12px"
  evidence-plate:
    backgroundColor: "{colors.plate}"
    textColor: "{colors.ink}"
    padding: "16px 18px"
  primary-nav:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.muted}"
    padding: "2px 13px"
  filter-input:
    backgroundColor: "{colors.plate}"
    textColor: "{colors.ink}"
    padding: "7px 10px"
  filter-button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.muted}"
    padding: "6px 3px"
---

# Design System: ¿Cómo va el país?

## Overview

**Creative North Star: "The Filed Statement"**

The interface is a public document, not a product dashboard. Its authority comes from ruled rows, exact references and a visible chain of evidence. The visitor meets a calm paper ground, a topic rail, and one statement at a time; detail is always one disclosure away. Colour is rare and structural: a single ink-blue active rule marks where the reader is. Nothing performs behind the text.

Density is deliberately low because the primary reader does not know the subject. A row carries the promise, its author, date, meta, deadline, situation and caveats in a fixed order. The reading column stays near 70 characters; the world lives in the masthead, the rail, the rules and the evidence plate.

**Key Characteristics:**
- Ruled statement rows replace cards as the primary unit.
- Status is line form plus words, never a colour badge.
- Evidence opens into a plate containing the verbatim quote, one-click citation copy (`Copiar cita`), and its reference line.
- Self-hosted Fraunces 800 for page titles and the `el país?` lockup, Barlow Condensed 700 for the `¿CÓMO VA` kicker, Archivo for labels and statements, and Source Serif 4 for reading prose.

## Colors

A warm paper field with indigo for position and action, plus a crisp butter-gold accent for evidence marking and quiet editorial rules.

### Position and action
- **Ink Blue Rule** (#1b4f72): active navigation, topic marker, filter state, links, disclosure labels. It never encodes status.

### Evidence accent
- **Filed Gold** (#f4cc56): the literal quote highlight inside stored snapshots. It is a background mark, never small text.
- **Gold Rule** (#ebba42): the descender-breaking underline under `el país?`, the evidence plate top rule, blockquote left rule, indicator hero left accent, and link underline on hover. It is decorative/evidence-framing only and never carries status meaning.
- **Gold Soft** (#fcf6df): warm pull-quote fill inside evidence plates and subtle hover fill on topic chips and copy buttons.

### Brand Mark Carve-out (Hemiciclo)
- The proportional 4-ring Congreso Hemiciclo (`mark.svg`) uses four muted parliamentary seat-composition hues (`#e6b13c` amber 26°, `#c43c35` crimson 59°, `#2662a8` cobalt 65°, `#4c9455` green 30°) strictly inside the SVG masthead emblem and favicon to depict parliamentary plurality. These hues are **never** used anywhere else in the UI (never on statuses, rows, badges, actors, or evaluations).

### Chrome
- **Paper Tint** (#ebe9e1): calm warm-stone footer ground and monospace source tags separated by a 1px hairline. No heavy dark top bar; warm paper begins at the top edge of the viewport.
- **Indigo Tint** (#e6ecf0): background of the active topic in the desktop rail. Position only.

### Neutral
- **Warm Paper** (#f5f4ef): page field.
- **Reading Plate** (#fffefb): opened evidence surface, indicator hero block, and topic chips.
- **Filing Ink** (#141b24): headings, wordmark, vertical separator, statement text, rules.
- **Quiet Note** (#59616b): field labels and secondary prose.
- **Hairline Rule** (#d4d1c7): row separators and field boundaries.
- **Strong Rule** (#9b978c): active hover underlines, scrollbar, hollow state marks.

**The Accent Rule.** Indigo marks position and action only. Filed Gold / Gold Rule marks quoted evidence and quiet editorial details. Neither hue signals good, bad, complete, failed, political affiliation, or a status category. Gold must not be used for small text on paper; quoted text remains filing ink over the gold background.

## Typography

Fraunces 800 gives the masthead and page titles warm editorial authority; Barlow Condensed 700 pairs with it in the `¿CÓMO VA` masthead kicker; Archivo is the document's filing voice; Source Serif 4 is the reading voice. A monospaced face is reserved for source tags, hashes, paths, and dates in evidence plates. All web fonts are self-hosted in `site/public/fonts/`.

### Hierarchy
- **Headline** (Fraunces 800, clamp 1.65rem–2.25rem, 1.1, -0.025em): page title under the masthead rule.
- **Title** (Archivo 600, 1.08rem, 1.35, -0.015em): statement row opening line.
- **Body** (Source Serif 4 400, 1.01rem, 1.5): lead and reading prose, 62–70ch measure.
- **Label** (Archivo 400, 0.78rem): field names and small notes.
- **Mono** (400, 0.74–0.76rem): source tags, hashes, file paths, URLs.

**The Reading Column Rule.** The world owns the frame; the column stays a normal document. No decorative type enters body prose.

## Layout

A masthead spans the full width with a 2px ink bottom rule. Below it a two-column shell: a 10–13rem sticky topic rail separated by a hairline, and a reading column capped at 70ch. Breadcrumbs sit above the page title. At 760px the rail becomes a horizontal scroll of underlined topics, the breadcrumb is hidden, and the reading column fills the width. Spacing rhythm: 8px inside rows, 16px between fields, 32px between sections; more space above a heading than below.

## Elevation & Depth

Flat by default. Depth comes from rules and a one-step tonal change, not shadows. The only shadow is ambient and low, applied to the opened evidence plate.

### Shadow Vocabulary
- **ambient plate** (`box-shadow: 0 3px 12px rgba(24,33,43,.05)`): the opened evidence plate only.

**The Flat-By-Default Rule.** Surfaces are flat at rest. No offset block shadows, no glow, no glass.

## Shapes

Square corners throughout. The silhouette is a ruled rectangle: a masthead rule, a rail tick, a statement row, an evidence plate. No pills, no rounded cards, no decorative masks.

## Components

### Statement Row
The primary unit. A top hairline, a title, a definition list of fields in fixed order, optional caveats, and a disclosure. States are solid, dashed, half and struck rule forms plus text.

### Masthead and Mark
The page opens directly on warm paper with an **open, unboxed V5.2 horizontal lockup** and a single 1px hairline below the masthead — no outer border box, no dark top strip, and no heavy black bars under headings. Left to right:
1. `mark.svg` (`viewBox="0 0 220 112"`, rendered at 84px desktop / 68px mobile, also linked as the SVG favicon): 4 smooth concentric proportional semicircular arcs representing the Congreso Hemiciclo (`#e6b13c`, `#c43c35`, `#2662a8`, `#4c9455`), with zero radial gaps, zero dots, zero flags, and zero coats of arms.
2. Crisp vertical Filing Ink separator (`1.5px × 42px` desktop / `34px` mobile).
3. Two-line stacked wordmark: `¿CÓMO VA` in self-hosted Barlow Condensed 700 (`letter-spacing: 0.24em`, flush-right balanced), over `el país?` in self-hosted Fraunces 800 with a 3px Gold Rule (`#ebba42`) underline that breaks cleanly around the `p` descender via a paper-colored `text-shadow` knockout.
No tagline or legal fine print sits under the masthead lockup; the non-official disclaimer ("No es un canal del Gobierno ni de la UE.") lives cleanly in the footer.

### Evidence Plate
Opens under a statement. A Reading Plate sheet with a 2px Gold Rule top edge. Order: header row with label "Cita literal" and a one-click `Copiar cita` button (copies verbatim quote, publisher, URL, and SHA-256 to the clipboard), followed by a warm-tinted blockquote (`#fcf6df` with a 3px Gold Rule left border); label "Texto guardado, con la cita en su contexto" and the scrollable snapshot with the verbatim quote highlighted in Filed Gold (`#f4cc56`), auto-scrolled to the mark on open; then the definition list of publisher, locator, role, consulted date, URL, snapshot path and SHA-256; and finally a nested "Procedencia técnica" disclosure so each row exposes only one top-level toggle at rest.

### Everyday Topic Chips, Source Tags, and Indicator Hero
- **Home Page Visual Ledger (M4 + M3 Hybrid)**: Opens with a verified legislature horizon strip (`.horizon-strip`), a data-driven party switcher bar (`.party-bar` from `parties.json`), a balanced 12-section tile map (`.section-map-box`, `3×4` desktop / `2×6` mobile) where each verified commitment renders as 1 auditable square tile across neutral policy sections (`Vivienda`, `Sanidad`, `Educación y cultura`, `Igualdad y derechos`, `Protección social y pensiones`, `Empleo`, `Impuestos y economía`, `Energía, campo y clima`, `Inmigración`, `Justicia y seguridad`, `Infraestructuras y ciencia`, `Instituciones, territorios y UE`, preserving each party's verbatim chapter heading in `source_section`), and a continuous vertical milestone timeline spine (`.vtl`).
- **Source Tags (`.source-tag`)**: Compact monospaced publisher tags (`BOE`, `Eurostat`, etc.) placed beside dates in timeline entries so readers immediately see where each official document came from.
- **Indicator Hero (`.indicator-hero`)**: On `/indicadores/`, each verified indicator surfaces its latest verified value in Fraunces 800 tabular numerals inside a Reading Plate strip with a 3px Gold Rule left border before the ruled detail fields.

### Empty Slot
Most pages are empty until sources are verified, so the empty state is a primary surface, not an afterthought. A dashed Strong Rule box with a dashed page outline on the left: a filing slot awaiting a document. Title in Archivo 600 ink (a paragraph, never a heading), text in Quiet Note. Use `EmptyState.astro` or `.empty`; never `.plate` for absences, because a solid plate implies a document exists. No gold, no indigo: an absence is not evidence and not an action.

### Footer
Warm-stone Paper Tint (`#ebe9e1`) with a 1px hairline top rule. Secondary navigation (44px targets), hairline, then the name, disclaimer and evidence rule.

### Topic Rail
Sticky list of declared topics with a left tick; active topic uses a solid ink-blue tick and Indigo Tint background. Horizontal on mobile.

### Primary Navigation
Clean right-aligned links sitting on the masthead's 1px hairline, at least 44px tall. The active link carries a crisp 2px ink-blue bottom rule; no boxy tabs, no pills. On 390px mobile screens all four primary links fit cleanly in one row without clipping.

### Filter Input and Buttons
A single bordered search field and plain text filter buttons; selected uses ink blue and 600 weight.

### Disclosure Control
Text label prefixed by `+` when closed (expand) and `−` when open (collapse), padded to a comfortable tap height. No chevron.

## Guidance for agents
Before changing the site's look, read this file and keep to it. In short:
- **Colour has jobs.** Paper & Paper Tint = calm page ground. Indigo = where you are / what you can press. Gold = evidence (quote highlight, pull-quote border, plate top rule, mark's cited line). Grey = everything else. If a new element has none of these jobs, it is grey.
- **Never let colour judge.** No green/red/amber status badges, no flag colours, no gold or indigo on a status. Parliamentary seat hues live strictly inside `mark.svg` and never enter content rows. Status is rule form plus words.
- **Highlight only verbatim text.** Filed Gold behind text means "this is a literal quote from a stored source". Never highlight titles, numbers or our own prose.
- **Absence looks like absence.** Use the Empty Slot, never a plate, for anything pending or missing.
- **One heading level per section.** Components inside a section must not emit their own `h2`.
- **Verify visually.** Screenshot 1440×900 and 390×844 before and after, including one evidence plate opened.

## Do's and Don'ts

### Do:
- **Do** use ruled rows and a fixed field order for every claim.
- **Do** show status as a rule form plus its plain-language label.
- **Do** self-host Archivo and Source Serif 4; keep mono for references.
- **Do** keep the evidence plate flat with one ambient shadow.
- **Do** use Filed Gold only for the mark's cited line, literal quote backgrounds, thin section rules, and subtle link-hover underlines.
- **Do** keep body text in filing ink and use indigo for current position and actions.

### Don't:
- **Don't** use the gold highlight on anything that is not a literal quote.
- **Don't** add new hues; extend the existing roles instead.
- **Don't** use colour to encode status or party.
- **Don't** use gold for small text, badges, status marks, party association, or broad decorative fills.
- **Don't** add kickers, section numbers, pills, equal-size icon cards or a hero-metric row.
- **Don't** use a system display face, gradient text, glyph icons or hard offset shadows.
- **Don't** let the visual world supply reading order or generate factual prose.
