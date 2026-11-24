# Explicit fail-closed nonprofit giving channel approvals.
# Existing unverified destinations remain in the CMS for owner review,
# but no public channel is enabled merely because a URL is present.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("mission", "0013_enquiry_mail_handoff_visibility"),
    ]

    operations = [
        migrations.AddField(
            model_name="siteidentity",
            name="paypal_approved",
            field=models.BooleanField(
                default=False,
                help_text="Only enable after the mission's authorised treasurer has verified ownership, settlement and the exact PayPal receiving address.",
            ),
        ),
        migrations.AddField(
            model_name="siteidentity",
            name="cashapp_approved",
            field=models.BooleanField(
                default=False,
                help_text="Only enable after the mission's authorised treasurer has verified ownership, settlement and the exact Cash App receiving address.",
            ),
        ),
        migrations.AddField(
            model_name="siteidentity",
            name="zelle_approved",
            field=models.BooleanField(
                default=False,
                help_text="Only display this Zelle address after the mission has verified the recipient identity and approved donation instructions.",
            ),
        ),
    ]
