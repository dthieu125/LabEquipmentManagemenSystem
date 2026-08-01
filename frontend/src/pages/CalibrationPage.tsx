import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  PlusOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  message,
  Modal,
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
import type { Equipment } from '../types/inventory'
import type {
  CalibrationRecord,
  CalibrationResult,
  ServiceStatistics,
  ServiceStatus,
} from '../types/servicing'

const { Paragraph, Text, Title } = Typography

interface ScheduleCalibrationValues {
  equipment: string
  scheduled_date: string
}

interface CompleteCalibrationValues {
  result: CalibrationResult
  next_due_date?: string
  provider?: string
  certificate_number?: string
  notes?: string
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

export function CalibrationPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('servicing.calibration_manage') ?? false
  const [scheduleForm] = Form.useForm<ScheduleCalibrationValues>()
  const [completeForm] = Form.useForm<CompleteCalibrationValues>()
  const [records, setRecords] = useState<CalibrationRecord[]>([])
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [statistics, setStatistics] = useState<ServiceStatistics>(emptyStatistics)
  const [statusFilter, setStatusFilter] = useState<'all' | ServiceStatus>('all')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [scheduleOpen, setScheduleOpen] = useState(false)
  const [completing, setCompleting] = useState<CalibrationRecord | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const params = statusFilter === 'all' ? {} : { status: statusFilter }
      const [recordResponse, statisticsResponse] = await Promise.all([
        apiClient.get<PaginatedResponse<CalibrationRecord>>('/servicing/calibrations/', {
          params,
        }),
        apiClient.get<ServiceStatistics>('/servicing/calibrations/statistics/'),
      ])
      setRecords(recordResponse.data.results)
      setStatistics(statisticsResponse.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [statusFilter])

