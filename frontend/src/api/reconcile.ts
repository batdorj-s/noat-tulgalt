import { apiClient } from './client'
import type {
  AiExplainResponse,
  FilePreviewInfo,
  JobStatus,
  PreviewResponse,
  ReconcileParams,
  ReconcileResult,
} from './types'

/** Multipart FormData-д файлуудыг хавсаргах туслах */
function filesToFormData(internal: File, ebarimt: File, params: ReconcileParams): FormData {
  const fd = new FormData()
  fd.append('internal_file', internal)
  fd.append('ebarimt_file', ebarimt)
  fd.append('tolerance_amount', String(params.toleranceAmount))
  fd.append('tolerance_days', String(params.toleranceDays))
  fd.append('enable_ai_matching', String(params.enableAi))
  if (params.dateFrom) fd.append('date_from', params.dateFrom)
  if (params.dateTo) fd.append('date_to', params.dateTo)
  return fd
}

export async function previewFiles(internal: File, ebarimt: File): Promise<PreviewResponse> {
  const fd = filesToFormData(internal, ebarimt, {
    toleranceAmount: 5,
    toleranceDays: 1,
    enableAi: true,
  })
  const res = await apiClient.post<PreviewResponse>('/api/v1/preview', fd)
  return res.data
}

export async function startReconcile(
  internal: File,
  ebarimt: File,
  params: ReconcileParams,
): Promise<{ job_id: string }> {
  const fd = filesToFormData(internal, ebarimt, params)
  const res = await apiClient.post<{ status: string; job_id: string }>('/api/v1/reconcile', fd)
  return res.data
}

export async function fetchJobStatus(jobId: string): Promise<JobStatus> {
  const res = await apiClient.get<JobStatus>(`/api/v1/status/${jobId}`)
  return res.data
}

export async function fetchResult(jobId: string): Promise<ReconcileResult> {
  const res = await apiClient.get<ReconcileResult>(`/api/v1/result/${jobId}`)
  return res.data
}

export async function exportExcel(jobId: string): Promise<Blob> {
  const fd = new FormData()
  fd.append('job_id', jobId)
  const res = await apiClient.post<Blob>('/api/v1/export', fd, { responseType: 'blob' })
  return res.data
}

export async function explainRow(record: Record<string, unknown>): Promise<AiExplainResponse> {
  const res = await apiClient.post<AiExplainResponse>('/api/v1/ai/explain', { record })
  return res.data
}

export function previewFromFiles(
  internalInfo: FilePreviewInfo | null,
  ebarimtInfo: FilePreviewInfo | null,
): PreviewResponse {
  return {
    status: 'ok',
    files: {
      internal: internalInfo ?? { columns: {}, row_count: 0, date_range: [null, null], total_amount: 0, warnings: [], issues: [] },
      ebarimt: ebarimtInfo ?? { columns: {}, row_count: 0, date_range: [null, null], total_amount: 0, warnings: [], issues: [] },
    },
  }
}
