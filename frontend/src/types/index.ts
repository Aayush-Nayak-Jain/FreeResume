export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  llm_provider: "ollama" | "azure_openai" | string;
  llm_model: string;
  timestamp: string;
}

export interface ReadinessStatus {
  status: "ready" | "degraded" | string;
  database_configured: boolean;
  redis_configured: boolean;
  ai_gateway_mode: string;
  checks: {
    database: string;
    redis: string;
    ai_gateway: {
      provider: string;
      configured: boolean;
      timeout_seconds: number;
      circuit_breaker_threshold: number;
    };
    embeddings: {
      model: string;
      dimension: number;
    };
  };
  timestamp: string;
}

export interface PhaseMilestone {
  phase: number;
  title: string;
  status: "completed" | "in_progress" | "pending";
  description: string;
  modules: string[];
  securityFocus: string;
}

export interface ParsedContactInfo {
  full_name?: string;
  email?: string;
  phone?: string;
  location?: string;
  linkedin_url?: string;
  github_url?: string;
  portfolio_url?: string;
}

export interface ParsedWorkExperience {
  id: string;
  company: string;
  title: string;
  location?: string;
  start_date: string;
  end_date?: string;
  is_current?: boolean;
  bullets: string[];
  technologies: string[];
}

export interface ParsedEducation {
  id: string;
  institution: string;
  degree: string;
  field_of_study?: string;
  start_date: string;
  end_date?: string;
  grade?: string;
}

export interface ParsedSkill {
  name: string;
  category: "technical" | "soft" | "domain" | "tool";
  proficiency: "beginner" | "intermediate" | "expert";
}

export interface ParsedProject {
  id: string;
  title: string;
  description: string;
  technologies: string[];
  bullets: string[];
  repo_url?: string;
  demo_url?: string;
}

export interface ParsedCertification {
  id: string;
  name: string;
  issuer: string;
  issue_date?: string;
  credential_id?: string;
  url?: string;
}

export interface ParserMetadata {
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  parsing_duration_ms: number;
  detected_sections: string[];
  section_counts: Record<string, number>;
  confidence_score: number;
}

export interface ParsedResumeStructuredData {
  personal_info: ParsedContactInfo;
  summary: string;
  experience: ParsedWorkExperience[];
  education: ParsedEducation[];
  skills: ParsedSkill[];
  projects: ParsedProject[];
  certifications: ParsedCertification[];
}

export interface ParsedResumeResponse {
  raw_text: string;
  structured_data: ParsedResumeStructuredData;
  metadata: ParserMetadata;
  completeness_score: number;
}

// Module 5: Job Description Analysis Types
export interface WeightsConfig {
  skills: number;
  experience: number;
  projects: number;
  education: number;
  semantic_similarity: number;
  certifications: number;
}

export interface SkillRequirement {
  name: string;
  category: "technical" | "soft" | "domain" | "tool" | "methodology";
  importance: "required" | "preferred" | "bonus";
  weight: number;
  context?: string | null;
}

export interface ExperienceRequirement {
  min_years?: number | null;
  max_years?: number | null;
  seniority_level: string;
  details: string[];
}

export interface EducationRequirement {
  degree_level: string;
  fields_of_study: string[];
  is_required: boolean;
  details: string[];
}

export interface CategorizedRequirements {
  job_title: string;
  company?: string | null;
  summary: string;
  seniority_level: string;
  required_skills: string[];
  preferred_skills: string[];
  skills_detailed: SkillRequirement[];
  responsibilities: string[];
  experience_requirements: ExperienceRequirement;
  education_requirements: EducationRequirement;
  tools_and_technologies: string[];
  domain_knowledge: string[];
  behavioral_expectations: string[];
  keywords: string[];
}

export interface JobDescriptionAnalysisMetadata {
  extraction_duration_ms: number;
  llm_provider: string;
  llm_model: string;
  character_count: number;
  word_count: number;
  required_skills_count: number;
  preferred_skills_count: number;
  responsibilities_count: number;
  tools_count: number;
}

export interface JobDescriptionAnalysisResponse {
  structured_requirements: CategorizedRequirements;
  weights_config: WeightsConfig;
  metadata: JobDescriptionAnalysisMetadata;
}

export interface JobDescriptionResponse {
  id: string;
  user_id: string;
  title: string;
  company?: string | null;
  raw_text: string;
  structured_requirements: CategorizedRequirements;
  weights_config: WeightsConfig;
  created_at: string;
  updated_at: string;
}

