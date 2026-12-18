import json
import re
import uuid
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from rest_framework import generics, permissions, status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    EducationDetails,
    Experience,
    JobApplication,
    PersonalInformation,
    ProfilePhoto,
    Resume,
    UserProfile,
)


PHONE_PATTERN = re.compile(r"^(\+91)?[6-9]\d{9}$")


def _parse_optional_int(value):
    if value is None or str(value).strip() == "":
        return None
    return int(str(value).strip())


def _parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "on"}


def _serialize_education(edu: EducationDetails) -> dict:
    return {
        "id": edu.id,
        "degree": edu.degree,
        "institution": edu.institution,
        "graduation_year": edu.graduation_year,
        "field_of_study": edu.field_of_study,
        "grade": edu.grade,
    }


def _serialize_profile(profile: UserProfile, include_private: bool = True) -> dict:
    personal = getattr(profile, "personal_information", None)
    educations_qs = list(profile.education_details.order_by("id"))
    first_education = educations_qs[0] if educations_qs else None
    experience = profile.experiences.order_by("id").first()
    resume_details = getattr(profile, "resume_details", None)
    photo_details = getattr(profile, "profile_photo", None)

    resume_url = (
        resume_details.resume.url
        if resume_details and resume_details.resume
        else None
    )
    photo_url = (
        photo_details.photo.url
        if photo_details and photo_details.photo
        else None
    )

    serialized_educations = [_serialize_education(edu) for edu in educations_qs]

    payload = {
        "candidate_id": getattr(profile, "candidate_id", "") or "",
        "share_token": str(profile.share_token) if getattr(profile, "share_token", None) else "",
        "is_public": getattr(profile, "is_public", True),
        "is_approved": profile.is_approved,
        "approval_status": profile.approval_status,
        "approval_message": {
            "requested": (
                "Your candidate profile is awaiting admin approval. "
                "Please contact the admin before your profile becomes active."
            ),
            "rejected": (
                "Your candidate profile request was rejected. "
                "Please update your details and submit them again for review."
            ),
        }.get(profile.approval_status, ""),
        "role": profile.role,
        "full_name": profile.full_name,
        "email": profile.email or profile.user.email,
        "phone_number": profile.phone_number,
        "company_name": profile.company_name,
        "company_website": profile.company_website,
        "linkedin_url": profile.linkedin_url,
        "github_url": profile.github_url,
        "city": personal.city if personal else "",
        "state": personal.state if personal else "",
        "country": personal.country if personal else "",
        "degree": first_education.degree if first_education else "",
        "institution": first_education.institution if first_education else "",
        "graduation_year": first_education.graduation_year if first_education else None,
        "field_of_study": first_education.field_of_study if first_education else "",
        "grade": first_education.grade if first_education else "",
        "education_details": serialized_educations,
        "educations": serialized_educations,
        "company": experience.company if experience else "",
        "job_title": experience.job_title if experience else "",
        "experience_years": experience.experience_years if experience else None,
        "experience_summary": experience.experience_summary if experience else "",
        "resume": resume_url,
        "resume_uploaded_at": (
            resume_details.uploaded_at.isoformat()
            if resume_details and getattr(resume_details, "uploaded_at", None)
            else None
        ),
        "photo": photo_url,
    }

    if include_private:
        payload.update(
            {
                "father_name": getattr(personal, "father_name", "") if personal else "",
                "mother_name": getattr(personal, "mother_name", "") if personal else "",
                "date_of_birth": personal.date_of_birth if personal else None,
                "gender": personal.gender if personal else "",
                "address": personal.address if personal else "",
            }
        )

    return payload


