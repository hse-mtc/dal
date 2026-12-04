<template>
  <ExpandBox title="Основное" non-expandable>
    <div class="general-info">
      <el-upload
        v-loading="loading || studentPostsAreLoading || studentStatusesAreLoading"
        class="avatar-uploader"
        action="/api/lms/students/"
        :show-file-list="false"
        :before-upload="beforeAvatarUpload"
        :disabled="!canUploadPhoto"
      >
        <img
          v-if="displayInfo.photo"
          :src="`/media/` + displayInfo.photo.image"
          class="avatar"
        >
        <i v-else class="el-icon-user avatar-uploader-icon" />
      </el-upload>
      <el-form
        ref="form"
        class="form"
        :model="modifyInfo"
        :rules="rules"
        label-position="right"
        label-width="200px"
        size="mini"
        :disabled="loading || studentPostsAreLoading || studentStatusesAreLoading"
        hide-required-asterisk
      >
        <el-form-item class="actions">
          <transition name="el-fade-in" mode="out-in">
            <div v-if="modify">
              <el-button type="primary" plain @click="save">
                Сохранить
              </el-button>
              <el-button type="warning" plain @click="reset">
                Отмена
              </el-button>
            </div>
            <template v-else>
              <el-button
                v-if="canEditGeneral"
                type="info"
                plain
                icon="el-icon-edit"
                @click="startModify"
              >
                Редактировать
              </el-button>
            </template>
          </transition>
        </el-form-item>
        <p v-if="Object.keys(errors).length" class="save-error" role="alert">
          {{ Object.values(errors).join(" ") }}
        </p>
        <el-form-item label="ФИО:" prop="fullname" :error="errors.surname || errors.name || errors.patronymic">
          <transition name="el-fade-in" mode="out-in">
            <el-input v-if="modify" v-model="modifyInfo.fullname" />
            <span v-else class="field-value"> {{ displayInfo.fullname }} </span>
          </transition>
        </el-form-item>
        <el-form-item label="Дата рождения:" prop="birth_info.date" :error="errors['birth_info.date']">
          <transition name="el-fade-in" mode="out-in">
            <el-date-picker
              v-if="modify"
              v-model="modifyInfo.birth_info.date"
              type="date"
              style="width: 100%;"
              :picker-options="{
                disabledDate(time) {
                  return time.getTime() > Date.now();
                },
                firstDayOfWeek: 1,
              }"
              format="dd.MM.yyyy"
              value-format="yyyy-MM-dd"
              :clearable="false"
            />
            <span v-else class="field-value">
              {{
                displayInfo.birth_info
                  ? formatDate(displayInfo.birth_info.date)
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Статус:" prop="status">
          <transition name="el-fade-in" mode="out-in">
            <el-select
              v-if="modify && isSuperuser"
              v-model="modifyInfo.status"
              value-key="status"
              style="display: block"
            >
              <el-option
                v-for="status in studentStatuses"
                :key="status.value"
                :label="status.label"
                :value="status.value"
              />
            </el-select>
            <span v-else class="field-value">
              {{ studentStatusLabelFromValue(displayInfo.status) }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Должность:">
          <transition name="el-fade-in" mode="out-in">
            <el-select
              v-if="modify && isSuperuser"
              v-model="modifyInfo.post"
              value-key="id"
              clearable
              style="display: block"
            >
              <el-option
                v-for="post in studentPosts"
                :key="post.value"
                :label="post.label"
                :value="post.value"
              />
            </el-select>
            <span v-else class="field-value">
              {{ studentPostLabelFromValueOrDefault(displayInfo.post, "---") }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Взвод:" prop="milgroup">
          <transition name="el-fade-in" mode="out-in">
            <el-select
              v-if="modify && isSuperuser"
              v-model="modifyInfo.milgroup.id"
              value-key="milgroup"
              style="display: block"
            >
              <el-option
                v-for="item in milgroups"
                :key="item.id"
                :label="item.title"
                :value="item.id"
              >
                <span style="float: left">{{ item.title }}</span>
                <span style="float: right; color: #8492a6; font-size: 13px">{{
                  item.milfaculty.abbreviation
                }}</span>
              </el-option>
            </el-select>
            <span v-else class="field-value">
              {{ displayInfo.milgroup ? displayInfo.milgroup.title : "---" }}
              <sub>
                {{
                  displayInfo.milgroup
                    ? displayInfo.milgroup.milfaculty.title
                    : "---"
                }}
              </sub>
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Телефон:" :error="errors['contact_info.personal_phone_number']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.contact_info.personal_phone_number"
              v-maska="'# (###) ###-##-##'"
            />
            <span v-else class="field-value">
              {{
                displayInfo.contact_info &&
                  displayInfo.contact_info.personal_phone_number
                  ? maskPhone(displayInfo.contact_info.personal_phone_number)
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Обязанности:">
          <transition name="el-fade-in" mode="out-in">
            <span class="field-value">
              {{ displayInfo.groupNames !== ""
                ? displayInfo.groupNames
                : "---" }}
            </span>
          </transition>
        </el-form-item>
      </el-form>
    </div>
  </ExpandBox>
</template>

<script>
import ExpandBox from "@/components/ExpandBox/ExpandBox.vue";
import { findStudentBasic, patchStudent } from "@/api/students";
import { getError, patchError } from "@/utils/message";
import moment from "moment";
import { ReferenceModule } from "@/store";
import cloneDeep from "lodash/cloneDeep";
import StudentEditingMixin from "@/mixins/studentEditing";
import { studentFieldErrors } from "@/utils/studentEditing";
import { hasPermission } from "@/utils/permissions";
import { StudentStatusesMixin, StudentPostsMixin } from "@/mixins/students";

export default {
  name: "StudentGeneral",
  components: { ExpandBox },
  mixins: [StudentStatusesMixin, StudentPostsMixin, StudentEditingMixin],
  props: {
    milgroup: {
      type: Object,
      default: () => ({}),
    },
  },
  data() {
    return {
      modify: false,
      displayInfo: {},
      modifyInfo: { birth_info: { date: "" }, milgroup: {}, contact_info: {} },
      loading: false,
      errors: {},
      rules: {
        fullname: [
          {
            validator: (rule, value, callback) => {
              if (!value) {
                callback(new Error("Пожалуйста, введите ФИО"));
              } else if (
                value
                  .replace(/\s+/g, " ")
                  .trim()
                  .split(" ").length < 2
              ) {
                callback(new Error("Фамилия и имя обязательны"));
              } else {
                callback();
              }
            },
            trigger: "change",
          },
        ],
        "birth_info.date": [
          {
            validator: (rule, value, callback) => {
              callback(!value && this.displayInfo.birth_info ? new Error("Пожалуйста, введите дату рождения") : undefined);
            },
            trigger: "change",
          },
        ],
        milgroup: [
          {
            required: true,
            message: "Пожалуйста, выберите взвод",
            trigger: "change",
          },
        ],
        status: [
          {
            required: true,
            message: "Пожалуйста, выберите статус",
            trigger: "change",
          },
        ],
      },
    };
  },
  computed: {
    milgroups() {
      return ReferenceModule.milgroups;
    },
    canUploadPhoto() {
      return (this.isSuperuser || this.isOwnProfile) && hasPermission(
        this.studentEditPermissions.filter(permission => (permission.codename || permission).startsWith("students.")),
      );
    },
  },
  async created() {
    await this.fetchInfo();
  },
  methods: {
    formatDate: date => moment(date).format("DD.MM.YYYY"),
    async fetchInfo() {
      try {
        this.loading = true;
        this.displayInfo = (await findStudentBasic(this.id)).data;
        this.displayInfo.groupNames = (this.displayInfo.groups || []).filter(group => group !== "Студент").join(", ");
        return true;
      } catch (err) {
        getError("информации о студенте", err.response?.status);
        return false;
      } finally {
        this.loading = false;
      }
    },
    startModify() {
      this.modify = true;
      this.modifyInfo = cloneDeep(this.displayInfo);
      this.errors = {};
      if (!this.modifyInfo.birth_info) {
        this.$set(this.modifyInfo, "birth_info", { date: "" });
      }
      if (!this.modifyInfo.milgroup) {
        this.$set(this.modifyInfo, "milgroup", {});
      }
      if (!this.modifyInfo.contact_info) {
        this.$set(this.modifyInfo, "contact_info", {});
      }
      this.modifyInfo.contact_info.personal_phone_number = this.maskPhone(
        this.modifyInfo.contact_info.personal_phone_number,
      );
    },
    parsePhone(masked) {
      return masked ? masked.replace(/\D/g, "") : null;
    },
    maskPhone(phone) {
      const digits = this.parsePhone(phone);
      if (!digits) { return ""; }
      if (digits.length !== 11) { return digits; }
      return `${digits[0]} (${digits.slice(1, 4)}) ${digits.slice(4, 7)}-${digits.slice(7, 9)}-${digits.slice(9)}`;
    },
    async save() {
      this.$refs.form.validate(async valid => {
        if (valid) {
          try {
            this.loading = true;
            this.errors = {};
            const [
              surname,
              name,
              ...patronymicArray
            ] = this.modifyInfo.fullname.trim().split(/\s+/);
            const patronymic = patronymicArray.join(" ");
            const requestBody = {
              id: this.id,
              surname,
              name,
              patronymic,
              contact_info: {
                personal_phone_number: this.parsePhone(this.modifyInfo.contact_info.personal_phone_number),
              },
            };
            if (this.modifyInfo.birth_info.date) {
              requestBody.birth_info = { date: this.modifyInfo.birth_info.date };
            }
            if (this.isSuperuser) {
              requestBody.status = this.modifyInfo.status;
              requestBody.post = this.modifyInfo.post || null;
              requestBody.milgroup = this.modifyInfo.milgroup.id;
            }
            await patchStudent(requestBody);
            if (!(await this.fetchInfo())) {
              this.errors = { form: "Изменения сохранены, но не удалось обновить карточку. Обновите страницу." };
              return;
            }
            this.modify = false;
            this.$emit("saved");
          } catch (err) {
            this.errors = studentFieldErrors(err);
          } finally {
            this.loading = false;
          }
        }
      });
    },
    reset() {
      this.modify = false;
      this.errors = {};
      this.$refs.form.clearValidate();
    },
    beforeAvatarUpload(file) {
      const isValidType = file.type === "image/jpeg" || file.type === "image/png";
      const isLt2M = file.size / 1024 / 1024 < 2;

      if (!isValidType) {
        this.$message.error("Изображение должно иметь формат jpeg или png.");
        return false;
      }
      if (!isLt2M) {
        this.$message.error("Размер изображения не должен превышать 2 МБ.");
        return false;
      }

      const reader = new FileReader();
      reader.onloadend = async() => {
        try {
          const base64 = reader.result;
          this.loading = true;
          await patchStudent({ id: this.id, image: base64 });
          await this.fetchInfo();
        } catch (err) {
          patchError("фотографии студента", err.response?.status);
        } finally {
          this.loading = false;
        }
      };
      reader.readAsDataURL(file);

      return false;
    },
  },
};
</script>

<style lang="scss" scoped>
@import "style";
</style>
