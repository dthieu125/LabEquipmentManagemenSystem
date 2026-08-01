import { ClockCircleOutlined } from '@ant-design/icons'
import { Button, Result } from 'antd'
import { useLocation } from 'wouter'

interface PlaceholderPageProps {
  title: string
}

export function PlaceholderPage({ title }: PlaceholderPageProps) {
  const [, navigate] = useLocation()

  return (
    <Result
      icon={<ClockCircleOutlined />}
      title={title}
      subTitle="This workspace is defined in the approved architecture and will be implemented in its scheduled delivery phase."
      extra={
        <Button type="primary" onClick={() => navigate('/')}>
          View Phase 1 foundation
        </Button>
      }
    />
  )
}
