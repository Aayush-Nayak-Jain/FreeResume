"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  Briefcase,
  FileText,
  Sliders,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  Clock,
  Layers,
  Award,
  BookOpen,
  Cpu,
  Save,
  Trash2,
  ArrowRight,
  RefreshCw,
  Eye,
  ShieldCheck,
  TrendingUp,
  Percent,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  deleteEvaluation,
  evaluateResume,
  getEvaluation,
  listEvaluations,
  listJobDescriptions,
} from "../../lib/api";
import {
  EvaluationResponse,
  EvaluationSummaryResponse,
  JobDescriptionSummaryResponse,
  WeightsConfig,
} from "../../types";

const SAMPLE_RESUME_PRESET = `Alex Morgan
Email: alex.morgan@example.com | Phone: +1-555-0192 | San Francisco, CA
LinkedIn: linkedin.com/in/alexmorgan | GitHub: github.com/alexmorgan

PROFESSIONAL SUMMARY
Senior Backend Engineer with 5+ years of experience designing and deploying distributed microservices, RESTful APIs, and cloud infrastructure using Python, FastAPI, and PostgreSQL.

WORK EXPERIENCE
Senior Backend Engineer | CloudScale Systems | 2021 - Present
• Architected and deployed high-throughput REST APIs using Python and FastAPI, serving 12M+ daily active requests with 99.98% uptime.
• Optimized PostgreSQL database queries and connection pools, reducing p99 API response latency by 38%.
• Containerized backend services using Docker and orchestrated multi-region Kubernetes clusters on AWS.
• Automated CI/CD deployment pipelines using GitHub Actions, decreasing build and test deployment cycles by 45%.

Backend Developer | DataCore Software | 2019 - 2021
• Developed asynchronous microservices with Python, Redis, and Celery for real-time data streaming.
• Integrated Redis caching layers, improving data retrieval speeds by 50% for 3M+ active accounts.
• Collaborated in an Agile Scrum team to deliver quarterly feature releases ahead of schedule.

EDUCATION
Bachelor of Science in Computer Science | University of California, Berkeley | 2015 - 2019

TECHNICAL SKILLS
• Languages: Python, SQL, TypeScript, Bash
• Frameworks: FastAPI, Django, Flask, Express
• Databases & Cloud: PostgreSQL, Redis, Docker, Kubernetes, AWS, Git
• Practices: CI/CD, Microservices, REST APIs, Test-Driven Development (TDD)

PROJECTS
TaskFlow - Distributed Asynchronous Job Queue (2023)
• Built an open-source task orchestrator using Python, FastAPI, and Redis, scaling to 20,000 tasks/second.`;

const SAMPLE_JD_PRESET = `Senior Backend Engineer (Python / FastAPI)
Company: CloudScale Systems
Location: Remote / San Francisco

About the Role:
We are seeking a Senior Backend Engineer to architect high-throughput microservices, scalable database solutions, and cloud integrations.

Required Qualifications:
• 4+ years of professional backend software development experience in Python.
• Strong hands-on experience building REST APIs with FastAPI, Django, or Flask.
• Production experience with PostgreSQL, Redis caching, and SQL query optimization.
• Solid background with Docker, Kubernetes, and AWS cloud environments.
• Bachelor's degree in Computer Science or equivalent technical field.

Preferred Qualifications:
• Experience with pgvector or vector embeddings for search.
• Familiarity with CI/CD pipelines (GitHub Actions) and Microservices architecture.
• Strong communication and technical mentorship skills.`;

