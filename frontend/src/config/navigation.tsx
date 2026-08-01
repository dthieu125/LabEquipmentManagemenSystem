import {
  AuditOutlined,
  BarChartOutlined,
  CalendarOutlined,
  DashboardOutlined,
  DatabaseOutlined,
  ExportOutlined,
  ImportOutlined,
  LaptopOutlined,
  SafetyCertificateOutlined,
  SettingOutlined,
  SwapOutlined,
  TeamOutlined,
  ToolOutlined,
} from '@ant-design/icons'
import type { ReactNode } from 'react'

export interface NavigationItem {
  key: string
  label: string
  path: string
  icon: ReactNode
  permission?: string
}

export const navigationItems: NavigationItem[] = [
  { key: 'dashboard', label: 'Dashboard', path: '/', icon: <DashboardOutlined />, permission: 'dashboard.view' },
  { key: 'equipment', label: 'Equipment', path: '/equipment', icon: <DatabaseOutlined />, permission: 'equipment.view' },
  {
    key: 'live-equipment',
    label: 'Live Equipment',
    path: '/live-equipment',
    icon: <LaptopOutlined />,
    permission: 'equipment.view',
  },
  {
    key: 'borrow-return',
    label: 'Borrow & Return',
    path: '/borrow-return',
    icon: <SwapOutlined />,
    permission: 'custody.view',
  },
  {
    key: 'calibration',
    label: 'Calibration',
    path: '/calibration',
    icon: <SafetyCertificateOutlined />,
    permission: 'servicing.calibration_view',
  },
  { key: 'maintenance', label: 'Maintenance', path: '/maintenance', icon: <ToolOutlined />, permission: 'servicing.maintenance_view' },
  { key: 'import', label: 'Import', path: '/import', icon: <ImportOutlined />, permission: 'data.import' },
  { key: 'exports', label: 'Exports', path: '/exports', icon: <ExportOutlined />, permission: 'data.export' },
  { key: 'reports', label: 'Reports', path: '/reports', icon: <BarChartOutlined />, permission: 'dashboard.view' },
  { key: 'users', label: 'Users & Roles', path: '/users', icon: <TeamOutlined />, permission: 'users.view' },
  { key: 'audit', label: 'Audit Logs', path: '/audit', icon: <AuditOutlined />, permission: 'audit.view' },
  { key: 'settings', label: 'Settings', path: '/settings', icon: <SettingOutlined />, permission: 'settings.manage' },
  {
    key: 'phase-plan',
    label: 'Delivery Plan',
    path: '/delivery-plan',
    icon: <CalendarOutlined />,
  },
]

export function visibleNavigationItems(permissions: string[]): NavigationItem[] {
  const granted = new Set(permissions)
  return navigationItems.filter((item) => !item.permission || granted.has(item.permission))
}
