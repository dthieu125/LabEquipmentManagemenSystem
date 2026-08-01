# Permission Matrix

Roles are reusable permission bundles. A user may also receive an explicit Allow or Deny override for any catalog permission.

Legend: **A** = allowed by default, **R** = read-only access, **—** = denied by default.

| Capability | Permission key | Administrator | Lab Manager | Technician | Borrower | Viewer |
|---|---|:---:|:---:|:---:|:---:|:---:|
| View dashboard | `dashboard.view` | A | A | A | R | R |
| View equipment | `equipment.view` | A | A | A | R | R |
| Create equipment | `equipment.create` | A | A | A | — | — |
| Edit equipment | `equipment.edit` | A | A | A | — | — |
| Archive equipment | `equipment.archive` | A | A | — | — | — |
| Manage categories | `equipment.category_manage` | A | A | — | — | — |
| Manage locations | `equipment.location_manage` | A | A | — | — | — |
| Manage custom fields | `equipment.custom_field_manage` | A | A | — | — | — |
| View custody history | `custody.view` | A | A | A | R | R |
| Checkout equipment | `custody.checkout` | A | A | A | A | — |
| Return equipment | `custody.return` | A | A | A | A | — |
| Import equipment | `data.import` | A | A | — | — | — |
| Export equipment | `data.export` | A | A | A | A | A |
| View calibration | `servicing.calibration_view` | A | A | A | R | R |
| Manage calibration | `servicing.calibration_manage` | A | A | A | — | — |
| View maintenance | `servicing.maintenance_view` | A | A | A | R | R |
| Manage maintenance | `servicing.maintenance_manage` | A | A | A | — | — |
| View users | `users.view` | A | A | R | — | — |
| Manage users | `users.manage` | A | — | — | — | — |
| Manage roles | `roles.manage` | A | — | — | — | — |
| Assign permissions | `permissions.manage` | A | — | — | — | — |
| View audit log | `audit.view` | A | A | A | — | — |
| Manage system settings | `settings.manage` | A | — | — | — | — |

## Evaluation order

1. Inactive users are denied.
2. Django superusers receive every business permission.
3. An explicit user Deny override removes a role grant.
4. An explicit user Allow override grants the capability.
5. Otherwise, permissions are the union of the user's active roles.
6. No matching grant means denied.

## Administration safeguards

- The final active administrator cannot be deactivated or stripped of the System Administrator role.
- The System Administrator role cannot be renamed, deactivated, or have its permission set changed.
- Access changes and servicing transitions produce audit records and authorized realtime events.
- Permission checks run against current database state, so changes take effect on the next API request.
