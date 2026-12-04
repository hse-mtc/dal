from django.db import transaction
from rest_framework import serializers

from drf_writable_nested.serializers import WritableNestedModelSerializer

from auth.models import Group
from common.serializers.milspecialties import MilspecialtySerializer
from common.serializers.universities import (
    UniversityInfoSerializer,
    UniversityInfoMutateSerializer,
)
from common.serializers.personal import (
    BirthInfoSerializer,
    ContactInfoSerializer,
    PhotoSerializer,
    PhotoMutateMixin,
    RelativeMutateSerializer,
    PassportSerializer,
    PersonalDocumentsInfoSerializer,
)

from lms.models.common import Milgroup
from lms.models.students import (
    Student,
    Skill,
    Note,
)

from lms.serializers.common import MilgroupSerializer


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = "__all__"


class StudentSerializer(serializers.ModelSerializer):
    fullname = serializers.CharField(read_only=True)
    milgroup = MilgroupSerializer(read_only=True)
    contact_info = ContactInfoSerializer(read_only=True)

    skills = SkillSerializer(
        many=True,
        read_only=True,
    )

    photo = PhotoSerializer(read_only=True)
    birth_info = BirthInfoSerializer(read_only=True)
    university_info = UniversityInfoSerializer(read_only=True)

    class Meta:
        model = Student
        fields = "__all__"


class StudentContactInfoSerializer(ContactInfoSerializer):
    personal_phone_number = serializers.RegexField(
        r"^\+?[78][0-9]{10}$",
        required=False,
        allow_blank=True,
        allow_null=True,
    )

    def validate(self, attrs):
        phone = attrs.get("personal_phone_number", serializers.empty)
        attrs = super().validate(attrs)
        if phone in (None, ""):
            attrs["personal_phone_number"] = phone
        return attrs


class StudentMutateSerializer(
    WritableNestedModelSerializer,
    PhotoMutateMixin,
):
    milgroup = serializers.PrimaryKeyRelatedField(
        queryset=Milgroup.objects.all(),
        required=False,
    )
    contact_info = StudentContactInfoSerializer(required=False)

    birth_info = BirthInfoSerializer(required=False)
    passport = PassportSerializer(required=False)
    personal_documents_info = PersonalDocumentsInfoSerializer(required=False)
    university_info = UniversityInfoMutateSerializer(required=False)
    family = RelativeMutateSerializer(required=False, many=True)

    class Meta:
        model = Student
        fields = "__all__"

    def create(self, validated_data):
        self.create_photo(validated_data)
        return super().create(validated_data)

    @transaction.atomic
    def update(self, instance: Student, validated_data):
        self.initial_data = dict(self.initial_data)
        for name in (
            "contact_info",
            "birth_info",
            "passport",
            "personal_documents_info",
            "university_info",
        ):
            data = self.initial_data.get(name)
            if not isinstance(data, dict):
                continue
            data = {
                key: value for key, value in data.items() if key not in ("id", "pk")
            }
            related = getattr(instance, name)
            if related is not None:
                data["pk"] = related.pk
            self.initial_data[name] = data
        replacing_photo = "image" in validated_data
        old_photo = instance.photo if replacing_photo else None
        self.create_photo(validated_data)
        replacement = validated_data.get("photo") if replacing_photo else None
        try:
            student = super().update(instance, validated_data)
        except Exception:
            if replacement is not None:
                replacement.image.delete(save=False)
            raise
        if old_photo is not None:
            transaction.on_commit(old_photo.delete)
        return student

    def validate(self, attrs):
        return super().validate(attrs)


class StudentPersonalDataMutateSerializer(StudentMutateSerializer):
    nested_fields = {
        "birth_info": {"date"},
        "contact_info": {"personal_email", "personal_phone_number"},
        "passport": {"series", "code", "ufms_name", "ufms_code", "issue_date"},
        "university_info": {"program", "group", "card_id", "graduation_year"},
    }

    class Meta(StudentMutateSerializer.Meta):
        fields = [
            "surname",
            "name",
            "patronymic",
            "birth_info",
            "contact_info",
            "passport",
            "university_info",
            "citizenship",
            "permanent_address",
        ]

    def to_internal_value(self, data):
        attrs = super().to_internal_value(data)
        message = "This field cannot be edited with personal-data permission."
        errors = {name: [message] for name in data if name not in self.fields}
        for name, allowed in self.nested_fields.items():
            nested = data.get(name)
            if isinstance(nested, dict):
                protected = {key: [message] for key in nested if key not in allowed}
                if protected:
                    errors[name] = protected
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class StudentShortSerializer(serializers.ModelSerializer):
    fullname = serializers.CharField(read_only=True)
    milgroup = MilgroupSerializer(read_only=True)

    class Meta:
        model = Student
        fields = ["id", "fullname", "milgroup"]


class StudentBasicInfoSerializer(serializers.ModelSerializer):
    fullname = serializers.CharField(read_only=True)
    milgroup = MilgroupSerializer(read_only=True)
    photo = PhotoSerializer(read_only=True)
    contact_info = ContactInfoSerializer(read_only=True)
    birth_info = BirthInfoSerializer(read_only=True)

    class Meta:
        model = Student
        fields = [
            "id",
            "fullname",
            "milgroup",
            "photo",
            "post",
            "contact_info",
            "status",
            "birth_info",
            "groups",
        ]


class StudentExtraInfoSerializer(serializers.ModelSerializer):
    contact_info = ContactInfoSerializer(read_only=True)
    passport = PassportSerializer(read_only=True)
    personal_documents_info = PersonalDocumentsInfoSerializer(read_only=True)
    university_info = UniversityInfoSerializer(read_only=True)
    milspecialty = MilspecialtySerializer(read_only=True)

    class Meta:
        model = Student
        fields = [
            "id",
            "contact_info",
            "milspecialty",
            "university_info",
            "citizenship",
            "permanent_address",
            "passport",
            "personal_documents_info",
        ]


class StudentSkillsSerializer(serializers.ModelSerializer):
    skills = SkillSerializer(many=True)

    class Meta:
        model = Student
        fields = ["skills"]


class NoteSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Note
        fields = "__all__"


class ApproveStudentSerializer(serializers.ModelSerializer):
    milgroup = MilgroupSerializer(
        read_only=True,
    )
    email = serializers.CharField(
        read_only=True,
        source="user.email",
    )
    phone = serializers.CharField(
        read_only=True,
        source="contact_info.personal_phone_number",
    )

    class Meta:
        model = Student
        fields = [
            "id",
            "fullname",
            "milgroup",
            "post",
            "email",
            "phone",
        ]


class ApproveStudentMutateSerializer(serializers.Serializer):
    def create(self, validated_data):
        pass

    def update(self, instance: Student, validated_data):
        user = instance.user
        user.is_active = True
        user.groups.set(Group.objects.filter(name="Студент"))
        user.save()
        return instance
