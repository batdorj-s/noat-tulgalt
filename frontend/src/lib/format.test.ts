import { describe, expect, it } from 'vitest'
import {
  formatCount,
  formatDate,
  formatDeltaAmount,
  formatFileSize,
  formatMnt,
  formatMntShort,
  formatMonth,
  formatPercent,
} from './format'

describe('formatMnt', () => {
  it('formats with thousand separators and 2 decimals', () => {
    expect(formatMnt(118520011.97)).toBe('118,520,011.97')
  })

  it('handles null, undefined and NaN as em-dash', () => {
    expect(formatMnt(null)).toBe('—')
    expect(formatMnt(undefined)).toBe('—')
    expect(formatMnt(Number.NaN)).toBe('—')
  })

  it('rounds to 2 decimals', () => {
    expect(formatMnt(1.005)).toBe('1.01')
  })

  it('handles negative values', () => {
    expect(formatMnt(-1234.5)).toBe('-1,234.50')
  })
})

describe('formatMntShort', () => {
  it('formats millions and thousands', () => {
    expect(formatMntShort(120000000)).toBe('120.0 сая')
    expect(formatMntShort(3500)).toBe('4 мянга')
    expect(formatMntShort(125.5)).toBe('125.50')
  })

  it('handles null as em-dash', () => {
    expect(formatMntShort(null)).toBe('—')
  })
})

describe('formatPercent', () => {
  it('formats with default digit count', () => {
    expect(formatPercent(87.25)).toBe('87.3%')
  })

  it('supports custom digits', () => {
    expect(formatPercent(87.35, 2)).toBe('87.35%')
  })
})

describe('formatDate', () => {
  it('converts ISO date to dot format', () => {
    expect(formatDate('2025-01-15')).toBe('2025.01.15')
  })

  it('returns raw value for unknown formats', () => {
    expect(formatDate('01/15/2025')).toBe('01/15/2025')
    expect(formatDate(null)).toBe('—')
  })
})

describe('formatMonth', () => {
  it('converts YYYY-MM to Mongolian month label', () => {
    expect(formatMonth('2025-01')).toBe('2025 оны Нэг сар')
    expect(formatMonth('2025-12')).toBe('2025 оны Арванхоёр сар')
  })
})

describe('formatDeltaAmount', () => {
  it('formats zero, positive and negative deltas', () => {
    expect(formatDeltaAmount(0)).toBe('0.00₮')
    expect(formatDeltaAmount(5000)).toBe('+5,000.00₮')
    expect(formatDeltaAmount(-5000)).toBe('−5,000.00₮')
  })
})

describe('formatCount', () => {
  it('formats with thousand separators', () => {
    expect(formatCount(587)).toBe('587')
    expect(formatCount(1234567)).toBe('1,234,567')
  })
})

describe('formatFileSize', () => {
  it('formats bytes, KB and MB', () => {
    expect(formatFileSize(512)).toBe('512 B')
    expect(formatFileSize(2048)).toBe('2 KB')
    expect(formatFileSize(5 * 1024 * 1024)).toBe('5.0 MB')
  })
})