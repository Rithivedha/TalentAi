import { useState, useEffect, useRef } from 'react';
import { 
  Briefcase, Code, Sliders, Cpu, TrendingUp, UserCheck, Award, 
  AlertTriangle, CheckCircle2, MapPin, Calendar, ChevronRight, Send, 
  Zap, Search, User, Clock, ShieldAlert, GraduationCap
} from 'lucide-react';
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, 
  Cell
} from 'recharts';
import type { 
  JobProfile, Candidate, ExplanationProfile, InterviewGuide, 
  CopilotResponse, AnalyticsData 
} from './types';

const BACKEND_URL = 'http://localhost:8000';

const DEFAULT_JD = `Job Description: Senior AI Engineer — Founding Team
Company: Redrob AI (Series A AI-native talent intelligence platform)
Location: Pune/Noida, India (Hybrid — flexible cadence) | Open to relocation candidates from Tier-1 Indian cities
Employment Type: Full-time
Experience Required: 5–9 years

We are looking for a Senior AI Engineer to own the intelligence layer of Redrob's product.
Key responsibilities:
- Own candidate matching, retrieval, and ranking algorithms.
- Deploy embeddings-based retrieval systems (sentence-transformers, OpenAI embeddings) to production.
- Build and optimize vector databases or hybrid search infrastructure (FAISS, Pinecone, Qdrant).
- Design evaluation frameworks for ranking systems (NDCG, MAP, MRR).

Skills required: embeddings, vector search, FAISS, hybrid search, python, fine-tuning, LoRA, evaluation, NDCG, MRR, RAG.`;

