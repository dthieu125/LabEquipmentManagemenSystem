export type ExchangeFileFormat = 'csv' | 'xlsx'
export type DataExchangeJobStatus =
  | 'validating'
  | 'preview_ready'
  | 'queued'
  | 'processing'
  | 'completed'
  | 'failed'

export type ImportMode = 'create_only' | 'update_only' | 'upsert' | 'skip_duplicates'

export interface ImportSummary {
  total_rows?: number
  previewed_rows?: number
  created?: number
  updated?: number
  skipped?: number
  failed?: number
}

export interface ImportJob {
  id: string
  original_filename: string
  file_format: ExchangeFileFormat
  status: DataExchangeJobStatus
  mode: ImportMode
  source_columns: string[]
  suggested_mapping: Record<string, string>
  column_mapping: Record<string, string>
  preview_rows: Array<Record<string, unknown>>
  summary: ImportSummary
  error_message: string
  has_error_report: boolean
  created_by: string | null
  created_by_email: string | null
  confirmed_at: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface ExportJob {
  id: string
  file_format: ExchangeFileFormat
  status: DataExchangeJobStatus
  filters: Record<string, unknown>
  selected_fields: string[]
  row_count: number
  error_message: string
  has_result_file: boolean
  created_by: string | null
  created_by_email: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface ExchangeFieldOption {
  value: string
  label: string
  group: string
}
