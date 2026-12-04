import base64

import pytest
from docx import Document

from proto import Applicant
import service


@pytest.mark.parametrize("course", [2, 3, None])
def test_statement_uses_application_course_or_blank_for_legacy(course, tmp_path, monkeypatch):
    payload = {
        "surname": "Иванов",
        "name": "Иван",
        "surname_genitive": "Иванова",
        "name_genitive": "Ивана",
        "citizenship": "РФ",
        "permanent_address": "Москва",
        "birth_info": {"date": "2005-01-01", "country": "Россия", "place": "Москва"},
        "contact_info": {"corporate_email": "course@example.test"},
        "university_info": {
            "program": {"code": "09.03.01", "faculty": {"title": "ФКН"}},
            "campus": "MO",
            "group": "БИВ234",
            "card_id": "123",
        },
        "recruitment_office": "Военкомат",
        "milspecialty": {"code": "123", "title": "Военная специальность"},
        "family": [],
        "photo": base64.b64encode(service.DUMMY_IMAGE.read_bytes()).decode(),
    }
    if course is not None:
        payload["course_at_submission"] = course
    applicant = Applicant(**payload)
    monkeypatch.setattr(service, "GENERATED_DIR", tmp_path)
    generator = service.WatchDocService.__new__(service.WatchDocService)
    generator.jinja_env = generator._init_jinja_env()
    generator.generate_documents(applicant)

    output = tmp_path / "course@example.test"
    assert len(list(output.glob("*.docx"))) == len(service.DOCUMENTS)
    document = Document(output / "Заявление на поступление.docx")
    text = " ".join(document.element.body.itertext())
    assert f"От студента {course or '___'} курса" in text
    assert "От студента 1 курса" not in text
