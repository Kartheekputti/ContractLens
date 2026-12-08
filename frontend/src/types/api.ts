export type CompatibilityStatus = 'BREAKING' | 'NON_BREAKING' | 'REVIEW_REQUIRED' | 'UNKNOWN'
export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

export interface HealthResponse {
  status: string
  app_name: string
  app_version: string
  database: string
}

export interface ParsedEndpointSummary {
  path: string
  normalized_path: string
  methods: string[]
}

export interface ParsedSpecificationSummary {
  openapi_version: string
  api_title: string
  api_version: string
  endpoint_count: number
  operation_count: number
  component_schema_count: number
  security_schemes?: string[]
  endpoints: ParsedEndpointSummary[]
  warnings: string[]
}

export interface SpecificationSummary {
  id: string
  name: string
  api_title: string
  api_version: string
  format: string
  created_at: string
}

export interface SpecificationUploadResponse extends SpecificationSummary {
  parsed_summary: ParsedSpecificationSummary
}

export interface SpecificationDetail extends SpecificationSummary {
  specification_content: Record<string, unknown>
  parsed_summary: ParsedSpecificationSummary | null
}

export interface ComparisonCreateRequest {
  old_spec_id: string
  new_spec_id: string
}

export interface ChangeDetail {
  id: string
  comparison_id: string
  endpoint: string | null
  http_method: string | null
  change_type: string
  category: string
  old_value: unknown
  new_value: unknown
  is_breaking: boolean
  compatibility_status: CompatibilityStatus | string
  risk_score: number
  severity?: RiskLevel | string
  explanation: string
}

export interface RiskAggregationInfo {
  method: string
  description: string
  max_change_score: number
  computed_score: number
  risk_level: RiskLevel
  severity_counts?: Record<string, number>
}

export interface ComparisonSummary {
  id: string
  old_spec_id: string
  new_spec_id: string
  total_changes: number
  breaking_changes: number
  non_breaking_changes: number
  review_required_changes?: number
  unknown_changes: number
  risk_score: number
  risk_level: RiskLevel
  created_at: string
}

export interface CompatibilitySummaryResponse {
  comparison_id: string
  total_changes: number
  breaking_changes: number
  non_breaking_changes: number
  review_required_changes: number
  is_backward_compatible: boolean
  changes: ChangeDetail[]
}

export interface RiskReportResponse {
  comparison_id: string
  total_changes: number
  breaking_changes: number
  non_breaking_changes: number
  review_required_changes: number
  risk_score: number
  risk_level: RiskLevel
  severity_counts: Record<string, number>
  aggregation: RiskAggregationInfo
}

export interface ComparisonDetail extends ComparisonSummary {
  old_spec_name: string | null
  new_spec_name: string | null
  old_api_version: string | null
  new_api_version: string | null
  risk_aggregation: RiskAggregationInfo | null
  changes: ChangeDetail[]
}

export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details?: unknown
  }
}
