<template>
  <div :class="$style.root" v-loading="loading">
    <router-link :to="backRoute">← К списку поступающих</router-link>
    <h1>{{ record ? record.fullname : "Карточка поступающего" }}</h1>
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
    />
    <template v-if="record && form">
      <p :class="$style.account">
        Email учётной записи: {{ record.contact_info.corporate_email || "—" }}
      </p>
      <div :class="$style.actions">
        <el-button
          v-if="canEdit"
          type="primary"
          :disabled="saving || needsReload || !dirty"
          @click="save"
        >
          {{ saving ? "Сохранение…" : "Сохранить изменения" }}
        </el-button>
        <el-button
          v-if="canEdit"
          :disabled="saving || needsReload || !dirty"
          @click="reset"
          >Отмена</el-button
        >
        <el-button
v-if="needsReload"
@click="load"
          >Обновить карточку</el-button
        >
        <span v-if="saved" role="status">Изменения сохранены</span>
      </div>
      <div v-if="errors.length" :class="$style.errors" role="alert">
        <p>Проверьте данные:</p>
        <ul>
          <li v-for="(error, index) in errors" :key="index">
            <button v-if="error.step" type="button" @click="showError(error)">
              {{ errorLabel(error) }}: {{ error.message }}
            </button>
            <span v-else>{{ error.message }}</span>
          </li>
        </ul>
      </div>
      <div :class="$style.layout">
        <nav :class="$style.sections" aria-label="Разделы анкеты">
          <button
            v-for="(label, section) in sectionNames"
            :key="section"
            type="button"
            :aria-current="section === active ? 'page' : null"
            :disabled="saving"
            @click="active = section"
          >
            {{ label }}
          </button>
        </nav>
        <section :class="$style.panel">
          <h2>{{ sectionNames[active] }}</h2>
          <template v-if="active === 'photo'">
            <img
              v-if="photoPreview"
              :src="photoPreview"
              :class="$style.photo"
              alt="Фото поступающего"
            />
            <p v-else>Фото не загружено</p>
            <p>
              Для замены выберите новое фото. Сохранённое фото останется, если
              не выбирать новый файл.
            </p>
          </template>
          <template v-if="isSiblings">
            <el-button
              v-if="canEdit"
              :disabled="saving || needsReload"
              icon="el-icon-plus"
              @click="addRelative"
              >Добавить</el-button
            >
            <el-tabs
              v-model="relativeIndex"
              type="card"
              :closable="canEdit && !saving && !needsReload"
              @tab-remove="removeRelative"
            >
              <el-tab-pane
                v-for="(member, index) in form[active]"
                :key="member.id || `new-${index}`"
                :name="String(index)"
                :label="member.name || `№${index + 1}`"
              />
            </el-tabs>
            <p v-if="!form[active].length">Не указаны</p>
          </template>
          <el-button
            v-if="canEdit && ['mother', 'father'].includes(active) && hasParent"
            :disabled="saving || needsReload"
            type="text"
            @click="removeParent"
            >Удалить сведения о родственнике</el-button
          >
          <GenericForm
            v-if="!isSiblings || form[active].length"
            :key="`${active}-${relativeIndex}`"
            ref="form"
            :form-data="activeData"
            :fields="activeFields"
            :errors="activeErrors"
            @change="setActiveData"
            @field-change="fieldChanged"
          >
            <template #buttons>{{ null }}</template>
          </GenericForm>
        </section>
      </div>
    </template>
  </div>
</template>

<script>
import cloneDeep from "lodash/cloneDeep";
import isEqual from "lodash/isEqual";
import GenericForm from "@/common/Form/index.vue";
import { findApplicantCard, patchApplicantCard } from "@/api/applicants";
import {
  getAvailableForApplicantsProgramsByCampus,
  getMilSpecialtiesSelectableByProgram,
  getRecruitmentOffices,
} from "@/api/reference-book";
import { STEPS_RU } from "@/constants/applicantForm";
import {
  cardFields,
  cardForm,
  cardPayload,
  cardValidation,
  familyData,
} from "@/utils/applicantCard";
import {
  applicantApiErrors,
  normalizeApplicant,
} from "@/utils/applicantValidation";
import { hasPermission } from "@/utils/permissions";
import { UserModule } from "@/store";

