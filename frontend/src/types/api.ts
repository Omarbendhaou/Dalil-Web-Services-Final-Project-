export type DefinitionFormat =
  | "openapi"
  | "blueprint"
  | "raml"
  | "wadl"
  | "discovery"
  | "other";

export type ApiPlatform = "web" | "mobile" | "cloud" | "iot" | "government" | "all";
export type ApiEnvironment = "production" | "sandbox" | "both";
export type AuthMethod = "none" | "api_key" | "basic" | "hmac" | "oauth2";
export type ApiStatus = "pending" | "approved" | "rejected";
export type UserRole = "visitor" | "provider" | "admin";
export type ResultKind =
  | "live_api_responded"
  | "documentation_reachable"
  | "reachable_auth_required"
  | "error"
  | "timeout"
  | "blocked";

export type SortOption = "newest" | "name" | "rating" | "reliability" | "rest_doctor";

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: UserRole;
  oauth_provider: string;
  preferred_lang: string;
  is_active: boolean;
  email_verified?: boolean;
  created_at: string;
}

export interface AuthTokensResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  _links: Record<string, string>;
}

export interface TimeWindow {
  first_checked_at: string;
  last_checked_at: string;
  window_seconds: number;
}

export interface AuthPassport {
  method?: string;
  header?: string | null;
  sample_endpoint?: string | null;
  notes?: string;
  sample_code?: {
    curl?: string;
    python?: string;
  };
  warnings?: string[];
  [key: string]: unknown;
}

export interface RestDoctorCheckItem {
  id: string;
  label: string;
  status: "pass" | "warn" | "fail" | "not_applicable";
  points: number;
  max_points: number;
  reason: string;
}

export interface RestDoctorReport {
  status?: "analyzed" | "not_analyzed" | "error";
  spec_version?: string | null;
  endpoint_count?: number;
  score?: number | null;
  max_score?: number;
  summary?: string;
  reasons?: string[];
  checks?: RestDoctorCheckItem[];
  checked_at?: string | null;
}

export interface GitHubActivity {
  status?: string;
  repo?: string;
  html_url?: string;
  stars?: number;
  open_issues?: number;
  pushed_at?: string;
  days_since_last_push?: number | null;
  archived?: boolean;
  license?: string | null;
  activity_status?: string;
  checked_at?: string;
  proves?: string;
  error?: string;
}

export interface ApiEntry {
  id: string;
  owner_id: string;
  name: string;
  slug: string;
  description: string;
  base_url: string;
  definition_url: string;
  definition_format: DefinitionFormat;
  is_official: boolean;
  logo_url: string | null;
  category: string;
  platform: ApiPlatform;
  environment: ApiEnvironment;
  tags: string[];
  auth_method: AuthMethod;
  auth_passport: AuthPassport;
  rest_doctor_report: RestDoctorReport;
  status: ApiStatus;
  is_verified_source: boolean;
  source_reference: string | null;
  github_repo: string | null;
  github_activity: GitHubActivity;
  avg_rating: number | null;
  rating_count: number;
  uptime_pct: number | null;
  avg_latency_ms: number | null;
  check_count: number;
  latest_result_kind: ResultKind | null;
  time_window: TimeWindow | null;
  created_at: string;
  updated_at: string;
  _links: Record<string, string>;
}

export interface ApiListResponse {
  items: ApiEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  _links: Record<string, string | null>;
}

export interface AdminUserListResponse {
  items: User[];
  total: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  _links: Record<string, string>;
}

export interface FilterMetadata {
  categories: string[];
  definition_formats: DefinitionFormat[];
  platforms: ApiPlatform[];
  environments: ApiEnvironment[];
  auth_methods: AuthMethod[];
  tags: string[];
  languages: string[];
}

export interface CheckEntry {
  id: string;
  api_id: string;
  target_url: string;
  http_method: string;
  is_up: boolean;
  result_kind: ResultKind;
  status_code: number | null;
  latency_ms: number | null;
  content_type: string | null;
  what_tested: string;
  error_message: string | null;
  checked_at: string;
}

