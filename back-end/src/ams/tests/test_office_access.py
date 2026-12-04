from io import BytesIO
from unittest.mock import patch, Mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from openpyxl import load_workbook

from auth.models import Group, Permission, User
from auth.roles import OFFICE_GROUP_NAME
from ams.tests.test_physical_override import OVERRIDE_BODY
from common.models.universities import Campus
from lms.models.common import Milfaculty, Milgroup
from lms.models.students import Student


@pytest.fixture
def office(test_user, test_client):
    call_command("register_permissions")
    call_command("provision_office_role", "--user", test_user.email)
    test_user.refresh_from_db()
    return test_user


def grant(user, viewset, method, scope=Permission.Scope.ALL):
    permission, _ = Permission.objects.get_or_create(
        viewset=viewset, method=method, scope=scope
    )
    user.permissions.add(permission)


def move_to_sp(applicant):
    faculty = applicant.university_info.program.faculty
    faculty.campus = "SP"
    faculty.save()
    applicant.milspecialty.available_for = ["MO", "SP"]
    applicant.milspecialty.save()


@pytest.mark.django_db
def test_office_provisioning_is_additive_and_only_selects_explicit_members(
    test_user, test_client
):
    call_command("register_permissions")
    group = Group.objects.create(name="Existing office")
    extra_group = Group.objects.create(name="Custom role")
    extra_permission = Permission.objects.get(
        viewset="teachers", method="get", scope=Permission.Scope.ALL
    )
    group.permissions.add(extra_permission)
    test_user.groups.add(group, extra_group)
    test_user.permissions.add(extra_permission)
    selected = User.objects.create_user(
        email="clerk@example.com", password="test", campuses=["SP"]
    )
    outsider = User.objects.create_user(
        email="study.office.unrelated@example.com", password="test", campuses=["MO"]
    )

    for _ in range(2):
        call_command(
            "provision_office_role",
            "--group-name",
            group.name,
            "--user",
            selected.email,
        )

    for user in (test_user, selected):
        user.refresh_from_db()
        assert set(user.campuses) == set(Campus.values)
        assert not user.is_staff and not user.is_superuser
        assert user.has_general_perm("student-personal-data", "patch")
        assert not user.has_general_perm("students", "patch")
    assert group.permissions.filter(pk=extra_permission.pk).exists()
    assert test_user.permissions.filter(pk=extra_permission.pk).exists()
    assert test_user.groups.filter(pk=extra_group.pk).exists()
    outsider.refresh_from_db()
    assert outsider.campuses == ["MO"]
    assert not outsider.groups.exists()


@pytest.mark.django_db
def test_unknown_office_member_does_not_partially_provision(test_user, test_client):
    call_command("register_permissions")
    with pytest.raises(CommandError):
        call_command(
            "provision_office_role",
            "--user",
            test_user.email,
            "--user",
            "missing@example.com",
        )
    assert not Group.objects.filter(name=OFFICE_GROUP_NAME).exists()
    test_user.refresh_from_db()
    assert test_user.campuses == []


@pytest.mark.django_db
def test_office_can_read_and_change_applicant_in_another_campus(
    office, test_client, applicant
):
    move_to_sp(applicant)
    response = test_client.get(
        "/api/ams/applicants/applications/", {"campus": "SP", "page_size": 10}
    )
    assert response.status_code == 200
    assert [row["id"] for row in response.json()["results"]] == [applicant.id]
    response = test_client.patch(
        f"/api/ams/applicants/{applicant.id}/application/",
        {"mean_grade": 9, "medical_examination": "FI"},
        content_type="application/json",
    )
    assert response.status_code == 200
    response = test_client.patch(
        f"/api/ams/applicants/{applicant.id}/",
        {"citizenship": "Россия"},
        content_type="application/json",
    )
    assert response.status_code == 200
    applicant.refresh_from_db()
    applicant.application_process.refresh_from_db()
    assert applicant.citizenship == "Россия"
    assert applicant.application_process.mean_grade == 9
    assert applicant.application_process.medical_examination == "FI"
    applicant.user.refresh_from_db()
    assert applicant.user.campuses == ["SP"]


@pytest.mark.django_db
def test_provisioned_office_can_read_another_campus_student_but_cannot_delete(
    office, test_client, applicant
):
    move_to_sp(applicant)
    faculty = Milfaculty.objects.create(title="Cycle", abbreviation="C")
    group = Milgroup.objects.create(title="101", weekday=0, milfaculty=faculty)
    student = Student.from_applicant(applicant, group)
    student.user = applicant.user
    student.save()
    url = f"/api/lms/students/{student.id}/"
    response = test_client.get(url)
    assert response.status_code == 200
    assert response.json()["id"] == student.id
    assert test_client.delete(url).status_code == 403


