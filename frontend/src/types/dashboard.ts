export interface DashboardMetricSet {
  total_equipment: number
  available_equipment: number
  checked_out_equipment: number
  outside_lab_equipment: number
  inside_lab_equipment: number
  unassigned_equipment: number
  category_count: number
  owner_count: number
  active_borrowers: number
  overdue_transactions: number
}

export interface DashboardBreakdown {
  label: string
  count: number
  status?: string
  category_id?: string
  location_id?: string
  location_type?: string
  owner_id?: string
}

export interface DashboardOwnerEquipment {
  id: string
  equipment_id: string
  name: string
  destination: string
}

export interface DashboardOwner {
  user_id: string
  name: string
  email: string
  equipment_count: number
  equipment: DashboardOwnerEquipment[]
}

export interface DashboardActivity {
  id: string
  action: string
  entity_type: string
  entity_id: string
  actor_email: string | null
  changes: Record<string, unknown>
  created_at: string
}

export interface DashboardSummary {
  metrics: DashboardMetricSet
  by_status: DashboardBreakdown[]
  by_category: DashboardBreakdown[]
  by_location: DashboardBreakdown[]
  by_owner: DashboardBreakdown[]
  owners: DashboardOwner[]
  recent_activity: DashboardActivity[]
  generated_at: string
}
