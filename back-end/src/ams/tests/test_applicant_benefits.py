import pytest
import xlsxwriter
from django.db import connection
from openpyxl import load_workbook

from auth.models import Permission
from ams.models.applicants import Applicant
from ams.serializers.applicants import ApplicantMutateSerializer
from ams.tests.test_applicant_validation import image_data
from ams.admin import ApplicantAdminForm
from ams.utils.export import default, detailed, comp_sel_protocol
from ams.utils.export.formats import Formats
from common.models.personal import PersonalDocumentsInfo


pytestmark = pytest.mark.django_db


def test_database_default_supports_legacy_writes(applicant):
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE ams_applicant SET benefit_bases = DEFAULT WHERE id = %s "
            "RETURNING benefit_bases",
            [applicant.pk],
        )
        assert cursor.fetchone() == ([],)


@pytest.fixture
def questionnaire(applicant, test_user, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    data = dict(ApplicantMutateSerializer(applicant).data)
    data.pop("id")
    data.update(
        citizenship="РФ",
        nationality="Русский",
        marital_status="SI",
        course_at_submission=2,
        personal_documents_info={
            "tax_id": "771234567890",
            "insurance_number": "123-456-789 00",
        },
        image=image_data(),
        agreement=True,
        isDataCorrect=True,
    )
    data["university_info"].pop("id")
    data["university_info"]["campus"] = "MO"
    data["contact_info"]["corporate_email"] = test_user.email
    return data


def grant(user, methods, scope):
    for method in methods:
        permission, _ = Permission.objects.get_or_create(
            viewset="applicants", method=method, scope=scope
        )
        user.permissions.add(permission)
    user.campuses = ["MO"]
    user.save()


@pytest.mark.parametrize("bases", [None, ["SVO"]])
def test_questionnaire_roundtrip_and_legacy_put(
    test_client, test_user, questionnaire, bases
):
    grant(test_user, ["post", "get", "put", "patch"], Permission.Scope.SELF)
    questionnaire.pop("benefit_bases")
    if bases is not None:
        questionnaire["benefit_bases"] = bases
    response = test_client.post(
        "/api/ams/applicants/", questionnaire, content_type="application/json"
    )
    assert response.status_code == 201, response.content
    applicant = Applicant.objects.get(user=test_user)
    url = f"/api/ams/applicants/{applicant.pk}/"
    assert test_client.get(url).json()["benefit_bases"] == (bases or [])
    assert applicant.application_process.preferential_right is False

    questionnaire.pop("benefit_bases", None)
    questionnaire["surname"] = "Петров"
    response = test_client.put(url, questionnaire, content_type="application/json")
    assert response.status_code == 200, response.content
    applicant.refresh_from_db()
    assert applicant.benefit_bases == (bases or [])
    assert applicant.surname == "Петров"

    response = test_client.patch(
        url, {"benefit_bases": []}, content_type="application/json"
    )
    assert response.status_code == 200, response.content
    assert test_client.get(url).json()["benefit_bases"] == []


@pytest.mark.parametrize(
    "scope,is_owner,campus,expected",
    [
        (Permission.Scope.SELF, True, "MO", 200),
        (Permission.Scope.SELF, False, "MO", 404),
        (Permission.Scope.ALL, False, "MO", 200),
        (Permission.Scope.ALL, False, "SP", 404),
        (None, False, "MO", 403),
    ],
)
def test_basis_edit_respects_scope_and_preserves_old_flag(
    test_client, test_user, applicant, scope, is_owner, campus, expected
):
    if scope is not None:
        grant(test_user, ["patch"], scope)
    test_user.campuses = [campus]
    test_user.save()
    if is_owner:
        applicant.user = test_user
        applicant.save()
    applicant.application_process.preferential_right = True
    applicant.application_process.mean_grade = 8
    applicant.application_process.save()

    response = test_client.patch(
        f"/api/ams/applicants/{applicant.pk}/",
        {"benefit_bases": ["SVO"]},
        content_type="application/json",
    )
    assert response.status_code == expected, response.content
    applicant.refresh_from_db()
    assert applicant.benefit_bases == (["SVO"] if expected == 200 else [])
    assert applicant.application_process.preferential_right is True
    assert applicant.application_process.mean_grade == 8


@pytest.mark.parametrize("bases", [["unknown"], "SVO", None])
def test_invalid_bases_are_rejected(test_client, test_user, applicant, bases):
    grant(test_user, ["patch"], Permission.Scope.ALL)
    response = test_client.patch(
        f"/api/ams/applicants/{applicant.pk}/",
        {"benefit_bases": bases},
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "benefit_bases" in response.json()
    applicant.refresh_from_db()
    assert applicant.benefit_bases == []


def test_application_list_keeps_bases_separate_from_preferential_right(
    test_client, test_user, applicant
):
    grant(test_user, ["get"], Permission.Scope.ALL)
    applicant.application_process.preferential_right = True
    applicant.application_process.save()
    url = "/api/ams/applicants/applications/"
    old_row = test_client.get(url, {"page_size": 20}).json()["results"][0]
    assert old_row["benefit_bases"] == []
    assert old_row["application_process"]["preferential_right"] is True

    applicant.benefit_bases = ["SVO"]
    applicant.save()
    row = test_client.get(url, {"page_size": 20}).json()["results"][0]
    assert row["benefit_bases"] == ["SVO"]
    assert row["application_process"]["preferential_right"] is True


def test_exports_keep_svo_separate_and_do_not_change_scores(applicant, tmp_path):
    applicant.personal_documents_info = PersonalDocumentsInfo.objects.create(
        tax_id="771234567890", insurance_number="123-456-789 00"
    )
    applicant.save()
    process = applicant.application_process
    process.preferential_right = True
    process.mean_grade = 8
    process.physical_test_grade = 90
    process.save()
    with xlsxwriter.Workbook(tmp_path / "formats.xlsx") as workbook:
        formats = Formats.from_workbook(workbook)
        before = comp_sel_protocol._make_applicant_row(applicant, formats, 0, {})
        applicant.benefit_bases = ["SVO"]
        applicant.save()
        after = comp_sel_protocol._make_applicant_row(applicant, formats, 0, {})
    assert before == after
    assert after[19][0] == "Да"
    assert after[21][0] == 170

    applicants = Applicant.objects.filter(pk=applicant.pk)
    specialties = type(applicant.milspecialty).objects.filter(
        pk=applicant.milspecialty_id
    )
    for generate, header_row, data_row in (
        (default.generate_export, 1, 2),
        (detailed.generate_applicants_detail, 1, 3),
    ):
        path = generate(applicants, specialties)
        try:
            exported = load_workbook(path)
            sheet = exported[applicant.milspecialty.code]
            columns = {
                cell.value: cell.column for cell in sheet[header_row] if cell.value
            }
            assert sheet.cell(data_row, columns["Льготные основания"]).value == "СВО"
            if generate == default.generate_export:
                assert sheet.cell(data_row, columns["ПП"]).value == "Да"
                assert sheet.cell(data_row, columns["Итог"]).value == 170
            exported.close()
        finally:
            path.unlink()


def test_admin_basis_field_has_named_choices_and_can_be_cleared():
    field = ApplicantAdminForm().fields["benefit_bases"]
    assert dict(field.choices)["SVO"] == "СВО"
    assert field.clean(["SVO"]) == ["SVO"]
    assert field.clean([]) == []
