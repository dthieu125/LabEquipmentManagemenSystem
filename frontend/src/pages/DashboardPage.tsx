import {
  AppstoreOutlined,
  ClockCircleOutlined,
  EnvironmentOutlined,
  ReloadOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons'
import { Button, Card, Col, Empty, Progress, Row, Space, Statistic, Table, Tag, Typography, message } from 'antd'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useLocation } from 'wouter'

import { apiClient, getApiErrorMessage } from '../api/client'
import { useRealtime } from '../realtime/useRealtime'
import type { DashboardBreakdown, DashboardOwner, DashboardSummary } from '../types/dashboard'

const { Paragraph, Text, Title } = Typography

const emptyDashboard: DashboardSummary = {
  metrics: {
    total_equipment: 0,
    available_equipment: 0,
    checked_out_equipment: 0,
    outside_lab_equipment: 0,
    inside_lab_equipment: 0,
    unassigned_equipment: 0,
    category_count: 0,
    owner_count: 0,
    active_borrowers: 0,
    overdue_transactions: 0,
  },
  by_status: [],
  by_category: [],
  by_location: [],
  by_owner: [],
  owners: [],
  recent_activity: [],
  generated_at: '',
}

function BreakdownList({ data, total }: { data: DashboardBreakdown[]; total: number }) {
  if (!data.length) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No data" />
  return (
    <Space orientation="vertical" size={14} className="full-width">
      {data.map((item) => (
        <div className="dashboard-breakdown" key={`${item.label}-${item.status ?? item.location_id ?? item.category_id ?? item.owner_id}`}>
          <div><Text>{item.label}</Text><Text strong>{item.count}</Text></div>
          <Progress percent={total ? Math.round((item.count / total) * 100) : 0} showInfo={false} size="small" />
        </div>
      ))}
    </Space>
  )
}

export function DashboardPage() {
  const [, navigate] = useLocation()
  const { status: realtimeStatus, lastEvent } = useRealtime()
  const [dashboard, setDashboard] = useState<DashboardSummary>(emptyDashboard)
  const [loading, setLoading] = useState(true)

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    try {
      const response = await apiClient.get<DashboardSummary>('/dashboard/summary/')
      setDashboard(response.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void loadDashboard() }, [loadDashboard])
  useEffect(() => {
    if (lastEvent && lastEvent.event !== 'realtime.connected' && lastEvent.event !== 'notification.created') {
      void loadDashboard()
    }
  }, [lastEvent, loadDashboard])

  const metrics = dashboard.metrics
  const generatedLabel = useMemo(
    () => dashboard.generated_at ? new Date(dashboard.generated_at).toLocaleTimeString() : '—',
    [dashboard.generated_at],
  )

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>Dashboard</Title>
          <Paragraph type="secondary">Live inventory, ownership, custody, location, and recent activity overview.</Paragraph>
        </div>
        <Space>
          <Tag color={realtimeStatus === 'connected' ? 'success' : 'warning'}>
            {realtimeStatus === 'connected' ? 'Live updates connected' : 'Live updates reconnecting'}
          </Tag>
          <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void loadDashboard()}>Refresh</Button>
        </Space>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/equipment')} className="dashboard-metric-card"><Statistic title="Total Equipment" value={metrics.total_equipment} prefix={<AppstoreOutlined />} /></Card></Col>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/equipment')} className="dashboard-metric-card"><Statistic title="Available" value={metrics.available_equipment} prefix={<SafetyCertificateOutlined />} /></Card></Col>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/borrow-return')} className="dashboard-metric-card"><Statistic title="Checked Out" value={metrics.checked_out_equipment} prefix={<TeamOutlined />} /></Card></Col>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/live-equipment')} className="dashboard-metric-card"><Statistic title="Outside Lab" value={metrics.outside_lab_equipment} prefix={<EnvironmentOutlined />} /></Card></Col>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/borrow-return')} className="dashboard-metric-card"><Statistic title="Overdue" value={metrics.overdue_transactions} prefix={<ClockCircleOutlined />} styles={{ content: { color: metrics.overdue_transactions ? '#cf1322' : undefined } }} /></Card></Col>
        <Col xs={12} md={8} xl={4}><Card onClick={() => navigate('/equipment')} className="dashboard-metric-card"><Statistic title="Owners" value={metrics.owner_count} prefix={<UserOutlined />} /></Card></Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} xl={6}><Card title="Equipment by Status" loading={loading}><BreakdownList data={dashboard.by_status} total={metrics.total_equipment} /></Card></Col>
        <Col xs={24} xl={6}><Card title="Equipment by Category" loading={loading}><BreakdownList data={dashboard.by_category} total={metrics.total_equipment} /></Card></Col>
        <Col xs={24} xl={6}><Card title="Equipment by Location" loading={loading}><BreakdownList data={dashboard.by_location} total={metrics.total_equipment} /></Card></Col>
        <Col xs={24} xl={6}><Card title="Equipment by Owner" loading={loading}><BreakdownList data={dashboard.by_owner} total={metrics.total_equipment} /></Card></Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} xl={14}>
          <Card title="Current Owners" loading={loading}>
            <Table<DashboardOwner>
              rowKey="user_id"
              dataSource={dashboard.owners}
              pagination={{ pageSize: 5, showSizeChanger: false }}
              columns={[
                { title: 'Owner', render: (_, record) => <div className="equipment-name-cell"><Text strong>{record.name}</Text><Text type="secondary">{record.email}</Text></div> },
                { title: 'Equipment', dataIndex: 'equipment_count', width: 100 },
                { title: 'Devices and Destinations', render: (_, record) => <Space size={[4, 4]} wrap>{record.equipment.map((item) => <Tag key={item.id}>{item.equipment_id} · {item.destination}</Tag>)}</Space> },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} xl={10}>
          <Card title="Recent Activity" loading={loading} extra={<Text type="secondary">Updated {generatedLabel}</Text>}>
            <Space orientation="vertical" size={14} className="full-width">
              {dashboard.recent_activity.map((activity) => (
                <div className="activity-entry" key={activity.id}>
                  <Text strong>{activity.action.replaceAll('.', ' · ').replaceAll('_', ' ')}</Text>
                  <Text type="secondary">{activity.actor_email || 'System'} · {new Date(activity.created_at).toLocaleString()}</Text>
                </div>
              ))}
              {!dashboard.recent_activity.length && <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} />}
            </Space>
          </Card>
        </Col>
      </Row>
    </Space>
  )
}
