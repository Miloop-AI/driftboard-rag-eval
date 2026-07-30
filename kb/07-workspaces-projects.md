# Workspaces, Projects, and Cards

## Structure hierarchy

Driftboard's data model has four levels: Workspace > Project > Board > List > Card.

- **Workspace.** The top-level container tied to a billing subscription. Team and Enterprise accounts typically operate a single workspace; Pro accounts can create multiple workspaces, each billed as a separate subscription.
- **Project.** A collection of one or more boards, typically representing an initiative, client, or team.
- **Board.** A kanban-style container within a project, made up of Lists.
- **List.** A column on a board (for example "To Do," "In Progress," "Done") containing Cards.
- **Card.** The atomic unit of work, containing a title, description, assignees, due date, labels, checklist items, attachments, and comments.

## Card fields

| Field | Details |
|---|---|
| Title | Required, plain text |
| Description | Optional, supports rich text formatting |
| Assignees | Up to 5 people per card |
| Due date | Optional single date; Driftboard does not currently support a due date range (start and end date) on a single card |
| Labels | Up to 10 labels per card, chosen from the workspace's label set |
| Checklist | Unlimited checklist items per card |
| Attachments | Max file size 25 MB per file on Free and Pro plans, 100 MB per file on Team and Enterprise plans |
| Comments | Unlimited, support @mentions which trigger a notification |

## Views

- **Board view.** Traditional kanban columns.
- **List view.** Flat, sortable, filterable table of all cards in a project.
- **Timeline view.** Gantt-style view showing cards against dates. Available on all plans, but dependency lines between cards (showing that one card blocks another) are only available on Team and Enterprise plans.
- **Calendar view.** Cards plotted by due date on a monthly or weekly calendar.
- **Workload view.** Shows each assignee's total open card count and estimated hours (if hour estimates are entered on cards) across a selected date range, to help spot overloaded team members. Workload view is available on Pro plan and above; it is not available on the Free plan.

## Automation rules

Automation rules let a workspace define "when X happens, do Y" logic (for example, "when a card is moved to Done, notify the assignee's manager in Slack").

- Free plan: automation rules are not available.
- Pro plan: up to 50 active automation rules per workspace.
- Team and Enterprise plans: unlimited automation rules.

An automation rule that fails 3 times in a row (for example because a connected integration lost authorization) is automatically disabled and the workspace Owner or Admin receives a notification; it must be manually re-enabled after the underlying issue is fixed.

## Templates

Driftboard provides built-in templates for common workflows, including sprint planning, content calendars, bug tracking, OKR tracking, and client onboarding checklists. Templates can be applied when creating a new project and can also be saved from an existing project for reuse within the same workspace. Templates are not currently shareable across separate workspaces.
