import { describe, expect, it, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { CustomerTable } from './CustomerTable'
import type { CustomerComparisonRow } from '../../api/types'

const rows: CustomerComparisonRow[] = [
  { company_name: 'Тест ХХК', internal_count: 2, internal_total: 1000000, ebarimt_count: 1, ebarimt_total: 950000, diff: 50000 },
  { company_name: 'Өөр ХХК', internal_count: 1, internal_total: 500000, ebarimt_count: 2, ebarimt_total: 510000, diff: -10000 },
]

describe('CustomerTable', () => {
  it('renders customer rows', () => {
    render(<CustomerTable rows={rows} />)
    expect(screen.getByText('Тест ХХК')).toBeInTheDocument()
    expect(screen.getByText('Өөр ХХК')).toBeInTheDocument()
  })

  it('calls onSelectCustomer when customer name clicked', () => {
    const onSelect = vi.fn()
    render(<CustomerTable rows={rows} onSelectCustomer={onSelect} />)
    fireEvent.click(screen.getByRole('button', { name: 'Тест ХХК' }))
    expect(onSelect).toHaveBeenCalledWith('Тест ХХК')
  })
})
