from unittest.mock import patch

import pytest
from django.core.management import call_command

from auth.models import Permission
from common.models.personal import BirthInfo, ContactInfo, Relative
from common.models.universities import Faculty, Program


@pytest.fixture
def office(test_user, test_client):
    call_command("register_permissions")
    call_command("provision_office_role", "--user", test_user.email)
    test_user.refresh_from_db()
    return test_user


def url(applicant):
    return f"/api/ams/applicants/{applicant.pk}/?for_edit=true"


def change(client, applicant, data):
    return client.patch(url(applicant), data, content_type="application/json")


def mother(applicant):
    member = Relative.objects.create(
        type="MO",
        surname="Тестова",
        name="Анна",
        patronymic="",
        citizenship="РФ",
        permanent_address="Москва",
        birth_info=BirthInfo.objects.create(
            date="1980-01-01", country="Россия", place="Тула"
        ),
        contact_info=ContactInfo.objects.create(personal_phone_number="79991234567"),
    )
    applicant.family.add(member)
    return member


@pytest.mark.django_db
def test_office_round_trip_preserves_owner_nested_records_and_legacy_blanks(
    office, test_client, applicant
):
    ids = applicant.user_id, applicant.contact_info_id, applicant.passport_id
    assert test_client.get(url(applicant)).json()["photo"] is None
    with patch("ams.views.applicants.requests.post") as documents:
        response = change(
            test_client,
            applicant,
            {
                "surname": "Петров",
                "surname_genitive": "Петрова",
                "contact_info": {
                    "personal_email": "new@example.test",
                    "personal_phone_number": "",
                },
                "passport": {"ufms_name": "МВД России"},
                "university_info": {"group": "БПИ2601"},
                "course_at_submission": 2,
                "permanent_address": "Тула",
            },
        )
    assert response.status_code == 200, response.data
    documents.assert_not_called()
    applicant.refresh_from_db()
    assert (applicant.user_id, applicant.contact_info_id, applicant.passport_id) == ids
    assert applicant.contact_info.corporate_email == "override@edu.hse.ru"
    assert applicant.contact_info.personal_phone_number == ""
    assert applicant.passport.code == "222222"
    assert applicant.passport.ufms_name == "МВД России"
    assert applicant.personal_documents_info is None
    assert applicant.course_at_submission == 2
    data = test_client.get(url(applicant)).json()
    assert (data["surname"], data["surname_genitive"]) == ("Петров", "Петрова")
    assert data["university_info"]["group"] == "БПИ2601"
    office.refresh_from_db()
    assert set(office.campuses) == {"MO", "SP", "NN", "PE", "VA"}
    assert not office.is_staff and not office.is_superuser


@pytest.mark.django_db
def test_family_patch_keeps_ids_omitted_values_and_replaces_membership(
    office, test_client, applicant
):
    member = mother(applicant)
    birth_id = member.birth_info_id
    assert test_client.get(url(applicant)).json()["family"][0]["id"] == member.pk
    response = change(
        test_client,
        applicant,
        {"family": [{"id": member.pk, "birth_info": {"place": "Казань"}}]},
    )
    assert response.status_code == 200, response.data
    member.refresh_from_db()
    assert member.birth_info_id == birth_id
    assert member.birth_info.country == "Россия"
    assert member.birth_info.place == "Казань"
    assert member.contact_info.personal_phone_number == "79991234567"
    response = change(
        test_client,
        applicant,
        {"family": [{"id": member.pk, "contact_info": {"personal_phone_number": ""}}]},
    )
    assert response.status_code == 400
    member.contact_info.refresh_from_db()
    assert member.contact_info.personal_phone_number == "79991234567"
    assert change(test_client, applicant, {"family": []}).status_code == 200
    assert not applicant.family.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "data",
    [
        {"application_process": {"enrolled": True}},
        {"contact_info": {"corporate_email": "changed@example.test"}},
        {"passport": {"pk": 1}},
        {"generate_documents": True},
        {"agreement": True},
    ],
)
def test_card_rejects_fields_outside_questionnaire_atomically(
    office, test_client, applicant, data
):
    response = change(test_client, applicant, {"surname": "Петров", **data})
    assert response.status_code == 400, response.data
    applicant.refresh_from_db()
    assert applicant.surname == "Тестов"


