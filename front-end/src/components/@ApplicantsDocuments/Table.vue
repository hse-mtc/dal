<template>
  <div :class="$style.root">
    <div :class="$style.toolbar">
      <span :class="$style.hint">Прокручивайте таблицу по горизонтали, чтобы увидеть остальные поля.</span>
      <div :class="$style.controls">
        <el-switch
          :value="identityPinned"
          active-text="Закрепить № и ФИО"
          aria-label="Закрепить № и ФИО"
          @change="toggleIdentityPin"
        />
        <el-button icon="el-icon-setting" @click="settingsVisible = true">
          Столбцы
        </el-button>
      </div>
    </div>
    <el-table
      ref="table"
      :data="data"
      row-key="id"
      border
      :fit="false"
      height="60vh"
      :class="$style.table"
      empty-text="Поступающие не найдены"
      @header-dragend="onResize"
    >
      <el-table-column
        v-for="column in visibleColumns"
        :key="column.key"
        :column-key="column.key"
        :prop="column.key"
        :label="column.title"
        :header-align="column.key === 'index' ? 'center' : 'left'"
        :width="settings.widths[column.key]"
        :min-width="column.minWidth"
        :fixed="identityPinned && column.required"
      >
        <template #header>
          <span :title="column.description">{{ column.title }}</span>
        </template>
        <template #default="{ row, $index }">
          <div v-if="column.key === 'index'" :class="$style.indexCell">
            <span>{{ startIndex + $index + 1 }}</span>
            <a
              v-if="showAdminLink"
              :href="getApplicantAdminUrl(row.id)"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Открыть в Django Admin"
              :class="$style.adminButton"
            ><i class="el-icon-setting" /></a>
          </div>
          <div v-else-if="column.key === 'fullname'" :class="$style.fullnameCell">
            <router-link
:to="{ name: 'ApplicantCard', params: { applicantId: row.id }, query: $route.query }"
              :class="$style.applicantLink">
              {{ row.fullname }}
            </router-link>
            <ApplicantDocuments
              :key="row.id"
              :applicant-id="row.id"
              :applicant-name="row.fullname"
            />
            <el-button
              v-if="showCreateStudent"
              type="primary"
              size="small"
              icon="el-icon-user"
              @click="navigateToApplicantToStudent(row)"
            >
              Создать студента
            </el-button>
          </div>
          <el-button
            v-else-if="column.key === 'physical_entry' && editableKeys.includes('physical_entry')"
            size="small"
            icon="el-icon-edit"
            @click="onOpenPhysicalModal(row)"
          >
            Ввести
          </el-button>
          <ApplicantCell
            v-else
            :row="row"
            :column="column"
            :editable="editableKeys.includes(column.key)"
            :options="column.key === 'milspecialty' ? milspecialtyOptionsFor(row) : column.options"
            :on-change="onChange"
          />
        </template>
      </el-table-column>
    </el-table>
    <el-dialog
      title="Столбцы таблицы"
      :visible.sync="settingsVisible"
      width="min(520px, calc(100% - 24px))"
      append-to-body
    >
      <p>Выберите нужные поля. Ширина меняется перетягиванием границы заголовка.</p>
      <div :class="$style.settingsList">
        <div v-for="column in permittedColumns" :key="column.key" :class="$style.setting">
          <el-checkbox
            :value="settings.selected.includes(column.key)"
            :disabled="column.required"
            @change="toggleColumn(column.key, $event)"
          >
            {{ column.title }}
          </el-checkbox>
        </div>
      </div>
      <p :class="$style.hint">
        Настройки сохраняются для вашего аккаунта в этом браузере.
      </p>
      <span slot="footer">
        <el-button @click="resetSettings">Сбросить</el-button>
        <el-button type="primary" @click="settingsVisible = false">Готово</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import { UserModule } from "@/store";
import { getMilSpecialtiesSelectableByProgram } from "@/api/reference-book";
import { getApplicantAdminUrl } from "@/utils/djangoAdmin";
import ApplicantCell from "./ApplicantCell.vue";
import ApplicantDocuments from "./ApplicantDocuments.vue";
import { columns } from "./columns";
import { normalizePreferences } from "./preferences";

