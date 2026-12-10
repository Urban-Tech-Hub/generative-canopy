// Solar position (NOAA spreadsheet algorithm), the same as canopy_pipeline/sun.py.
// The pipeline stores the sun for each design-day hour in meta.json; this is for display
// (the arc in the sun panel) and is checked against pipeline/tests/data/sun_vectors.json.

const RAD = Math.PI / 180;
const DEG = 180 / Math.PI;
const mod = (a: number, n: number) => ((a % n) + n) % n;

/** Elevation and azimuth (degrees, clockwise from north) at a moment, for a place. */
export function solarPosition(lat: number, lon: number, date: Date): { elevation: number; azimuth: number } {
  const jd = date.getTime() / 86400000 + 2440587.5;
  const jc = (jd - 2451545.0) / 36525.0;
  const l0 = mod(280.46646 + jc * (36000.76983 + jc * 0.0003032), 360);
  const m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc);
  const e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc);
  const mr = m * RAD;
  const c =
    Math.sin(mr) * (1.914602 - jc * (0.004817 + 0.000014 * jc)) +
    Math.sin(2 * mr) * (0.019993 - 0.000101 * jc) +
    Math.sin(3 * mr) * 0.000289;
  const trueLong = l0 + c;
  const omega = (125.04 - 1934.136 * jc) * RAD;
  const appLong = trueLong - 0.00569 - 0.00478 * Math.sin(omega);
  const meanObliq = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60;
  const obliq = (meanObliq + 0.00256 * Math.cos(omega)) * RAD;
  const decl = Math.asin(Math.sin(obliq) * Math.sin(appLong * RAD));
  const y = Math.tan(obliq / 2) ** 2;
  const l0r = l0 * RAD;
  const eqTime =
    4 *
    DEG *
    (y * Math.sin(2 * l0r) -
      2 * e * Math.sin(mr) +
      4 * e * y * Math.sin(mr) * Math.cos(2 * l0r) -
      0.5 * y * y * Math.sin(4 * l0r) -
      1.25 * e * e * Math.sin(2 * mr));
  const minutes = date.getUTCHours() * 60 + date.getUTCMinutes() + date.getUTCSeconds() / 60;
  const tst = mod(minutes + eqTime + 4 * lon, 1440);
  const ha = tst / 4 - 180;
  const latr = lat * RAD;
  const har = ha * RAD;
  const cosZen = Math.sin(latr) * Math.sin(decl) + Math.cos(latr) * Math.cos(decl) * Math.cos(har);
  const zen = Math.acos(Math.max(-1, Math.min(1, cosZen)));
  const elevation = 90 - zen * DEG;
  const denom = Math.cos(latr) * Math.sin(zen);
  let azimuth = 180;
  if (Math.abs(denom) >= 1e-9) {
    const cosAz = (Math.sin(latr) * Math.cos(zen) - Math.sin(decl)) / denom;
    const acosAz = Math.acos(Math.max(-1, Math.min(1, cosAz))) * DEG;
    azimuth = ha > 0 ? mod(acosAz + 180, 360) : mod(540 - acosAz, 360);
  }
  return { elevation, azimuth };
}

/** A local clock hour on the design day as a Date. */
export function designDayDate(date: string, utcOffsetHours: number, hour: number, minute = 0): Date {
  const [y, mo, d] = date.split("-").map(Number);
  return new Date(Date.UTC(y, mo - 1, d, hour - utcOffsetHours, minute));
}

export function formatHour(hour: number): string {
  const h = Math.floor(hour);
  const m = Math.round((hour - h) * 60);
  const ampm = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${String(m).padStart(2, "0")} ${ampm}`;
}

export function formatHourShort(hour: number): string {
  const h12 = hour % 12 === 0 ? 12 : hour % 12;
  return `${h12}${hour >= 12 ? "p" : "a"}`;
}
