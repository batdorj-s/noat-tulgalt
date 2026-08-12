import { describe, expect, it, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { ItemsTable } from './ItemsTable'
import type { ItemRow } from '../../api/types'

vi.mock('../../api/reconcile', () => ({
  explainRow: vi.fn().mockResolvedValue({
    status: 'ok',
    explanation: 'ДДТД ашиглан яг таарсан',
    suggested_action: 'Баталгаажуулах',
    confidence: 0.98,
  }),
}))

function makeRow(overrides: Partial<ItemRow> = {}): ItemRow {
  return {
    row_id: 1,
    source: 'internal',
    category: 'matched',
    match_stage: 'exact',
    matched_with: null,
    delta_amount: 0,
    delta_days: 0,
    note: '',
    tags: [],
    risk_score: 10,
    doc_id: 'ДДТД1234567',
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

const items: ItemRow[] = [
  makeRow(),
  makeRow({ row_id: 2, source: 'ebarimt', category: 'missing_in_internal', match_stage: 'none', amount: 500000, doc_id: null, registry: 'УБ20250102', date: '2025-02-10', company_name: 'Өөр ХХК' }),
  makeRow({ row_id: 3, source: 'internal', category: 'needs_review', match_stage: 'ddtd_exact', delta_amount: 17000, risk_score: 75, company_name: 'Эрсдэл ХХК' }),
]

describe('ItemsTable', () => {
  it('renders all rows on the Бүгд tab', () => {
    render(<ItemsTable items={items} />)
    expect(screen.getByText('Тест ХХК')).toBeInTheDocument()
    expect(screen.getByText('Өөр ХХК')).toBeInTheDocument()
    expect(screen.getByText('Эрсдэл ХХК')).toBeInTheDocument()
  })

  it('shows per-category counts in tabs', () => {
    render(<ItemsTable items={items} />)
    expect(screen.getByRole('tab', { name: /Бүгд/ })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /Таарсан/ })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /Хянах шаардлагатай/ })).toBeInTheDocument()
  })

  it('filters rows by category tab', () => {
    render(<ItemsTable items={items} />)
    fireEvent.click(screen.getByRole('tab', { name: /Таарсан/ }))
    expect(screen.getByText('Тест ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Өөр ХХК')).not.toBeInTheDocument()
  })

  it('filters rows by search query', () => {
    render(<ItemsTable items={items} />)
    fireEvent.change(screen.getByPlaceholderText(/хайх/), { target: { value: 'Эрсдэл' } })
    expect(screen.getByText('Эрсдэл ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Тест ХХК')).not.toBeInTheDocument()
  })

  it('filters rows by date search', () => {
    render(<ItemsTable items={items} />)
    fireEvent.change(screen.getByPlaceholderText(/хайх/), { target: { value: '2025.02.10' } })
    expect(screen.getByText('Өөр ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Тест ХХК')).not.toBeInTheDocument()
  })

  it('filters rows by amount search', () => {
    render(<ItemsTable items={items} />)
    fireEvent.change(screen.getByPlaceholderText(/хайх/), { target: { value: '500000' } })
    expect(screen.getByText('Өөр ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Тест ХХК')).not.toBeInTheDocument()
  })

  it('shows source file row number column', () => {
    render(<ItemsTable items={items} />)
    expect(screen.getByRole('columnheader', { name: /Эх файлын мөр/ })).toBeInTheDocument()
    expect(screen.getByText('Дотоод бүртгэл · №1')).toBeInTheDocument()
    expect(screen.getByText('И-баримт · №2')).toBeInTheDocument()
  })

  it('filters rows by source row number', () => {
    const row99 = makeRow({ row_id: 99, company_name: 'Онцгой ХХК' })
    render(<ItemsTable items={[row99, ...items]} />)
    fireEvent.change(screen.getByPlaceholderText(/хайх/), { target: { value: '99' } })
    expect(screen.getByText('Онцгой ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Тест ХХК')).not.toBeInTheDocument()
  })

  it('opens the AI explain modal when a row is clicked', async () => {
    render(<ItemsTable items={items} />)
    fireEvent.click(screen.getByText('Тест ХХК'))
    expect(await screen.findByText('AI тайлбар')).toBeInTheDocument()
    expect(await screen.findByText('ДДТД ашиглан яг таарсан')).toBeInTheDocument()
  })

  it('shows the row risk badge', () => {
    render(<ItemsTable items={items} />)
    expect(screen.getByText('Өндөр эрсдэл')).toBeInTheDocument()
  })

  it('renders duplicate (source, row_id) rows only once', () => {
    const dupItems: ItemRow[] = [
      makeRow(),
      makeRow({ row_id: 1, source: 'internal', category: 'missing_in_internal' }),
      makeRow({ row_id: 1, source: 'internal' }),
    ]
    render(<ItemsTable items={dupItems} />)
    expect(screen.getAllByText('Тест ХХК')).toHaveLength(1)
    const allTab = screen.getByRole('tab', { name: /Бүгд/ })
    expect(allTab).toBeInTheDocument()
    expect(screen.queryByText(/Нийт/)).toHaveTextContent('Нийт 1 мөр')
  })
})