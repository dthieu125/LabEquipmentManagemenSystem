import {
  AppstoreOutlined,
  ColumnHeightOutlined,
  DeleteOutlined,
  DownloadOutlined,
  EditOutlined,
  EnvironmentOutlined,
  EyeOutlined,
  PlusOutlined,
  ReloadOutlined,
  SearchOutlined,
  SettingOutlined,
  UploadOutlined,
} from '@ant-design/icons'
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Col,
  Descriptions,
  Drawer,
  Dropdown,
  Empty,
  Input,
  message,
  Popconfirm,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tag,
  Timeline,
  Typography,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useLocation } from 'wouter'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import { EquipmentFormModal } from '../components/EquipmentFormModal'
import type {
  CustomFieldDefinition,
  Equipment,
  EquipmentCategory,
  EquipmentLocation,
  EquipmentMovement,
  EquipmentStatistics,
  EquipmentStatus,
} from '../types/inventory'
import { equipmentStatusOptions, statusLabels } from '../types/inventory'

const { Paragraph, Text, Title } = Typography

const EQUIPMENT_PAGE_SIZE_KEY = 'lab-equipment.equipment-page-size'
const equipmentPageSizeOptions = [25, 50, 100, 200]

const EQUIPMENT_VISIBLE_COLUMNS_KEY = 'lab-equipment.visible-columns'
const columnOptions: Array<{ key: string; title: string }> = [
  { key: 'equipment_id', title: 'Equipment ID' },
  { key: 'name', title: 'Name' },
  { key: 'category', title: 'Category' },
  { key: 'status', title: 'Status' },
  { key: 'location', title: 'Location' },
  { key: 'owner', title: 'Owner' },
  { key: 'updated_at', title: 'Updated' },
  { key: 'actions', title: 'Actions' },
]
const defaultVisibleColumns = columnOptions.map((option) => option.key)

function initialVisibleColumns(): string[] {
  try {
    const stored = JSON.parse(localStorage.getItem(EQUIPMENT_VISIBLE_COLUMNS_KEY) ?? '')
    if (Array.isArray(stored) && stored.length) {
      const valid = stored.filter((key) => columnOptions.some((option) => option.key === key))
      return valid.length ? valid : defaultVisibleColumns
    }
  } catch {
    // fall through to defaults
  }
  return defaultVisibleColumns
}

function initialEquipmentPageSize(): number {
  const stored = Number(localStorage.getItem(EQUIPMENT_PAGE_SIZE_KEY))
  return equipmentPageSizeOptions.includes(stored) ? stored : 100
}

const statusColors: Record<EquipmentStatus, string> = {
  available: 'green',
  checked_out: 'blue',
  reserved: 'cyan',
  under_maintenance: 'orange',
  calibration: 'purple',
  damaged: 'red',
  lost: 'magenta',
  retired: 'default',
  archived: 'default',
}

function displayCustomValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

