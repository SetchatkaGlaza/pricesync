import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowDownRight, ArrowLeft, ArrowRight, ArrowUpRight, Boxes, CheckCircle2, ChevronLeft, ChevronRight, Download, FileQuestion, Loader2, PackageX, RotateCcw, Search, Send, Sparkles, XCircle } from 'lucide-react'
import { api } from '../api'
import { usePoll } from '../context'
import type { Run, RunItem } from '../types'
import { Badge, Button, Card, ITEM_STATUS_COLOR, Input, Modal, PageLoader, Progress, RUN_STATUS_COLOR, Stat, cn, useToast } from '../components/ui'
import { dt, money, num, pct, plural } from '../format'

const TABS: { key: string; label: string; countKeys: string[] }[] = [
  { key: 'actionable', label: 'К изменению', countKeys: ['changed', 'warning', 'suggested'] },
  { key: 'warning', label: 'Резкие изменения', countKeys: ['warning'] },
  { key: 'suggested', label: 'По названию', countKeys: ['suggested'] },
  { key: 'new', label: 'Нет на сайте', countKeys: ['new'] },
  { key: 'missing', label: 'Нет в прайсе', countKeys: ['missing'] },
  { key: 'unchanged', label: 'Без изменений', countKeys: ['unchanged'] },
  { key: 'invalid', label: 'Ошибки', countKeys: ['invalid'] },
]
const BULK: Record<string, string> = { warning: 'резкие изменения', suggested: 'совпадения по названию', new: 'новые товары', missing: 'обнуление остатков' }

interface ItemsResp { total: number; page: number; per_page: number; counts: Record<string, number>; items: RunItem[] }

function PriceCell({ it }: { it: RunItem }) {
  if (it.new_price === null && it.old_price === null) return <span className="text-slate-300">—</span>
  const changed = it.old_price !== null && it.new_price !== null && Math.abs(it.new_price - it.old_price) > 0.004
  if (!changed) return <span className="tabular text-slate-600">{money(it.new_price ?? it.old_price)}</span>
  const up = (it.new_price ?? 0) > (it.old_price ?? 0)
  return (
    <div className="tabular">
      <div className="flex items-center gap-1.5 whitespace-nowrap">
        <span className="text-slate-400 line-through">{money(it.old_price)}</span>
        <ArrowRight className="size-3 text-slate-300" />
        <span className="font-semibold text-slate-900">{money(it.new_price)}</span>
      </div>
      <span className={cn('inline-flex items-center text-xs font-medium', up ? 'text-rose-600' : 'text-emerald-600')}>
        {up ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}{pct(it.delta_percent)}
      </span>
    </div>
  )
}

function StockCell({ it }: { it: RunItem }) {
  if (it.new_stock === null || it.new_stock === it.old_stock) return <span className="tabular text-slate-500">{it.old_stock ?? (it.new_stock ?? '—')}</span>
  return <span className="whitespace-nowrap tabular"><span className="text-slate-400">{it.old_stock ?? '—'}</span> <ArrowRight className="inline size-3 text-slate-300" /> <b className={it.new_stock === 0 ? 'text-rose-600' : 'text-slate-900'}>{it.new_stock}</b></span>
}

