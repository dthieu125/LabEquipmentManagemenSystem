import { LockOutlined, MailOutlined, SafetyCertificateOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Form, Input, Space, Typography } from 'antd'
import { useState } from 'react'

import { getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/useAuth'

const { Paragraph, Text, Title } = Typography

interface LoginValues {
  email: string
  password: string
}

export function LoginPage() {
  const { login } = useAuth()
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async ({ email, password }: LoginValues) => {
    setSubmitting(true)
    setError(null)
    try {
      await login(email, password)
    } catch (requestError) {
      setError(getApiErrorMessage(requestError))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-intro">
        <div className="brand-mark login-brand">LE</div>
        <Text className="eyebrow">LAB EQUIPMENT MANAGEMENT SYSTEM</Text>
        <Title>Know exactly what the lab owns, where it is, and who holds it.</Title>
        <Paragraph>
          A controlled inventory workspace for equipment records, flexible technical attributes,
          custody, calibration, and audit history.
        </Paragraph>
        <Space orientation="vertical">
          <Text><SafetyCertificateOutlined /> Secure, permission-ready access</Text>
          <Text><SafetyCertificateOutlined /> Typed and validated equipment data</Text>
          <Text><SafetyCertificateOutlined /> Complete operational history</Text>
        </Space>
      </section>

      <Card className="login-card">
        <Title level={2}>Sign in</Title>
        <Paragraph type="secondary">Use your laboratory account to continue.</Paragraph>
        {error && <Alert type="error" showIcon message={error} className="login-error" />}
        <Form<LoginValues> layout="vertical" onFinish={handleSubmit} requiredMark={false}>
          <Form.Item
            label="Email address"
            name="email"
            rules={[{ required: true }, { type: 'email' }]}
          >
            <Input size="large" prefix={<MailOutlined />} autoComplete="email" />
          </Form.Item>
          <Form.Item
            label="Password"
            name="password"
            rules={[{ required: true, message: 'Enter your password.' }]}
          >
            <Input.Password
              size="large"
              prefix={<LockOutlined />}
              autoComplete="current-password"
            />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={submitting}>
            Sign in
          </Button>
        </Form>
      </Card>
    </main>
  )
}
