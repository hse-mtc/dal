export function studentFieldErrors(error) {
  if (!error.response) {
    return { form: "Не удалось сохранить. Проверьте подключение и повторите попытку." };
  }
  if (error.response.status !== 400) {
    return { form: "Не удалось сохранить. Проверьте доступ к карточке и повторите попытку." };
  }
  const errors = {};
  function collect(value, path) {
    if (Array.isArray(value)) {
      errors[path] = value.join(" ");
    } else if (value && typeof value === "object") {
      Object.entries(value).forEach(([key, child]) => collect(child, path ? `${path}.${key}` : key));
    } else {
      errors[path] = String(value);
    }
  }
  collect(error.response.data, "");
  return errors;
}
