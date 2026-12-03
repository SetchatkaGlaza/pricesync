import { useEffect, useState } from 'react'
import { Calculator, Coins, PackageCheck, ShieldAlert, Sparkles } from 'lucide-react'
import { api } from '../api'
import { useMeta } from '../context'
import type { Rules } from '../types'
import { Input, Label, Select, Toggle, cn } from './ui'
import { money, isoDate } from '../format'

interface Rates { rates: Record<string, number>; date: string; source: string }

function roundPrice(v: number, mode: string) {
  if (mode === 'none') return Math.round(v * 100) / 100
  if (['1', '10', '50', '100'].includes(mode)) { const s = +mode; return Math.ceil(v / s) * s }
  if (mode === 'end9') return Math.ceil((v + 1) / 10) * 10 - 1
  if (mode === 'end90') return Math.ceil((v + 10) / 100) * 100 - 10
  if (mode === 'end99') return Math.ceil((v + 1) / 100) * 100 - 1
  return v
}

export function examplePrice(r: Rules, base: number, rate: number, purchase?: number) {
  const buffer = rate !== 1 ? 1 + (r.currency_buffer_percent || 0) / 100 : 1
  let v = base * rate * buffer * (1 + (r.markup_percent || 0) / 100) + (r.markup_fixed || 0)
  if (purchase && r.min_margin_percent) v = Math.max(v, purchase * rate * buffer * (1 + r.min_margin_percent / 100))
  v = Math.max(v, r.min_price || 0)
  return roundPrice(v, r.round_mode)
}

function Section({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 p-4">
      <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800"><span className="text-brand-600">{icon}</span>{title}</div>
      {children}
    </div>
  )
}

