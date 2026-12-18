from django.contrib import admin

from .models import (
    EducationDetails,
    Experience,
    PersonalInformation,
    ProfilePhoto,
    Resume,
    UserProfile,
)


@admin.action(description="Approve selected candidate profiles")
def approve_candidate_profiles(modeladmin, request, queryset):
    candidates = queryset.filter(
        role="candidate",
        approval_status__in=("requested", "rejected"),
    )
    updated_count = candidates.update(approval_status="approved")
    modeladmin.message_user(
        request,
        f"Approved {updated_count} candidate profile(s).",
    )


@admin.action(description="Reject selected candidate profile requests")
def reject_candidate_profiles(modeladmin, request, queryset):
    candidates = queryset.filter(
        role="candidate",
        approval_status="requested",
    )
    updated_count = candidates.update(approval_status="rejected")
    modeladmin.message_user(
        request,
        f"Rejected {updated_count} candidate profile request(s).",
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "phone_number", "role", "approval_display", "user")
    list_filter = ("role", "approval_status")
    search_fields = ("full_name", "phone_number", "user__email")
    actions = (approve_candidate_profiles, reject_candidate_profiles)

    @admin.display(description="Candidate approval")
    def approval_display(self, profile):
        if profile.role != "candidate":
            return "Not required"
        return profile.get_approval_status_display()


admin.site.register(PersonalInformation)
admin.site.register(EducationDetails)
admin.site.register(Experience)
admin.site.register(Resume)
admin.site.register(ProfilePhoto)
