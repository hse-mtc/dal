import pytest
from rest_framework.test import APIClient

from auth.models import Group, Permission, User
from common.models.personal import ContactInfo
from lms.models.common import Milfaculty, Milgroup
from lms.models.students import Student
from lms.models.teachers import Teacher


@pytest.fixture
def students(db):
    faculty = Milfaculty.objects.create(title="First", abbreviation="F")
    other_faculty = Milfaculty.objects.create(title="Other", abbreviation="O")
    groups = [
        Milgroup.objects.create(title="101", weekday=0, milfaculty=faculty),
        Milgroup.objects.create(title="102", weekday=0, milfaculty=faculty),
        Milgroup.objects.create(title="201", weekday=0, milfaculty=other_faculty),
    ]
    return [
        Student.objects.create(
            surname=f"Student {index}",
            name="Test",
            status=Student.Status.STUDYING,
            user=User.objects.create_user(
                email=f"student{index}@example.com", password="test"
            ),
            milgroup=group,
            contact_info=ContactInfo.objects.create(),
        )
        for index, group in enumerate([groups[0], *groups])
    ]


READ_PATHS = [
    "{id}/",
    "basic/{id}/",
    "extra/{id}/",
    "skills/{id}/",
    "{id}/performance/",
]


@pytest.mark.django_db
@pytest.mark.parametrize("path", READ_PATHS)
def test_student_card_requires_explicit_read_permission(test_client, students, path):
    response = test_client.get(f"/api/lms/students/{path.format(id=students[0].id)}")
    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("path", READ_PATHS)
@pytest.mark.parametrize(
    "scope,allowed",
    [
        ("self", [0]),
        ("milgroup", [0, 1]),
        ("milfaculty", [0, 1, 2]),
        ("all", [0, 1, 2, 3]),
    ],
)
def test_student_card_uses_the_same_group_scope_as_main_api(
    students, path, scope, allowed
):
    user = students[0].user
    role = Group.objects.create(name="Reader")
    role.permissions.add(
        Permission.objects.create(
            viewset="students",
            method="get",
            scope=getattr(Permission.Scope, scope.upper()),
        )
    )
    user.groups.add(role)
    client = APIClient()
    client.force_authenticate(user)
    for index, student in enumerate(students):
        response = client.get(f"/api/lms/students/{path.format(id=student.id)}")
        assert response.status_code == (200 if index in allowed else 404)


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["basic/", "extra/", "skills/"])
def test_student_card_lists_stay_scoped_and_read_only(students, su_client, path):
    user = students[0].user
    user.permissions.add(
        Permission.objects.create(
            viewset="students", method="get", scope=Permission.Scope.SELF
        )
    )
    client = APIClient()
    client.force_authenticate(user)
    response = client.get(f"/api/lms/students/{path}")
    assert response.status_code == 200
    assert len(response.data) == 1
    assert su_client.post(f"/api/lms/students/{path}", {}).status_code == 405


@pytest.mark.django_db
@pytest.mark.parametrize("path", READ_PATHS)
def test_teacher_reads_only_students_from_assigned_milgroups(students, path):
    user = User.objects.create_user(email="teacher@example.com", password="test")
    teacher = Teacher.objects.create(
        user=user,
        surname="Teacher",
        name="Test",
        rank=Teacher.Rank.MAJOR,
        milfaculty=students[0].milfaculty,
    )
    teacher.milgroups.add(students[0].milgroup)
    user.permissions.add(
        Permission.objects.create(
            viewset="students", method="get", scope=Permission.Scope.MILGROUP
        )
    )
    client = APIClient()
    client.force_authenticate(user)
    for index, student in enumerate(students):
        response = client.get(f"/api/lms/students/{path.format(id=student.id)}")
        assert response.status_code == (200 if index < 2 else 404)


@pytest.mark.django_db
def test_broad_and_personal_data_scopes_can_be_evaluated_independently(students):
    from types import SimpleNamespace

    from django.core.management import call_command

    from ams.views.applicants import ApplicantStoredDocumentsPermission
    from lms.views.students import (
        StudentPermission,
        StudentPersonalDataPermission,
        StudentViewSet,
    )

    call_command("register_permissions")
    user = students[0].user
    user.permissions.add(
        Permission.objects.get(
            viewset="students", method="patch", scope=Permission.Scope.SELF
        ),
        Permission.objects.get(
            viewset=StudentPersonalDataPermission.permission_class,
            method="patch",
            scope=Permission.Scope.ALL,
        ),
    )
    view = StudentViewSet()
    view.request = SimpleNamespace(user=user, method="PATCH")
    assert list(view.get_scoped_queryset(StudentPermission)) == [students[0]]
    assert set(view.get_scoped_queryset(StudentPersonalDataPermission)) == set(students)
    assert (
        Permission.objects.get(
            viewset=ApplicantStoredDocumentsPermission.permission_class,
            method="get",
            scope=Permission.Scope.ALL,
        ).codename
        == "applicant_documents.get.all"
    )