export default {
  name: "ApplicantCard",
  components: { GenericForm },
  beforeRouteLeave(to, from, next) {
    if (!this.dirty || this.needsReload) {
      return next();
    }
    return this.$confirm(
      "Есть несохранённые изменения. Выйти из карточки?",
      "Несохранённые изменения",
    )
      .then(() => next())
      .catch(() => next(false));
  },
  data() {
    return {
      record: null,
      original: null,
      form: null,
      fields: cloneDeep(cardFields),
      active: "about",
      relativeIndex: "0",
      loading: false,
      saving: false,
      needsReload: false,
      loadError: "",
      errors: [],
      saved: false,
      previewUrl: "",
    };
  },
  computed: {
    id() {
      return this.$route.params.applicantId;
    },
    canView() {
      return hasPermission(["applicants.get.all"]);
    },
    canEdit() {
      return this.canView && hasPermission(["applicants.patch.all"]);
    },
    backRoute() {
      return { name: "applications", query: this.$route.query };
    },
    sectionNames() {
      return Object.fromEntries(
        Object.entries(STEPS_RU).filter(([key]) => key !== "agreement"),
      );
    },
    isSiblings() {
      return ["brothers", "sisters"].includes(this.active);
    },
    activeData() {
      return this.isSiblings
        ? this.form[this.active][Number(this.relativeIndex)]
        : this.form[this.active];
    },
    activeFields() {
      return Object.fromEntries(
        Object.entries(this.fields[this.active]).map(([key, field]) => [
          key,
          {
            ...field,
            props: {
              ...field.props,
              disabled: !this.canEdit || this.saving || this.needsReload,
            },
          },
        ]),
      );
    },
    activeErrors() {
      return Object.fromEntries(
        this.errors
          .filter(
            error => error.step === this.active
              && error.index
                === (this.isSiblings ? Number(this.relativeIndex) : null),
          )
          .map(error => [error.field, error.message]),
      );
    },
    dirty() {
      return this.form && !isEqual(this.original, this.form);
    },
    hasParent() {
      return Object.keys(this.fields[this.active]).some(key => Boolean(this.form[this.active][key]));
    },
    photoPreview() {
      return (
        this.previewUrl
        || (this.record.photo ? `data:image/png;base64,${this.record.photo}` : "")
      );
    },
  },
  watch: {
    id() {
      this.load();
    },
    active() {
      this.relativeIndex = "0";
    },
    "form.photo.photo": function(files) {
      if (this.previewUrl) {
        URL.revokeObjectURL(this.previewUrl);
      }
      this.previewUrl = files?.[0]?.raw
        ? URL.createObjectURL(files[0].raw)
        : "";
    },
  },
  created() {
    this.load();
  },
  beforeDestroy() {
    if (this.previewUrl) {
      URL.revokeObjectURL(this.previewUrl);
    }
  },
  methods: {
    async load() {
      if (!this.canView) {
        this.loadError = "Нет доступа к карточке поступающего";
        return false;
      }
      this.loading = true;
      this.loadError = "";
      try {
        const { data } = await findApplicantCard(this.id);
        this.record = data;
        this.original = cardForm(data);
        this.form = cloneDeep(this.original);
        this.needsReload = false;
        this.errors = [];
        this.loadReferences();
        return true;
      } catch (error) {
        this.loadError = error.response?.status === 404
          ? "Анкета не найдена или недоступна"
          : "Не удалось загрузить анкету";
        return false;
      } finally {
        this.loading = false;
      }
    },
    async loadReferences() {
      const { campus, program } = this.form.universityInfo;
      const campusOptions = cardFields.universityInfo.campus.props.options;
      this.fields.universityInfo.campus.props.options = campusOptions.filter(
        option => UserModule.isSuperuser || UserModule.campuses.includes(option.value),
      );
      try {
        const results = await Promise.all([
          getAvailableForApplicantsProgramsByCampus(campus),
          program
            ? getMilSpecialtiesSelectableByProgram(campus, program)
            : Promise.resolve({ data: [] }),
          getRecruitmentOffices(),
        ]);
        if (
          this.form.universityInfo.campus !== campus
          || this.form.universityInfo.program !== program
        ) {
          return;
        }
        this.fields.universityInfo.program.props.options = results[0].data.map(
          item => ({ label: `${item.code} - ${item.title}`, value: item.id }),
        );
        this.fields.milspecialty.milspecialty.props.options = results[1].data
          .filter(item => item.selectable_by_program)
          .map(item => ({
            label: `${item.code} - ${item.title}`,
            value: item.id,
          }));
        this.fields.recruitmentOffice.title.props.options = results[2].data.map(
          item => ({ label: item.name, value: item.name }),
        );
      } catch (error) {
        this.$message.error(
          "Не удалось загрузить справочники. Повторите открытие карточки.",
        );
      }
    },
    setActiveData(value) {
      if (this.isSiblings) {
        this.$set(this.form[this.active], Number(this.relativeIndex), value);
      } else {
        this.$set(this.form, this.active, value);
      }
    },
    async fieldChanged(field) {
      const section = this.active;
      this.saved = false;
      this.errors = this.errors.filter(
        error => error.step !== section || error.field !== field,
      );
      await this.$nextTick();
      if (
        section === "universityInfo"
        && ["campus", "program"].includes(field)
      ) {
        if (field === "campus") {
          this.form.universityInfo.program = "";
        }
        this.form.milspecialty.milspecialty = "";
        this.loadReferences();
      }
    },
    addRelative() {
      const member = Object.fromEntries(
        Object.keys(this.fields[this.active]).map(key => [key, ""]),
      );
      this.form[this.active].push(member);
      this.relativeIndex = String(this.form[this.active].length - 1);
    },
    removeRelative(index) {
      this.form[this.active].splice(Number(index), 1);
      this.relativeIndex = "0";
      this.errors = [];
    },
    removeParent() {
      const cleared = Object.fromEntries(
        Object.keys(this.fields[this.active]).map(key => [key, ""]),
      );
      this.$set(this.form, this.active, cleared);
    },
    reset() {
      this.form = cloneDeep(this.original);
      this.errors = [];
      this.saved = false;
      this.loadReferences();
    },
    errorLabel(error) {
      return (
        this.fields[error.step]?.[error.field]?.title
        || this.sectionNames[error.step]
      );
    },
    async showError(error) {
      this.active = error.step;
      await this.$nextTick();
      if (error.index !== null) {
        this.relativeIndex = String(error.index);
      }
      await this.$nextTick();
      this.$refs.form?.focusField(error.field);
    },
    async save() {
      if (this.saving || this.needsReload || !this.canEdit) {
        return;
      }
      this.form = normalizeApplicant(this.form);
      this.errors = cardValidation(this.original, this.form);
      if (this.errors.length) {
        this.showError(this.errors[0]);
        return;
      }
      const payload = cardPayload(this.original, this.form);
      this.saving = true;
      this.saved = false;
      try {
        if (this.form.photo.photo.length) {
          payload.image = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(this.form.photo.photo[0].raw);
          });
        }
        await patchApplicantCard(this.id, payload);
        this.needsReload = true;
        if (await this.load()) {
          this.saved = true;
        } else {
          this.errors = [
            {
              message:
                "Изменения сохранены, но не удалось перечитать анкету. Нажмите «Обновить карточку».",
            },
          ];
        }
      } catch (error) {
        this.errors = error.response?.status === 400
          ? applicantApiErrors(error.response.data, familyData(this.form))
          : [
            {
              message:
                    error.response?.status === 403
                      ? "Недостаточно прав для сохранения"
                      : "Не удалось сохранить анкету. Повторите попытку.",
            },
          ];
        const first = this.errors.find(item => item.step);
        if (first) {
          this.showError(first);
        }
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style lang="scss" module>
.root {
  max-width: 1200px;
  margin: 24px auto;
  padding: 0 24px 40px;
}
.root h1 {
  font-size: 30px;
  overflow-wrap: anywhere;
}
.account {
  color: #606266;
  overflow-wrap: anywhere;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin: 20px 0;
}
.actions :global(.el-button + .el-button) {
  margin-left: 0;
}
.layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}
.sections {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.sections button {
  text-align: left;
  padding: 12px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #344c6b;
  font: inherit;
  cursor: pointer;
}
.sections button[aria-current] {
  color: #235d9c;
  background: #e9f2fb;
  font-weight: 600;
}
.panel {
  min-width: 0;
  background: #fff;
  padding: 24px;
  border: 1px solid #dcdfe6;
  border-radius: 10px;
}
.panel h2 {
  margin-top: 0;
  font-size: 22px;
}
.photo {
  display: block;
  max-width: 100%;
  width: 225px;
  height: 300px;
  object-fit: contain;
  margin-bottom: 16px;
}
.errors {
  padding: 12px 16px;
  color: #a12622;
  background: #fff4f4;
  border: 1px solid #f5b9b9;
  border-radius: 6px;
  margin-bottom: 20px;
}
.errors button {
  color: inherit;
  font: inherit;
  background: transparent;
  border: 0;
  text-align: left;
  text-decoration: underline;
  cursor: pointer;
}
@media (max-width: 767px) {
  .root {
    margin: 16px auto;
    padding: 0 12px 24px;
  }
  .root h1 {
    font-size: 24px;
  }
  .layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
  }
  .sections {
    flex-direction: row;
    overflow-x: auto;
  }
  .sections button {
    flex-shrink: 0;
  }
  .panel {
    padding: 16px;
  }
}
</style>
