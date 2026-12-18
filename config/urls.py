from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic.base import RedirectView
from accounts.views import (
    approve_candidate_profile,
    candidate_profile_dashboard,
    dashboard_login,
    dashboard_logout,
    delete_registered_user,
    registered_users_dashboard,
    reject_candidate_profile,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", dashboard_login, name="dashboard-login"),
    path("accounts/logout/", dashboard_logout, name="dashboard-logout"),
    path("dashboard/", RedirectView.as_view(url="/accounts/login/?next=/dashboard/users/", permanent=False)),
    path("dashboard/users/", registered_users_dashboard, name="registered-users-dashboard"),
    path("dashboard/users/<int:profile_id>/", candidate_profile_dashboard, name="candidate-profile-dashboard"),
    path("dashboard/users/<int:profile_id>/approve/", approve_candidate_profile, name="approve-candidate-profile"),
    path("dashboard/users/<int:profile_id>/reject/", reject_candidate_profile, name="reject-candidate-profile"),
    path("dashboard/users/<int:profile_id>/delete/", delete_registered_user, name="delete-registered-user"),
    path("api/", include("accounts.urls")),
    path("api/jobs/", include("jobslist.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)