<template>
  <div :class="$style.root">
    <h1>Учет поступления документов</h1>

    <div v-loading="loading">
      <el-row class="filter-row" :gutter="20">
        <el-col :span="8">
          <TextInput
            v-model="searchQuery"
            :class="$style.input"
            placeholder="Введите ФИО студента"
            @change="search"
          />
        </el-col>
        <el-col :span="4">
          <el-select
            v-model="selectedProgram"
            clearable
            filterable
            placeholder="Выберите код ОП"
            @change="changeProgram"
          >
            <el-option
              v-for="item in programs"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
        </el-col>
        <el-col v-if="campuses.length > 1" :span="4">
          <el-select
            v-model="selectedCampus"
            placeholder="Кампус"
            @change="changeCampus"
          >
            <el-option
              v-for="item in campuses"
              :key="item"
              :label="item | campusFilter"
              :value="item"
            />
          </el-select>
        </el-col>
        <el-col v-else :span="4">
          <el-alert
            type="info"
            class="text-center"
            :closable="false"
            :title="campuses[0] | campusFilter"
          />
        </el-col>
        <el-col :span="4">
          <el-select
            v-model="currentYear"
            placeholder="Год поступления"
            @change="changeAdmissionYear"
          >
            <el-option
              v-for="item in admissionYears"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
        </el-col>
        <el-col :span="3">
          <el-alert
            type="info"
            class="text-center"
            :closable="false"
            :title="`Всего абитуриентов: ${entriesAmount}`"
          />
        </el-col>
        <el-col v-if="canReadApplications" :span="5">
          <el-dropdown
            split-button
            type="success"
            @command="handleExportOption"
          >
            <DownloadFile
              :url="makeExportLink()"
              :file-name="makeExportFilename()"
            >
              <i class="el-icon-download" /> Экспорт:
              {{ selectedExportOption }}
            </DownloadFile>
            <el-dropdown-menu slot="dropdown">
              <el-dropdown-item
                icon="el-icon-document"
                command="DEF"
              >
                По умолчанию
              </el-dropdown-item>
              <el-dropdown-item
                icon="el-icon-document-copy"
                command="CSP"
              >
                Протокол конкурсного отбора
              </el-dropdown-item>
              <el-dropdown-item
                icon="el-icon-document-copy"
                command="DET"
              >
                Детализированная информация
              </el-dropdown-item>
              <el-dropdown-item
                icon="el-icon-document-copy"
                command="STUD"
              >
                Обучающиеся
              </el-dropdown-item>
            </el-dropdown-menu>
          </el-dropdown>
        </el-col>
      </el-row>

      <InfoTable
        :key="`${currentPage}-${entriesAmount}`"
        :class="$style.table"
        :data="data"
        :campus="selectedCampus"
        :start-index="(currentPage - 1) * pageSize"
        :on-change="onUpdate"
        :on-open-physical-modal="openPhysicalModal"
        :available-keys="tableColumns.map(column => column.key)"
        :editable-keys="editableTableKeys"
        :show-admin-link="isStaff"
        :show-create-student="isStaff"
      />

      <div :class="$style.pagination">
        <el-pagination
          layout="sizes, prev, pager, next, jumper"
          :total="entriesAmount"
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[5, 10, 20]"
          @current-change="fetchData"
          @size-change="onPageSizeChange"
        />
      </div>
    </div>

    <PhysicalTestModal
      v-if="selectedApplicantForPhysical"
      :visible.sync="physicalModalVisible"
      :applicant="selectedApplicantForPhysical"
      @saved="onPhysicalSaved"
    />
  </div>
</template>

<script>
import _debounce from "lodash/debounce";
import moment from "moment";

import {
  getApplicationsStudents,
  updateStudentApplicationInfo,
  updateApplicantMilspecialty,
  updateApplicantBenefits,
  APPLICATIONS_EXPORT_LINK,
  APPLICATIONS_CSP_EXPORT_LINK,
  APPLICATIONS_DET_EXPORT_LINK,
  APPLICATIONS_STUD_EXPORT_LINK,
} from "@/api/applicants";
import { getProgramsByCampus } from "@/api/reference-book";

