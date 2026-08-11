import { EnvironmentOutlined, ReloadOutlined, SearchOutlined, WifiOutlined } from '@ant-design/icons'
import { Button, Card, Input, Select, Space, Table, Tag, Typography, message } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useCallback, useEffect, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import { useRealtime } from '../realtime/useRealtime'
import type { Equipment, EquipmentCategory, EquipmentStatus } from '../types/inventory'
import { equipmentStatusOptions, statusLabels } from '../types/inventory'

const { Paragraph, Text, Title } = Typography

const LIVE_PAGE_SIZE_KEY = 'lab-equipment.live-page-size'
const livePageSizeOptions = [25, 50, 100, 200]

function initialLivePageSize(): number {
  const stored = Number(localStorage.getItem(LIVE_PAGE_SIZE_KEY))
  return livePageSizeOptions.includes(stored) ? stored : 100
}

const statusColors: Record<EquipmentStatus, string> = {
  available: 'green', checked_out: 'blue', reserved: 'cyan', under_maintenance: 'orange',
  calibration: 'purple', damaged: 'red', lost: 'magenta', retired: 'default', archived: 'default',
}

export function LiveEquipmentPage() {
  const { status: connectionStatus, lastEvent } = useRealtime()
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [categories, setCategories] = useState<EquipmentCategory[]>([])
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(initialLivePageSize)
  const [total, setTotal] = useState(0)
  const [searchDraft, setSearchDraft] = useState('')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState<string>()
  const [status, setStatus] = useState<EquipmentStatus>()
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const [recentlyChangedId, setRecentlyChangedId] = useState<string | null>(null)

  const loadEquipment = useCallback(async () => {
    setLoading(true)
    try {
      const response = await apiClient.get<PaginatedResponse<Equipment>>('/inventory/equipment/', {
        params: { page, page_size: pageSize, search: search || undefined, category, status, ordering: 'equipment_id' },
      })
      setEquipment(response.data.results)
      setTotal(response.data.count)
      setUpdatedAt(new Date())
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [category, page, pageSize, search, status])

  useEffect(() => {
    void fetchAll<EquipmentCategory>('/inventory/categories/', { ordering: 'name' })
      .then(setCategories)
      .catch((error: unknown) => message.error(getApiErrorMessage(error)))
  }, [])
  useEffect(() => { void loadEquipment() }, [loadEquipment])
  useEffect(() => {
    if (!lastEvent || lastEvent.event === 'realtime.connected' || lastEvent.event === 'notification.created') return
    if (lastEvent.entity_type === 'equipment' || lastEvent.entity_type === 'borrow_transaction' || lastEvent.entity_type === 'import_job') {
      if (lastEvent.entity_type === 'equipment') setRecentlyChangedId(lastEvent.entity_id)
      void loadEquipment()
      const timer = window.setTimeout(() => setRecentlyChangedId(null), 2500)
      return () => window.clearTimeout(timer)
    }
  }, [lastEvent, loadEquipment])

  const columns: ColumnsType<Equipment> = [
    { title: 'Equipment ID', dataIndex: 'equipment_id', width: 150, fixed: 'left', render: (value: string) => <Text strong>{value}</Text> },
    { title: 'Name', dataIndex: 'name', width: 230 },
    { title: 'Category', dataIndex: 'category_name', width: 170 },
    { title: 'Status', dataIndex: 'status', width: 150, render: (value: EquipmentStatus) => <Tag color={statusColors[value]}>{statusLabels[value]}</Tag> },
    { title: 'Location', dataIndex: 'location_name', width: 190, render: (value: string | null) => <Space size={6}><EnvironmentOutlined />{value || 'Not assigned'}</Space> },
    { title: 'Owner', width: 210, render: (_, record) => record.owner_name || record.owner_email || '—' },
    { title: 'Updated', dataIndex: 'updated_at', width: 175, render: (value: string) => new Date(value).toLocaleString() },
  ]

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div><Title level={2}>Live Equipment</Title><Paragraph type="secondary">The latest equipment, location, status, and owner state updates automatically.</Paragraph></div>
        <Tag icon={<WifiOutlined />} color={connectionStatus === 'connected' ? 'success' : 'warning'}>
          {connectionStatus === 'connected' ? 'Updated live' : 'Reconnecting'}
        </Tag>
      </div>
      <Card className="equipment-table-card">
        <div className="live-equipment-toolbar">
          <Input value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)} onPressEnter={() => { setPage(1); setSearch(searchDraft.trim()) }} prefix={<SearchOutlined />} placeholder="Search ID, name, serial, model…" allowClear />
          <Button icon={<SearchOutlined />} onClick={() => { setPage(1); setSearch(searchDraft.trim()) }} />
          <Select allowClear value={category} onChange={(value) => { setPage(1); setCategory(value) }} placeholder="All categories" options={categories.map((item) => ({ value: item.id, label: item.name }))} />
          <Select allowClear value={status} onChange={(value) => { setPage(1); setStatus(value) }} placeholder="All statuses" options={equipmentStatusOptions} />
          <Button icon={<ReloadOutlined />} onClick={() => void loadEquipment()}>Refresh</Button>
        </div>
        <Table<Equipment>
          className="dense-equipment-table"
          size="small"
          rowKey="id"
          loading={loading}
          columns={columns}
          dataSource={equipment}
          rowClassName={(record) => record.id === recentlyChangedId ? 'realtime-row-updated' : ''}
          scroll={{ x: 1250 }}
          pagination={{
            current: page,
            pageSize,
            showSizeChanger: true,
            pageSizeOptions: livePageSizeOptions,
            showQuickJumper: total > pageSize,
            total,
            onChange: (nextPage, nextPageSize) => {
              if (nextPageSize !== pageSize) {
                setPageSize(nextPageSize)
                localStorage.setItem(LIVE_PAGE_SIZE_KEY, String(nextPageSize))
                setPage(1)
                return
              }
              setPage(nextPage)
            },
            showTotal: (count) => `${count} devices`,
          }}
        />
        <Text type="secondary">Last synchronized: {updatedAt ? updatedAt.toLocaleTimeString() : '—'}</Text>
      </Card>
    </Space>
  )
}
