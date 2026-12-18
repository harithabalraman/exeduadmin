import uuid
from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    APPROVAL_REQUESTED = "requested"
    APPROVAL_APPROVED = "approved"
    APPROVAL_REJECTED = "rejected"

    ROLE_CHOICES = (
        ("candidate", "Candidate"),
        ("employer", "Employer"),
    )
    APPROVAL_STATUS_CHOICES = (
        (APPROVAL_REQUESTED, "Requested"),
        (APPROVAL_APPROVED, "Approved"),
        (APPROVAL_REJECTED, "Rejected"),
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    candidate_id = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )
    is_public = models.BooleanField(default=True)
    approval_status = models.CharField(
        max_length=10,
        choices=APPROVAL_STATUS_CHOICES,
        default="approved",
    )
    full_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254, blank=True)
    phone_number = models.CharField(max_length=15)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    company_name = models.CharField(max_length=200, blank=True)
    company_website = models.URLField(max_length=255, blank=True)
    linkedin_url = models.URLField(max_length=255, blank=True)
    github_url = models.URLField(max_length=255, blank=True)

    @property
    def is_approved(self):
        return self.approval_status == self.APPROVAL_APPROVED

    @classmethod
    def _generate_candidate_id(cls) -> str:
        while True:
            code = f"CAND-{uuid.uuid4().hex[:8].upper()}"
            if not cls.objects.filter(candidate_id=code).exists():
                return code

    def save(self, *args, **kwargs):
        if self.role == "candidate" and not self.candidate_id:
            self.candidate_id = self._generate_candidate_id()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = list({*update_fields, "candidate_id"})
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.full_name} ({self.role})"


class PersonalInformation(models.Model):
    GENDER_CHOICES = (
        ("female", "Female"),
        ("male", "Male"),
        ("prefer_not_to_say", "Prefer not to say"),
    )

    profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="personal_information",
    )
    candidate_name = models.CharField(max_length=150, blank=True)
    father_name = models.CharField(max_length=150, blank=True)
    mother_name = models.CharField(max_length=150, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=30, choices=GENDER_CHOICES, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.profile.full_name} personal information"


class EducationDetails(models.Model):
    profile = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="education_details",
    )
    degree = models.CharField(max_length=150, blank=True)
    institution = models.CharField(max_length=150, blank=True)
    graduation_year = models.PositiveIntegerField(null=True, blank=True)
    field_of_study = models.CharField(max_length=150, blank=True)
    grade = models.CharField(max_length=50, blank=True, default="")

    def __str__(self):
        return f"{self.profile.full_name} - {self.degree or 'Education'}"


class Experience(models.Model):
    profile = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="experiences",
    )
    company = models.CharField(max_length=150, blank=True)
    job_title = models.CharField(max_length=150, blank=True)
    experience_years = models.PositiveIntegerField(null=True, blank=True)
    experience_summary = models.TextField(blank=True)

    def __str__(self):
        return f"{self.profile.full_name} - {self.job_title or 'Experience'}"


class Resume(models.Model):
    profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="resume_details",
    )
    resume = models.FileField(upload_to="resumes/", null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.profile.full_name} resume"


class ProfilePhoto(models.Model):
    profile = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="profile_photo",
    )
    photo = models.ImageField(upload_to="profile_photos/", null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.profile.full_name} photo"


class JobApplication(models.Model):
    candidate = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    job_title = models.CharField(max_length=255)
    candidate_link = models.URLField(max_length=500)
    is_saved = models.BooleanField(default=False)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-applied_at"]

    def __str__(self):
        return f"{self.job_title} - {self.candidate.full_name}"