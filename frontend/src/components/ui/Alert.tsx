import { AlertCircle, CheckCircle2, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

type Tone = 'info' | 'success' | 'warning' | 'danger'

interface AlertProps {
  tone?: Tone
  title?: ReactNode
  children?: ReactNode
}

const toneMap: Record<Tone, { icon: ReactNode; classes: string; iconColor: string }> = {
  info: {
    icon: <Info className="size-4" />,
    classes: 'border-info/40 bg-info-soft text-text-primary',
    iconColor: 'text-info',
  },
  success: {
    icon: <CheckCircle2 className="size-4" />,
    classes: 'border-success/40 bg-success-soft text-text-primary',
    iconColor: 'text-success',
  },
  warning: {
    icon: <TriangleAlert className="size-4" />,
    classes: 'border-warning/40 bg-warning-soft text-text-primary',
    iconColor: 'text-warning',
  },
  danger: {
    icon: <AlertCircle className="size-4" />,
    classes: 'border-danger/40 bg-danger-soft text-text-primary',
    iconColor: 'text-danger',
  },
}

export function Alert({ tone = 'info', title, children }: AlertProps) {
  const t = toneMap[tone]
  return (
    <div role="alert" className={`flex gap-3 rounded-lg border px-4 py-3 ${t.classes}`}>
      <span className={`mt-0.5 shrink-0 ${t.iconColor}`} aria-hidden="true">
        {t.icon}
      </span>
      <div className="min-w-0">
        {title && <p className="text-sm font-semibold">{title}</p>}
        {children && <div className="text-sm text-text-secondary">{children}</div>}
      </div>
    </div>
  )
}
