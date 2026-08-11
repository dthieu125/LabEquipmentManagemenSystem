import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0002_equipment_current_external_location"),
    ]

    operations = [
        migrations.RenameField(
            model_name="equipment",
            old_name="current_custodian",
            new_name="owner",
        ),
        migrations.AlterField(
            model_name="equipment",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                db_index=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="owned_equipment",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
