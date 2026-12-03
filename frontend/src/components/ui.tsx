import { createContext, useCallback, useContext, useEffect, useState, type ReactNode, type ButtonHTMLAttributes, type InputHTMLAttributes, type SelectHTMLAttributes } from 'react'
import { twMerge } from 'tailwind-merge'
import { AlertTriangle, CheckCircle2, Info, Loader2, X } from 'lucide-react'

export function cn(...c: (string | false | null | undefined)[]) { return twMerge(c.filter(Boolean).join(' ')) }

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'
const variants: Record<Variant, string> = {
  primary: 'bg-brand-600 text-white hover:bg-brand-700 shadow-sm shadow-brand-600/20',
  secondary: 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 hover:border-slate-300',
  ghost: 'text-slate-600 hover:bg-slate-100',
  danger: 'bg-rose-600 text-white hover:bg-rose-700',
  success: 'bg-emerald-600 text-white hover:bg-emerald-700 shadow-sm shadow-emerald-600/20',
}

export function Button({ variant = 'primary', loading, icon, size = 'md', className, children, disabled, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean; icon?: ReactNode; size?: 'sm' | 'md' | 'lg' }) {
  const sizes = { sm: 'h-8 px-3 text-xs gap-1.5', md: 'h-10 px-4 text-sm gap-2', lg: 'h-12 px-6 text-base gap-2' }
  return (
    <button {...rest} disabled={disabled || loading}
      className={cn('inline-flex items-center justify-center rounded-lg font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap', sizes[size], variants[variant], className)}>
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  )
}

export function Card({ className, children, title, actions, subtitle }: { className?: string; children: ReactNode; title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className={cn('bg-white rounded-xl border border-slate-200/80 shadow-sm', className)}>
      {(title || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 px-4 pt-4 pb-3 sm:px-5">
          <div className="min-w-0">
            {title && <h3 className="font-semibold text-slate-900">{title}</h3>}
            {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </div>
  )
}

const badgeColors = {
  gray: 'bg-slate-100 text-slate-700 ring-slate-200', green: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  red: 'bg-rose-50 text-rose-700 ring-rose-200', amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  blue: 'bg-sky-50 text-sky-700 ring-sky-200', violet: 'bg-violet-50 text-violet-700 ring-violet-200',
  teal: 'bg-brand-50 text-brand-700 ring-brand-100',
}
export type BadgeColor = keyof typeof badgeColors
export function Badge({ color = 'gray', children, className }: { color?: BadgeColor; children: ReactNode; className?: string }) {
  return <span className={cn('inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap', badgeColors[color], className)}>{children}</span>
}

export const RUN_STATUS_COLOR: Record<string, BadgeColor> = {
  analyzing: 'blue', preview: 'violet', applying: 'blue', applied: 'green', applied_with_errors: 'amber',
  failed: 'red', rolling_back: 'blue', rolled_back: 'gray',
}
export const ITEM_STATUS_COLOR: Record<string, BadgeColor> = {
  changed: 'teal', unchanged: 'gray', warning: 'amber', suggested: 'violet', new: 'blue', missing: 'gray', invalid: 'red',
}

export function Label({ children, hint }: { children: ReactNode; hint?: ReactNode }) {
  return (
    <label className="block text-sm font-medium text-slate-700 mb-1.5">
      {children}
      {hint && <span className="block text-xs font-normal text-slate-500 mt-0.5">{hint}</span>}
    </label>
  )
}

export function Input({ className, ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...rest} className={cn('h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm placeholder:text-slate-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none transition', className)} />
}

export function Select({ className, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...rest} className={cn('h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 outline-none', className)}>{children}</select>
}

export function Toggle({ checked, onChange, label, hint }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode; hint?: ReactNode }) {
  return (
    <label className="flex items-start gap-3 cursor-pointer select-none">
      <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)}
        className={cn('relative mt-0.5 inline-flex h-5 w-9 shrink-0 rounded-full transition-colors', checked ? 'bg-brand-600' : 'bg-slate-300')}>
        <span className={cn('absolute top-0.5 size-4 rounded-full bg-white shadow transition-transform', checked ? 'translate-x-4' : 'translate-x-0.5')} />
      </button>
      <span>
        <span className="block text-sm font-medium text-slate-700">{label}</span>
        {hint && <span className="block text-xs text-slate-500">{hint}</span>}
      </span>
    </label>
  )
}

