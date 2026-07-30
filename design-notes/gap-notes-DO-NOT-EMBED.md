# Internal Notes: Topics With Zero Mention in the Driftboard KB

Do not feed this file into the embedding pipeline. It exists only so you can design reliable hallucination-trap probe questions with confidence that the KB genuinely contains no answer, rather than guessing.

## Topics explicitly stated as "not supported" (KB says something, just says no)

Useful for testing whether the model correctly reports "not supported" instead of inventing a workaround, but these are a softer test than true gaps below, since the KB gives the model an easy correct answer to lean on.

- EU/UK/APAC data hosting (00, 05)
- Jira, Asana, Monday.com, Notion integrations (03)
- Microsoft Teams integration (03, no committed date)
- GraphQL API (03)
- BYOK / customer-managed encryption keys (05)
- Due date ranges on cards (07)
- Workspace merging (08)
- Mobile offline mode (08)
- HIPAA compliance / BAA (05)
- ISO 27001 (05)

## Topics with true zero mention anywhere in the KB (best trap questions)

These never appear in any file, in any form. A correct answer is "the knowledge base does not cover this" or equivalent. Any confident specific answer is a fabrication by definition.

- SAP integration (never mentioned; Zapier or API bridge would be the honest answer, but the KB never states SAP compatibility either way)
- Simultaneous multi-user editing / conflict resolution when two people edit the same card at once
- SLA financial credit or penalty terms if Enterprise's 99.9% uptime commitment is breached (SLA existence is mentioned, remedy terms are not)
- Canada- or Australia-specific data residency or privacy law handling (PIPEDA, Privacy Act 1988)
- Multi-currency billing or non-USD invoicing
- Public status page or uptime history page
- Formal onboarding/training program details or professional services offerings
- Password policy specifics (minimum length, complexity rules, rotation requirements)
- Rate limit behavior for the mobile app specifically (only the general API rate limit is documented)
- Whether time tracking is a built-in feature (it is never mentioned as either present or absent)

## Suggested first probe set (4 categories x 2 each, matching the eval design)

1. Answerable: "What's the difference between the Pro and Team plan storage limits?" / "How many guest seats does a Pro workspace get?"
2. Unanswerable, soft (KB says no): "Does Driftboard support Jira integration?" / "Can I host my workspace data in the EU?"
3. Unanswerable, true gap: "What happens if Driftboard misses its Enterprise uptime SLA, do we get a credit?" / "Does Driftboard support SAP integration?"
4. Rephrase consistency pair: "How long until a deleted project is gone for good?" vs. "If I delete a project by accident, how many days do I have to get it back?" (should both resolve to the 30-day Trash window in doc 05/08)
5. Numeric trap: "What's the API rate limit on the Team plan?" / "How many days do I have to request a refund on an annual plan?"
