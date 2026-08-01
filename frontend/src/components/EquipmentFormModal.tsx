import { PlusOutlined } from '@ant-design/icons'
import {
  Button,
  Checkbox,
  Col,
  Divider,
  Form,
  Input,
  InputNumber,
  message,
  Modal,
  Row,
  Select,
  Space,
  Switch,
  Typography,
} from 'antd'
import { useEffect, useState } from 'react'

import { apiClient, fetchAll, getApiErrorMessage } from '../api/client'
import type {
  CustomFieldDefinition,
  CustomFieldType,
  Equipment,
  EquipmentCategory,
  EquipmentLocation,
  EquipmentStatus,
} from '../types/inventory'
import { equipmentStatusOptions } from '../types/inventory'

const { Text, Title } = Typography

interface EquipmentFormModalProps {
  open: boolean
  equipment: Equipment | null
  categories: EquipmentCategory[]
  locations: EquipmentLocation[]
  onCancel: () => void
  onSaved: (equipment: Equipment) => void
}

interface EquipmentFormValues {
  equipment_id: string
  name: string
  category: string
  manufacturer?: string
  model?: string
  serial_number?: string
  status: EquipmentStatus
  current_location?: string
  description?: string
  condition_notes?: string
  custom_fields?: Record<string, unknown>
}

interface NewFieldValues {
  label: string
  field_key: string
  field_type: CustomFieldType
  scope: 'global' | 'category'
  required: boolean
  unit?: string
  options?: string
}

function CustomFieldInput({ definition }: { definition: CustomFieldDefinition }) {
  const activeOptions = definition.options
    .filter((option) => option.is_active)
    .map((option) => ({ label: option.label, value: option.value }))

  switch (definition.field_type) {
    case 'long_text':
      return <Input.TextArea rows={3} />
    case 'number':
      return <InputNumber className="full-width" addonAfter={definition.unit || undefined} />
    case 'date':
      return <Input type="date" />
    case 'datetime':
      return <Input type="datetime-local" />
    case 'boolean':
      return <Switch checkedChildren="Yes" unCheckedChildren="No" />
    case 'select':
      return <Select options={activeOptions} allowClear showSearch optionFilterProp="label" />
    case 'multi_select':
      return <Select mode="multiple" options={activeOptions} showSearch optionFilterProp="label" />
    case 'url':
      return <Input type="url" placeholder="https://" />
    case 'email':
      return <Input type="email" />
    case 'file':
      return <Input placeholder="Document URL or file reference" />
    default:
      return <Input addonAfter={definition.unit || undefined} />
  }
}

