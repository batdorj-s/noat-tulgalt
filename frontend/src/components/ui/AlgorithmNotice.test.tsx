import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AlgorithmNotice } from './AlgorithmNotice'

const STEPS = ['ДДТД', 'Яг таарал', 'Хүлцэлтэй', 'Нийгтлэн', 'AI']

describe('AlgorithmNotice', () => {
  it('renders the title', () => {
    render(<AlgorithmNotice />)
    expect(screen.getByText('Тулгалтын алгоритм')).toBeInTheDocument()
  })

  it('renders all five steps in order', () => {
    render(<AlgorithmNotice />)
    const list = screen.getByRole('list')
    const text = list.textContent ?? ''
    let last = -1
    for (const label of STEPS) {
      const idx = text.indexOf(label)
      expect(idx).toBeGreaterThan(last)
      last = idx
    }
  })

  it('shows the explanatory subtitle in hero variant', () => {
    render(<AlgorithmNotice variant="hero" />)
    expect(screen.getByText(/шатлалаар автоматаар тулгалт хийгдэнэ/)).toBeInTheDocument()
  })

  it('omits the subtitle in compact variant', () => {
    render(<AlgorithmNotice variant="compact" />)
    expect(screen.queryByText(/шатлалаар автоматаар тулгалт хийгдэнэ/)).not.toBeInTheDocument()
  })
})
