export interface UserProfile {
  id: string;
  email: string;
  is_active: boolean;
  is_admin: boolean;
  full_name: string;
  organization?: string | null;
  professional_role?: string | null;
  profile_image_url?: string | null;
  created_at: string;
  last_login_at?: string | null;
}

export interface ProjectSettings {
  project_id: string;
  rule_engine_enabled: boolean;
  rag_enabled: boolean;
  include_unverified_rules?: boolean;
  updated_at: string;
  updated_by?: string | null;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description?: string | null;
  jurisdiction: string;
  building_category: string;
  status: string;
  vastu_enabled: boolean;
  country_code?: string;
  state_code?: string | null;
  state_name?: string | null;
  city?: string | null;
  local_authority?: string | null;
  occupancy_type?: string | null;
  project_category?: string | null;
  coverage_status?: string | null;
  created_at: string;
  updated_at: string;
  settings?: ProjectSettings | null;
  drawings_count: number;
  findings_count: number;
}

export interface UploadedFileRecord {
  id: string;
  project_id: string;
  original_filename: string;
  file_extension: string;
  file_size_bytes: number;
  drawing_category: string;
  upload_status: string;
  processing_status: string;
  extraction_status: string;
  warnings: string[];
  unsupported_features: string[];
  error_message?: string | null;
  created_at: string;
}

export interface DrawingLayer {
  id: string;
  layer_name: string;
  mapped_category?: string | null;
  entity_count: number;
  color?: string | null;
  is_visible: boolean;
  is_supported: boolean;
}

export interface Drawing {
  id: string;
  project_id: string;
  uploaded_file_id: string;
  title: string;
  sheet_type: string;
  floor_label?: string | null;
  source_format: string;
  units: string;
  scale_factor_to_meters?: number | null;
  is_calibrated: boolean;
  bounds_json: Record<string, number>;
  summary_json: Record<string, unknown>;
  warnings: string[];
  parsed_at?: string | null;
  layers: DrawingLayer[];
  objects_count: number;
}

export interface DetectedObject {
  id: string;
  pipeline_source: string;
  object_type: string;
  label?: string | null;
  layer_name?: string | null;
  confidence: number;
  recognition_status: string;
  bbox_json: Record<string, number>;
  geometry_json: Record<string, unknown>;
  measurements_json: Record<string, unknown>;
  manually_verified: boolean;
}

export interface ComplianceFinding {
  id: string;
  run_id: string;
  project_id: string;
  rule_code: string;
  rule_name: string;
  category: string;
  status: "PASS" | "FAIL" | "NOT DETECTED" | "NEEDS REVIEW" | "NOT APPLICABLE";
  severity: "Critical" | "High" | "Medium" | "Low" | "Informational";
  description: string;
  location_in_drawing?: string | null;
  affected_object_id?: string | null;
  floor_label?: string | null;
  measured_value?: number | null;
  required_value?: number | null;
  difference_value?: number | null;
  unit?: string | null;
  confidence: number;
  review_status: string;
  rag_explanation?: string | null;
  is_statutory_rera?: boolean;
  rule_version?: string;
  rule_verification_status?: string | null;
  regulation_level?: number | null;
  source_document?: string | null;
  clause_ref?: string | null;
  plain_explanation?: string | null;
  decision_trace?: Array<Record<string, unknown>>;
  created_at: string;
  evidence_items: Array<{
    id: string;
    source_document: string;
    clause_ref?: string | null;
    page_number?: number | null;
    excerpt: string;
    similarity_score?: number | null;
  }>;
}

export interface CorrectionProposal {
  id: string;
  project_id: string;
  finding_id: string;
  title: string;
  rationale: string;
  original_parameters: Record<string, unknown>;
  proposed_parameters: Record<string, unknown>;
  proposed_geometry_delta: Record<string, unknown>;
  status: "PROPOSED" | "ACCEPTED" | "REJECTED";
  requires_professional_approval: boolean;
  recheck_result_json: Record<string, unknown>;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  rag_used: boolean;
  citations_json: Array<{
    index: number;
    title: string;
    authority?: string | null;
    clause?: string | null;
    page?: number | null;
    source_url?: string | null;
    excerpt?: string | null;
    similarity?: number;
    jurisdiction?: string | null;
    effective_date?: string | null;
    verification_status?: string | null;
  }>;
  model_used?: string | null;
  safety_flags?: string[];
  created_at: string;
}

export interface JurisdictionCity {
  name: string;
  local_authorities: string[];
  reference_only: boolean;
}

export interface CoverageSource { title: string; url: string | null; note?: string; category?: string; publisher?: string }

export interface CoverageLayer {
  key: string;
  label: string;
  status: string;
  status_label: string;
  rule_count: number;
  verified_rule_count: number;
  document_count: number;
  source: CoverageSource | null;
}

export interface CoverageMatrix {
  rera_official_source: { status: string; source: CoverageSource | null };
  layers: CoverageLayer[];
  verified_rule_count: number;
}

export interface JurisdictionCoverage {
  code: string;
  status_label?: string;
  matrix?: CoverageMatrix;
  status: "VERIFIED" | "PARTIALLY VERIFIED" | "NEEDS REVIEW" | "NOT AVAILABLE";
  plain_message: string;
  state_rule_count: number;
  state_verified_rule_count: number;
  state_document_count: number;
  central_rule_count: number;
  rule_categories: string[];
  physical_rules_available: boolean;
}

export interface JurisdictionItem {
  code: string;
  iso_code: string;
  name: string;
  kind: "STATE" | "UT";
  capital: string;
  rule_set_keys: string[];
  cities: JurisdictionCity[];
  coverage: JurisdictionCoverage;
}

export interface JurisdictionList {
  total_states: number;
  total_union_territories: number;
  coverage_summary: Record<string, number>;
  status_definitions: Record<string, string>;
  notice: string;
  occupancy_types?: string[];
  items: JurisdictionItem[];
}
