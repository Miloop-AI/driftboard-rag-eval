# Integrations

Driftboard offers native integrations with a small set of commonly used tools, plus general-purpose automation through Zapier and a public API for custom integrations.

## Native integrations

- **Slack.** Post notifications to a channel when cards are created, moved, or due. Supports slash commands to create a card directly from Slack. One-way: actions in Slack create Driftboard cards, but editing a card in Driftboard does not update the originating Slack message.
- **Google Calendar.** Two-way sync. Cards with due dates can optionally sync to a connected Google Calendar, and moving the due date in either system updates the other within a few minutes.
- **Google Drive.** Attach Google Drive files to cards by link. Driftboard does not store a copy of the file; it stores a reference, and permissions are governed by Google Drive's own sharing settings.
- **GitHub.** Link GitHub issues and pull requests to Driftboard cards. This integration is one-way: GitHub activity can be referenced on a card, but changing a card's status in Driftboard does not change the linked GitHub issue's state, and closing a GitHub issue does not move the linked card.
- **Figma.** Embed a live Figma frame preview directly into a card. View-only; Driftboard does not support commenting on the embedded Figma frame from within Driftboard.

## Integrations by plan

Free plan workspaces may have up to 2 active native integrations at a time. Pro, Team, and Enterprise plans have access to all native integrations without a cap on how many are active simultaneously.

## Zapier

Driftboard has an official Zapier app supporting both triggers (for example, "card moved to Done") and actions (for example, "create card"). Five pre-built Zap templates are available in the Zapier directory covering common workflows like creating a card from a new Typeform response or a new row in a Google Sheet.

## Roadmap items (not yet available)

Microsoft Teams integration is on the public roadmap but does not have a committed release date. Driftboard does not currently support Jira, Asana, Monday.com, or Notion as native integrations in either direction; teams wanting to bridge Driftboard with those tools today would need to build a custom integration via the API or use Zapier as an intermediary, and Zapier support for third-party services depends on that third party's own Zapier app.

## Custom integrations via API

Workspaces on Pro plan and above can build custom integrations using the Driftboard REST API. See the API and Rate Limits document for authentication and rate limit details. Driftboard does not currently offer a GraphQL API.

## Single Sign-On (SSO)

SSO via Google Workspace or Microsoft Entra ID (formerly Azure AD) is available on Team and Enterprise plans. Enterprise plans additionally support SAML-based SSO with any identity provider and SCIM-based automated user provisioning and deprovisioning. SSO is not available on Free or Pro plans.