export interface CheckListResponse {
  items: CheckEntry[];
  total: number;
  check_count: number;
  latest_result_kind: ResultKind | null;
  time_window: TimeWindow | null;
  uptime_pct: number | null;
  avg_latency_ms: number | null;
  github_repo: string | null;
  github_activity: GitHubActivity;
  page: number;
  page_size: number;
  total_pages: number;
  _links: Record<string, string | null>;
}

export interface AdminUserListResponse {
  items: User[];
  total: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  _links: Record<string, string>;
}

export interface RatingEntry {
  id: string;
  api_id: string;
  user_id: string;
  score: number;
  comment: string | null;
  created_at: string;
}

export interface RatingListResponse {
  items: RatingEntry[];
  total: number;
  rating_count: number;
  avg_rating: number | null;
  my_rating?: RatingEntry | null;
  page: number;
  page_size: number;
  total_pages: number;
  _links: Record<string, string | null>;
}

export interface AdminUserListResponse {
  items: User[];
  total: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  _links: Record<string, string>;
}

export interface ApiCreatePayload {
  name: string;
  definition_url: string;
  definition_format: DefinitionFormat;
  is_official: boolean;
  logo_url?: string | null;
  category: string;
  tags: string[];
  description: string;
  base_url?: string | null;
  platform: ApiPlatform;
  environment: ApiEnvironment;
  auth_method: AuthMethod;
  github_repo?: string | null;
}

export type ApiUpdatePayload = Partial<ApiCreatePayload>;

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
}

export interface RecommendedApiItem {
  slug: string;
  name: string;
  category: string;
  reason: string;
  latest_result_kind: ResultKind | null;
  uptime_pct: number | null;
  is_verified_source: boolean;
}

export interface AiRecommendResponse {
  query: string;
  summary: string;
  items: RecommendedApiItem[];
  generation_mode: "gemini" | "fallback";
  fallback_reason: string | null;
  model: string;
  redacted_types: string[];
}

export interface GoalStepItem {
  step_number: number;
  title: string;
  api_slug: string;
  api_name: string;
  reason: string;
  starter_code: string;
}

export interface GoalRecipeResponse {
  id: string;
  goal: string;
  summary: string;
  steps: GoalStepItem[];
  generation_mode: "gemini" | "fallback";
  fallback_reason: string | null;
  model: string;
  redacted_types: string[];
  created_at: string;
  _links: Record<string, string>;
}

export interface AskApiResponse {
  api_slug: string;
  api_name: string;
  question: string;
  answer: string;
  warnings: string[];
  generation_mode: "gemini" | "fallback";
  fallback_reason: string | null;
  model: string;
  redacted_types: string[];
}

export interface DebugAnalysisResponse {
  summary: string;
  likely_causes: string[];
  suggested_fixes: string[];
  redacted_request: string;
  redacted_error: string;
  redacted_types: string[];
  generation_mode: "gemini" | "fallback";
  fallback_reason: string | null;
  model: string;
}

export interface DataGovTnResource {
  name: string;
  format: string;
  url: string | null;
}

export interface DataGovTnDataset {
  id: string;
  name: string;
  title: string;
  notes: string | null;
  organization: string | null;
  tags: string[];
  resources: DataGovTnResource[];
  portal_url: string;
}

export interface DataGovTnSearchResponse {
  query: string;
  count: number;
  source: string;
  items: DataGovTnDataset[];
}

export interface SearchRequestItem {
  id: string;
  query_text: string;
  votes: number;
  status: "open" | "fulfilled";
  fulfilled_api_id: string | null;
  fulfilled_api_slug: string | null;
  fulfilled_api_name: string | null;
  user_has_voted: boolean;
  created_at: string;
  _links: Record<string, string>;
}

export interface SearchRequestListResponse {
  items: SearchRequestItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  _links: Record<string, string | null>;
}

export interface AdminUserListResponse {
  items: User[];
  total: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  _links: Record<string, string>;
}
