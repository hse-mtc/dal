<template>
  <span v-if="canDownload" @click.stop>
    <el-button size="mini" icon="el-icon-document" @click="open">
      Документы
    </el-button>
    <el-dialog
      title="Документы поступающего"
      :visible.sync="visible"
      width="640px"
      custom-class="applicant-documents-dialog"
      append-to-body
      @click.native.stop
    >
      <p class="applicant-name">{{ applicantName }}</p>
      <p v-if="loading" role="status">Загрузка списка документов…</p>
      <el-alert
        v-if="error"
        :title="error"
        type="warning"
        :closable="false"
        show-icon
      />
      <el-button v-if="error && !loading" class="retry" @click="loadDocuments">
        Повторить
      </el-button>
      <ul v-if="documents.length" class="documents-list">
        <li v-for="document in documents" :key="document.id">
          <strong>{{ document.name }}</strong>
          <div class="document-actions">
            <el-button
              size="small"
              :loading="busy === `${document.id}-preview`"
              :disabled="Boolean(busy)"
              @click="download(document, true)"
            >
              Открыть PDF
            </el-button>
            <el-button
              size="small"
              icon="el-icon-download"
              :loading="busy === document.id"
              :disabled="Boolean(busy)"
              @click="download(document)"
            >
              Скачать DOCX
            </el-button>
          </div>
        </li>
      </ul>
      <span slot="footer">
        <el-button
          v-if="documents.length"
          icon="el-icon-download"
          :loading="busy === 'archive'"
          :disabled="Boolean(busy)"
          @click="downloadArchive"
        >
          Скачать всё ZIP
        </el-button>
        <el-button @click="visible = false">Закрыть</el-button>
      </span>
    </el-dialog>
  </span>
</template>

<script>
import { getApplicantDocuments, getApplicantDocument } from "@/api/applicants";
import { hasPermission } from "@/utils/permissions";

const messages = {
  403: "Нет разрешения на скачивание документов.",
  404: "Комплект не найден. Возможно, документы ещё не сформированы.",
  409: "Не удалось однозначно определить комплект. Обратитесь к администратору; документы не изменены.",
  413: "Комплект превышает допустимый размер. Обратитесь к администратору.",
};

export default {
  name: "ApplicantDocuments",
  props: {
    applicantId: { type: Number, required: true },
    applicantName: { type: String, required: true },
  },
  data() {
    return {
      visible: false,
      documents: [],
      loading: false,
      busy: "",
      error: "",
    };
  },
  computed: {
    canDownload() {
      return hasPermission(["applicant_documents.get.all"])
        && hasPermission(["applicants.get.all"]);
    },
  },
  methods: {
    open() {
      this.visible = true;
      this.loadDocuments();
    },
    async loadDocuments() {
      if (this.loading) { return; }
      this.loading = true;
      this.error = "";
      this.documents = [];
      try {
        const { data } = await getApplicantDocuments(this.applicantId);
        this.documents = data;
      } catch (error) {
        this.showError(error);
      } finally {
        this.loading = false;
      }
    },
    showError(error, preview = false) {
      this.error = messages[error.response?.status]
        || (preview
          ? "Не удалось открыть PDF. Попробуйте ещё раз или скачайте исходный DOCX."
          : "Не удалось загрузить документы. Попробуйте ещё раз.");
    },
    saveBlob(blob, filename, previewWindow) {
      const url = URL.createObjectURL(blob);
      if (previewWindow) {
        previewWindow.location.replace(url);
      } else {
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        link.remove();
      }
      setTimeout(() => URL.revokeObjectURL(url), 300000);
    },
    async download(document, preview = false) {
      if (this.busy) { return; }
      const previewWindow = preview ? window.open("about:blank", "_blank") : null;
      if (previewWindow) { previewWindow.opener = null; }
      this.busy = document.id + (preview ? "-preview" : "");
      this.error = "";
      try {
        const { data } = await getApplicantDocument(this.applicantId, document.id, preview);
        const filename = preview ? document.name.replace(/\.docx$/i, ".pdf") : document.name;
        this.saveBlob(data, filename, previewWindow);
      } catch (error) {
        if (previewWindow) { previewWindow.close(); }
        this.showError(error, preview);
      } finally {
        this.busy = "";
      }
    },
    async downloadArchive() {
      if (this.busy) { return; }
      this.busy = "archive";
      this.error = "";
      try {
        const { data } = await getApplicantDocument(this.applicantId, "archive");
        this.saveBlob(data, `documents-${this.applicantId}.zip`);
      } catch (error) {
        this.showError(error);
      } finally {
        this.busy = "";
      }
    },
  },
};
</script>

<style lang="scss">
.applicant-documents-dialog {
  max-width: calc(100vw - 24px);

  .applicant-name { margin-top: 0; overflow-wrap: anywhere; }
  .documents-list { list-style: none; padding: 0; margin: 0; }
  .documents-list li { padding: 16px 0; border-bottom: 1px solid #ebeef5; }
  .documents-list strong { display: block; overflow-wrap: anywhere; }
  .document-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .document-actions .el-button { margin-left: 0; }
  .retry { margin: 12px 0; }
  .el-dialog__body { padding-top: 12px; }
  .el-dialog__footer { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px; }
  .el-dialog__footer .el-button { margin-left: 0; }
}
</style>
