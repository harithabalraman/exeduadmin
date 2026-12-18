from types import SimpleNamespace
from unittest.mock import Mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from accounts.models import JobApplication, UserProfile
from accounts.views import _serialize_profile


class SerializeProfileTests(SimpleTestCase):
    def test_media_urls_are_relative_paths(self):
        education_details = Mock()
        education_details.order_by.return_value = []
        experiences = Mock()
        experiences.order_by.return_value.first.return_value = None
        resume_details = SimpleNamespace(
            resume=SimpleNamespace(url="/media/resumes/candidate.pdf"),
            uploaded_at=None,
        )
        profile_photo = SimpleNamespace(
            photo=SimpleNamespace(url="/media/profile_photos/candidate.jpg"),
        )
        profile = SimpleNamespace(
            personal_information=None,
            education_details=education_details,
            experiences=experiences,
            resume_details=resume_details,
            profile_photo=profile_photo,
            candidate_id="",
            share_token=None,
            is_public=True,
            is_approved=True,
            approval_status=UserProfile.APPROVAL_APPROVED,
            full_name="Candidate",
            email="candidate@example.com",
            user=SimpleNamespace(email="candidate@example.com"),
            phone_number="",
            role="candidate",
            company_name="",
            company_website="",
            linkedin_url="",
            github_url="",
        )

        payload = _serialize_profile(profile)

        self.assertEqual(payload["resume"], "/media/resumes/candidate.pdf")
        self.assertEqual(payload["photo"], "/media/profile_photos/candidate.jpg")