@pytest.mark.django_db
def test_office_questionnaire_edit_preserves_its_all_campus_access(
    office, test_client, applicant
):
    applicant.user = office
    applicant.save()
    response = test_client.patch(
        f"/api/ams/applicants/{applicant.id}/",
        {"citizenship": "Россия"},
        content_type="application/json",
    )
    assert response.status_code == 200
    office.refresh_from_db()
    assert set(office.campuses) == set(Campus.values)


@pytest.mark.django_db
@pytest.mark.parametrize("campus,status", [("MO", 200), ("SP", 404)])
def test_nonstaff_physical_override_respects_target_campus(
    test_user, test_client, applicant, campus, status
):
    if campus == "SP":
        move_to_sp(applicant)
    test_user.campuses = ["MO"]
    test_user.save()
    grant(test_user, "exercise_results_override", "post")
    response = test_client.post(
        f"/api/ams/applicants/{applicant.id}/exercise-results/override/",
        OVERRIDE_BODY,
        content_type="application/json",
    )
    assert response.status_code == status


@pytest.mark.django_db
@pytest.mark.parametrize("campus,visible", [("MO", False), ("SP", True)])
def test_applicant_export_uses_the_same_campus_boundary_as_list(
    test_user, test_client, applicant, campus, visible
):
    move_to_sp(applicant)
    test_user.campuses = [campus]
    test_user.save()
    grant(test_user, "applicants", "get")
    response = test_client.get(
        "/api/ams/applicants/applications/export/", {"campus": "SP"}
    )
    assert response.status_code == 200
    workbook = load_workbook(
        BytesIO(b"".join(response.streaming_content)), read_only=True
    )
    names = [row[0] for row in workbook["Все ВУС"].values]
    assert (applicant.fullname in names) is visible


@pytest.mark.django_db
@pytest.mark.parametrize(
    "scope,campus", [(Permission.Scope.SELF, "MO"), (Permission.Scope.ALL, "SP")]
)
def test_enrolled_student_export_denies_self_or_unassigned_campus(
    test_user, test_client, scope, campus
):
    test_user.campuses = ["MO"]
    test_user.save()
    grant(test_user, "applicants", "get", scope)
    response = test_client.get(
        "/api/ams/applicants/students/export/", {"campus": campus}
    )
    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("campus,expected_count", [("MO", 0), ("SP", 1)])
def test_legacy_generation_only_sends_allowed_applicants(
    test_user, test_client, applicant, campus, expected_count
):
    move_to_sp(applicant)
    test_user.campuses = [campus]
    test_user.save()
    grant(test_user, "applicants", "get")
    grant(test_user, "applicant_docs", "get")
    remote = Mock(
        ok=True,
        content=b"zip",
        headers={"content-type": "application/zip"},
        status_code=200,
    )
    with patch(
        "ams.serializers.applicants.ApplicantSerializer.get_photo", return_value=""
    ), patch("ams.views.applicants.requests.get", return_value=remote) as request:
        response = test_client.get("/api/ams/applicants/generate-docs/")
    assert response.status_code == 200
    assert len(request.call_args.kwargs["json"]) == expected_count


@pytest.mark.django_db
def test_office_physical_modal_crud_works_without_staff(office, test_client, applicant):
    move_to_sp(applicant)
    url = f"/api/ams/applicants/{applicant.id}/exercise-results/"
    assert test_client.get(url).status_code == 200
    response = test_client.post(
        url, {"exercise_type": "RUN_60", "value": 8.3}, content_type="application/json"
    )
    assert response.status_code == 201
    response = test_client.patch(
        url + "RUN_60/", {"value": 9.0}, content_type="application/json"
    )
    assert response.status_code == 200
    assert response.json()["value"] == 9.0
    assert test_client.delete(url + "RUN_60/").status_code == 204
    assert (
        test_client.post(
            url + "override/", OVERRIDE_BODY, content_type="application/json"
        ).status_code
        == 403
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "scope,campus", [(Permission.Scope.SELF, "MO"), (Permission.Scope.ALL, "SP")]
)
def test_physical_access_cannot_bypass_owner_or_campus(
    test_user, test_client, applicant, scope, campus
):
    test_user.campuses = [campus]
    test_user.save()
    for method in ("get", "post"):
        grant(test_user, "exercise_results", method, scope)
    url = f"/api/ams/applicants/{applicant.id}/exercise-results/"
    assert test_client.get(url).status_code == 404
    assert (
        test_client.post(
            url,
            {"exercise_type": "RUN_60", "value": 8.3},
            content_type="application/json",
        ).status_code
        == 404
    )
