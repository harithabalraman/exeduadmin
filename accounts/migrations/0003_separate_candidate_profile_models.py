# Generated migration with a data-preserving split for candidate profile data.

import django.db.models.deletion
from django.db import migrations, models


def copy_profile_details(apps, schema_editor):
    UserProfile = apps.get_model("accounts", "UserProfile")
    PersonalInformation = apps.get_model("accounts", "PersonalInformation")
    EducationDetails = apps.get_model("accounts", "EducationDetails")
    Experience = apps.get_model("accounts", "Experience")
    Resume = apps.get_model("accounts", "Resume")

    for profile in UserProfile.objects.all():
        PersonalInformation.objects.update_or_create(
            profile=profile,
            defaults={
                "date_of_birth": getattr(profile, "date_of_birth", None),
                "gender": getattr(profile, "gender", ""),
                "address": getattr(profile, "address", ""),
                "city": getattr(profile, "city", ""),
                "state": getattr(profile, "state", ""),
                "country": getattr(profile, "country", ""),
            },
        )
        EducationDetails.objects.update_or_create(
            profile=profile,
            defaults={
                "degree": getattr(profile, "degree", ""),
                "institution": getattr(profile, "institution", ""),
                "graduation_year": getattr(profile, "graduation_year", None),
                "field_of_study": getattr(profile, "field_of_study", ""),
            },
        )
        Experience.objects.update_or_create(
            profile=profile,
            defaults={
                "company": getattr(profile, "company", ""),
                "job_title": getattr(profile, "job_title", ""),
                "experience_years": getattr(profile, "experience_years", None),
                "experience_summary": getattr(profile, "experience_summary", ""),
            },
        )
        old_resume = getattr(profile, "resume", None)
        if old_resume:
            Resume.objects.update_or_create(
                profile=profile,
                defaults={"resume": old_resume},
            )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_userprofile_address_userprofile_city_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="EducationDetails",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("degree", models.CharField(blank=True, max_length=150)),
                ("institution", models.CharField(blank=True, max_length=150)),
                ("graduation_year", models.PositiveIntegerField(blank=True, null=True)),
                ("field_of_study", models.CharField(blank=True, max_length=150)),
                ("profile", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="education_details", to="accounts.userprofile")),
            ],
        ),
        migrations.CreateModel(
            name="Experience",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("company", models.CharField(blank=True, max_length=150)),
                ("job_title", models.CharField(blank=True, max_length=150)),
                ("experience_years", models.PositiveIntegerField(blank=True, null=True)),
                ("experience_summary", models.TextField(blank=True)),
                ("profile", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="experiences", to="accounts.userprofile")),
            ],
        ),
        migrations.CreateModel(
            name="PersonalInformation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("date_of_birth", models.DateField(blank=True, null=True)),
                ("gender", models.CharField(blank=True, choices=[("female", "Female"), ("male", "Male"), ("non_binary", "Non-binary"), ("prefer_not_to_say", "Prefer not to say")], max_length=30)),
                ("address", models.TextField(blank=True)),
                ("city", models.CharField(blank=True, max_length=100)),
                ("state", models.CharField(blank=True, max_length=100)),
                ("country", models.CharField(blank=True, max_length=100)),
                ("profile", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="personal_information", to="accounts.userprofile")),
            ],
        ),
        migrations.CreateModel(
            name="ProfilePhoto",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("photo", models.ImageField(blank=True, null=True, upload_to="profile_photos/")),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("profile", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="profile_photo", to="accounts.userprofile")),
            ],
        ),
        migrations.CreateModel(
            name="Resume",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("resume", models.FileField(blank=True, null=True, upload_to="resumes/")),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("profile", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="resume_details", to="accounts.userprofile")),
            ],
        ),
        migrations.RunPython(copy_profile_details, migrations.RunPython.noop),
        migrations.RemoveField(model_name="userprofile", name="address"),
        migrations.RemoveField(model_name="userprofile", name="city"),
        migrations.RemoveField(model_name="userprofile", name="company"),
        migrations.RemoveField(model_name="userprofile", name="country"),
        migrations.RemoveField(model_name="userprofile", name="date_of_birth"),
        migrations.RemoveField(model_name="userprofile", name="degree"),
        migrations.RemoveField(model_name="userprofile", name="experience_summary"),
        migrations.RemoveField(model_name="userprofile", name="experience_years"),
        migrations.RemoveField(model_name="userprofile", name="field_of_study"),
        migrations.RemoveField(model_name="userprofile", name="gender"),
        migrations.RemoveField(model_name="userprofile", name="graduation_year"),
        migrations.RemoveField(model_name="userprofile", name="institution"),
        migrations.RemoveField(model_name="userprofile", name="job_title"),
        migrations.RemoveField(model_name="userprofile", name="resume"),
        migrations.RemoveField(model_name="userprofile", name="state"),
    ]
