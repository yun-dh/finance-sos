# Confirmed Facts Design

## Goal

Preserve every relevant, user-confirmed incident fact once and make it
available consistently to the ECRM type recommendation, current-situation
summary, and reporting-draft features.

## Problem

The ECRM classifier currently reuses `build_fact_atoms()`, which was written
for the reporting draft. That mapping omits `caller_claim`, so a selected
seller identity does not reach Luna. A feature-specific, partial text mapping
also makes future omissions difficult to detect.

## Design

### Canonical fact atoms

Create one backend fact builder that accepts `AnalyzeRequest`-compatible
input and returns ordered, masked `FactAtom` values. Each atom has:

- a stable `id`;
- `prompt_text`, a literal, masked fact suitable for Luna;
- `output_text`, a concise user-facing rendering;
- purpose tags for `ecrm_type`, `situation_summary`, and report-draft
  sections.

The builder includes only values confirmed by the user, OCR, or a direct
description. It excludes `unknown`, empty strings, and unconfirmed inference.
It includes all material intake fields: contact channel, claimed identity,
requested action, financial loss, information exposure, transaction timing,
trade state, digital/app actions, additional demand, answer notes, direct
description, and selected factual report values.

### Consumers

- **ECRM type classifier:** receives all atoms tagged `ecrm_type`; Luna selects
  only one official ECRM type or `null`, with literal evidence copied from
  those atoms.
- **Situation summary:** remains evidence-bound and consumes the same canonical
  material facts rather than a separately incomplete subset.
- **Report draft:** keeps its existing section selection behavior but consumes
  the canonical atoms and their report-section tags.

No consumer may encode a rule that maps a combination of facts directly to an
ECRM subtype. Luna remains the decision-maker for subtype selection.

## Failure Handling

- Missing OpenAI credentials, an HTTP failure, invalid JSON, an unsupported
  subtype, or non-literal evidence returns the existing unavailable response.
- A valid `null` response remains a no-match response.
- The rest of analysis continues if the ECRM-specific call is unavailable.

## Acceptance Criteria

1. A `caller_claim=trade_seller` response produces a literal seller fact for
   the ECRM classifier.
2. The classifier request for an online trade includes its channel, seller
   identity, payment state, and any chosen non-delivery/contact-loss state.
3. Unknown and empty answers do not become Luna evidence.
4. The report-draft feature continues to render its existing action, exposure,
   trade, and direct-entry facts.
5. Tests fail if any mapped intake field required by these consumers is silently
   dropped.

## Scope

This change does not alter the ECRM subtype catalog, claim that a trade is
fraud without supporting facts, or add a client-side subtype rule engine.
