<template>
  <PrimeTable
    ref="primeTable"
    :value="data"
    class="p-datatable-gridlines"
    frozen-width="400px"
    :row-hover="true"
    auto-layout
    scrollable
    edit-mode="cell"
    scroll-height="60vh"
    @cell-edit-init="savePrevValue"
  >
    <PrimeColumn
      v-for="({ abbr, title, width, rotate = true }, field) in fields"
      :key="field"
      :column-key="field"
      :field="field === 'benefit_bases' ? field : data => getCellText(data, field)"
      :header-style="headerStyle(rotate, width)"
      :body-style="`width: ${width}px; height: 110px`"
      :body-class="cellBodyClass(field)"
      :frozen="['index', 'fullname'].includes(field)"
    >
      <template #header>
        <div>
          <el-popover
            v-if="abbr"
            placement="top-start"
            trigger="hover"
            :content="title"
          >
            <span slot="reference">{{ abbr }}</span>
          </el-popover>
          <span v-else>{{ title }}</span>
        </div>
      </template>

      <template #body="slotProps">
        <template v-if="field === 'index'">
          <div :class="$style.indexCell">
            <span>
              {{ startIndex + slotProps.index + 1 }}
            </span>
            <el-tooltip
              effect="dark"
              content="Открыть в Django Admin"
              placement="bottom"
            >
              <a
                v-if="isStaff"
                :href="getApplicantAdminUrl(slotProps.data.id)"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Открыть в Django Admin"
                :class="$style.adminButton"
                @click.stop
              >
                <i class="el-icon-setting" />
              </a>
            </el-tooltip>
          </div>
        </template>
        <template v-else-if="field === 'fullname'">
          <div :class="$style.fullnameCell">
            <span>{{ getCellText(slotProps.data, field) }}</span>
            <ApplicantDocuments
              :key="slotProps.data.id"
              :applicant-id="slotProps.data.id"
              :applicant-name="slotProps.data.fullname"
            />
            <el-button
              v-if="isStaff"
              type="primary"
              size="mini"
              icon="el-icon-user"
              @click.stop="navigateToApplicantToStudent(slotProps.data)"
            >
              Создать студента
            </el-button>
          </div>
        </template>
        <template v-else-if="field === 'physical_entry'">
          <el-button
            size="mini"
            icon="el-icon-edit"
            @click.stop="onOpenPhysicalModal(slotProps.data)"
          />
        </template>
        <template v-else>
          {{ getCellText(slotProps.data, field) }}
        </template>
      </template>

      <template
        v-if="isEditable(field)"
        #editor="{ data: editorData }"
      >
        <SelectInput
          v-if="field === 'benefit_bases'"
          v-model="editorData.benefit_bases"
          :options="benefitOptions"
          multiple
          clearable
          placeholder="Не указаны"
          @change="onUpdate(editorData, field, $event)"
        />
        <SelectInput
          v-if="field === 'milspecialty'"
          v-model="editorData.milspecialty_id"
          :options="milspecialtyOptionsFor(editorData)"
          :clearable="false"
          @change="onUpdateMilspecialty(editorData, $event)"
        />

        <SelectInput
          v-if="field === 'medical_examination'"
          v-model="editorData[field]"
          :options="medicalExaminationOptions"
          :clearable="true"
          @change="onUpdate(editorData, field, $event)"
        />

        <SelectInput
          v-if="field === 'prof_psy_selection'"
          v-model="editorData[field]"
          :options="profPsySelection"
          :clearable="true"
          @change="onUpdate(editorData, field, $event)"
        />

        <SingleCheckbox
          v-if="checkboxesFields.includes(field)"
          v-model="editorData[field]"
          :checkbox-label="editorData[field] ? 'Есть' : 'Нет'"
          @change="onUpdate(editorData, field, $event)"
        />

        <NumberInput
          v-if="field === 'mean_grade'"
          v-model="editorData[field]"
          :controls="false"
          :max="10"
          :min="0"
          :min-fraction-digits="2"
          :max-fraction-digits="2"
          @change="onUpdate(editorData, field, $event || 0)"
        />
      </template>
    </PrimeColumn>
  </PrimeTable>
