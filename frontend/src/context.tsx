import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from './api'
import type { Meta } from './types'

const MetaCtx = createContext<Meta | null>(null)
export const useMeta = () => useContext(MetaCtx)

export function MetaProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  useEffect(() => { api.get<Meta>('/api/meta').then(setMeta).catch(() => {}) }, [])
  return <MetaCtx.Provider value={meta}>{children}</MetaCtx.Provider>
}

export function usePoll(fn: () => void, ms: number, active: boolean) {
  useEffect(() => {
    if (!active) return
    const id = setInterval(fn, ms)
    return () => clearInterval(id)
  }, [fn, ms, active])
}
