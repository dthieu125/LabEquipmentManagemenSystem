import { ConfigProvider, Spin } from 'antd'
import { lazy, Suspense } from 'react'
import { Redirect, Route, Switch } from 'wouter'

import { AuthProvider } from './auth/AuthContext'
import { useAuth } from './auth/useAuth'
import { AppShell } from './components/AppShell'
import { navigationItems } from './config/navigation'
import { LoginPage } from './pages/LoginPage'
import { PhaseOneOverview } from './pages/PhaseOneOverview'
import { PlaceholderPage } from './pages/PlaceholderPage'
import { RealtimeProvider } from './realtime/RealtimeProvider'

const EquipmentPage = lazy(() =>
  import('./pages/EquipmentPage').then((module) => ({ default: module.EquipmentPage })),
)
const InventorySetupPage = lazy(() =>
  import('./pages/InventorySetupPage').then((module) => ({ default: module.InventorySetupPage })),
)
const BorrowReturnPage = lazy(() =>
  import('./pages/BorrowReturnPage').then((module) => ({ default: module.BorrowReturnPage })),
)
const DataExchangePage = lazy(() =>
  import('./pages/DataExchangePage').then((module) => ({ default: module.DataExchangePage })),
)
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((module) => ({ default: module.DashboardPage })),
)
const LiveEquipmentPage = lazy(() =>
  import('./pages/LiveEquipmentPage').then((module) => ({ default: module.LiveEquipmentPage })),
)
const UsersRolesPage = lazy(() =>
  import('./pages/UsersRolesPage').then((module) => ({ default: module.UsersRolesPage })),
)
const CalibrationPage = lazy(() =>
  import('./pages/CalibrationPage').then((module) => ({ default: module.CalibrationPage })),
)
const MaintenancePage = lazy(() =>
  import('./pages/MaintenancePage').then((module) => ({ default: module.MaintenancePage })),
)
const SystemSettingsPage = lazy(() =>
  import('./pages/SystemSettingsPage').then((module) => ({ default: module.SystemSettingsPage })),
)

function AuthenticatedApplication() {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="app-loading" aria-label="Loading application">
        <Spin size="large" />
      </div>
    )
  }
  if (!user) return <LoginPage />

  return (
    <RealtimeProvider>
      <AppShell>
        <Suspense
          fallback={
            <div className="route-loading">
              <Spin size="large" />
            </div>
          }
        >
          <Switch>
            <Route path="/" component={DashboardPage} />
            <Route path="/live-equipment" component={LiveEquipmentPage} />
            <Route path="/equipment/settings" component={InventorySetupPage} />
            <Route path="/equipment" component={EquipmentPage} />
            <Route path="/borrow-return" component={BorrowReturnPage} />
            <Route path="/calibration" component={CalibrationPage} />
            <Route path="/maintenance" component={MaintenancePage} />
            <Route path="/users" component={UsersRolesPage} />
            <Route path="/settings" component={SystemSettingsPage} />
            <Route path="/import">
              <DataExchangePage initialTab="import" />
            </Route>
            <Route path="/exports">
              <DataExchangePage initialTab="export" />
            </Route>
            <Route path="/delivery-plan" component={PhaseOneOverview} />
            {navigationItems
              .filter(
                (item) =>
                  ![
                    'dashboard',
                    'equipment',
                    'live-equipment',
                    'borrow-return',
                    'calibration',
                    'maintenance',
                    'users',
                    'settings',
                    'import',
                    'exports',
                    'phase-plan',
                  ].includes(item.key),
              )
              .map((item) => (
                <Route key={item.key} path={item.path}>
                  <PlaceholderPage title={item.label} />
                </Route>
              ))}
            <Route>
              <Redirect to="/" replace />
            </Route>
          </Switch>
        </Suspense>
      </AppShell>
    </RealtimeProvider>
  )
}

export function App() {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#0b5cad',
          borderRadius: 8,
          colorBgLayout: '#f4f7fb',
          fontFamily:
            "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        },
      }}
    >
      <AuthProvider>
        <AuthenticatedApplication />
      </AuthProvider>
    </ConfigProvider>
  )
}
