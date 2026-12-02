"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  GitBranch,
  Layers,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  PlusCircle,
  RefreshCw,
  History,
  ArrowLeftRight,
  Sparkles,
  Target,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  checkVersionsConsistency,
  compareVersions,
  diffVersions,
  generateRoleVersion,
  getResumeHistory,
  listJobDescriptions,
  listResumes,
} from "../../lib/api";
import {
  ConsistencyReport,
  JobDescriptionSummaryResponse,
  ResumeHistoryResponse,
  ResumeListResponse,
  VersionCompareResponse,
  VersionDiffResponse,
  VersionGenerateResponse,
} from "../../types";

const SAMPLE_COMPARE_JD = `Senior Backend Python Engineer
Required Qualifications:
• 2+ years experience with Python, FastAPI, and PostgreSQL.
• Experience containerizing services with Docker.
• Bachelor's or Master's degree in Computer Science.`;

export default function VersionsPage() {
  const { token, openAuthModal } = useAuth();

  const [resumes, setResumes] = useState<ResumeListResponse[]>([]);
  const [jds, setJds] = useState<JobDescriptionSummaryResponse[]>([]);
  const [activeTab, setActiveTab] = useState<"compare" | "generate" | "audit">("compare");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Compare state
  const [selectedJdId, setSelectedJdId] = useState<string>("");
  const [rawJdText, setRawJdText] = useState<string>(SAMPLE_COMPARE_JD);
  const [fitThreshold, setFitThreshold] = useState<number>(70);
  const [isComparing, setIsComparing] = useState(false);
  const [compareResult, setCompareResult] = useState<VersionCompareResponse | null>(null);

  // Generate state
  const [targetRole, setTargetRole] = useState<string>("Backend Developer");
  const [customTitle, setCustomTitle] = useState<string>("");
  const [genJdText, setGenJdText] = useState<string>("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [generateResult, setGenerateResult] = useState<VersionGenerateResponse | null>(null);

  // Consistency, History & Diff state
  const [isAuditing, setIsAuditing] = useState(false);
  const [consistencyReport, setConsistencyReport] = useState<ConsistencyReport | null>(null);
  const [selectedHistoryResumeId, setSelectedHistoryResumeId] = useState<string>("");
  const [historyData, setHistoryData] = useState<ResumeHistoryResponse | null>(null);
  const [diffLeftId, setDiffLeftId] = useState<string>("");
  const [diffRightId, setDiffRightId] = useState<string>("");
  const [diffResult, setDiffResult] = useState<VersionDiffResponse | null>(null);

  const loadData = useCallback(async () => {
    if (!token) return;
    const [rRes, jRes] = await Promise.all([listResumes(token), listJobDescriptions(token)]);
    if (rRes.success && rRes.data) {
      setResumes(rRes.data);
      if (rRes.data.length > 0 && !selectedHistoryResumeId) {
        setSelectedHistoryResumeId(rRes.data[0].id);
        setDiffLeftId(rRes.data[0].id);
        if (rRes.data.length > 1) setDiffRightId(rRes.data[1].id);
      }
    }
    if (jRes.success && jRes.data) setJds(jRes.data);
  }, [token, selectedHistoryResumeId]);

  useEffect(() => {
    if (token) loadData();
  }, [token, loadData]);

  const handleCompare = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }
    setErrorMessage(null);
    setIsComparing(true);
    const res = await compareVersions(
      {
        job_description_id: selectedJdId || undefined,
        raw_jd_text: selectedJdId ? undefined : rawJdText,
        fit_threshold: fitThreshold,
      },
      token
    );
    setIsComparing(false);
    if (res.success && res.data) {
      setCompareResult(res.data);
    } else {
      setErrorMessage(res.error || "Failed to compare versions.");
    }
  };

  const handleGenerate = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }
    if (targetRole.trim().length < 2) {
      setErrorMessage("Please enter a target role name.");
      return;
    }
    setErrorMessage(null);
    setIsGenerating(true);
    const res = await generateRoleVersion(
      {
        target_role: targetRole.trim(),
        title: customTitle.trim() || undefined,
        raw_jd_text: genJdText.trim().length >= 20 ? genJdText.trim() : undefined,
      },
      token
    );
    setIsGenerating(false);
    if (res.success && res.data) {
      setGenerateResult(res.data);
      loadData();
    } else {
      setErrorMessage(res.error || "Failed to generate role-specific version.");
    }
  };

  const handleConsistencyCheck = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }
    setErrorMessage(null);
    setIsAuditing(true);
    const res = await checkVersionsConsistency(undefined, token);
    setIsAuditing(false);
    if (res.success && res.data) {
      setConsistencyReport(res.data);
    } else {
      setErrorMessage(res.error || "Consistency check failed.");
    }
  };

  const handleLoadHistory = async (id: string) => {
    if (!token || !id) return;
    setSelectedHistoryResumeId(id);
    const res = await getResumeHistory(id, token);
    if (res.success && res.data) setHistoryData(res.data);
  };

  const handleDiff = async () => {
    if (!token || !diffLeftId) return;
    setErrorMessage(null);
    const res = await diffVersions(
      {
        left_resume_id: diffLeftId,
        right_resume_id: diffRightId || undefined,
      },
      token
    );
    if (res.success && res.data) {
      setDiffResult(res.data);
    } else {
      setErrorMessage(res.error || "Failed to compute diff.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto space-y-8">
        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-6">
          <div>
            <div className="flex items-center space-x-2 text-emerald-600 dark:text-emerald-400 font-semibold text-xs tracking-wider uppercase">
              <GitBranch className="w-4 h-4" />
              <span>Phase 7 • Module 10 — Multi-Version Intelligence</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-1">
              Role-Specific Resume Versions & Fit Advisor
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 max-w-2xl">
              Generate role-specific resumes from your single master profile, compare versions against any JD,
              verify cross-version factual consistency, and inspect immutable revision history.
            </p>
          </div>

          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs">
            <button
              onClick={() => setActiveTab("compare")}
              className={`px-3.5 py-2 rounded-lg font-medium transition-all ${
                activeTab === "compare"
                  ? "bg-white dark:bg-slate-800 text-emerald-600 dark:text-emerald-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400"
              }`}
            >
              Compare & Recommend ({resumes.length})
            </button>
            <button
              onClick={() => setActiveTab("generate")}
              className={`px-3.5 py-2 rounded-lg font-medium transition-all ${
                activeTab === "generate"
                  ? "bg-white dark:bg-slate-800 text-emerald-600 dark:text-emerald-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400"
              }`}
            >
              Generate Version
            </button>
            <button
              onClick={() => setActiveTab("audit")}
              className={`px-3.5 py-2 rounded-lg font-medium transition-all ${
                activeTab === "audit"
                  ? "bg-white dark:bg-slate-800 text-emerald-600 dark:text-emerald-400 shadow-sm font-semibold"
                  : "text-slate-600 dark:text-slate-400"
              }`}
            >
              Consistency & Diff
            </button>
          </div>
        </div>

        {errorMessage && (
          <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 flex items-start space-x-3 text-rose-700 dark:text-rose-300 text-sm">
            <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5" />
            <div>{errorMessage}</div>
          </div>
        )}

        {/* TAB 1: Compare Versions & Recommend Fit */}
        {activeTab === "compare" && (
          <div className="space-y-6">
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-bold text-base flex items-center space-x-2">
                    <Target className="w-4 h-4 text-emerald-500" />
                    <span>Compare Existing Versions Against Target JD</span>
                  </h2>
                  <p className="text-xs text-slate-500">
                    Finds the closest-fitting version or flags when none fit well and a new version should be generated.
                  </p>
                </div>

                <div className="flex items-center space-x-3 text-xs">
                  <label className="text-slate-500">
                    Fit Threshold: <strong className="text-slate-800 dark:text-white">{fitThreshold}%</strong>
                  </label>
                  <input
                    type="range"
                    min="50"
                    max="90"
                    step="5"
                    value={fitThreshold}
                    onChange={(e) => setFitThreshold(Number(e.target.value))}
                    className="accent-emerald-600"
                  />
                </div>
              </div>

              {jds.length > 0 && (
                <select
                  value={selectedJdId}
                  onChange={(e) => setSelectedJdId(e.target.value)}
                  className="w-full sm:w-96 text-xs px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                >
                  <option value="">Use Pasted JD Below</option>
                  {jds.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title} {j.company ? `• ${j.company}` : ""}
                    </option>
                  ))}
                </select>
              )}

              {!selectedJdId && (
                <textarea
                  value={rawJdText}
                  onChange={(e) => setRawJdText(e.target.value)}
                  rows={6}
                  className="w-full p-3 rounded-xl text-xs font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                />
              )}

              <div className="flex justify-end">
                <button
                  onClick={handleCompare}
                  disabled={isComparing}
                  className="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold shadow-md disabled:opacity-50"
                >
                  {isComparing ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      <span>Comparing Versions...</span>
                    </>
                  ) : (
                    <>
                      <Layers className="w-4 h-4" />
                      <span>Compare All Versions</span>
                    </>
                  )}
                </button>
              </div>
            </div>

            {compareResult && (
              <div className="space-y-4">
                <div
                  className={`p-5 rounded-2xl border shadow-sm flex items-start space-x-3 ${
                    compareResult.no_good_fit
                      ? "bg-amber-50 dark:bg-amber-950/30 border-amber-300 dark:border-amber-800"
                      : "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-300 dark:border-emerald-800"
                  }`}
                >
                  {compareResult.no_good_fit ? (
                    <PlusCircle className="w-6 h-6 text-amber-600 flex-shrink-0 mt-0.5" />
                  ) : (
                    <CheckCircle2 className="w-6 h-6 text-emerald-600 flex-shrink-0 mt-0.5" />
                  )}
                  <div className="space-y-1">
                    <div className="font-bold text-sm">
                      {compareResult.no_good_fit
                        ? "Recommendation: Create a New Role-Specific Version"
                        : `Closest Fit Found: ${compareResult.recommended_title} (${compareResult.recommended_match_score}% Match)`}
                    </div>
                    <p className="text-xs text-slate-700 dark:text-slate-300">
                      {compareResult.recommendation_reason}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {compareResult.versions.map((v) => (
                    <div
                      key={v.resume_id}
                      className={`p-5 rounded-2xl bg-white dark:bg-slate-900 border shadow-sm space-y-3 ${
                        v.resume_id === compareResult.recommended_resume_id
                          ? "border-emerald-500"
                          : "border-slate-200 dark:border-slate-800"
                      }`}
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="font-bold text-sm">{v.title}</div>
                          <div className="text-xs text-slate-500">
                            {v.target_role || "General"} • v{v.version_number}
                          </div>
                        </div>
                        <span className="text-lg font-black text-emerald-600 dark:text-emerald-400">
                          {Math.round(v.match_score)}%
                        </span>
                      </div>

                      <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1">
                        <div>
                          Required Skill Coverage:{" "}
                          <strong className="text-slate-800 dark:text-white">
                            {v.required_skill_coverage_pct}%
                          </strong>
                        </div>
                        <div>
                          Overall Coverage:{" "}
                          <strong className="text-slate-800 dark:text-white">
                            {v.overall_skill_coverage_pct}%
                          </strong>
                        </div>
                      </div>

                      {v.missing_skills.length > 0 && (
                        <div className="text-[11px] text-rose-600 dark:text-rose-400">
                          Missing: {v.missing_skills.slice(0, 4).join(", ")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: Generate Role-Specific Version */}
        {activeTab === "generate" && (
          <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
            <h2 className="font-bold text-base flex items-center space-x-2">
              <Sparkles className="w-4 h-4 text-emerald-500" />
              <span>Generate Role-Specific Version from Master Profile</span>
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="font-semibold block mb-1">Target Role *</label>
                <input
                  type="text"
                  value={targetRole}
                  onChange={(e) => setTargetRole(e.target.value)}
                  placeholder="e.g. Data Scientist, ML Engineer, Backend Developer"
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="font-semibold block mb-1">Resume Title (Optional)</label>
                <input
                  type="text"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                  placeholder="e.g. ML Engineer - Tailored Resume"
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>

            <div className="text-xs">
              <label className="font-semibold block mb-1">
                Optional Target JD Text (helps prioritize matching skills & projects)
              </label>
              <textarea
                value={genJdText}
                onChange={(e) => setGenJdText(e.target.value)}
                rows={5}
                placeholder="Paste optional target JD..."
                className="w-full p-3 rounded-xl font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800"
              />
            </div>

            <div className="flex justify-end">
              <button
                onClick={handleGenerate}
                disabled={isGenerating}
                className="inline-flex items-center space-x-2 px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold shadow-md disabled:opacity-50"
              >
                {isGenerating ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Generating Grounded Version...</span>
                  </>
                ) : (
                  <>
                    <PlusCircle className="w-4 h-4" />
                    <span>Generate Version</span>
                  </>
                )}
              </button>
            </div>

            {generateResult && (
              <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 space-y-2 text-xs">
                <div className="font-bold text-sm text-emerald-700 dark:text-emerald-300">
                  Created &quot;{generateResult.resume.title}&quot; (Consistency:{" "}
                  {generateResult.consistency_report.is_consistent ? "Verified" : "Warnings"})
                </div>
                {generateResult.tailored_highlights.map((h, i) => (
                  <div key={i}>• {h}</div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: Consistency Audit, History & Diff */}
        {activeTab === "audit" && (
          <div className="space-y-6">
            {/* Consistency Check */}
            <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-bold text-base flex items-center space-x-2">
                    <ShieldCheck className="w-4 h-4 text-emerald-500" />
                    <span>Cross-Version Factual Consistency Audit (T10.5)</span>
                  </h2>
                  <p className="text-xs text-slate-500">
                    Ensures no version contradicts the master profile or another version on employers, dates, degrees, or skills.
                  </p>
                </div>
                <button
                  onClick={handleConsistencyCheck}
                  disabled={isAuditing}
                  className="px-4 py-2 rounded-xl bg-slate-900 dark:bg-emerald-600 text-white text-xs font-semibold"
                >
                  {isAuditing ? "Checking..." : "Run Consistency Audit"}
                </button>
              </div>

              {consistencyReport && (
                <div
                  className={`p-4 rounded-xl border text-xs ${
                    consistencyReport.is_consistent
                      ? "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800"
                      : "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800"
                  }`}
                >
                  <div className="font-bold">
                    {consistencyReport.is_consistent
                      ? `All ${consistencyReport.checked_versions_count} active version(s) are 100% consistent with master facts.`
                      : `${consistencyReport.contradictions.length} factual contradiction(s) detected across ${consistencyReport.checked_versions_count} version(s).`}
                  </div>
                  {consistencyReport.contradictions.map((c, idx) => (
                    <div key={idx} className="mt-2 p-2 rounded-lg bg-white/70 dark:bg-slate-900/70">
                      <strong>[{c.field}]</strong> {c.message} (Master: {c.master_value} vs. Version:{" "}
                      {c.version_value})
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* History & Diff */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-sm flex items-center space-x-2">
                    <History className="w-4 h-4 text-emerald-500" />
                    <span>Immutable Version History</span>
                  </h3>
                  <button
                    onClick={() => handleLoadHistory(selectedHistoryResumeId)}
                    className="text-xs text-emerald-600 font-semibold hover:underline"
                  >
                    Load History
                  </button>
                </div>

                <select
                  value={selectedHistoryResumeId}
                  onChange={(e) => handleLoadHistory(e.target.value)}
                  className="w-full text-xs px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                >
                  <option value="">Select a resume...</option>
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title} (v{r.version_number})
                    </option>
                  ))}
                </select>

                {historyData && (
                  <div className="space-y-2 text-xs">
                    {historyData.versions.map((v) => (
                      <div
                        key={v.id}
                        className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 flex items-center justify-between"
                      >
                        <div>
                          <span className="font-bold">Version {v.version_number}</span> •{" "}
                          <span>{v.role_name}</span>
                        </div>
                        <span className="text-[11px] font-mono text-slate-500">
                          {String(v.diff_summary?.action || "snapshot")}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
                <h3 className="font-bold text-sm flex items-center space-x-2">
                  <ArrowLeftRight className="w-4 h-4 text-emerald-500" />
                  <span>Compare Two Resumes (Diff)</span>
                </h3>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <select
                    value={diffLeftId}
                    onChange={(e) => setDiffLeftId(e.target.value)}
                    className="px-2.5 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                  >
                    {resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title}
                      </option>
                    ))}
                  </select>
                  <select
                    value={diffRightId}
                    onChange={(e) => setDiffRightId(e.target.value)}
                    className="px-2.5 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                  >
                    <option value="">Same Resume (v1 vs current)</option>
                    {resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title}
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  onClick={handleDiff}
                  className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold"
                >
                  Compute Diff
                </button>

                {diffResult && (
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 text-xs space-y-1">
                    <div className="font-bold">
                      {diffResult.left_label} ↔ {diffResult.right_label}
                    </div>
                    <div>Summary Changed: {diffResult.summary_changed ? "Yes" : "No"}</div>
                    {diffResult.added_skills.length > 0 && (
                      <div className="text-emerald-600">
                        + Skills: {diffResult.added_skills.join(", ")}
                      </div>
                    )}
                    {diffResult.removed_skills.length > 0 && (
                      <div className="text-rose-600">
                        - Skills: {diffResult.removed_skills.join(", ")}
                      </div>
                    )}
                    {diffResult.experience_changes.map((c, idx) => (
                      <div key={idx}>• {c}</div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