class JobApplicationAccessTests(APITestCase):
    def create_profile(self, role, email):
        user = User.objects.create_user(
            username=email,
            email=email,
            password="test-password",
        )
        profile = UserProfile.objects.create(
            user=user,
            full_name=email,
            email=email,
            phone_number="9876543210",
            role=role,
        )
        return user, profile

    def test_candidate_can_submit_but_cannot_view_applications(self):
        candidate, candidate_profile = self.create_profile(
            "candidate",
            "candidate@example.com",
        )
        employer, _ = self.create_profile("employer", "employer@example.com")
        application = JobApplication.objects.create(
            candidate=candidate_profile,
            job_title="Software Engineer",
            candidate_link="https://example.com/candidate",
        )
        self.client.force_authenticate(user=candidate)

        list_response = self.client.get("/api/applications/")
        detail_response = self.client.get(f"/api/applications/{application.id}/")
        submit_response = self.client.post(
            "/api/applications/",
            {
                "job_title": "Product Designer",
                "candidate_link": "https://example.com/candidate",
            },
            format="json",
        )

        self.assertEqual(list_response.status_code, 403)
        self.assertEqual(detail_response.status_code, 403)
        self.assertEqual(submit_response.status_code, 201)

        self.client.force_authenticate(user=employer)
        employer_response = self.client.get("/api/applications/")
        self.assertEqual(employer_response.status_code, 200)
        self.assertEqual(len(employer_response.data), 2)

    def test_employers_cannot_submit_applications(self):
        employer, _ = self.create_profile("employer", "employer@example.com")
        self.client.force_authenticate(user=employer)

        response = self.client.post(
            "/api/applications/",
            {
                "job_title": "Software Engineer",
                "candidate_link": "https://example.com/candidate",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)


class CandidateApprovalTests(APITestCase):
    def create_profile(
        self,
        role,
        email,
        approval_status=UserProfile.APPROVAL_APPROVED,
    ):
        user = User.objects.create_user(
            username=email,
            email=email,
            password="test-password",
        )
        profile = UserProfile.objects.create(
            user=user,
            full_name=email,
            email=email,
            phone_number="9876543210",
            role=role,
            approval_status=approval_status,
        )
        return user, profile

    def test_candidate_registration_starts_in_requested_state(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "full_name": "New Candidate",
                "email_id": "new-candidate@example.com",
                "phone_number": "9876543210",
                "password": "test-password",
                "role": "candidate",
            },
            format="json",
        )

        profile = UserProfile.objects.get(user__email="new-candidate@example.com")
        self.assertEqual(response.status_code, 201)
        self.assertFalse(profile.is_approved)
        self.assertEqual(response.data["user"]["approval_status"], "requested")

    def test_unapproved_candidate_saves_profile_as_pending_request(self):
        candidate, profile = self.create_profile(
            "candidate",
            "pending-candidate@example.com",
            approval_status=UserProfile.APPROVAL_REQUESTED,
        )
        self.client.force_authenticate(user=candidate)

        response = self.client.patch(
            "/api/auth/profile/",
            {"full_name": "Updated Candidate"},
            format="json",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["approval_status"], "requested")
        profile.refresh_from_db()
        self.assertEqual(profile.full_name, "Updated Candidate")

        profile.approval_status = UserProfile.APPROVAL_APPROVED
        profile.save(update_fields=["approval_status"])
        approved_response = self.client.patch(
            "/api/auth/profile/",
            {"full_name": "Approved Candidate"},
            format="json",
        )
        self.assertEqual(approved_response.status_code, 200)

    def test_pending_candidate_profile_is_not_public(self):
        _, profile = self.create_profile(
            "candidate",
            "pending-candidate@example.com",
            approval_status=UserProfile.APPROVAL_REQUESTED,
        )

        response = self.client.get(f"/api/candidate/{profile.candidate_id}/")

        self.assertEqual(response.status_code, 404)

    def test_pending_candidate_cannot_apply_before_approval(self):
        candidate, _ = self.create_profile(
            "candidate",
            "pending-candidate@example.com",
            approval_status=UserProfile.APPROVAL_REQUESTED,
        )
        self.client.force_authenticate(user=candidate)

        response = self.client.post(
            "/api/applications/",
            {
                "job_title": "Software Engineer",
                "candidate_link": "https://example.com/candidate",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_admin_can_approve_candidate_from_registered_users_table(self):
        _, profile = self.create_profile(
            "candidate",
            "pending-candidate@example.com",
            approval_status=UserProfile.APPROVAL_REQUESTED,
        )
        admin_user = User.objects.create_superuser(
            username="admin@example.com",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin_user)

        dashboard_response = self.client.get("/dashboard/users/")
        profile_response = self.client.get(
            f"/dashboard/users/{profile.id}/"
        )
        approve_response = self.client.post(
            f"/dashboard/users/{profile.id}/approve/"
        )
        profile.refresh_from_db()

        self.assertContains(dashboard_response, "Requested")
        self.assertContains(dashboard_response, 'class="approve-btn"')
        self.assertContains(dashboard_response, 'class="reject-btn"')
        self.assertNotContains(dashboard_response, 'class="view-link"')
        self.assertNotContains(dashboard_response, 'class="delete-btn"')
        self.assertEqual(profile_response.status_code, 200)
        self.assertNotContains(profile_response, "{{")
        self.assertContains(profile_response, 'class="approve-btn"')
        self.assertContains(profile_response, 'class="reject-btn"')
        self.assertEqual(approve_response.status_code, 302)
        self.assertTrue(profile.is_approved)

        approved_dashboard_response = self.client.get("/dashboard/users/")
        self.assertContains(approved_dashboard_response, 'class="view-link"')
        self.assertContains(approved_dashboard_response, 'class="delete-btn"')
        self.assertNotContains(approved_dashboard_response, 'class="approve-btn"')
        self.assertNotContains(approved_dashboard_response, 'class="reject-btn"')

    def test_admin_can_reject_and_candidate_can_resubmit(self):
        candidate, profile = self.create_profile(
            "candidate",
            "pending-candidate@example.com",
            approval_status=UserProfile.APPROVAL_REQUESTED,
        )
        admin_user = User.objects.create_superuser(
            username="admin@example.com",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin_user)

        reject_response = self.client.post(
            f"/dashboard/users/{profile.id}/reject/"
        )
        profile.refresh_from_db()
        self.assertEqual(reject_response.status_code, 302)
        self.assertEqual(profile.approval_status, UserProfile.APPROVAL_REJECTED)

        default_dashboard_response = self.client.get("/dashboard/users/")
        rejected_filter_response = self.client.get("/dashboard/users/?approval=rejected")
        self.assertContains(default_dashboard_response, "No registered users found.")
        self.assertContains(rejected_filter_response, "pending-candidate@example.com")
        self.assertNotContains(rejected_filter_response, 'class="approve-btn"')
        self.assertNotContains(rejected_filter_response, 'class="reject-btn"')
        self.assertNotContains(rejected_filter_response, 'class="view-link"')
        self.assertNotContains(rejected_filter_response, 'class="delete-btn"')

        self.client.force_authenticate(user=candidate)
        resubmit_response = self.client.patch(
            "/api/auth/profile/",
            {"full_name": "Resubmitted Candidate"},
            format="json",
        )
        profile.refresh_from_db()
        self.assertEqual(resubmit_response.status_code, 202)
        self.assertEqual(profile.approval_status, UserProfile.APPROVAL_REQUESTED)