</template>

<script>
import {
  Component, Prop, Vue, Watch,
} from "vue-property-decorator";
import { SelectInput, SingleCheckbox, NumberInput } from "@/common/inputs";
import { UserModule } from "@/store";
import { hasPermission } from "@/utils/permissions";
import { getMilSpecialtiesSelectableByProgram } from "@/api/reference-book";
import { getApplicantAdminUrl } from "@/utils/djangoAdmin";
import { APPLICANT_BENEFIT_OPTIONS, applicantBenefitText } from "@/constants/applicantBenefits";
import ApplicantDocuments from "./ApplicantDocuments.vue";

const fields = {
  index: {
    title: "№",
    width: 72,
    rotate: false,
  },
  fullname: {
    abbr: "Фамилия, имя, отчество",
    title: "Фамилия, имя, отчество",
    width: 300,
    rotate: false,
  },
  birthday: {
    title: "Дата рождения",
    width: 120,
    rotate: false,
  },
  faculty: {
    abbr: "Факультет",
    title: "Факультет",
    width: 250,
    rotate: false,
  },
  program: {
    abbr: "Код специальности (направление подготовки)",
    title: "Код специальности (направление подготовки)",
    width: 250,
    rotate: false,
  },
  mean_grade: {
    title: "Средний балл",
    width: 100,
    rotate: false,
  },
};

const additionalFields = {
  milspecialty: {
    abbr: "ВУС",
    title: "Военно-учётная специальность",
    width: 180,
    rotate: false,
  },
  medical_examination: {
    abbr: "Результаты медицинского освидетельствования",
    title: "Результаты медицинского освидетельствования",
    width: 200,
    rotate: false,
  },
  prof_psy_selection: {
    abbr: "Результаты профессионального психологического отбора",
    title: "Результаты профессионального психологического отбора",
    width: 100,
  },
  preferential_right: {
    abbr: "Преимущественное право",
    title: "Преимущественное право",
    width: 100,
  },
  benefit_bases: {
    title: "Льготные основания",
    width: 180,
    rotate: false,
  },
  characteristic_handed_over: {
    abbr: "Характеристика",
    title: "Характеристика",
    width: 100,
  },
  criminal_record_handed_over: {
    abbr: "Справка о несудимости",
    title: "Справка о несудимости",
    width: 100,
  },
  passport_handed_over: {
    title: "Паспорт",
    width: 100,
  },
  registration_certificate_handed_over: {
    abbr: "Приписное свидетельство",
    title: "Приписное свидетельство",
    width: 100,
  },
  university_card_handed_over: {
    abbr: "Студенческий билет",
    title: "Студенческий билет",
    width: 100,
  },
  application_handed_over: {
    title: "Заявление",
    width: 120,
  },
  strength_score: {
    abbr: "Сила",
    title: "Балл по направлению «Сила»",
    width: 100,
  },
  speed_score: {
    abbr: "Быстрота",
    title: "Балл по направлению «Быстрота»",
    width: 100,
  },
  endurance_score: {
    abbr: "Выносливость",
    title: "Балл по направлению «Выносливость»",
    width: 100,
  },
  physical_test_grade: {
    abbr: "ФИЗО",
    title: "Итоговая оценка за физические испытания",
    width: 100,
  },
  physical_entry: {
    abbr: "Ввод ФИЗО",
    title: "Ввод результатов физической подготовки",
    width: 100,
    rotate: false,
  },
};

const medicalExaminationOptions = [
  { label: "Годен", value: "FI" },
  { label: "Годен с незначительными ограничениями", value: "FMR" },
  { label: "Ограниченно годен", value: "FLI" },
  { label: "Ограниченно не годен", value: "UR" },
  { label: "Не годен", value: "UN" },
];

const profPsySelection = [
  { label: "I", value: "FI" },
  { label: "II", value: "SE" },
  { label: "III", value: "TH" },
  { label: "IV", value: "FO" },
];

const checkboxesFields = [
  "preferential_right",
  "characteristic_handed_over",
  "criminal_record_handed_over",
  "passport_handed_over",
  "registration_certificate_handed_over",
  "university_card_handed_over",
  "application_handed_over",
];

