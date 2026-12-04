<template>
  <div :class="$style.cell" :title="description">
    <el-checkbox
      v-if="column.editor === 'checkbox' && editable"
      v-model="checkboxValue"
      :disabled="saving"
      :aria-label="column.title"
      @change="save"
    >
      {{ row[column.key] ? 'Есть' : 'Нет' }}
    </el-checkbox>
    <template v-else-if="editing && editable">
      <el-input-number
        v-if="column.editor === 'number'"
        :value="row[column.key]"
        :min="0"
        :max="10"
        :precision="2"
        :controls="false"
        :disabled="saving"
        :label="column.title"
        size="small"
        @change="save($event || 0)"
        @blur="editing = false"
      />
      <SelectInput
        v-else
        :model-value="column.editor === 'milspecialty' ? row.milspecialty_id : row[column.key]"
        :options="options"
        :multiple="column.editor === 'multiple'"
        :disabled="saving"
        :clearable="column.editor !== 'milspecialty'"
        :aria-label="column.title"
        @change="save"
      />
      <el-button
        type="text"
        size="small"
        :disabled="saving"
        @click="editing = false"
      >
        Закрыть
      </el-button>
    </template>
    <button
      v-else-if="column.editor && editable"
      type="button"
      :class="$style.edit"
      :aria-label="`Изменить: ${column.title}`"
      @click="editing = true"
    >
      {{ text }} <i class="el-icon-edit" aria-hidden="true" />
    </button>
    <span v-else>{{ text }}</span>
    <span v-if="saving" role="status" :class="$style.status">Сохранение…</span>
    <span v-if="failed" role="alert" :class="$style.error">Не сохранено</span>
  </div>
</template>

<script>
import { SelectInput } from "@/common/inputs";
import { cellText } from "./columns";

export default {
  name: "ApplicantCell",
  components: { SelectInput },
  props: {
    row: { type: Object, required: true },
    column: { type: Object, required: true },
    editable: { type: Boolean, default: false },
    options: { type: Array, default: () => [] },
    onChange: { type: Function, required: true },
  },
  data() {
    return {
      editing: false, saving: false, failed: false, checkboxValue: !!this.row[this.column.key],
    };
  },
  computed: {
    text() { return cellText(this.row, this.column); },
    value() { return this.row[this.column.key]; },
    description() { return this.column.editor === "milspecialty" ? this.row.milspecialty?.title : undefined; },
  },
  watch: {
    value(value) { this.checkboxValue = !!value; },
  },
  methods: {
    async save(value) {
      if (this.saving || !this.editable) { return; }
      this.saving = true;
      this.failed = false;
      const { key } = this.column;
      const option = this.options.find(item => item.value === value);
      try {
        if (!await this.onChange({ id: this.row.id, key, value })) {
          this.failed = true;
          return;
        }
        if (this.column.editor === "milspecialty") {
          this.$set(this.row, "milspecialty_id", value);
          this.$set(this.row, key, { id: value, code: option.code, title: option.title });
        } else {
          this.$set(this.row, key, value);
        }
      } catch (error) {
        this.failed = true;
      } finally {
        this.checkboxValue = !!this.row[key];
        this.editing = false;
        this.saving = false;
      }
    },
  },
};
</script>

<style lang="scss" module>
.cell {
  min-width: 0;
  :global(.el-input-number) { width: 100%; }
  :global(.el-checkbox__label) { font-size: 15px; }
}
.edit {
  padding: 6px 0;
  border: 0;
  background: transparent;
  color: #235d9c;
  text-align: left;
  font: inherit;
  cursor: pointer;
  &:focus-visible { outline: 2px solid #409eff; }
}
.status { display: block; font-size: 13px; }
.error { display: block; font-size: 13px; color: #c0392b; }
</style>
