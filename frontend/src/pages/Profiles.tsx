import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CalendarClock, FileSpreadsheet, Layers, Link2, Pencil, Play, Server, Trash2, Zap } from 'lucide-react'
import { api } from '../api'
import { useMeta } from '../context'
import type { Mapping, Profile, Store } from '../types'
import { Badge, Button, Card, Empty, Input, Label, Modal, PageLoader, Select, Toggle, RUN_STATUS_COLOR, useToast } from '../components/ui'
import RulesForm from '../components/RulesForm'
import { PageHeader } from '../App'
import { dtMsk } from '../format'

const FIELDS: (keyof Mapping)[] = ['sku', 'name', 'price', 'purchase_price', 'quantity', 'currency']

function rulesSummary(p: Profile, rounds: Record<string, string> = {}) {
  const r = p.rules
  const parts = [r.price_source === 'purchase' ? `закупка + ${r.markup_percent}%` : 'цена из прайса']
  if (r.currency !== 'RUB') parts.push(`${r.currency} по ${r.rate_mode === 'cbr' ? 'курсу ЦБ' : 'курсу ' + r.manual_rate}`)
  if (r.round_mode !== 'none') parts.push((rounds[r.round_mode] ?? r.round_mode).toLowerCase())
  if (r.min_margin_percent) parts.push(`маржа от ${r.min_margin_percent}%`)
  if (r.max_change_percent) parts.push(`защита ±${r.max_change_percent}%`)
  return parts.join(' · ')
}

export default function Profiles() {
  const meta = useMeta()
  const toast = useToast()
  const nav = useNavigate()
  const [list, setList] = useState<Profile[] | null>(null)
  const [stores, setStores] = useState<Store[]>([])
  const [edit, setEdit] = useState<Profile | null>(null)
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => api.get<Profile[]>('/api/profiles').then(setList), [])
  useEffect(() => { load(); api.get<Store[]>('/api/stores').then(setStores) }, [load])

  async function runNow(p: Profile) {
    try { const r = await api.post<{ run_id: number }>(`/api/profiles/${p.id}/run`); nav(`/runs/${r.run_id}`) } catch (e) { toast('error', (e as Error).message) }
  }
  async function remove(p: Profile) {
    if (!confirm(`Удалить шаблон «${p.name}»?`)) return
    await api.del(`/api/profiles/${p.id}`); toast('success', 'Шаблон удален'); load()
  }
  async function saveEdit() {
    if (!edit) return
    setBusy(true)
    try {
      const { id, ...body } = edit
      await api.put(`/api/profiles/${id}`, { ...body, schedule_cron: body.schedule_cron || null, source_url: body.source_url || null })
      toast('success', 'Шаблон сохранен'); setEdit(null); load()
    } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  if (!list || !meta) return <PageLoader />
  return (
    <>
      <PageHeader title="Шаблоны поставщиков" subtitle="Сопоставление колонок и правила цен для каждого поставщика. Шаблоны по ссылке работают по расписанию" />
      {list.length === 0 && <Card><Empty icon={<Layers className="size-6" />} title="Шаблонов нет" text="Шаблон создается на последнем шаге новой синхронизации" /></Card>}
      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {list.map(p => (
          <Card key={p.id} className="flex flex-col p-5">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-brand-50 p-2.5 text-brand-600">{p.source_type === 'commerceml' ? <Server className="size-5" /> : p.source_url ? <Link2 className="size-5" /> : <FileSpreadsheet className="size-5" />}</div>
              <div className="min-w-0 flex-1">
                <h3 className="font-semibold text-slate-900">{p.name}</h3>
                <p className="text-xs text-slate-500">{p.store_name} · {p.source_type === 'commerceml' ? 'обмен с 1С' : p.source_url ? 'по ссылке' : 'загрузка файла'}</p>
              </div>
              {p.auto_apply && <Badge color="green"><Zap className="size-3" />авто</Badge>}
            </div>
            <div className="mt-4 flex flex-wrap gap-1.5">
              {FIELDS.filter(f => p.mapping[f]).map(f => <Badge key={f} color="gray"><span className="text-slate-400">{meta.field_labels[f]}:</span> {p.mapping[f]}</Badge>)}
            </div>
            <p className="mt-3 text-sm text-slate-600">{rulesSummary(p, meta.round_modes)}</p>
            <div className="mt-3 space-y-1 text-xs text-slate-500">
              {p.schedule_cron && <p className="flex items-center gap-1.5"><CalendarClock className="size-3.5" />Расписание <code className="rounded bg-slate-100 px-1">{p.schedule_cron}</code>, следующий: {dtMsk(p.next_run_at)}</p>}
              {p.last_run && <p>Последний запуск: <Link className="text-brand-700 hover:underline" to={`/runs/${p.last_run.id}`}>#{p.last_run.id}</Link> <Badge color={RUN_STATUS_COLOR[p.last_run.status]}>{meta.run_status[p.last_run.status]}</Badge></p>}
            </div>
            <div className="mt-auto flex gap-2 pt-4">
              {p.source_url
                ? <Button size="sm" icon={<Play className="size-3.5" />} onClick={() => runNow(p)}>Запустить сейчас</Button>
                : <Link to={`/sync/new?profile=${p.id}`}><Button size="sm" icon={<Play className="size-3.5" />}>Загрузить прайс</Button></Link>}
              <Button size="sm" variant="secondary" icon={<Pencil className="size-3.5" />} onClick={() => setEdit(p)}>Изменить</Button>
              <Button size="sm" variant="ghost" className="ml-auto text-rose-600" onClick={() => remove(p)}><Trash2 className="size-4" /></Button>
            </div>
          </Card>
        ))}
      </div>

      <Modal open={!!edit} onClose={() => setEdit(null)} title="Шаблон поставщика" wide
        footer={<><Button variant="secondary" onClick={() => setEdit(null)}>Отмена</Button><Button loading={busy} onClick={saveEdit}>Сохранить</Button></>}>
        {edit && (
          <div className="space-y-5">
            <div className="grid gap-4 md:grid-cols-3">
              <div><Label>Название</Label><Input value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} /></div>
              <div><Label>Магазин</Label><Select value={edit.store_id} onChange={e => setEdit({ ...edit, store_id: +e.target.value })}>{stores.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</Select></div>
              <div><Label>Ссылка на прайс</Label><Input placeholder="https://…" value={edit.source_url ?? ''} onChange={e => setEdit({ ...edit, source_url: e.target.value })} /></div>
              <div><Label hint="Формат cron: минута час день месяц день_недели">Расписание</Label><Input placeholder="0 6 * * *" value={edit.schedule_cron ?? ''} onChange={e => setEdit({ ...edit, schedule_cron: e.target.value })} /></div>
              <div className="md:col-span-2 pt-6"><Toggle checked={edit.auto_apply} onChange={v => setEdit({ ...edit, auto_apply: v })} label="Применять автоматически после планового анализа" hint="Позиции с резким изменением цены все равно ждут подтверждения" /></div>
            </div>
            <div>
              <h4 className="mb-2 text-sm font-semibold text-slate-800">Колонки прайса</h4>
              <div className="grid gap-3 md:grid-cols-3">
                {FIELDS.map(f => <div key={f}><Label>{meta.field_labels[f]}</Label><Input value={edit.mapping[f] ?? ''} placeholder="название колонки" onChange={e => setEdit({ ...edit, mapping: { ...edit.mapping, [f]: e.target.value || null } })} /></div>)}
              </div>
            </div>
            <RulesForm rules={edit.rules} onChange={r => setEdit({ ...edit, rules: r })} />
          </div>
        )}
      </Modal>
    </>
  )
}
