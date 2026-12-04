import pytest
from rest_framework.test import APIClient

from auth.models import Permission
from common.models.personal import BirthInfo, ContactInfo
from lms.models.common import Milfaculty, Milgroup
from lms.models.students import Student


@pytest.fixture
def student(test_user):
    faculty = Milfaculty.objects.create(title="Student editing", abbreviation="SE")
    group = Milgroup.objects.create(
        title="Student editing", weekday=1, milfaculty=faculty
    )
    return Student.objects.create(
        user=test_user,
        surname="Иванов",
        name="Иван",
        status=Student.Status.STUDYING,
        milgroup=group,
        contact_info=ContactInfo.objects.create(
            corporate_email="account@example.test",
            personal_email="personal@example.test",
            personal_phone_number="79001234567",
        ),
        birth_info=BirthInfo.objects.create(
            date="2005-01-01", country="Россия", place="Москва"
        ),
    )


def grant(user, scope=Permission.Scope.SELF):
    for method in ("get", "patch"):
        permission, _ = Permission.objects.get_or_create(
            viewset="students",
            method=method,
            scope=scope,
            defaults={"name": f"students {method}"},
        )
        user.permissions.add(permission)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.mark.django_db
def test_student_nested_patch_round_trip_preserves_other_contact_and_birth_fields(
    student,
):
    grant(student.user)
    client = client_for(student.user)
    url = f"/api/lms/students/{student.pk}/"
    response = client.patch(
        url,
        {
            "permanent_address": "Новый адрес",
            "birth_info": {"date": "2004-02-01"},
            "contact_info": {"personal_phone_number": "89991234567"},
        },
        format="json",
    )
    assert response.status_code == 200, response.data
    data = client.get(url).data
    assert data["contact_info"] == {
        "corporate_email": "account@example.test",
        "personal_email": "personal@example.test",
        "personal_phone_number": "79991234567",
    }
    assert data["birth_info"] == {
        "date": "2004-02-01",
        "country": "Россия",
        "place": "Москва",
    }
    assert data["permanent_address"] == "Новый адрес"


@pytest.mark.django_db
@pytest.mark.parametrize("empty", [None, ""])
def test_student_can_clear_optional_contact_fields(student, empty):
    grant(student.user)
    client = client_for(student.user)
    response = client.patch(
        f"/api/lms/students/{student.pk}/",
        {
            "contact_info": {"personal_phone_number": empty, "personal_email": empty},
        },
        format="json",
    )
    assert response.status_code == 200, response.data
    student.contact_info.refresh_from_db()
    assert student.contact_info.personal_phone_number == empty
    assert student.contact_info.personal_email == empty
    assert student.contact_info.corporate_email == "account@example.test"


@pytest.mark.django_db
def test_student_patch_requires_permission_and_self_does_not_authorize_other_students(
    student,
):
    client = client_for(student.user)
    url = f"/api/lms/students/{student.pk}/"
    assert client.patch(url, {"citizenship": "РФ"}).status_code == 403
    grant(student.user)
    other = Student.objects.create(
        surname="Другой",
        name="Студент",
        status=Student.Status.STUDYING,
        milgroup=student.milgroup,
        contact_info=ContactInfo.objects.create(),
    )
    assert (
        client.patch(
            f"/api/lms/students/{other.pk}/", {"citizenship": "РФ"}
        ).status_code
        == 404
    )
    student.refresh_from_db()
    assert student.citizenship == ""


@pytest.mark.django_db
def test_incomplete_new_nested_relation_is_a_validation_error(student):
    grant(student.user)
    response = client_for(student.user).patch(
        f"/api/lms/students/{student.pk}/",
        {
            "permanent_address": "Must not persist",
            "passport": {"series": "1234"},
        },
        format="json",
    )
    assert response.status_code == 400, response.data
    assert "issue_date" in response.data["passport"]
    student.refresh_from_db()
    assert student.permanent_address == ""
    assert student.passport is None


@pytest.mark.django_db
def test_limited_serializer_rejects_protected_fields_and_nested_ids(student):
    from lms.serializers.students import StudentPersonalDataMutateSerializer

    for payload, field in [
        ({"status": "EX"}, "status"),
        ({"post": "GC"}, "post"),
        ({"milgroup": student.milgroup_id}, "milgroup"),
        ({"user": student.user_id}, "user"),
        ({"contact_info": {"corporate_email": "other@example.test"}}, "contact_info"),
        ({"university_info": {"id": 999}}, "university_info"),
        ({"birth_info": {"pk": 999}}, "birth_info"),
    ]:
        serializer = StudentPersonalDataMutateSerializer(
            student, data=payload, partial=True
        )
        assert not serializer.is_valid(), payload
        assert field in serializer.errors


