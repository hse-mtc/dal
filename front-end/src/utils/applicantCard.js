import isEqual from "lodash/isEqual";
import {
  ABOUT, BIRTH_INFO, CONTACT_INFO, PASSPORT, PERSONAL_DOCUMENTS_INFO,
  RECRUITMENT_OFFICE, UNIVERSITY_INFO, MILSPECIALTY, PHOTO, getRelationData,
} from "@/constants/applicantForm";
import {
  applicantSchema, fieldError, normalizeApplicant,
} from "@/utils/applicantValidation";

export const cardFields = {
  about: ABOUT,
  birthInfo: BIRTH_INFO,
  passport: PASSPORT,
  personalDocumentsInfo: PERSONAL_DOCUMENTS_INFO,
  universityInfo: UNIVERSITY_INFO,
  recruitmentOffice: RECRUITMENT_OFFICE,
  contactInfo: CONTACT_INFO,
  photo: PHOTO,
  mother: getRelationData("матери"),
  father: getRelationData("отца"),
  brothers: getRelationData("брата"),
  sisters: getRelationData("сёстры"),
  milspecialty: MILSPECIALTY,
};

const pick = (source, fields) => Object.fromEntries(Object.keys(fields).map(key => [key, source?.[key] != null ? source[key] : ""]));
const relationType = {
  mother: "MO", father: "FA", brothers: "BR", sisters: "SI",
};
const nested = {
  birthInfo: "birth_info",
  passport: "passport",
  personalDocumentsInfo: "personal_documents_info",
  universityInfo: "university_info",
  contactInfo: "contact_info",
};

export function cardForm(applicant) {
  const relative = member => ({
    id: member.id,
    ...pick(member, cardFields.mother),
    ...pick(member.birth_info, BIRTH_INFO),
    ...pick(member.contact_info, CONTACT_INFO),
  });
  const family = applicant.family || [];
  return normalizeApplicant({
    about: pick(applicant, ABOUT),
    birthInfo: pick(applicant.birth_info, BIRTH_INFO),
    passport: pick(applicant.passport, PASSPORT),
    personalDocumentsInfo: pick(applicant.personal_documents_info, PERSONAL_DOCUMENTS_INFO),
    universityInfo: {
      ...pick(applicant.university_info, UNIVERSITY_INFO),
      program: applicant.university_info?.program?.id || "",
      campus: applicant.university_info?.campus || "",
      course_at_submission: applicant.course_at_submission || "",
    },
    recruitmentOffice: { title: applicant.recruitment_office || "" },
    contactInfo: pick(applicant.contact_info, CONTACT_INFO),
    photo: { photo: [] },
    mother: family.find(member => member.type === "MO") ? relative(family.find(member => member.type === "MO")) : pick(null, cardFields.mother),
    father: family.find(member => member.type === "FA") ? relative(family.find(member => member.type === "FA")) : pick(null, cardFields.father),
    brothers: family.filter(member => member.type === "BR").map(relative),
    sisters: family.filter(member => member.type === "SI").map(relative),
    milspecialty: { milspecialty: applicant.milspecialty?.id || "", benefit_bases: applicant.benefit_bases || [] },
  });
}

export function familyData(form) {
  const members = [];
  Object.entries(relationType).forEach(([section, type]) => {
    const rows = Array.isArray(form[section]) ? form[section] : [form[section]];
    rows.forEach(row => {
      if (!Object.keys(cardFields[section]).some(key => row[key] !== "" && row[key] != null)) { return; }
      members.push({
        ...(row.id ? { id: row.id } : {}),
        type,
        surname: row.surname,
        name: row.name,
        patronymic: row.patronymic,
        citizenship: row.citizenship,
        permanent_address: row.permanent_address,
        birth_info: pick(row, BIRTH_INFO),
        contact_info: pick(row, CONTACT_INFO),
      });
    });
  });
  return members;
}

function difference(before, after) {
  const result = {};
  Object.entries(after).forEach(([key, value]) => {
    if (!isEqual(before?.[key], value)) {
      result[key] = value && typeof value === "object" && !Array.isArray(value)
        ? difference(before?.[key], value) : value;
    }
  });
  return result;
}

export function cardPayload(original, form) {
  const result = difference(original.about, form.about);
  Object.entries(nested).forEach(([section, field]) => {
    const changed = difference(original[section], form[section]);
    if (section === "universityInfo" && "course_at_submission" in changed) {
      result.course_at_submission = changed.course_at_submission || null;
      delete changed.course_at_submission;
    }
    if (Object.keys(changed).length) { result[field] = changed; }
  });
  if (!isEqual(original.recruitmentOffice, form.recruitmentOffice)) {
    result.recruitment_office = form.recruitmentOffice.title;
  }
  Object.assign(result, difference(original.milspecialty, form.milspecialty));
  const oldFamily = familyData(original);
  const currentFamily = familyData(form);
  if (!isEqual(oldFamily, currentFamily)) {
    result.family = currentFamily.map(member => {
      const previous = oldFamily.find(item => member.id && item.id === member.id);
      return previous ? { id: member.id, ...difference(previous, member) } : member;
    });
  }
  return result;
}

export function cardValidation(original, form) {
  const errors = [];
  Object.keys(cardFields).filter(section => !Object.keys(relationType).includes(section)).forEach(section => {
    Object.entries(applicantSchema[section]).forEach(([field, rule]) => {
      if (isEqual(original[section][field], form[section][field])) { return; }
      const message = fieldError(form[section][field], rule);
      if (message) {
        errors.push({
          step: section, field, index: null, message,
        });
      }
    });
  });
  if (!isEqual(familyData(original), familyData(form))) {
    Object.keys(relationType).forEach(section => {
      const rows = Array.isArray(form[section]) ? form[section] : [form[section]];
      const oldRows = Array.isArray(original[section]) ? original[section] : [original[section]];
      rows.forEach((row, index) => {
        if (!Object.keys(cardFields[section]).some(key => row[key] !== "" && row[key] != null)) { return; }
        const previous = oldRows.find(item => row.id && row.id === item.id);
        Object.entries(applicantSchema[section]).forEach(([field, rule]) => {
          if (previous && isEqual(previous[field], row[field])) { return; }
          const message = fieldError(row[field], rule);
          if (message) {
            errors.push({
              step: section, field, index: Array.isArray(form[section]) ? index : null, message,
            });
          }
        });
      });
    });
    const parents = familyData(form).filter(member => ["MO", "FA"].includes(member.type));
    if (parents.length && !parents.some(member => member.contact_info.personal_phone_number)) {
      errors.push({
        step: parents[0].type === "MO" ? "mother" : "father",
        field: "personal_phone_number",
        index: null,
        message: "Укажите телефон хотя бы одного из родителей",
      });
    }
  }
  return errors;
}
