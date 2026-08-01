import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  EyeOutlined,
  LoginOutlined,
  ReloadOutlined,
  SearchOutlined,
  TeamOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import {
  Button,
  Card,
  Checkbox,
  Col,
  Descriptions,
  Drawer,
  Form,
  Input,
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
import { useCallback, useEffect, useMemo, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import type {
  BorrowStatus,
  BorrowTransaction,
  BorrowTransactionItem,
  CustodyStatistics,
  Equipment,
  EquipmentLocation,
  ReturnCondition,
  UserDirectoryEntry,
} from '../types/inventory'

const { Paragraph, Text, Title } = Typography

type TransactionView = 'active' | 'overdue' | 'history'

interface CheckoutFormValues {
  borrower: string
  equipment_ids: string[]
  purpose: string
  due_at: string
  destination_type: 'inside_lab' | 'outside_lab'
  destination_location?: string
  external_destination?: string
  checkout_condition?: string
  notes?: string
}

interface ReturnFormValues {
  item_ids: string[]
  return_location: string
  return_condition: ReturnCondition
  return_notes?: string
}

const statusLabels: Record<BorrowStatus, string> = {
  open: 'Open',
  partially_returned: 'Partially Returned',
  returned: 'Returned',
}

const statusColors: Record<BorrowStatus, string> = {
  open: 'blue',
  partially_returned: 'orange',
  returned: 'green',
}

function futureLocalDate(days: number): string {
  const value = new Date(Date.now() + days * 24 * 60 * 60 * 1000)
  value.setMinutes(value.getMinutes() - value.getTimezoneOffset())
  return value.toISOString().slice(0, 16)
}

function transactionDestination(record: BorrowTransaction): string {
  return record.destination_type === 'outside_lab'
    ? record.external_destination
    : record.destination_location_name || 'Inside lab'
}

export function BorrowReturnPage() {
  const [checkoutForm] = Form.useForm<CheckoutFormValues>()
  const [returnForm] = Form.useForm<ReturnFormValues>()
  const destinationType = Form.useWatch('destination_type', checkoutForm)
  const [transactions, setTransactions] = useState<BorrowTransaction[]>([])
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [locations, setLocations] = useState<EquipmentLocation[]>([])
  const [users, setUsers] = useState<UserDirectoryEntry[]>([])
  const [statistics, setStatistics] = useState<CustodyStatistics>({
    active_transactions: 0,
    checked_out_equipment: 0,
    overdue_transactions: 0,
    active_borrowers: 0,
  })
  const [view, setView] = useState<TransactionView>('active')
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [searchDraft, setSearchDraft] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [checkoutOpen, setCheckoutOpen] = useState(false)
  const [returningTransaction, setReturningTransaction] = useState<BorrowTransaction | null>(null)
  const [viewingTransaction, setViewingTransaction] = useState<BorrowTransaction | null>(null)

  const internalLocations = useMemo(
    () =>
      locations.filter(
        (location) =>
          location.is_active && ['lab', 'storage'].includes(location.location_type),
      ),
    [locations],
  )

  const loadMasterData = useCallback(async () => {
    try {
      const [equipmentData, locationData, userData] = await Promise.all([
        fetchAll<Equipment>('/inventory/equipment/', { status: 'available' }),
        fetchAll<EquipmentLocation>('/inventory/locations/', { ordering: 'name' }),
        fetchAll<UserDirectoryEntry>('/auth/users/', { ordering: 'display_name,email' }),
      ])
      setEquipment(equipmentData)
      setLocations(locationData)
      setUsers(userData)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }, [])

  const loadTransactions = useCallback(async () => {
    setLoading(true)
    try {
      const params: Record<string, unknown> = {
        page,
        search: search || undefined,
        ordering: '-checked_out_at',
      }
      if (view === 'active') params.status__in = 'open,partially_returned'
      if (view === 'history') params.status = 'returned'
      if (view === 'overdue') params.overdue = true
      const [listResponse, statisticsResponse] = await Promise.all([
        apiClient.get<PaginatedResponse<BorrowTransaction>>('/custody/transactions/', {
          params,
        }),
        apiClient.get<CustodyStatistics>('/custody/transactions/statistics/'),
      ])
      setTransactions(listResponse.data.results)
      setTotal(listResponse.data.count)
      setStatistics(statisticsResponse.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [page, search, view])

  useEffect(() => {
    void loadMasterData()
  }, [loadMasterData])

  useEffect(() => {
    void loadTransactions()
  }, [loadTransactions])

  const openCheckout = () => {
    checkoutForm.resetFields()
    checkoutForm.setFieldsValue({
      due_at: futureLocalDate(7),
      destination_type: 'outside_lab',
      equipment_ids: [],
    })
    setCheckoutOpen(true)
  }

  const submitCheckout = async (values: CheckoutFormValues) => {
    setSubmitting(true)
    try {
      await apiClient.post('/custody/transactions/', {
        borrower: values.borrower,
        items: values.equipment_ids.map((equipmentId) => ({
          equipment: equipmentId,
          checkout_condition: values.checkout_condition ?? '',
        })),
        purpose: values.purpose,
        due_at: new Date(values.due_at).toISOString(),
        destination_type: values.destination_type,
        destination_location:
          values.destination_type === 'inside_lab' ? values.destination_location : null,
        external_destination:
          values.destination_type === 'outside_lab' ? values.external_destination : '',
        notes: values.notes ?? '',
      })
      message.success('Equipment checked out successfully.')
      setCheckoutOpen(false)
      await Promise.all([loadTransactions(), loadMasterData()])
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const openReturn = (record: BorrowTransaction) => {
    const openItems = record.items.filter((item) => !item.is_returned)
    returnForm.resetFields()
    returnForm.setFieldsValue({
      item_ids: openItems.map((item) => item.id),
      return_condition: 'good',
    })
    setReturningTransaction(record)
  }

  const submitReturn = async (values: ReturnFormValues) => {
    if (!returningTransaction) return
    setSubmitting(true)
    try {
      await apiClient.post(`/custody/transactions/${returningTransaction.id}/return/`, {
        return_location: values.return_location,
        items: values.item_ids.map((itemId) => ({
          item_id: itemId,
          return_condition: values.return_condition,
          return_notes: values.return_notes ?? '',
        })),
      })
      message.success('Return recorded successfully.')
      setReturningTransaction(null)
      await Promise.all([loadTransactions(), loadMasterData()])
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const columns: ColumnsType<BorrowTransaction> = [
    {
      title: 'Transaction',
      dataIndex: 'transaction_number',
      width: 190,
      render: (value: string, record) => (
        <Button type="link" className="table-primary-link" onClick={() => setViewingTransaction(record)}>
          {value}
        </Button>
      ),
    },
    {
      title: 'Borrower',
      width: 200,
      render: (_, record) => (
        <div className="equipment-name-cell">
          <Text strong>{record.borrower_name || record.borrower_email}</Text>
          <Text type="secondary">{record.borrower_email}</Text>
        </div>
      ),
    },
    {
      title: 'Equipment',
      width: 260,
      render: (_, record) => (
        <Space size={[4, 4]} wrap>
          {record.items.map((item) => (
            <Tag key={item.id} color={item.is_returned ? 'default' : 'blue'}>
              {item.equipment_id}
            </Tag>
          ))}
        </Space>
      ),
    },
    {
      title: 'Destination',
      width: 190,
      render: (_, record) => transactionDestination(record),
    },
    {
      title: 'Due',
      dataIndex: 'due_at',
      width: 170,
      render: (value: string, record) => (
        <Space orientation="vertical" size={0}>
          <span>{new Date(value).toLocaleString()}</span>
          {record.is_overdue && <Tag color="red">Overdue</Tag>}
        </Space>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      width: 160,
      render: (value: BorrowStatus) => <Tag color={statusColors[value]}>{statusLabels[value]}</Tag>,
    },
    {
      title: 'Actions',
      width: 130,
      fixed: 'right',
      render: (_, record) => (
        <Space>
          <Button
            type="text"
            icon={<EyeOutlined />}
            aria-label={`View ${record.transaction_number}`}
            onClick={() => setViewingTransaction(record)}
          />
          {record.status !== 'returned' && (
            <Button type="primary" size="small" onClick={() => openReturn(record)}>
              Return
            </Button>
          )}
        </Space>
      ),
    },
  ]

  const itemColumns: ColumnsType<BorrowTransactionItem> = [
    { title: 'Equipment ID', dataIndex: 'equipment_id' },
    { title: 'Name', dataIndex: 'equipment_name' },
    { title: 'Checkout Condition', dataIndex: 'checkout_condition', render: (value: string) => value || '—' },
    {
      title: 'Return',
      render: (_, item) =>
        item.is_returned ? (
          <Tag color="green">{item.return_condition.replace('_', ' ')}</Tag>
        ) : (
          <Tag color="blue">Outstanding</Tag>
        ),
    },
  ]

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Borrow & Return</Title>
          <Paragraph type="secondary">
            Control equipment custody, due dates, external destinations, and return condition.
          </Paragraph>
        </div>
        <Button type="primary" icon={<LoginOutlined />} onClick={openCheckout}>
          Checkout Equipment
        </Button>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} md={6}>
          <Card><Statistic title="Checked Out" value={statistics.checked_out_equipment} prefix={<LoginOutlined />} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card><Statistic title="Active Transactions" value={statistics.active_transactions} prefix={<ClockCircleOutlined />} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card><Statistic title="Overdue" value={statistics.overdue_transactions} prefix={<WarningOutlined />} styles={{ content: { color: statistics.overdue_transactions ? '#cf1322' : undefined } }} /></Card>
        </Col>
        <Col xs={12} md={6}>
          <Card><Statistic title="Active Borrowers" value={statistics.active_borrowers} prefix={<TeamOutlined />} /></Card>
        </Col>
      </Row>

      <Card>
        <div className="custody-list-header">
          <Tabs
            activeKey={view}
            onChange={(key) => {
              setPage(1)
              setView(key as TransactionView)
            }}
            items={[
              { key: 'active', label: 'Active Custody' },
              { key: 'overdue', label: `Overdue (${statistics.overdue_transactions})` },
              { key: 'history', label: 'Return History' },
            ]}
          />
          <Space>
            <Input
              allowClear
              value={searchDraft}
              onChange={(event) => setSearchDraft(event.target.value)}
              onPressEnter={() => setSearch(searchDraft.trim())}
              prefix={<SearchOutlined />}
              placeholder="Search transaction, borrower, equipment…"
            />
            <Button
              icon={<SearchOutlined />}
              onClick={() => {
                setPage(1)
                setSearch(searchDraft.trim())
              }}
            />
            <Button icon={<ReloadOutlined />} onClick={() => void loadTransactions()} />
          </Space>
        </div>
        <Table<BorrowTransaction>
          rowKey="id"
          loading={loading}
          columns={columns}
          dataSource={transactions}
          scroll={{ x: 1300 }}
          pagination={{
            current: page,
            pageSize: 50,
            showSizeChanger: false,
            total,
            onChange: setPage,
            showTotal: (count) => `${count} transactions`,
          }}
        />
      </Card>

      <Modal
        open={checkoutOpen}
        title="Checkout Equipment"
        width={760}
        okText="Confirm checkout"
        confirmLoading={submitting}
        onCancel={() => setCheckoutOpen(false)}
        onOk={() => checkoutForm.submit()}
      >
        <Form<CheckoutFormValues> form={checkoutForm} layout="vertical" onFinish={submitCheckout}>
          <Form.Item label="Equipment" name="equipment_ids" rules={[{ required: true }]}>
            <Select
              mode="multiple"
              showSearch
              optionFilterProp="label"
              placeholder="Select available equipment"
              options={equipment.map((item) => ({
                value: item.id,
                label: `${item.equipment_id} — ${item.name}`,
              }))}
            />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="Borrower" name="borrower" rules={[{ required: true }]}>
                <Select
                  showSearch
                  optionFilterProp="label"
                  options={users.map((user) => ({
                    value: user.id,
                    label: `${user.name} (${user.email})`,
                  }))}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Due Date" name="due_at" rules={[{ required: true }]}>
                <Input type="datetime-local" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item label="Purpose" name="purpose" rules={[{ required: true }]}>
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item label="Destination" name="destination_type" rules={[{ required: true }]}>
            <Radio.Group
              options={[
                { value: 'inside_lab', label: 'Inside Lab' },
                { value: 'outside_lab', label: 'Outside Lab' },
              ]}
            />
          </Form.Item>
          {destinationType === 'inside_lab' ? (
            <Form.Item
              label="Destination Location"
              name="destination_location"
              rules={[{ required: true }]}
            >
              <Select options={internalLocations.map((item) => ({ value: item.id, label: item.name }))} />
            </Form.Item>
          ) : (
            <Form.Item
              label="Outside Destination"
              name="external_destination"
              rules={[{ required: true }]}
            >
              <Input placeholder="Customer Site A" />
            </Form.Item>
          )}
          <Form.Item label="Condition at Checkout" name="checkout_condition">
            <Input.TextArea rows={2} placeholder="Operational, accessories included…" />
          </Form.Item>
          <Form.Item label="Notes" name="notes">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        open={Boolean(returningTransaction)}
        title={returningTransaction ? `Return ${returningTransaction.transaction_number}` : 'Return Equipment'}
        width={680}
        okText="Confirm return"
        confirmLoading={submitting}
        onCancel={() => setReturningTransaction(null)}
        onOk={() => returnForm.submit()}
      >
        <Form<ReturnFormValues> form={returnForm} layout="vertical" onFinish={submitReturn}>
          <Form.Item
            label="Equipment to Return"
            name="item_ids"
            rules={[{ required: true, message: 'Select at least one device.' }]}
          >
            <Checkbox.Group
              className="return-items"
              options={(returningTransaction?.items ?? [])
                .filter((item) => !item.is_returned)
                .map((item) => ({
                  value: item.id,
                  label: `${item.equipment_id} — ${item.equipment_name}`,
                }))}
            />
          </Form.Item>
          <Form.Item label="Return Location" name="return_location" rules={[{ required: true }]}>
            <Select options={internalLocations.map((item) => ({ value: item.id, label: item.name }))} />
          </Form.Item>
          <Form.Item label="Return Condition" name="return_condition" rules={[{ required: true }]}>
            <Select
              options={[
                { value: 'good', label: 'Good' },
                { value: 'needs_inspection', label: 'Needs Inspection' },
                { value: 'damaged', label: 'Damaged' },
              ]}
            />
          </Form.Item>
          <Form.Item label="Return Notes" name="return_notes">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        open={Boolean(viewingTransaction)}
        title={viewingTransaction?.transaction_number}
        size={760}
        onClose={() => setViewingTransaction(null)}
        extra={
          viewingTransaction && viewingTransaction.status !== 'returned' && (
            <Button type="primary" onClick={() => openReturn(viewingTransaction)}>
              Return Equipment
            </Button>
          )
        }
      >
        {viewingTransaction && (
          <Space orientation="vertical" size={24} className="full-width">
            <Descriptions bordered size="small" column={2}>
              <Descriptions.Item label="Borrower">{viewingTransaction.borrower_name || viewingTransaction.borrower_email}</Descriptions.Item>
              <Descriptions.Item label="Status"><Tag color={statusColors[viewingTransaction.status]}>{statusLabels[viewingTransaction.status]}</Tag></Descriptions.Item>
              <Descriptions.Item label="Checked Out">{new Date(viewingTransaction.checked_out_at).toLocaleString()}</Descriptions.Item>
              <Descriptions.Item label="Due">{new Date(viewingTransaction.due_at).toLocaleString()}</Descriptions.Item>
              <Descriptions.Item label="Destination" span={2}>{transactionDestination(viewingTransaction)}</Descriptions.Item>
              <Descriptions.Item label="Purpose" span={2}>{viewingTransaction.purpose}</Descriptions.Item>
              <Descriptions.Item label="Notes" span={2}>{viewingTransaction.notes || '—'}</Descriptions.Item>
            </Descriptions>
            <Table
              rowKey="id"
              columns={itemColumns}
              dataSource={viewingTransaction.items}
              pagination={false}
              size="small"
            />
            {viewingTransaction.status === 'returned' && (
              <Tag icon={<CheckCircleOutlined />} color="success">All equipment returned</Tag>
            )}
          </Space>
        )}
      </Drawer>
    </Space>
  )
}
