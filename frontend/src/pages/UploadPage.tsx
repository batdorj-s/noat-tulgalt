import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, CheckCircle2, Eye, FileWarning, Play, Settings2 } from 'lucide-react'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ProgressBar } from '../components/ui/ProgressBar'
import { FileDropzone } from '../components/upload/FileDropzone'
import { ParamsForm, toReconcileParams, type ParamsFormState } from '../components/upload/ParamsForm'
import { useJobPolling } from '../hooks/useJobPolling'
import { previewFiles, startReconcile } from '../api/reconcile'
import type { PreviewResponse } from '../api/types'
import { formatMnt, formatDate, formatCount } from '../lib/format'

const STAGE_LABEL: Record<string, string> = {
  clean: 'Файл цэвэрлэж байна…',
  matching: 'Тулгалт хийж байна…',
  ai: 'AI тайлбар бэлдэж байна…',
  done: 'Дууслаа',
}

export function UploadPage() {
  const [internalFile, setInternalFile] = useState<File | null>(null)
  const [ebarimtFile, setEbarimtFile] = useState<File | null>(null)
  const [params, setParams] = useState<ParamsFormState>({
    toleranceAmount: 5,
    toleranceDays: 1,
    enableAi: true,
    dateFrom: '',
    dateTo: '',
  })
  const [preview, setPreview] = useState<PreviewResponse | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [jobError, setJobError] = useState<string | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const [submitError, setSubmitError] = useState<string | null>(null)

  const { status, start, isPolling } = useJobPolling((id) => {
    setJobId(id)
  })

  const canStart = internalFile !== null && ebarimtFile !== null && !isPolling
  const canPreview = internalFile !== null && ebarimtFile !== null && !isPolling

  const handlePreview = useCallback(async () => {
    if (!internalFile || !ebarimtFile) return
    setPreviewLoading(true)
    setJobError(null)
    try {
      const res = await previewFiles(internalFile, ebarimtFile)
      setPreview(res)
    } catch (err) {
      setJobError(err instanceof Error ? err.message : 'Preview авахад алдаа гарлаа')
    } finally {
      setPreviewLoading(false)
    }
  }, [internalFile, ebarimtFile])

  const handleStart = useCallback(async () => {
    if (!internalFile || !ebarimtFile) return
    setSubmitError(null)
    setPreview(null)
    try {
      const { job_id } = await startReconcile(internalFile, ebarimtFile, toReconcileParams(params))
      setJobId(job_id)
      start(job_id)
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Тулгалт эхлүүлэхэд алдаа гарлаа')
    }
  }, [internalFile, ebarimtFile, params, start])

  const previewInfo = preview?.files

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 lg:py-12">
      <header className="mb-8 text-center">
        <h1 className="text-2xl font-bold text-text-primary sm:text-3xl">НӨАТ-ын тулгалт</h1>
        <p className="mx-auto mt-2 max-w-xl text-sm text-text-muted sm:text-base">
          Дотоод нягтлан бодох бүртгэл ба И-баримтын өгөгдлийг автоматаар харьцуулан зөрүүг илрүүлэх систем
        </p>
      </header>

      <Card className="mb-4" title="1 · Файлуудаа оруулна уу" subtitle="Хоёр талын файлыг сонгоно (xlsx, xlsm, csv)">
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <FileDropzone
            label="Дотоод бүртгэл"
            hint="Байгууллагын дотоод бүртгэлийн Excel файл"
            file={internalFile}
            onFile={setInternalFile}
          />
          <FileDropzone
            label="И-баримт"
            hint="Татварын И-баримтын системийн экспорт"
            file={ebarimtFile}
            onFile={setEbarimtFile}
          />
        </div>
      </Card>

      <Card className="mb-4" title="2 · Тулгалтын тохиргоо" subtitle="Хүлцэл болон AI тохиргоог хянах боломжтой" padded>
        <ParamsForm initial={params} disabled={isPolling} onChange={setParams} />
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" icon={<Eye className="size-4" />} disabled={!canPreview} loading={previewLoading} onClick={() => void handlePreview()}>
          Preview
        </Button>
        <Button icon={<Play className="size-4" />} disabled={!canStart} loading={isPolling} onClick={() => void handleStart()}>
          Тулгалт эхлүүлэх
        </Button>
        {jobId && status?.status === 'done' && (
          <Link to={`/results/${jobId}`}>
            <Button variant="success" icon={<ArrowRight className="size-4" />}>
              Үр дүнг үзэх
            </Button>
          </Link>
        )}
      </div>

      {(jobError || submitError) && (
        <div className="mt-4">
          <Alert tone="danger" title="Алдаа гарлаа">
            {jobError ?? submitError}
          </Alert>
        </div>
      )}

      {isPolling && status && (
        <div className="mt-6">
          <Card title="Тулгалт боловсруулж байна" padded>
            <ProgressBar
              value={status.progress ?? 0}
              label={STAGE_LABEL[status.stage ?? ''] ?? 'Боловсруулж байна…'}
              stage={status.stage}
            />
          </Card>
        </div>
      )}

      {previewInfo && (
        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
          {(['internal', 'ebarimt'] as const).map((side) => {
            const info = previewInfo[side]
            const label = side === 'internal' ? 'Дотоод бүртгэл' : 'И-баримт'
            return (
              <Card key={side} title={`${label} — Preview`} padded>
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <dt className="text-xs text-text-muted">Мөрийн тоо</dt>
                    <dd className="tnum mt-0.5 font-semibold">{formatCount(info.row_count)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-text-muted">Нийт дүн</dt>
                    <dd className="tnum mt-0.5 font-semibold">{formatMnt(info.total_amount)}₮</dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-xs text-text-muted">Огнооны хүрээ</dt>
                    <dd className="tnum mt-0.5">
                      {info.date_range[0] ? formatDate(info.date_range[0]) : '—'} —{' '}
                      {info.date_range[1] ? formatDate(info.date_range[1]) : '—'}
                    </dd>
                  </div>
                </dl>
                {info.warnings.length > 0 && (
                  <div className="mt-3 flex items-start gap-2 rounded-lg bg-warning-soft px-3 py-2 text-xs text-text-secondary">
                    <FileWarning className="mt-0.5 size-3.5 shrink-0 text-warning" aria-hidden="true" />
                    <ul className="list-inside list-disc space-y-0.5">
                      {info.warnings.slice(0, 5).map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                      {info.warnings.length > 5 && <li>…бусад {info.warnings.length - 5} анхааруулга</li>}
                    </ul>
                  </div>
                )}
                {info.issues.length > 0 && (
                  <div className="mt-2 flex items-start gap-2 rounded-lg bg-danger-soft px-3 py-2 text-xs text-text-secondary">
                    <FileWarning className="mt-0.5 size-3.5 shrink-0 text-danger" aria-hidden="true" />
                    <span>
                      {info.issues.length} мөрөнд асуудал илэрсэн — файлаа шалгана уу
                    </span>
                  </div>
                )}
                {info.warnings.length === 0 && info.issues.length === 0 && (
                  <div className="mt-3 flex items-center gap-2 rounded-lg bg-success-soft px-3 py-2 text-xs text-text-secondary">
                    <CheckCircle2 className="size-3.5 text-success" aria-hidden="true" />
                    Файл хэвийн уншигдлаа
                  </div>
                )}
              </Card>
            )
          })}
        </div>
      )}

      {status?.status === 'error' && (
        <div className="mt-4">
          <Alert tone="danger" title="Тулгалт амжилтгүй боллоо">
            {status.message ?? status.error_code ?? 'Тодорхойгүй алдаа'}
          </Alert>
        </div>
      )}

      <footer className="mt-10 flex items-center justify-center gap-2 text-xs text-text-muted">
        <Settings2 className="size-3.5" aria-hidden="true" />
        Тулгалтын алгоритм: ДДТД → Яг таарал → Хүлцэлтэй → Нийгтлэн → AI
      </footer>
    </div>
  )
}
