from django.urls import path

from .views import (
    JobApplicationDetailView,
    JobApplicationListCreateView,
    candidate_profile,
    candidate_profile_dashboard,
    dashboard_login,
    delete_registered_user,
    login,
    public_candidate_profile,
    register,
    registered_users_dashboard,
)


urlpatterns = [
    path("auth/register/", register, name="register"),
    path("auth/login/", login, name="login"),
    path("auth/profile/", candidate_profile, name="candidate-profile"),
    path("candidate/<str:identifier>/", public_candidate_profile, name="public-candidate-profile"),
    path("applications/", JobApplicationListCreateView.as_view(), name="applications-list-create"),
    path("applications/<int:pk>/", JobApplicationDetailView.as_view(), name="applications-detail"),
    path("accounts/login/", dashboard_login, name="api-dashboard-login"),
    path("dashboard/users/", registered_users_dashboard, name="api-registered-users-dashboard"),
    path("dashboard/users/<int:profile_id>/", candidate_profile_dashboard, name="api-candidate-profile-dashboard"),
    path("dashboard/users/<int:profile_id>/delete/", delete_registered_user, name="api-delete-registered-user"),
]