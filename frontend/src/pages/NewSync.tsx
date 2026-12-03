import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, Download, FileSpreadsheet, FileUp, Inbox, Link2, Play, Server, Table2, UploadCloud } from 'lucide-react'
import { api } from '../api'
import { useMeta } from '../context'
import type { Mapping, Profile, Rules, Run, Store, Upload } from '../types'
import { Badge, Button, Card, Input, Label, PageLoader, Select, Toggle, cn, useToast } from '../components/ui'
import RulesForm from '../components/RulesForm'
import { PageHeader } from '../App'
import { num } from '../format'

const FIELDS: (keyof Mapping)[] = ['sku', 'name', 'price', 'purchase_price', 'quantity', 'currency']
const FIELD_HINT: Record<keyof Mapping, string> = {
  sku: 'Ключ сопоставления с сайтом', name: 'Для поиска по названию и новых товаров', price: 'Розничная цена / РРЦ',
  purchase_price: 'Для расчета от закупки и контроля маржи', quantity: 'Числа, «>50», «много», «нет»', currency: 'Если в прайсе разные валюты',
}
const STEPS = ['Источник', 'Колонки', 'Правила и запуск']

interface Sample { name: string; title?: string; description: string }

const CRON_PRESETS = [
  { v: '0 6 * * *', l: 'Каждый день в 06:00' }, { v: '0 6 * * 1-5', l: 'По будням в 06:00' },
  { v: '0 */4 * * *', l: 'Каждые 4 часа' }, { v: '*/30 * * * *', l: 'Каждые 30 минут' },
]

