import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { RiskPanel } from './RiskPanel'
import type { ItemRow } from '../../api/types'

function makeRow(overrides: Partial<ItemRow> = {}): ItemRow {
  return {
    row_id: 1,
    source: 'internal',
    category: 'missing_in_internal',
    match_stage: 'none',
    matched_with: null,
    delta_amount: 0,
    delta_days: 0,
    note: '',
    tags: [],
    risk_score: 10,
    doc_id: null,
    registry: 'УБ20250101',
    date: '2025-01-15',
    amount: 1000000,
    vat: 100000,
    company_name: 'Тест ХХК',
    tax_type: 'НӨАТ',
    invoice_no: null,
    ...overrides,
  }
}

describe('RiskPanel', () => {
  it('shows an empty state when there are no attention rows', () => {
    render(<RiskPanel items={[makeRow({ category: 'matched', risk_score: 90 })]} />)
    expect(screen.getByText('Дутуу гүйлгээний эрсдэл')).toBeInTheDocument()
    expect(screen.getByText(/Анхаарал шаардсан мөр байхгүй/)).toBeInTheDocument()
  })

  it('groups attention rows by risk level with counts and shares', () => {
    const items: ItemRow[] = [
      makeRow({ row_id: 1, category: 'missing_in_ebarimt', risk_score: 85, company_name: 'Өндөр ХХК' }),
      makeRow({ row_id: 2, category: 'needs_review', risk_score: 50, company_name: 'Дунд ХХК' }),
      makeRow({ row_id: 3, category: 'missing_in_internal', risk_score: 10, company_name: 'Бага ХХК' }),
      makeRow({ row_id: 4, category: 'matched', risk_score: 99 }),
    ]
    render(<RiskPanel items={items} />)
    expect(screen.getByText(/Анхаарал шаардсан 3 мөр/)).toBeInTheDocument()
    expect(screen.getAllByText('1 · 33%')).toHaveLength(3)
    expect(screen.getByText(/Хамгийн их эрсдэл:/)).toBeInTheDocument()
    expect(screen.getByText('85/100')).toBeInTheDocument()
    expect(screen.getByText(/· Өндөр ХХК/)).toBeInTheDocument()
  })

  it('counts ai_suggested and missing_in_internal rows as attention', () => {
    const items: ItemRow[] = [
      makeRow({ row_id: 1, category: 'ai_suggested', risk_score: 75 }),
      makeRow({ row_id: 2, category: 'missing_in_internal', risk_score: 20 }),
      makeRow({ row_id: 3, category: 'aggregate_matched', risk_score: 95 }),
    ]
    render(<RiskPanel items={items} />)
    expect(screen.getByText(/Анхаарал шаардсан 2 мөр/)).toBeInTheDocument()
    expect(screen.getAllByText('1 · 50%')).toHaveLength(2)
  })
})