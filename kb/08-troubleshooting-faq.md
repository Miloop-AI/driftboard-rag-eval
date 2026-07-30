# Troubleshooting and FAQ

**Why can't I see a project that a teammate says exists?**
Most commonly this means you are a Guest without an invite to that specific project, or an Admin has removed your access. Ask a workspace Admin to check your role and project membership under Workspace Settings > Members.

**Why did my automation rule stop running?**
Check two things: whether the workspace has hit its automation rule limit (50 on Pro plan), and whether the specific rule was auto-disabled after 3 consecutive failures, which happens most often when a connected integration (like Slack) has lost authorization and needs to be reconnected.

**Why is my API request returning a 429 error?**
This means the workspace has exceeded its API rate limit (60 requests per minute on Pro, 120 on Team). Check the `Retry-After` header in the response for how long to wait before retrying. Rate limits apply per workspace across all API keys, not per individual key.

**How do I recover a project I accidentally deleted?**
Within 30 days of deletion, an Owner or Admin can restore it from Workspace Settings > Trash. After 30 days it is permanently purged and cannot be recovered.

**Does Driftboard support offline mode?**
The desktop application supports limited offline viewing of previously loaded boards; changes made offline sync automatically once reconnected. The mobile applications do not currently support offline mode; an active connection is required to view or edit cards.

**Can I merge two separate workspaces into one?**
This is not currently supported as a self-serve action. Teams needing to consolidate workspaces should contact support, who can advise on manual data migration options.

**Why does a card I archived still show up in search results?**
Archiving removes a card from active board views but does not remove it from workspace-wide search by default. To exclude archived cards from search results, use the "Include archived" filter toggle in the search panel and switch it off.

**Can I set a due date range instead of a single due date on a card?**
Not currently. Each card supports a single due date field. Teams needing a visual start-to-end range can use the Timeline view, where a card's estimated duration can be dragged visually, but the underlying data model still stores only one due date field.

**Why did my Slack notifications suddenly stop?**
Slack integrations can lose authorization if the connecting user's Slack account is deactivated, if the Slack workspace admin revokes the app, or if the OAuth token expires after prolonged inactivity. Reconnect the integration from Workspace Settings > Integrations > Slack.

**I'm on the Free plan and hit my 3-project limit. What happens to my existing projects?**
Existing projects beyond the limit remain fully accessible; the limit only blocks creating a new (4th) active project. Archiving or deleting an existing project frees up a slot, or upgrading to Pro removes the project limit entirely.
