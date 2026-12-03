import { useNavigate } from 'react-router-dom'
import { ArrowDownRight, ArrowUpRight, Boxes, CalendarClock, Hand, Server } from 'lucide-react'
import type { Run } from '../types'
import { Badge, RUN_STATUS_COLOR } from './ui'
import { ago, num } from '../format'

const TRIGGER = { manual: { label: 'Вручную', icon: Hand }, schedule: { label: 'По расписанию', icon: CalendarClock }, '1c': { label: 'Обмен с 1С', icon: Server } }

export default function RunsTable({ runs, compact }: { runs: Run[]; compact?: boolean }) {
  const nav = useNavigate()
  return (
    <>
    <ul className="divide-y divide-slate-100 border-t border-slate-100 md:hidden">
      {runs.map(r => {
        const T = TRIGGER[r.trigger] ?? TRIGGER.manual
        const s = r.stats
        return (
          <li key={r.id} onClick={() => nav(`/runs/${r.id}`)} className="flex cursor-pointer gap-3 px-4 py-3 active:bg-slate-50">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-slate-400 tabular">#{r.id}</span>
                <span className="truncate text-sm font-medium text-slate-800">{r.profile_name || r.source_name}</span>
              </div>
              <div className="mt-0.5 flex items-center gap-1 text-xs text-slate-500"><T.icon className="size-3 shrink-0" /><span className="truncate">{T.label} · {ago(r.created_at)}</span></div>
              {s.total_rows !== undefined && (
                <div className="mt-1.5 flex items-center gap-3 text-xs tabular">
                  <span className="flex items-center gap-1 text-slate-700"><Boxes className="size-3.5 text-slate-400" />{num(s.applied ?? s.selected ?? s.changed)}</span>
                  <span className="flex items-center text-rose-600"><ArrowUpRight className="size-3.5" />{num(s.price_up)}</span>
                  <span className="flex items-center text-emerald-600"><ArrowDownRight className="size-3.5" />{num(s.price_down)}</span>
                </div>
              )}
            </div>
            <div className="shrink-0 self-center"><Badge color={RUN_STATUS_COLOR[r.status] ?? 'gray'}>{r.status_label}</Badge></div>
          </li>
        )
      })}
    </ul>
    <div className="hidden overflow-x-auto md:block">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-y border-slate-100 bg-slate-50/70 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
            <th className="px-5 py-2.5">№</th><th className="px-3 py-2.5">Источник</th>
            {!compact && <th className="hidden px-3 py-2.5 2xl:table-cell">Магазин</th>}
            <th className="px-3 py-2.5">Изменения</th><th className="px-3 py-2.5">Статус</th><th className="px-5 py-2.5 text-right">Когда</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {runs.map(r => {
            const T = TRIGGER[r.trigger] ?? TRIGGER.manual
            const s = r.stats
            return (
              <tr key={r.id} onClick={() => nav(`/runs/${r.id}`)} className="cursor-pointer transition-colors hover:bg-slate-50">
                <td className="px-5 py-3 font-medium text-slate-500 tabular">#{r.id}</td>
                <td className="max-w-[260px] px-3 py-3 xl:max-w-[340px]">
                  <div className="truncate font-medium text-slate-800">{r.profile_name || r.source_name}</div>
                  <div className="flex items-center gap-1 text-xs text-slate-500"><T.icon className="size-3" />{T.label}<span className="truncate">· {r.source_name}</span></div>
                </td>
                {!compact && <td className="hidden max-w-[200px] truncate px-3 py-3 text-slate-600 2xl:table-cell">{r.store_name}</td>}
                <td className="px-3 py-3">
                  {s.total_rows !== undefined ? (
                    <div className="flex items-center gap-3 text-xs tabular">
                      <span className="flex items-center gap-1 text-slate-700"><Boxes className="size-3.5 text-slate-400" />{num(s.applied ?? s.selected ?? s.changed)}</span>
                      <span className="flex items-center text-rose-600"><ArrowUpRight className="size-3.5" />{num(s.price_up)}</span>
                      <span className="flex items-center text-emerald-600"><ArrowDownRight className="size-3.5" />{num(s.price_down)}</span>
                    </div>
                  ) : <span className="text-xs text-slate-400">—</span>}
                </td>
                <td className="px-3 py-3"><Badge color={RUN_STATUS_COLOR[r.status] ?? 'gray'}>{r.status_label}</Badge></td>
                <td className="whitespace-nowrap px-5 py-3 text-right text-xs text-slate-500">{ago(r.created_at)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
    </>
  )
}
