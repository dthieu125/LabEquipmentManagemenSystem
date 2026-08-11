import {
  CloudServerOutlined,
  ReloadOutlined,
  RollbackOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons'
import { Alert, Button, Card, Descriptions, Modal, Space, Tag, Typography, message } from 'antd'
import { useCallback, useEffect, useState } from 'react'

import { apiClient, getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/useAuth'
import type { ManagedReleaseInfo } from '../types/release'

const { Paragraph, Title } = Typography

export function SystemSettingsPage() {
  const { user } = useAuth()
  const [release, setRelease] = useState<ManagedReleaseInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const [rollingBack, setRollingBack] = useState(false)

  const loadRelease = useCallback(async () => {
    if (!user?.is_administrator) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const response = await apiClient.get<ManagedReleaseInfo>('/release/manage/')
      setRelease(response.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [user?.is_administrator])

  useEffect(() => { void loadRelease() }, [loadRelease])

  const requestRollback = () => {
    if (!release?.previous_stable_version) return
    Modal.confirm({
      title: `Rollback to ${release.previous_stable_version}?`,
      icon: <RollbackOutlined />,
      content: 'The deployment service will run health checks and restore the previous immutable release. Active users will be notified when it is applied.',
      okText: 'Request Rollback',
      okButtonProps: { danger: true },
      onOk: async () => {
        setRollingBack(true)
        try {
          await apiClient.post('/release/rollback/', {
            target_version: release.previous_stable_version,
          })
          message.success('Rollback accepted. The deployment service is applying it now.', 6)
        } catch (error) {
          message.error(getApiErrorMessage(error))
          throw error
        } finally {
          setRollingBack(false)
        }
      },
    })
  }

  if (!user?.is_administrator) {
    return (
      <Alert
        type="warning"
        showIcon
        message="Release management is restricted to permanent administrators."
        description="An administrator proxy keeps delegated business permissions but cannot change the deployment or proxy configuration."
      />
    )
  }

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Title level={2}>System Settings</Title>
          <Paragraph type="secondary">
            Inspect the active immutable release and safely request a rollback.
          </Paragraph>
        </div>
        <Button icon={<ReloadOutlined />} loading={loading} onClick={() => void loadRelease()}>
          Refresh
        </Button>
      </div>

      <Alert
        type="success"
        showIcon
        icon={<SafetyCertificateOutlined />}
        message="Zero-downtime updates use rolling or blue-green deployment."
        description="The application detects a changed release version and asks connected users to refresh. Backend processes are replaced behind the load balancer after health checks."
      />

      <Card title={<Space><CloudServerOutlined />Active Release</Space>} loading={loading}>
        {release && (
          <Space orientation="vertical" size={18} className="full-width">
            <Descriptions bordered size="small" column={1}>
              <Descriptions.Item label="Application Version">
                <Tag color="blue">{release.version}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="Build SHA">{release.build_sha || 'Not provided'}</Descriptions.Item>
              <Descriptions.Item label="Deployed At">
                {release.deployed_at ? new Date(release.deployed_at).toLocaleString() : 'Not provided'}
              </Descriptions.Item>
              <Descriptions.Item label="Previous Stable Version">
                {release.previous_stable_version || 'Not provided'}
              </Descriptions.Item>
              <Descriptions.Item label="Rollback Integration">
                <Tag color={release.rollback_configured ? 'success' : 'warning'}>
                  {release.rollback_configured ? 'Configured' : 'Not configured'}
                </Tag>
              </Descriptions.Item>
            </Descriptions>

            {!release.rollback_configured && (
              <Alert
                type="warning"
                showIcon
                message="Configure DEPLOYMENT_ROLLBACK_WEBHOOK_URL before enabling rollback."
                description="The webhook must point to deployment infrastructure that validates the requested immutable version, performs health checks, and switches traffic atomically."
              />
            )}
            <Button
              danger
              icon={<RollbackOutlined />}
              loading={rollingBack}
              disabled={!release.rollback_configured || !release.previous_stable_version}
              onClick={requestRollback}
            >
              Roll Back to Previous Stable Version
            </Button>
          </Space>
        )}
      </Card>
    </Space>
  )
}
