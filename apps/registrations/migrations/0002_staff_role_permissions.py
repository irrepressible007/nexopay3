"""Give the ready-made staff roles that already exist their share of Registrations (new installs get it
from apps/accounts/roles.py). Runs once; admins may change the roles freely afterwards."""
from django.db import migrations

ROLE_PERMS = {
    "Event manager": None,  # everything in Registrations
    "Support agent": ["view_registration"],
}


def grant(apps, schema_editor):
    from django.contrib.auth.management import create_permissions

    config = apps.get_app_config("registrations")
    config.models_module = True  # create_permissions skips apps without a models module
    create_permissions(config, apps=apps, verbosity=0)
    config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    perms = Permission.objects.filter(content_type__app_label="registrations")
    for name, codenames in ROLE_PERMS.items():
        group = Group.objects.filter(name=name).first()
        if group:
            group.permissions.add(*(perms if codenames is None else perms.filter(codename__in=codenames)))


class Migration(migrations.Migration):
    dependencies = [
        ("registrations", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, migrations.RunPython.noop)]