import { TextInput } from "@/common/inputs";
import InfoTable from "@/components/@ApplicantsDocuments/Table.vue";
import { columns } from "@/components/@ApplicantsDocuments/columns";
import PhysicalTestModal from "@/components/@ApplicantsDocuments/PhysicalTestModal.vue";
import { UserModule } from "@/store";
import { CAMPUSES, APPLICATIONS_EXPORT_OPTIONS } from "@/utils/enums";
import DownloadFile from "@/common/DownloadFile";
import { hasPermission } from "@/utils/permissions";

export default {
  name: "ApplicantsDocuments",
  components: {
    DownloadFile,
    InfoTable,
    PhysicalTestModal,
    TextInput,
  },
  filters: {
    campusFilter(campus) {
      return CAMPUSES[campus] || "Ошибка";
    },
  },
  data() {
    // FIXME(TmLev, i-oktav-i): `UserModule.campuses` is getter with async call.
    // Campuses are not being fetched on time, so `UserModule.campuses`
    // returns empty array, which always leads to default value being selected.
    // This is broken in so many ways :(
    const selectedCampus = UserModule.campuses.length > 0 ? UserModule.campuses[0] : null;
    const date = new Date();
    return {
      data: [],
      programs: [],
      entriesAmount: 0,
      currentPage: 1,
      pageSize: 10,
      searchQuery: "",
      loading: false,
      selectedCampus,
      selectedProgram: this.$route.query.program,
      selectedExportOption: APPLICATIONS_EXPORT_OPTIONS.DEF,
      currentYear: date.getMonth() >= 8 ? date.getFullYear() + 1 : date.getFullYear(),
      physicalModalVisible: false,
      selectedApplicantForPhysical: null,
    };
  },
  computed: {
    canReadApplications() {
      return hasPermission(["applicants.get.all"]);
    },
    isStaff() {
      return UserModule.isStaff;
    },
    canManagePhysicalResults() {
      return ["get", "post", "patch", "delete"].every(method => hasPermission([`exercise_results.${method}.all`]));
    },
    tableColumns() {
      return this.canReadApplications
        ? columns.filter(column => column.key !== "physical_entry" || this.canManagePhysicalResults)
        : [];
    },
    editableTableKeys() {
      const editable = hasPermission(["applicants.patch.all"])
        ? this.tableColumns.filter(column => column.editor).map(column => column.key)
        : [];
      if (this.canManagePhysicalResults) {
        editable.push("physical_entry");
      }
      return editable;
    },
    campuses() {
      return UserModule.campuses;
    },
    admissionYears() {
      const possibleYears = [];
      const date = new Date();
      // Enumeration is from 0. Next admission year is from the Sept, 1st
      const maxYear = date.getMonth() >= 8 ? date.getFullYear() + 1 : date.getFullYear();
      for (let year = 2022; year <= maxYear; year += 1) {
        possibleYears.push(year);
      }
      return possibleYears;
    },
  },
  async beforeCreate() {
    // Try to fetch user campuses.
    const { campuses } = UserModule;
  },
  async created() {
    this.loading = true;

    const { campuses } = UserModule;
    await this.changeCampus(campuses[0]);

    await this.fetchPrograms();
    await this.fetchData();
  },
  methods: {
    async fetchPrograms() {
      try {
        const programs = (await getProgramsByCampus(this.selectedCampus)).data;
        const uniquePrograms = [...new Set(programs.map(program => program.code))];
        this.programs = uniquePrograms;
      } catch (e) {
        console.log("Не удалось загрузить программы", e);
      }
    },

    async changeProgram(program) {
      this.selectedProgram = program;
      this.$router.push({ query: { program_code: program } });
      await this.fetchData();
    },
    async changeCampus(campus) {
      this.selectedCampus = campus;
      await this.fetchPrograms();
      await this.fetchData();
    },
    async changeAdmissionYear(admissionYear) {
      this.currentYear = admissionYear;
      await this.fetchData();
    },
    async fetchData(page = 1) {
      this.currentPage = page || 1;
      this.loading = true;

      let data;
      try {
        const response = await getApplicationsStudents(
          this.currentPage,
          this.pageSize,
          {
            search: this.searchQuery,
            campus: this.selectedCampus,
            program_code: this.selectedProgram,
            mtc_admission_year: this.currentYear,
          },
        );
        data = response.data;
      } catch (e) {
        console.log("Не удалось данные о студентах", e);
        return;
      } finally {
        this.loading = false;
      }

      this.data = data.results.map(item => ({
        birthday: moment(item.birth_date).format("DD.MM.yyyy"),
        faculty: item.faculty,
        phone: item.phone,
        email: item.email,
        fullname: item.fullname,
        id: item.id,
        passport: item.passport,
        personal_documents_info: item.personal_documents_info,
        program: item.program_code,
        program_id: item.program_id,
        milspecialty: item.milspecialty,
        milspecialty_id: item.milspecialty?.id,
        benefit_bases: item.benefit_bases || [],
        ...item.application_process,
      }));
      this.entriesAmount = data.count;
    },

    async onPageSizeChange(pageSize) {
      this.pageSize = pageSize;
      await this.fetchData();
    },

    async onUpdate({ id, key, value }) {
      try {
        if (key === "milspecialty") {
          await updateApplicantMilspecialty(id, value);
        } else if (key === "benefit_bases") {
          await updateApplicantBenefits(id, value);
        } else {
          await updateStudentApplicationInfo(id, { [key]: value });
        }
        return true;
      } catch (e) {
        console.error("Не удалось обновить данные студента о поступлении: ", e);
        this.$message.error(
          "Не удалось обновить данные, рекомендуем перезагрузить страницу",
        );
        return false;
      }
    },

    handleExportOption(type) {
      this.selectedExportOption = APPLICATIONS_EXPORT_OPTIONS[type];
    },

    makeExportLink() {
      switch (this.selectedExportOption) {
        case APPLICATIONS_EXPORT_OPTIONS.CSP:
          return `${APPLICATIONS_CSP_EXPORT_LINK}?campus=${this.selectedCampus}&mtc_admission_year=${this.currentYear}`;
        case APPLICATIONS_EXPORT_OPTIONS.DET:
          return `${APPLICATIONS_DET_EXPORT_LINK}?campus=${this.selectedCampus}&mtc_admission_year=${this.currentYear}`;
        case APPLICATIONS_EXPORT_OPTIONS.STUD: // TODO
          return `${APPLICATIONS_STUD_EXPORT_LINK}?campus=${this.selectedCampus}&mtc_admission_year=${this.currentYear}`;
        default:
          return `${APPLICATIONS_EXPORT_LINK}?campus=${this.selectedCampus}&mtc_admission_year=${this.currentYear}`;
      }
    },
    makeExportFilename() {
      return `${CAMPUSES[this.selectedCampus]}.xlsx`;
    },

    search: _debounce(function debouncedFetch() {
      this.fetchData();
    }, 750),

    openPhysicalModal(rowData) {
      this.selectedApplicantForPhysical = rowData;
      this.physicalModalVisible = true;
    },

    onPhysicalSaved() {
      this.fetchData();
    },
  },
};
</script>