@Component({
  name: "ApplicantsDocuments",
  components: {
    ApplicantDocuments,
    SelectInput,
    SingleCheckbox,
    NumberInput,
  },
})
class ApplicantsDocuments extends Vue {
  @Prop({ type: Array, required: true, default: () => [] }) data
  @Prop({ type: Number, required: true }) startIndex
  @Prop({ type: Function, default: () => true }) onChange
  @Prop({ type: Function, default: undefined }) onOpenPhysicalModal
  @Prop({ type: String, default: null }) campus

  // undefined, so as not to be reactive
  currentEditingValue = undefined

  // Кэш опций ВУС по id образовательной программы (разные строки — разные программы)
  milspecialtyOptionsByProgram = {}

  get isStaff() {
    return UserModule.isStaff;
  }

  get fields() {
    const visibleFields = { ...fields, ...additionalFields };
    if (!["get", "post", "patch", "delete"].every(method => hasPermission([`exercise_results.${method}.all`]))) {
      delete visibleFields.physical_entry;
    }
    return visibleFields;
  }

  checkboxesFields = checkboxesFields

  get editableFields() {
    return hasPermission(["applicants.patch.all"])
      ? [...checkboxesFields, "mean_grade", "medical_examination", "prof_psy_selection", "milspecialty", "benefit_bases"]
      : [];
  }

  benefitOptions = APPLICANT_BENEFIT_OPTIONS

  get canEditBenefits() {
    return hasPermission(["applicants.patch.all"]);
  }

  medicalExaminationOptions = medicalExaminationOptions
  profPsySelection = profPsySelection
  getApplicantAdminUrl = getApplicantAdminUrl

  async onUpdate(data, key, value) {
    if (!await this.onChange({ id: data.id, key, value })) {
      // eslint-disable-next-line no-param-reassign
      data[key] = this.currentEditingValue;
    } else {
      this.currentEditingValue = value;
    }
  }

  savePrevValue({ data, field }) {
    this.currentEditingValue = Array.isArray(data[field]) ? [...data[field]] : data[field];
  }

  milspecialtyOptionsFor(row) {
    return this.milspecialtyOptionsByProgram[row.program_id] || [];
  }

  // Предзагрузка опций ВУС по всем программам, встречающимся в текущих данных.
  // Делается заранее (а не по cell-edit-init), т.к. PrimeColumn.field — функция,
  // и событие редактирования не даёт строкового имени поля.
  preloadMilspecialtyOptions() {
    if (!this.fields.milspecialty) {
      return;
    }
    const programIds = [
      ...new Set((this.data || []).map(row => row.program_id).filter(Boolean)),
    ];
    programIds.forEach(programId => this.loadMilspecialtyOptions(programId));
  }

  async loadMilspecialtyOptions(programId) {
    if (!programId || this.milspecialtyOptionsByProgram[programId]) {
      return;
    }
    try {
      const { data } = await getMilSpecialtiesSelectableByProgram(
        this.campus,
        programId,
      );
      const options = data
        .filter(item => item.selectable_by_program)
        .map(item => ({
          label: item.title ? `${item.code} - ${item.title}` : item.code,
          value: item.id,
          code: item.code,
          title: item.title,
        }));
      this.$set(this.milspecialtyOptionsByProgram, programId, options);
    } catch (e) {
      console.error("Не удалось загрузить список ВУС", e);
    }
  }

  async onUpdateMilspecialty(data, newId) {
    const prevId = data.milspecialty_id;
    if (await this.onChange({ id: data.id, key: "milspecialty", value: newId })) {
      const option = this.milspecialtyOptionsFor(data).find(o => o.value === newId);
      if (option) {
        // eslint-disable-next-line no-param-reassign
        data.milspecialty = { id: newId, code: option.code, title: option.title };
      }
      // eslint-disable-next-line no-param-reassign
      data.milspecialty_id = newId;
    } else {
      // eslint-disable-next-line no-param-reassign
      data.milspecialty_id = prevId;
    }
  }

