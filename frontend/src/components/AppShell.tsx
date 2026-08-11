import { BellOutlined, MenuFoldOutlined, MenuUnfoldOutlined, UserOutlined } from '@ant-design/icons'
import { Avatar, Badge, Breadcrumb, Button, Dropdown, Empty, Layout, List, Menu, Popover, Space, Tag, Typography, message } from 'antd'
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'
import { useLocation } from 'wouter'

import { visibleNavigationItems } from '../config/navigation'
import { useAuth } from '../auth/useAuth'
import { apiClient, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import { ReleaseUpdateNotice } from './ReleaseUpdateNotice'
import { useRealtime } from '../realtime/useRealtime'
import type { NotificationRecord, NotificationStatistics } from '../types/realtime'

const { Header, Content, Sider } = Layout

interface AppShellProps {
  children: ReactNode
}

export function AppShell({ children }: AppShellProps) {
  const { user, logout } = useAuth()
  const { lastEvent } = useRealtime()
  const [collapsed, setCollapsed] = useState(false)
  const [location, navigate] = useLocation()
  const [notifications, setNotifications] = useState<NotificationRecord[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const navigationItems = useMemo(
    () => visibleNavigationItems(user?.permissions ?? []),
    [user?.permissions],
  )

  const loadNotifications = useCallback(async () => {
    try {
      const [listResponse, statisticsResponse] = await Promise.all([
        apiClient.get<PaginatedResponse<NotificationRecord>>('/notifications/'),
        apiClient.get<NotificationStatistics>('/notifications/statistics/'),
      ])
      setNotifications(listResponse.data.results.slice(0, 10))
      setUnreadCount(statisticsResponse.data.unread_count)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }, [])

  useEffect(() => { void loadNotifications() }, [loadNotifications])
  useEffect(() => {
    if (lastEvent?.event === 'notification.created') void loadNotifications()
  }, [lastEvent, loadNotifications])

  const markRead = async (notification: NotificationRecord) => {
    if (!notification.is_read) {
      try {
        await apiClient.post(`/notifications/${notification.id}/mark-read/`)
        await loadNotifications()
      } catch (error) {
        message.error(getApiErrorMessage(error))
        return
      }
    }
    setNotificationsOpen(false)
    if (notification.link) navigate(notification.link)
  }

  const markAllRead = async () => {
    try {
      await apiClient.post('/notifications/mark-all-read/')
      await loadNotifications()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    }
  }

  const notificationContent = (
    <div className="notification-popover">
      <div className="notification-heading">
        <Typography.Text strong>Notifications</Typography.Text>
        <Button type="link" size="small" disabled={!unreadCount} onClick={() => void markAllRead()}>Mark all read</Button>
      </div>
      {notifications.length ? (
        <List
          dataSource={notifications}
          renderItem={(notification) => (
            <List.Item className={notification.is_read ? '' : 'notification-unread'} onClick={() => void markRead(notification)}>
              <List.Item.Meta
                title={<Space><Typography.Text strong={!notification.is_read}>{notification.title}</Typography.Text><Tag color={notification.level}>{notification.level}</Tag></Space>}
                description={<><Typography.Paragraph ellipsis={{ rows: 2 }}>{notification.message}</Typography.Paragraph><Typography.Text type="secondary">{new Date(notification.created_at).toLocaleString()}</Typography.Text></>}
              />
            </List.Item>
          )}
        />
      ) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No notifications" />}
    </div>
  )

  const currentItem = useMemo(
    () =>
      navigationItems.find((item) =>
        item.path === '/' ? location === '/' : location.startsWith(item.path),
      ) ?? navigationItems[0],
    [location, navigationItems],
  )

  return (
    <Layout className="app-layout">
      <ReleaseUpdateNotice />
      <Sider
        breakpoint="lg"
        collapsedWidth={72}
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        trigger={null}
        width={248}
        className="app-sider"
      >
        <div className="brand" aria-label="Lab Equipment Manager">
          <div className="brand-mark">LE</div>
          {!collapsed && (
            <div className="brand-copy">
              <strong>Lab Equipment</strong>
              <span>Management System</span>
            </div>
          )}
        </div>
        <Menu
          mode="inline"
          selectedKeys={[currentItem.key]}
          items={navigationItems.map((item) => ({
            key: item.key,
            icon: item.icon,
            label: item.label,
            onClick: () => navigate(item.path),
          }))}
        />
      </Sider>

      <Layout>
        <Header className="app-header">
          <Button
            aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
            type="text"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={() => setCollapsed((value) => !value)}
          />
          <Space size="middle">
            <Popover trigger="click" placement="bottomRight" open={notificationsOpen} onOpenChange={setNotificationsOpen} content={notificationContent}>
              <Badge count={unreadCount} size="small">
                <Button aria-label="Notifications" type="text" icon={<BellOutlined />} />
              </Badge>
            </Popover>
            <Dropdown
              trigger={['click']}
              menu={{
                items: [
                  { key: 'email', label: user?.email, disabled: true },
                  { type: 'divider' },
                  { key: 'logout', label: 'Sign out', onClick: logout },
                ],
              }}
            >
              <Space size="small" className="user-summary user-menu">
                <Avatar icon={<UserOutlined />} />
                <div>
                  <Typography.Text strong>
                    {user?.display_name || user?.first_name || user?.email}
                  </Typography.Text>
                  <Typography.Text type="secondary">
                    {user?.roles[0] || (user?.is_superuser ? 'System Administrator' : 'User')}
                  </Typography.Text>
                </div>
              </Space>
            </Dropdown>
          </Space>
        </Header>

        <Content className="app-content">
          <Breadcrumb items={[{ title: 'Lab Equipment Manager' }, { title: currentItem.label }]} />
          <main className="page-content">
            {children}
          </main>
        </Content>
      </Layout>
    </Layout>
  )
}