export default function EvaluationPage() {
  const { user, token, openAuthModal } = useAuth();

  // Inputs state
  const [resumeText, setResumeText] = useState(SAMPLE_RESUME_PRESET);
  const [jdText, setJdText] = useState(SAMPLE_JD_PRESET);
  const [saveEvaluationRecord, setSaveEvaluationRecord] = useState(true);

  // Weights configuration
  const [showWeightsDrawer, setShowWeightsDrawer] = useState(false);
  const [weights, setWeights] = useState<WeightsConfig>({
    skills: 0.40,
    experience: 0.20,
    projects: 0.15,
    education: 0.10,
    semantic_similarity: 0.10,
    certifications: 0.05,
  });

  // Evaluation execution state
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationResult, setEvaluationResult] = useState<EvaluationResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // History state
  const [historyList, setHistoryList] = useState<EvaluationSummaryResponse[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);

  // Active sub-view tab
  const [activeTab, setActiveTab] = useState<"overview" | "skill_gap" | "evidence" | "heatmap">("overview");

  // Load history if authenticated
  const loadHistory = useCallback(async () => {
    if (!token) return;
    setIsLoadingHistory(true);
    const res = await listEvaluations(token);
    if (res.success && res.data) {
      setHistoryList(res.data);
    }
    setIsLoadingHistory(false);
  }, [token]);

  useEffect(() => {
    if (token) {
      loadHistory();
    }
  }, [token, loadHistory]);

  // Run evaluation
  const handleRunEvaluation = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }

    if (resumeText.trim().length < 50) {
      setErrorMessage("Please provide a more detailed resume text (at least 50 characters).");
      return;
    }
    if (jdText.trim().length < 20) {
      setErrorMessage("Please provide target Job Description text (at least 20 characters).");
      return;
    }

    setErrorMessage(null);
    setIsEvaluating(true);

    const payload = {
      raw_resume_text: resumeText,
      raw_jd_text: jdText,
      weights_config: weights,
      save_evaluation: saveEvaluationRecord,
    };

    const res = await evaluateResume(payload, token);
    setIsEvaluating(false);

    if (res.success && res.data) {
      setEvaluationResult(res.data);
      if (saveEvaluationRecord) {
        loadHistory();
      }
    } else {
      setErrorMessage(res.error || "Evaluation failed. Please verify AI availability.");
    }
  };

  // Load single historical evaluation
  const handleSelectHistoryItem = async (id: string) => {
    if (!token) return;
    setIsEvaluating(true);
    const res = await getEvaluation(id, token);
    setIsEvaluating(false);
    if (res.success && res.data) {
      setEvaluationResult(res.data);
    }
  };

  // Delete historical evaluation
  const handleDeleteHistoryItem = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!token) return;
    const res = await deleteEvaluation(id, token);
    if (res.success) {
      setHistoryList((prev) => prev.filter((item) => item.id !== id));
      if (evaluationResult?.id === id) {
        setEvaluationResult(null);
      }
    }
  };

  // Helper score color
  const getScoreColor = (score: number) => {
    if (score >= 80) return "text-emerald-600 dark:text-emerald-400 border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30";
    if (score >= 60) return "text-amber-600 dark:text-amber-400 border-amber-500 bg-amber-50 dark:bg-amber-950/30";
    return "text-rose-600 dark:text-rose-400 border-rose-500 bg-rose-50 dark:bg-rose-950/30";
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto space-y-8">
        
        {/* Header Section */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-6">
          <div>
            <div className="flex items-center space-x-2 text-emerald-600 dark:text-emerald-400 font-semibold text-xs tracking-wider uppercase">
              <Sparkles className="w-4 h-4" />
              <span>Phase 5 • AI Evaluation Engine</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-1">
              Resume-to-Job Compatibility Intelligence
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 max-w-2xl">
              Combines exact lexical matching, embedding-based semantic similarity, evidence strength auditing,
              and ethical recruiter attention heatmap estimation.
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <button
              onClick={() => setShowWeightsDrawer(!showWeightsDrawer)}
              className="inline-flex items-center space-x-2 px-3 py-2 rounded-xl text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <Sliders className="w-4 h-4 text-slate-500" />
              <span>Scoring Weights (40/20/15/10/10/5)</span>
              {showWeightsDrawer ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
          </div>
        </div>

        {/* Weights Drawer */}
        {showWeightsDrawer && (
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4 animate-in fade-in duration-200">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="font-semibold text-sm">Configurable Scoring Weights (Section 5.3)</h4>
                <p className="text-xs text-slate-500">Tune the relative importance of resume dimensions for evaluation.</p>
              </div>
              <button
                onClick={() =>
                  setWeights({
                    skills: 0.40,
                    experience: 0.20,
                    projects: 0.15,
                    education: 0.10,
                    semantic_similarity: 0.10,
                    certifications: 0.05,
                  })
                }
                className="text-xs text-emerald-600 hover:underline"
              >
                Reset to Standard Defaults
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Skills ({Math.round(weights.skills * 100)}%)</span>
                <input
                  type="range"
                  min="0.1"
                  max="0.7"
                  step="0.05"
                  value={weights.skills}
                  onChange={(e) => setWeights({ ...weights, skills: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Experience ({Math.round(weights.experience * 100)}%)</span>
                <input
                  type="range"
                  min="0.05"
                  max="0.5"
                  step="0.05"
                  value={weights.experience}
                  onChange={(e) => setWeights({ ...weights, experience: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Projects ({Math.round(weights.projects * 100)}%)</span>
                <input
                  type="range"
                  min="0.05"
                  max="0.4"
                  step="0.05"
                  value={weights.projects}
                  onChange={(e) => setWeights({ ...weights, projects: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Education ({Math.round(weights.education * 100)}%)</span>
                <input
                  type="range"
                  min="0.0"
                  max="0.3"
                  step="0.05"
                  value={weights.education}
                  onChange={(e) => setWeights({ ...weights, education: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Semantic Sim ({Math.round(weights.semantic_similarity * 100)}%)</span>
                <input
                  type="range"
                  min="0.05"
                  max="0.3"
                  step="0.05"
                  value={weights.semantic_similarity}
                  onChange={(e) => setWeights({ ...weights, semantic_similarity: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <span className="font-medium text-slate-700 dark:text-slate-300">Certs ({Math.round(weights.certifications * 100)}%)</span>
                <input
                  type="range"
                  min="0.0"
                  max="0.2"
                  step="0.05"
                  value={weights.certifications}
                  onChange={(e) => setWeights({ ...weights, certifications: parseFloat(e.target.value) })}
                  className="w-full mt-2 accent-emerald-600"
                />
              </div>
            </div>
          </div>
        )}

        {/* Input Workstation */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Candidate Resume Input */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <FileText className="w-4 h-4 text-emerald-500" />
                <span className="font-bold text-sm">Candidate Resume Profile</span>
              </div>
              <button
                onClick={() => setResumeText(SAMPLE_RESUME_PRESET)}
                className="text-xs text-slate-500 hover:text-emerald-600 transition-colors"
              >
                Load Sample
              </button>
            </div>
            <textarea
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="Paste candidate resume text here..."
              rows={12}
              className="w-full p-3 rounded-xl text-xs font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500 resize-y"
            />
          </div>

          {/* Target Job Description Input */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Briefcase className="w-4 h-4 text-emerald-500" />
                <span className="font-bold text-sm">Target Job Description</span>
              </div>
              <button
                onClick={() => setJdText(SAMPLE_JD_PRESET)}
                className="text-xs text-slate-500 hover:text-emerald-600 transition-colors"
              >
                Load Sample
              </button>
            </div>
            <textarea
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              placeholder="Paste target job description text here..."
              rows={12}
              className="w-full p-3 rounded-xl text-xs font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500 resize-y"
            />
          </div>
        </div>

        {/* Action Controls & Error Banner */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
          <label className="flex items-center space-x-2 text-xs font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={saveEvaluationRecord}
              onChange={(e) => setSaveEvaluationRecord(e.target.checked)}
              className="rounded border-slate-300 dark:border-slate-700 text-emerald-600 focus:ring-emerald-500"
            />
            <span>Persist evaluation report to history (user account required)</span>
          </label>

          <button
            onClick={handleRunEvaluation}
            disabled={isEvaluating}
            className="w-full sm:w-auto inline-flex items-center justify-center space-x-2 px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm shadow-md transition-all disabled:opacity-50"
          >
            {isEvaluating ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Evaluating Alignment...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                <span>Run AI Evaluation</span>
              </>
            )}
          </button>
        </div>

        {errorMessage && (
          <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 flex items-start space-x-3 text-rose-700 dark:text-rose-300 text-sm">
            <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">Evaluation Notice</div>
              <div>{errorMessage}</div>
            </div>
          </div>
        )}

        {/* Evaluation Output Section */}
        {evaluationResult && (
          <div className="space-y-6">
            
            {/* Top Score Banner */}
            <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="flex items-center space-x-6">
                {/* Score Ring */}
                <div className={`w-24 h-24 rounded-2xl border-2 flex flex-col items-center justify-center font-extrabold shadow-sm ${getScoreColor(evaluationResult.composite_score)}`}>
                  <span className="text-3xl leading-none">{Math.round(evaluationResult.composite_score)}%</span>
                  <span className="text-[10px] uppercase font-bold tracking-wider mt-1 opacity-80">Match</span>
                </div>

                <div>
                  <div className="flex items-center space-x-2">
                    <span className="text-xs px-2.5 py-0.5 rounded-full font-bold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                      {evaluationResult.composite_score >= 80
                        ? "Strong Match"
                        : evaluationResult.composite_score >= 60
                        ? "Moderate Fit"
                        : "Gap Identified"}
                    </span>
                    <span className="text-xs text-slate-500 font-mono">
                      Engine: {evaluationResult.llm_provider} ({evaluationResult.llm_model || "active"})
                    </span>
                  </div>
                  <h2 className="text-xl font-bold mt-1.5">Composite Resume-JD Intelligence Score</h2>
                  <p className="text-xs text-slate-500 max-w-xl mt-0.5">
                    Job match score calculated with verified skills, experience depth, quantified achievements, and semantic alignment.
                  </p>
                </div>
              </div>

              {/* Sub-Tabs Navigation */}
              <div className="flex flex-wrap items-center gap-1.5 p-1 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs">
                <button
                  onClick={() => setActiveTab("overview")}
                  className={`px-3 py-1.5 rounded-lg font-medium transition-all ${
                    activeTab === "overview" ? "bg-white dark:bg-slate-900 shadow-sm font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                  }`}
                >
                  Scores Breakdown
                </button>
                <button
                  onClick={() => setActiveTab("skill_gap")}
                  className={`px-3 py-1.5 rounded-lg font-medium transition-all ${
                    activeTab === "skill_gap" ? "bg-white dark:bg-slate-900 shadow-sm font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                  }`}
                >
                  Skill Gap ({evaluationResult.skill_gap_analysis.summary.strong_matches} / {evaluationResult.skill_gap_analysis.summary.total_jd_skills})
                </button>
                <button
                  onClick={() => setActiveTab("evidence")}
                  className={`px-3 py-1.5 rounded-lg font-medium transition-all ${
                    activeTab === "evidence" ? "bg-white dark:bg-slate-900 shadow-sm font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                  }`}
                >
                  Evidence Quality ({Math.round(evaluationResult.evidence_quality_analysis.overall_score)}%)
                </button>
                <button
                  onClick={() => setActiveTab("heatmap")}
                  className={`px-3 py-1.5 rounded-lg font-medium transition-all ${
                    activeTab === "heatmap" ? "bg-white dark:bg-slate-900 shadow-sm font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                  }`}
                >
                  Attention Heatmap
                </button>
              </div>
            </div>

            {/* Sub-Tab 1: Scores Overview */}
            {activeTab === "overview" && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Skills Score</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.skills_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Weight: {Math.round(evaluationResult.scores_breakdown.weights_applied.skills * 100)}%</span>
                  </div>

                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Experience</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.experience_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Weight: {Math.round(evaluationResult.scores_breakdown.weights_applied.experience * 100)}%</span>
                  </div>

                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Projects</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.projects_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Weight: {Math.round(evaluationResult.scores_breakdown.weights_applied.projects * 100)}%</span>
                  </div>

                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Education</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.education_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Weight: {Math.round(evaluationResult.scores_breakdown.weights_applied.education * 100)}%</span>
                  </div>

                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Semantic Sim</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.semantic_similarity_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Weight: {Math.round(evaluationResult.scores_breakdown.weights_applied.semantic_similarity * 100)}%</span>
                  </div>

                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Evidence Quality</span>
                    <div className="text-2xl font-black mt-1 text-slate-900 dark:text-white">
                      {Math.round(evaluationResult.scores_breakdown.evidence_quality_score)}%
                    </div>
                    <span className="text-[10px] text-slate-400">Proof Strength</span>
                  </div>
                </div>

                {/* Narrative Explanation Card */}
                <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
                  <div className="flex items-center space-x-2 text-sm font-bold">
                    <TrendingUp className="w-4 h-4 text-emerald-500" />
                    <span>AI Narrative Evaluation & Diagnostic Overview</span>
                  </div>
                  <div className="text-xs sm:text-sm text-slate-700 dark:text-slate-300 leading-relaxed whitespace-pre-line font-sans space-y-3">
                    {evaluationResult.explanation}
                  </div>
                </div>

                {/* Recommendations Card */}
                {evaluationResult.recommendations && evaluationResult.recommendations.length > 0 && (
                  <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
                    <div className="flex items-center space-x-2 text-sm font-bold text-slate-900 dark:text-white">
                      <ShieldCheck className="w-4 h-4 text-emerald-500" />
                      <span>Fact-Grounded Actionable Recommendations (AI Integrity Adherent)</span>
                    </div>
                    <ul className="space-y-2 text-xs sm:text-sm">
                      {evaluationResult.recommendations.map((rec, idx) => (
                        <li key={idx} className="flex items-start space-x-2.5 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                          <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0 mt-0.5" />
                          <span className="text-slate-700 dark:text-slate-300">{rec}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {/* Sub-Tab 2: Skill Gap Analysis */}
            {activeTab === "skill_gap" && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-xs text-slate-500">Required Skills Coverage</span>
                    <div className="text-xl font-bold mt-1 text-emerald-600 dark:text-emerald-400">
                      {evaluationResult.skill_gap_analysis.summary.required_coverage_pct}%
                    </div>
                  </div>
                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-xs text-slate-500">Strong Matches</span>
                    <div className="text-xl font-bold mt-1 text-emerald-600">
                      {evaluationResult.skill_gap_analysis.summary.strong_matches}
                    </div>
                  </div>
                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-xs text-slate-500">Partial Matches</span>
                    <div className="text-xl font-bold mt-1 text-amber-500">
                      {evaluationResult.skill_gap_analysis.summary.partial_matches}
                    </div>
                  </div>
                  <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
                    <span className="text-xs text-slate-500">Missing Competencies</span>
                    <div className="text-xl font-bold mt-1 text-rose-500">
                      {evaluationResult.skill_gap_analysis.summary.missing_skills}
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {evaluationResult.skill_gap_analysis.skills.map((item, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-2">
                          <span className="font-bold text-sm text-slate-900 dark:text-white">{item.name}</span>
                          <span className="text-[10px] px-2 py-0.5 rounded-full uppercase font-mono font-semibold bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                            {item.importance}
                          </span>
                        </div>
                        <span
                          className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold uppercase ${
                            item.match_status === "strong_match"
                              ? "bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
                              : item.match_status === "partial_match"
                              ? "bg-amber-100 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300"
                              : "bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300"
                          }`}
                        >
                          {item.match_status.replace("_", " ")}
                        </span>
                      </div>

                      {item.candidate_evidence && (
                        <div className="text-xs text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/40 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800">
                          <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-0.5">Verified Evidence:</span>
                          <span className="italic font-mono text-[11px]">&quot;{item.candidate_evidence}&quot;</span>
                        </div>
                      )}

                      {item.recommendation && (
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          {item.recommendation}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Sub-Tab 3: Evidence Quality */}
            {activeTab === "evidence" && (
              <div className="space-y-4">
                <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-4">
                  <div>
                    <h3 className="font-bold text-sm">Evidence Quality Analysis (Section 5.5)</h3>
                    <p className="text-xs text-slate-500 max-w-lg">
                      Evaluates whether listed skills are supported by actionable bullets and quantifiable impact metrics, rather than bare keywords.
                    </p>
                  </div>
                  <div className="flex items-center space-x-3 text-xs">
                    <span className="px-3 py-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-medium">
                      Strong: {evaluationResult.evidence_quality_analysis.strong_count}
                    </span>
                    <span className="px-3 py-1.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800 font-medium">
                      Better: {evaluationResult.evidence_quality_analysis.better_count}
                    </span>
                    <span className="px-3 py-1.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800 font-medium">
                      Weak: {evaluationResult.evidence_quality_analysis.weak_count}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {evaluationResult.evidence_quality_analysis.items.map((it, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-xs text-slate-900 dark:text-white">{it.skill_or_claim}</span>
                        <div className="flex items-center space-x-1.5">
                          {it.has_action_verb && (
                            <span className="text-[10px] px-2 py-0.5 rounded-md bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600 font-mono">
                              Action Verb
                            </span>
                          )}
                          {it.has_metrics && (
                            <span className="text-[10px] px-2 py-0.5 rounded-md bg-purple-50 dark:bg-purple-950/50 text-purple-600 font-mono">
                              Metric
                            </span>
                          )}
                          <span
                            className={`text-[10px] px-2.5 py-0.5 rounded-full font-bold uppercase ${
                              it.quality_level === "strong"
                                ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-600"
                                : it.quality_level === "better"
                                ? "bg-amber-100 dark:bg-amber-950 text-amber-600"
                                : "bg-rose-100 dark:bg-rose-950 text-rose-600"
                            }`}
                          >
                            {it.quality_level}
                          </span>
                        </div>
                      </div>

                      {it.context_found && (
                        <p className="text-[11px] text-slate-600 dark:text-slate-400 bg-slate-50 dark:bg-slate-800/40 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 font-mono">
                          {it.context_found}
                        </p>
                      )}

                      <p className="text-xs text-slate-500">
                        <span className="font-semibold text-slate-700 dark:text-slate-300">Suggestion: </span>
                        {it.suggestion}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Sub-Tab 4: Heatmap */}
            {activeTab === "heatmap" && (
              <div className="space-y-4">
                <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/40 flex items-start space-x-3 text-amber-800 dark:text-amber-300 text-xs">
                  <ShieldCheck className="w-4 h-4 flex-shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold">Ethical AI Disclaimer: </span>
                    {evaluationResult.attention_heatmap.disclaimer}
                  </div>
                </div>

                <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
                  <h3 className="font-bold text-sm">Estimated Recruiter Salience & Placement Heatmap</h3>

                  <div className="space-y-3 font-mono">
                    {evaluationResult.attention_heatmap.sections.map((sec, idx) => (
                      <div key={idx} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div className="w-32 font-bold text-xs">{sec.section}</div>
                        <div className="flex-1 flex items-center space-x-3">
                          <span className="text-emerald-500 font-bold tracking-widest text-sm">{sec.visual_bar}</span>
                          <span className="text-xs font-semibold text-slate-600 dark:text-slate-400">{Math.round(sec.salience_pct)}%</span>
                        </div>
                        <div className="text-[11px] text-slate-500 sm:text-right max-w-xs font-sans">
                          {sec.factors.join(" • ")}
                        </div>
                      </div>
                    ))}
                  </div>

                  {evaluationResult.attention_heatmap.top_focal_points.length > 0 && (
                    <div className="mt-4 pt-4 border-t border-slate-200 dark:border-slate-800">
                      <span className="font-bold text-xs block mb-2">Key Focal Drivers:</span>
                      <ul className="list-disc list-inside text-xs text-slate-600 dark:text-slate-400 space-y-1">
                        {evaluationResult.attention_heatmap.top_focal_points.map((pt, idx) => (
                          <li key={idx}>{pt}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* History Section */}
        {token && historyList.length > 0 && (
          <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
            <h3 className="font-bold text-sm flex items-center space-x-2">
              <Clock className="w-4 h-4 text-slate-500" />
              <span>Your Evaluation History</span>
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {historyList.map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleSelectHistoryItem(item.id)}
                  className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 hover:border-emerald-500 cursor-pointer transition-all flex items-center justify-between group"
                >
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="font-bold text-sm text-slate-900 dark:text-white">
                        {Math.round(item.composite_score)}% Match
                      </span>
                      <span className="text-[10px] text-slate-400">
                        {new Date(item.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500 truncate max-w-[200px] mt-0.5">
                      {item.job_title || "Target Role"} {item.company ? `• ${item.company}` : ""}
                    </div>
                  </div>

                  <button
                    onClick={(e) => handleDeleteHistoryItem(e, item.id)}
                    title="Delete record"
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors opacity-0 group-hover:opacity-100"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

      </div>
    </div>
  );
}

