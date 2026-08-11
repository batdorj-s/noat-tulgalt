import type { ReactNode } from 'react'

interface TabsProps<T extends string> {
  tabs: { key: T; label: ReactNode; count?: number }[]
  active: T
  onChange: (key: T) => void
}

export function Tabs<T extends string>({ tabs, active, onChange }: TabsProps<T>) {
  return (
    <div role="tablist" aria-label="Ангилал" className="flex flex-wrap gap-1 border-b border-border">
      {tabs.map((tab) => {
        const isActive = tab.key === active
        return (
          <button
            key={tab.key}
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.key)}
            className={`-mb-px cursor-pointer rounded-t-lg border-b-2 px-3.5 py-2 text-sm font-medium transition-colors ${
              isActive
                ? 'border-primary text-primary'
                : 'border-transparent text-text-muted hover:text-text-primary'
            }`}
          >
            {tab.label}
            {typeof tab.count === 'number' && (
              <span
                className={`tnum ml-1.5 rounded-full px-1.5 py-0.5 text-[11px] ${
                  isActive ? 'bg-primary-soft text-primary' : 'bg-surface-alt text-text-muted'
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
