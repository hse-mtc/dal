from django.db import transaction
from rest_framework import serializers
from drf_writable_nested.serializers import WritableNestedModelSerializer

from common.serializers.personal import RelativeSerializer
from ams.models.applicants import Applicant
from ams.serializers.applicants import ApplicantSerializer, ApplicantMutateSerializer
from ams.serializers.validation import (
    ApplicantContactSerializer,
    ApplicantRelativeSerializer,
)


class CardContactSerializer(ApplicantContactSerializer):
    class Meta(ApplicantContactSerializer.Meta):
        exclude = None
        fields = ["personal_email", "personal_phone_number"]

    def validate(self, attrs):
        phone = attrs.get("personal_phone_number", serializers.empty)
        attrs = super().validate(attrs)
        if phone in (None, ""):
            attrs["personal_phone_number"] = phone
        return attrs


def pin_nested_data(serializer, instance, names):
    serializer.initial_data = dict(serializer.initial_data)
    for name in names:
        data = serializer.initial_data.get(name)
        if not isinstance(data, dict):
            continue
        data = dict(data)
        related = getattr(instance, name)
        if related is not None:
            data["pk"] = related.pk
        serializer.initial_data[name] = data


class CardRelativeSerializer(ApplicantRelativeSerializer):
    contact_info = CardContactSerializer()

    class Meta(ApplicantRelativeSerializer.Meta):
        exclude = None
        fields = "__all__"

    def update(self, instance, validated_data):
        pin_nested_data(self, instance, ("birth_info", "contact_info"))
        return super().update(instance, validated_data)


class CardRelativeReadSerializer(RelativeSerializer):
    class Meta(RelativeSerializer.Meta):
        exclude = None
        fields = "__all__"


class ApplicantCardReadSerializer(ApplicantSerializer):
    family = CardRelativeReadSerializer(many=True, read_only=True)

    def get_photo(self, obj):
        if obj.photo is None or not obj.photo.image:
            return None
        return super().get_photo(obj)


class ApplicantCardWriteSerializer(ApplicantMutateSerializer):
    contact_info = CardContactSerializer()
    family = CardRelativeSerializer(many=True, required=False)

    class Meta:
        model = Applicant
        fields = [
            "surname",
            "name",
            "patronymic",
            "surname_genitive",
            "name_genitive",
            "patronymic_genitive",
            "recruitment_office",
            "citizenship",
            "nationality",
            "marital_status",
            "permanent_address",
            "birth_info",
            "passport",
            "personal_documents_info",
            "university_info",
            "course_at_submission",
            "contact_info",
            "family",
            "image",
            "milspecialty",
            "benefit_bases",
            "user",
        ]
        extra_kwargs = {"user": {"read_only": True}}

    def check_fields(self, data, fields, allow_id=False):
        errors = {}
        for name, value in data.items():
            field = fields.get(name)
            if allow_id and name == "id":
                continue
            if field is None or (field.read_only and name != "user"):
                errors[name] = ["Это поле нельзя изменить через карточку анкеты"]
            elif isinstance(field, serializers.ModelSerializer) and isinstance(
                value, dict
            ):
                nested = self.check_fields(value, field.fields)
                if nested:
                    errors[name] = nested
        return errors

    def to_internal_value(self, data):
        attrs = super().to_internal_value(data)
        errors = self.check_fields(data, self.fields)
        family_errors = []
        owned = set(self.instance.family.values_list("pk", flat=True))
        seen = set()
        for member in data.get("family", []):
            error = self.check_fields(
                member, self.fields["family"].child.fields, allow_id=True
            )
            if "id" in member:
                try:
                    member_id = serializers.IntegerField(min_value=1).run_validation(
                        member["id"]
                    )
                    if member_id in seen:
                        error["id"] = ["Родственник указан повторно"]
                    seen.add(member_id)
                    if member_id not in owned:
                        error["id"] = ["Родственник не относится к этой анкете"]
                except serializers.ValidationError as exc:
                    error["id"] = exc.detail
            if "id" not in member:
                complete = CardRelativeSerializer(data=member, context=self.context)
                if not complete.is_valid():
                    error.update(complete.errors)
            family_errors.append(error)
        if any(family_errors):
            errors["family"] = family_errors
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def validate(self, attrs):
        family = attrs.pop("family", serializers.empty)
        if family is not serializers.empty:
            owned = {member.pk: member for member in self.instance.family.all()}
            parents = []
            for index, (member, raw) in enumerate(
                zip(family, self.initial_data["family"])
            ):
                previous = owned.get(int(raw["id"])) if "id" in raw else None
                relation = member.get("type", previous.type if previous else None)
                phone = member.get("contact_info", {}).get(
                    "personal_phone_number",
                    previous.contact_info.personal_phone_number
                    if previous and previous.contact_info
                    else None,
                )
                if relation in ("MO", "FA"):
                    parents.append((index, phone))
            if parents and not any(phone for _, phone in parents):
                errors = [{} for _ in family]
                errors[parents[0][0]] = {
                    "contact_info": {
                        "personal_phone_number": "Укажите телефон хотя бы одного из родителей"
                    }
                }
                raise serializers.ValidationError({"family": errors})
        attrs = super().validate(attrs)
        if family is not serializers.empty:
            attrs["family"] = family
        program = attrs.get("university_info", {}).get("program")
        request = self.context["request"]
        if (
            program
            and not request.user.is_superuser
            and program.faculty.campus not in request.user.campuses
        ):
            raise serializers.ValidationError(
                {"university_info": {"program": "Нет доступа к выбранному кампусу"}}
            )
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        pin_nested_data(
            self,
            instance,
            (
                "birth_info",
                "passport",
                "personal_documents_info",
                "university_info",
                "contact_info",
            ),
        )
        replacing_photo = "image" in validated_data
        old_photo = instance.photo if replacing_photo else None
        self.create_photo(validated_data)
        replacement = validated_data.get("photo") if replacing_photo else None
        try:
            applicant = WritableNestedModelSerializer.update(
                self, instance, validated_data
            )
        except Exception:
            if replacement is not None:
                replacement.image.delete(save=False)
            raise
        if old_photo is not None:
            transaction.on_commit(old_photo.delete)
        return applicant
