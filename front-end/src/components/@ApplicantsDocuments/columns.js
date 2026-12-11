import { APPLICANT_BENEFIT_OPTIONS, applicantBenefitText } from "@/constants/applicantBenefits";

const baseFields = {
  index: {
    title: "№",
    width: 72,
  },
  fullname: {
    title: "Фамилия, имя, отчество",
    width: 300,
  },
  birthday: {
    title: "Дата рождения",
    width: 120,
  },
  faculty: {
    title: "Факультет",
    width: 250,
  },
  program: {
    title: "Код специальности (направление подготовки)",
    width: 250,
  },
  mean_grade: {
    title: "Средний балл",
    width: 100,
  },
};

const admissionFields = {
  milspecialty: {
    title: "Военно-учётная специальность",
    width: 180,
  },
  medical_examination: {
    title: "Результаты медицинского освидетельствования",
    width: 200,
  },
  prof_psy_selection: {
    title: "Результаты профессионального психологического отбора",
    width: 100,
  },
  preferential_right: {
    title: "Преимущественное право",
    width: 100,
  },
  benefit_bases: {
    title: "Льготные основания",
    width: 180,
  },
  characteristic_handed_over: {
    title: "Характеристика",
    width: 100,
  },
  criminal_record_handed_over: {
    title: "Справка о несудимости",
    width: 100,
  },
  passport_handed_over: {
    title: "Паспорт",
    width: 100,
  },
  registration_certificate_handed_over: {
    title: "Приписное свидетельство",
    width: 100,
  },
  university_card_handed_over: {
    title: "Студенческий билет",
    width: 100,
  },
  application_handed_over: {
    title: "Заявление",
    width: 120,
  },
  strength_score: {
    title: "Балл по направлению «Сила»",
    width: 100,
  },
  speed_score: {
    title: "Балл по направлению «Быстрота»",
    width: 100,
  },
  endurance_score: {
    title: "Балл по направлению «Выносливость»",
    width: 100,
  },
  physical_test_grade: {
    title: "Итоговая оценка за физические испытания",
    width: 100,
  },
  physical_entry: {
    title: "Ввод результатов физической подготовки",
    width: 100,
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

export const columns = Object.entries({ ...baseFields, ...admissionFields }).map(([key, field]) => ({
  key,
  title: ({
    fullname: "ФИО",
    program: "Код ОП",
    milspecialty: "ВУС",
    medical_examination: "Медосвидетельствование",
    prof_psy_selection: "Психологический отбор",
    strength_score: "Сила",
    speed_score: "Быстрота",
    endurance_score: "Выносливость",
    physical_test_grade: "Оценка ФИЗО",
    physical_entry: "Ввод ФИЗО",
  })[key] || field.title,
  description: field.title,
  width: Math.max(field.width, key === "index" ? 72 : 140),
  minWidth: key === "index" ? 64 : 100,
  required: ["index", "fullname"].includes(key),
  admission: key in admissionFields,
  editor: checkboxesFields.includes(key) ? "checkbox"
    : ({
      mean_grade: "number", milspecialty: "milspecialty", medical_examination: "select", prof_psy_selection: "select", benefit_bases: "multiple",
    })[key],
  options: ({
    medical_examination: medicalExaminationOptions,
    prof_psy_selection: profPsySelection,
    benefit_bases: APPLICANT_BENEFIT_OPTIONS,
  })[key],
}));

export function cellText(row, column) {
  const value = row[column.key];
  if (column.key === "benefit_bases") { return applicantBenefitText(value); }
  if (column.editor === "milspecialty") {
    if (!value) { return "—"; }
    return value.code;
  }
  if (column.options) { return column.options.find(option => option.value === value)?.label || "Выбрать"; }
  if (column.editor === "checkbox") { return value ? "Есть" : "Нет"; }
  if (column.editor === "number") { return value === undefined ? "—" : (+value).toFixed(2); }
  if (["strength_score", "speed_score", "endurance_score", "physical_test_grade"].includes(column.key)) {
    return value !== undefined && value !== null ? value : 0;
  }
  return value;
}
