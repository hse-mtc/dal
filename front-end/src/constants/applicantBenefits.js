export const APPLICANT_BENEFIT_OPTIONS = [
  { value: "SVO", label: "СВО" },
];

export const applicantBenefitText = (bases = []) => bases
  .map(basis => APPLICANT_BENEFIT_OPTIONS.find(option => option.value === basis)?.label || basis)
  .join(", ") || "Не указаны";
