import { ArrowLeftOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons'
import {
  Button,
  Card,
  Checkbox,
  Col,
  Form,
  Input,
  InputNumber,
  message,
  Modal,
  Row,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useCallback, useEffect, useState } from 'react'
import { useLocation } from 'wouter'

import { apiClient, fetchAll, getApiErrorMessage } from '../api/client'
import type {
  CustomFieldDefinition,
  CustomFieldType,
  EquipmentCategory,
  EquipmentLocation,
  LocationType,
} from '../types/inventory'

const { Paragraph, Title } = Typography

const customFieldTypeOptions: Array<{ value: CustomFieldType; label: string }> = [
  { value: 'text', label: 'Text' },
  { value: 'long_text', label: 'Long Text' },
  { value: 'number', label: 'Number' },
  { value: 'date', label: 'Date' },
  { value: 'datetime', label: 'Date and Time' },
  { value: 'boolean', label: 'Boolean' },
  { value: 'select', label: 'Dropdown' },
  { value: 'multi_select', label: 'Multi-select' },
  { value: 'url', label: 'URL' },
  { value: 'email', label: 'Email' },
  { value: 'file', label: 'File Reference' },
]

type SetupKind = 'category' | 'location' | 'custom_field'

interface CategoryFormValues {
  code: string
  name: string
  description?: string
  is_active: boolean
}

interface LocationFormValues {
  code: string
  name: string
  location_type: LocationType
  parent?: string
  description?: string
  is_active: boolean
}

interface FieldFormValues {
  field_key: string
  label: string
  field_type: CustomFieldType
  scope: 'global' | 'category'
  category?: string
  required: boolean
  unit?: string
  description?: string
  display_order: number
  is_reusable: boolean
  is_active: boolean
  option_list?: string
}

export function InventorySetupPage() {
  const [, navigate] = useLocation()
  const [categoryForm] = Form.useForm<CategoryFormValues>()
  const [locationForm] = Form.useForm<LocationFormValues>()
  const [fieldForm] = Form.useForm<FieldFormValues>()
  const [categories, setCategories] = useState<EquipmentCategory[]>([])
  const [locations, setLocations] = useState<EquipmentLocation[]>([])
  const [fields, setFields] = useState<CustomFieldDefinition[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [modalKind, setModalKind] = useState<SetupKind | null>(null)
  const [editingId, setEditingId] = useState<string | null>(null)
  const selectedFieldType = Form.useWatch('field_type', fieldForm)
  const selectedScope = Form.useWatch('scope', fieldForm)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [categoryData, locationData, fieldData] = await Promise.all([
        fetchAll<EquipmentCategory>('/inventory/categories/', { ordering: 'name' }),
        fetchAll<EquipmentLocation>('/inventory/locations/', { ordering: 'name' }),
        fetchAll<CustomFieldDefinition>('/inventory/custom-fields/', {
          ordering: 'display_order,label',
        }),
      ])
      setCategories(categoryData)
      setLocations(locationData)
      setFields(fieldData)
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const openCategory = (record?: EquipmentCategory) => {
    setEditingId(record?.id ?? null)
    categoryForm.resetFields()
    categoryForm.setFieldsValue(
      record ?? { code: '', name: '', description: '', is_active: true },
    )
    setModalKind('category')
  }

  const openLocation = (record?: EquipmentLocation) => {
    setEditingId(record?.id ?? null)
    locationForm.resetFields()
    locationForm.setFieldsValue(
      record
        ? {
            code: record.code,
            name: record.name,
            location_type: record.location_type,
            parent: record.parent ?? undefined,
            description: record.description,
            is_active: record.is_active,
          }
        : {
            code: '',
            name: '',
            location_type: 'lab',
            description: '',
            is_active: true,
          },
    )
    setModalKind('location')
  }

  const openField = (record?: CustomFieldDefinition) => {
    setEditingId(record?.id ?? null)
    fieldForm.resetFields()
    fieldForm.setFieldsValue(
      record
        ? {
            field_key: record.field_key,
            label: record.label,
            field_type: record.field_type,
            scope: record.scope === 'global' ? 'global' : 'category',
            category: record.category ?? undefined,
            required: record.required,
            unit: record.unit,
            description: record.description,
            display_order: record.display_order,
            is_reusable: record.is_reusable,
            is_active: record.is_active,
            option_list: record.options.map((option) => option.label).join(', '),
          }
        : {
            field_key: '',
            label: '',
            field_type: 'text',
            scope: 'category',
            required: false,
            display_order: fields.length,
            is_reusable: true,
            is_active: true,
          },
    )
    setModalKind('custom_field')
  }

  const requestSave = async (path: string, values: object) => {
    setSaving(true)
    try {
      if (editingId) await apiClient.patch(`${path}${editingId}/`, values)
      else await apiClient.post(path, values)
      message.success(editingId ? 'Changes saved.' : 'Record created.')
      setModalKind(null)
      await loadData()
    } catch (error) {
      message.error(getApiErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  const saveField = async (values: FieldFormValues) => {
    const options = ['select', 'multi_select'].includes(values.field_type)
      ? (values.option_list ?? '')
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean)
          .map((label, index) => ({
            value: label.toLowerCase().replace(/[^a-z0-9]+/g, '_'),
            label,
            display_order: index,
            is_active: true,
          }))
      : []
    await requestSave('/inventory/custom-fields/', {
      ...values,
      category: values.scope === 'category' ? values.category : null,
      unit: values.unit ?? '',
      description: values.description ?? '',
      options,
    })
  }

  const categoryColumns: ColumnsType<EquipmentCategory> = [
    { title: 'Code', dataIndex: 'code', width: 150 },
    { title: 'Category Name', dataIndex: 'name' },
    { title: 'Equipment', dataIndex: 'equipment_count', width: 120 },
    {
      title: 'Status',
      dataIndex: 'is_active',
      width: 110,
      render: (active: boolean) => <Tag color={active ? 'green' : 'default'}>{active ? 'Active' : 'Inactive'}</Tag>,
    },
    {
      title: '',
      width: 60,
      render: (_, record) => <Button type="text" icon={<EditOutlined />} onClick={() => openCategory(record)} />,
    },
  ]

  const locationColumns: ColumnsType<EquipmentLocation> = [
    { title: 'Code', dataIndex: 'code', width: 140 },
    { title: 'Location Name', dataIndex: 'name' },
    { title: 'Type', dataIndex: 'location_type', width: 140, render: (value: string) => value.replace('_', ' ') },
    { title: 'Parent', dataIndex: 'parent_name', width: 180, render: (value: string | null) => value || '—' },
    { title: 'Equipment', dataIndex: 'equipment_count', width: 110 },
    {
      title: 'Status',
      dataIndex: 'is_active',
      width: 110,
      render: (active: boolean) => <Tag color={active ? 'green' : 'default'}>{active ? 'Active' : 'Inactive'}</Tag>,
    },
    {
      title: '',
      width: 60,
      render: (_, record) => <Button type="text" icon={<EditOutlined />} onClick={() => openLocation(record)} />,
    },
  ]

  const fieldColumns: ColumnsType<CustomFieldDefinition> = [
    { title: 'Label', dataIndex: 'label' },
    { title: 'Field Key', dataIndex: 'field_key', width: 180 },
    { title: 'Type', dataIndex: 'field_type', width: 140, render: (value: string) => value.replace('_', ' ') },
    { title: 'Suggested For', dataIndex: 'category_name', width: 180, render: (value: string | null, record) => value || (record.scope === 'global' ? 'All Categories' : 'Ad-hoc') },
    { title: 'Required', dataIndex: 'required', width: 100, render: (value: boolean) => (value ? 'Yes' : 'No') },
    {
      title: 'Status',
      dataIndex: 'is_active',
      width: 110,
      render: (active: boolean) => <Tag color={active ? 'green' : 'default'}>{active ? 'Active' : 'Inactive'}</Tag>,
    },
    {
      title: '',
      width: 60,
      render: (_, record) => <Button type="text" icon={<EditOutlined />} onClick={() => openField(record)} />,
    },
  ]

  return (
    <Space orientation="vertical" size={20} className="full-width">
      <div className="page-title-row">
        <div>
          <Button type="link" icon={<ArrowLeftOutlined />} onClick={() => navigate('/equipment')} className="back-link">
            Back to Equipment
          </Button>
          <Title level={2}>Inventory Setup</Title>
          <Paragraph type="secondary">
            Maintain categories, physical locations, and reusable technical attributes.
          </Paragraph>
        </div>
      </div>

      <Card>
        <Tabs
          items={[
            {
              key: 'categories',
              label: `Categories (${categories.length})`,
              children: (
                <Space orientation="vertical" size={16} className="full-width">
                  <div className="tab-action-row">
                    <Paragraph type="secondary">Equipment types used for grouping and field suggestions.</Paragraph>
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openCategory()}>Add Category</Button>
                  </div>
                  <Table rowKey="id" loading={loading} columns={categoryColumns} dataSource={categories} pagination={false} />
                </Space>
              ),
            },
            {
              key: 'locations',
              label: `Locations (${locations.length})`,
              children: (
                <Space orientation="vertical" size={16} className="full-width">
                  <div className="tab-action-row">
                    <Paragraph type="secondary">Labs, cabinets, storage areas, external sites, and service vendors.</Paragraph>
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openLocation()}>Add Location</Button>
                  </div>
                  <Table rowKey="id" loading={loading} columns={locationColumns} dataSource={locations} pagination={false} scroll={{ x: 900 }} />
                </Space>
              ),
            },
            {
              key: 'custom-fields',
              label: `Custom Fields (${fields.length})`,
              children: (
                <Space orientation="vertical" size={16} className="full-width">
                  <div className="tab-action-row">
                    <Paragraph type="secondary">Typed attributes automatically suggested when equipment is added.</Paragraph>
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openField()}>Add Custom Field</Button>
                  </div>
                  <Table rowKey="id" loading={loading} columns={fieldColumns} dataSource={fields} pagination={false} scroll={{ x: 1000 }} />
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        open={modalKind === 'category'}
        title={editingId ? 'Edit Category' : 'Add Category'}
        confirmLoading={saving}
        onCancel={() => setModalKind(null)}
        onOk={() => categoryForm.submit()}
      >
        <Form<CategoryFormValues>
          form={categoryForm}
          layout="vertical"
          onFinish={(values) => requestSave('/inventory/categories/', values)}
        >
          <Row gutter={16}>
            <Col span={8}><Form.Item label="Code" name="code" rules={[{ required: true }]}><Input disabled={Boolean(editingId)} /></Form.Item></Col>
            <Col span={16}><Form.Item label="Name" name="name" rules={[{ required: true }]}><Input /></Form.Item></Col>
          </Row>
          <Form.Item label="Description" name="description"><Input.TextArea rows={3} /></Form.Item>
          <Form.Item label="Active" name="is_active" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>

      <Modal
        open={modalKind === 'location'}
        title={editingId ? 'Edit Location' : 'Add Location'}
        confirmLoading={saving}
        onCancel={() => setModalKind(null)}
        onOk={() => locationForm.submit()}
      >
        <Form<LocationFormValues>
          form={locationForm}
          layout="vertical"
          onFinish={(values) => requestSave('/inventory/locations/', values)}
        >
          <Row gutter={16}>
            <Col span={8}><Form.Item label="Code" name="code" rules={[{ required: true }]}><Input disabled={Boolean(editingId)} /></Form.Item></Col>
            <Col span={16}><Form.Item label="Name" name="name" rules={[{ required: true }]}><Input /></Form.Item></Col>
            <Col span={12}><Form.Item label="Type" name="location_type" rules={[{ required: true }]}><Select options={[{ value: 'lab', label: 'Lab' }, { value: 'storage', label: 'Storage' }, { value: 'external', label: 'External' }, { value: 'service', label: 'Service Vendor' }]} /></Form.Item></Col>
            <Col span={12}><Form.Item label="Parent Location" name="parent"><Select allowClear options={locations.filter((item) => item.id !== editingId).map((item) => ({ value: item.id, label: item.name }))} /></Form.Item></Col>
          </Row>
          <Form.Item label="Description" name="description"><Input.TextArea rows={3} /></Form.Item>
          <Form.Item label="Active" name="is_active" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>

      <Modal
        open={modalKind === 'custom_field'}
        title={editingId ? 'Edit Custom Field' : 'Add Custom Field'}
        width={720}
        confirmLoading={saving}
        onCancel={() => setModalKind(null)}
        onOk={() => fieldForm.submit()}
      >
        <Form<FieldFormValues> form={fieldForm} layout="vertical" onFinish={saveField}>
          <Row gutter={16}>
            <Col span={12}><Form.Item label="Label" name="label" rules={[{ required: true }]}><Input /></Form.Item></Col>
            <Col span={12}><Form.Item label="Field Key" name="field_key" rules={[{ required: true }, { pattern: /^[a-z0-9_-]+$/ }]}><Input disabled={Boolean(editingId)} /></Form.Item></Col>
            <Col span={12}><Form.Item label="Data Type" name="field_type" rules={[{ required: true }]}><Select options={customFieldTypeOptions} /></Form.Item></Col>
            <Col span={12}><Form.Item label="Suggested For" name="scope" rules={[{ required: true }]}><Select options={[{ value: 'category', label: 'One Category' }, { value: 'global', label: 'All Categories' }]} /></Form.Item></Col>
            {selectedScope === 'category' && <Col span={12}><Form.Item label="Category" name="category" rules={[{ required: true }]}><Select showSearch optionFilterProp="label" options={categories.map((item) => ({ value: item.id, label: item.name }))} /></Form.Item></Col>}
            <Col span={12}><Form.Item label="Unit" name="unit"><Input /></Form.Item></Col>
            <Col span={12}><Form.Item label="Display Order" name="display_order"><InputNumber min={0} className="full-width" /></Form.Item></Col>
          </Row>
          {['select', 'multi_select'].includes(selectedFieldType ?? '') && <Form.Item label="Options" name="option_list" rules={[{ required: true }]} extra="Comma-separated values."><Input /></Form.Item>}
          <Form.Item label="Description" name="description"><Input.TextArea rows={2} /></Form.Item>
          <Space size="large">
            <Form.Item name="required" valuePropName="checked"><Checkbox>Required</Checkbox></Form.Item>
            <Form.Item name="is_reusable" valuePropName="checked"><Checkbox>Reusable suggestion</Checkbox></Form.Item>
            <Form.Item name="is_active" valuePropName="checked"><Checkbox>Active</Checkbox></Form.Item>
          </Space>
        </Form>
      </Modal>
    </Space>
  )
}
