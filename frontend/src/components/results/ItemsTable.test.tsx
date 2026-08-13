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

  it('sorts rows by risk score (desc then asc)', () => {
    render(<ItemsTable items={items} />)
    fireEvent.click(screen.getByRole('button', { name: /Эрсдэл/ }))
    expect(screen.getAllByRole('row')[1]).toHaveTextContent('Эрсдэл ХХК')
    fireEvent.click(screen.getByRole('button', { name: /Эрсдэл/ }))
    const rows = screen.getAllByRole('row')
    expect(rows[rows.length - 1]).toHaveTextContent('Эрсдэл ХХК')
  })

  it('filters rows to only those with delta when toggled', () => {
    render(<ItemsTable items={items} />)
    fireEvent.click(screen.getByLabelText(/Зөрүүтэй л/))
    expect(screen.getByText('Эрсдэл ХХК')).toBeInTheDocument()
    expect(screen.queryByText('Тест ХХК')).not.toBeInTheDocument()
    expect(screen.queryByText('Өөр ХХК')).not.toBeInTheDocument()
  })

  it('shows the matched counterpart row in the modal', async () => {
    const withMatch = makeRow({ matched_with: 2 })
    render(<ItemsTable items={[withMatch, ...items]} />)
    fireEvent.click(screen.getAllByText('Тест ХХК')[0])
    expect(await screen.findByText(/Таарсан мөр/)).toBeInTheDocument()
    expect(screen.getByText(/И-баримт · №2 · Өөр ХХК/)).toBeInTheDocument()
  })

  it('filters rows by customerFilter prop', () => {
    render(<ItemsTable items={items} customerFilter="Тест ХХК" />)
    expect(screen.getAllByText('Тест ХХК').length).toBeGreaterThan(0)
    expect(screen.queryByText('Өөр ХХК')).not.toBeInTheDocument()
  })

  it('shows total amount and delta sums in footer', () => {
    render(<ItemsTable items={items} />)
    expect(screen.getByTestId('footer-amount')).toHaveTextContent('2,500,000.00₮')
    expect(screen.getByTestId('footer-delta')).toHaveTextContent('17,000.00₮')
  })

  it('exports filtered rows as CSV with BOM', async () => {
    const createSpy = vi.fn((_blob: Blob) => 'blob:mock')
    Object.defineProperty(URL, 'createObjectURL', { value: createSpy, configurable: true })
    Object.defineProperty(URL, 'revokeObjectURL', { value: vi.fn(), configurable: true })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    render(<ItemsTable items={items} />)
    fireEvent.change(screen.getByPlaceholderText(/хайх/), { target: { value: 'Тест' } })
    fireEvent.click(screen.getByRole('button', { name: /CSV татах/ }))
    const blob = createSpy.mock.calls[0][0]
    const buf = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result as ArrayBuffer)
      reader.onerror = () => reject(reader.error)
      reader.readAsArrayBuffer(blob)
    })
    const bytes = new Uint8Array(buf)
    expect(bytes[0]).toBe(0xef)
    expect(bytes[1]).toBe(0xbb)
    expect(bytes[2]).toBe(0xbf)
    const text = new TextDecoder().decode(buf)
    expect(text).toContain('Тест ХХК')
    expect(text).not.toContain('Өөр ХХК')
    clickSpy.mockRestore()
  })
})