  const loadEquipment = useCallback(async () => {
    if (!canManage) return
    try {
      setEquipment(await fetchAll<Equipment>('/inventory/equipment/', { ordering: 'equipment_id' }))
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }, [canManage])

  useEffect(() => { void loadData() }, [loadData])
  useEffect(() => { void loadEquipment() }, [loadEquipment])

  const submitSchedule = async (values: ScheduleCalibrationValues) => {
    setSubmitting(true)
    try {
      await apiClient.post('/servicing/calibrations/', values)
      message.success('Calibration scheduled successfully.')
      setScheduleOpen(false)
      scheduleForm.resetFields()
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const runAction = async (record: CalibrationRecord, action: 'start' | 'cancel') => {
    try {
      await apiClient.post(`/servicing/calibrations/${record.id}/${action}/`)
      message.success(action === 'start' ? 'Calibration started.' : 'Calibration cancelled.')
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }

  const submitCompletion = async (values: CompleteCalibrationValues) => {
    if (!completing) return
    setSubmitting(true)
    try {
      await apiClient.post(`/servicing/calibrations/${completing.id}/complete/`, {
        ...values,
        next_due_date: values.next_due_date || null,
        provider: values.provider ?? '',
        certificate_number: values.certificate_number ?? '',
        notes: values.notes ?? '',
      })
      message.success('Calibration completed and equipment status updated.')
      setCompleting(null)
      completeForm.resetFields()
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const columns: ColumnsType<CalibrationRecord> = [
    {
      title: 'Equipment',
      width: 230,
      render: (_, record) => (
        <div className="equipment-name-cell">
          <Text strong>{record.equipment_id}</Text>
          <Text type="secondary">{record.equipment_name}</Text>
        </div>
      ),
    },
    {
      title: 'Scheduled Date',
      dataIndex: 'scheduled_date',
      width: 150,
      render: (value: string, record) => (
        <Space orientation="vertical" size={2}>
          <span>{value}</span>
          {record.is_overdue && <Tag color="red">Overdue</Tag>}
        </Space>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      width: 130,
      render: (value: ServiceStatus) => <Tag color={statusColors[value]}>{statusLabels[value]}</Tag>,
    },
    {
      title: 'Result',
      dataIndex: 'result',
      width: 120,
      render: (value: string) => value ? <Tag color={value === 'failed' ? 'red' : 'green'}>{value.replace('_', ' ')}</Tag> : '—',
    },
    { title: 'Provider', dataIndex: 'provider', width: 170, render: (value: string) => value || '—' },
    { title: 'Certificate', dataIndex: 'certificate_number', width: 150, render: (value: string) => value || '—' },
    { title: 'Next Due', dataIndex: 'next_due_date', width: 130, render: (value: string | null) => value || '—' },
    {
      title: 'Actions',
      width: 230,
      fixed: 'right',
      render: (_, record) => canManage && (
        <Space>
          {record.status === 'scheduled' && (
            <Button size="small" type="primary" onClick={() => void runAction(record, 'start')}>Start</Button>
          )}
          {record.status === 'in_progress' && (
            <Button size="small" type="primary" onClick={() => {
              completeForm.resetFields()
              completeForm.setFieldValue('result', 'passed')
              setCompleting(record)
            }}>Complete</Button>
          )}
          {['scheduled', 'in_progress'].includes(record.status) && (
            <Button size="small" danger onClick={() => {
              Modal.confirm({
                title: 'Cancel calibration?',
                content: `This will cancel the work for ${record.equipment_id}.`,
                okText: 'Cancel calibration',
                okButtonProps: { danger: true },
                onOk: () => runAction(record, 'cancel'),
              })
            }}>Cancel</Button>
          )}
        </Space>
      ),
    },
  ]

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Calibration</Title>
          <Paragraph type="secondary">Schedule, execute, and document equipment calibration work.</Paragraph>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void loadData()}>Refresh</Button>
          {canManage && <Button type="primary" icon={<PlusOutlined />} onClick={() => setScheduleOpen(true)}>Schedule Calibration</Button>}
        </Space>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}><Card><Statistic title="Total Records" value={statistics.total} prefix={<SafetyCertificateOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Scheduled" value={statistics.by_status.scheduled ?? 0} prefix={<ClockCircleOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Completed" value={statistics.by_status.completed ?? 0} prefix={<CheckCircleOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Overdue" value={statistics.overdue} prefix={<WarningOutlined />} styles={{ content: { color: statistics.overdue ? '#cf1322' : undefined } }} /></Card></Col>
      </Row>

      <Card>
        <Tabs
          activeKey={statusFilter}
          onChange={(key) => setStatusFilter(key as 'all' | ServiceStatus)}
          items={[
            { key: 'all', label: 'All Records' },
            { key: 'scheduled', label: 'Scheduled' },
            { key: 'in_progress', label: 'In Progress' },
            { key: 'completed', label: 'Completed' },
            { key: 'cancelled', label: 'Cancelled' },
          ]}
        />
        <Table<CalibrationRecord>
          rowKey="id"
          loading={loading}
          columns={columns}
          dataSource={records}
          scroll={{ x: 1350 }}
          pagination={{ pageSize: 50, showSizeChanger: false }}
        />
      </Card>

      <Modal
        open={scheduleOpen}
        title="Schedule Calibration"
        okText="Schedule"
        confirmLoading={submitting}
        onCancel={() => setScheduleOpen(false)}
        onOk={() => scheduleForm.submit()}
      >
        <Form<ScheduleCalibrationValues> form={scheduleForm} layout="vertical" onFinish={submitSchedule}>
          <Form.Item name="equipment" label="Equipment" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={equipment.filter((item) => !['archived', 'checked_out'].includes(item.status)).map((item) => ({ value: item.id, label: `${item.equipment_id} — ${item.name}` }))}
            />
          </Form.Item>
          <Form.Item name="scheduled_date" label="Scheduled Date" rules={[{ required: true }]}>
            <Input type="date" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={Boolean(completing)}
        title={completing ? `Complete Calibration — ${completing.equipment_id}` : 'Complete Calibration'}
        okText="Complete"
        confirmLoading={submitting}
        onCancel={() => setCompleting(null)}
        onOk={() => completeForm.submit()}
      >
        <Form<CompleteCalibrationValues> form={completeForm} layout="vertical" onFinish={submitCompletion}>
          <Form.Item name="result" label="Result" rules={[{ required: true }]}>
            <Select options={[{ value: 'passed', label: 'Passed' }, { value: 'limited', label: 'Limited Use' }, { value: 'failed', label: 'Failed' }]} />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}><Form.Item name="next_due_date" label="Next Due Date"><Input type="date" /></Form.Item></Col>
            <Col span={12}><Form.Item name="provider" label="Calibration Provider"><Input /></Form.Item></Col>
          </Row>
          <Form.Item name="certificate_number" label="Certificate Number"><Input /></Form.Item>
          <Form.Item name="notes" label="Notes"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </Space>
  )
}
