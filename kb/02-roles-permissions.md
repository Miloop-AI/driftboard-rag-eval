# Roles and Permissions

Every Driftboard workspace has four possible role types: Owner, Admin, Member, and Guest.

## Role definitions

- **Owner.** Exactly one Owner exists per workspace at any time. The Owner has full control, including billing, workspace deletion, and the ability to transfer ownership. The Owner role cannot be removed by an Admin; only the current Owner can transfer or relinquish it.
- **Admin.** Can manage members, billing (on Team and Enterprise plans; Pro plan billing is Owner-only), integrations, and workspace-wide settings. Cannot delete the workspace or transfer ownership.
- **Member.** Can create and edit projects, boards, and cards within projects they have been added to. Cannot manage billing, invite new members at the workspace level, or manage integrations.
- **Guest.** Restricted to specific projects they are explicitly invited into. Can view and comment on cards in those projects but cannot create new boards, invite others, or see the full list of workspace projects. Guests do not count toward the seat limit.

## Permission matrix

| Action | Owner | Admin | Member | Guest |
|---|---|---|---|---|
| Manage billing | Yes | Yes (Team/Enterprise only) | No | No |
| Delete workspace | Yes | No | No | No |
| Invite/remove members | Yes | Yes | No | No |
| Invite guests to a project | Yes | Yes | Yes, for projects they belong to | No |
| Manage integrations | Yes | Yes | No | No |
| Create new projects | Yes | Yes | Yes | No |
| Delete a project | Yes | Yes | Only projects they created | No |
| Create/edit cards | Yes | Yes | Yes, in assigned projects | No |
| Comment on cards | Yes | Yes | Yes | Yes, on invited projects only |
| View-only access | Yes | Yes | Yes | Yes, scoped to invited projects |
| Export workspace data | Yes | Yes | No | No |
| Create automation rules | Yes | Yes | Yes, in assigned projects | No |
| Manage custom roles (Team/Enterprise) | Yes | Yes | No | No |

## Custom roles (Team and Enterprise only)

Team and Enterprise workspaces can define custom roles that grant a subset of Admin-level permissions to specific individuals, for example a role that can manage integrations but not billing. Custom roles are configured under Workspace Settings > Roles by an Owner or Admin. Free and Pro plans are limited to the four standard roles above and cannot create custom roles.

## Guest limits

- Pro plan: up to 10 guest seats per workspace.
- Team and Enterprise plans: unlimited guest seats.
- A single person can be a Guest on multiple projects within the same workspace without counting multiple times.

## Transferring ownership

Ownership transfer requires the current Owner to select a new Owner from the existing Admin list and re-authenticate with two-factor authentication if it is enabled on the account. The outgoing Owner is automatically demoted to Admin after the transfer completes. Ownership cannot be transferred to a Member or Guest directly; the target user must first be promoted to Admin.

## Deactivating vs. removing a member

Deactivating a member preserves their historical activity (comments, card assignment history) but revokes login access and frees the seat immediately. Removing a member deletes their user record from the workspace member list but does not delete their historical comments or card history, which remain attributed to their name.
