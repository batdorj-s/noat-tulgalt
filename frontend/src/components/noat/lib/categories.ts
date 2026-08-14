import type { Category } from '../api/types'

export interface CategoryMeta {
  key: Category
  label: string
  shortLabel: string
  /** Tailwind класс: text-* + bg-*-soft хослол */
  textClass: string
  softClass: string
  borderClass: string
  dotClass: string
  /** Recharts-д хэрэглэх hex өнгө */
  hex: string
  description: string
}

export const CATEGORY_META: Record<Category, CategoryMeta> = {
  matched: {
    key: 'matched',
    label: 'Таарсан',
    shortLabel: 'Таарсан',
    textClass: 'text-success',
    softClass: 'bg-success-soft',
    borderClass: 'border-success/40',
    dotClass: 'bg-success',
    hex: '#22c55e',
    description: 'ДДТД эсвэл дүн-огноо яг таарсан гүйлгээ',
  },
  aggregate_matched: {
    key: 'aggregate_matched',
    label: 'Нийгтлэн таарсан',
    shortLabel: 'Нийгтлэн',
    textClass: 'text-teal',
    softClass: 'bg-teal-soft',
    borderClass: 'border-teal/40',
    dotClass: 'bg-teal',
    hex: '#14b8a6',
    description: 'Нэг дотоод мөр = хэдэн И-баримтын нийлбэрт таарсан',
  },
  ai_suggested: {
    key: 'ai_suggested',
    label: 'AI санал болгосон',
    shortLabel: 'AI санал',
    textClass: 'text-accent',
    softClass: 'bg-accent/15',
    borderClass: 'border-accent/40',
    dotClass: 'bg-accent',
    hex: '#a78bfa',
    description: 'AI fuzzy матчаар санал болгосон, хэрэглэгч баталгаажуулах шаардлагатай',
  },
  missing_in_ebarimt: {
    key: 'missing_in_ebarimt',
    label: 'И-баримтад байхгүй',
    shortLabel: 'И-баримтад байхгүй',
    textClass: 'text-danger',
    softClass: 'bg-danger-soft',
    borderClass: 'border-danger/40',
    dotClass: 'bg-danger',
    hex: '#ef4444',
    description: 'Дотоод бүртгэлд байгаа боловч И-баримтын системд олдсонгүй',
  },
  missing_in_internal: {
    key: 'missing_in_internal',
    label: 'Дотоод бүртгэлд байхгүй',
    shortLabel: 'Дотоодод байхгүй',
    textClass: 'text-warning',
    softClass: 'bg-warning-soft',
    borderClass: 'border-warning/40',
    dotClass: 'bg-warning',
    hex: '#f59e0b',
    description: 'И-баримтад байгаа боловч дотоод бүртгэлд олдсонгүй',
  },
  needs_review: {
    key: 'needs_review',
    label: 'Хянах шаардлагатай',
    shortLabel: 'Хянах шаардлагатай',
    textClass: 'text-warning',
    softClass: 'bg-warning-soft',
    borderClass: 'border-warning/40',
    dotClass: 'bg-warning',
    hex: '#fbbf24',
    description: 'ДДТД таарсан ч дүн/огноо зөрүүтэй — хүний хяналт шаардлагатай',
  },
}

export const CATEGORY_ORDER: Category[] = [
  'matched',
  'aggregate_matched',
  'ai_suggested',
  'needs_review',
  'missing_in_ebarimt',
  'missing_in_internal',
]

export const MATCH_STAGE_LABEL: Record<string, string> = {
  exact: 'Яг таарсан',
  ddtd_exact: 'ДДТД таарсан',
  tolerance: 'Хүлцэлтэй таарсан',
  aggregate: 'Нийгтлэн таарсан',
  ai_fuzzy: 'AI санал',
  none: 'Тохироогүй',
}

export const SOURCE_LABEL: Record<string, string> = {
  internal: 'Дотоод бүртгэл',
  ebarimt: 'И-баримт',
}

/** risk_score → харагдацын meta (0-100) */
export function riskLevel(score: number): { label: string; textClass: string; softClass: string } {
  if (score >= 70)
    return { label: 'Өндөр эрсдэл', textClass: 'text-danger', softClass: 'bg-danger-soft' }
  if (score >= 40)
    return { label: 'Дунд эрсдэл', textClass: 'text-warning', softClass: 'bg-warning-soft' }
  return { label: 'Бага эрсдэл', textClass: 'text-success', softClass: 'bg-success-soft' }
}

export function categoryMeta(category: string): CategoryMeta {
  return CATEGORY_META[category as Category] ?? {
    key: 'needs_review',
    label: category,
    shortLabel: category,
    textClass: 'text-text-secondary',
    softClass: 'bg-surface-alt',
    borderClass: 'border-border',
    dotClass: 'bg-text-muted',
    hex: '#94a3b8',
    description: '',
  }
}
