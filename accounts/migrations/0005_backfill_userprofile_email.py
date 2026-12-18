from django.db import migrations


def backfill_userprofile_email(apps, schema_editor):
    UserProfile = apps.get_model("accounts", "UserProfile")

    db_alias = schema_editor.connection.alias

    for profile in UserProfile.objects.using(db_alias).select_related("user"):
        if not profile.email:
            profile.email = profile.user.email or ""
            profile.save(using=db_alias, update_fields=["email"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_userprofile_email"),
    ]

    operations = [
        migrations.RunPython(backfill_userprofile_email),
    ]