  headerStyle(rotate, width) {
    const baseStyle = `height: 200px; width: ${width}px; text-align: center; `
      + "white-space: normal; word-break: break-word; line-height: 1.2; overflow: hidden";

    if (!rotate) {
      return baseStyle;
    }

    return `${baseStyle}; writing-mode: vertical-rl; text-orientation: mixed`;
  }

  synchronizeHeights() {
    this.$nextTick(() => {
      const rowsFrozen = this.$refs.primeTable.$el.querySelectorAll(".p-datatable-frozen-view tr");
      const rowsUnfrozen = this.$refs.primeTable.$el.querySelectorAll(".p-datatable-unfrozen-view tr");
      if (rowsFrozen.length !== rowsUnfrozen.length) {
        console.error("Mismatch in row count between frozen and scrollable sections");
        return;
      }

      for (let i = 0; i < rowsFrozen.length; i += 1) {
        const frozenRow = rowsFrozen[i];
        const scrollableRow = rowsUnfrozen[i];

        const frozenHeight = frozenRow.offsetHeight;
        const scrollableHeight = scrollableRow.offsetHeight;
        const maxHeight = Math.max(frozenHeight, scrollableHeight);

        frozenRow.style.height = `${maxHeight}px`;
        scrollableRow.style.height = `${maxHeight}px`;
      }
    });
  }

  cellBodyClass(field) {
    const arr = [];
    if (this.isEditable(field)) {
      arr.push(this.$style.editableField);
    }
    if (["index", "fullname"].includes(field)) {
      arr.push("frozen-cell");
    } else {
      arr.push("scrollable-cell");
    }
    return arr.join(" ");
  }

  isEditable(field) {
    return this.editableFields.includes(field) && (field !== "benefit_bases" || this.canEditBenefits);
  }

  mounted() {
    this.synchronizeHeights();
  }

  @Watch("data", { immediate: true, deep: true })
  onDataChanged(newVal, oldVal) {
    this.synchronizeHeights();
    this.preloadMilspecialtyOptions();
  }

  getCellText(data, field) {
    if (field === "benefit_bases") {
      return applicantBenefitText(data.benefit_bases);
    }
    const getSelectLabel = (value, options) => {
      const option = options.find(item => item.value === value);

      if (option) { return option.label; }

      return "Выбрать";
    };

    if (field === "medical_examination") {
      return getSelectLabel(data[field], medicalExaminationOptions);
    }

    if (field === "prof_psy_selection") {
      return getSelectLabel(data[field], profPsySelection);
    }

    if (field === "milspecialty") {
      if (!data.milspecialty) {
        return "—";
      }
      return data.milspecialty.title
        ? `${data.milspecialty.code} - ${data.milspecialty.title}`
        : data.milspecialty.code;
    }

    if (checkboxesFields.includes(field)) {
      return data[field] ? "Есть" : "Нет";
    }

    if (field === "mean_grade") {
      if (data[field] === undefined) {
        return "---";
      }
      return (+data[field]).toFixed(2);
    }

    if (["strength_score", "speed_score", "endurance_score", "physical_test_grade"].includes(field)) {
      return data[field] !== undefined && data[field] !== null ? data[field] : 0;
    }

    return data[field];
  }

  navigateToApplicantToStudent(data) {
    this.$router.push({ name: "ApplicantToStudent", query: { userId: data.id } });
  }
}

export default ApplicantsDocuments;
</script>

<style lang="scss" module>
@import "@/styles/variables.scss";

.label {
  word-break: break-word !important;
}

.editableField {
  cursor: pointer;

  &:hover {
    color: $darkBlue;
  }
}

.indexCell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.fullnameCell {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
}

.adminButton {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  color: $darkBlue;
  background: #fff;
  border: 1px solid #c6d5e7;
  border-radius: 50%;
  text-decoration: none;

  &:hover,
  &:focus {
    color: #409eff;
    background: #ecf5ff;
    border-color: #a0cfff;
  }
}

// hide number input controls
input::-webkit-outer-spin-button,
input::-webkit-inner-spin-button {
  -webkit-appearance: none;
}
input[type="number"]{
  -moz-appearance: textfield;
}
</style>
