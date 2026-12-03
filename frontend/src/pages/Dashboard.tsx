import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowRight, Boxes, CalendarClock, Clock, FileSpreadsheet, PlusCircle, RefreshCw, Timer } from 'lucide-react'
import { api } from '../api'
import type { Profile, Run } from '../types'
import { Button, Card, Empty, PageLoader, Stat, cn } from '../components/ui'
import RunsTable from '../components/RunsTable'
import { PageHeader } from '../App'
import { num, plural, dtMsk } from '../format'

interface Dash {
  kpi: { stores: number; products: number; profiles: number; scheduled: number; runs_30: number; updated_30: number; avg_apply_sec: number | null; saved_hours: number }
  chart: { date: string; updated: number }[]
  last_runs: Run[]
}

function BarChart({ data }: { data: Dash['chart'] }) {
  const max = Math.max(10, ...data.map(d => d.updated))
  const top = Math.ceil(max / 100) * 100 || 10
  const total = data.reduce((a, d) => a + d.updated, 0)
  return (
    <div>
      <div className="mb-3 flex items-baseline gap-2"><span className="text-2xl font-semibold text-slate-900 tabular">{num(total)}</span><span className="text-xs text-slate-500">позиций за 14 дней</span></div>
      <div className="relative flex h-48 gap-1 sm:h-60 sm:gap-2 xl:h-64">
        <div className="pointer-events-none absolute inset-x-0 bottom-5 top-0 flex flex-col justify-between">
          {[0, 1, 2].map(v => <div key={v} className="border-t border-dashed border-slate-200" />)}
        </div>
        {data.map((d, i) => {
          const h = (d.updated / top) * 100
          const weekday = new Date(d.date + 'T12:00:00').getDay()
          return (
            <div key={d.date} className="group relative flex min-w-0 flex-1 flex-col justify-end" title={`${d.date.slice(8, 10)}.${d.date.slice(5, 7)}: ${num(d.updated)} поз.`}>
              {d.updated > 0 && <span className="mb-1 hidden text-center text-[10px] font-semibold text-brand-700 tabular md:block">{d.updated >= 1000 ? `${(d.updated / 1000).toFixed(1)}k` : d.updated}</span>}
              <div className={cn('rounded-t-md bg-gradient-to-t from-brand-600 to-brand-400 transition-all group-hover:from-brand-700 group-hover:to-brand-500', d.updated === 0 && 'bg-none bg-slate-100')}
                style={{ height: `${Math.max(h, d.updated ? 2 : 1.5)}%` }} />
              <span className={cn('mt-1.5 text-center text-[10px] tabular', weekday === 0 || weekday === 6 ? 'text-slate-300' : 'text-slate-400', i % 2 === 1 && 'max-sm:invisible')}>{d.date.slice(8, 10)}.{d.date.slice(5, 7)}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function Dashboard() {
  const [data, setData] = useState<Dash | null>(null)
  const [profiles, setProfiles] = useState<Profile[]>([])
  useEffect(() => {
    api.get<Dash>('/api/dashboard').then(setData)
    api.get<Profile[]>('/api/profiles').then(setProfiles)
  }, [])
  if (!data) return <PageLoader />
  const k = data.kpi
  return (
    <>
      <PageHeader title="Дашборд" subtitle="Сводка по синхронизации цен и остатков"
        actions={<Link to="/sync/new"><Button icon={<PlusCircle className="size-4" />}>Новая синхронизация</Button></Link>} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <Stat label="Товаров в каталогах" value={num(k.products)} hint={`${k.stores} ${plural(k.stores, ['магазин подключен', 'магазина подключено', 'магазинов подключено'])}`} icon={<Boxes className="size-4" />} tone="teal" />
        <Stat label="Обновлено за 30 дней" value={num(k.updated_30)} hint={`позиций в ${k.runs_30} запусках`} icon={<Activity className="size-4" />} tone="emerald" />
        <Stat label="Скорость применения" value={k.avg_apply_sec ? `${k.avg_apply_sec} с` : '—'} hint="среднее время записи на сайт" icon={<Timer className="size-4" />} tone="violet" />
        <Stat label="Сэкономлено времени" value={`${k.saved_hours} ч`} hint="≈30 сек ручной правки на позицию" icon={<Clock className="size-4" />} tone="amber" />
      </div>
      <div className="mt-5 grid gap-5 sm:mt-6 sm:gap-6 xl:grid-cols-3">
        <Card className="min-w-0 xl:col-span-2" title="Обновлено позиций по дням" subtitle="Последние 14 дней, только примененные изменения">
          <div className="px-4 pb-4 sm:px-5"><BarChart data={data.chart} /></div>
        </Card>
        <Card className="min-w-0" title="Шаблоны и расписание" subtitle={`${k.profiles} ${plural(k.profiles, ['шаблон', 'шаблона', 'шаблонов'])}, ${k.scheduled} по расписанию`}
          actions={<Link to="/profiles" className="text-xs font-medium text-brand-700 hover:underline">Все</Link>}>
          <div className="divide-y divide-slate-100 px-4 pb-3 sm:px-5">
            {profiles.slice(0, 5).map(p => (
              <div key={p.id} className="flex items-start gap-3 py-3">
                <div className="rounded-lg bg-slate-100 p-2 text-slate-500">{p.schedule_cron ? <CalendarClock className="size-4" /> : <FileSpreadsheet className="size-4" />}</div>
                <div className="min-w-0 flex-1">
                  <div className="line-clamp-2 text-sm font-medium leading-snug text-slate-800" title={p.name}>{p.name}</div>
                  <div className="text-xs text-slate-500">{p.schedule_cron ? `Следующий запуск: ${dtMsk(p.next_run_at)}` : p.source_type === 'commerceml' ? 'Источник: обмен с 1С' : 'Ручная загрузка файла'}</div>
                </div>
              </div>
            ))}
            {profiles.length === 0 && <p className="py-6 text-center text-sm text-slate-500">Шаблонов пока нет</p>}
          </div>
        </Card>
      </div>
      <Card className="mt-5 sm:mt-6" title="Последние запуски" actions={<Link to="/runs" className="flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline">История <ArrowRight className="size-3" /></Link>}>
        {data.last_runs.length ? <RunsTable runs={data.last_runs} /> : (
          <Empty icon={<RefreshCw className="size-6" />} title="Запусков еще не было" text="Загрузите прайс поставщика или выгрузку 1С, чтобы увидеть, как PriceSync обновит цены и остатки."
            action={<Link to="/sync/new"><Button icon={<PlusCircle className="size-4" />}>Запустить первую синхронизацию</Button></Link>} />
        )}
      </Card>
    </>
  )
}