export default function NewSync() {
  const meta = useMeta()
  const toast = useToast()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [step, setStep] = useState(0)
  const [stores, setStores] = useState<Store[]>([])
  const [profiles, setProfiles] = useState<Profile[]>([])
  const [samples, setSamples] = useState<Sample[]>([])
  const [storeId, setStoreId] = useState<number>(0)
  const [profileId, setProfileId] = useState<number>(0)
  const [tab, setTab] = useState<'file' | 'url' | 'demo'>('demo')
  const [url, setUrl] = useState('')
  const [upload, setUpload] = useState<Upload | null>(null)
  const [mapping, setMapping] = useState<Mapping | null>(null)
  const [rules, setRules] = useState<Rules | null>(null)
  const [busy, setBusy] = useState(false)
  const [drag, setDrag] = useState(false)
  const [save, setSave] = useState({ enabled: false, name: '', source_url: '', schedule_cron: '', auto_apply: false })
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.get<Store[]>('/api/stores').then(s => { setStores(s); if (s[0]) setStoreId(id => id || s[0].id) })
    api.get<Profile[]>('/api/profiles').then(p => {
      setProfiles(p)
      const pid = Number(params.get('profile') || 0)
      if (pid) selectProfile(pid, p)
    })
    api.get<Sample[]>('/api/samples').then(setSamples)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => { if (meta && !rules) setRules(meta.default_rules) }, [meta, rules])

  const profile = profiles.find(p => p.id === profileId)

  function selectProfile(id: number, list = profiles) {
    setProfileId(id)
    const p = list.find(x => x.id === id)
    if (p) {
      setStoreId(p.store_id)
      setRules(p.rules)
      if (p.source_url) { setUrl(p.source_url); setTab('url') }
    } else if (meta) setRules(meta.default_rules)
  }

  const applyUpload = useCallback((u: Upload, prof?: Profile) => {
    setUpload(u)
    const p = prof ?? profile
    const fits = p && Object.values(p.mapping).filter(Boolean).every(h => u.headers.some(x => x.toLowerCase() === String(h).toLowerCase()))
    setMapping(fits && p ? p.mapping : u.suggested_mapping)
    if (p && !fits) toast('info', `Колонки файла отличаются от шаблона «${p.name}»: сопоставление подобрано автоматически`)
    setStep(1)
  }, [profile, toast])

  async function doUpload(files: FileList | File[]) {
    if (!files.length) return
    const fd = new FormData()
    Array.from(files).forEach(f => fd.append('files', f))
    setBusy(true)
    try { applyUpload(await api.post<Upload>('/api/uploads', fd)) } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  async function doUrl() {
    setBusy(true)
    try { applyUpload(await api.post<Upload>('/api/uploads/url', { url })) } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  async function pickSample(name: string) {
    setBusy(true)
    try {
      const u = await api.post<Upload>(`/api/samples/${name}/use`)
      const match = profiles.find(p => (name.includes('technosnab') && p.name.includes('ТехноСнаб')) || (name.includes('usd') && p.name.includes('USD')) || ((name.endsWith('.xml') || name.endsWith('.zip')) && p.source_type === 'commerceml'))
      if (match) { setProfileId(match.id); setStoreId(match.store_id); setRules(match.rules) }
      applyUpload(u, match)
    } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  async function reparse(body: { sheet?: string; header_row?: number }) {
    if (!upload) return
    try {
      const u = await api.post<Upload>(`/api/uploads/${upload.token}/parse`, body)
      setUpload(u); setMapping(u.suggested_mapping)
    } catch (e) { toast('error', (e as Error).message) }
  }

  async function start() {
    if (!upload || !mapping || !rules) return
    setBusy(true)
    try {
      const run = await api.post<Run>('/api/runs', {
        store_id: storeId, token: upload.token, mapping, rules, profile_id: save.enabled ? null : profileId || null,
        save_profile: save.enabled ? { name: save.name || upload.filename, source_url: save.source_url || null, schedule_cron: save.schedule_cron || null, auto_apply: save.auto_apply } : null,
      })
      nav(`/runs/${run.id}`)
    } catch (e) { toast('error', (e as Error).message); setBusy(false) }
  }

  const colIndex = useMemo(() => {
    const m: Record<number, keyof Mapping> = {}
    if (upload && mapping) FIELDS.forEach(f => { const i = upload.headers.findIndex(h => h === mapping[f]); if (i >= 0) m[i] = f })
    return m
  }, [upload, mapping])
  const mappingOk = !!mapping && (!!mapping.sku || !!mapping.name) && (!!mapping.price || !!mapping.purchase_price || (rules ? !rules.update_price : false))

  if (!meta || !rules) return <PageLoader />

  return (
    <>
      <PageHeader title="Новая синхронизация" subtitle="Загрузите прайс, проверьте колонки и правила: изменения на сайт попадут только после вашего подтверждения" />
      <div className="no-scrollbar mb-5 flex items-center gap-1.5 overflow-x-auto sm:mb-6 sm:gap-2">
        {STEPS.map((s, i) => (
          <div key={s} className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button disabled={i > step || (i > 0 && !upload)} onClick={() => setStep(i)}
              className={cn('flex items-center gap-2 rounded-full py-1.5 pl-1.5 pr-1.5 text-sm font-medium transition sm:pr-4', i === step && 'pr-4',
                i === step ? 'bg-brand-600 text-white shadow' : i < step ? 'bg-brand-50 text-brand-700' : 'bg-white text-slate-400 ring-1 ring-slate-200')}>
              <span className={cn('flex size-6 items-center justify-center rounded-full text-xs', i === step ? 'bg-white/20' : i < step ? 'bg-brand-600 text-white' : 'bg-slate-100')}>
                {i < step ? <Check className="size-3.5" /> : i + 1}
              </span><span className={cn(i !== step && 'hidden sm:inline')}>{s}</span>
            </button>
            {i < STEPS.length - 1 && <div className="h-px w-4 bg-slate-300 sm:w-8" />}
          </div>
        ))}
      </div>

      {step === 0 && (
        <div className="grid gap-5 sm:gap-6 xl:grid-cols-3">
          <Card className="min-w-0 p-4 sm:p-5 xl:col-span-2">
            <div className="no-scrollbar mb-4 flex max-w-full overflow-x-auto rounded-lg bg-slate-100 p-1 sm:inline-flex">
              {([['demo', 'Входящие', Inbox], ['file', 'Файл', FileUp], ['url', 'Ссылка / Google Таблица', Link2]] as const).map(([k, l, I]) => (
                <button key={k} onClick={() => setTab(k)} className={cn('flex shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition sm:px-3.5', tab === k ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700')}>
                  <I className="size-4" />{l}
                </button>
              ))}
            </div>
            {tab === 'file' && (
              <div onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
                onDrop={e => { e.preventDefault(); setDrag(false); doUpload(e.dataTransfer.files) }} onClick={() => fileRef.current?.click()}
                className={cn('flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-10 text-center transition sm:px-6 sm:py-14',
                  drag ? 'border-brand-500 bg-brand-50' : 'border-slate-300 hover:border-brand-400 hover:bg-slate-50')}>
                <div className="rounded-2xl bg-brand-50 p-4 text-brand-600"><UploadCloud className="size-8" /></div>
                <p className="mt-4 font-medium text-slate-800">{busy ? 'Читаю файл…' : 'Перетащите прайс сюда или нажмите для выбора'}</p>
                <p className="mt-1 text-sm text-slate-500">XLSX, XLS, CSV (любая кодировка и разделитель), выгрузка 1С: import.xml + offers.xml или ZIP. До 50 МБ</p>
                <input ref={fileRef} type="file" multiple hidden accept=".xlsx,.xls,.xlsm,.csv,.txt,.xml,.zip" onChange={e => e.target.files && doUpload(e.target.files)} />
              </div>
            )}
            {tab === 'url' && (
              <div className="space-y-3">
                <Label hint="Прямая ссылка на файл поставщика или Google Таблица с доступом «Все, у кого есть ссылка»">Ссылка на прайс</Label>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Input placeholder="https://docs.google.com/spreadsheets/d/… или https://supplier.ru/price.xlsx" value={url} onChange={e => setUrl(e.target.value)} />
                  <Button onClick={doUrl} loading={busy} disabled={!url}>Загрузить</Button>
                </div>
                <p className="text-xs text-slate-500">Шаблон с такой ссылкой можно поставить на расписание: прайс будет скачиваться и сверяться автоматически.</p>
              </div>
            )}
            {tab === 'demo' && (
              <div>
              <p className="mb-3 text-xs text-slate-500">Файлы от поставщиков, полученные за последние дни. Нажмите «Загрузить», чтобы сверить прайс с сайтом.</p>
              <div className="grid gap-3 md:grid-cols-2">
                {samples.filter(s => s.name !== 'import.xml').map(s => {
                  const is1c = s.name.endsWith('.xml') || s.name.endsWith('.zip')
                  return (
                    <div key={s.name} className="flex min-w-0 flex-col rounded-xl border border-slate-200 p-3.5 transition hover:border-brand-300 hover:shadow-sm sm:p-4">
                      <div className="flex items-start gap-3">
                        <div className={cn('rounded-lg p-2', is1c ? 'bg-amber-50 text-amber-600' : 'bg-emerald-50 text-emerald-600')}>{is1c ? <Server className="size-5" /> : <FileSpreadsheet className="size-5" />}</div>
                        <div className="min-w-0">
                          <div className="break-words text-sm font-semibold leading-snug text-slate-800" title={s.title}>{(s.title ?? s.name).replace(/([_.])/g, '$1\u200b')}</div>
                          <div className="text-xs text-slate-500">{s.description}</div>
                        </div>
                      </div>
                      <div className="mt-3 flex gap-2">
                        <Button size="sm" onClick={() => pickSample(s.name)} loading={busy}>Загрузить</Button>
                        <a href={api.download(`/api/samples/${s.name}`)}><Button size="sm" variant="ghost" icon={<Download className="size-3.5" />}>Скачать</Button></a>
                      </div>
                    </div>
                  )
                })}
              </div>
              </div>
            )}
          </Card>
          <Card className="min-w-0 p-4 sm:p-5" title={undefined}>
            <h3 className="font-semibold text-slate-900">Куда загружаем</h3>
            <div className="mt-4 space-y-4">
              <div>
                <Label>Магазин</Label>
                <Select value={storeId} onChange={e => setStoreId(+e.target.value)}>
                  {stores.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                </Select>
              </div>
              <div>
                <Label hint="Подставит сопоставление колонок и правила цен">Шаблон поставщика</Label>
                <Select value={profileId} onChange={e => selectProfile(+e.target.value)}>
                  <option value={0}>Без шаблона (настрою вручную)</option>
                  {profiles.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                </Select>
              </div>
              <ul className="space-y-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                <li>• Шапка прайса и строки-разделы пропускаются автоматически</li>
                <li>• Артикулы нормализуются: регистр, пробелы, кириллица вместо латиницы</li>
                <li>• Ничего не меняется на сайте до кнопки «Применить»</li>
              </ul>
            </div>
          </Card>
        </div>
      )}

      {step === 1 && upload && mapping && (
        <div className="space-y-6">
          <Card className="p-4 sm:p-5">
            <div className="flex flex-wrap items-center gap-3">
              <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600"><FileSpreadsheet className="size-5" /></div>
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold text-slate-900">{upload.filename}</div>
                <div className="text-xs text-slate-500">{upload.kind === 'commerceml' ? 'Выгрузка 1С (CommerceML)' : `Лист «${upload.sheet}»`} · {num(upload.total_rows)} строк данных · заголовки в строке {upload.header_row + 1}</div>
              </div>
              {upload.sheets.length > 1 && (
                <div className="w-full sm:w-48"><Select value={upload.sheet} onChange={e => reparse({ sheet: e.target.value })}>{upload.sheets.map(s => <option key={s}>{s}</option>)}</Select></div>
              )}
              {upload.kind === 'table' && (
                <div className="flex items-center gap-2 whitespace-nowrap text-sm text-slate-600">
                  Строка заголовков
                  <div className="w-20"><Input type="number" min={1} value={upload.header_row + 1} onChange={e => +e.target.value > 0 && reparse({ header_row: +e.target.value - 1 })} /></div>
                </div>
              )}
            </div>
          </Card>
          <div className="grid gap-5 sm:gap-6 xl:grid-cols-5">
            <Card className="min-w-0 xl:col-span-2" title="Сопоставление колонок" subtitle="Подобрано автоматически по названиям колонок">
              <div className="space-y-3 px-4 pb-5 sm:px-5">
                {FIELDS.map(f => {
                  const idx = upload.headers.findIndex(h => h === mapping[f])
                  const ex = idx >= 0 ? upload.sample.slice(0, 3).map(r => r[idx]).filter(Boolean).join(' · ') : ''
                  return (
                    <div key={f}>
                      <div className="mb-1">
                        <span className="text-sm font-medium text-slate-700">{meta.field_labels[f]}{(f === 'sku' || f === 'price') && <span className="text-rose-500"> *</span>}</span>
                        <span className="ml-2 text-[11px] text-slate-400">{FIELD_HINT[f]}</span>
                      </div>
                      <Select value={mapping[f] ?? ''} onChange={e => setMapping({ ...mapping, [f]: e.target.value || null })}
                        className={mapping[f] ? 'border-brand-300 bg-brand-50/40' : ''}>
                        <option value="">— не использовать —</option>
                        {upload.headers.map(h => <option key={h} value={h}>{h}</option>)}
                      </Select>
                      {ex && <div className="mt-1 truncate text-xs text-slate-500">Пример: {ex}</div>}
                    </div>
                  )
                })}
                {!mappingOk && <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">Выберите колонку с артикулом (или наименованием) и с ценой</p>}
              </div>
            </Card>
            <Card className="min-w-0 overflow-hidden xl:col-span-3" title={<span className="flex items-center gap-2"><Table2 className="size-4 text-slate-400" />Предпросмотр данных</span>} subtitle="Первые строки после заголовка">
              <div className="max-h-[420px] overflow-auto sm:max-h-[560px]">
                <table className="w-full text-xs">
                  <thead className="sticky top-0 bg-slate-50">
                    <tr>{upload.headers.map((h, i) => (
                      <th key={i} className={cn('border-b border-slate-200 px-3 py-2 text-left font-medium whitespace-nowrap', colIndex[i] ? 'bg-brand-50 text-brand-800' : 'text-slate-500')}>
                        {h}{colIndex[i] && <div className="mt-0.5"><Badge color="teal">{meta.field_labels[colIndex[i]]}</Badge></div>}
                      </th>))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {upload.sample.map((r, ri) => (
                      <tr key={ri}>{upload.headers.map((_, i) => <td key={i} className={cn('max-w-[260px] truncate px-3 py-1.5', colIndex[i] ? 'text-slate-900' : 'text-slate-400')}>{r[i] ?? ''}</td>)}</tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-between">
            <Button variant="secondary" icon={<ArrowLeft className="size-4" />} onClick={() => setStep(0)}>Назад</Button>
            <Button className="w-full sm:w-auto" disabled={!mappingOk} onClick={() => setStep(2)}>Далее: правила <ArrowRight className="size-4" /></Button>
          </div>
        </div>
      )}

      {step === 2 && upload && mapping && (
        <div className="space-y-6">
          <RulesForm rules={rules} onChange={setRules} hasPurchase={!!mapping.purchase_price} hasQty={!!mapping.quantity} />
          <Card className="p-4 sm:p-5">
            <Toggle checked={save.enabled} onChange={v => setSave({ ...save, enabled: v, name: save.name || upload.filename })}
              label="Сохранить как шаблон поставщика" hint="В следующий раз колонки и правила подставятся сами. Шаблон по ссылке можно запускать по расписанию" />
            {save.enabled && (
              <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                <div><Label>Название шаблона</Label><Input value={save.name} onChange={e => setSave({ ...save, name: e.target.value })} /></div>
                <div><Label>Ссылка на прайс (необязательно)</Label><Input placeholder="https://…" value={save.source_url} onChange={e => setSave({ ...save, source_url: e.target.value })} /></div>
                <div>
                  <Label>Расписание</Label>
                  <Select value={save.schedule_cron} disabled={!save.source_url} onChange={e => setSave({ ...save, schedule_cron: e.target.value })}>
                    <option value="">Без расписания</option>
                    {CRON_PRESETS.map(c => <option key={c.v} value={c.v}>{c.l}</option>)}
                  </Select>
                </div>
                <div className="md:pt-6"><Toggle checked={save.auto_apply} onChange={v => setSave({ ...save, auto_apply: v })} label="Применять автоматически" hint="Резкие изменения все равно ждут подтверждения" /></div>
              </div>
            )}
          </Card>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-between">
            <Button variant="secondary" icon={<ArrowLeft className="size-4" />} onClick={() => setStep(1)}>Назад</Button>
            <Button size="lg" className="w-full sm:w-auto" onClick={start} loading={busy} icon={<Play className="size-4" />}>Проанализировать прайс</Button>
          </div>
        </div>
      )}
    </>
  )
}
