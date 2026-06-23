
export type PluginTier = 'off' | 'aliases' | 'operators' | 'data'

export interface Localized {
  ru: string
  en: string
}

export interface Meta {
  registration_open: boolean
  plugins_tier: PluginTier
  llm_enabled: boolean
}

export interface User {
  id: number
  username: string
  email: string
  created_at: string
  has_tinvest_token: boolean
  has_sandbox_token: boolean
}

export interface AuthToken {
  access_token: string
  token_type: string
}

export interface MetricsOut {
  total_return: number | null
  ann_return: number | null
  ann_volatility: number | null
  sharpe: number | null
  max_drawdown: number | null
  avg_turnover: number | null
  total_cost: number | null
}