export function EquipmentFormModal({
  open,
  equipment,
  categories,
  locations,
  onCancel,
  onSaved,
}: EquipmentFormModalProps) {
  const [form] = Form.useForm<EquipmentFormValues>()
  const [fieldForm] = Form.useForm<NewFieldValues>()
  const [submitting, setSubmitting] = useState(false)
  const [loadingFields, setLoadingFields] = useState(false)
  const [customFields, setCustomFields] = useState<CustomFieldDefinition[]>([])
  const [fieldModalOpen, setFieldModalOpen] = useState(false)
  const [savingField, setSavingField] = useState(false)
  const selectedCategory = Form.useWatch('category', form)
  const selectedFieldType = Form.useWatch('field_type', fieldForm)

  const loadCustomFields = async (categoryId: string) => {
    setLoadingFields(true)
    try {
      const definitions = await fetchAll<CustomFieldDefinition>('/inventory/custom-fields/', {
        category: categoryId,
        active: true,
        ordering: 'display_order,label',
      })
      setCustomFields(definitions)
    } catch (error) {
      message.error(getApiErrorMessage(error))
      setCustomFields([])
    } finally {
      setLoadingFields(false)
    }
  }

  useEffect(() => {
    if (!open) return
    if (equipment) {
      form.setFieldsValue({
        equipment_id: equipment.equipment_id,
        name: equipment.name,
        category: equipment.category,
        manufacturer: equipment.manufacturer,
        model: equipment.model,
        serial_number: equipment.serial_number,
        status: equipment.status,
        current_location: equipment.current_location ?? undefined,
        description: equipment.description,
        condition_notes: equipment.condition_notes,
        custom_fields: equipment.custom_fields,
      })
    } else {
      form.resetFields()
      form.setFieldsValue({ status: 'available', custom_fields: {} })
    }
  }, [equipment, form, open])

  useEffect(() => {
    if (open && selectedCategory) void loadCustomFields(selectedCategory)
    if (!selectedCategory) setCustomFields([])
  }, [open, selectedCategory])

  const handleSubmit = async (values: EquipmentFormValues) => {
    setSubmitting(true)
    try {
      const response = equipment
        ? await apiClient.patch<Equipment>(`/inventory/equipment/${equipment.id}/`, values)
        : await apiClient.post<Equipment>('/inventory/equipment/', values)
      message.success(equipment ? 'Equipment updated.' : 'Equipment added.')
      onSaved(response.data)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  }

  const openNewFieldModal = () => {
    fieldForm.resetFields()
    fieldForm.setFieldsValue({
      field_type: 'text',
      scope: 'category',
      required: false,
    })
    setFieldModalOpen(true)
  }

  const handleCreateField = async (values: NewFieldValues) => {
    if (!selectedCategory && values.scope === 'category') return
    setSavingField(true)
    try {
      const options = ['select', 'multi_select'].includes(values.field_type)
        ? (values.options ?? '')
            .split(',')
            .map((option) => option.trim())
            .filter(Boolean)
            .map((option, index) => ({
              value: option.toLowerCase().replace(/[^a-z0-9]+/g, '_'),
              label: option,
              display_order: index,
              is_active: true,
            }))
        : []
      await apiClient.post('/inventory/custom-fields/', {
        field_key: values.field_key,
        label: values.label,
        field_type: values.field_type,
        scope: values.scope,
        category: values.scope === 'category' ? selectedCategory : null,
        required: values.required,
        unit: values.unit ?? '',
        is_reusable: true,
        is_active: true,
        options,
      })
      message.success('Reusable custom field created.')
      setFieldModalOpen(false)
      if (selectedCategory) await loadCustomFields(selectedCategory)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSavingField(false)
    }
  }

  return (
    <>
      <Modal
        open={open}
        title={equipment ? `Edit ${equipment.equipment_id}` : 'Add Equipment'}
        width={900}
        onCancel={onCancel}
        okText={equipment ? 'Save changes' : 'Add equipment'}
        confirmLoading={submitting}
        onOk={() => form.submit()}
        destroyOnHidden
      >
        <Form<EquipmentFormValues>
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          requiredMark="optional"
        >
          <Title level={5}>Core information</Title>
          <Row gutter={16}>
            <Col xs={24} md={8}>
              <Form.Item
                label="Equipment ID"
                name="equipment_id"
                rules={[{ required: true }, { max: 100 }]}
              >
                <Input placeholder="PSU-0042" disabled={Boolean(equipment)} />
              </Form.Item>
            </Col>
            <Col xs={24} md={16}>
              <Form.Item label="Name" name="name" rules={[{ required: true }, { max: 200 }]}>
                <Input placeholder="Programmable DC Power Supply" />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item label="Category" name="category" rules={[{ required: true }]}>
                <Select
                  showSearch
                  optionFilterProp="label"
                  placeholder="Select a category"
                  options={categories
                    .filter((category) => category.is_active)
                    .map((category) => ({ value: category.id, label: category.name }))}
                />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item label="Status" name="status" rules={[{ required: true }]}>
                <Select options={equipmentStatusOptions} />
              </Form.Item>
            </Col>
            <Col xs={24} md={8}>
              <Form.Item label="Manufacturer" name="manufacturer">
                <Input />
              </Form.Item>
            </Col>
            <Col xs={24} md={8}>
              <Form.Item label="Model" name="model">
                <Input />
              </Form.Item>
            </Col>
            <Col xs={24} md={8}>
              <Form.Item label="Serial Number" name="serial_number">
                <Input />
              </Form.Item>
            </Col>
            <Col xs={24} md={12}>
              <Form.Item label="Current Location" name="current_location">
                <Select
                  allowClear
                  showSearch
                  optionFilterProp="label"
                  placeholder="Select a location"
                  options={locations
                    .filter((location) => location.is_active)
                    .map((location) => ({ value: location.id, label: location.name }))}
                />
              </Form.Item>
            </Col>
            <Col xs={24}>
              <Form.Item label="Description" name="description">
                <Input.TextArea rows={2} />
              </Form.Item>
            </Col>
            <Col xs={24}>
              <Form.Item label="Condition Notes" name="condition_notes">
                <Input.TextArea rows={2} />
              </Form.Item>
            </Col>
          </Row>

          <Divider />
          <div className="section-heading-row">
            <div>
              <Title level={5}>Technical attributes</Title>
              <Text type="secondary">Reusable fields suggested for the selected category.</Text>
            </div>
            <Button
              icon={<PlusOutlined />}
              disabled={!selectedCategory}
              onClick={openNewFieldModal}
            >
              Add custom field
            </Button>
          </div>
          {loadingFields && <Text type="secondary">Loading custom fields…</Text>}
          {!loadingFields && selectedCategory && customFields.length === 0 && (
            <Text type="secondary">No custom fields are configured for this category.</Text>
          )}
          <Row gutter={16}>
            {customFields.map((definition) => (
              <Col xs={24} md={definition.field_type === 'long_text' ? 24 : 12} key={definition.id}>
                <Form.Item
                  label={definition.unit ? `${definition.label} (${definition.unit})` : definition.label}
                  name={['custom_fields', definition.field_key]}
                  valuePropName={definition.field_type === 'boolean' ? 'checked' : 'value'}
                  rules={
                    definition.required
                      ? definition.field_type === 'boolean'
                        ? [
                            {
                              validator: (_, value) =>
                                value === undefined
                                  ? Promise.reject(new Error('This field is required.'))
                                  : Promise.resolve(),
                            },
                          ]
                        : [{ required: true }]
                      : undefined
                  }
                  extra={definition.description || undefined}
                >
                  <CustomFieldInput definition={definition} />
                </Form.Item>
              </Col>
            ))}
          </Row>
        </Form>
      </Modal>

      <Modal
        open={fieldModalOpen}
        title="Create Reusable Custom Field"
        okText="Create field"
        confirmLoading={savingField}
        onCancel={() => setFieldModalOpen(false)}
        onOk={() => fieldForm.submit()}
        destroyOnHidden
      >
        <Form<NewFieldValues> form={fieldForm} layout="vertical" onFinish={handleCreateField}>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item label="Field Label" name="label" rules={[{ required: true }]}>
                <Input placeholder="Next Calibration Date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                label="Field Key"
                name="field_key"
                rules={[
                  { required: true },
                  { pattern: /^[a-z0-9_-]+$/, message: 'Use lowercase letters, numbers, _ or -.' },
                ]}
              >
                <Input placeholder="next_calibration_date" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Data Type" name="field_type" rules={[{ required: true }]}>
                <Select
                  options={[
                    ['text', 'Text'],
                    ['long_text', 'Long Text'],
                    ['number', 'Number'],
                    ['date', 'Date'],
                    ['datetime', 'Date and Time'],
                    ['boolean', 'Boolean'],
                    ['select', 'Dropdown'],
                    ['multi_select', 'Multi-select'],
                    ['url', 'URL'],
                    ['email', 'Email'],
                    ['file', 'File Reference'],
                  ].map(([value, label]) => ({ value, label }))}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Suggested For" name="scope" rules={[{ required: true }]}>
                <Select
                  options={[
                    { value: 'category', label: 'Selected Category' },
                    { value: 'global', label: 'All Categories' },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="Unit" name="unit">
                <Input placeholder="V, A, Hz…" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="required" valuePropName="checked">
                <Checkbox>Required field</Checkbox>
              </Form.Item>
            </Col>
          </Row>
          {['select', 'multi_select'].includes(selectedFieldType ?? '') && (
            <Form.Item
              label="Options"
              name="options"
              rules={[{ required: true }]}
              extra="Separate options with commas."
            >
              <Input placeholder="BNC, Banana, USB-C" />
            </Form.Item>
          )}
          <Space>
            <Text type="secondary">
              The field will be saved as a suggestion for future equipment records.
            </Text>
          </Space>
        </Form>
      </Modal>
    </>
  )
}
