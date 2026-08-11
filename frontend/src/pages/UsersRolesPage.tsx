import {
  EditOutlined,
  CrownOutlined,
  KeyOutlined,
  PlusOutlined,
  ReloadOutlined,
  SafetyOutlined,
  TeamOutlined,
  UserOutlined,
  UserSwitchOutlined,
} from '@ant-design/icons'
import {
  Alert,
  Button,
  Card,
  Checkbox,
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
import { useCallback, useEffect, useMemo, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage, type PaginatedResponse } from '../api/client'
import { useAuth } from '../auth/useAuth'
import type {
  AccessUser,
  AdminProxy,
  AdminProxyResponse,
  BusinessPermission,
  PermissionOverrideEffect,
  RoleSummary,
} from '../types/access'

const { Paragraph, Text, Title } = Typography

interface UserFormValues {
  email: string
  display_name?: string
  first_name?: string
  last_name?: string
  password?: string
  role_ids?: string[]
  is_active: boolean
}

interface RoleFormValues {
  name: string
  description?: string
  permission_keys?: string[]
  is_active: boolean
}

type OverrideValue = PermissionOverrideEffect | 'inherit'

export function UsersRolesPage() {
  const { user: currentUser, refreshUser } = useAuth()
  const canManageUsers = currentUser?.permissions.includes('users.manage') ?? false
  const canManageRoles = currentUser?.permissions.includes('roles.manage') ?? false
  const canManagePermissions = currentUser?.permissions.includes('permissions.manage') ?? false
  const [userForm] = Form.useForm<UserFormValues>()
  const [roleForm] = Form.useForm<RoleFormValues>()
  const [users, setUsers] = useState<AccessUser[]>([])
  const [roles, setRoles] = useState<RoleSummary[]>([])
  const [permissions, setPermissions] = useState<BusinessPermission[]>([])
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [editingUser, setEditingUser] = useState<AccessUser | null>(null)
  const [userModalOpen, setUserModalOpen] = useState(false)
  const [editingRole, setEditingRole] = useState<RoleSummary | null>(null)
  const [roleModalOpen, setRoleModalOpen] = useState(false)
  const [overrides, setOverrides] = useState<Record<string, OverrideValue>>({})
  const [adminProxy, setAdminProxy] = useState<AdminProxy | null>(null)
  const [proxyBusy, setProxyBusy] = useState(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const userPromise = apiClient.get<PaginatedResponse<AccessUser>>('/auth/access-users/')
      const rolePromise = canManageRoles
        ? fetchAll<RoleSummary>('/auth/roles/')
        : Promise.resolve([])
      const permissionPromise = canManagePermissions
        ? fetchAll<BusinessPermission>('/auth/permissions/')
        : Promise.resolve([])
      const proxyPromise = currentUser?.is_administrator
        ? apiClient.get<AdminProxyResponse>('/auth/admin-proxy/')
        : Promise.resolve({ data: { proxy: null } })
      const [userResponse, roleData, permissionData, proxyResponse] = await Promise.all([
        userPromise,
        rolePromise,
        permissionPromise,
        proxyPromise,
      ])
      setUsers(userResponse.data.results)
      setRoles(roleData)
      setPermissions(permissionData)
      setAdminProxy(proxyResponse.data.proxy)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [canManagePermissions, canManageRoles, currentUser])

  useEffect(() => { void loadData() }, [loadData])

  const groupedPermissions = useMemo(() => {
    const groups = new Map<string, BusinessPermission[]>()
    permissions.forEach((permission) => {
      groups.set(permission.group, [...(groups.get(permission.group) ?? []), permission])
    })
    return [...groups.entries()]
  }, [permissions])

  const openCreateUser = () => {
    setEditingUser(null)
    setOverrides({})
    userForm.resetFields()
    userForm.setFieldsValue({ is_active: true, role_ids: [] })
    setUserModalOpen(true)
  }

  const openEditUser = (record: AccessUser) => {
    setEditingUser(record)
    userForm.setFieldsValue({
      email: record.email,
      display_name: record.display_name,
      first_name: record.first_name,
      last_name: record.last_name,
      role_ids: record.roles.map((role) => role.id),
      is_active: record.is_active,
      password: undefined,
    })
    setOverrides(Object.fromEntries(record.overrides.map((item) => [item.permission_key, item.effect])))
    setUserModalOpen(true)
  }

  const submitUser = async (values: UserFormValues) => {
    setSubmitting(true)
    try {
      const payload: Record<string, unknown> = {
        email: values.email,
        display_name: values.display_name ?? '',
        first_name: values.first_name ?? '',
        last_name: values.last_name ?? '',
        is_active: values.is_active,
      }
      if (values.password) payload.password = values.password
      if (canManageRoles) payload.role_ids = values.role_ids ?? []
      if (canManagePermissions) {
        payload.permission_overrides = Object.fromEntries(
          permissions.map((permission) => {
            const effect = overrides[permission.key]
            return [permission.key, effect && effect !== 'inherit' ? effect : null]
          }),
        )
      }
      if (editingUser) {
        await apiClient.patch(`/auth/access-users/${editingUser.id}/`, payload)
      } else {
        await apiClient.post('/auth/access-users/', payload)
      }
      message.success(editingUser ? 'User access updated.' : 'User account created.')
      setUserModalOpen(false)
      await loadData()
      if (editingUser?.id === currentUser?.id) await refreshUser()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const openCreateRole = () => {
    setEditingRole(null)
    roleForm.resetFields()
    roleForm.setFieldsValue({ is_active: true, permission_keys: [] })
    setRoleModalOpen(true)
  }

  const openEditRole = (record: RoleSummary) => {
    setEditingRole(record)
    roleForm.setFieldsValue({
      name: record.name,
      description: record.description,
      permission_keys: record.permission_keys,
      is_active: record.is_active,
    })
    setRoleModalOpen(true)
  }

  const submitRole = async (values: RoleFormValues) => {
    setSubmitting(true)
    try {
      const payload: Record<string, unknown> = {
        name: values.name,
        description: values.description ?? '',
        is_active: values.is_active,
      }
      if (canManagePermissions) payload.permission_keys = values.permission_keys ?? []
      if (editingRole) await apiClient.patch(`/auth/roles/${editingRole.id}/`, payload)
      else await apiClient.post('/auth/roles/', payload)
      message.success(editingRole ? 'Role updated.' : 'Role created.')
      setRoleModalOpen(false)
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const assignAdminProxy = async (userId: string) => {
    setProxyBusy(true)
    try {
      const response = await apiClient.put<AdminProxyResponse>('/auth/admin-proxy/', {
        user_id: userId,
      })
      setAdminProxy(response.data.proxy)
      message.success('Administrator proxy assigned. The user now has delegated admin access.')
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setProxyBusy(false)
    }
  }

  const revokeAdminProxy = async () => {
    setProxyBusy(true)
    try {
      await apiClient.delete('/auth/admin-proxy/')
      setAdminProxy(null)
      message.success('Administrator proxy access revoked.')
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setProxyBusy(false)
    }
  }

  const userColumns: ColumnsType<AccessUser> = [
    {
      title: 'User',
      render: (_, record) => (
        <div className="equipment-name-cell">
          <Text strong>{record.display_name || `${record.first_name} ${record.last_name}`.trim() || record.email}</Text>
          <Text type="secondary">{record.email}</Text>
        </div>
      ),
    },
    {
      title: 'Roles',
      render: (_, record) => <Space size={[4, 4]} wrap>{record.roles.length ? record.roles.map((role) => <Tag key={role.id} color="blue">{role.name}</Tag>) : <Tag>Unassigned</Tag>}{record.is_admin_proxy && <Tag icon={<CrownOutlined />} color="gold">Admin Proxy</Tag>}</Space>,
    },
    { title: 'Effective Permissions', dataIndex: 'effective_permissions', width: 180, render: (value: string[]) => `${value.length} granted` },
    { title: 'Status', dataIndex: 'is_active', width: 110, render: (value: boolean) => <Tag color={value ? 'success' : 'default'}>{value ? 'Active' : 'Inactive'}</Tag> },
    { title: 'Last Login', dataIndex: 'last_login', width: 180, render: (value: string | null) => value ? new Date(value).toLocaleString() : 'Never' },
    {
      title: 'Actions',
      width: 100,
      render: (_, record) => canManageUsers && <Button aria-label={`Edit ${record.email}`} icon={<EditOutlined />} onClick={() => openEditUser(record)} />,
    },
  ]

  const roleColumns: ColumnsType<RoleSummary> = [
    {
      title: 'Role',
      render: (_, record) => <div className="equipment-name-cell"><Text strong>{record.name}</Text><Text type="secondary">{record.description || 'No description'}</Text></div>,
    },
    { title: 'Permissions', dataIndex: 'permission_keys', width: 140, render: (value: string[]) => value.length },
    { title: 'Users', dataIndex: 'user_count', width: 100 },
    { title: 'Type', dataIndex: 'is_system', width: 110, render: (value: boolean) => <Tag color={value ? 'purple' : 'default'}>{value ? 'System' : 'Custom'}</Tag> },
    { title: 'Status', dataIndex: 'is_active', width: 110, render: (value: boolean) => <Tag color={value ? 'success' : 'default'}>{value ? 'Active' : 'Inactive'}</Tag> },
    { title: 'Actions', width: 100, render: (_, record) => <Button aria-label={`Edit ${record.name}`} icon={<EditOutlined />} onClick={() => openEditRole(record)} /> },
  ]

  const permissionColumns: ColumnsType<BusinessPermission> = [
    { title: 'Permission', dataIndex: 'name', render: (value: string, record) => <div className="equipment-name-cell"><Text strong>{value}</Text><Text type="secondary">{record.key}</Text></div> },
    { title: 'Inherited', width: 100, render: (_, permission) => editingUser?.effective_permissions.includes(permission.key) ? <Tag color="green">Granted</Tag> : <Tag>Not granted</Tag> },
    {
      title: 'User Override',
      width: 170,
      render: (_, permission) => (
        <Select<OverrideValue>
          value={overrides[permission.key] ?? 'inherit'}
          className="permission-override-select"
          onChange={(value) => setOverrides((current) => ({ ...current, [permission.key]: value }))}
          options={[
            { value: 'inherit', label: 'Inherit from role' },
            { value: 'allow', label: 'Allow' },
            { value: 'deny', label: 'Deny' },
          ]}
        />
      ),
    },
  ]

  const userPanel = (
    <Space orientation="vertical" size={16} className="full-width">
      {currentUser?.is_administrator && (
        <Card
          title={<Space><UserSwitchOutlined />Administrator Proxy</Space>}
          extra={adminProxy && (
            <Button danger loading={proxyBusy} onClick={() => void revokeAdminProxy()}>
              Revoke Proxy
            </Button>
          )}
        >
          <Alert
            type="warning"
            showIcon
            message="Only one administrator proxy can be active at a time."
            description="The proxy receives every application permission but cannot appoint another proxy. Permanent administrator status is not transferred."
            className="access-rule-alert"
          />
          <Space wrap>
            <Select
              showSearch
              optionFilterProp="label"
              aria-label="Administrator Proxy"
              placeholder="Select an active user"
              value={adminProxy?.user_id}
              loading={proxyBusy}
              className="admin-proxy-select"
              options={users
                .filter((candidate) => candidate.is_active && candidate.id !== currentUser.id && !candidate.is_superuser)
                .map((candidate) => ({
                  value: candidate.id,
                  label: candidate.display_name || candidate.email,
                }))}
              onChange={(userId) => void assignAdminProxy(userId)}
            />
            {adminProxy && (
              <Text type="secondary">
                Delegated to {adminProxy.display_name || adminProxy.email} by {adminProxy.delegated_by_email}
              </Text>
            )}
          </Space>
        </Card>
      )}
      <Card>
      <div className="tab-action-row">
        <div><Title level={5}>Application Users</Title><Paragraph type="secondary">Assign roles and apply precise user-level Allow or Deny overrides.</Paragraph></div>
        {canManageUsers && <Button type="primary" icon={<PlusOutlined />} onClick={openCreateUser}>Add User</Button>}
      </div>
      <Table<AccessUser> rowKey="id" loading={loading} columns={userColumns} dataSource={users} scroll={{ x: 1000 }} pagination={{ pageSize: 50, showSizeChanger: false }} />
      </Card>
    </Space>
  )

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div><Title level={2}>Users & Roles</Title><Paragraph type="secondary">Control account access with reusable roles and per-user permission overrides.</Paragraph></div>
        <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void loadData()}>Refresh</Button>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} lg={6}><Card><Statistic title="Users" value={users.length} prefix={<UserOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Active Users" value={users.filter((item) => item.is_active).length} prefix={<TeamOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Roles" value={roles.length} prefix={<SafetyOutlined />} /></Card></Col>
        <Col xs={12} lg={6}><Card><Statistic title="Permission Keys" value={permissions.length} prefix={<KeyOutlined />} /></Card></Col>
      </Row>

      <Tabs
        items={[
          { key: 'users', label: 'Users', children: userPanel },
          ...(canManageRoles ? [{ key: 'roles', label: 'Roles', children: <Card><div className="tab-action-row"><div><Title level={5}>Access Roles</Title><Paragraph type="secondary">Combine permission keys into reusable access profiles.</Paragraph></div><Button type="primary" icon={<PlusOutlined />} onClick={openCreateRole}>Create Role</Button></div><Table<RoleSummary> rowKey="id" loading={loading} columns={roleColumns} dataSource={roles} pagination={false} /></Card> }] : []),
          ...(canManagePermissions ? [{ key: 'catalog', label: 'Permission Catalog', children: <Card>{groupedPermissions.map(([group, items]) => <div key={group} className="permission-group"><Title level={5}>{group}</Title><Space size={[8, 8]} wrap>{items.map((permission) => <Tag key={permission.key}>{permission.name}</Tag>)}</Space></div>)}</Card> }] : []),
        ]}
      />

      <Modal open={userModalOpen} title={editingUser ? `Edit User — ${editingUser.email}` : 'Add User'} width={960} okText={editingUser ? 'Save Changes' : 'Create User'} confirmLoading={submitting} onCancel={() => setUserModalOpen(false)} onOk={() => userForm.submit()}>
        <Form<UserFormValues> form={userForm} layout="vertical" onFinish={submitUser}>
          <Row gutter={16}>
            <Col span={12}><Form.Item name="email" label="Email" rules={[{ required: true }, { type: 'email' }]}><Input /></Form.Item></Col>
            <Col span={12}><Form.Item name="display_name" label="Display Name"><Input /></Form.Item></Col>
          </Row>
          <Row gutter={16}>
            <Col span={8}><Form.Item name="first_name" label="First Name"><Input /></Form.Item></Col>
            <Col span={8}><Form.Item name="last_name" label="Last Name"><Input /></Form.Item></Col>
            <Col span={8}><Form.Item name="password" label={editingUser ? 'New Password' : 'Password'} rules={editingUser ? [{ min: 10 }] : [{ required: true }, { min: 10 }]}><Input.Password placeholder={editingUser ? 'Leave blank to keep current password' : 'At least 10 characters'} /></Form.Item></Col>
          </Row>
          <Form.Item name="is_active" valuePropName="checked"><Checkbox>Active account</Checkbox></Form.Item>
          {canManageRoles && <Form.Item name="role_ids" label="Assigned Roles"><Select mode="multiple" options={roles.filter((role) => role.is_active).map((role) => ({ value: role.id, label: role.name }))} /></Form.Item>}
          {canManagePermissions && editingUser && <><Alert type="info" showIcon message="Deny overrides role grants. Allow grants a capability even when no assigned role contains it." className="access-rule-alert" /><Table<BusinessPermission> rowKey="key" size="small" columns={permissionColumns} dataSource={permissions} pagination={false} scroll={{ y: 340 }} /></>}
        </Form>
      </Modal>

      <Modal open={roleModalOpen} title={editingRole ? `Edit Role — ${editingRole.name}` : 'Create Role'} width={820} okText={editingRole ? 'Save Changes' : 'Create Role'} confirmLoading={submitting} onCancel={() => setRoleModalOpen(false)} onOk={() => roleForm.submit()}>
        <Form<RoleFormValues> form={roleForm} layout="vertical" onFinish={submitRole}>
          <Form.Item name="name" label="Role Name" rules={[{ required: true }]}><Input disabled={editingRole?.is_system} /></Form.Item>
          <Form.Item name="description" label="Description"><Input.TextArea rows={2} /></Form.Item>
          <Form.Item name="is_active" valuePropName="checked"><Checkbox disabled={editingRole?.name === 'System Administrator'}>Active role</Checkbox></Form.Item>
          {canManagePermissions ? <Form.Item name="permission_keys" label="Permissions"><Checkbox.Group disabled={editingRole?.name === 'System Administrator'} className="role-permission-grid">{groupedPermissions.map(([group, items]) => <div key={group} className="role-permission-group"><Text strong>{group}</Text>{items.map((permission) => <Checkbox key={permission.key} value={permission.key}>{permission.name}</Checkbox>)}</div>)}</Checkbox.Group></Form.Item> : <Alert type="warning" message="Permission catalog access is required to change role capabilities." />}
        </Form>
      </Modal>
    </Space>
  )
}
