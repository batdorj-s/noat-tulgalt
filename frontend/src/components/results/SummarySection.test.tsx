import { describe, expect, it } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import { SummarySection } from './SummarySection'
import type { Summary } from '../../api/types'

const summary: Summary = {
  total_matched_count: 144,
  aggregate_matched_count: 0,
  ai_matched_count: 0,
  missing_in_ebarimt_count: 45,
  missing_in_internal_count: 3,
  needs_review_count: 1,
  ai_available: false,
}

function renderWithRouter() {
  return render(
    <BrowserRouter>
      <SummarySection summary={summary} onSelectCategory={() => {}} />
    </BrowserRouter>,
  )
}

describe('SummarySection', () => {
  it('renders all stat cards with correct counts', () => {
    renderWithRouter()
    expect(screen.getAllByText('Таарсан').length).toBeGreaterThan(0)
    expect(screen.getAllByText('144').length).toBeGreaterThan(0)
    expect(screen.getAllByText('И-баримтад байхгүй').length).toBeGreaterThan(0)
    expect(screen.getAllByText('45').length).toBeGreaterThan(0)
  })

  it('calls onSelectCategory when a category legend row is clicked', () => {
    const onSelect = vi.fn()
    render(
      <BrowserRouter>
        <SummarySection summary={summary} onSelectCategory={onSelect} />
      </BrowserRouter>,
    )
    fireEvent.click(screen.getByRole('button', { name: /Дотоодод байхгүй/ }))
    expect(onSelect).toHaveBeenCalledWith('missing_in_internal')
  })

  it('shows the "Юу хийх вэ?" action guide', () => {
    renderWithRouter()
    expect(screen.getByText('Юу хийх вэ?')).toBeInTheDocument()
    expect(screen.getByText(/Хянах шаардлагатай \(1\)/)).toBeInTheDocument()
  })
})