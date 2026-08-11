import { CheckCircleOutlined, ReloadOutlined } from '@ant-design/icons'
import { Modal, Typography } from 'antd'
import { useEffect, useRef, useState } from 'react'

import { apiClient } from '../api/client'
import type { PublicReleaseInfo } from '../types/release'

const clientBuildVersion = import.meta.env.VITE_APP_VERSION || 'development'

export function ReleaseUpdateNotice() {
  const baselineVersion = useRef<string | null>(
    clientBuildVersion === 'development' ? null : clientBuildVersion,
  )
  const dismissedVersion = useRef<string | null>(null)
  const [availableRelease, setAvailableRelease] = useState<PublicReleaseInfo | null>(null)

  useEffect(() => {
    let cancelled = false
    let timer: number | undefined

    const poll = async () => {
      let nextPollSeconds = 60
      try {
        const response = await apiClient.get<PublicReleaseInfo>('/release/')
        if (cancelled) return
        const release = response.data
        nextPollSeconds = Math.max(15, release.poll_interval_seconds)
        if (baselineVersion.current === null) {
          baselineVersion.current = release.version
        } else if (
          release.version !== baselineVersion.current
          && release.version !== dismissedVersion.current
        ) {
          setAvailableRelease(release)
        }
      } catch {
        // A temporary health or network failure should not interrupt normal application use.
      }
      if (!cancelled) timer = window.setTimeout(() => void poll(), nextPollSeconds * 1000)
    }

    void poll()
    return () => {
      cancelled = true
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [])

  return (
    <Modal
      open={availableRelease !== null}
      title="A new version is ready"
      okText="Refresh now"
      cancelText="Later"
      okButtonProps={{ icon: <ReloadOutlined /> }}
      onOk={() => window.location.reload()}
      onCancel={() => {
        dismissedVersion.current = availableRelease?.version ?? null
        setAvailableRelease(null)
      }}
    >
      <Typography.Paragraph>
        <CheckCircleOutlined className="release-ready-icon" /> Version{' '}
        <Typography.Text code>{availableRelease?.version}</Typography.Text> has been applied.
        Refresh this browser to load the updated application.
      </Typography.Paragraph>
      <Typography.Text type="secondary">
        Your current work should be saved before refreshing.
      </Typography.Text>
    </Modal>
  )
}
