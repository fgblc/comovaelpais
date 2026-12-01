---
name: "¿Cómo va el país?"
description: "Promesas, actuaciones y datos, con fuente, cita y fecha — a filed public statement"
colors:
  paper: "#f5f4ef"
  paper-tint: "#ebe9e1"
  plate: "#fffefb"
  ink: "#18212b"
  muted: "#59616b"
  rule: "#d4d1c7"
  rule-strong: "#9b978c"
  active: "#1b4f72"
  active-tint: "#e6ecf0"
  accent: "#f2dfa6"
  accent-soft: "#faf4e1"
  accent-rule: "#d9c477"
typography:
  headline:
    fontFamily: "Archivo, Arial, sans-serif"
    fontSize: "clamp(1.6rem, 3.6vw, 2.35rem)"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.035em"
  title:
    fontFamily: "Archivo, Arial, sans-serif"
    fontSize: "1.12rem"
    fontWeight: 600
    lineHeight: 1.5
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Source Serif 4, Georgia, serif"
    fontSize: "1.02rem"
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
- Evidence opens into a plate containing the verbatim quote and its reference line.
- Self-hosted Archivo for labels and statements; Source Serif 4 for reading prose.

## Colors

A cool paper field with indigo for position and action, plus a restrained warm-gold accent for evidence marking and quiet editorial rules.

### Position and action
- **Ink Blue Rule** (#1b4f72): active navigation, topic marker, filter state, links, disclosure labels. It never encodes status.

### Evidence accent
- **Filed Gold** (#f2dfa6): the production mark's selected passage and the literal quote inside evidence surfaces. It is a background mark, never small text.
- **Gold Rule** (#d9c477): a thin editorial section rule and link underline on hover. It is decorative only and never carries meaning by itself.

### Chrome
- **Paper Tint** (#ebe9e1): calm warm-stone footer ground separated by a 1px hairline. No heavy dark top bar; warm paper begins at the top edge of the viewport.
- **Indigo Tint** (#e6ecf0): background of the active topic in the desktop rail. Position only.

### Neutral
- **Cool Paper** (#f3f2ed): page field.
- **Reading Plate** (#fffefb): opened evidence surface.
- **Filing Ink** (#18212b): headings, statement text, rules.
- **Quiet Note** (#59616b): field labels and secondary prose.
- **Hairline Rule** (#c8c5ba): row separators and field boundaries.
- **Strong Rule** (#8f8c82): active topic underline, scrollbar, hollow state marks.

**The Accent Rule.** Indigo marks position and action only. Filed Gold marks quoted evidence and a few quiet editorial details. Neither hue signals good, bad, complete, failed, political affiliation, or a status category. Gold must not be used for small text on paper; quoted text remains filing ink over the gold background.

## Typography

Archivo is the document's filing voice; Source Serif 4 is the reading voice. A monospaced face is reserved for hashes, paths and dates in evidence plates.

### Hierarchy
- **Headline** (600, clamp 1.6rem–2.35rem, 1.1, -0.035em): page title under the masthead rule.
- **Title** (600, 1.12rem, 1.5, -0.015em): statement row opening line.
- **Body** (400, 1.02rem, 1.5): lead and reading prose, 62–70ch measure.
- **Label** (400, 0.78rem): field names and small notes.
- **Mono** (400, 0.76rem): hashes, file paths, URLs.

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
The page opens directly on warm paper with a single 1px hairline below the masthead — no dark top strip and no heavy black bars under headings. The mark (`mark.svg`) is a minimal Swiss-editorial citation glyph: a vertical ink margin line beside three horizontal lines with the middle passage highlighted in Filed Gold (no folded-file frame, no flags, no emblems). The wordmark is set cleanly in Archivo 700 with no decorative underline; the subtitle includes the non-official disclaimer ("Promesas, actuaciones y datos oficiales · No es un canal del Gobierno ni de la UE.").

### Evidence Plate
Opens under a statement. A Reading Plate sheet with a 2px Gold Rule top edge. Order: label "Cita literal" and a warm-tinted blockquote (`#faf4e1` with a 3px Gold Rule left border); label "Texto guardado, con la cita en su contexto" and the scrollable snapshot with the verbatim quote highlighted in Filed Gold (`#f2dfa6`), auto-scrolled to the mark on open; then the definition list of publisher, locator, role, consulted date, URL, snapshot path and SHA-256; and finally a nested "Procedencia técnica" disclosure so each row exposes only one top-level toggle at rest.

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
- **Never let colour judge.** No green/red/amber, no party hues, no flag colours, no gold or indigo on a status. Status is rule form plus words.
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