export default function RulesForm({ rules, onChange, hasPurchase = true, hasQty = true }: { rules: Rules; onChange: (r: Rules) => void; hasPurchase?: boolean; hasQty?: boolean }) {
  const meta = useMeta()
  const [rates, setRates] = useState<Rates | null>(null)
  useEffect(() => { api.get<Rates>('/api/rates').then(setRates).catch(() => {}) }, [])
  const set = <K extends keyof Rules>(k: K, v: Rules[K]) => onChange({ ...rules, [k]: v })
  const n = (v: string) => (v === '' ? 0 : Number(v.replace(',', '.')))
  const rate = rules.currency === 'RUB' ? 1 : rules.rate_mode === 'manual' && rules.manual_rate ? rules.manual_rate : rates?.rates[rules.currency] ?? 0
  const exBase = rules.currency === 'RUB' ? 1000 : 100

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Section icon={<PackageCheck className="size-4" />} title="Что обновлять">
        <div className="space-y-3">
          <Toggle checked={rules.update_price} onChange={v => set('update_price', v)} label="Обновлять цены" />
          <Toggle checked={rules.update_stock && hasQty} onChange={v => set('update_stock', v)} label="Обновлять остатки"
            hint={hasQty ? undefined : 'В прайсе не выбрана колонка остатков'} />
          <div className="grid gap-3 pt-1 sm:grid-cols-2">
            <div>
              <Label hint="«много», «есть», «в наличии»">Текстовый остаток =</Label>
              <Input type="number" min={0} value={rules.stock_text_available} onChange={e => set('stock_text_available', n(e.target.value))} />
            </div>
            <div>
              <Label hint="Товары сайта, которых нет в прайсе">Нет в прайсе</Label>
              <Select value={rules.missing_action} onChange={e => set('missing_action', e.target.value as Rules['missing_action'])}>
                <option value="ignore">Не трогать</option>
                <option value="zero_stock">Обнулить остаток</option>
              </Select>
            </div>
          </div>
          <Toggle checked={rules.create_new} onChange={v => set('create_new', v)} label="Создавать новые товары (черновики)"
            hint="Для артикулов, которых нет на сайте. Только WooCommerce" />
        </div>
      </Section>

      <Section icon={<Coins className="size-4" />} title="Источник цены и валюта">
        <div className="space-y-3">
          <div className="grid gap-2 sm:grid-cols-2">
            {(['price', 'purchase'] as const).map(v => (
              <button key={v} type="button" disabled={v === 'purchase' && !hasPurchase} onClick={() => set('price_source', v)}
                className={cn('rounded-lg border p-3 text-left text-sm transition disabled:opacity-40', rules.price_source === v ? 'border-brand-500 bg-brand-50 ring-2 ring-brand-500/20' : 'border-slate-200 hover:border-slate-300')}>
                <div className="font-medium text-slate-800">{v === 'price' ? 'Цена из прайса (РРЦ)' : 'Закупка + наценка'}</div>
                <div className="text-xs text-slate-500">{v === 'price' ? 'Берем розничную цену поставщика' : 'Считаем цену от входной'}</div>
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div>
              <Label>Валюта прайса</Label>
              <Select value={rules.currency} onChange={e => set('currency', e.target.value)}>
                {(meta?.currencies ?? ['RUB', 'USD', 'EUR', 'CNY']).map(c => <option key={c}>{c}</option>)}
              </Select>
            </div>
            <div>
              <Label>Курс</Label>
              <Select value={rules.rate_mode} disabled={rules.currency === 'RUB'} onChange={e => set('rate_mode', e.target.value as Rules['rate_mode'])}>
                <option value="cbr">ЦБ РФ</option><option value="manual">Вручную</option>
              </Select>
            </div>
            <div>
              <Label>{rules.rate_mode === 'manual' ? 'Курс, ₽' : 'Запас, %'}</Label>
              {rules.rate_mode === 'manual'
                ? <Input type="number" step="0.01" disabled={rules.currency === 'RUB'} value={rules.manual_rate ?? ''} onChange={e => set('manual_rate', e.target.value ? n(e.target.value) : null)} />
                : <Input type="number" step="0.5" disabled={rules.currency === 'RUB'} value={rules.currency_buffer_percent} onChange={e => set('currency_buffer_percent', n(e.target.value))} />}
            </div>
          </div>
          {rules.currency !== 'RUB' && (
            <p className="rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-800">
              Курс {rules.currency}: <b>{rate ? rate.toLocaleString('ru-RU') : '…'} ₽</b>{rules.rate_mode === 'cbr' && rates ? ` · ${rates.source}${rates.date ? `, ${isoDate(rates.date)}` : ''}` : ' · задан вручную'}
            </p>
          )}
        </div>
      </Section>

      <Section icon={<Calculator className="size-4" />} title="Наценка и округление">
        <div className="grid grid-cols-2 gap-3">
          <div><Label>Наценка, %</Label><Input type="number" step="1" value={rules.markup_percent} onChange={e => set('markup_percent', n(e.target.value))} /></div>
          <div><Label>Добавить, ₽</Label><Input type="number" step="10" value={rules.markup_fixed} onChange={e => set('markup_fixed', n(e.target.value))} /></div>
          <div className="col-span-2">
            <Label>Округление</Label>
            <Select value={rules.round_mode} onChange={e => set('round_mode', e.target.value)}>
              {Object.entries(meta?.round_modes ?? { none: 'Без округления' }).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </Select>
          </div>
          <div><Label hint="Не ниже закупки + %">Мин. маржа, %</Label><Input type="number" value={rules.min_margin_percent} onChange={e => set('min_margin_percent', n(e.target.value))} /></div>
          <div><Label hint="Нижняя граница цены">Мин. цена, ₽</Label><Input type="number" value={rules.min_price} onChange={e => set('min_price', n(e.target.value))} /></div>
        </div>
        <div className="mt-3 rounded-lg bg-gradient-to-r from-brand-50 to-emerald-50 px-3 py-2.5 text-sm">
          <span className="text-slate-600">Пример: {exBase.toLocaleString('ru-RU')} {rules.currency === 'RUB' ? '₽' : rules.currency} →</span>{' '}
          <b className="text-brand-700">{rate ? money(examplePrice(rules, exBase, rate)) : '…'}</b>
        </div>
      </Section>

      <Section icon={<ShieldAlert className="size-4" />} title="Защита и сопоставление">
        <div className="space-y-3">
          <div>
            <Label hint="Позиции с изменением больше порога не применяются без ручного подтверждения. 0 = выключено">Порог резкого изменения цены, %</Label>
            <Input type="number" min={0} value={rules.max_change_percent} onChange={e => set('max_change_percent', n(e.target.value))} />
          </div>
          <Toggle checked={rules.fuzzy_enabled} onChange={v => set('fuzzy_enabled', v)} label={<span className="inline-flex items-center gap-1">Искать по названию, если артикул не найден <Sparkles className="size-3.5 text-violet-500" /></span>}
            hint="Нечеткое сравнение (RapidFuzz). Найденные совпадения требуют подтверждения" />
          {rules.fuzzy_enabled && (
            <div>
              <Label>Порог похожести: {rules.fuzzy_threshold}%</Label>
              <input type="range" min={70} max={100} value={rules.fuzzy_threshold} onChange={e => set('fuzzy_threshold', +e.target.value)} className="w-full accent-teal-600" />
            </div>
          )}
          <Toggle checked={rules.refresh_catalog} onChange={v => set('refresh_catalog', v)} label="Обновить каталог сайта перед сравнением" hint="Рекомендуется, чтобы сравнение шло с актуальными ценами" />
        </div>
      </Section>
    </div>
  )
}