@pytest.mark.django_db
def test_nested_ids_cannot_retarget_another_students_contact(student):
    other = ContactInfo.objects.create(personal_email="other@example.test")
    original_id = student.contact_info_id
    grant(student.user)
    response = client_for(student.user).patch(
        f"/api/lms/students/{student.pk}/",
        {
            "contact_info": {
                "id": other.pk,
                "pk": other.pk,
                "personal_email": "updated@example.test",
            },
        },
        format="json",
    )
    assert response.status_code == 200, response.data
    student.refresh_from_db()
    other.refresh_from_db()
    assert student.contact_info_id == original_id
    assert student.contact_info.personal_email == "updated@example.test"
    assert other.personal_email == "other@example.test"


@pytest.mark.django_db
def test_invalid_later_nested_field_rolls_back_contact_change(student):
    grant(student.user)
    response = client_for(student.user).patch(
        f"/api/lms/students/{student.pk}/",
        {
            "contact_info": {"personal_email": "must-not-persist@example.test"},
            "passport": {"series": "1234"},
        },
        format="json",
    )
    assert response.status_code == 400, response.data
    student.refresh_from_db()
    assert student.contact_info.personal_email == "personal@example.test"


@pytest.mark.django_db
def test_missing_nested_records_can_be_created_then_edited_with_null_graduation_year(
    student,
):
    from common.models.universities import Faculty, Program

    faculty = Faculty.objects.create(title="Test faculty", campus="MO")
    program = Program.objects.create(
        title="Test program", code="09.03.04", faculty=faculty
    )
    grant(student.user)
    client = client_for(student.user)
    url = f"/api/lms/students/{student.pk}/"
    payload = {
        "university_info": {
            "program": program.pk,
            "group": "БПИ231",
            "card_id": "123",
            "graduation_year": 2029,
        },
        "passport": {
            "series": "1234",
            "code": "123456",
            "ufms_name": "МВД",
            "ufms_code": "123-456",
            "issue_date": "2020-01-01",
        },
    }
    response = client.patch(url, payload, format="json")
    assert response.status_code == 200, response.data
    student.refresh_from_db()
    old_ids = (student.university_info_id, student.passport_id)
    response = client.patch(
        url,
        {
            "university_info": {"graduation_year": None},
            "passport": {"code": "654321"},
        },
        format="json",
    )
    assert response.status_code == 200, response.data
    data = client.get(f"/api/lms/students/extra/{student.pk}/").data
    assert data["university_info"]["graduation_year"] is None
    assert data["university_info"]["program"]["id"] == program.pk
    assert data["passport"]["code"] == "654321"
    assert data["passport"]["ufms_name"] == "МВД"
    student.refresh_from_db()
    assert (student.university_info_id, student.passport_id) == old_ids


@pytest.mark.django_db
def test_failed_nested_update_keeps_old_photo_and_leaves_no_replacement_file(
    student, settings, tmp_path, django_capture_on_commit_callbacks
):
    import base64
    from io import BytesIO
    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile
    from common.models.personal import Photo

    settings.MEDIA_ROOT = tmp_path
    output = BytesIO()
    Image.new("RGB", (2, 2), "blue").save(output, format="PNG")
    content = output.getvalue()
    old_photo = Photo.objects.create(image=SimpleUploadedFile("old.png", content))
    student.photo = old_photo
    student.save()
    original_id = old_photo.pk
    original_name = old_photo.image.name
    grant(student.user)
    client = client_for(student.user)
    url = f"/api/lms/students/{student.pk}/"
    image = base64.b64encode(content).decode()
    response = client.patch(
        url, {"image": image, "passport": {"series": "1234"}}, format="json"
    )
    assert response.status_code == 400, response.data
    student.refresh_from_db()
    assert student.photo_id == original_id
    assert old_photo.image.storage.exists(original_name)
    assert {
        str(path.relative_to(tmp_path))
        for path in tmp_path.rglob("*")
        if path.is_file()
    } == {original_name}
    with django_capture_on_commit_callbacks(execute=True):
        response = client.patch(url, {"image": image}, format="json")
    assert response.status_code == 200, response.data
    student.refresh_from_db()
    assert student.photo_id != original_id
    assert student.photo.image.storage.exists(student.photo.image.name)
    assert not old_photo.image.storage.exists(original_name)
