import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, FileSpreadsheet, RefreshCw } from 'lucide-react'
import { Alert } from '../components/ui/Alert'
import { AlgorithmNotice } from '../components/ui/AlgorithmNotice'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Spinner } from '../components/ui/Spinner'
import { SummarySection } from '../components/results/SummarySection'
import { BalancePanel } from '../components/results/BalancePanel'
import { VatReturnCard } from '../components/results/VatReturnCard'
import { RiskPanel } from '../components/results/RiskPanel'
import { MonthlyChart } from '../components/results/MonthlyChart'
import { CustomerTable } from '../components/results/CustomerTable'
import { ItemsTable } from '../components/results/ItemsTable'
import { exportExcel, fetchResult } from '../api/reconcile'
import type { ReconcileResult } from '../api/types'
import { formatMnt } from '../lib/format'

type LoadingState =
  | { kind: 'loading' }
  | { kind: 'processing'; progress: number; stage: string }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; result: ReconcileResult }

export function ResultsPage() {
  const { jobId = '' } = useParams<{ jobId: string }>()
  const [state, setState] = useState<LoadingState>({ kind: 'loading' })
  const [category, setCategory] = useState<string | undefined>(undefined)
  const [customer, setCustomer] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setState({ kind: 'loading' })
    try {
      const r = await fetchResult(jobId)
      if (r.status === 'success' && r.data?.items) {
        setState({ kind: 'ready', result: r })
      } else if (r.status === 'processing' || r.status === 'queued') {
        setState({ kind: 'processing', progress: r.progress ?? 0, stage: r.message ?? '' })
        window.setTimeout(() => void load(), 1500)
      } else if (r.status === 'error') {
        setState({ kind: 'error', message: r.message ?? 'Тулгалт амжилтгүй болсон' })
      } else {
        setState({ kind: 'error', message: 'Үр дүнгийн мэдээлэл буруу байна' })
      }
    } catch (err) {
      setState({ kind: 'error', message: err instanceof Error ? err.message : 'Үр дүн авахад алдаа гарлаа' })
    }
  }, [jobId])

  useEffect(() => {
    void load()
  }, [load])

  const handleExport = useCallback(async () => {
    setExporting(true)
    setExportError(null)
    try {
      const blob = await exportExcel(jobId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `tulgalt_${jobId}.xlsx`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Excel татахад алдаа гарлаа')
    } finally {
      setExporting(false)
    }
  }, [jobId])

  const aggregateTotals = useMemo(() => {
    if (state.kind !== 'ready') return null
    const sum = (rows: { total: number }[]) => rows.reduce((acc, r) => acc + (Number(r.total) || 0), 0)
    return {
      internal: sum(state.result.aggregate.internal.months),
      ebarimt: sum(state.result.aggregate.ebarimt.months),
    }
  }, [state])

  if (state.kind === 'loading') {
    return (
      <div className="flex min-h-96 flex-col items-center justify-center gap-3">
        <Spinner size="lg" />
        <p className="text-sm text-text-muted">Үр дүнг ачаалж байна…</p>
      </div>
    )
  }

  if (state.kind === 'processing') {
    return (
      <div className="mx-auto flex min-h-96 max-w-md flex-col items-center justify-center gap-4 text-center">
        <Spinner size="lg" />
        <div>
          <p className="font-medium text-text-primary">Тулгалт боловсруулж байна…</p>
          <p className="mt-1 text-sm text-text-muted">{state.stage || 'Түр хүлээнэ үү'}</p>
        </div>
        <Button variant="secondary" onClick={() => void load()}>
          <RefreshCw className="size-4" />
          Одоо шалгах
        </Button>
      </div>
    )
  }

  if (state.kind === 'error') {
    return (
      <div className="mx-auto max-w-lg px-4 py-16">
        <Alert tone="danger" title="Үр дүн авах боломжгүй">
          {state.message}
        </Alert>
        <div className="mt-4 flex gap-3">
          <Link to="/">
            <Button variant="secondary" icon={<ArrowLeft className="size-4" />}>
              Буцах
            </Button>
          </Link>
          <Button onClick={() => void load()}>
            <RefreshCw className="size-4" />
            Дахин оролдох
          </Button>
        </div>
      </div>
    )
  }

  const { result } = state

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-6 lg:py-8">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/" aria-label="Буцах">
            <Button variant="ghost" size="sm" icon={<ArrowLeft className="size-4" />}>
              Буцах
            </Button>
          </Link>
          <div>
            <h1 className="text-xl font-bold text-text-primary sm:text-2xl">Тулгалтын үр дүн</h1>
            <p className="text-xs text-text-muted">
              Job ID: <span className="tnum">{jobId}</span> · нийт{' '}
              <span className="tnum">{result.data.items.length}</span> мөр
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {exportError && <span className="text-xs text-danger">{exportError}</span>}
          <Button onClick={() => void handleExport()} loading={exporting} icon={<Download className="size-4" />}>
            Excel татах
          </Button>
        </div>
      </header>

      <div className="mb-5 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
        <span className="flex items-center gap-2 text-text-secondary">
          <FileSpreadsheet className="size-4 text-text-muted" aria-hidden="true" />
          Дотоод нийт: <span className="tnum font-semibold">{formatMnt(aggregateTotals?.internal ?? 0)}₮</span>
        </span>
        <span className="flex items-center gap-2 text-text-secondary">
          И-баримт нийт: <span className="tnum font-semibold">{formatMnt(aggregateTotals?.ebarimt ?? 0)}₮</span>
        </span>
      </div>

      <div className="mb-5">
        <AlgorithmNotice variant="compact" />
      </div>

      <SummarySection summary={result.summary} onSelectCategory={setCategory} />

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <BalancePanel balance={result.balance} />
        <VatReturnCard vatReturn={result.aggregate.vat_return} />
        <RiskPanel items={result.data.items} />
      </div>

      <Card className="mt-4" title="Сарлаг нэгтгэл" subtitle="Дотоод бүртгэл ба И-баримтын дүнг сараар харьцуулалт">
        <MonthlyChart internal={result.aggregate.internal} ebarimt={result.aggregate.ebarimt} />
      </Card>

      <Card
        className="mt-4"
        title="Харилцагчаар харьцуулалт"
        subtitle="Дүнгийн зөрүүгээр эрэмбэлсэн — зөрүү ихтэй харилцагчдыг анхаарна уу"
      >
        <CustomerTable rows={result.aggregate.customer_comparison} onSelectCustomer={setCustomer} />
      </Card>

      <Card className="mt-4" title="Мөрийн дэлгэрэнгүй" padded={false}>
        <div className="p-4 pb-1">
          <p className="text-xs text-text-muted">
            Мөр тус бүр дээр дарж AI тайлбар, дэлгэрэнгүй мэдээллийг үзнэ үү
          </p>
        </div>
        <div className="p-4">
          <ItemsTable items={result.data.items} initialCategory={category} customerFilter={customer} onClearCustomerFilter={() => setCustomer(null)} />
        </div>
      </Card>
    </div>
  )
}