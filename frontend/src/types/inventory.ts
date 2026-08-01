export interface EquipmentCategory {
  id: string
  code: string
  name: string
  description: string
  is_active: boolean
  equipment_count: number
}

export type LocationType = 'lab' | 'storage' | 'external' | 'service'

export interface EquipmentLocation {
  id: string
  code: string
  name: string
  location_type: LocationType
  parent: string | null
  parent_name: string | null
  description: string
  is_active: boolean
  equipment_count: number
}

export type CustomFieldType =
  | 'text'
  | 'long_text'
  | 'number'
  | 'date'
  | 'datetime'
  | 'boolean'
  | 'select'
  | 'multi_select'
  | 'url'
  | 'email'
  | 'file'

export interface CustomFieldOption {
  id?: string
  value: string
  label: string
  display_order: number
  is_active: boolean
}

export interface CustomFieldDefinition {
  id: string
  field_key: string
  label: string
  field_type: CustomFieldType
  scope: 'global' | 'category' | 'ad_hoc'
  category: string | null
  category_name: string | null
  required: boolean
  unit: string
  description: string
  validation_rules: Record<string, unknown>
  display_order: number
  is_reusable: boolean
  is_active: boolean
  options: CustomFieldOption[]
}

export type EquipmentStatus =
  | 'available'
  | 'checked_out'
  | 'reserved'
  | 'under_maintenance'
  | 'calibration'
  | 'damaged'
  | 'lost'
  | 'retired'
  | 'archived'

export interface Equipment {
  id: string
  equipment_id: string
  name: string
  category: string
  category_name: string
  manufacturer: string
  model: string
  serial_number: string
  status: EquipmentStatus
  current_location: string | null
  current_external_location: string
  location_name: string | null
  location_type: LocationType | null
  current_custodian: string | null
  custodian_name: string | null
  custodian_email: string | null
  description: string
  condition_notes: string
  custom_fields: Record<string, unknown>
  version: number
  archived_at: string | null
  created_at: string
  updated_at: string
}

export interface EquipmentStatistics {
  total: number
  categories: number
  by_status: Partial<Record<EquipmentStatus, number>>
}

export interface UserDirectoryEntry {
  id: string
  email: string
  display_name: string
  first_name: string
  last_name: string
  name: string
}

export type BorrowStatus = 'open' | 'partially_returned' | 'returned'
export type ReturnCondition = 'good' | 'damaged' | 'needs_inspection'

export interface BorrowTransactionItem {
  id: string
  equipment: string
  equipment_id: string
  equipment_name: string
  category_name: string
  checkout_condition: string
  returned_at: string | null
  return_location: string | null
  return_location_name?: string | null
  return_condition: ReturnCondition | ''
  return_notes: string
  received_by: string | null
  is_returned: boolean
}

export interface BorrowTransaction {
  id: string
  transaction_number: string
  borrower: string
  borrower_name: string
  borrower_email: string
  issued_by: string | null
  issued_by_email?: string | null
  purpose: string
  destination_type: 'inside_lab' | 'outside_lab'
  destination_location: string | null
  destination_location_name?: string | null
  external_destination: string
  checked_out_at: string
  due_at: string
  status: BorrowStatus
  notes: string
  is_overdue: boolean
  open_item_count: number
  items: BorrowTransactionItem[]
  created_at: string
  updated_at: string
}

export interface CustodyStatistics {
  active_transactions: number
  checked_out_equipment: number
  overdue_transactions: number
  active_borrowers: number
}

export interface EquipmentMovement {
  id: string
  equipment: string
  equipment_id: string
  equipment_name: string
  movement_type: 'checkout' | 'return' | 'relocation'
  transaction: string | null
  transaction_number?: string | null
  from_location: string | null
  from_location_name?: string | null
  to_location: string | null
  to_location_name?: string | null
  from_external_location: string
  to_external_location: string
  from_custodian: string | null
  from_custodian_email?: string | null
  to_custodian: string | null
  to_custodian_email?: string | null
  moved_by: string | null
  moved_by_email?: string | null
  occurred_at: string
  notes: string
}

export const equipmentStatusOptions: Array<{ value: EquipmentStatus; label: string }> = [
  { value: 'available', label: 'Available' },
  { value: 'checked_out', label: 'Checked Out' },
  { value: 'reserved', label: 'Reserved' },
  { value: 'under_maintenance', label: 'Under Maintenance' },
  { value: 'calibration', label: 'Calibration' },
  { value: 'damaged', label: 'Damaged' },
  { value: 'lost', label: 'Lost' },
  { value: 'retired', label: 'Retired' },
]

export const statusLabels = Object.fromEntries(
  equipmentStatusOptions.map((option) => [option.value, option.label]),
) as Record<EquipmentStatus, string>
