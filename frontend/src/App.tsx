import { Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { FileSpreadsheet, History, LayoutDashboard, LogOut, Menu, PlusCircle, Settings as SettingsIcon, Store as StoreIcon, Layers, X } from 'lucide-react'
import { auth } from './api'
import { MetaProvider } from './context'
import { ToastProvider, cn } from './components/ui'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Stores from './pages/Stores'
import NewSync from './pages/NewSync'
import RunDetail from './pages/RunDetail'
import Runs from './pages/Runs'
import Profiles from './pages/Profiles'
import Settings from './pages/Settings'

export function Logo({ light, compact }: { light?: boolean; compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex size-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-emerald-600 shadow-lg shadow-brand-900/30">
        <svg viewBox="0 0 64 64" className="size-6"><path d="M18 26a14 14 0 0 1 25-6l3-3v11H35l4-4a9 9 0 0 0-16 3zM46 38a14 14 0 0 1-25 6l-3 3V36h11l-4 4a9 9 0 0 0 16-3z" fill="#fff" /></svg>
      </div>
      <div className="leading-tight">
        <div className={cn('font-bold tracking-tight', light ? 'text-white' : 'text-slate-900')}>PriceSync</div>
        {!compact && <div className={cn('text-[11px]', light ? 'text-slate-400' : 'text-slate-500')}>Excel · 1С → магазин</div>}
      </div>
    </div>
  )
}

const NAV = [
  { to: '/', label: 'Дашборд', icon: LayoutDashboard, end: true },
  { to: '/sync/new', label: 'Новая синхронизация', icon: PlusCircle },
  { to: '/runs', label: 'История запусков', icon: History },
  { to: '/profiles', label: 'Шаблоны поставщиков', icon: Layers },
  { to: '/stores', label: 'Магазины', icon: StoreIcon },
  { to: '/settings', label: 'Настройки', icon: SettingsIcon },
]

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const navigate = useNavigate()
  return (
    <>
      <nav className="flex-1 space-y-0.5 px-3">
        {NAV.map(n => (
          <NavLink key={n.to} to={n.to} end={n.end} onClick={onNavigate}
            className={({ isActive }) => cn('flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
              isActive ? 'bg-white/10 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-200')}>
            <n.icon className="size-[18px]" />{n.label}
          </NavLink>
        ))}
      </nav>
      <div className="m-3 rounded-xl bg-gradient-to-br from-brand-700/40 to-slate-800 p-4 ring-1 ring-white/10">
        <FileSpreadsheet className="size-5 text-brand-500" />
        <p className="mt-2 text-xs leading-relaxed text-slate-300">XLSX, CSV, Google Таблицы и 1С → WooCommerce и OpenCart. С предпросмотром и откатом.</p>
      </div>
      <button onClick={() => { auth.clear(); navigate('/login') }}
        className="mx-3 mb-4 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 hover:bg-white/5 hover:text-slate-200">
        <LogOut className="size-[18px]" />Выйти
      </button>
    </>
  )
}

function Layout({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  const current = NAV.find(n => (n.end ? loc.pathname === n.to : loc.pathname.startsWith(n.to))) ?? (loc.pathname.startsWith('/runs') ? NAV[2] : NAV[0])
  useEffect(() => { setOpen(false) }, [loc.pathname])
  return (
    <div className="flex min-h-full">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-slate-900 lg:flex">
        <div className="px-5 py-5"><Logo light /></div>
        <SideNav />
      </aside>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" onClick={() => setOpen(false)}>
          <div className="absolute inset-0 bg-slate-900/50 backdrop-blur-[2px]" />
          <aside className="animate-drawer absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-slate-900 shadow-2xl" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between px-5 py-5">
              <Logo light />
              <button onClick={() => setOpen(false)} className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10" aria-label="Закрыть меню"><X className="size-5" /></button>
            </div>
            <SideNav onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}
      <div className="min-w-0 flex-1 lg:pl-64">
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-slate-200 bg-white/90 px-4 py-2.5 backdrop-blur lg:hidden">
          <button onClick={() => setOpen(true)} className="-ml-1 rounded-lg p-2 text-slate-600 hover:bg-slate-100" aria-label="Меню"><Menu className="size-5" /></button>
          <Logo compact />
          <span className="ml-auto truncate text-sm font-medium text-slate-500">{current.label}</span>
        </header>
        <main className="mx-auto max-w-[1400px] px-3 py-5 sm:px-4 sm:py-6 lg:px-8 lg:py-8">{children}</main>
      </div>
    </div>
  )
}

function Protected({ children }: { children: React.ReactNode }) {
  if (!auth.token) return <Navigate to="/login" replace />
  return <MetaProvider><Layout>{children}</Layout></MetaProvider>
}

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<Protected><Dashboard /></Protected>} />
        <Route path="/sync/new" element={<Protected><NewSync /></Protected>} />
        <Route path="/runs" element={<Protected><Runs /></Protected>} />
        <Route path="/runs/:id" element={<Protected><RunDetail /></Protected>} />
        <Route path="/profiles" element={<Protected><Profiles /></Protected>} />
        <Route path="/stores" element={<Protected><Stores /></Protected>} />
        <Route path="/settings" element={<Protected><Settings /></Protected>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ToastProvider>
  )
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:mb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}
