import {
  ApiOutlined,
  CheckCircleFilled,
  DatabaseOutlined,
  DashboardOutlined,
  LaptopOutlined,
  NotificationOutlined,
  SwapOutlined,
} from '@ant-design/icons'
import { Alert, Card, Col, Progress, Row, Space, Tag, Timeline, Typography } from 'antd'

const { Paragraph, Text, Title } = Typography

const foundationAreas = [
  {
    icon: <DatabaseOutlined />,
    title: 'Equipment records',
    detail: 'Create, edit, search, filter, inspect, and archive controlled equipment records.',
  },
  {
    icon: <ApiOutlined />,
    title: 'Flexible attributes',
    detail: 'Typed reusable fields are suggested globally or for a selected equipment category.',
  },
  {
    icon: <SwapOutlined />,
    title: 'Controlled checkout and return',
    detail: 'Issue one or more available devices and record partial or final returns safely.',
  },
  {
    icon: <DashboardOutlined />,
    title: 'Operational dashboard',
    detail: 'See inventory, category, location, custody, overdue, and activity metrics together.',
  },
  {
    icon: <LaptopOutlined />,
    title: 'Live equipment list',
    detail: 'Receive equipment, location, status, and custodian changes without a page reload.',
  },
  {
    icon: <NotificationOutlined />,
    title: 'User notifications',
    detail: 'Get realtime checkout, return, import, export, and failure messages in the header.',
  },
]

export function PhaseOneOverview() {
  return (
    <Space orientation="vertical" size={24} className="full-width">
      <section className="hero-panel">
        <div>
          <Tag color="green">PHASE 5</Tag>
          <Title level={1}>Live laboratory operations are ready</Title>
          <Paragraph>
            Monitor equipment, locations, custodians, overdue work, recent changes, and personal
            notifications as laboratory operations happen.
          </Paragraph>
        </div>
        <div className="phase-progress" aria-label="Phase 5 completion">
          <Progress type="circle" percent={100} size={104} />
          <Text strong>Realtime ready</Text>
        </div>
      </section>

      <Alert
        type="info"
        showIcon
        message="Inventory, custody, data exchange, dashboard, realtime list, and notifications are operational."
        description="Permission administration, calibration, maintenance, and production hardening remain scheduled for Phase 6 and later."
      />

      <Row gutter={[16, 16]}>
        {foundationAreas.map((area) => (
          <Col xs={24} md={12} xl={8} key={area.title}>
            <Card className="foundation-card">
              <Space align="start" size="middle">
                <div className="feature-icon">{area.icon}</div>
                <div>
                  <Title level={4}>{area.title}</Title>
                  <Paragraph type="secondary">{area.detail}</Paragraph>
                </div>
              </Space>
            </Card>
          </Col>
        ))}
      </Row>

      <Card title="Approved delivery path">
        <Timeline
          items={[
            {
              color: 'green',
              dot: <CheckCircleFilled />,
              children: <Text strong>Phase 1 - Foundation and design</Text>,
            },
            {
              color: 'green',
              dot: <CheckCircleFilled />,
              children: <Text strong>Phase 2 - Equipment inventory and flexible custom fields</Text>,
            },
            {
              color: 'green',
              dot: <CheckCircleFilled />,
              children: <Text strong>Phase 3 - Borrow, return, custody and movement history</Text>,
            },
            {
              color: 'green',
              dot: <CheckCircleFilled />,
              children: <Text strong>Phase 4 - Excel/CSV import and export</Text>,
            },
            {
              color: 'green',
              dot: <CheckCircleFilled />,
              children: <Text strong>Phase 5 - Dashboard, realtime list and notifications</Text>,
            },
            { children: 'Phase 6+ - Permission administration, calibration and production hardening' },
          ]}
        />
      </Card>
    </Space>
  )
}
