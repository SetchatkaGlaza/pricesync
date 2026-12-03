import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Lock } from 'lucide-react'
import { api, auth } from '../api'
import { Button, Input, Label } from '../components/ui'
import { Logo } from '../App'

const FEATURES = [
  'Excel, CSV, Google Таблицы и выгрузка 1С (CommerceML)',
  'WooCommerce REST API и OpenCart, включая вариации',
  'Наценки, курс ЦБ, красивое округление, минимальная маржа',
  'Предпросмотр «было / станет», защита от опечаток, откат',
]

export default function Login() {
  const nav = useNavigate()
  const [login, setLogin] = useState('admin')
  const [password, setPassword] = useState('admin123')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true); setError('')
    try {
      const r = await api.post<{ token: string }>('/api/auth/login', { login, password })
      auth.set(r.token)
      nav('/')
    } catch (err) { setError((err as Error).message) } finally { setLoading(false) }
  }

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-slate-900 p-12 lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-32 -top-32 size-96 rounded-full bg-brand-600/30 blur-3xl" />
        <div className="absolute -bottom-40 -left-20 size-96 rounded-full bg-emerald-500/20 blur-3xl" />
        <div className="relative"><Logo light /></div>
        <div className="relative">
          <h1 className="max-w-lg text-4xl font-semibold leading-tight text-balance text-white">Цены и остатки из прайсов и 1С на сайте за минуты</h1>
          <ul className="mt-8 space-y-3">
            {FEATURES.map(f => <li key={f} className="flex items-start gap-3 text-slate-300"><CheckCircle2 className="mt-0.5 size-5 shrink-0 text-brand-500" />{f}</li>)}
          </ul>
        </div>
        <div className="relative grid grid-cols-3 gap-4 text-white">
          {[['1 400', 'позиций за ~6 сек'], ['0', 'ручных правок'], ['1 клик', 'откат изменений']].map(([a, b]) => (
            <div key={b} className="rounded-xl bg-white/5 p-4 ring-1 ring-white/10"><div className="text-2xl font-semibold">{a}</div><div className="text-xs text-slate-400">{b}</div></div>
          ))}
        </div>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <div className="mb-6 flex size-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600"><Lock className="size-5" /></div>
          <h2 className="text-2xl font-semibold text-slate-900">Вход в панель</h2>
          <p className="mt-1 text-sm text-slate-500">Панель управления синхронизацией цен и остатков</p>
          <div className="mt-6 space-y-4">
            <div><Label>Логин</Label><Input value={login} onChange={e => setLogin(e.target.value)} autoFocus /></div>
            <div><Label>Пароль</Label><Input type="password" value={password} onChange={e => setPassword(e.target.value)} /></div>
            {error && <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
            <Button type="submit" loading={loading} className="w-full" size="lg">Войти <ArrowRight className="size-4" /></Button>
          </div>
        </form>
      </div>
    </div>
  )
}
