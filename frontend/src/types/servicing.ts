export type ServiceStatus = 'scheduled' | 'in_progress' | 'completed' | 'cancelled'
export type CalibrationResult = 'passed' | 'failed' | 'limited'
export type MaintenanceType = 'preventive' | 'corrective' | 'inspection'

export interface ServiceStatistics {
  total: number
  by_status: Partial<Record<ServiceStatus, number>>
  overdue: number
  due_within_30_days?: number
  scheduled_today?: number
}

export interface CalibrationRecord {
  id: string
  equipment: string
  equipment_id: string
  equipment_name: string
  status: ServiceStatus
  previous_equipment_status: string
  scheduled_date: string
  performed_at: string | null
  next_due_date: string | null
  result: CalibrationResult | ''
  provider: string
  certificate_number: string
  certificate_file: string
  notes: string
  created_by_email: string | null
  completed_by_email: string | null
  is_overdue: boolean
  created_at: string
  updated_at: string
}

export interface MaintenanceRecord {
  id: string
  equipment: string
  equipment_id: string
  equipment_name: string
  maintenance_type: MaintenanceType
  status: ServiceStatus
  previous_equipment_status: string
  title: string
  description: string
  scheduled_date: string
  started_at: string | null
  completed_at: string | null
  technician: string | null
  technician_email: string | null
  vendor: string
  resolution: string
  cost: string
  return_to_service: boolean
  created_by_email: string | null
  completed_by_email: string | null
  is_overdue: boolean
  created_at: string
  updated_at: string
}
