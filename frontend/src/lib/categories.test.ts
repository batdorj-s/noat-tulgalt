import { describe, expect, it } from 'vitest'
import { CATEGORY_META, CATEGORY_ORDER, categoryMeta, MATCH_STAGE_LABEL, riskLevel, SOURCE_LABEL } from './categories'

describe('CATEGORY_META', () => {
  it('covers every category in CATEGORY_ORDER', () => {
    for (const c of CATEGORY_ORDER) {
      expect(CATEGORY_META[c]).toBeDefined()
      expect(CATEGORY_META[c].hex).toMatch(/^#[0-9a-f]{6}$/i)
      expect(CATEGORY_META[c].dotClass).toBeTruthy()
      expect(CATEGORY_META[c].softClass).toBeTruthy()
      expect(CATEGORY_META[c].label).toBeTruthy()
    }
  })

  it('has unique hex colors per category', () => {
    const hexes = CATEGORY_ORDER.map((c) => CATEGORY_META[c].hex)
    expect(new Set(hexes).size).toBe(hexes.length)
  })
})

describe('categoryMeta', () => {
  it('returns known meta for known category', () => {
    expect(categoryMeta('matched').label).toBe('Таарсан')
  })

  it('returns fallback meta for unknown category without crashing', () => {
    const meta = categoryMeta('unknown_category')
    expect(meta.label).toBe('unknown_category')
    expect(meta.hex).toBe('#94a3b8')
  })
})

describe('matchStageLabel', () => {
  it('maps all backend stages to Mongolian labels', () => {
    expect(MATCH_STAGE_LABEL.exact).toBe('Яг таарсан')
    expect(MATCH_STAGE_LABEL.ddtd_exact).toBe('ДДТД таарсан')
    expect(MATCH_STAGE_LABEL.tolerance).toBe('Хүлцэлтэй таарсан')
    expect(MATCH_STAGE_LABEL.aggregate).toBe('Нийгтлэн таарсан')
    expect(MATCH_STAGE_LABEL.ai_fuzzy).toBe('AI санал')
    expect(MATCH_STAGE_LABEL.none).toBe('Тохироогүй')
  })
})

describe('sourceLabel', () => {
  it('maps both sources to Mongolian labels', () => {
    expect(SOURCE_LABEL.internal).toBe('Дотоод бүртгэл')
    expect(SOURCE_LABEL.ebarimt).toBe('И-баримт')
  })
})

describe('riskLevel', () => {
  it('returns high risk for scores >= 70', () => {
    expect(riskLevel(85).label).toBe('Өндөр эрсдэл')
    expect(riskLevel(70).label).toBe('Өндөр эрсдэл')
  })

  it('returns medium risk for scores 40-69', () => {
    expect(riskLevel(55).label).toBe('Дунд эрсдэл')
    expect(riskLevel(40).label).toBe('Дунд эрсдэл')
  })

  it('returns low risk for scores < 40', () => {
    expect(riskLevel(10).label).toBe('Бага эрсдэл')
    expect(riskLevel(0).label).toBe('Бага эрсдэл')
  })
})