@pytest.mark.django_db
def test_card_rejects_foreign_and_duplicate_relative_ids(
    office, test_client, applicant
):
    member = mother(applicant)
    applicant.family.remove(member)
    response = change(
        test_client, applicant, {"family": [{"id": member.pk, "name": "Елена"}]}
    )
    assert response.status_code == 400
    member.refresh_from_db()
    assert member.name == "Анна"
    applicant.family.add(member)
    assert (
        change(
            test_client, applicant, {"family": [{"id": member.pk}, {"id": member.pk}]}
        ).status_code
        == 400
    )


@pytest.mark.django_db
def test_card_requires_all_scope_and_current_and_target_campus(
    test_user, test_client, applicant
):
    assert test_client.get(url(applicant)).status_code == 403
    assert change(test_client, applicant, {"name": "Иван"}).status_code == 403
    applicant.user = test_user
    applicant.save()
    test_user.campuses = ["MO"]
    test_user.save()
    for method in ("get", "patch"):
        test_user.permissions.add(
            Permission.objects.create(
                viewset="applicants", method=method, scope=Permission.Scope.SELF
            )
        )
    assert test_client.get(url(applicant)).status_code == 403
    assert change(test_client, applicant, {"name": "Иван"}).status_code == 403
    response = test_client.patch(
        f"/api/ams/applicants/{applicant.pk}/",
        {"name": "Иван"},
        content_type="application/json",
    )
    assert response.status_code == 200, response.data
    test_user.permissions.clear()
    for method in ("get", "patch"):
        test_user.permissions.add(
            Permission.objects.create(
                viewset="applicants", method=method, scope=Permission.Scope.ALL
            )
        )
    faculty = Faculty.objects.create(title="СПб", abbreviation="СПб", campus="SP")
    program = Program.objects.create(
        title="Программа", code="02.03.01", faculty=faculty
    )
    assert (
        change(
            test_client, applicant, {"university_info": {"program": program.pk}}
        ).status_code
        == 400
    )
    test_user.campuses = ["SP"]
    test_user.save()
    assert test_client.get(url(applicant)).status_code == 404
    assert change(test_client, applicant, {"name": "Пётр"}).status_code == 404


@pytest.mark.django_db
def test_new_family_member_requires_complete_data_and_can_be_added(
    office, test_client, applicant
):
    assert (
        change(
            test_client, applicant, {"family": [{"type": "BR", "name": "Иван"}]}
        ).status_code
        == 400
    )
    response = change(
        test_client,
        applicant,
        {
            "family": [
                {
                    "type": "BR",
                    "surname": "Тестов",
                    "name": "Иван",
                    "patronymic": "",
                    "citizenship": "РФ",
                    "permanent_address": "Тула",
                    "birth_info": {
                        "date": "2008-02-01",
                        "country": "Россия",
                        "place": "Тула",
                    },
                    "contact_info": {"personal_email": "", "personal_phone_number": ""},
                }
            ]
        },
    )
    assert response.status_code == 200, response.data
    member = applicant.family.get()
    assert member.birth_info.place == "Тула"
    assert member.name == "Иван"


@pytest.mark.django_db
def test_photo_replacement_is_atomic_and_cleans_up_files(
    office,
    test_client,
    applicant,
    settings,
    tmp_path,
    django_capture_on_commit_callbacks,
):
    import base64
    from io import BytesIO
    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile
    from common.models.personal import Photo
    from rest_framework.exceptions import ValidationError

    settings.MEDIA_ROOT = tmp_path
    output = BytesIO()
    Image.new("RGB", (3, 4), "blue").save(output, format="PNG")
    content = output.getvalue()
    old_photo = Photo.objects.create(image=SimpleUploadedFile("old.png", content))
    applicant.photo = old_photo
    applicant.save()
    old_id, old_name = old_photo.pk, old_photo.image.name
    data = {"image": base64.b64encode(content).decode(), "surname": "Петров"}
    with patch(
        "ams.serializers.applicant_card.WritableNestedModelSerializer.update",
        side_effect=ValidationError({"passport": "Ошибка сохранения"}),
    ):
        response = change(test_client, applicant, data)
    assert response.status_code == 400
    applicant.refresh_from_db()
    assert (applicant.photo_id, applicant.surname) == (old_id, "Тестов")
    assert {
        str(path.relative_to(tmp_path))
        for path in tmp_path.rglob("*")
        if path.is_file()
    } == {old_name}
    with django_capture_on_commit_callbacks(execute=True):
        response = change(test_client, applicant, data)
    assert response.status_code == 200, response.data
    applicant.refresh_from_db()
    assert applicant.photo_id != old_id
    assert applicant.photo.image.storage.exists(applicant.photo.image.name)
    assert not old_photo.image.storage.exists(old_name)