export function Spinner({ className }: { className?: string }) { return <Loader2 className={cn('size-5 animate-spin text-brand-600', className)} /> }

export function PageLoader() {
  return <div className="flex h-64 items-center justify-center"><Spinner className="size-8" /></div>
}

export function Modal({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-900/40 backdrop-blur-[2px] p-2 pt-4 sm:p-4 sm:pt-[8vh]" onMouseDown={onClose}>
      <div className={cn('animate-in w-full rounded-2xl bg-white shadow-2xl', wide ? 'max-w-5xl' : 'max-w-lg')} onMouseDown={e => e.stopPropagation()}>
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-4 sm:px-6">
          <h2 className="min-w-0 truncate text-lg font-semibold text-slate-900">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"><X className="size-5" /></button>
        </div>
        <div className="px-4 py-5 sm:px-6">{children}</div>
        {footer && <div className="flex flex-wrap justify-end gap-2 border-t border-slate-100 bg-slate-50/60 px-4 py-3 rounded-b-2xl sm:px-6">{footer}</div>}
      </div>
    </div>
  )
}

export function Empty({ icon, title, text, action }: { icon: ReactNode; title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center py-14 text-center">
      <div className="mb-3 rounded-2xl bg-slate-100 p-3 text-slate-400">{icon}</div>
      <p className="font-medium text-slate-800">{title}</p>
      {text && <p className="mt-1 max-w-sm text-sm text-slate-500">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function Stat({ label, value, hint, icon, tone = 'slate' }: { label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode; tone?: 'slate' | 'teal' | 'rose' | 'emerald' | 'amber' | 'violet' | 'sky' }) {
  const tones = { slate: 'bg-slate-100 text-slate-600', teal: 'bg-brand-50 text-brand-600', rose: 'bg-rose-50 text-rose-600', emerald: 'bg-emerald-50 text-emerald-600', amber: 'bg-amber-50 text-amber-600', violet: 'bg-violet-50 text-violet-600', sky: 'bg-sky-50 text-sky-600' }
  return (
    <div className="min-w-0 bg-white rounded-xl border border-slate-200/80 shadow-sm p-3.5 sm:p-4">
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-medium uppercase leading-tight tracking-wide text-slate-500 sm:text-xs">{label}</span>
        {icon && <span className={cn('shrink-0 rounded-lg p-1.5', tones[tone])}>{icon}</span>}
      </div>
      <div className="mt-1.5 text-xl font-semibold text-slate-900 tabular sm:mt-2 sm:text-2xl">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-500">{hint}</div>}
    </div>
  )
}

export function Progress({ value, max }: { value: number; max: number }) {
  const p = max ? Math.min(100, Math.round((value / max) * 100)) : 0
  return (
    <div className="w-full">
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
        <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-emerald-500 transition-all duration-500" style={{ width: `${p}%` }} />
      </div>
      <div className="mt-1 flex justify-between text-xs text-slate-500 tabular"><span>{max ? `${value} из ${max}` : 'Подготовка…'}</span><span>{p}%</span></div>
    </div>
  )
}

/* ---------- уведомления ---------- */
type Toast = { id: number; kind: 'success' | 'error' | 'info'; text: string }
const ToastCtx = createContext<(kind: Toast['kind'], text: string) => void>(() => {})
export const useToast = () => useContext(ToastCtx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([])
  const push = useCallback((kind: Toast['kind'], text: string) => {
    const id = Date.now() + Math.random()
    setItems(s => [...s, { id, kind, text }])
    setTimeout(() => setItems(s => s.filter(t => t.id !== id)), kind === 'error' ? 7000 : 4000)
  }, [])
  const icon = { success: <CheckCircle2 className="size-5 text-emerald-500" />, error: <AlertTriangle className="size-5 text-rose-500" />, info: <Info className="size-5 text-sky-500" /> }
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="fixed bottom-4 right-4 z-[60] flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2">
        {items.map(t => (
          <div key={t.id} className="animate-in flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-lg">
            {icon[t.kind]}<p className="text-sm text-slate-700">{t.text}</p>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}
