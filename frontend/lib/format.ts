export function bytes(size: number): string {
  const units = ["B", "KB", "MB", "GB"];
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${unit ? size.toFixed(1) : size} ${units[unit]}`;
}

/** Amounts under a cent still say something: $0.0022 */
export function money(amount: string | number): string {
  const value = Number(amount);
  const digits = value !== 0 && Math.abs(value) < 0.01 ? 4 : 2;
  return `$${value.toLocaleString("en", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export const number = (value: number) => value.toLocaleString("en");

export const date = (iso: string) => new Date(iso).toLocaleDateString("en", { day: "numeric", month: "short", year: "numeric" });

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("en", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const regions = new Intl.DisplayNames("en", { type: "region" });

export function country(code: string | null): string {
  if (!code) return "Unknown";
  if (code === "*") return "All other countries";
  try {
    return regions.of(code) ?? code;
  } catch {
    return code;
  }
}

/** The short label on the crate: "holiday.tar.gz" gives GZ. */
export function extension(name: string): string {
  const end = /\.([a-z0-9]{1,5})$/i.exec(name)?.[1];
  return end ? end.toUpperCase() : "FILE";
}
