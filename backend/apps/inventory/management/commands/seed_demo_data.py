from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.inventory.models import (
    CustomFieldDefinition,
    CustomFieldScope,
    CustomFieldType,
    Equipment,
    EquipmentCategory,
    EquipmentStatus,
    Location,
    LocationType,
)


class Command(BaseCommand):
    help = "Seed idempotent demo master data and equipment used to test CSV/Excel import."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        categories = self._seed_categories()
        locations = self._seed_locations()
        self._seed_custom_fields(categories)
        owners = self._seed_owner_users()
        self._seed_equipment(categories, locations, owners)
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data ready: {len(categories)} categories, "
                f"{len(locations)} locations, {len(owners)} owners, "
                f"{Equipment.objects.count()} equipment."
            )
        )

    def _seed_categories(self) -> list[EquipmentCategory]:
        names = [
            ("ANALYTICAL", "Analytical Instruments"),
            ("MICROSCOPY", "Microscopes"),
            ("CENTRIFUGE", "Centrifuges"),
            ("COMPUTER", "Computers & Peripherals"),
            ("MEASUREMENT", "Measurement Devices"),
        ]
        created: list[EquipmentCategory] = []
        for code, name in names:
            category, _ = EquipmentCategory.objects.get_or_create(
                code=code, defaults={"name": name, "is_active": True}
            )
            category.name = name
            category.is_active = True
            category.save(update_fields=("name", "is_active", "updated_at"))
            created.append(category)
        return created

    def _seed_locations(self) -> list[Location]:
        rows = [
            ("MAIN-LAB", "Main Laboratory", LocationType.LAB),
            ("STORAGE-A", "Storage Room A", LocationType.STORAGE),
            ("CLEAN-ROOM", "Clean Room", LocationType.LAB),
            ("CHEM-LAB", "Chemical Lab", LocationType.LAB),
        ]
        created: list[Location] = []
        for code, name, location_type in rows:
            location, _ = Location.objects.get_or_create(
                code=code,
                defaults={"name": name, "location_type": location_type, "is_active": True},
            )
            location.name = name
            location.location_type = location_type
            location.is_active = True
            location.save(update_fields=("name", "location_type", "is_active", "updated_at"))
            created.append(location)
        return created

    def _seed_custom_fields(self, categories: list[EquipmentCategory]) -> None:
        rows = [
            ("part_number", "Part Number", CustomFieldType.TEXT, CustomFieldScope.GLOBAL, None),
            (
                "supplier",
                "Supplier",
                CustomFieldType.TEXT,
                CustomFieldScope.GLOBAL,
                None,
            ),
            (
                "purchase_date",
                "Purchase Date",
                CustomFieldType.DATE,
                CustomFieldScope.GLOBAL,
                None,
            ),
            (
                "warranty_until",
                "Warranty Until",
                CustomFieldType.DATE,
                CustomFieldScope.GLOBAL,
                None,
            ),
            (
                "power_rating",
                "Power Rating (W)",
                CustomFieldType.NUMBER,
                CustomFieldScope.CATEGORY,
                None,
            ),
        ]
        analytical = next((item for item in categories if item.code == "ANALYTICAL"), None)
        for field_key, label, field_type, scope, _category in rows:
            category = analytical if scope == CustomFieldScope.CATEGORY else None
            definition, _ = CustomFieldDefinition.objects.get_or_create(
                field_key=field_key,
                defaults={
                    "label": label,
                    "field_type": field_type,
                    "scope": scope,
                    "category": category,
                    "is_reusable": True,
                    "is_active": True,
                },
            )
            if not definition.is_active:
                definition.is_active = True
                definition.save(update_fields=("is_active", "updated_at"))

    def _seed_owner_users(self) -> list[User]:
        rows = [
            ("alex@example.com", "Alex Borrower"),
            ("maria@example.com", "Maria Chen"),
            ("tuan@example.com", "Tuan Nguyen"),
        ]
        created: list[User] = []
        for email, display_name in rows:
            user, _ = User.objects.get_or_create(
                email=email,
                defaults={"display_name": display_name, "is_active": True},
            )
            if not user.is_active:
                user.is_active = True
                user.save(update_fields=("is_active", "updated_at"))
            created.append(user)
        return created

    def _seed_equipment(
        self,
        categories: list[EquipmentCategory],
        locations: list[Location],
        owners: list[User],
    ) -> None:
        category_by_code = {item.code: item for item in categories}
        location_by_code = {item.code: item for item in locations}
        rows = [
            (
                "EQ-AN-0001",
                "UV-Vis Spectrophotometer",
                "ANALYTICAL",
                "Shimadzu",
                "UV-1900i",
                "UV-1900-A42",
                "MAIN-LAB",
            ),
            (
                "EQ-MI-0001",
                "Research Microscope",
                "MICROSCOPY",
                "Olympus",
                "BX53",
                "BX53-8821",
                "CLEAN-ROOM",
            ),
            (
                "EQ-CF-0001",
                "Refrigerated Centrifuge",
                "CENTRIFUGE",
                "Eppendorf",
                "5810 R",
                "5810-9127",
                "MAIN-LAB",
            ),
            (
                "EQ-PC-0001",
                "Analysis Workstation",
                "COMPUTER",
                "Dell",
                "Precision 3660",
                "PX3660-1120",
                "STORAGE-A",
            ),
            (
                "EQ-MS-0001",
                "Digital Multimeter",
                "MEASUREMENT",
                "Keysight",
                "34461A",
                "34461-5033",
                "CHEM-LAB",
            ),
            (
                "EQ-AN-0002",
                "pH Meter",
                "ANALYTICAL",
                "Mettler Toledo",
                "SevenCompact S220",
                "S220-7711",
                "CHEM-LAB",
            ),
        ]
        for index, (
            equipment_id,
            name,
            category_code,
            manufacturer,
            model,
            serial,
            location_code,
        ) in enumerate(rows):
            category = category_by_code[category_code]
            location = location_by_code[location_code]
            equipment, _ = Equipment.objects.get_or_create(
                equipment_id=equipment_id,
                defaults={
                    "name": name,
                    "category": category,
                    "manufacturer": manufacturer,
                    "model": model,
                    "serial_number": serial,
                    "status": EquipmentStatus.AVAILABLE,
                    "current_location": location,
                    "owner": owners[index % len(owners)],
                },
            )
            equipment.name = name
            equipment.category = category
            equipment.manufacturer = manufacturer
            equipment.model = model
            equipment.serial_number = serial
            equipment.current_location = location
            equipment.owner = owners[index % len(owners)]
            equipment.save(
                update_fields=(
                    "name",
                    "category",
                    "manufacturer",
                    "model",
                    "serial_number",
                    "current_location",
                    "owner",
                    "updated_at",
                )
            )