export default {
  name: "ApplicantsDocumentsTable",
  components: { ApplicantCell, ApplicantDocuments },
  props: {
    data: { type: Array, required: true },
    startIndex: { type: Number, required: true },
    onChange: { type: Function, required: true },
    onOpenPhysicalModal: { type: Function, default: undefined },
    campus: { type: String, default: null },
    availableKeys: { type: Array, required: true },
    editableKeys: { type: Array, default: () => [] },
    showAdminLink: { type: Boolean, default: false },
    showCreateStudent: { type: Boolean, default: false },
  },
  data() {
    return {
      preferences: {},
      settingsVisible: false,
      isMobile: window.innerWidth < 768,
      milspecialtyOptionsByProgram: {},
    };
  },
  computed: {
    storageKey() { return UserModule.userId ? `dal:applicants-table:v1:${UserModule.userId}` : null; },
    permittedColumns() { return columns.filter(column => this.availableKeys.includes(column.key)); },
    settings() { return normalizePreferences(this.preferences, this.permittedColumns); },
    identityPinned() {
      return typeof this.settings.pinIdentity === "boolean" ? this.settings.pinIdentity : !this.isMobile;
    },
    visibleColumns() { return this.permittedColumns.filter(column => this.settings.selected.includes(column.key)); },
  },
  watch: {
    storageKey: {
      immediate: true,
      handler(key) {
        try {
          this.preferences = key ? JSON.parse(localStorage.getItem(key)) || {} : {};
        } catch (error) {
          this.preferences = {};
        }
      },
    },
    data: { immediate: true, handler: "preloadMilspecialtyOptions" },
    campus: "preloadMilspecialtyOptions",
    availableKeys: "preloadMilspecialtyOptions",
    editableKeys: "preloadMilspecialtyOptions",
  },
  mounted() { window.addEventListener("resize", this.onWindowResize); },
  beforeDestroy() { window.removeEventListener("resize", this.onWindowResize); },
  methods: {
    getApplicantAdminUrl,
    onWindowResize() { this.isMobile = window.innerWidth < 768; },
    saveSettings(settings) {
      this.preferences = settings;
      if (this.storageKey) {
        try { localStorage.setItem(this.storageKey, JSON.stringify(settings)); } catch (error) { this.$message.warning("Не удалось запомнить настройки таблицы в браузере"); }
      }
      this.$nextTick(() => this.$refs.table.doLayout());
    },
    toggleColumn(key, visible) {
      const selected = visible ? [...this.settings.selected, key] : this.settings.selected.filter(item => item !== key);
      this.saveSettings({ ...this.settings, selected });
    },
    toggleIdentityPin(pinIdentity) {
      this.saveSettings({ ...this.settings, pinIdentity });
    },
    onResize(width, previousWidth, column) {
      this.saveSettings({ ...this.settings, widths: { ...this.settings.widths, [column.columnKey]: width } });
    },
    resetSettings() { this.saveSettings(normalizePreferences({}, this.permittedColumns)); },
    milspecialtyOptionsFor(row) {
      return this.milspecialtyOptionsByProgram[`${this.campus}:${row.program_id}`] || [];
    },
    preloadMilspecialtyOptions() {
      if (!this.availableKeys.includes("milspecialty") || !this.editableKeys.includes("milspecialty")) { return; }
      [...new Set(this.data.map(row => row.program_id).filter(Boolean))].forEach(this.loadMilspecialtyOptions);
    },
    async loadMilspecialtyOptions(programId) {
      const key = `${this.campus}:${programId}`;
      if (this.milspecialtyOptionsByProgram[key]) { return; }
      try {
        const { data } = await getMilSpecialtiesSelectableByProgram(this.campus, programId);
        this.$set(this.milspecialtyOptionsByProgram, key, data.filter(item => item.selectable_by_program).map(item => ({
          label: item.title ? `${item.code} - ${item.title}` : item.code,
          value: item.id,
          code: item.code,
          title: item.title,
        })));
      } catch (error) {
        this.$message.error("Не удалось загрузить список ВУС");
      }
    },
    navigateToApplicantToStudent(row) {
      this.$router.push({ name: "ApplicantToStudent", query: { userId: row.id } });
    },
  },
};
</script>

<style lang="scss" module>
.root { min-width: 0; max-width: 100%; }
.toolbar {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px;
}
.controls { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; max-width: 100%; }
.hint { color: #606b79; font-size: 14px; }
.table {
  width: 100%;
  font-size: 16px;
  color: #25364b;
  :global(.el-table__cell) { padding: 12px 0; }
  :global(th.el-table__cell) { color: #344c6b; background: #f1f5fa; }
  :global(.cell) { line-height: 1.45; word-break: normal; overflow-wrap: anywhere; }
}
.indexCell { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.fullnameCell { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
.applicantLink { color: #235d9c; text-decoration: underline; text-underline-offset: 3px; }
.adminButton { color: #235d9c; padding: 4px; }
.settingsList { max-height: 50vh; overflow-y: auto; }
.setting {
  padding: 10px 0;
  :global(.el-checkbox) { white-space: normal; min-width: 0; }
  :global(.el-checkbox__label) { white-space: normal; vertical-align: middle; }
}
@media (max-width: 767px) {
  .toolbar { align-items: flex-start; }
  .hint { font-size: 13px; }
}
</style>