<style lang="scss" module>
.root {
  padding: 28px;
  min-width: 0;
}

.label {
  height: 150px;
  word-break: break-word !important;

  &.verticalText {
    writing-mode: vertical-rl;
  }
}

.table {
  margin-top: 20px;
}

.pagination {
  margin-top: 20px;
  max-width: 100%;
  overflow-x: auto;
}

@media (max-width: 767px) {
  .root { padding: 16px 12px; }
  .root h1 { font-size: 24px; }
}
</style>

<style lang="scss" scoped>
.filter-row {
  margin-top: 20px;
  display: flex;
  flex-wrap: wrap;
  flex-direction: row;
  align-items: center;
  row-gap: 12px;
}

.filter-row > .el-col { min-width: 170px; }
.filter-row .el-select { width: 100%; }
.filter-row ::v-deep .el-button-group { display: inline-flex; }

@media (max-width: 767px) {
  .filter-row { margin-left: 0 !important; margin-right: 0 !important; }
  .filter-row > .el-col { width: 100%; min-width: 0; padding: 0 !important; }
}

::v-deep .el-alert__title {
  font-size: 1em;
}

.el-alert {
  background: transparent;
  border-style: solid;
  border-color: rgb(220, 223, 230);
  border-width: 1px;
}
</style>