export interface JobDescriptionSummaryResponse {
  id: string;
  title: string;
  company?: string | null;
  required_skills_count: number;
  tools_count: number;
  seniority_level: string;
  created_at: string;
  updated_at: string;
}


// =============================================================================
// AI Evaluation Engine Types (Module 6 / Phase 5)
// =============================================================================

export interface ScoreBreakdown {
  job_match_score: number;
  skills_score: number;
  experience_score: number;
  projects_score: number;
  education_score: number;
  semantic_similarity_score: number;
  certifications_score: number;
  evidence_quality_score: number;
  achievement_strength_score: number;
  completeness_score: number;
  ats_compatibility_score: number;
  weights_applied: { [key: string]: number };
}

export interface SkillMatchItem {
  name: string;
  category: string;
  importance: "required" | "preferred" | "bonus";
  match_status: "strong_match" | "partial_match" | "missing";
  match_type: "exact" | "semantic" | "none";
  confidence: number;
  candidate_evidence?: string | null;
  recommendation?: string | null;
}

export interface SkillGapSummary {
  total_jd_skills: number;
  strong_matches: number;
  partial_matches: number;
  missing_skills: number;
  required_coverage_pct: number;
  overall_coverage_pct: number;
}

export interface SkillGapAnalysis {
  summary: SkillGapSummary;
  skills: SkillMatchItem[];
}

export interface EvidenceItem {
  skill_or_claim: string;
  quality_level: "weak" | "better" | "strong";
  context_found?: string | null;
  has_action_verb: boolean;
  has_metrics: boolean;
  suggestion: string;
}

export interface EvidenceQualityAnalysis {
  overall_score: number;
  strong_count: number;
  better_count: number;
  weak_count: number;
  items: EvidenceItem[];
}

export interface SectionAttention {
  section: string;
  salience_pct: number;
  visual_bar: string;
  factors: string[];
}

export interface AttentionHeatmap {
  disclaimer: string;
  sections: SectionAttention[];
  top_focal_points: string[];
}

export interface EvaluationCreateRequest {
  resume_id?: string | null;
  job_description_id?: string | null;
  raw_resume_text?: string | null;
  structured_resume?: ParsedResumeStructuredData | null;
  raw_jd_text?: string | null;
  structured_jd?: CategorizedRequirements | null;
  weights_config?: WeightsConfig | null;
  save_evaluation?: boolean;
}

export interface EvaluationResponse {
  id: string;
  user_id: string;
  resume_id?: string | null;
  job_description_id?: string | null;
  composite_score: number;
  scores_breakdown: ScoreBreakdown;
  skill_gap_analysis: SkillGapAnalysis;
  evidence_quality_analysis: EvidenceQualityAnalysis;
  attention_heatmap: AttentionHeatmap;
  recommendations: string[];
  explanation: string;
  llm_provider: string;
  llm_model?: string | null;
  created_at: string;
}

export interface EvaluationSummaryResponse {
  id: string;
  user_id: string;
  resume_id?: string | null;
  resume_title?: string | null;
  job_description_id?: string | null;
  job_title?: string | null;
  company?: string | null;
  composite_score: number;
  skills_score: number;
  evidence_quality_score: number;
  created_at: string;
}

// =============================================================================
// Resume Optimization Types (Module 7 / Phase 6)
// =============================================================================

export type SuggestionType =
  | "bullet_rewrite"
  | "skill_surfacing"
  | "summary_tailoring"
  | "section_reorder"
  | "evidence_prompt";

export type SuggestionStatus = "pending" | "approved" | "rejected" | "applied";

export interface IntegrityCheckResult {
  is_grounded: boolean;
  unverified_metrics: string[];
  unverified_technologies: string[];
  traceable_source?: string | null;
  sanitized_or_rejected: boolean;
  violation_reason?: string | null;
}

export interface OptimizationSuggestion {
  id: string;
  suggestion_type: SuggestionType;
  target_section: string;
  target_entry_index?: number | null;
  target_bullet_index?: number | null;
  title: string;
  original_text?: string | null;
  suggested_text?: string | null;
  rationale: string;
  source_evidence: string;
  missing_evidence_prompt?: string | null;
  impact_level: "high" | "medium" | "low";
  status: SuggestionStatus;
  user_edited_text?: string | null;
  integrity: IntegrityCheckResult;
}

export interface ReorderingRecommendation {
  current_section_order: string[];
  recommended_section_order: string[];
  rationale: string;
  bullet_priority_hints: string[];
}

