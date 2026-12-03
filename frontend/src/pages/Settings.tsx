import { useEffect, useState } from 'react'
import { isoDate } from '../format'
import { Bell, Copy, Coins, RefreshCw, RotateCcw, Server, Send } from 'lucide-react'
import { api } from '../api'
import type { Profile } from '../types'
import { Button, Card, Input, Label, Modal, PageLoader, Select, Toggle, useToast } from '../components/ui'
import { PageHeader } from '../App'

interface S { telegram_token_masked: string; telegram_chat_id: string; telegram_enabled: boolean; onec_login: string; onec_password: string; onec_profile_id: number | null; onec_url: string }
interface Rates { rates: Record<string, number | null>; date: string; source: string }

export default function Settings() {
  const toast = useToast()
  const [s, setS] = useState<S | null>(null)
  const [token, setToken] = useState('')
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [rates, setRates] = useState<Rates | null>(null)
  const [busy, setBusy] = useState('')
  const [reset, setReset] = useState(false)
  useEffect(() => {
    api.get<S>('/api/settings').then(setS)
    api.get<Profile[]>('/api/profiles').then(setProfiles)
    api.get<Rates>('/api/rates').then(setRates)
  }, [])

  async function save(part: Partial<S> & { telegram_token?: string }, msg = 'Настройки сохранены') {
    setBusy('save')
    try { setS(await api.put<S>('/api/settings', part)); setToken(''); toast('success', msg) } catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  async function tgTest() {
    setBusy('tg')
    try { if (token) await save({ telegram_token: token }); await api.post('/api/settings/telegram-test'); toast('success', 'Сообщение отправлено в Telegram') } catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  async function refreshRates() {
    setBusy('rates')
    try { setRates(await api.get<Rates>('/api/rates?force=true')); toast('success', 'Курсы обновлены') } catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  async function demoReset() {
    setBusy('reset')
    try { await api.post('/api/demo/reset'); toast('success', 'Тестовый стенд восстановлен'); setReset(false); setTimeout(() => location.assign('/'), 600) } catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  const copy = (t: string) => { navigator.clipboard?.writeText(t); toast('info', 'Скопировано') }

  if (!s) return <PageLoader />
  const onecProfiles = profiles.filter(p => p.source_type === 'commerceml')
  return (
    <>
      <PageHeader title="Настройки" subtitle="Интеграции, уведомления и обслуживание" />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title={<span className="flex items-center gap-2"><Server className="size-4 text-amber-500" />Обмен с 1С (CommerceML)</span>} subtitle="Стандартный обмен «1С → сайт»: 1С сама отправляет каталог, цены и остатки">
          <div className="space-y-4 px-5 pb-5">
            <div>
              <Label hint="Укажите в 1С: Администрирование → Обмен данными → Узлы обмена с сайтом">Адрес сайта для 1С</Label>
              <div className="flex gap-2"><Input readOnly value={s.onec_url} className="font-mono text-xs" /><Button variant="secondary" onClick={() => copy(s.onec_url)}><Copy className="size-4" /></Button></div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div><Label>Логин</Label><Input value={s.onec_login} onChange={e => setS({ ...s, onec_login: e.target.value })} /></div>
              <div><Label>Пароль</Label><Input value={s.onec_password} onChange={e => setS({ ...s, onec_password: e.target.value })} /></div>
            </div>
            <div>
              <Label hint="Его колонки и правила цен применяются к выгрузке. Результат появится в истории как запуск «Обмен с 1С»">Шаблон для обработки выгрузки</Label>
              <Select value={s.onec_profile_id ?? ''} onChange={e => setS({ ...s, onec_profile_id: e.target.value ? +e.target.value : null })}>
                <option value="">— выберите шаблон —</option>
                {(onecProfiles.length ? onecProfiles : profiles).map(p => <option key={p.id} value={p.id}>{p.name}{p.auto_apply ? ' (автоприменение)' : ''}</option>)}
              </Select>
            </div>
            <Button loading={busy === 'save'} onClick={() => save({ onec_login: s.onec_login, onec_password: s.onec_password, onec_profile_id: s.onec_profile_id })}>Сохранить</Button>
          </div>
        </Card>

        <Card title={<span className="flex items-center gap-2"><Bell className="size-4 text-sky-500" />Уведомления в Telegram</span>} subtitle="Отчет о каждом запуске: сколько позиций изменилось, что ждет проверки, ошибки">
          <div className="space-y-4 px-5 pb-5">
            <div>
              <Label hint={s.telegram_token_masked ? `Сохранен: ${s.telegram_token_masked}` : 'Создайте бота у @BotFather и вставьте токен'}>Токен бота</Label>
              <Input type="password" value={token} placeholder={s.telegram_token_masked ? 'оставьте пустым, чтобы не менять' : '123456:ABC…'} onChange={e => setToken(e.target.value)} />
            </div>
            <div><Label hint="Ваш ID или ID группы (узнать: @userinfobot)">chat_id</Label><Input value={s.telegram_chat_id} onChange={e => setS({ ...s, telegram_chat_id: e.target.value })} /></div>
            <Toggle checked={s.telegram_enabled} onChange={v => setS({ ...s, telegram_enabled: v })} label="Отправлять уведомления" />
            <div className="flex gap-2">
              <Button loading={busy === 'save'} onClick={() => save({ telegram_chat_id: s.telegram_chat_id, telegram_enabled: s.telegram_enabled, ...(token ? { telegram_token: token } : {}) })}>Сохранить</Button>
              <Button variant="secondary" icon={<Send className="size-4" />} loading={busy === 'tg'} onClick={tgTest}>Тестовое сообщение</Button>
            </div>
          </div>
        </Card>

        <Card title={<span className="flex items-center gap-2"><Coins className="size-4 text-emerald-500" />Курсы валют</span>} subtitle={rates ? `${rates.source}${rates.date ? `, на ${isoDate(rates.date)}` : ''}` : ''}
          actions={<Button size="sm" variant="secondary" icon={<RefreshCw className="size-3.5" />} loading={busy === 'rates'} onClick={refreshRates}>Обновить</Button>}>
          <div className="grid grid-cols-3 gap-2 px-5 pb-5 sm:grid-cols-5">
            {rates && Object.entries(rates.rates).map(([k, v]) => (
              <div key={k} className="rounded-lg bg-slate-50 p-3"><div className="text-xs text-slate-500">{k}, ₽</div><div className="mt-0.5 text-sm font-semibold tabular">{v ? v.toLocaleString('ru-RU', { maximumFractionDigits: k === 'KZT' ? 4 : 2 }) : '—'}</div></div>
            ))}
          </div>
        </Card>

        <Card title={<span className="flex items-center gap-2"><RotateCcw className="size-4 text-rose-500" />Тестовый стенд</span>} subtitle="Вернуть встроенный магазин к исходному состоянию, чтобы пройти сценарий заново">
          <div className="px-5 pb-5">
            <p className="text-sm text-slate-600">Цены и остатки 1 560 позиций встроенного магазина вернутся к исходным, история запусков пересоздастся. Шаблоны, настройки и подключенные магазины не затрагиваются.</p>
            <Button className="mt-4" variant="danger" onClick={() => setReset(true)}>Сбросить стенд</Button>
          </div>
        </Card>
      </div>
      <Modal open={reset} onClose={() => setReset(false)} title="Сбросить тестовый стенд?"
        footer={<><Button variant="secondary" onClick={() => setReset(false)}>Отмена</Button><Button variant="danger" loading={busy === 'reset'} onClick={demoReset}>Сбросить</Button></>}>
        <p className="text-sm text-slate-600">Действие нельзя отменить.</p>
      </Modal>
    </>
  )
}