export default function RunDetail() {
  const { id } = useParams()
  const toast = useToast()
  const [run, setRun] = useState<Run | null>(null)
  const [items, setItems] = useState<ItemsResp | null>(null)
  const [tab, setTab] = useState('actionable')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState('row')
  const [confirm, setConfirm] = useState<'apply' | 'rollback' | null>(null)
  const [busy, setBusy] = useState(false)

  const loadRun = useCallback(() => api.get<Run>(`/api/runs/${id}`).then(setRun), [id])
  const loadItems = useCallback(() => {
    api.get<ItemsResp>(`/api/runs/${id}/items?status=${tab}&q=${encodeURIComponent(q)}&page=${page}&per_page=50&sort=${sort}`).then(setItems)
  }, [id, tab, q, page, sort])

  useEffect(() => { loadRun() }, [loadRun])
  const working = !!run && ['analyzing', 'applying', 'rolling_back'].includes(run.status)
  usePoll(loadRun, 700, working)
  useEffect(() => { if (run && !['analyzing'].includes(run.status)) loadItems() }, [run?.status, run?.progress, loadItems]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setPage(1) }, [tab, q, sort])

  const prevRef = useRef<string | null>(null)
  useEffect(() => {
    if (!run) return
    const prev = prevRef.current
    if (prev === 'applying' && run.status.startsWith('applied')) toast(run.status === 'applied' ? 'success' : 'error', run.status === 'applied' ? `Готово: обновлено ${run.stats.applied} поз.` : `Применено с ошибками: ${run.stats.apply_errors}`)
    if (prev === 'rolling_back' && run.status === 'rolled_back') toast('success', 'Изменения откачены, цены и остатки возвращены')
    prevRef.current = run.status
  }, [run]) // eslint-disable-line react-hooks/exhaustive-deps

  async function toggle(it: RunItem) {
    try {
      const r = await api.patch<{ selected: boolean; stats: Run['stats'] }>(`/api/runs/${id}/items/${it.id}`, { selected: !it.selected })
      setItems(s => s && { ...s, items: s.items.map(x => x.id === it.id ? { ...x, selected: r.selected } : x) })
      setRun(r0 => r0 && { ...r0, stats: r.stats })
    } catch (e) { toast('error', (e as Error).message) }
  }
  async function bulk(selected: boolean) {
    try {
      const r = await api.post<{ stats: Run['stats'] }>(`/api/runs/${id}/select`, { status: tab, selected })
      setRun(r0 => r0 && { ...r0, stats: r.stats }); loadItems()
    } catch (e) { toast('error', (e as Error).message) }
  }
  async function act(kind: 'apply' | 'rollback') {
    setBusy(true)
    try { setRun(await api.post<Run>(`/api/runs/${id}/${kind}`)); setConfirm(null) } catch (e) { toast('error', (e as Error).message) } finally { setBusy(false) }
  }

  if (!run) return <PageLoader />
  const s = run.stats
  const preview = run.status === 'preview'
  const done = ['applied', 'applied_with_errors', 'rolled_back'].includes(run.status)

  if (run.status === 'analyzing') return (
    <Card className="mx-auto mt-10 max-w-lg p-10 text-center">
      <Loader2 className="mx-auto size-10 animate-spin text-brand-600" />
      <h2 className="mt-4 text-lg font-semibold">Анализирую прайс…</h2>
      <p className="mt-1 text-sm text-slate-500">Обновляю каталог магазина, нормализую артикулы, сопоставляю позиции и считаю цены</p>
    </Card>
  )
  if (run.status === 'failed' && !s.total_rows) return (
    <Card className="mx-auto mt-10 max-w-lg p-10 text-center">
      <XCircle className="mx-auto size-10 text-rose-500" />
      <h2 className="mt-4 text-lg font-semibold">Анализ не удался</h2>
      <p className="mt-2 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{run.error}</p>
      <Link to="/sync/new"><Button className="mt-5" variant="secondary">Попробовать снова</Button></Link>
    </Card>
  )

  const count = (keys: string[]) => keys.reduce((a, k) => a + (items?.counts[k] ?? (s as Record<string, number>)[k] ?? 0), 0)
  const pages = items ? Math.max(1, Math.ceil(items.total / items.per_page)) : 1

  return (
    <>
      <div className="mb-5 flex flex-col gap-4 sm:mb-6 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0">
          <Link to="/runs" className="mb-2 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"><ArrowLeft className="size-4" />История</Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">Запуск #{run.id}</h1>
            <Badge color={RUN_STATUS_COLOR[run.status]}>{run.status_label}</Badge>
            {run.trigger !== 'manual' && <Badge color="blue">{run.trigger === '1c' ? 'Обмен с 1С' : 'По расписанию'}</Badge>}
          </div>
          <p className="mt-1 break-words text-sm text-slate-500">{run.profile_name ? `${run.profile_name} · ` : ''}{run.source_name} → <b className="font-medium text-slate-700">{run.store_name}</b> · {dt(run.created_at)}
            {run.duration_ms ? ` · анализ ${(run.duration_ms / 1000).toFixed(1)} с` : ''}</p>
        </div>
        <div className="grid shrink-0 grid-cols-1 gap-2 sm:flex sm:flex-wrap xl:flex-nowrap [&>a>button]:w-full [&>button]:w-full sm:[&>a>button]:w-auto sm:[&>button]:w-auto">
          {!preview && !working && <a href={api.download(`/api/runs/${run.id}/report`)}><Button variant="secondary" icon={<Download className="size-4" />}>Отчет Excel</Button></a>}
          {preview && <a href={api.download(`/api/runs/${run.id}/report`)}><Button variant="secondary" icon={<Download className="size-4" />}>Предпросмотр в Excel</Button></a>}
          {['applied', 'applied_with_errors'].includes(run.status) && <Button variant="secondary" icon={<RotateCcw className="size-4" />} onClick={() => setConfirm('rollback')}>Откатить</Button>}
          {preview && <Button variant="success" size="lg" icon={<Send className="size-4" />} disabled={!s.selected} onClick={() => setConfirm('apply')}>Применить {num(s.selected)} {plural(s.selected ?? 0, ['изменение', 'изменения', 'изменений'])}</Button>}
        </div>
      </div>

      {working && (
        <Card className="mb-6 p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-medium text-slate-700"><Loader2 className="size-4 animate-spin text-brand-600" />
            {run.status === 'applying' ? 'Записываю изменения на сайт пакетами по 100 позиций…' : 'Возвращаю прежние цены и остатки…'}</div>
          <Progress value={run.progress} max={run.total_to_apply} />
        </Card>
      )}
      {done && (
        <div className={cn('mb-6 flex items-start gap-3 rounded-xl border p-4', run.status === 'applied' ? 'border-emerald-200 bg-emerald-50' : run.status === 'rolled_back' ? 'border-slate-200 bg-slate-50' : 'border-amber-200 bg-amber-50')}>
          {run.status === 'rolled_back' ? <RotateCcw className="size-5 text-slate-500" /> : run.status === 'applied' ? <CheckCircle2 className="size-5 text-emerald-600" /> : <AlertTriangle className="size-5 text-amber-600" />}
          <div className="text-sm">
            <p className="font-medium text-slate-800">
              {run.status === 'rolled_back' ? `Откачено ${dt(run.rolled_back_at)}: сайт возвращен к состоянию до запуска` : `Применено ${num(s.applied)} поз. за ${((s.apply_ms ?? 0) / 1000).toFixed(1)} с${s.apply_errors ? `, ошибок: ${s.apply_errors}` : ', без ошибок'}`}
            </p>
            {run.error && <p className="mt-1 text-amber-800">{run.error}</p>}
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 2xl:grid-cols-6">
        <Stat label="Строк в прайсе" value={num(s.total_rows)} hint={`сопоставлено: ${num(s.matched)}`} icon={<Boxes className="size-4" />} />
        <Stat label="Цена выросла" value={num(s.price_up)} hint={`средний сдвиг цен ${pct(s.avg_change_percent)}`} icon={<ArrowUpRight className="size-4" />} tone="rose" />
        <Stat label="Цена снизилась" value={num(s.price_down)} hint={`меняется только остаток: ${num(Math.max(0, (s.changed ?? 0) - (s.price_up ?? 0) - (s.price_down ?? 0)))}`} icon={<ArrowDownRight className="size-4" />} tone="emerald" />
        <Stat label="Остатки" value={num(s.stock_changed)} hint="позиций с новым остатком" icon={<PackageX className="size-4" />} tone="sky" />
        <Stat label="На проверку" value={num((s.warning ?? 0) + (s.suggested ?? 0))} hint={`резких: ${s.warning ?? 0}, по названию: ${s.suggested ?? 0}`} icon={<AlertTriangle className="size-4" />} tone="amber" />
        <Stat label="Нет на сайте" value={num(s.new)} hint={`ошибок в строках: ${s.invalid ?? 0}`} icon={<FileQuestion className="size-4" />} tone="violet" />
      </div>
      {Object.keys(run.rate_info).length > 0 && (
        <p className="mt-3 text-xs text-slate-500">Курсы: {Object.entries(run.rate_info).map(([k, v]) => `${k} = ${v.rate} ₽ (${v.source}${v.date ? `, ${v.date}` : ''})`).join('; ')}</p>
      )}

      <Card className="mt-5 overflow-hidden sm:mt-6">
        <div className="flex flex-col gap-3 border-b border-slate-100 px-3 pt-3 sm:px-4 2xl:flex-row 2xl:items-center 2xl:justify-between">
          <div className="no-scrollbar -mb-px flex min-w-0 gap-1 overflow-x-auto">
            {TABS.map(t => (
              <button key={t.key} onClick={() => setTab(t.key)}
                className={cn('flex items-center gap-2 whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium transition', tab === t.key ? 'border-brand-600 text-brand-700' : 'border-transparent text-slate-500 hover:text-slate-700')}>
                {t.label}<span className={cn('rounded-full px-1.5 py-0.5 text-[11px] tabular', tab === t.key ? 'bg-brand-100 text-brand-800' : 'bg-slate-100 text-slate-600')}>{num(count(t.countKeys))}</span>
              </button>
            ))}
          </div>
          <div className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-center 2xl:pb-0">
            <div className="relative sm:w-64"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><Input className="h-9 w-full pl-9" placeholder="Артикул или название" value={q} onChange={e => setQ(e.target.value)} /></div>
            <select className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm" value={sort} onChange={e => setSort(e.target.value)}>
              <option value="row">По строке прайса</option><option value="-delta">Сильнее подорожали</option><option value="delta">Сильнее подешевели</option><option value="-new_price">Дороже</option><option value="sku">По артикулу</option>
            </select>
          </div>
        </div>
        {preview && BULK[tab] && (
          <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 bg-amber-50/50 px-3 py-2.5 text-sm sm:px-4">
            <Sparkles className="size-4 text-amber-500" />
            <span className="min-w-0 flex-1 text-slate-700">{tab === 'warning' ? 'Эти позиции не применяются автоматически: проверьте, нет ли опечатки в прайсе.' : tab === 'suggested' ? 'Товары найдены по похожему названию. Отметьте верные совпадения.' : tab === 'new' ? 'Можно создать эти товары на сайте как черновики.' : 'Товары есть на сайте, но отсутствуют в прайсе.'}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={() => bulk(true)}>Отметить все {BULK[tab]}</Button>
              <Button size="sm" variant="ghost" onClick={() => bulk(false)}>Снять</Button>
            </div>
          </div>
        )}
        <ul className="divide-y divide-slate-100 lg:hidden">
          {items?.items.map(it => (
            <li key={it.id} className={cn('flex gap-3 px-3 py-3', it.selected && preview && 'bg-brand-50/30')}>
              {preview && <div className="w-5 shrink-0 pt-0.5">{it.selectable && <input type="checkbox" checked={it.selected} onChange={() => toggle(it)} className="size-5 rounded accent-teal-600" />}</div>}
              <div className="min-w-0 flex-1">
                <div className="line-clamp-2 text-sm text-slate-800">{(it.status === 'suggested' ? it.name : it.site_name || it.name) || '—'}</div>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-slate-400"><span className="font-mono text-slate-600">{it.sku || 'без артикула'}</span>{it.row_no ? <span>строка {it.row_no}</span> : <span>только на сайте</span>}</div>
                {it.message && <div className={cn('mt-1 text-xs', it.status === 'invalid' ? 'text-rose-600' : it.status === 'warning' ? 'text-amber-700' : 'text-slate-500')}>{it.message}</div>}
                {it.apply_error && <div className="mt-1 text-xs text-rose-600">Ошибка: {it.apply_error}</div>}
                <div className="mt-2 flex flex-wrap items-end justify-between gap-2">
                  <PriceCell it={it} />
                  <div className="text-right text-xs text-slate-500">остаток <StockCell it={it} /></div>
                </div>
                <div className="mt-2">
                  {it.applied && !it.rolled_back
                    ? <Badge color="green"><CheckCircle2 className="size-3" />{it.status === 'new' ? 'Создан черновик' : 'Обновлено на сайте'}</Badge>
                    : <Badge color={ITEM_STATUS_COLOR[it.status]}>{it.status_label}</Badge>}
                  {it.rolled_back && <span className="ml-2 text-[11px] text-slate-500">откачено</span>}
                </div>
              </div>
            </li>
          ))}
        </ul>
        <div className="hidden overflow-x-auto lg:block">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50/70 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
                {preview && <th className="w-10 px-4 py-2.5"></th>}
                <th className="px-3 py-2.5">Артикул</th><th className="w-full px-3 py-2.5">Товар</th>
                <th className="px-3 py-2.5">Цена</th><th className="px-3 py-2.5">Остаток</th><th className="px-3 py-2.5">Статус</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items?.items.map(it => (
                <tr key={it.id} className={cn('transition-colors', it.selected && preview ? 'bg-brand-50/30' : 'hover:bg-slate-50/70')}>
                  {preview && <td className="px-4 py-2.5">
                    {it.selectable && <input type="checkbox" checked={it.selected} onChange={() => toggle(it)} className="size-4 cursor-pointer rounded accent-teal-600" />}
                  </td>}
                  <td className="whitespace-nowrap px-3 py-2.5">
                    <div className="font-mono text-xs text-slate-700">{it.sku || <span className="text-slate-300">нет</span>}</div>
                    <div className="text-[11px] text-slate-400 tabular">{it.row_no ? `строка ${it.row_no}` : 'только на сайте'}</div>
                  </td>
                  <td className="max-w-0 px-3 py-2.5">
                    <div className="truncate text-slate-800" title={it.name}>{(it.status === 'suggested' ? it.name : it.site_name || it.name) || '—'}</div>
                    {it.message && <div className={cn('line-clamp-2 text-xs', it.status === 'invalid' ? 'text-rose-600' : it.status === 'warning' ? 'text-amber-700' : 'text-slate-500')} title={it.message}>{it.message}</div>}
                    {it.apply_error && <div className="truncate text-xs text-rose-600">Ошибка: {it.apply_error}</div>}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5"><PriceCell it={it} /></td>
                  <td className="px-3 py-2.5"><StockCell it={it} /></td>
                  <td className="px-3 py-2.5">
                    <div className="flex flex-col items-start gap-1">
                      {it.applied && !it.rolled_back
                        ? <Badge color="green"><CheckCircle2 className="size-3" />{it.status === 'new' ? 'Создан черновик' : 'Обновлено на сайте'}</Badge>
                        : <Badge color={ITEM_STATUS_COLOR[it.status]}>{it.status_label}</Badge>}
                      {it.rolled_back && <span className="flex items-center gap-1 text-[11px] text-slate-500"><RotateCcw className="size-3" />откачено</span>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {items && items.items.length === 0 && <p className="py-12 text-center text-sm text-slate-500">В этой категории позиций нет</p>}
        {items && items.total > items.per_page && (
          <div className="flex items-center justify-between gap-2 border-t border-slate-100 px-3 py-3 text-sm text-slate-500 sm:px-4">
            <span>{num((page - 1) * items.per_page + 1)}–{num(Math.min(page * items.per_page, items.total))} из {num(items.total)}</span>
            <div className="flex gap-1">
              <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ChevronLeft className="size-4" /></Button>
              <span className="px-3 py-1.5 tabular">{page} / {pages}</span>
              <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage(p => p + 1)}><ChevronRight className="size-4" /></Button>
            </div>
          </div>
        )}
      </Card>

      <Modal open={confirm === 'apply'} onClose={() => setConfirm(null)} title="Применить изменения на сайте?"
        footer={<><Button variant="secondary" onClick={() => setConfirm(null)}>Отмена</Button><Button variant="success" loading={busy} onClick={() => act('apply')}>Применить</Button></>}>
        <p className="text-sm text-slate-600">В магазин <b>{run.store_name}</b> будет записано <b>{num(s.selected)}</b> {plural(s.selected ?? 0, ['позиция', 'позиции', 'позиций'])}. Перед записью PriceSync сохраняет снимок прежних значений: любой запуск можно откатить в один клик.</p>
      </Modal>
      <Modal open={confirm === 'rollback'} onClose={() => setConfirm(null)} title="Откатить запуск?"
        footer={<><Button variant="secondary" onClick={() => setConfirm(null)}>Отмена</Button><Button variant="danger" loading={busy} onClick={() => act('rollback')}>Откатить</Button></>}>
        <p className="text-sm text-slate-600">Цены и остатки {num(s.applied)} позиций вернутся к значениям до запуска. Созданные черновики товаров будут удалены.</p>
      </Modal>
    </>
  )
}
