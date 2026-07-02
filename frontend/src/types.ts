export interface JobProfile {
  role: string;
  skills: string[];
  responsibilities: string[];
  soft_skills: string[];
  education: string[];
  experience: string;
  preferred_skills: string[];
  technology_stack: string[];
}

export interface CandidateProfile {
  anonymized_name: string;
  headline: string;
  current_title: string;
  current_company: string;
  years_of_experience: number;
  summary: string;
  location: string;
}

export interface CandidateSkill {
  name: string;
  proficiency: string;
  duration_months: number;
}

export interface CareerHistory {
  title: string;
  company: string;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  duration_months: number;
  description: string;
}

export interface Education {
  degree: string;
  field_of_study: string;
  institution: string;
  tier: string;
}

export interface Certification {
  name: string;
  issuer: string;
  date: string;
}

export interface ExpectedSalaryRange {
  min: number;
  max: number;
}

export interface RedrobSignals {
  notice_period_days: number;
  recruiter_response_rate: number;
  last_active_date: string;
  open_to_work_flag: boolean;
  github_activity_score: number;
  profile_completeness_score: number;
  connection_count: number;
  expected_salary_range_inr_lpa?: ExpectedSalaryRange;
}

export interface IntelligenceScores {
  skill_match: number;
  experience_match: number;
  education_match: number;
  project_relevance: number;
  career_growth: number;
  skill_freshness: number;
  skill_transferability: number;
  certification_score: number;
  platform_activity_score: number;
  leadership_score: number;
  innovation_score: number;
}

export interface Candidate {
  candidate_id: string;
  profile: CandidateProfile;
  skills: CandidateSkill[];
  career_history: CareerHistory[];
  education: Education[];
  certifications: Certification[];
  redrob_signals: RedrobSignals;
  intelligence_scores: IntelligenceScores;
  overall_score: number;
  is_stuffer: boolean;
  rank: number;
}

export interface ExplanationProfile {
  strengths: string[];
  weaknesses: string[];
  missing_skills: string[];
  hiring_recommendation: string;
  confidence_score: number;
  reason_behind_score: string;
  why_ranked_here: string;
  why_not_higher: string;
  learning_recommendations: string[];
}

export interface InterviewQuestion {
  question: string;
  difficulty: string;
  category: string;
  sample_answer: string;
}

export interface InterviewGuide {
  candidate_id: string;
  role: string;
  questions: InterviewQuestion[];
}

export interface CopilotResponse {
  message: string;
  action_type: string;
  highlighted_candidate_ids: string[];
}

export interface AnalyticsData {
  total_candidates: number;
  avg_score: number;
  experience_dist: Record<string, number>;
  location_dist: Record<string, number>;
  top_skills: Record<string, number>;
  salary_min_avg: number;
  response_rate_avg: number;
}
