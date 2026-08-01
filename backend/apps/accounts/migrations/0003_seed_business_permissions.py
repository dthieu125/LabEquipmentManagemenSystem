from django.db import migrations


CATALOG = (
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


def seed_access_control(apps, schema_editor):
    BusinessPermission = apps.get_model("accounts", "BusinessPermission")
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")
    UserRole = apps.get_model("accounts", "UserRole")
    User = apps.get_model("accounts", "User")

    permissions = {}
    for key, name, group in CATALOG:
        permission, _ = BusinessPermission.objects.update_or_create(
            key=key,
            defaults={"name": name, "group": group, "description": ""},
        )
        permissions[key] = permission

    all_keys = set(permissions)
    roles = {
        "System Administrator": all_keys,
        "Lab Manager": all_keys - {"users.manage", "roles.manage", "permissions.manage", "settings.manage"},
        "Technician": {
            "dashboard.view", "equipment.view", "equipment.create", "equipment.edit",
            "custody.view", "custody.checkout", "custody.return", "data.export",
            "servicing.calibration_view", "servicing.calibration_manage",
            "servicing.maintenance_view", "servicing.maintenance_manage", "users.view",
        },
        "Borrower": {
            "dashboard.view", "equipment.view", "custody.view", "custody.checkout",
            "custody.return", "data.export", "servicing.calibration_view",
            "servicing.maintenance_view",
        },
        "Viewer": {
            "dashboard.view", "equipment.view", "custody.view", "data.export",
            "servicing.calibration_view", "servicing.maintenance_view",
        },
    }
    created_roles = {}
    for role_name, permission_keys in roles.items():
        role, _ = Role.objects.update_or_create(
            name=role_name,
            defaults={"is_system": True, "is_active": True},
        )
        RolePermission.objects.filter(role=role).delete()
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=permissions[key]) for key in permission_keys]
        )
        created_roles[role_name] = role

    administrator_role = created_roles["System Administrator"]
    for user in User.objects.filter(is_superuser=True):
        UserRole.objects.get_or_create(user=user, role=administrator_role)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_businesspermission_role_rolepermission_and_more")]
    operations = [migrations.RunPython(seed_access_control, migrations.RunPython.noop)]
