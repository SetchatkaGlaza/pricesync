import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronLeft, ChevronRight, History, PlusCircle } from 'lucide-react'
import { api } from '../api'
import type { Run } from '../types'
import { Button, Card, Empty, PageLoader } from '../components/ui'
import RunsTable from '../components/RunsTable'
import { PageHeader } from '../App'

export default function Runs() {
  const [data, setData] = useState<{ total: number; items: Run[] } | null>(null)
  const [page, setPage] = useState(1)
  useEffect(() => { api.get<{ total: number; items: Run[] }>(`/api/runs?page=${page}&per_page=20`).then(setData) }, [page])
  if (!data) return <PageLoader />
  const pages = Math.max(1, Math.ceil(data.total / 20))
  return (
    <>
      <PageHeader title="История запусков" subtitle="Каждый запуск хранит снимок «до» и «после»: можно скачать отчет или откатить"
        actions={<Link to="/sync/new"><Button icon={<PlusCircle className="size-4" />}>Новая синхронизация</Button></Link>} />
      <Card>
        {data.items.length ? <RunsTable runs={data.items} /> : <Empty icon={<History className="size-6" />} title="Запусков пока нет" />}
        {pages > 1 && (
          <div className="flex items-center justify-end gap-2 border-t border-slate-100 px-4 py-3 text-sm text-slate-500">
            <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ChevronLeft className="size-4" /></Button>
            <span className="tabular">{page} / {pages}</span>
            <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage(p => p + 1)}><ChevronRight className="size-4" /></Button>
          </div>
        )}
      </Card>
    </>
  )
}
