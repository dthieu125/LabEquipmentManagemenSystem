from typing import Final

PERMISSION_CATALOG: Final[tuple[tuple[str, str, str], ...]] = (
    ("dashboard.view", "View dashboard", "Dashboard"),
    ("equipment.view", "View equipment", "Equipment"),
    ("equipment.create", "Create equipment", "Equipment"),
    ("equipment.edit", "Edit equipment", "Equipment"),
    ("equipment.archive", "Archive equipment", "Equipment"),
    ("equipment.category_manage", "Manage categories", "Equipment"),
    ("equipment.location_manage", "Manage locations", "Equipment"),
    ("equipment.custom_field_manage", "Manage custom fields", "Equipment"),
    ("custody.view", "View custody history", "Custody"),
    ("custody.checkout", "Checkout equipment", "Custody"),
    ("custody.return", "Return equipment", "Custody"),
    ("data.import", "Import equipment", "Data Exchange"),
    ("data.export", "Export equipment", "Data Exchange"),
    ("servicing.calibration_view", "View calibration", "Servicing"),
    ("servicing.calibration_manage", "Manage calibration", "Servicing"),
    ("servicing.maintenance_view", "View maintenance", "Servicing"),
    ("servicing.maintenance_manage", "Manage maintenance", "Servicing"),
    ("users.view", "View users", "Administration"),
    ("users.manage", "Manage users", "Administration"),
    ("roles.manage", "Manage roles", "Administration"),
    ("permissions.manage", "Assign permissions", "Administration"),
    ("audit.view", "View audit log", "Administration"),
    ("settings.manage", "Manage system settings", "Administration"),
)

ALL_PERMISSION_KEYS: Final[frozenset[str]] = frozenset(item[0] for item in PERMISSION_CATALOG)

DEFAULT_ROLES: Final[dict[str, frozenset[str]]] = {
    "System Administrator": ALL_PERMISSION_KEYS,
    "Lab Manager": frozenset(
        key
        for key in ALL_PERMISSION_KEYS
        if key
        not in {
            "users.manage",
            "roles.manage",
            "permissions.manage",
            "settings.manage",
        }
    ),
    "Technician": frozenset(
        {
            "dashboard.view",
            "equipment.view",
            "equipment.create",
            "equipment.edit",
            "custody.view",
            "custody.checkout",
            "custody.return",
            "data.export",
            "servicing.calibration_view",
            "servicing.calibration_manage",
            "servicing.maintenance_view",
            "servicing.maintenance_manage",
            "users.view",
        }
    ),
    "Borrower": frozenset(
        {
            "dashboard.view",
            "equipment.view",
            "custody.view",
            "custody.checkout",
            "custody.return",
            "data.export",
            "servicing.calibration_view",
            "servicing.maintenance_view",
        }
    ),
    "Viewer": frozenset(
        {
            "dashboard.view",
            "equipment.view",
            "custody.view",
            "data.export",
            "servicing.calibration_view",
            "servicing.maintenance_view",
        }
    ),
}
