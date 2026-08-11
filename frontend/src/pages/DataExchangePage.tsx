import {
  CheckCircleOutlined,
  CloudDownloadOutlined,
  CloudUploadOutlined,
  FileExcelOutlined,
  FileTextOutlined,
  ReloadOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import {
  Alert,
  Button,
  Card,
  Col,
  Input,
  message,
  Radio,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
} from 'antd'
import type { UploadFile } from 'antd/es/upload/interface'
import { useCallback, useEffect, useMemo, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import type {
  DataExchangeJobStatus,
  ExchangeFieldOption,
  ExchangeFileFormat,
  ExportJob,
  ImportJob,
  ImportMode,
} from '../types/dataExchange'
import {
  equipmentStatusOptions,
  type EquipmentCategory,
  type EquipmentStatus,
} from '../types/inventory'

const { Dragger } = Upload
const { Paragraph, Text, Title } = Typography

interface DataExchangePageProps {
  initialTab: 'import' | 'export'
}

interface GroupedOption {
  label: string
  options: Array<{ value: string; label: string }>
}

const defaultExportFields = [
  'equipment_id',
  'name',
  'category',
  'manufacturer',
  'model',
  'serial_number',
  'status',
  'location',
  'owner_email',
]

const statusPresentation: Record<
  DataExchangeJobStatus,
  { label: string; color: string }
> = {
  validating: { label: 'Validating', color: 'processing' },
  preview_ready: { label: 'Preview Ready', color: 'blue' },
  queued: { label: 'Queued', color: 'default' },
  processing: { label: 'Processing', color: 'processing' },
  completed: { label: 'Completed', color: 'success' },
  failed: { label: 'Failed', color: 'error' },
}

const importModeOptions: Array<{ value: ImportMode; label: string; description: string }> = [
  { value: 'upsert', label: 'Create or update', description: 'Create missing IDs and update existing IDs.' },
  { value: 'create_only', label: 'Create only', description: 'Reject rows whose Equipment ID already exists.' },
  { value: 'update_only', label: 'Update only', description: 'Reject rows whose Equipment ID does not exist.' },
  { value: 'skip_duplicates', label: 'Skip duplicates', description: 'Create new IDs and skip existing IDs.' },
]

function groupOptions(options: ExchangeFieldOption[]): GroupedOption[] {
  const groups = new Map<string, Array<{ value: string; label: string }>>()
  for (const option of options) {
    const group = groups.get(option.group) ?? []
    group.push({ value: option.value, label: option.label })
    groups.set(option.group, group)
  }
  return Array.from(groups, ([label, grouped]) => ({ label, options: grouped }))
}

function customFieldKeyFromHeader(header: string): string {
  return header.toLowerCase().replace(/[^a-z0-9]+/g, '')
}

function mappingOptionsForColumn(
  options: GroupedOption[],
  source: string,
): GroupedOption[] {
  const key = customFieldKeyFromHeader(source)
  if (!key) return options
  const alreadyOffered = options.some((group) =>
    group.options.some((option) => option.value === `custom.${key}`),
  )
  if (alreadyOffered) return options
  return [
    ...options,
    {
      label: 'New custom fields',
      options: [{ value: `custom.${key}`, label: `Create new field "${source}"` }],
    },
  ]
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (Array.isArray(value)) return value.join('; ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function JobStatusTag({ status }: { status: DataExchangeJobStatus }) {
  const presentation = statusPresentation[status]
  return <Tag color={presentation.color}>{presentation.label}</Tag>
}

async function waitForJob<T extends { status: DataExchangeJobStatus }>(path: string): Promise<T> {
  for (let attempt = 0; attempt < 90; attempt += 1) {
    const response = await apiClient.get<T>(path)
    if (['preview_ready', 'completed', 'failed'].includes(response.data.status)) {
      return response.data
    }
    await new Promise((resolve) => window.setTimeout(resolve, 1000))
  }
  throw new Error('The background job did not finish within the expected time.')
}

async function downloadAuthenticated(path: string, fallbackName: string): Promise<void> {
  const response = await apiClient.get<Blob>(path, { responseType: 'blob' })
  const disposition = String(response.headers['content-disposition'] ?? '')
  const filenameMatch = disposition.match(/filename="?([^";]+)"?/i)
  const filename = filenameMatch?.[1] ?? fallbackName
  const objectUrl = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(objectUrl)
}

export function DataExchangePage({ initialTab }: DataExchangePageProps) {
  const [activeTab, setActiveTab] = useState(initialTab)
  const [imports, setImports] = useState<ImportJob[]>([])
  const [exports, setExports] = useState<ExportJob[]>([])
  const [mappingOptions, setMappingOptions] = useState<ExchangeFieldOption[]>([])
  const [exportFieldOptions, setExportFieldOptions] = useState<ExchangeFieldOption[]>([])
  const [categories, setCategories] = useState<EquipmentCategory[]>([])
  const [loading, setLoading] = useState(true)
  const [fileList, setFileList] = useState<UploadFile[]>([])
  const [selectedImport, setSelectedImport] = useState<ImportJob | null>(null)
  const [columnMapping, setColumnMapping] = useState<Record<string, string>>({})
  const [importMode, setImportMode] = useState<ImportMode>('upsert')
  const [importBusy, setImportBusy] = useState(false)
  const [exportBusy, setExportBusy] = useState(false)
  const [exportFormat, setExportFormat] = useState<ExchangeFileFormat>('xlsx')
  const [selectedExportFields, setSelectedExportFields] = useState<string[]>(defaultExportFields)
  const [exportSearch, setExportSearch] = useState('')
  const [exportCategory, setExportCategory] = useState<string>()
  const [exportStatus, setExportStatus] = useState<EquipmentStatus>()

  useEffect(() => setActiveTab(initialTab), [initialTab])

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [importResponse, exportResponse, mappings, fields, categoryData] = await Promise.all([
        apiClient.get<PaginatedResponse<ImportJob>>('/data-exchange/imports/'),
        apiClient.get<PaginatedResponse<ExportJob>>('/data-exchange/exports/'),
        apiClient.get<ExchangeFieldOption[]>('/data-exchange/imports/mapping-options/'),
        apiClient.get<ExchangeFieldOption[]>('/data-exchange/exports/field-options/'),
        fetchAll<EquipmentCategory>('/inventory/categories/', { ordering: 'name' }),
      ])
      setImports(importResponse.data.results)
      setExports(exportResponse.data.results)
      setMappingOptions(mappings.data)
      setExportFieldOptions(fields.data)
      setCategories(categoryData)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const mappingSelectOptions = useMemo(() => groupOptions(mappingOptions), [mappingOptions])
  const exportSelectOptions = useMemo(() => groupOptions(exportFieldOptions), [exportFieldOptions])

  const replaceImport = (job: ImportJob) => {
    setImports((current) => [job, ...current.filter((item) => item.id !== job.id)])
    setSelectedImport(job)
  }

  const replaceExport = (job: ExportJob) => {
    setExports((current) => [job, ...current.filter((item) => item.id !== job.id)])
  }

  const uploadForPreview = async () => {
    const file = fileList[0]?.originFileObj
    if (!file) {
      message.warning('Select a CSV or Excel file first.')
      return
    }
    setImportBusy(true)
    try {
      const formData = new FormData()
      formData.append('file', file)
      const response = await apiClient.post<ImportJob>('/data-exchange/imports/preview/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const job = ['validating', 'queued', 'processing'].includes(response.data.status)
        ? await waitForJob<ImportJob>(`/data-exchange/imports/${response.data.id}/`)
        : response.data
      replaceImport(job)
      if (job.status === 'preview_ready') {
        setColumnMapping(job.suggested_mapping)
        setImportMode('upsert')
        message.success('Preview is ready. Review the column mapping before importing.')
      } else {
        message.error(job.error_message || 'The import preview failed.')
      }
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setImportBusy(false)
    }
  }

  const confirmImport = async () => {
    if (!selectedImport) return
    setImportBusy(true)
    try {
      const response = await apiClient.post<ImportJob>(
        `/data-exchange/imports/${selectedImport.id}/confirm/`,
        { mode: importMode, column_mapping: columnMapping },
      )
      const job = ['queued', 'processing'].includes(response.data.status)
        ? await waitForJob<ImportJob>(`/data-exchange/imports/${response.data.id}/`)
        : response.data
      replaceImport(job)
      if (job.status === 'completed') {
        message.success('Import completed.')
        setFileList([])
      } else {
        message.error(job.error_message || 'The import failed.')
      }
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setImportBusy(false)
    }
  }

  const createExport = async () => {
    setExportBusy(true)
    try {
      const filters: Record<string, unknown> = {}
      if (exportSearch.trim()) filters.search = exportSearch.trim()
      if (exportCategory) filters.category = exportCategory
      if (exportStatus) filters.status = exportStatus
      const response = await apiClient.post<ExportJob>('/data-exchange/exports/', {
        file_format: exportFormat,
        selected_fields: selectedExportFields,
        filters,
      })
      const job = ['queued', 'processing'].includes(response.data.status)
        ? await waitForJob<ExportJob>(`/data-exchange/exports/${response.data.id}/`)
        : response.data
      replaceExport(job)
      if (job.status === 'completed') {
        message.success(`Export ready with ${job.row_count} rows.`)
      } else {
        message.error(job.error_message || 'The export failed.')
      }
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setExportBusy(false)
    }
  }

  const selectImportJob = (job: ImportJob) => {
    setSelectedImport(job)
    setColumnMapping(
      Object.keys(job.column_mapping).length ? job.column_mapping : job.suggested_mapping,
    )
    setImportMode(job.mode)
  }

  const importHistoryColumns = [
    {
      title: 'File',
      dataIndex: 'original_filename',
      render: (value: string, record: ImportJob) => (
        <Button type="link" className="table-primary-link" onClick={() => selectImportJob(record)}>
          {value}
        </Button>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      render: (value: DataExchangeJobStatus) => <JobStatusTag status={value} />,
    },
    { title: 'Mode', dataIndex: 'mode', render: (value: ImportMode) => value.replaceAll('_', ' ') },
    {
      title: 'Result',
      render: (_: unknown, record: ImportJob) =>
        record.status === 'completed'
          ? `${record.summary.created ?? 0} created, ${record.summary.updated ?? 0} updated, ${record.summary.failed ?? 0} failed`
          : record.error_message || '—',
    },
    { title: 'Created', dataIndex: 'created_at', render: (value: string) => new Date(value).toLocaleString() },
    {
      title: 'Actions',
      render: (_: unknown, record: ImportJob) => (
        <Space>
          <Button size="small" onClick={() => selectImportJob(record)}>View</Button>
          {record.has_error_report && (
            <Button
              size="small"
              icon={<CloudDownloadOutlined />}
              onClick={() =>
                void downloadAuthenticated(
                  `/data-exchange/imports/${record.id}/error-report/`,
                  `import-${record.id}-errors.csv`,
                )
              }
            >
              Errors
            </Button>
          )}
        </Space>
      ),
    },
  ]

  const exportHistoryColumns = [
    {
      title: 'Format',
      dataIndex: 'file_format',
      render: (value: ExchangeFileFormat) => <Tag>{value.toUpperCase()}</Tag>,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      render: (value: DataExchangeJobStatus) => <JobStatusTag status={value} />,
    },
    { title: 'Rows', dataIndex: 'row_count' },
    { title: 'Created', dataIndex: 'created_at', render: (value: string) => new Date(value).toLocaleString() },
    {
      title: 'Actions',
      render: (_: unknown, record: ExportJob) =>
        record.has_result_file ? (
          <Button
            type="primary"
            size="small"
            icon={<CloudDownloadOutlined />}
            onClick={() =>
              void downloadAuthenticated(
                `/data-exchange/exports/${record.id}/download/`,
                `equipment-export.${record.file_format}`,
              )
            }
          >
            Download
          </Button>
        ) : (
          <Text type={record.status === 'failed' ? 'danger' : 'secondary'}>
            {record.error_message || 'Not ready'}
          </Text>
        ),
    },
  ]

  const importContent = (
    <Space orientation="vertical" size={20} className="full-width">
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={selectedImport ? 9 : 24}>
          <Card title="1. Upload an inventory file" className="exchange-step-card">
            <Dragger
              accept=".csv,.xlsx"
              maxCount={1}
              fileList={fileList}
              beforeUpload={() => false}
              onChange={({ fileList: nextFiles }) => setFileList(nextFiles.slice(-1))}
              onRemove={() => {
                setFileList([])
                return true
              }}
            >
              <p className="ant-upload-drag-icon"><CloudUploadOutlined /></p>
              <p className="ant-upload-text">Drop a CSV or Excel file here</p>
              <p className="ant-upload-hint">UTF-8 CSV and .xlsx files up to 10 MB are supported.</p>
            </Dragger>
            <Button
              type="primary"
              block
              className="exchange-primary-action"
              loading={importBusy}
              disabled={!fileList.length}
              onClick={() => void uploadForPreview()}
            >
              Upload and preview
            </Button>
          </Card>
        </Col>

        {selectedImport && (
          <Col xs={24} lg={15}>
            <Card
              title={`2. Review ${selectedImport.original_filename}`}
              extra={<JobStatusTag status={selectedImport.status} />}
              className="exchange-step-card"
            >
              {selectedImport.status === 'failed' && (
                <Alert type="error" showIcon message="Import job failed" description={selectedImport.error_message} />
              )}
              {selectedImport.status === 'completed' && (
                <Row gutter={[12, 12]}>
                  <Col span={6}><Statistic title="Created" value={selectedImport.summary.created ?? 0} /></Col>
                  <Col span={6}><Statistic title="Updated" value={selectedImport.summary.updated ?? 0} /></Col>
                  <Col span={6}><Statistic title="Skipped" value={selectedImport.summary.skipped ?? 0} /></Col>
                  <Col span={6}><Statistic title="Failed" value={selectedImport.summary.failed ?? 0} /></Col>
                </Row>
              )}
              {selectedImport.status === 'preview_ready' && (
                <Space orientation="vertical" size={16} className="full-width">
                  <Alert
                    type="info"
                    showIcon
                    message={`${selectedImport.summary.total_rows ?? 0} rows detected`}
                    description="Map each source column, then choose how duplicate Equipment IDs should be handled. Unknown columns can be imported as new custom fields."
                  />
                  <Table
                    rowKey="source"
                    size="small"
                    pagination={false}
                    dataSource={selectedImport.source_columns.map((source) => ({
                      source,
                      sample: selectedImport.preview_rows[0]?.[source],
                    }))}
                    columns={[
                      { title: 'Source Column', dataIndex: 'source' },
                      { title: 'Sample', dataIndex: 'sample', render: formatCell },
                      {
                        title: 'Import As',
                        render: (_: unknown, record: { source: string }) => (
                          <Select
                            aria-label={`Map ${record.source}`}
                            className="full-width"
                            value={columnMapping[record.source] ?? '__ignore__'}
                            options={mappingOptionsForColumn(mappingSelectOptions, record.source)}
                            onChange={(value) =>
                              setColumnMapping((current) => ({ ...current, [record.source]: value }))
                            }
                          />
                        ),
                      },
                    ]}
                  />
                  <div>
                    <Text strong>Duplicate handling</Text>
                    <Radio.Group
                      className="import-mode-options"
                      value={importMode}
                      onChange={(event) => setImportMode(event.target.value as ImportMode)}
                    >
                      {importModeOptions.map((option) => (
                        <Radio key={option.value} value={option.value}>
                          <span><Text strong>{option.label}</Text><Text type="secondary">{option.description}</Text></span>
                        </Radio>
                      ))}
                    </Radio.Group>
                  </div>
                  <Button type="primary" loading={importBusy} onClick={() => void confirmImport()}>
                    Confirm import
                  </Button>
                </Space>
              )}
            </Card>
          </Col>
        )}
      </Row>

      <Card
        title="Import history"
        extra={<Button icon={<ReloadOutlined />} onClick={() => void loadData()}>Refresh</Button>}
      >
        <Table
          rowKey="id"
          loading={loading}
          dataSource={imports}
          columns={importHistoryColumns}
          scroll={{ x: 1000 }}
          pagination={{ pageSize: 10, showSizeChanger: false }}
        />
      </Card>
    </Space>
  )

  const exportContent = (
    <Space orientation="vertical" size={20} className="full-width">
      <Card title="Create equipment export">
        <div className="export-builder">
          <div>
            <Text strong>File format</Text>
            <Radio.Group
              value={exportFormat}
              onChange={(event) => setExportFormat(event.target.value as ExchangeFileFormat)}
              optionType="button"
              buttonStyle="solid"
              options={[
                { value: 'xlsx', label: 'Excel (.xlsx)' },
                { value: 'csv', label: 'CSV (.csv)' },
              ]}
            />
          </div>
          <div className="export-column-selector">
            <Text strong>Columns</Text>
            <Space wrap>
              <Select
                mode="multiple"
                aria-label="Export Columns"
                className="full-width"
                value={selectedExportFields}
                options={exportSelectOptions}
                onChange={setSelectedExportFields}
                placeholder="Select export columns"
                maxTagCount="responsive"
              />
              <Button
                size="small"
                onClick={() => setSelectedExportFields(exportFieldOptions.map((option) => option.value))}
                disabled={!exportFieldOptions.length}
              >
                Select all
              </Button>
              <Button
                size="small"
                onClick={() => setSelectedExportFields(defaultExportFields)}
              >
                Default
              </Button>
            </Space>
          </div>
          <div className="export-filter-grid">
            <Input
              allowClear
              value={exportSearch}
              onChange={(event) => setExportSearch(event.target.value)}
              placeholder="Search equipment"
            />
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              value={exportCategory}
              onChange={setExportCategory}
              placeholder="All categories"
              options={categories.map((category) => ({ value: category.id, label: category.name }))}
            />
            <Select
              allowClear
              value={exportStatus}
              onChange={setExportStatus}
              placeholder="All statuses"
              options={equipmentStatusOptions}
            />
          </div>
          <Button
            type="primary"
            icon={<CloudDownloadOutlined />}
            loading={exportBusy}
            disabled={!selectedExportFields.length}
            onClick={() => void createExport()}
          >
            Generate export
          </Button>
        </div>
      </Card>

      <Card
        title="Export history"
        extra={<Button icon={<ReloadOutlined />} onClick={() => void loadData()}>Refresh</Button>}
      >
        <Table
          rowKey="id"
          loading={loading}
          dataSource={exports}
          columns={exportHistoryColumns}
          scroll={{ x: 760 }}
          pagination={{ pageSize: 10, showSizeChanger: false }}
        />
      </Card>
    </Space>
  )

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Data Exchange</Title>
          <Paragraph type="secondary">
            Validate and import equipment from CSV or Excel, or export a filtered inventory view.
          </Paragraph>
        </div>
        <Space wrap>
          <Tag icon={<FileTextOutlined />} color="blue">CSV</Tag>
          <Tag icon={<FileExcelOutlined />} color="green">Excel</Tag>
          <Tag icon={<CheckCircleOutlined />} color="success">Validated</Tag>
        </Space>
      </div>

      <Alert
        type="warning"
        showIcon
        icon={<WarningOutlined />}
        message="Imports never change active custody directly."
        description="Checked-out status and owners remain controlled by Borrow & Return. Invalid rows are isolated in a downloadable error report."
      />

      <Tabs
        activeKey={activeTab}
        onChange={(key) => setActiveTab(key as 'import' | 'export')}
        items={[
          { key: 'import', label: 'Import Equipment', icon: <CloudUploadOutlined />, children: importContent },
          { key: 'export', label: 'Export Equipment', icon: <CloudDownloadOutlined />, children: exportContent },
        ]}
      />
    </Space>
  )
}