export interface IntegritySummaryReport {
  all_suggestions_grounded: boolean;
  total_suggestions: number;
  verified_count: number;
  hallucinations_blocked: number;
  blocked_details: string[];
  prompt_injection_detected: boolean;
  human_approval_required: boolean;
}

export interface OptimizationResponse {
  id: string;
  user_id: string;
  resume_id?: string | null;
  job_description_id?: string | null;
  evaluation_id?: string | null;
  target_role: string;
  original_snapshot: Record<string, any>;
  suggestions: OptimizationSuggestion[];
  reordering_plan: ReorderingRecommendation;
  integrity_report: IntegritySummaryReport;
  status: string;
  applied_resume_version?: number | null;
  llm_provider: string;
  llm_model?: string | null;
  created_at: string;
  updated_at: string;
}

export interface OptimizationSummaryResponse {
  id: string;
  resume_id?: string | null;
  job_description_id?: string | null;
  target_role: string;
  total_suggestions: number;
  approved_count: number;
  status: string;
  applied_resume_version?: number | null;
  llm_provider: string;
  created_at: string;
}

export interface ResumeListResponse {
  id: string;
  title: string;
  target_role?: string | null;
  is_master: boolean;
  version_number: number;
  status: string;
  completeness_score: number;
  created_at: string;
  updated_at: string;
}

export interface OptimizationApplyResponse {
  optimization_id: string;
  resume_id: string;
  new_version_number: number;
  applied_suggestion_ids: string[];
  preserved_previous_version: number;
  updated_structured_data: Record<string, any>;
  status: string;
}

// =============================================================================
// Multi-Version Resume Intelligence Types (Module 10 / Phase 7)
// =============================================================================

export interface ConsistencyViolation {
  resume_id?: string | null;
  version_label: string;
  field: "employer" | "employment_dates" | "education" | "skill_technology" | "certification";
  master_value: string;
  version_value: string;
  severity: "critical" | "warning";
  message: string;
}

export interface ConsistencyReport {
  is_consistent: boolean;
  checked_versions_count: number;
  contradictions: ConsistencyViolation[];
  verified_facts_summary: Record<string, number>;
}

export interface VersionMatchEntry {
  resume_id: string;
  title: string;
  target_role?: string | null;
  is_master: boolean;
  version_number: number;
  match_score: number;
  required_skill_coverage_pct: number;
  overall_skill_coverage_pct: number;
  strong_matched_skills: string[];
  partial_matched_skills: string[];
  missing_skills: string[];
  gap_closing_changes: string[];
  is_good_fit: boolean;
}

export interface VersionCompareResponse {
  target_job_title: string;
  company?: string | null;
  compared_count: number;
  fit_threshold: number;
  recommendation_action: "use_existing_version" | "create_new_version";
  no_good_fit: boolean;
  recommended_resume_id?: string | null;
  recommended_title?: string | null;
  recommended_match_score?: number | null;
  recommendation_reason: string;
  gap_closing_changes: string[];
  versions: VersionMatchEntry[];
}

export interface VersionGenerateResponse {
  resume: ResumeListResponse & { structured_data: Record<string, any> };
  consistency_report: ConsistencyReport;
  tailored_highlights: string[];
  initial_match_score?: number | null;
  initial_skill_coverage_pct?: number | null;
}

export interface ResumeVersionSnapshot {
  id: string;
  resume_id: string;
  version_number: number;
  role_name: string;
  structured_data: Record<string, any>;
  diff_summary?: Record<string, any> | null;
  created_at?: string | null;
}

export interface ResumeHistoryResponse {
  resume_id: string;
  title: string;
  target_role?: string | null;
  current_version: number;
  versions: ResumeVersionSnapshot[];
}

export interface VersionDiffResponse {
  left_label: string;
  right_label: string;
  summary_changed: boolean;
  left_summary: string;
  right_summary: string;
  added_skills: string[];
  removed_skills: string[];
  added_projects: string[];
  removed_projects: string[];
  experience_changes: string[];
  section_order_changed: boolean;
  left_section_order: string[];
  right_section_order: string[];
}

// =============================================================================
// Privacy & Security Hardening Types (Module 8 / Phase 8)
// =============================================================================

export interface PrivacySummaryResponse {
  user_id: string;
  email: string;
  encryption_at_rest: string;
  pii_log_redaction: boolean;
  counts: Record<string, number>;
}

export interface DataDeletionResponse {
  status: string;
  deleted_counts: Record<string, number>;
  audit_event_recorded: boolean;
  deleted_at: string;
}
