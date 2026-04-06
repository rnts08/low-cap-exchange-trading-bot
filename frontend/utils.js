export function formatDecimal(value) {
  const numeric = Number(value);
  if (Number.isFinite(numeric)) {
    return numeric.toFixed(8);
  }
  return value ?? "--";
}

export function buildSparkline(values, width = 160, height = 60) {
  if (!values || values.length < 2) {
    return "";
  }
  const clean = values.filter((num) => Number.isFinite(num));
  if (clean.length < 2) {
    return "";
  }
  const min = Math.min(...clean);
  const max = Math.max(...clean);
  const range = Math.max(max - min, 1e-6);
  const step = width / Math.max(clean.length - 1, 1);
  const points = clean
    .map((value, idx) => {
      const x = idx * step;
      const y = height - ((value - min) / range) * height;
      return `${x},${y}`;
    })
    .join(" ");
  return `
    <svg
      class="sparkline"
      viewBox="0 0 ${width} ${height}"
      preserveAspectRatio="none"
      role="img"
      aria-label="sparkline"
    >
      <polyline points="${points}" />
    </svg>
  `;
}