export function EquipmentPage() {
  const [, navigate] = useLocation()
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [categories, setCategories] = useState<EquipmentCategory[]>([])
  const [locations, setLocations] = useState<EquipmentLocation[]>([])
  const [customFields, setCustomFields] = useState<CustomFieldDefinition[]>([])
  const [statistics, setStatistics] = useState<EquipmentStatistics>({
    total: 0,
    categories: 0,
    by_status: {},
  })
  const [loading, setLoading] = useState(true)
  const [visibleColumns, setVisibleColumns] = useState<string[]>(initialVisibleColumns)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(initialEquipmentPageSize)
  const [total, setTotal] = useState(0)
  const [searchDraft, setSearchDraft] = useState('')
  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState<string | undefined>()
  const [statusFilter, setStatusFilter] = useState<EquipmentStatus | undefined>()
  const [locationFilter, setLocationFilter] = useState<string | undefined>()
  const [formOpen, setFormOpen] = useState(false)
  const [editingEquipment, setEditingEquipment] = useState<Equipment | null>(null)
  const [viewingEquipment, setViewingEquipment] = useState<Equipment | null>(null)
  const [movements, setMovements] = useState<EquipmentMovement[]>([])
  const [loadingMovements, setLoadingMovements] = useState(false)

  const loadMasterData = useCallback(async () => {
    try {
      const [categoryData, locationData, fieldData] = await Promise.all([
        fetchAll<EquipmentCategory>('/inventory/categories/', { ordering: 'name' }),
        fetchAll<EquipmentLocation>('/inventory/locations/', { ordering: 'name' }),
        fetchAll<CustomFieldDefinition>('/inventory/custom-fields/', { active: true }),
      ])
      setCategories(categoryData)
      setLocations(locationData)
      setCustomFields(fieldData)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }, [])

  const loadEquipment = useCallback(async () => {
    setLoading(true)
    try {
      const [listResponse, statisticsResponse] = await Promise.all([
        apiClient.get<PaginatedResponse<Equipment>>('/inventory/equipment/', {
          params: {
            page,
            page_size: pageSize,
            search: search || undefined,
            category: categoryFilter,
            status: statusFilter,
            current_location: locationFilter,
            ordering: 'equipment_id',
          },
        }),
        apiClient.get<EquipmentStatistics>('/inventory/equipment/statistics/'),
      ])
      setEquipment(listResponse.data.results)
      setTotal(listResponse.data.count)
      setStatistics(statisticsResponse.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [categoryFilter, locationFilter, page, pageSize, search, statusFilter])

  useEffect(() => {
    void loadMasterData()
  }, [loadMasterData])

  useEffect(() => {
    void loadEquipment()
  }, [loadEquipment])

  useEffect(() => {
    if (!viewingEquipment) {
      setMovements([])
      return
    }
    const loadMovements = async () => {
      setLoadingMovements(true)
      try {
        const response = await apiClient.get<PaginatedResponse<EquipmentMovement>>(
          '/custody/movements/',
          { params: { equipment: viewingEquipment.id, ordering: '-occurred_at' } },
        )
        setMovements(response.data.results)
      } catch (error) {
        message.error(getApiErrorMessage(error))
      } finally {
        setLoadingMovements(false)
      }
    }
    void loadMovements()
  }, [viewingEquipment])

  const customFieldLabels = useMemo(
    () => Object.fromEntries(customFields.map((field) => [field.field_key, field.label])),
    [customFields],
  )

  const handleArchive = async (record: Equipment) => {
    try {
      await apiClient.delete(`/inventory/equipment/${record.id}/`)
      message.success(`${record.equipment_id} archived.`)
      if (viewingEquipment?.id === record.id) setViewingEquipment(null)
      await loadEquipment()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }

  const openAddForm = () => {
    setEditingEquipment(null)
    setFormOpen(true)
  }

  const openEditForm = (record: Equipment) => {
    setEditingEquipment(record)
    setFormOpen(true)
  }

  const allColumns: ColumnsType<Equipment> = [
    {
      key: 'equipment_id',
      title: 'Equipment ID',
      dataIndex: 'equipment_id',
      width: 140,
      fixed: 'left',
      render: (value: string, record) => (
        <Button type="link" className="table-primary-link" onClick={() => setViewingEquipment(record)}>
          {value}
        </Button>
      ),
    },
    {
      key: 'name',
      title: 'Name',
      dataIndex: 'name',
      width: 240,
      ellipsis: true,
      render: (value: string, record) => (
        <div className="equipment-name-cell">
          <Text strong>{value}</Text>
          <Text type="secondary">{[record.manufacturer, record.model].filter(Boolean).join(' · ') || '—'}</Text>
        </div>
      ),
    },
    { key: 'category', title: 'Category', dataIndex: 'category_name', width: 170 },
    {
      key: 'status',
      title: 'Status',
      dataIndex: 'status',
      width: 150,
      render: (value: EquipmentStatus) => <Tag color={statusColors[value]}>{statusLabels[value]}</Tag>,
    },
    {
      key: 'location',
      title: 'Location',
      dataIndex: 'location_name',
      width: 180,
      render: (value: string | null, record) => (
        <Space size={6}>
          <EnvironmentOutlined />
          <span>{value || 'Not assigned'}</span>
          {record.location_type === 'external' && <Tag color="gold">Outside Lab</Tag>}
        </Space>
      ),
    },
    {
      key: 'owner',
      title: 'Owner',
      dataIndex: 'owner_name',
      width: 170,
      render: (value: string | null, record) => value || record.owner_email || '—',
    },
    {
      key: 'updated_at',
      title: 'Updated',
      dataIndex: 'updated_at',
      width: 150,
      render: (value: string) => new Date(value).toLocaleDateString(),
    },
    {
      key: 'actions',
      title: 'Actions',
      width: 170,
      fixed: 'right',
      render: (_, record) => (
        <Space size="small">
          <Button
            type="text"
            aria-label={`View ${record.equipment_id}`}
            icon={<EyeOutlined />}
            onClick={() => setViewingEquipment(record)}
          />
          <Button
            type="text"
            aria-label={`Edit ${record.equipment_id}`}
            icon={<EditOutlined />}
            onClick={() => openEditForm(record)}
          />
          <Popconfirm
            title="Archive equipment?"
            description="The record and its history will be preserved."
            okText="Archive"
            okButtonProps={{ danger: true }}
            onConfirm={() => handleArchive(record)}
          >
            <Button
              type="text"
              danger
              aria-label={`Archive ${record.equipment_id}`}
              icon={<DeleteOutlined />}
            />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  const columns = columnOptions
    .filter((option) => visibleColumns.includes(option.key))
    .map((option) => allColumns.find((column) => column.key === option.key))
    .filter((column): column is ColumnsType<Equipment>[number] => column !== undefined)

  const toggleColumn = (key: string) => {
    setVisibleColumns((current) => {
      const next = current.includes(key) ? current.filter((item) => item !== key) : [...current, key]
      localStorage.setItem(EQUIPMENT_VISIBLE_COLUMNS_KEY, JSON.stringify(next))
      return next
    })
  }

  const columnVisibilityPanel = (
    <Card size="small" className="column-visibility-panel" title="Visible columns">
      <Space orientation="vertical" size={6} className="full-width">
        <Checkbox
          checked={visibleColumns.length === columnOptions.length}
          indeterminate={visibleColumns.length > 0 && visibleColumns.length < columnOptions.length}
          onChange={(event) => {
            const next = event.target.checked ? defaultVisibleColumns : []
            setVisibleColumns(next)
            localStorage.setItem(EQUIPMENT_VISIBLE_COLUMNS_KEY, JSON.stringify(next))
          }}
        >
          Select all
        </Checkbox>
        {columnOptions.map((option) => (
          <Checkbox
            key={option.key}
            checked={visibleColumns.includes(option.key)}
            onChange={() => toggleColumn(option.key)}
          >
            {option.title}
          </Checkbox>
        ))}
      </Space>
    </Card>
  )

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Equipment</Title>
          <Paragraph type="secondary">
            Search, maintain, and locate every laboratory device from one controlled inventory.
          </Paragraph>
        </div>
        <Space wrap>
          <Button icon={<UploadOutlined />} onClick={() => navigate('/import')}>
            Import
          </Button>
          <Button icon={<DownloadOutlined />} onClick={() => navigate('/exports')}>
            Export
          </Button>
          <Button icon={<SettingOutlined />} onClick={() => navigate('/equipment/settings')}>
            Inventory setup
          </Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openAddForm}>
            Add Equipment
          </Button>
        </Space>
      </div>

      {categories.length === 0 && !loading && (
        <Alert
          showIcon
          type="warning"
          message="Inventory setup is required"
          description="Create at least one equipment category before adding equipment."
          action={<Button onClick={() => navigate('/equipment/settings')}>Open setup</Button>}
        />
      )}

      <Row gutter={[8, 8]} className="equipment-metrics-row">
        <Col xs={12} md={6}>
          <Card size="small"><Statistic title="Total Equipment" value={statistics.total} prefix={<AppstoreOutlined />} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small"><Statistic title="Available" value={statistics.by_status.available ?? 0} styles={{ content: { color: '#16855b' } }} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small"><Statistic title="Checked Out" value={statistics.by_status.checked_out ?? 0} styles={{ content: { color: '#0b5cad' } }} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small"><Statistic title="Categories in Use" value={statistics.categories} /></Card>
        </Col>
      </Row>

      <Card className="equipment-table-card">
        <div className="equipment-toolbar">
          <Input
            allowClear
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            onPressEnter={() => {
              setPage(1)
              setSearch(searchDraft.trim())
            }}
            prefix={<SearchOutlined />}
            placeholder="Search ID, name, serial, model…"
            className="equipment-search"
          />
          <Button
            type="primary"
            ghost
            icon={<SearchOutlined />}
            onClick={() => {
              setPage(1)
              setSearch(searchDraft.trim())
            }}
          >
            Search
          </Button>
          <Select
            allowClear
            showSearch
            optionFilterProp="label"
            placeholder="All categories"
            value={categoryFilter}
            onChange={(value) => {
              setPage(1)
              setCategoryFilter(value)
            }}
            options={categories.map((category) => ({ value: category.id, label: category.name }))}
          />
          <Select
            allowClear
            placeholder="All statuses"
            value={statusFilter}
            onChange={(value) => {
              setPage(1)
              setStatusFilter(value)
            }}
            options={equipmentStatusOptions}
          />
          <Select
            allowClear
            showSearch
            optionFilterProp="label"
            placeholder="All locations"
            value={locationFilter}
            onChange={(value) => {
              setPage(1)
              setLocationFilter(value)
            }}
            options={locations.map((location) => ({ value: location.id, label: location.name }))}
          />
          <Dropdown popupRender={() => columnVisibilityPanel} trigger={['click']}>
            <Button icon={<ColumnHeightOutlined />}>Columns</Button>
          </Dropdown>
          <Button icon={<ReloadOutlined />} onClick={() => void loadEquipment()} aria-label="Refresh" />
        </div>

        <Table<Equipment>
          className="dense-equipment-table"
          size="small"
          rowKey="id"
          columns={columns}
          dataSource={equipment}
          loading={loading}
          scroll={{ x: 1300 }}
          locale={{ emptyText: <Empty description="No equipment matches the current filters." /> }}
          pagination={{
            current: page,
            total,
            pageSize,
            showSizeChanger: true,
            pageSizeOptions: equipmentPageSizeOptions,
            showQuickJumper: total > pageSize,
            showTotal: (count, range) => `${range[0]}–${range[1]} of ${count} devices`,
            onChange: (nextPage, nextPageSize) => {
              if (nextPageSize !== pageSize) {
                setPageSize(nextPageSize)
                localStorage.setItem(EQUIPMENT_PAGE_SIZE_KEY, String(nextPageSize))
                setPage(1)
                return
              }
              setPage(nextPage)
            },
          }}
        />
      </Card>

      <EquipmentFormModal
        open={formOpen}
        equipment={editingEquipment}
        categories={categories}
        locations={locations}
        onCancel={() => setFormOpen(false)}
        onSaved={() => {
          setFormOpen(false)
          void Promise.all([loadEquipment(), loadMasterData()])
        }}
      />

      <Drawer
        open={Boolean(viewingEquipment)}
        title={viewingEquipment ? `${viewingEquipment.equipment_id} — ${viewingEquipment.name}` : ''}
        size={640}
        onClose={() => setViewingEquipment(null)}
        extra={
          viewingEquipment && (
            <Button icon={<EditOutlined />} onClick={() => openEditForm(viewingEquipment)}>
              Edit
            </Button>
          )
        }
      >
        {viewingEquipment && (
          <Space orientation="vertical" size={24} className="full-width">
            <Descriptions title="Core Information" column={2} bordered size="small">
              <Descriptions.Item label="Equipment ID">{viewingEquipment.equipment_id}</Descriptions.Item>
              <Descriptions.Item label="Status">
                <Tag color={statusColors[viewingEquipment.status]}>
                  {statusLabels[viewingEquipment.status]}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="Category">{viewingEquipment.category_name}</Descriptions.Item>
              <Descriptions.Item label="Location">{viewingEquipment.location_name || 'Not assigned'}</Descriptions.Item>
              <Descriptions.Item label="Manufacturer">{viewingEquipment.manufacturer || '—'}</Descriptions.Item>
              <Descriptions.Item label="Model">{viewingEquipment.model || '—'}</Descriptions.Item>
              <Descriptions.Item label="Serial Number">{viewingEquipment.serial_number || '—'}</Descriptions.Item>
              <Descriptions.Item label="Owner">{viewingEquipment.owner_name || viewingEquipment.owner_email || '—'}</Descriptions.Item>
              <Descriptions.Item label="Version">{viewingEquipment.version}</Descriptions.Item>
              <Descriptions.Item label="Last Updated">{new Date(viewingEquipment.updated_at).toLocaleString()}</Descriptions.Item>
              <Descriptions.Item label="Description" span={2}>{viewingEquipment.description || '—'}</Descriptions.Item>
              <Descriptions.Item label="Condition Notes" span={2}>{viewingEquipment.condition_notes || '—'}</Descriptions.Item>
            </Descriptions>

            <Descriptions title="Technical Attributes" column={1} bordered size="small">
              {Object.entries(viewingEquipment.custom_fields).length === 0 ? (
                <Descriptions.Item label="Custom Fields">No custom attributes recorded.</Descriptions.Item>
              ) : (
                Object.entries(viewingEquipment.custom_fields).map(([key, value]) => (
                  <Descriptions.Item key={key} label={customFieldLabels[key] || key}>
                    {displayCustomValue(value)}
                  </Descriptions.Item>
                ))
              )}
            </Descriptions>

            <div>
              <Title level={5}>Movement History</Title>
              {loadingMovements ? (
                <Text type="secondary">Loading movement history…</Text>
              ) : movements.length === 0 ? (
                <Text type="secondary">No custody movements recorded yet.</Text>
              ) : (
                <Timeline
                  items={movements.map((movement) => {
                    const fromLocation =
                      movement.from_location_name ||
                      movement.from_external_location ||
                      'Unassigned'
                    const toLocation =
                      movement.to_location_name || movement.to_external_location || 'Unassigned'
                    return {
                      color: movement.movement_type === 'return' ? 'green' : 'blue',
                      children: (
                        <div className="movement-entry">
                          <Text strong>
                            {movement.movement_type === 'return' ? 'Returned' : 'Checked Out'}
                          </Text>
                          <Text>{fromLocation} → {toLocation}</Text>
                          <Text type="secondary">
                            {new Date(movement.occurred_at).toLocaleString()}
                            {movement.transaction_number
                              ? ` · ${movement.transaction_number}`
                              : ''}
                          </Text>
                        </div>
                      ),
                    }
                  })}
                />
              )}
            </div>
          </Space>
        )}
      </Drawer>
    </Space>
  )
}
