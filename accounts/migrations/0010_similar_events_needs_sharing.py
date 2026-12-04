"""Turn off similar-event discovery for accounts that don't share a profile.

Before #249 the settings form could save discovery as on with sharing off.
Discovery never used those accounts, so this only makes the stored setting
match what the site already does.
"""

from django.db import migrations


def turn_off_unshared_discovery(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(
        share_profile_with_attendees=False, discoverable_for_similar_events=True
    ).update(discoverable_for_similar_events=False)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0009_create_cache_table")]

    operations = [
        migrations.RunPython(turn_off_unshared_discovery, migrations.RunPython.noop)
    ]
