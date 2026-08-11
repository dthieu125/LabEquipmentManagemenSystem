export interface PublicReleaseInfo {
  version: string
  deployed_at: string | null
  poll_interval_seconds: number
}

export interface ManagedReleaseInfo extends PublicReleaseInfo {
  build_sha: string | null
  previous_stable_version: string | null
  rollback_configured: boolean
}
