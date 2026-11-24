"""Grant no lead-access rights by default.

This migration only creates a separate Django permission that authorised
Wagtail administrators may explicitly assign to a designated staff group.
"""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("mission", "0014_siteidentity_giving_approvals"),
    ]
    operations = [
        migrations.AlterModelOptions(
            name="enquiry",
            options={
                "ordering": ["-received_at"],
                "permissions": [
                    ("handle_assigned_enquiries", "Can handle only assigned Hope Mission enquiries"),
                ],
            },
        ),
    ]
