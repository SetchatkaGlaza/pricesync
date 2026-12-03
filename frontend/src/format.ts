const rub = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })
const int = new Intl.NumberFormat('ru-RU')

export const money = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${rub.format(v)} ₽`)
export const num = (v: number | null | undefined) => (v === null || v === undefined ? '—' : int.format(v))
export const pct = (v: number | null | undefined) => (v === null || v === undefined ? '' : `${v > 0 ? '+' : ''}${v.toFixed(1).replace('.', ',')}%`)

export function dt(v: string | null | undefined, withTime = true) {
  if (!v) return '—'
  const d = new Date(v.endsWith('Z') || v.includes('+') ? v : v + 'Z')
  return d.toLocaleString('ru-RU', withTime
    ? { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }
    : { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export function ago(v: string | null | undefined) {
  if (!v) return 'никогда'
  const d = new Date(v.endsWith('Z') || v.includes('+') ? v : v + 'Z')
  const s = Math.round((Date.now() - d.getTime()) / 1000)
  if (s < 60) return 'только что'
  if (s < 3600) return `${Math.floor(s / 60)} мин назад`
  if (s < 86400) return `${Math.floor(s / 3600)} ч назад`
  return dt(v, false)
}

export function plural(n: number, forms: [string, string, string]) {
  const a = Math.abs(n) % 100, b = a % 10
  if (a > 10 && a < 20) return forms[2]
  if (b > 1 && b < 5) return forms[1]
  if (b === 1) return forms[0]
  return forms[2]
}

/** Время по Москве: расписание всегда считается в МСК, независимо от часового пояса компьютера. */
export function dtMsk(v: string | null | undefined) {
  if (!v) return '—'
  const d = new Date(v.endsWith('Z') || v.includes('+') ? v : v + 'Z')
  return d.toLocaleString('ru-RU', { timeZone: 'Europe/Moscow', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) + ' МСК'
}

/** «2026-12-03» → «03.12.2026» */
export function isoDate(v: string | null | undefined) {
  return v && /^\d{4}-\d{2}-\d{2}/.test(v) ? `${v.slice(8, 10)}.${v.slice(5, 7)}.${v.slice(0, 4)}` : v ?? ''
}