export default function App() {
  // State variables
  const [jdText, setJdText] = useState(DEFAULT_JD);
  const [jobProfile, setJobProfile] = useState<JobProfile | null>(null);
  
  // Weights (0-100 scale, will be normalized to 0-1 for backend)
  const [weights, setWeights] = useState({
    WEIGHT_SEMANTIC_SIMILARITY: 35,
    WEIGHT_SKILL_MATCH: 20,
    WEIGHT_PROJECT_RELEVANCE: 15,
    WEIGHT_EXPERIENCE: 10,
    WEIGHT_CAREER_GROWTH: 5,
    WEIGHT_SKILL_FRESHNESS: 5,
    WEIGHT_TRANSFERABILITY: 5,
    WEIGHT_EDUCATION: 3,
    WEIGHT_CERTIFICATION: 2
  });

  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selectedCandidate, setSelectedCandidate] = useState<Candidate | null>(null);
  const [analyticsData, setAnalyticsData] = useState<AnalyticsData | null>(null);
  
  // UI states
  const [isParsing, setIsParsing] = useState(false);
  const [isRanking, setIsRanking] = useState(false);
  const [activeTab, setActiveTab] = useState<'candidates' | 'analytics' | 'copilot'>('candidates');
  const [drawerTab, setDrawerTab] = useState<'profile' | 'explanation' | 'interview'>('profile');
  
  // LLM agent caches
  const [explanationCache, setExplanationCache] = useState<Record<string, ExplanationProfile>>({});
  const [isExplaining, setIsExplaining] = useState(false);
  const [interviewCache, setInterviewCache] = useState<Record<string, InterviewGuide>>({});
  const [isGeneratingInterview, setIsGeneratingInterview] = useState(false);
  
  // Copilot Chat
  const [chatHistory, setChatHistory] = useState<Array<{ sender: 'user' | 'copilot', text: string, highlightedIds?: string[] }>>([
    { sender: 'copilot', text: 'Hello! I am TalentMind AI Copilot. I have loaded and indexed the candidate pool. Ask me questions about their skills, experience, locations, or why we ranked them this way.' }
  ]);
  const [chatInput, setChatInput] = useState('');
  const [isChatting, setIsChatting] = useState(false);
  
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  // Actions
  const handleParseJD = async () => {
    setIsParsing(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/job/parse`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ description: jdText })
      });
      if (!response.ok) throw new Error('Failed to parse JD');
      const data = await response.json();
      setJobProfile(data);
    } catch (error) {
      console.error(error);
      alert('Error parsing job description. Make sure the backend server is running on port 8000.');
    } finally {
      setIsParsing(false);
    }
  };

  const handleRankCandidates = async () => {
    if (!jobProfile) {
      alert('Please parse a job description first!');
      return;
    }
    setIsRanking(true);
    setSelectedCandidate(null);
    try {
      // Scale weights to 0-1 values for backend
      const scaledWeights: Record<string, number> = {};
      Object.entries(weights).forEach(([key, val]) => {
        scaledWeights[key] = val / 100;
      });

      const response = await fetch(`${BACKEND_URL}/api/candidates/rank`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_profile: jobProfile,
          weights: scaledWeights,
          limit: 100
        })
      });
      if (!response.ok) throw new Error('Failed to rank candidates');
      const data = await response.json();
      setCandidates(data.candidates || []);
      
      // Fetch analytics
      fetchAnalytics();
    } catch (error) {
      console.error(error);
      alert('Error ranking candidates.');
    } finally {
      setIsRanking(false);
    }
  };

  const fetchAnalytics = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/analytics`);
      if (response.ok) {
        const data = await response.json();
        setAnalyticsData(data);
      }
    } catch (error) {
      console.error('Error fetching analytics:', error);
    }
  };

  const handleSelectCandidate = (cand: Candidate) => {
    setSelectedCandidate(cand);
    setDrawerTab('profile');
  };

  const fetchExplanation = async (cand: Candidate) => {
    if (explanationCache[cand.candidate_id] || !jobProfile) return;
    setIsExplaining(true);
    try {
      const response = await fetch(`${BACKEND_URL}/api/candidate/explain`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          candidate: cand,
          job_profile: jobProfile,
          rank: cand.rank,
          total: candidates.length || 100
        })
      });
      if (!response.ok) throw new Error('Failed to explain candidate');
      const data = await response.json();
      setExplanationCache(prev => ({ ...prev, [cand.candidate_id]: data }));
    } catch (error) {
      console.error(error);
    } finally {
      setIsExplaining(false);
    }
  };

  const fetchInterviewGuide = async (cand: Candidate) => {
    if (interviewCache[cand.candidate_id] || !jobProfile) return;
    setIsGeneratingInterview(true);
    try {
      // Find missing skills
      const candSkills = new Set(cand.skills.map(s => s.name.toLowerCase()));
      const missing = jobProfile.skills.filter(s => !candSkills.has(s.toLowerCase()));

      const response = await fetch(`${BACKEND_URL}/api/candidate/interview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          candidate: cand,
          job_profile: jobProfile,
          missing_skills: missing
        })
      });
      if (!response.ok) throw new Error('Failed to generate interview guide');
      const data = await response.json();
      setInterviewCache(prev => ({ ...prev, [cand.candidate_id]: data }));
    } catch (error) {
      console.error(error);
    } finally {
      setIsGeneratingInterview(false);
    }
  };

  useEffect(() => {
    if (selectedCandidate) {
      if (drawerTab === 'explanation') {
        fetchExplanation(selectedCandidate);
      } else if (drawerTab === 'interview') {
        fetchInterviewGuide(selectedCandidate);
      }
    }
  }, [selectedCandidate, drawerTab]);

  const handleSendChat = async () => {
    if (!chatInput.trim()) return;
    const userMsg = chatInput;
    setChatHistory(prev => [...prev, { sender: 'user', text: userMsg }]);
    setChatInput('');
    setIsChatting(true);

    try {
      const response = await fetch(`${BACKEND_URL}/api/copilot/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: userMsg })
      });
      if (!response.ok) throw new Error('Copilot error');
      const data: CopilotResponse = await response.json();
      setChatHistory(prev => [...prev, { 
        sender: 'copilot', 
        text: data.message, 
        highlightedIds: data.highlighted_candidate_ids 
      }]);
    } catch (error) {
      console.error(error);
      setChatHistory(prev => [...prev, { 
        sender: 'copilot', 
        text: 'Sorry, I encountered an error while processing your request. Please ensure the backend is running.' 
      }]);
    } finally {
      setIsChatting(false);
    }
  };

  const handleWeightChange = (key: keyof typeof weights, value: number) => {
    setWeights(prev => ({ ...prev, [key]: value }));
  };

  // Render Helpers
  const renderDifficultyBadge = (difficulty: string) => {
    const diff = difficulty.toLowerCase();
    let cls = 'badge-notice-fast';
    if (diff === 'hard') cls = 'badge-notice-slow';
    if (diff === 'medium') cls = 'badge-stuffer';
    return <span className={`badge ${cls}`}>{difficulty}</span>;
  };

  const renderRecommendationBadge = (rec: string) => {
    const r = rec.toLowerCase();
    if (r.includes('strong')) {
      return <span className="recommend-tag recommend-strong">Strong Recommend</span>;
    } else if (r.includes('pass')) {
      return <span className="recommend-tag recommend-pass">Pass</span>;
    } else {
      return <span className="recommend-tag recommend-normal">Recommend</span>;
    }
  };

  // Chart preparation
  const getExperienceChartData = () => {
    if (!analyticsData) return [];
    return Object.entries(analyticsData.experience_dist).map(([key, val]) => ({
      name: key,
      candidates: val
    }));
  };

  const getLocationChartData = () => {
    if (!analyticsData) return [];
    return Object.entries(analyticsData.location_dist).map(([key, val]) => ({
      name: key,
      candidates: val
    }));
  };

  const getSkillsChartData = () => {
    if (!analyticsData) return [];
    return Object.entries(analyticsData.top_skills).map(([key, val]) => ({
      name: key,
      count: val
    }));
  };

  const COLORS = ['#a855f7', '#06b6d4', '#ec4899', '#f97316', '#10b981', '#f59e0b'];

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <div className="header-logo">
          <div className="logo-icon">
            <Cpu size={18} color="#fff" />
          </div>
          <span className="logo-text">TalentMind AI</span>
        </div>
        <div className="header-meta">
          <div className="status-indicator">
            <span className="status-dot"></span>
            <span>Local Node Online</span>
          </div>
        </div>
      </header>

      {/* Main Grid */}
      <div className="dashboard-grid">
        {/* Left Control Sidebar */}
        <aside className="sidebar">
          {/* JD Input */}
          <div className="text-area-container">
            <h3 className="section-title">
              <Briefcase size={14} />
              <span>Job Description</span>
            </h3>
            <textarea
              className="jd-textarea"
              placeholder="Paste Job Description here..."
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
            />
            <button
              className="btn btn-primary"
              onClick={handleParseJD}
              disabled={isParsing || !jdText.trim()}
            >
              {isParsing ? (
                <>
                  <div className="loader" style={{ width: '14px', height: '14px', borderWidth: '2px' }}></div>
                  <span>Parsing JD...</span>
                </>
              ) : (
                <>
                  <Zap size={14} />
                  <span>Parse Job Description</span>
                </>
              )}
            </button>
          </div>

          {/* Job Details Chips */}
          {jobProfile && (
            <div style={{ textAlign: 'left' }}>
              <h4 className="section-title">Parsed Job Profile</h4>
              <p style={{ fontSize: '13px', fontWeight: 600, color: 'var(--primary)', marginBottom: '8px' }}>
                {jobProfile.role} ({jobProfile.experience})
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', maxHeight: '110px', overflowY: 'auto', padding: '6px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg-panel)' }}>
                {jobProfile.skills.map((s, i) => (
                  <span key={i} className="skill-chip match" style={{ fontSize: '10px' }}>{s}</span>
                ))}
              </div>
            </div>
          )}

          {/* Weights Tuning Sliders */}
          <div className="slider-group">
            <h3 className="section-title">
              <Sliders size={14} />
              <span>Ranking Weights</span>
            </h3>

            <div className="slider-item">
              <div className="slider-label">
                <span>Semantic Relevance</span>
                <span>{weights.WEIGHT_SEMANTIC_SIMILARITY}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_SEMANTIC_SIMILARITY}
                onChange={(e) => handleWeightChange('WEIGHT_SEMANTIC_SIMILARITY', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Skill Match</span>
                <span>{weights.WEIGHT_SKILL_MATCH}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_SKILL_MATCH}
                onChange={(e) => handleWeightChange('WEIGHT_SKILL_MATCH', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Project Relevance</span>
                <span>{weights.WEIGHT_PROJECT_RELEVANCE}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_PROJECT_RELEVANCE}
                onChange={(e) => handleWeightChange('WEIGHT_PROJECT_RELEVANCE', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Experience Duration</span>
                <span>{weights.WEIGHT_EXPERIENCE}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_EXPERIENCE}
                onChange={(e) => handleWeightChange('WEIGHT_EXPERIENCE', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Career Growth Trend</span>
                <span>{weights.WEIGHT_CAREER_GROWTH}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_CAREER_GROWTH}
                onChange={(e) => handleWeightChange('WEIGHT_CAREER_GROWTH', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Skill Freshness</span>
                <span>{weights.WEIGHT_SKILL_FRESHNESS}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_SKILL_FRESHNESS}
                onChange={(e) => handleWeightChange('WEIGHT_SKILL_FRESHNESS', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Skill Transferability</span>
                <span>{weights.WEIGHT_TRANSFERABILITY}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_TRANSFERABILITY}
                onChange={(e) => handleWeightChange('WEIGHT_TRANSFERABILITY', parseInt(e.target.value))}
              />
            </div>

            <div className="slider-item">
              <div className="slider-label">
                <span>Education Match</span>
                <span>{weights.WEIGHT_EDUCATION}%</span>
              </div>
              <input
                type="range"
                className="slider-input"
                min="0"
                max="100"
                value={weights.WEIGHT_EDUCATION}
                onChange={(e) => handleWeightChange('WEIGHT_EDUCATION', parseInt(e.target.value))}
              />
            </div>

            <button
              className="btn btn-primary"
              style={{ marginTop: '10px' }}
              onClick={handleRankCandidates}
              disabled={isRanking || !jobProfile}
            >
              {isRanking ? (
                <>
                  <div className="loader" style={{ width: '14px', height: '14px', borderWidth: '2px' }}></div>
                  <span>Ranking Candidates...</span>
                </>
              ) : (
                <>
                  <TrendingUp size={14} />
                  <span>Rank Candidates</span>
                </>
              )}
            </button>
          </div>
        </aside>

        {/* Center Main Dashboard area */}
        <main className="main-content">
          {/* Tabs bar */}
          <div className="tabs-bar">
            <div className="tabs-list">
              <button
                className={`tab-btn ${activeTab === 'candidates' ? 'active' : ''}`}
                onClick={() => setActiveTab('candidates')}
              >
                Ranked Candidates
              </button>
              <button
                className={`tab-btn ${activeTab === 'analytics' ? 'active' : ''}`}
                onClick={() => setActiveTab('analytics')}
                disabled={candidates.length === 0}
              >
                Pool Analytics
              </button>
              <button
                className={`tab-btn ${activeTab === 'copilot' ? 'active' : ''}`}
                onClick={() => setActiveTab('copilot')}
              >
                Recruiter Copilot
              </button>
            </div>
            
            {candidates.length > 0 && (
              <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                Showing top {candidates.length} candidate profiles
              </div>
            )}
          </div>

          {/* Active Tab Panel */}
          <div className="tab-panel">
            {activeTab === 'candidates' && (
              <div className="candidate-pane-layout">
                {/* Scrollable list */}
                <div className="candidates-list-scroll">
                  {candidates.length === 0 ? (
                    <div className="full-pane-empty">
                      <div className="glow-icon">
                        <Search size={28} />
                      </div>
                      <h3>No Candidates Ranked Yet</h3>
                      <p style={{ maxWidth: '300px' }}>
                        Parse a job description on the left pane and execute "Rank Candidates" to query the AI recruitment database.
                      </p>
                    </div>
                  ) : (
                    candidates.map((cand) => (
                      <div
                        key={cand.candidate_id}
                        className={`candidate-card ${selectedCandidate?.candidate_id === cand.candidate_id ? 'selected' : ''}`}
                        onClick={() => handleSelectCandidate(cand)}
                      >
                        <div className="card-header">
                          <div className="card-title-area">
                            <div className="card-name-rank">
                              <span className={`rank-badge ${cand.rank <= 3 ? 'top-3' : ''}`}>
                                #{cand.rank}
                              </span>
                              <span className="cand-name">{cand.profile.anonymized_name}</span>
                            </div>
                            <span className="cand-headline">{cand.profile.headline}</span>
                          </div>
                          
                          <div className="card-score-area">
                            <span className="score-value">{cand.overall_score}%</span>
                            <span className="score-label">Match Match</span>
                          </div>
                        </div>

                        {/* Summary */}
                        <div className="card-summary">{cand.profile.summary}</div>

                        {/* Skills chips */}
                        <div className="card-skills">
                          {cand.skills.slice(0, 6).map((sk, index) => {
                            const isJdSkill = jobProfile?.skills.some(js => js.toLowerCase() === sk.name.toLowerCase());
                            return (
                              <span key={index} className={`skill-chip ${isJdSkill ? 'match' : ''}`}>
                                {sk.name}
                              </span>
                            );
                          })}
                          {cand.skills.length > 6 && (
                            <span className="skill-chip">+{cand.skills.length - 6} more</span>
                          )}
                        </div>

                        {/* Signals badging */}
                        <div className="signals-row">
                          {cand.redrob_signals.open_to_work_flag && (
                            <span className="badge badge-otw">
                              <UserCheck size={10} /> Open to Work
                            </span>
                          )}
                          <span className={`badge ${cand.redrob_signals.notice_period_days <= 30 ? 'badge-notice-fast' : 'badge-notice-slow'}`}>
                            <Clock size={10} /> {cand.redrob_signals.notice_period_days}d Notice
                          </span>
                          {cand.is_stuffer && (
                            <span className="badge badge-stuffer">
                              <ShieldAlert size={10} /> Profile Anomaly / Stuffer
                            </span>
                          )}
                          <span className="badge badge-exp">
                            {cand.profile.years_of_experience.toFixed(1)} yrs exp
                          </span>
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {/* Candidate detailed side drawer */}
                <div className="detail-drawer">
                  {selectedCandidate ? (
                    <>
                      <div className="drawer-header">
                        <div className="drawer-header-top">
                          <div className="drawer-title-area" style={{ textAlign: 'left' }}>
                            <div className="drawer-name">{selectedCandidate.profile.anonymized_name}</div>
                            <div className="cand-headline">{selectedCandidate.profile.headline}</div>
                          </div>
                          <div className="card-score-area">
                            <span className="score-value">{selectedCandidate.overall_score}%</span>
                            <span className="score-label">Composite Match</span>
                          </div>
                        </div>

                        <div className="signals-row" style={{ marginTop: '8px' }}>
                          <span className="badge badge-exp">
                            <MapPin size={10} /> {selectedCandidate.profile.location}
                          </span>
                          <span className="badge badge-exp">
                            <Calendar size={10} /> Response Rate: {Math.round(selectedCandidate.redrob_signals.recruiter_response_rate * 100)}%
                          </span>
                        </div>

                        {/* Drawer tabs */}
                        <div className="drawer-tabs">
                          <button
                            className={`drawer-tab-btn ${drawerTab === 'profile' ? 'active' : ''}`}
                            onClick={() => setDrawerTab('profile')}
                          >
                            Profile Resume
                          </button>
                          <button
                            className={`drawer-tab-btn ${drawerTab === 'explanation' ? 'active' : ''}`}
                            onClick={() => setDrawerTab('explanation')}
                          >
                            AI Explanation
                          </button>
                          <button
                            className={`drawer-tab-btn ${drawerTab === 'interview' ? 'active' : ''}`}
                            onClick={() => setDrawerTab('interview')}
                          >
                            Interview Guide
                          </button>
                        </div>
                      </div>

                      <div className="drawer-body">
                        {drawerTab === 'profile' && (
                          <>
                            {/* Summary */}
                            <div style={{ textAlign: 'left' }}>
                              <h4 className="section-subtitle">Professional Summary</h4>
                              <p style={{ fontSize: '13px' }}>{selectedCandidate.profile.summary}</p>
                            </div>

                            {/* Career History */}
                            <div style={{ textAlign: 'left' }}>
                              <h4 className="section-subtitle">Career History</h4>
                              <div className="timeline">
                                {selectedCandidate.career_history.map((job, idx) => (
                                  <div key={idx} className="timeline-item">
                                    <div className="timeline-title">{job.title}</div>
                                    <div className="timeline-subtitle">
                                      {job.company} | {job.start_date} to {job.end_date || 'Present'} ({job.duration_months} mos)
                                    </div>
                                    <div className="timeline-desc">{job.description}</div>
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Education & Certs */}
                            <div style={{ textAlign: 'left' }}>
                              <h4 className="section-subtitle">Education & Certifications</h4>
                              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginBottom: '16px' }}>
                                {selectedCandidate.education.map((edu, idx) => (
                                  <div key={idx} style={{ display: 'flex', gap: '8px', alignItems: 'center', fontSize: '12px' }}>
                                    <GraduationCap size={14} color="var(--secondary)" />
                                    <span>
                                      <strong>{edu.degree}</strong> in {edu.field_of_study} — {edu.institution}{' '}
                                      {edu.tier === 'tier_1' && <span className="badge badge-otw" style={{ fontSize: '9px', padding: '1px 5px' }}>Tier 1 School</span>}
                                    </span>
                                  </div>
                                ))}
                              </div>
                              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                                {selectedCandidate.certifications.map((cert, idx) => (
                                  <div key={idx} style={{ display: 'flex', gap: '8px', alignItems: 'center', fontSize: '12px' }}>
                                    <Award size={14} color="var(--primary)" />
                                    <span>{cert.name} ({cert.issuer} — {cert.date})</span>
                                  </div>
                                ))}
                              </div>
                            </div>

                            {/* Signals Dashboard */}
                            <div style={{ textAlign: 'left' }}>
                              <h4 className="section-subtitle">Platform Signals</h4>
                              <div className="signals-grid">
                                <div className="signal-tile">
                                  <span className="signal-tile-label">Salary Expectation</span>
                                  <span className="signal-tile-value">
                                    {selectedCandidate.redrob_signals.expected_salary_range_inr_lpa ? (
                                      `${selectedCandidate.redrob_signals.expected_salary_range_inr_lpa.min} - ${selectedCandidate.redrob_signals.expected_salary_range_inr_lpa.max} LPA`
                                    ) : (
                                      'Not Specified'
                                    )}
                                  </span>
                                </div>
                                <div className="signal-tile">
                                  <span className="signal-tile-label">GitHub Activity</span>
                                  <span className="signal-tile-value">{selectedCandidate.redrob_signals.github_activity_score}/100</span>
                                </div>
                                <div className="signal-tile">
                                  <span className="signal-tile-label">Last Active</span>
                                  <span className="signal-tile-value">{selectedCandidate.redrob_signals.last_active_date}</span>
                                </div>
                                <div className="signal-tile">
                                  <span className="signal-tile-label">Connections</span>
                                  <span className="signal-tile-value">{selectedCandidate.redrob_signals.connection_count}</span>
                                </div>
                              </div>
                            </div>
                          </>
                        )}

                        {drawerTab === 'explanation' && (
                          <>
                            {isExplaining ? (
                              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '12px' }}>
                                <div className="loader"></div>
                                <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>Generating AI Explanation...</span>
                              </div>
                            ) : explanationCache[selectedCandidate.candidate_id] ? (
                              (() => {
                                const exp = explanationCache[selectedCandidate.candidate_id];
                                return (
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
                                    <div className="explanation-score-gauge">
                                      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', textAlign: 'left' }}>
                                        <span style={{ fontSize: '11px', textTransform: 'uppercase', color: 'var(--text-muted)' }}>Confidence Score</span>
                                        <span style={{ fontFamily: 'var(--font-display)', fontSize: '24px', fontWeight: 800, color: 'var(--secondary)' }}>
                                          {exp.confidence_score}/100
                                        </span>
                                      </div>
                                      {renderRecommendationBadge(exp.hiring_recommendation)}
                                    </div>

                                    {/* Why Ranked Here */}
                                    <div style={{ textAlign: 'left' }}>
                                      <h4 className="section-subtitle">Rank Justification</h4>
                                      <p style={{ fontSize: '13px', color: 'var(--text-primary)', backgroundColor: 'var(--bg-panel)', padding: '12px', borderRadius: 'var(--radius-md)', borderLeft: '3px solid var(--primary)' }}>
                                        {exp.why_ranked_here}
                                      </p>
                                    </div>

                                    {/* Why Not Higher */}
                                    {exp.why_not_higher && (
                                      <div style={{ textAlign: 'left' }}>
                                        <h4 className="section-subtitle">Hiring Concerns / Gaps</h4>
                                        <p style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
                                          {exp.why_not_higher}
                                        </p>
                                      </div>
                                    )}

                                    {/* Strengths */}
                                    <div style={{ textAlign: 'left' }}>
                                      <h4 className="section-subtitle">Key Strengths</h4>
                                      <div className="exp-list">
                                        {exp.strengths.map((str, idx) => (
                                          <div key={idx} className="exp-list-item strength">
                                            <CheckCircle2 size={13} color="var(--success)" />
                                            <span>{str}</span>
                                          </div>
                                        ))}
                                      </div>
                                    </div>

                                    {/* Weaknesses */}
                                    {exp.weaknesses.length > 0 && (
                                      <div style={{ textAlign: 'left' }}>
                                        <h4 className="section-subtitle">Areas to Evaluate</h4>
                                        <div className="exp-list">
                                          {exp.weaknesses.map((wk, idx) => (
                                            <div key={idx} className="exp-list-item weakness">
                                              <AlertTriangle size={13} color="var(--warning)" />
                                              <span>{wk}</span>
                                            </div>
                                          ))}
                                        </div>
                                      </div>
                                    )}

                                    {/* Learning pathway */}
                                    {exp.learning_recommendations && exp.learning_recommendations.length > 0 && (
                                      <div style={{ textAlign: 'left' }}>
                                        <h4 className="section-subtitle">Recommended Development</h4>
                                        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                                          {exp.learning_recommendations.map((path, idx) => (
                                            <div key={idx} style={{ fontSize: '12px', display: 'flex', gap: '6px', alignItems: 'center' }}>
                                              <ChevronRight size={12} color="var(--secondary)" />
                                              <span>{path}</span>
                                            </div>
                                          ))}
                                        </div>
                                      </div>
                                    )}
                                  </div>
                                );
                              })()
                            ) : (
                              <div className="full-pane-empty" style={{ height: 'auto' }}>
                                <AlertTriangle size={24} />
                                <p>Failed to generate explanation. Check backend keys or server connection.</p>
                              </div>
                            )}
                          </>
                        )}

                        {drawerTab === 'interview' && (
                          <>
                            {isGeneratingInterview ? (
                              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: '12px' }}>
                                <div className="loader"></div>
                                <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>Generating Interview Guide...</span>
                              </div>
                            ) : interviewCache[selectedCandidate.candidate_id] ? (
                              (() => {
                                const guide = interviewCache[selectedCandidate.candidate_id];
                                return (
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                                    <p style={{ fontSize: '12px', color: 'var(--text-muted)', textAlign: 'left', marginBottom: '8px' }}>
                                      Custom guide compiled based on JD requirements and missing credentials:
                                    </p>
                                    {guide.questions.map((q, idx) => (
                                      <div key={idx} className="q-card">
                                        <div className="q-meta">
                                          <span>{q.category}</span>
                                          {renderDifficultyBadge(q.difficulty)}
                                        </div>
                                        <div className="q-text">Q{idx + 1}: {q.question}</div>
                                        <div className="q-answer-guide">
                                          <strong>Ideal Answer Outline:</strong> {q.sample_answer}
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                );
                              })()
                            ) : (
                              <div className="full-pane-empty" style={{ height: 'auto' }}>
                                <AlertTriangle size={24} />
                                <p>Failed to generate interview questions. Check backend connection.</p>
                              </div>
                            )}
                          </>
                        )}
                      </div>
                    </>
                  ) : (
                    <div className="full-pane-empty">
                      <div className="glow-icon">
                        <User size={28} />
                      </div>
                      <h3>No Candidate Selected</h3>
                      <p style={{ maxWidth: '280px' }}>
                        Click on any candidate card in the center list to load their full profile, resume timeline, and AI agent extensions.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {activeTab === 'analytics' && analyticsData && (
              <div className="analytics-scroll">
                {/* Stats row */}
                <div className="analytics-stats-grid">
                  <div className="stat-card">
                    <span className="stat-value">{analyticsData.total_candidates}</span>
                    <span className="stat-label">Total Pool Size</span>
                  </div>
                  <div className="stat-card">
                    <span className="stat-value">{analyticsData.avg_score}%</span>
                    <span className="stat-label">Average Match Score</span>
                  </div>
                  <div className="stat-card">
                    <span className="stat-value">{analyticsData.salary_min_avg} LPA</span>
                    <span className="stat-label">Average Min Salary</span>
                  </div>
                  <div className="stat-card">
                    <span className="stat-value">{analyticsData.response_rate_avg}%</span>
                    <span className="stat-label">Recruiter Response Rate</span>
                  </div>
                </div>

                {/* Charts Area */}
                <div className="analytics-charts-grid">
                  {/* Experience Chart */}
                  <div className="chart-card">
                    <h4 style={{ textAlign: 'left', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Calendar size={14} color="var(--primary)" />
                      <span>Experience Distribution</span>
                    </h4>
                    <div className="chart-container">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={getExperienceChartData()}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                          <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={11} />
                          <YAxis stroke="var(--text-secondary)" fontSize={11} />
                          <Tooltip 
                            contentStyle={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border)' }}
                            labelStyle={{ color: 'var(--text-primary)' }}
                          />
                          <Bar dataKey="candidates" fill="var(--primary)" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  {/* Location Chart */}
                  <div className="chart-card">
                    <h4 style={{ textAlign: 'left', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <MapPin size={14} color="var(--secondary)" />
                      <span>Geographic Split</span>
                    </h4>
                    <div className="chart-container">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={getLocationChartData()} layout="vertical">
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                          <XAxis type="number" stroke="var(--text-secondary)" fontSize={11} />
                          <YAxis dataKey="name" type="category" stroke="var(--text-secondary)" fontSize={11} width={80} />
                          <Tooltip 
                            contentStyle={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border)' }}
                          />
                          <Bar dataKey="candidates" fill="var(--secondary)" radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  {/* Skills Chart */}
                  <div className="chart-card" style={{ gridColumn: 'span 2' }}>
                    <h4 style={{ textAlign: 'left', display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Code size={14} color="var(--accent-pink)" />
                      <span>Top 8 Technical Competencies</span>
                    </h4>
                    <div className="chart-container">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={getSkillsChartData()}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                          <XAxis dataKey="name" stroke="var(--text-secondary)" fontSize={11} />
                          <YAxis stroke="var(--text-secondary)" fontSize={11} />
                          <Tooltip 
                            contentStyle={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border)' }}
                          />
                          <Bar dataKey="count" fill="var(--primary)" radius={[4, 4, 0, 0]}>
                            {getSkillsChartData().map((_, index) => (
                              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'copilot' && (
              <div className="copilot-panel">
                {/* Chat History */}
                <div className="chat-history">
                  {chatHistory.map((msg, idx) => (
                    <div key={idx} className={`chat-bubble ${msg.sender}`}>
                      <div>{msg.text}</div>
                      {msg.highlightedIds && msg.highlightedIds.length > 0 && (
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '8px' }}>
                          {msg.highlightedIds.map(id => {
                            // Find candidate
                            const candObj = candidates.find(c => c.candidate_id === id);
                            const name = candObj ? candObj.profile.anonymized_name : id;
                            return (
                              <button
                                key={id}
                                className="candidate-link-btn"
                                onClick={() => {
                                  if (candObj) {
                                    handleSelectCandidate(candObj);
                                    setActiveTab('candidates');
                                  }
                                }}
                              >
                                <User size={10} />
                                <span>{name} (Rank #{candObj ? candObj.rank : '?'})</span>
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  ))}
                  {isChatting && (
                    <div className="chat-bubble copilot" style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <div className="loader" style={{ width: '12px', height: '12px', borderWidth: '2px' }}></div>
                      <span>Copilot is typing...</span>
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>

                {/* Input bottom bar */}
                <div className="chat-input-bar">
                  <input
                    type="text"
                    className="chat-input"
                    placeholder="Ask Copilot (e.g. 'Show me candidates with FAISS expertise' or 'Find Noida candidates')..."
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleSendChat()}
                    disabled={isChatting}
                  />
                  <button
                    className="btn btn-primary"
                    style={{ padding: '10px 16px' }}
                    onClick={handleSendChat}
                    disabled={isChatting || !chatInput.trim()}
                  >
                    <Send size={14} />
                  </button>
                </div>
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