def is_admin(user):
    return user.is_authenticated and user.is_staff


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    full_name = str(request.data.get("full_name", "")).strip()
    email = str(request.data.get("email_id", "")).strip().lower()
    phone_number = re.sub(r"\s+", "", str(request.data.get("phone_number", "")).strip())
    password = str(request.data.get("password", ""))
    role = str(request.data.get("role", "")).strip()

    if not all((full_name, email, phone_number, password, role)):
        return Response(
            {"detail": "All fields are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not PHONE_PATTERN.fullmatch(phone_number):
        return Response(
            {"phone_number": "Please enter a valid 10-digit Indian phone number."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if len(password) < 8:
        return Response(
            {"password": "Password must be at least 8 characters long."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if role not in {"candidate", "employer"}:
        return Response(
            {"role": "Invalid role."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if (
        User.objects.filter(username=email).exists()
        or User.objects.filter(email__iexact=email).exists()
    ):
        return Response(
            {"email_id": "An account with this email already exists."},
            status=status.HTTP_409_CONFLICT,
        )

    with transaction.atomic():
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=full_name,
        )
        profile = UserProfile.objects.create(
            user=user,
            email=email,
            full_name=full_name,
            phone_number=phone_number,
            role=role,
            approval_status=(
                UserProfile.APPROVAL_REQUESTED
                if role == "candidate"
                else UserProfile.APPROVAL_APPROVED
            ),
        )

    return Response(
        {
            "detail": (
                "Your account is registered. Admin approval is required to activate your candidate profile. Please contact the admin."
                if role == "candidate"
                else "Account created successfully."
            ),
            "access": str(RefreshToken.for_user(user).access_token),
            "user": {
                "email": user.email,
                "full_name": profile.full_name,
                "phone_number": profile.phone_number,
                "role": profile.role,
                "candidate_id": profile.candidate_id or "",
                "is_approved": profile.is_approved,
                "approval_status": profile.approval_status,
            },
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    email_id = str(request.data.get("email_id", "")).strip().lower()
    password = str(request.data.get("password", ""))

    if not email_id or not password:
        return Response(
            {"detail": "Email and password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user_obj = User.objects.filter(
        Q(email__iexact=email_id) | Q(username__iexact=email_id)
    ).first()
    username = user_obj.username if user_obj else email_id

    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {"detail": "Invalid email or password."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    profile = getattr(user, "profile", None)
    refresh = RefreshToken.for_user(user)

    return Response(
        {
            "detail": "Logged in successfully.",
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "email": user.email,
                "full_name": profile.full_name if profile else user.first_name,
                "phone_number": profile.phone_number if profile else "",
                "role": profile.role if profile else "candidate",
                "candidate_id": profile.candidate_id if profile and profile.candidate_id else "",
                "is_approved": profile.is_approved if profile else True,
                "approval_status": profile.approval_status if profile else "approved",
            },
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def candidate_profile(request):
    profile = getattr(request.user, "profile", None)
    if profile is None:
        return Response({"detail": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "GET":
        return Response(_serialize_profile(profile), status=status.HTTP_200_OK)

    try:
        graduation_year = (
            _parse_optional_int(request.data.get("graduation_year"))
            if "graduation_year" in request.data
            else None
        )
        experience_years = (
            _parse_optional_int(request.data.get("experience_years"))
            if "experience_years" in request.data
            else None
        )
    except ValueError:
        return Response(
            {"detail": "Graduation year and years of experience must be valid numbers."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    raw_educations = request.data.get("education_details") or request.data.get("educations")
    parsed_educations = None
    if raw_educations is not None:
        try:
            parsed_educations = (
                json.loads(raw_educations)
                if isinstance(raw_educations, str)
                else raw_educations
            )
            if not isinstance(parsed_educations, list):
                raise ValueError("Invalid list")
        except (json.JSONDecodeError, ValueError):
            return Response(
                {"education_details": "Invalid education details format."},
                status=status.HTTP_400_BAD_REQUEST,
            )

    try:
        with transaction.atomic():
            profile_updated_fields = []
            if "full_name" in request.data:
                profile.full_name = str(request.data["full_name"]).strip()
                profile_updated_fields.append("full_name")
            if "phone_number" in request.data:
                profile.phone_number = str(request.data["phone_number"]).strip()
                profile_updated_fields.append("phone_number")
            if "company_name" in request.data:
                profile.company_name = str(request.data["company_name"]).strip()
                profile_updated_fields.append("company_name")
            if "company_website" in request.data:
                profile.company_website = str(request.data["company_website"]).strip()
                profile_updated_fields.append("company_website")
            if "linkedin_url" in request.data:
                profile.linkedin_url = str(request.data["linkedin_url"]).strip()
                profile_updated_fields.append("linkedin_url")
            if "github_url" in request.data:
                profile.github_url = str(request.data["github_url"]).strip()
                profile_updated_fields.append("github_url")
            if "is_public" in request.data and hasattr(profile, "is_public"):
                profile.is_public = _parse_bool(request.data.get("is_public"))
                profile_updated_fields.append("is_public")
            if profile_updated_fields:
                profile.save(update_fields=profile_updated_fields)

            personal_fields = (
                "father_name",
                "mother_name",
                "date_of_birth",
                "gender",
                "address",
                "city",
                "state",
                "country",
            )
            if any(field in request.data for field in personal_fields) or "full_name" in request.data:
                personal, _ = PersonalInformation.objects.get_or_create(profile=profile)
                personal.candidate_name = profile.full_name
                for field in personal_fields:
                    if field in request.data and hasattr(personal, field):
                        value = request.data.get(field)
                        if field == "date_of_birth":
                            value = value or None
                        elif field == "gender" and value not in {"female", "male", "prefer_not_to_say", ""}:
                            value = ""
                        setattr(personal, field, value)
                personal.save()

            if parsed_educations is not None:
                profile.education_details.all().delete()
                for item in parsed_educations:
                    if not isinstance(item, dict):
                        continue
                    edu_year = _parse_optional_int(item.get("graduation_year"))
                    EducationDetails.objects.create(
                        profile=profile,
                        degree=str(item.get("degree", "")).strip(),
                        institution=str(item.get("institution", "")).strip(),
                        graduation_year=edu_year,
                        field_of_study=str(item.get("field_of_study", "")).strip(),
                        grade=str(item.get("grade", "")).strip(),
                    )
            else:
                education = profile.education_details.order_by("id").first()
                education_fields = (
                    "degree",
                    "institution",
                    "graduation_year",
                    "field_of_study",
                    "grade",
                )
                if any(field in request.data for field in education_fields):
                    if education is None:
                        education = EducationDetails(profile=profile)
                    for field in education_fields:
                        if field in request.data:
                            if field == "graduation_year":
                                education.graduation_year = graduation_year
                            else:
                                setattr(education, field, request.data.get(field))
                    education.save()

            experience = profile.experiences.order_by("id").first()
            experience_fields = ("company", "job_title", "experience_years", "experience_summary")
            if any(field in request.data for field in experience_fields):
                if experience is None:
                    experience = Experience(profile=profile)
                for field in experience_fields:
                    if field in request.data:
                        if field == "experience_years":
                            experience.experience_years = experience_years
                        else:
                            setattr(experience, field, request.data.get(field))
                experience.save()

            if "resume" in request.FILES:
                resume_details, _ = Resume.objects.get_or_create(profile=profile)
                resume_details.resume = request.FILES["resume"]
                resume_details.save()

            if "photo" in request.FILES:
                photo_details, _ = ProfilePhoto.objects.get_or_create(profile=profile)
                photo_details.photo = request.FILES["photo"]
                photo_details.save()

            if (
                profile.role == "candidate"
                and profile.approval_status == "rejected"
            ):
                profile.approval_status = "requested"
                profile.save(update_fields=["approval_status"])
    except (ValidationError, ValueError) as exc:
        detail = exc.messages if isinstance(exc, ValidationError) else str(exc)
        return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)

    payload = _serialize_profile(profile)
    if profile.role == "candidate" and profile.approval_status == "requested":
        payload["detail"] = (
            "Your candidate details have been saved as an approval request. "
            "Please contact the admin and wait for approval before your profile becomes active."
        )
        return Response(payload, status=status.HTTP_202_ACCEPTED)

    payload["detail"] = "Profile updated successfully."
    return Response(payload, status=status.HTTP_200_OK)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def public_candidate_profile(request, identifier):
    qs = UserProfile.objects.select_related(
        "user",
        "personal_information",
        "resume_details",
        "profile_photo",
    ).prefetch_related("education_details", "experiences")

    lookup = Q(candidate_id__iexact=identifier.strip())
    try:
        parsed_uuid = uuid.UUID(str(identifier))
        lookup |= Q(share_token=parsed_uuid)
    except ValueError:
        pass

    profile = get_object_or_404(
        qs,
        lookup,
        is_public=True,
        approval_status="approved",
    )
    return Response(
        _serialize_profile(profile, include_private=True),
        status=status.HTTP_200_OK,
    )


def _serialize_application(app: JobApplication) -> dict:
    return {
        "id": app.id,
        "job_title": app.job_title,
        "candidate_link": app.candidate_link,
        "candidate_name": app.candidate.full_name,
        "candidate_email": app.candidate.email or app.candidate.user.email,
        "is_saved": app.is_saved,
        "applied_at": app.applied_at.isoformat(),
    }


class JobApplicationListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = getattr(request.user, "profile", None)
        if profile is None:
            return Response({"detail": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)

        if profile.role != "employer":
            return Response(
                {"detail": "Only employers can view applications."},
                status=status.HTTP_403_FORBIDDEN,
            )

        qs = JobApplication.objects.select_related("candidate", "candidate__user")

        return Response([_serialize_application(item) for item in qs], status=status.HTTP_200_OK)

    def post(self, request):
        profile = getattr(request.user, "profile", None)
        if profile is None:
            return Response({"detail": "Profile not found."}, status=status.HTTP_404_NOT_FOUND)
        if profile.role != "candidate":
            return Response(
                {"detail": "Only candidates can submit applications."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if profile.approval_status != "approved":
            return Response(
                {"detail": "Your candidate profile is not approved yet."},
                status=status.HTTP_403_FORBIDDEN,
            )

        job_title = str(request.data.get("job_title", "")).strip()
        candidate_link = str(request.data.get("candidate_link", "")).strip()
        if not job_title or not candidate_link:
            return Response(
                {"detail": "Both job_title and candidate_link are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        app = JobApplication.objects.create(
            candidate=profile,
            job_title=job_title,
            candidate_link=candidate_link,
        )
        return Response(_serialize_application(app), status=status.HTTP_201_CREATED)


class JobApplicationDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = JobApplication.objects.select_related("candidate", "candidate__user")

    def get_object(self):
        profile = getattr(self.request.user, "profile", None)
        if profile is None or profile.role != "employer":
            raise PermissionDenied("Only employers can view applications.")
        return super().get_object()

    def patch(self, request, *args, **kwargs):
        app = self.get_object()
        if "is_saved" in request.data:
            app.is_saved = _parse_bool(request.data.get("is_saved"))
            app.save(update_fields=["is_saved"])
        return Response(_serialize_application(app), status=status.HTTP_200_OK)


def dashboard_login(request):
    raw_next = (
        request.GET.get("next")
        or request.POST.get("next")
        or "/dashboard/users/"
    )
    next_url = raw_next.strip() or "/dashboard/users/"
    if not url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = "/dashboard/users/"

    if request.user.is_authenticated and is_admin(request.user):
        return redirect(next_url)

    error = ""
    username_value = ""

    if request.method == "POST":
        username_value = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user_obj = User.objects.filter(
            Q(username__iexact=username_value) | Q(email__iexact=username_value)
        ).first()
        lookup_username = user_obj.username if user_obj else username_value

        user = authenticate(request, username=lookup_username, password=password)
        if user is None:
            error = "Invalid username or password."
        elif not is_admin(user):
            error = "You do not have staff permission to access this dashboard."
        else:
            auth_login(request, user)
            return redirect(next_url)

    return render(
        request,
        "accounts/dashboard_login.html",
        {
            "error": error,
            "username": username_value,
            "next": next_url,
        },
    )


@login_required
@require_POST
def dashboard_logout(request):
    auth_logout(request)
    return redirect("/accounts/login/")


@login_required
def registered_users_dashboard(request):
    if not is_admin(request.user):
        messages.error(request, "Staff access is required.")
        return redirect("/accounts/login/")

    profiles = UserProfile.objects.select_related("user").order_by("-id")

    search = request.GET.get("search", "").strip()
    role_filter = request.GET.get("role", "").strip()
    approval_filter = request.GET.get("approval", "").strip()

    if search:
        profiles = profiles.filter(
            Q(candidate_id__icontains=search)
            | Q(full_name__icontains=search)
            | Q(email__icontains=search)
            | Q(user__email__icontains=search)
            | Q(phone_number__icontains=search)
        )

    if role_filter in {"candidate", "employer"}:
        profiles = profiles.filter(role=role_filter)

    if approval_filter in {"requested", "approved", "rejected"}:
        profiles = profiles.filter(
            role="candidate",
            approval_status=approval_filter,
        )
    else:
        profiles = profiles.exclude(
            role="candidate",
            approval_status=UserProfile.APPROVAL_REJECTED,
        )

    context = {
        "profiles": profiles,
        "total_users": profiles.count(),
        "search": search,
        "role_filter": role_filter,
        "approval_filter": approval_filter,
    }

    return render(request, "accounts/registered_users_dashboard.html", context)


@login_required
@require_POST
def approve_candidate_profile(request, profile_id):
    if not is_admin(request.user):
        messages.error(request, "Staff access is required.")
        return redirect("/accounts/login/")

    profile = get_object_or_404(UserProfile, id=profile_id, role="candidate")
    if profile.approval_status == "approved":
        messages.info(request, "This candidate is already approved.")
    else:
        profile.approval_status = "approved"
        profile.save(update_fields=["approval_status"])
        messages.success(
            request,
            f"{profile.full_name}'s candidate profile is now approved.",
        )

    return redirect("registered-users-dashboard")


@login_required
@require_POST
def reject_candidate_profile(request, profile_id):
    if not is_admin(request.user):
        messages.error(request, "Staff access is required.")
        return redirect("/accounts/login/")

    profile = get_object_or_404(
        UserProfile,
        id=profile_id,
        role="candidate",
        approval_status="requested",
    )
    profile.approval_status = "rejected"
    profile.save(update_fields=["approval_status"])
    messages.success(
        request,
        f"{profile.full_name}'s candidate profile request was rejected.",
    )
    return redirect("registered-users-dashboard")


@login_required
def candidate_profile_dashboard(request, profile_id):
    if not is_admin(request.user):
        messages.error(request, "Staff access is required.")
        return redirect("/accounts/login/")

    profile = get_object_or_404(
        UserProfile.objects.select_related(
            "user",
            "personal_information",
            "resume_details",
            "profile_photo",
        ).prefetch_related("education_details", "experiences"),
        id=profile_id,
        role="candidate",
    )

    success = ""

    if request.method == "POST":
        with transaction.atomic():
            profile.full_name = request.POST.get("full_name", profile.full_name).strip()
            new_email = request.POST.get("email", profile.email).strip().lower()
            profile.email = new_email
            profile.phone_number = request.POST.get("phone_number", profile.phone_number).strip()
            new_role = request.POST.get("role", profile.role).strip()
            if new_role in {"candidate", "employer"}:
                profile.role = new_role
            profile.save()

            if new_email and profile.user.email != new_email:
                profile.user.email = new_email
                profile.user.username = new_email
                profile.user.save(update_fields=["email", "username"])

            personal_obj, _ = PersonalInformation.objects.get_or_create(profile=profile)
            personal_obj.candidate_name = profile.full_name
            personal_obj.father_name = request.POST.get("father_name", "").strip()
            personal_obj.mother_name = request.POST.get("mother_name", "").strip()
            dob_raw = request.POST.get("date_of_birth", "").strip()
            personal_obj.date_of_birth = dob_raw if dob_raw else None
            gender_raw = request.POST.get("gender", "").strip()
            personal_obj.gender = (
                gender_raw if gender_raw in {"female", "male", "prefer_not_to_say"} else ""
            )
            personal_obj.address = request.POST.get("address", "").strip()
            personal_obj.city = request.POST.get("city", "").strip()
            personal_obj.state = request.POST.get("state", "").strip()
            personal_obj.country = request.POST.get("country", "").strip()
            personal_obj.save()

            degrees = request.POST.getlist("degree[]")
            institutions = request.POST.getlist("institution[]")
            years = request.POST.getlist("graduation_year[]")
            fields_of_study = request.POST.getlist("field_of_study[]")
            grades = request.POST.getlist("grade[]")

            profile.education_details.all().delete()
            row_count = max(
                len(degrees),
                len(institutions),
                len(years),
                len(fields_of_study),
                len(grades),
            )
            for idx in range(row_count):
                deg = degrees[idx].strip() if idx < len(degrees) else ""
                inst = institutions[idx].strip() if idx < len(institutions) else ""
                fos = fields_of_study[idx].strip() if idx < len(fields_of_study) else ""
                grd = grades[idx].strip() if idx < len(grades) else ""
                yr_raw = years[idx].strip() if idx < len(years) else ""
                yr = int(yr_raw) if yr_raw.isdigit() else None

                if any((deg, inst, fos, grd, yr)):
                    EducationDetails.objects.create(
                        profile=profile,
                        degree=deg,
                        institution=inst,
                        graduation_year=yr,
                        field_of_study=fos,
                        grade=grd,
                    )

            experience_obj = profile.experiences.order_by("id").first()
            if experience_obj is None:
                experience_obj = Experience(profile=profile)
            experience_obj.company = request.POST.get("company", "").strip()
            experience_obj.job_title = request.POST.get("job_title", "").strip()
            exp_years_raw = request.POST.get("experience_years", "").strip()
            experience_obj.experience_years = (
                int(exp_years_raw) if exp_years_raw.isdigit() else None
            )
            experience_obj.experience_summary = request.POST.get(
                "experience_summary", ""
            ).strip()
            experience_obj.save()

            if "resume" in request.FILES:
                resume_obj, _ = Resume.objects.get_or_create(profile=profile)
                resume_obj.resume = request.FILES["resume"]
                resume_obj.save()

            if "photo" in request.FILES:
                photo_obj, _ = ProfilePhoto.objects.get_or_create(profile=profile)
                photo_obj.photo = request.FILES["photo"]
                photo_obj.save()

        success = "Candidate profile updated successfully."

    personal = PersonalInformation.objects.filter(profile=profile).first()
    education_details = profile.education_details.order_by("id")
    experience = profile.experiences.order_by("id").first()
    resume_obj = Resume.objects.filter(profile=profile).first()
    photo_obj = ProfilePhoto.objects.filter(profile=profile).first()
    has_profile_details = bool(
        personal or education_details.exists() or experience
    )

    return render(
        request,
        "accounts/candidate_profile_dashboard.html",
        {
            "profile": profile,
            "personal": personal,
            "education": education_details.first(),
            "education_details": education_details,
            "experience": experience,
            "resume": resume_obj,
            "photo": photo_obj,
            "success": success,
            "has_profile_details": has_profile_details,
        },
    )


@login_required
@require_POST
def delete_registered_user(request, profile_id):
    if not is_admin(request.user):
        messages.error(request, "Staff access is required.")
        return redirect("/accounts/login/")

    profile = get_object_or_404(UserProfile.objects.select_related("user"), id=profile_id)
    if profile.user == request.user:
        messages.error(request, "You cannot delete your own logged-in account.")
        return redirect("registered-users-dashboard")

    profile.user.delete()
    messages.success(request, "User deleted successfully.")
    return redirect("registered-users-dashboard")