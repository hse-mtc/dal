<template>
  <ExpandBox title="Дополнительная информация" @toggled="toggled">
    <div class="extra-info">
      <el-form
        ref="form"
        class="form"
        :model="modifyInfo"
        label-position="right"
        label-width="250px"
        size="mini"
        :disabled="loading"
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
                v-if="canEditStudent"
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
        <el-form-item label="Образовательная программа:" :error="errors['university_info.program']">
          <transition name="el-fade-in" mode="out-in">
            <el-select
              v-if="modify"
              v-model="modifyInfo.university_info.program"
              value-key="id"
              style="display: block"
            >
              <el-option
                v-for="item in programs"
                :key="item.id"
                :label="item.title"
                :value="item.id"
              />
            </el-select>
            <span v-else class="field-value">
              {{
                displayInfo.university_info && displayInfo.university_info.program
                  ? displayInfo.university_info.program.title
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Учебная группа:" :error="errors['university_info.group']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.university_info.group"
            />
            <span v-else class="field-value">
              {{
                displayInfo.university_info
                  ? displayInfo.university_info.group
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Номер студенческого билета:" :error="errors['university_info.card_id']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.university_info.card_id"
            />
            <span v-else class="field-value">
              {{
                displayInfo.university_info
                  ? displayInfo.university_info.card_id
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Год окончания ВУЗа:" :error="errors['university_info.graduation_year']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.university_info.graduation_year"
            />
            <span v-else class="field-value">
              {{
                displayInfo.university_info
                  ? displayInfo.university_info.graduation_year
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Паспорт, серия и номер:" :error="errors['passport.series']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.passport.seriesAndCode"
              v-maska="'#### ######'"
            />
            <span v-else class="field-value">
              {{
                displayInfo.passport
                  ? `${displayInfo.passport.series} ${displayInfo.passport.code}`
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Паспорт, место выдачи:" :error="errors['passport.ufms_name']">
          <transition name="el-fade-in" mode="out-in">
            <el-input v-if="modify" v-model="modifyInfo.passport.ufms_name" />
            <span v-else class="field-value">
              {{
                displayInfo.passport ? displayInfo.passport.ufms_name : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Паспорт, дата выдачи:" :error="errors['passport.issue_date']">
          <transition name="el-fade-in" mode="out-in">
            <el-date-picker
              v-if="modify"
              v-model="modifyInfo.passport.issue_date"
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
            />
            <span v-else class="field-value">
              {{
                displayInfo.passport
                  ? formatDate(displayInfo.passport.issue_date)
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Паспорт, код подразделения:" :error="errors['passport.ufms_code']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.passport.ufms_code"
              v-maska="'###-###'"
            />
            <span v-else class="field-value">
              {{
                displayInfo.passport ? displayInfo.passport.ufms_code : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Гражданство:" :error="errors['citizenship']">
          <transition name="el-fade-in" mode="out-in">
            <el-input v-if="modify" v-model="modifyInfo.citizenship" />
            <span v-else class="field-value">
              {{ displayInfo.citizenship ? displayInfo.citizenship : "---" }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Адрес:" :error="errors['permanent_address']">
          <transition name="el-fade-in" mode="out-in">
            <el-input v-if="modify" v-model="modifyInfo.permanent_address" />
            <span v-else class="field-value">
              {{
                displayInfo.permanent_address
                  ? displayInfo.permanent_address
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Личный e-mail:" :error="errors['contact_info.personal_email']">
          <transition name="el-fade-in" mode="out-in">
            <el-input
              v-if="modify"
              v-model="modifyInfo.contact_info.personal_email"
            />
            <span v-else class="field-value">
              {{
                displayInfo.contact_info
                  ? displayInfo.contact_info.personal_email
                  : "---"
              }}
            </span>
          </transition>
        </el-form-item>
        <el-form-item label="Корпоративный e-mail:">
          <span class="field-value">
            {{ displayInfo.contact_info && displayInfo.contact_info.corporate_email || "---" }}
          </span>
        </el-form-item>
      </el-form>
    </div>
  </ExpandBox>
</template>

<script>
import ExpandBox from "@/components/ExpandBox/ExpandBox.vue";
import { findStudentExtra, patchStudent } from "@/api/students";
import { getError } from "@/utils/message";
import moment from "moment";
import { ReferenceModule } from "@/store";
import cloneDeep from "lodash/cloneDeep";
import StudentEditingMixin from "@/mixins/studentEditing";
import { studentFieldErrors } from "@/utils/studentEditing";

export default {
  name: "StudentExtra",
  components: { ExpandBox },
  mixins: [StudentEditingMixin],
  props: {
    milgroup: {
      type: Object,
      default: () => ({}),
    },
  },
  data() {
    return {
      modify: false,
      displayInfo: {
        contact_info: {},
        university_info: {
          program: {},
        },
        passport: {},
      },
      modifyInfo: {},
      errors: {},
      loading: false,
    };
  },
  computed: {
    programs() {
      return ReferenceModule.programs;
    },
  },
  async mounted() {
    await this.fetchInfo();
  },
  methods: {
    formatDate: date => (date ? moment(date).format("DD.MM.YYYY") : "---"),
    async fetchInfo() {
      try {
        this.loading = true;
        this.displayInfo = (await findStudentExtra(this.id)).data;
        return true;
      } catch (err) {
        getError("дополнительной информации о студенте", err.response?.status);
        return false;
      } finally {
        this.loading = false;
      }
    },
    startModify() {
      this.modifyInfo = cloneDeep(this.displayInfo);
      this.errors = {};
      this.modifyInfo.contact_info = this.modifyInfo.contact_info || {};
      this.modifyInfo.university_info = this.modifyInfo.university_info || {};
      this.modifyInfo.university_info.program = this.displayInfo.university_info?.program?.id || null;
      this.modifyInfo.passport = this.modifyInfo.passport || {};
      this.modifyInfo.passport.seriesAndCode = this.displayInfo.passport
        ? `${this.displayInfo.passport.series} ${this.displayInfo.passport.code}`
        : "";
      this.modify = true;
    },
    reset() {
      this.modify = false;
      this.errors = {};
    },
    async save() {
      try {
        this.loading = true;
        this.errors = {};
        const draft = this.modifyInfo;
        const requestBody = {
          id: this.id,
          citizenship: draft.citizenship || "",
          permanent_address: draft.permanent_address || "",
          contact_info: { personal_email: draft.contact_info.personal_email || null },
        };
        const university = draft.university_info;
        if (this.displayInfo.university_info || Object.values(university).some(value => value != null && value !== "")) {
          requestBody.university_info = {
            program: university.program,
            group: university.group || "",
            card_id: university.card_id || "",
            graduation_year: university.graduation_year === "" ? null : university.graduation_year,
          };
        }
        const { passport } = draft;
        if (this.displayInfo.passport || Object.values(passport).some(Boolean)) {
          const [series = "", code = ""] = passport.seriesAndCode.trim().split(/\s+/);
          requestBody.passport = {
            series,
            code,
            ufms_name: passport.ufms_name || "",
            ufms_code: passport.ufms_code || "",
            issue_date: passport.issue_date || null,
          };
        }
        await patchStudent(requestBody);
        if (!(await this.fetchInfo())) {
          this.errors = { form: "Изменения сохранены, но не удалось обновить карточку. Обновите страницу." };
          return;
        }
        this.modify = false;
      } catch (err) {
        this.errors = studentFieldErrors(err);
      } finally {
        this.loading = false;
      }
    },
    async toggled(expanded) {
      if (expanded && !this.modify) {
        await this.fetchInfo();
      }
    },
  },
};
</script>

<style lang="scss" scoped>
@import "style";
</style>
