# Application Wireframes

These low-fidelity wireframes define information architecture and primary actions. Final visual design is refined during feature phases. All visible product copy is English.

## Global shell

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ Lab Equipment Manager                    [Search]  [Alerts]  [User menu]   │
├──────────────────────┬─────────────────────────────────────────────────────┤
│ Dashboard            │ Breadcrumbs                                         │
│ Equipment            │                                                     │
│ Live Equipment       │                 PAGE CONTENT                        │
│ Borrow & Return      │                                                     │
│ Calibration          │                                                     │
│ Maintenance          │                                                     │
│ Import               │                                                     │
│ Exports              │                                                     │
│ Reports              │                                                     │
│ Users & Roles        │                                                     │
│ Audit Logs           │                                                     │
│ Settings             │                                                     │
└──────────────────────┴─────────────────────────────────────────────────────┘
```

Navigation items are hidden only for usability; the API independently enforces permissions.

## Dashboard

```text
┌ Total ─────┐ ┌ Available ┐ ┌ Checked Out ┐ ┌ Outside Lab ┐ ┌ Due Soon ─┐
│  12,480    │ │  10,201   │ │    1,844    │ │     930     │ │    37     │
└────────────┘ └────────────┘ └─────────────┘ └─────────────┘ └───────────┘
┌ Equipment by Category ───────────┐ ┌ Equipment by Location ─────────────┐
│        chart                      │ │        chart                        │
└───────────────────────────────────┘ └─────────────────────────────────────┘
┌ Current Custodians ─────────────────────────┐ ┌ Recent Activity ─────────┐
│ Person | Equipment | Due | Destination      │ │ Time | Actor | Action     │
└─────────────────────────────────────────────┘ └────────────────────────────┘
```

## Equipment list / live list

```text
Equipment                                      [Import] [Export] [+ Add]
[Search ID, name, serial...] [Category▼] [Status▼] [Location▼] [More filters]
┌───┬──────────┬─────────────────┬──────────┬─────────┬────────────┬────────┐
│ □ │ ID       │ Name            │ Category │ Status  │ Location   │ Holder │
├───┼──────────┼─────────────────┼──────────┼─────────┼────────────┼────────┤
│ □ │ PSU-0042 │ DC Power Supply │ Power    │ Out     │ Site A     │ J. Doe │
└───┴──────────┴─────────────────┴──────────┴─────────┴────────────┴────────┘
Showing 1-50 of 12,480                       Updated live • 3 seconds ago
```

The live version receives row-level update notifications and preserves the current filters and scroll position.

## Add/edit equipment

```text
Add Equipment
┌ Core Information ──────────────────────────────────────────────────────────┐
│ Equipment ID* [________]  Name* [________________]  Category* [________▼] │
│ Manufacturer  [________]  Model [________________]  Status*   [________▼] │
│ Location      [__________________________________▼]                       │
└────────────────────────────────────────────────────────────────────────────┘
┌ Power Supply Details (fields suggested by category) ──────────────────────┐
│ Serial Number [________] Part Number [________] Voltage Range [____] [V]  │
│ Calibration Date [date] Next Calibration Date [date]                     │
│                                                        [+ Add custom field]│
└────────────────────────────────────────────────────────────────────────────┘
                                                [Cancel] [Save and add another]
```

## Checkout / return

```text
Checkout Equipment                         Step 2 of 3: Custody details
Selected equipment: PSU-0042, OSC-0103
Borrower* [Search user________________▼]  Due date* [date/time]
Purpose*  [___________________________________________________]
Destination type* (• Inside lab  ○ Outside lab)
Destination* [_______________________________________________]
Condition notes [____________________________________________]
                                      [Back] [Review checkout]
```

The review screen makes all affected equipment, holder, due date, status, and destination explicit before confirmation.

## Import wizard

```text
1 Upload  ───  2 Map columns  ───  3 Validate  ───  4 Confirm  ───  5 Result

Source column        System field                         Sample
Equipment No.        Equipment ID* [Equipment ID ▼]       PSU-0042
S/N                  Custom field  [Serial Number ▼]       A01298
Voltage              New field     [Voltage Range ▼]       0-30 V

Duplicate rule: [Create or update ▼]       [Save mapping as template □]
                                                   [Run validation]
```

## Users and permissions

```text
User: Alex Smith                                    Status: Active [Toggle]
Roles: [Technician ×] [+ Add role]

Permission                         From role          User override
View equipment                     Allowed            Inherit ▼
Edit equipment                     Allowed            Deny ▼
Import equipment                   Denied             Allow ▼

Effective permissions update immediately.                       [Save]
```

## Responsive policy

Desktop is the primary inventory-management surface. Tablet widths collapse the navigation. Mobile supports search, detail viewing, QR-driven checkout/return, and essential actions; dense administration tables may use focused mobile variants.
