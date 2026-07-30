# Data Retention and Security

## Encryption

- Data at rest is encrypted using AES-256.
- Data in transit is encrypted using TLS 1.2 or higher.
- Driftboard does not currently offer a customer-managed encryption key (BYOK) option on any plan.

## Data hosting

All workspace data is hosted in AWS us-east-1 (Northern Virginia). Driftboard does not currently offer an EU, UK, or APAC hosting region.

## Backups

Automated backups run daily and are retained for 90 days. Backups are used for disaster recovery purposes and are not directly accessible or restorable by customers on a self-serve basis; a backup restore requires contacting support.

## Deleted data retention

| Item | Retention window before permanent deletion |
|---|---|
| Soft-deleted project (moved to Trash) | 30 days, recoverable by Owner/Admin |
| Deleted user account | 14 days, then account is anonymized |
| Cancelled workspace (payment failure or voluntary cancellation) | 30 days in read-only/suspended state, then permanently deleted |
| Exported data download links | 7 days from generation, then the link expires |

Once a retention window has passed, deleted data is not recoverable by Driftboard support under any circumstances.

## Data export

Owners and Admins can export a full workspace as CSV or JSON from Workspace Settings > Export. Exports include cards, comments, and attachments metadata (attachment files themselves are not bundled into the export and remain accessible via their original links until the workspace is deleted). Driftboard does not currently support direct migration exports formatted for a specific third-party tool; exports are in Driftboard's own generic schema.

## Compliance

- SOC 2 Type I: completed.
- SOC 2 Type II: in progress, targeted completion is not yet publicly committed.
- Driftboard is not currently HIPAA compliant and does not offer a Business Associate Agreement (BAA). Customers should not store protected health information (PHI) in Driftboard.
- Driftboard does not currently hold ISO 27001 certification.

## Sub-processors

A current list of third-party sub-processors (for example, cloud hosting and email delivery providers) is available on request from Enterprise account teams and is not published as a self-serve page at this time.

## Incident notification

In the event of a confirmed data breach affecting customer data, Driftboard's policy is to notify affected workspace Owners within 72 hours of confirming the breach, consistent with common regulatory notification windows. This is a policy commitment, not a contractual SLA, unless specified otherwise in an Enterprise agreement.
