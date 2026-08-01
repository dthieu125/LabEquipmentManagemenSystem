import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  PlusOutlined,
  ReloadOutlined,
  ToolOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  message,
  Modal,
  Radio,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useCallback, useEffect, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import { useAuth } from '../auth/useAuth'
import type { Equipment, UserDirectoryEntry } from '../types/inventory'
import type {
  MaintenanceRecord,
  MaintenanceType,
  ServiceStatistics,
  ServiceStatus,
} from '../types/servicing'

const { Paragraph, Text, Title } = Typography

interface ScheduleMaintenanceValues {
  equipment: string
  maintenance_type: MaintenanceType
  title: string
  description: string
  scheduled_date: string
  technician?: string
}

interface CompleteMaintenanceValues {
  resolution: string
  vendor?: string
  cost?: number
  return_to_service: boolean
}

const emptyStatistics: ServiceStatistics = { total: 0, by_status: {}, overdue: 0 }
const statusLabels: Record<ServiceStatus, string> = {
  scheduled: 'Scheduled',
  in_progress: 'In Progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
}
const statusColors: Record<ServiceStatus, string> = {
  scheduled: 'blue',
  in_progress: 'processing',
  completed: 'success',
  cancelled: 'default',
}

export function MaintenancePage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('servicing.maintenance_manage') ?? false
  const [scheduleForm] = Form.useForm<ScheduleMaintenanceValues>()
  const [completeForm] = Form.useForm<CompleteMaintenanceValues>()
  const [records, setRecords] = useState<MaintenanceRecord[]>([])
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [technicians, setTechnicians] = useState<UserDirectoryEntry[]>([])
  const [statistics, setStatistics] = useState<ServiceStatistics>(emptyStatistics)
  const [statusFilter, setStatusFilter] = useState<'all' | ServiceStatus>('all')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [scheduleOpen, setScheduleOpen] = useState(false)
  const [completing, setCompleting] = useState<MaintenanceRecord | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const params = statusFilter === 'all' ? {} : { status: statusFilter }
      const [recordResponse, statisticsResponse] = await Promise.all([
        apiClient.get<PaginatedResponse<MaintenanceRecord>>('/servicing/maintenance/', {
          params,
        }),
        apiClient.get<ServiceStatistics>('/servicing/maintenance/statistics/'),
      ])
      setRecords(recordResponse.data.results)
      setStatistics(statisticsResponse.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [statusFilter])

  const loadMasterData = useCallback(async () => {
    if (!canManage) return
    try {
      const [equipmentData, technicianData] = await Promise.all([
        fetchAll<Equipment>('/inventory/equipment/', { ordering: 'equipment_id' }),
        fetchAll<UserDirectoryEntry>('/auth/users/', { ordering: 'display_name,email' }),
      ])
      setEquipment(equipmentData)
      setTechnicians(technicianData)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }, [canManage])

  useEffect(() => { void loadData() }, [loadData])
  useEffect(() => { void loadMasterData() }, [loadMasterData])

  const openSchedule = () => {
    scheduleForm.resetFields()
    scheduleForm.setFieldsValue({ maintenance_type: 'preventive' })
    setScheduleOpen(true)
  }

  const submitSchedule = async (values: ScheduleMaintenanceValues) => {
    setSubmitting(true)
    try {
      await apiClient.post('/servicing/maintenance/', {
        ...values,
        technician: values.technician || null,
      })
      message.success('Maintenance work order created.')
      setScheduleOpen(false)
      scheduleForm.resetFields()
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const runAction = async (record: MaintenanceRecord, action: 'start' | 'cancel') => {
    try {
      await apiClient.post(`/servicing/maintenance/${record.id}/${action}/`)
      message.success(action === 'start' ? 'Maintenance started.' : 'Maintenance cancelled.')
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }

  const submitCompletion = async (values: CompleteMaintenanceValues) => {
    if (!completing) return
    setSubmitting(true)
    try {
      await apiClient.post(`/servicing/maintenance/${completing.id}/complete/`, {
        resolution: values.resolution,
        vendor: values.vendor ?? '',
        cost: values.cost ?? 0,
        return_to_service: values.return_to_service,
      })
      message.success('Maintenance completed and equipment status updated.')
      setCompleting(null)
      completeForm.resetFields()
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const columns: ColumnsType<MaintenanceRecord> = [
    {
      title: 'Equipment',
      width: 220,
      render: (_, record) => (
        <div className="equipment-name-cell">
          <Text strong>{record.equipment_id}</Text>
          <Text type="secondary">{record.equipment_name}</Text>
        </div>
      ),
    },
    {
      title: 'Work Order',
      width: 260,
      render: (_, record) => (
        <div className="equipment-name-cell">
          <Text strong>{record.title}</Text>
          <Text type="secondary">{record.description}</Text>
        </div>
      ),
    },
    { title: 'Type', dataIndex: 'maintenance_type', width: 130, render: (value: string) => <Tag>{value}</Tag> },
    {
      title: 'Scheduled',
      dataIndex: 'scheduled_date',
      width: 130,
      render: (value: string, record) => <Space orientation="vertical" size={2}><span>{value}</span>{record.is_overdue && <Tag color="red">Overdue</Tag>}</Space>,
    },
    { title: 'Status', dataIndex: 'status', width: 130, render: (value: ServiceStatus) => <Tag color={statusColors[value]}>{statusLabels[value]}</Tag> },
    { title: 'Technician', dataIndex: 'technician_email', width: 190, render: (value: string | null) => value || 'Unassigned' },
    { title: 'Vendor', dataIndex: 'vendor', width: 150, render: (value: string) => value || '—' },
    { title: 'Cost', dataIndex: 'cost', width: 110, render: (value: string) => Number(value).toLocaleString(undefined, { minimumFractionDigits: 2 }) },
    {
      title: 'Actions',
      width: 230,
      fixed: 'right',
      render: (_, record) => canManage && (
        <Space>
          {record.status === 'scheduled' && <Button size="small" type="primary" onClick={() => void runAction(record, 'start')}>Start</Button>}
          {record.status === 'in_progress' && <Button size="small" type="primary" onClick={() => {
            completeForm.resetFields()
            completeForm.setFieldsValue({ return_to_service: true, cost: 0 })
            setCompleting(record)
          }}>Complete</Button>}
          {['scheduled', 'in_progress'].includes(record.status) && <Button size="small" danger onClick={() => {
            Modal.confirm({
              title: 'Cancel maintenance?',
              content: `This will cancel ${record.title} for ${record.equipment_id}.`,
              okText: 'Cancel maintenance',
              okButtonProps: { danger: true },
              onOk: () => runAction(record, 'cancel'),
            })
          }}>Cancel</Button>}
        </Space>
      ),
    },
  ]

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Maintenance</Title>
          <Paragraph type="secondary">Manage preventive, corrective, and inspection work orders.</Paragraph>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void loadData()}>Refresh</Button>
          {canManage && <Button type="primary" icon={<PlusOutlined />} onClick={openSchedule}>Create Work Order</Button>}
        </Space>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}><Card><Statistic title="Total Work Orders" value={statistics.total} prefix={<ToolOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Scheduled" value={statistics.by_status.scheduled ?? 0} prefix={<ClockCircleOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Completed" value={statistics.by_status.completed ?? 0} prefix={<CheckCircleOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Overdue" value={statistics.overdue} prefix={<WarningOutlined />} styles={{ content: { color: statistics.overdue ? '#cf1322' : undefined } }} /></Card></Col>
      </Row>

      <Card>
        <Tabs
          activeKey={statusFilter}
          onChange={(key) => setStatusFilter(key as 'all' | ServiceStatus)}
          items={[
            { key: 'all', label: 'All Work Orders' },
            { key: 'scheduled', label: 'Scheduled' },
            { key: 'in_progress', label: 'In Progress' },
            { key: 'completed', label: 'Completed' },
            { key: 'cancelled', label: 'Cancelled' },
          ]}
        />
        <Table<MaintenanceRecord> rowKey="id" loading={loading} columns={columns} dataSource={records} scroll={{ x: 1550 }} pagination={{ pageSize: 50, showSizeChanger: false }} />
      </Card>

      <Modal open={scheduleOpen} title="Create Maintenance Work Order" width={720} okText="Create" confirmLoading={submitting} onCancel={() => setScheduleOpen(false)} onOk={() => scheduleForm.submit()}>
        <Form<ScheduleMaintenanceValues> form={scheduleForm} layout="vertical" onFinish={submitSchedule}>
          <Form.Item name="equipment" label="Equipment" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={equipment.filter((item) => !['archived', 'checked_out'].includes(item.status)).map((item) => ({ value: item.id, label: `${item.equipment_id} — ${item.name}` }))} />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}><Form.Item name="maintenance_type" label="Maintenance Type" rules={[{ required: true }]}><Select options={[{ value: 'preventive', label: 'Preventive' }, { value: 'corrective', label: 'Corrective' }, { value: 'inspection', label: 'Inspection' }]} /></Form.Item></Col>
            <Col span={12}><Form.Item name="scheduled_date" label="Scheduled Date" rules={[{ required: true }]}><Input type="date" /></Form.Item></Col>
          </Row>
          <Form.Item name="title" label="Work Order Title" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="description" label="Description" rules={[{ required: true }]}><Input.TextArea rows={3} /></Form.Item>
          <Form.Item name="technician" label="Assigned Technician"><Select allowClear showSearch optionFilterProp="label" options={technicians.map((item) => ({ value: item.id, label: `${item.name} (${item.email})` }))} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={Boolean(completing)} title={completing ? `Complete Maintenance — ${completing.equipment_id}` : 'Complete Maintenance'} width={680} okText="Complete" confirmLoading={submitting} onCancel={() => setCompleting(null)} onOk={() => completeForm.submit()}>
        <Form<CompleteMaintenanceValues> form={completeForm} layout="vertical" onFinish={submitCompletion}>
          <Form.Item name="resolution" label="Work Performed and Resolution" rules={[{ required: true }]}><Input.TextArea rows={4} /></Form.Item>
          <Row gutter={16}>
            <Col span={12}><Form.Item name="vendor" label="Vendor"><Input /></Form.Item></Col>
            <Col span={12}><Form.Item name="cost" label="Cost"><InputNumber min={0} precision={2} className="full-width" /></Form.Item></Col>
          </Row>
          <Form.Item name="return_to_service" label="Equipment Outcome" rules={[{ required: true }]}>
            <Radio.Group options={[{ value: true, label: 'Return to Service' }, { value: false, label: 'Mark as Damaged' }]} />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  )
}
