export function normalizePreferences(preferences, permittedColumns) {
  const selected = Array.isArray(preferences?.selected) ? preferences.selected : null;
  const widths = {};
  const visible = permittedColumns.filter(column => column.required || !selected || selected.includes(column.key));
  permittedColumns.forEach(column => {
    const savedWidth = preferences?.widths?.[column.key];
    widths[column.key] = Number.isFinite(savedWidth)
      ? Math.min(800, Math.max(column.minWidth || 100, savedWidth))
      : column.width;
  });
  const normalized = { selected: visible.map(column => column.key), widths };
  if (typeof preferences?.pinIdentity === "boolean") {
    normalized.pinIdentity = preferences.pinIdentity;
  }
  return normalized;
}
