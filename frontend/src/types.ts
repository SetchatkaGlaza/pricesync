export type Mapping = Record<'sku' | 'name' | 'price' | 'purchase_price' | 'quantity' | 'currency', string | null>

export interface Rules {
  update_price: boolean
  update_stock: boolean
  price_source: 'price' | 'purchase'
  markup_percent: number
  markup_fixed: number
  currency: string
  rate_mode: 'cbr' | 'manual'
  manual_rate: number | null
  currency_buffer_percent: number
  round_mode: string
  min_price: number
  min_margin_percent: number
  max_change_percent: number
  stock_text_available: number
  missing_action: 'ignore' | 'zero_stock'
  create_new: boolean
  fuzzy_enabled: boolean
  fuzzy_threshold: number
  refresh_catalog: boolean
  notify: boolean
}

export interface Meta {
  default_rules: Rules
  round_modes: Record<string, string>
  field_labels: Record<string, string>
  store_types: Record<string, string>
  status_labels: Record<string, string>
  run_status: Record<string, string>
  currencies: string[]
}

export interface Store {
  id: number
  name: string
  type: 'demo' | 'woocommerce' | 'opencart'
  config: Record<string, string | number | boolean>
  products_count: number
  last_sync_at: string | null
  last_error: string | null
}

export interface Upload {
  token: string
  kind: 'table' | 'commerceml'
  filename: string
  sheets: string[]
  sheet: string
  header_row: number
  headers: string[]
  total_rows: number
  raw_top: string[][]
  raw_top_start: number
  sample: string[][]
  suggested_mapping: Mapping
}

export interface RunStats {
  total_rows?: number
  changed?: number
  unchanged?: number
  warning?: number
  suggested?: number
  new?: number
  missing?: number
  invalid?: number
  price_up?: number
  price_down?: number
  stock_changed?: number
  avg_change_percent?: number
  selected?: number
  matched?: number
  skipped_rows?: number
  applied?: number
  apply_errors?: number
  apply_ms?: number
  rollback_errors?: number
}

export interface Run {
  id: number
  store_id: number
  store_name: string | null
  profile_id: number | null
  profile_name: string | null
  source_name: string
  trigger: 'manual' | 'schedule' | '1c'
  status: string
  status_label: string
  stats: RunStats
  rules: Rules
  mapping: Mapping
  rate_info: Record<string, { rate: number; source: string; date?: string }>
  progress: number
  total_to_apply: number
  error: string | null
  created_at: string
  analyzed_at: string | null
  applied_at: string | null
  rolled_back_at: string | null
  duration_ms: number | null
}

export interface RunItem {
  id: number
  row_no: number | null
  sku: string | null
  name: string
  site_name: string | null
  external_id: string | null
  parent_id: string | null
  source_price: number | null
  source_currency: string | null
  old_price: number | null
  new_price: number | null
  old_stock: number | null
  new_stock: number | null
  status: string
  status_label: string
  match_type: string | null
  match_score: number | null
  selected: boolean
  selectable: boolean
  applied: boolean
  rolled_back: boolean
  apply_error: string | null
  message: string | null
  delta_percent: number | null
}

export interface Profile {
  id: number
  name: string
  store_id: number
  store_name: string | null
  source_type: 'file' | 'url' | 'commerceml'
  source_url: string | null
  sheet: string | null
  header_row: number | null
  mapping: Mapping
  rules: Rules
  schedule_cron: string | null
  auto_apply: boolean
  created_at: string
  last_run_at: string | null
  next_run_at: string | null
  last_run: { id: number; status: string; created_at: string } | null
}
