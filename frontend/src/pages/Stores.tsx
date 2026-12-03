import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, ChevronLeft, ChevronRight, Database, Globe, Pencil, Plug, Plus, RefreshCw, Search, Store as StoreIcon, Trash2, XCircle } from 'lucide-react'
import { api } from '../api'
import { useMeta } from '../context'
import type { Store } from '../types'
import { Badge, Button, Card, Input, Label, Modal, PageLoader, Select, Toggle, cn, useToast } from '../components/ui'
import { PageHeader } from '../App'
import { ago, money, num } from '../format'

interface Product { id: number; external_id: string; parent_id: string | null; kind: string; sku: string; name: string; price: number | null; stock: number | null; status: string }
type Form = { id?: number; name: string; type: 'woocommerce' | 'opencart' | 'demo'; config: Record<string, string | boolean> }
const EMPTY: Form = { name: '', type: 'woocommerce', config: { url: '', consumer_key: '', consumer_secret: '', verify_ssl: true } }

function ProductsModal({ store, onClose }: { store: Store; onClose: () => void }) {
  const [q, setQ] = useState('')
  const [zero, setZero] = useState(false)
  const [page, setPage] = useState(1)
  const [data, setData] = useState<{ total: number; items: Product[] } | null>(null)
  useEffect(() => { setPage(1) }, [q, zero])
  useEffect(() => {
    const t = setTimeout(() => api.get<{ total: number; items: Product[] }>(`/api/stores/${store.id}/products?q=${encodeURIComponent(q)}&page=${page}&per_page=25&stock=${zero ? 'zero' : ''}`).then(setData), 200)
    return () => clearTimeout(t)
  }, [store.id, q, page, zero])
  const pages = data ? Math.max(1, Math.ceil(data.total / 25)) : 1
  return (
    <Modal open onClose={onClose} title={`Каталог: ${store.name}`} wide>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <div className="relative w-full flex-1 sm:w-auto"><Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" /><Input className="pl-9" placeholder="Поиск по артикулу или названию" value={q} onChange={e => setQ(e.target.value)} /></div>
        <Toggle checked={zero} onChange={setZero} label="Только нулевой остаток" />
      </div>
      <ul className="max-h-[60vh] divide-y divide-slate-100 overflow-auto rounded-lg border border-slate-200 sm:hidden">
        {data?.items.map(p => (
          <li key={p.id} className="px-3 py-2.5">
            <div className="line-clamp-2 text-sm text-slate-800">{p.name}</div>
            <div className="mt-1 flex items-center justify-between gap-2 text-xs">
              <span className="truncate font-mono text-slate-500">{p.sku}{p.kind === 'variation' && <Badge className="ml-1" color="violet">вариация</Badge>}{p.status === 'draft' && <Badge className="ml-1" color="amber">черновик</Badge>}</span>
              <span className="shrink-0 tabular"><b className="text-slate-800">{money(p.price)}</b> · <span className={cn(!p.stock && 'text-rose-600')}>{p.stock ?? '—'} шт</span></span>
            </div>
          </li>
        ))}
      </ul>
      <div className="hidden max-h-[55vh] overflow-auto rounded-lg border border-slate-200 sm:block">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
            <tr><th className="px-3 py-2">ID</th><th className="px-3 py-2">Артикул</th><th className="px-3 py-2">Название</th><th className="px-3 py-2 text-right">Цена</th><th className="px-3 py-2 text-right">Остаток</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data?.items.map(p => (
              <tr key={p.id}>
                <td className="px-3 py-2 text-xs text-slate-400 tabular">{p.external_id}{p.kind === 'variation' && <Badge className="ml-1" color="violet">вариация</Badge>}</td>
                <td className="px-3 py-2 font-mono text-xs">{p.sku}</td>
                <td className="max-w-[380px] truncate px-3 py-2" title={p.name}>{p.name}{p.status === 'draft' && <Badge className="ml-2" color="amber">черновик</Badge>}</td>
                <td className="px-3 py-2 text-right tabular">{money(p.price)}</td>
                <td className={cn('px-3 py-2 text-right tabular', !p.stock && 'text-rose-600')}>{p.stock ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex items-center justify-between text-sm text-slate-500">
        <span>Найдено: {num(data?.total)}</span>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ChevronLeft className="size-4" /></Button>
          <span className="tabular">{page} / {pages}</span>
          <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage(p => p + 1)}><ChevronRight className="size-4" /></Button>
        </div>
      </div>
    </Modal>
  )
}

export default function Stores() {
  const meta = useMeta()
  const toast = useToast()
  const [list, setList] = useState<Store[] | null>(null)
  const [form, setForm] = useState<Form | null>(null)
  const [busy, setBusy] = useState<string>('')
  const [testRes, setTestRes] = useState<{ ok: boolean; text: string } | null>(null)
  const [catalog, setCatalog] = useState<Store | null>(null)
  const load = useCallback(() => api.get<Store[]>('/api/stores').then(setList), [])
  useEffect(() => { load() }, [load])

  const cfg = (k: string) => (form?.config[k] ?? '') as string
  const setCfg = (k: string, v: string | boolean) => form && setForm({ ...form, config: { ...form.config, [k]: v } })

  async function sync(s: Store) {
    setBusy(`sync${s.id}`)
    try { const r = await api.post<{ products: number }>(`/api/stores/${s.id}/sync`); toast('success', `Каталог обновлен: ${num(r.products)} позиций`); load() }
    catch (e) { toast('error', (e as Error).message); load() } finally { setBusy('') }
  }
  async function testSaved(s: Store) {
    setBusy(`test${s.id}`)
    try { const r = await api.post<{ products_total: number }>(`/api/stores/${s.id}/test`); toast('success', `Подключение работает. Карточек товаров на сайте: ${num(r.products_total)} (вариации не считаются отдельно)`) }
    catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  async function testForm() {
    if (!form) return
    setBusy('testform'); setTestRes(null)
    try {
      const r = form.id ? await api.post<{ products_total: number }>(`/api/stores/${form.id}/test`) : await api.post<{ products_total: number }>('/api/stores/test', form)
      setTestRes({ ok: true, text: `Подключение установлено. Карточек товаров: ${num(r.products_total)} (вариации не считаются отдельно)` })
    } catch (e) { setTestRes({ ok: false, text: (e as Error).message }) } finally { setBusy('') }
  }
  async function save() {
    if (!form) return
    setBusy('save')
    try {
      if (form.id) await api.put(`/api/stores/${form.id}`, form); else await api.post('/api/stores', form)
      toast('success', 'Магазин сохранен'); setForm(null); load()
    } catch (e) { toast('error', (e as Error).message) } finally { setBusy('') }
  }
  async function remove(s: Store) {
    if (!confirm(`Удалить магазин «${s.name}» вместе с историей запусков?`)) return
    await api.del(`/api/stores/${s.id}`); toast('success', 'Магазин удален'); load()
  }
  function openEdit(s: Store) {
    const c = s.config
    setTestRes(null)
    setForm({ id: s.id, name: s.name, type: s.type, config: s.type === 'woocommerce'
      ? { url: String(c.url ?? ''), consumer_key: '', consumer_secret: '', verify_ssl: c.verify_ssl !== false }
      : s.type === 'opencart' ? { db_url: '', table_prefix: String(c.table_prefix ?? 'oc_'), language_id: String(c.language_id ?? '1'), match_field: String(c.match_field ?? 'sku') } : {} })
  }

  if (!list || !meta) return <PageLoader />
  const typeIcon = (t: string) => t === 'opencart' ? <Database className="size-5" /> : t === 'demo' ? <StoreIcon className="size-5" /> : <Globe className="size-5" />

  return (
    <>
      <PageHeader title="Магазины" subtitle="Подключения к сайтам. Каталог кэшируется локально для быстрого сравнения с прайсом"
        actions={<Button icon={<Plus className="size-4" />} onClick={() => { setTestRes(null); setForm({ ...EMPTY, config: { ...EMPTY.config } }) }}>Подключить магазин</Button>} />
      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {list.map(s => (
          <Card key={s.id} className="flex min-w-0 flex-col p-4 sm:p-5">
            <div className="flex items-start gap-3">
              <div className={cn('rounded-xl p-2.5', s.type === 'opencart' ? 'bg-sky-50 text-sky-600' : s.type === 'demo' ? 'bg-brand-50 text-brand-600' : 'bg-violet-50 text-violet-600')}>{typeIcon(s.type)}</div>
              <div className="min-w-0 flex-1">
                <h3 className="font-semibold text-slate-900">{s.name}</h3>
                <p className="text-xs text-slate-500">{meta.store_types[s.type]}</p>
              </div>
              {s.last_error ? <Badge color="red"><XCircle className="size-3" />ошибка</Badge> : s.last_sync_at ? <Badge color="green"><CheckCircle2 className="size-3" />online</Badge> : <Badge>не синхр.</Badge>}
            </div>
            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-lg bg-slate-50 p-3"><dt className="text-xs text-slate-500">Товаров в кэше</dt><dd className="mt-0.5 text-lg font-semibold tabular">{num(s.products_count)}</dd></div>
              <div className="rounded-lg bg-slate-50 p-3"><dt className="text-xs text-slate-500">Обновлен</dt><dd className="mt-0.5 text-sm font-medium">{s.last_sync_at ? ago(s.last_sync_at) : '—'}</dd></div>
            </dl>
            <div className="mt-3 break-words text-xs text-slate-500 sm:truncate">
              {s.type === 'woocommerce' && <>API: {String(s.config.url ?? '')} · ключ {String(s.config.consumer_key_masked ?? '')}</>}
              {s.type === 'opencart' && <>БД: {String(s.config.db_url_masked ?? '')} · префикс {String(s.config.table_prefix ?? 'oc_')}</>}
              {s.type === 'demo' && <>WooCommerce REST API v3 · 1 500 товаров и 60 вариаций · ключ ck_…9c2e</>}
            </div>
            {s.last_error && <p className="mt-2 rounded-lg bg-rose-50 p-2 text-xs text-rose-700">{s.last_error}</p>}
            <div className="mt-auto flex flex-wrap gap-2 pt-4">
              <Button size="sm" icon={<RefreshCw className="size-3.5" />} loading={busy === `sync${s.id}`} onClick={() => sync(s)}>Обновить каталог</Button>
              <Button size="sm" variant="secondary" onClick={() => setCatalog(s)}>Товары</Button>
              <Button size="sm" variant="ghost" icon={<Plug className="size-3.5" />} loading={busy === `test${s.id}`} onClick={() => testSaved(s)}>Проверить</Button>
              <div className="ml-auto flex">
                <Button size="sm" variant="ghost" onClick={() => openEdit(s)}><Pencil className="size-4" /></Button>
                {s.type !== 'demo' && <Button size="sm" variant="ghost" className="text-rose-600" onClick={() => remove(s)}><Trash2 className="size-4" /></Button>}
              </div>
            </div>
          </Card>
        ))}
      </div>

      {catalog && <ProductsModal store={catalog} onClose={() => setCatalog(null)} />}

      <Modal open={!!form} onClose={() => setForm(null)} title={form?.id ? 'Настройки магазина' : 'Подключить магазин'}
        footer={<>{form?.type !== 'demo' && <Button variant="secondary" icon={<Plug className="size-4" />} loading={busy === 'testform'} onClick={testForm} className="w-full sm:mr-auto sm:w-auto">Проверить подключение</Button>}
          <Button variant="secondary" onClick={() => setForm(null)}>Отмена</Button><Button loading={busy === 'save'} onClick={save} disabled={!form?.name}>Сохранить</Button></>}>
        {form && (
          <div className="space-y-4">
            <div><Label>Название</Label><Input value={form.name} placeholder="Мой магазин" onChange={e => setForm({ ...form, name: e.target.value })} /></div>
            {form.type !== 'demo' && (
              <div className="grid grid-cols-2 gap-2">
                {(['woocommerce', 'opencart'] as const).map(t => (
                  <button key={t} type="button" onClick={() => { setTestRes(null); setForm({ ...form, type: t, config: t === 'woocommerce' ? { ...EMPTY.config } : { db_url: '', table_prefix: 'oc_', language_id: '1', match_field: 'sku' } }) }}
                    className={cn('flex items-center gap-2 rounded-lg border p-3 text-left text-sm font-medium', form.type === t ? 'border-brand-500 bg-brand-50 ring-2 ring-brand-500/20' : 'border-slate-200')}>
                    {typeIcon(t)}{t === 'woocommerce' ? 'WooCommerce' : 'OpenCart'}
                  </button>
                ))}
              </div>
            )}
            {form.type === 'woocommerce' && (
              <>
                <div><Label hint="Адрес сайта: https://shop.ru (или полный путь к /wp-json/wc/v3)">URL магазина</Label><Input value={cfg('url')} placeholder="https://shop.ru" onChange={e => setCfg('url', e.target.value)} /></div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div><Label>Consumer key</Label><Input value={cfg('consumer_key')} placeholder={form.id ? 'не менять' : 'ck_…'} onChange={e => setCfg('consumer_key', e.target.value)} /></div>
                  <div><Label>Consumer secret</Label><Input type="password" value={cfg('consumer_secret')} placeholder={form.id ? 'не менять' : 'cs_…'} onChange={e => setCfg('consumer_secret', e.target.value)} /></div>
                </div>
                <p className="text-xs text-slate-500">WordPress → WooCommerce → Настройки → Дополнительно → REST API → Добавить ключ (права: чтение/запись).</p>
                <Toggle checked={form.config.verify_ssl !== false} onChange={v => setCfg('verify_ssl', v)} label="Проверять SSL-сертификат" hint="Отключите для локального сайта с самоподписанным сертификатом" />
              </>
            )}
            {form.type === 'opencart' && (
              <>
                <div><Label hint="mysql+pymysql://user:pass@host:3306/opencart (для теста подойдет sqlite:///path.db)">Строка подключения к БД</Label><Input value={cfg('db_url')} placeholder={form.id ? 'не менять' : 'mysql+pymysql://…'} onChange={e => setCfg('db_url', e.target.value)} /></div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <div><Label>Префикс таблиц</Label><Input value={cfg('table_prefix')} onChange={e => setCfg('table_prefix', e.target.value)} /></div>
                  <div><Label>language_id</Label><Input value={cfg('language_id')} onChange={e => setCfg('language_id', e.target.value)} /></div>
                  <div><Label>Ключ товара</Label><Select value={cfg('match_field')} onChange={e => setCfg('match_field', e.target.value)}><option value="sku">sku</option><option value="model">model</option></Select></div>
                </div>
              </>
            )}
            {testRes && <p className={cn('flex items-start gap-2 rounded-lg p-3 text-sm', testRes.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-rose-50 text-rose-700')}>{testRes.ok ? <CheckCircle2 className="size-4 shrink-0" /> : <XCircle className="size-4 shrink-0" />}{testRes.text}</p>}
          </div>
        )}
      </Modal>
    </>
  )
}
