import { LockOutlined, MailOutlined, SafetyCertificateOutlined } from '@ant-design/icons'
import { Alert, Button, Card, Form, Input, Modal, Space, Typography, message } from 'antd'
import { useState } from 'react'

import { apiClient, getApiErrorMessage } from '../api/client'
import { useAuth } from '../auth/useAuth'

const { Paragraph, Text, Title } = Typography

interface LoginValues {
  email: string
  password: string
}

interface RegistrationValues {
  email: string
  display_name?: string
  password: string
  password_confirm: string
}

export function LoginPage() {
  const { login } = useAuth()
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [registerOpen, setRegisterOpen] = useState(false)
  const [registering, setRegistering] = useState(false)
  const [registrationForm] = Form.useForm<RegistrationValues>()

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

  const handleRegistration = async (values: RegistrationValues) => {
    setRegistering(true)
    try {
      const response = await apiClient.post<{ requires_approval: boolean }>('/auth/register/', values)
      setRegisterOpen(false)
      registrationForm.resetFields()
      message.success(
        response.data.requires_approval
          ? 'Account created. An administrator must activate it before you can sign in.'
          : 'Account created. You can now sign in.',
        6,
      )
    } catch (requestError) {
      message.error(getApiErrorMessage(requestError))
    } finally {
      setRegistering(false)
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
        <Alert
          type="info"
          showIcon
          className="login-error"
          message="Demo administrator"
          description={<span><strong>admin@lab.local</strong> / <strong>Pass1234</strong></span>}
        />
        {error && <Alert type="error" showIcon message={error} className="login-error" />}
        <Form<LoginValues>
          name="login"
          layout="vertical"
          onFinish={handleSubmit}
          requiredMark={false}
        >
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
          <Button type="link" block onClick={() => setRegisterOpen(true)}>
            Create a new account
          </Button>
        </Form>
      </Card>

      <Modal
        open={registerOpen}
        title="Create account"
        okText="Create account"
        confirmLoading={registering}
        onCancel={() => setRegisterOpen(false)}
        onOk={() => registrationForm.submit()}
      >
        <Alert
          type="info"
          showIcon
          message="New accounts may require administrator approval before first sign-in."
          className="login-error"
        />
        <Form<RegistrationValues>
          name="registration"
          form={registrationForm}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => void handleRegistration(values)}
        >
          <Form.Item name="email" label="Email address" rules={[{ required: true }, { type: 'email' }]}>
            <Input autoComplete="email" />
          </Form.Item>
          <Form.Item name="display_name" label="Display name">
            <Input autoComplete="name" />
          </Form.Item>
          <Form.Item name="password" label="Password" rules={[{ required: true }, { min: 8 }]}>
            <Input.Password autoComplete="new-password" />
          </Form.Item>
          <Form.Item
            name="password_confirm"
            label="Confirm password"
            dependencies={['password']}
            rules={[
              { required: true },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  return !value || getFieldValue('password') === value
                    ? Promise.resolve()
                    : Promise.reject(new Error('Passwords do not match.'))
                },
              }),
            ]}
          >
            <Input.Password autoComplete="new-password" />
          </Form.Item>
        </Form>
      </Modal>
    </main>
  )
}
