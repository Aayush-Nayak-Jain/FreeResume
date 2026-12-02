"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Wand2,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileText,
  Briefcase,
  ArrowRight,
  RefreshCw,
  Clock,
  Trash2,
  Check,
  X,
  Layers,
  Sparkles,
  Lock,
  CopyPlus,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  applyOptimizations,
  deleteOptimization,
  generateOptimizations,
  getOptimization,
  listJobDescriptions,
  listOptimizations,
  listResumes,
  reviewOptimizations,
} from "../../lib/api";
import {
  JobDescriptionSummaryResponse,
  OptimizationApplyResponse,
  OptimizationResponse,
  OptimizationSuggestion,
  OptimizationSummaryResponse,
  ResumeListResponse,
} from "../../types";

const SAMPLE_RESUME_TEXT = `Jordan Lee
Email: jordan.lee@example.com

SUMMARY
Software developer building web applications.

EXPERIENCE
Junior Backend Developer | Acme Web | 2023 - Present
• Worked on Python
• Designed PostgreSQL tables for user accounts.

PROJECTS
TaskFlow Queue
• Built an asynchronous task worker using Python and Redis for background jobs.

SKILLS
Python, PostgreSQL`;

const SAMPLE_JD_TEXT = `Backend Python Engineer
Company: CloudScale Systems

Required Qualifications:
• Experience with Python, FastAPI, and PostgreSQL.
• Experience with Redis caching or background queues.
• Experience with Kubernetes and Docker containerization.`;

export default function OptimizePage() {
  const { token, openAuthModal } = useAuth();

  // Saved entity selection or raw text mode
  const [resumes, setResumes] = useState<ResumeListResponse[]>([]);
  const [jds, setJds] = useState<JobDescriptionSummaryResponse[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [selectedJdId, setSelectedJdId] = useState<string>("");
  const [rawResumeText, setRawResumeText] = useState<string>(SAMPLE_RESUME_TEXT);
  const [rawJdText, setRawJdText] = useState<string>(SAMPLE_JD_TEXT);

  // Optimization state
  const [isGenerating, setIsGenerating] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [session, setSession] = useState<OptimizationResponse | null>(null);
  const [applyResult, setApplyResult] = useState<OptimizationApplyResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Local human review edits (custom text per suggestion id)
  const [customTexts, setCustomTexts] = useState<Record<string, string>>({});
  const [createNewBranch, setCreateNewBranch] = useState<boolean>(false);
  const [newResumeTitle, setNewResumeTitle] = useState<string>("");

  // History
  const [history, setHistory] = useState<OptimizationSummaryResponse[]>([]);

  const loadWorkspaceData = useCallback(async () => {
    if (!token) return;
    const [resR, jdR, optR] = await Promise.all([
      listResumes(token),
      listJobDescriptions(token),
      listOptimizations(token),
    ]);
    if (resR.success && resR.data) setResumes(resR.data);
    if (jdR.success && jdR.data) setJds(jdR.data);
    if (optR.success && optR.data) setHistory(optR.data);
  }, [token]);

  useEffect(() => {
    if (token) {
      loadWorkspaceData();
    }
  }, [token, loadWorkspaceData]);

  const handleGenerate = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }

    if (!selectedResumeId && rawResumeText.trim().length < 20) {
      setErrorMessage("Select a saved resume or provide at least 20 characters of resume text.");
      return;
    }
    if (!selectedJdId && rawJdText.trim().length < 20) {
      setErrorMessage("Select a saved JD or provide at least 20 characters of JD text.");
      return;
    }

    setErrorMessage(null);
    setApplyResult(null);
    setIsGenerating(true);

    const payload: Record<string, any> = {
      save_session: true,
    };
    if (selectedResumeId) {
      payload.resume_id = selectedResumeId;
    } else {
      payload.raw_resume_text = rawResumeText;
    }
    if (selectedJdId) {
      payload.job_description_id = selectedJdId;
    } else {
      payload.raw_jd_text = rawJdText;
    }

    const res = await generateOptimizations(payload, token);
    setIsGenerating(false);

    if (res.success && res.data) {
      const opt: OptimizationResponse = res.data;
      setSession(opt);
      const initialEdits: Record<string, string> = {};
      opt.suggestions.forEach((s) => {
        if (s.user_edited_text) initialEdits[s.id] = s.user_edited_text;
      });
      setCustomTexts(initialEdits);
      loadWorkspaceData();
    } else {
      setErrorMessage(res.error || "Failed to generate optimizations.");
    }
  };

  const handleDecision = async (
    suggestionId: string,
    decision: "approved" | "rejected" | "pending"
  ) => {
    if (!token || !session) return;
    setErrorMessage(null);

    const res = await reviewOptimizations(
      session.id,
      [
        {
          suggestion_id: suggestionId,
          decision,
          custom_text: customTexts[suggestionId] || undefined,
        },
      ],
      token
    );

    if (res.success && res.data) {
      setSession(res.data);
    } else {
      setErrorMessage(res.error || "Could not save review decision.");
    }
  };

  const handleApplyApproved = async () => {
    if (!token || !session) return;
    const approvedIds = session.suggestions
      .filter((s) => s.status === "approved" && (customTexts[s.id] || s.suggested_text))
      .map((s) => s.id);

    if (approvedIds.length === 0) {
      setErrorMessage(
        "Human Approval Required: approve at least one suggestion with replacement text before applying."
      );
      return;
    }

    setErrorMessage(null);
    setIsApplying(true);

    const res = await applyOptimizations(
      session.id,
      {
        approved_suggestion_ids: approvedIds,
        custom_texts: customTexts,
        create_new_resume: createNewBranch,
        new_resume_title: createNewBranch && newResumeTitle.trim() ? newResumeTitle.trim() : undefined,
      },
      token
    );

    setIsApplying(false);

    if (res.success && res.data) {
      setApplyResult(res.data);
      const refreshed = await getOptimization(session.id, token);
      if (refreshed.success && refreshed.data) {
        setSession(refreshed.data);
      }
      loadWorkspaceData();
    } else {
      setErrorMessage(res.error || "Failed to apply approved optimizations.");
    }
  };

  const handleLoadHistory = async (id: string) => {
    if (!token) return;
    setErrorMessage(null);
    setApplyResult(null);
    const res = await getOptimization(id, token);
    if (res.success && res.data) {
      setSession(res.data);
    }
  };

  const handleDeleteHistory = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    if (!token) return;
    const res = await deleteOptimization(id, token);
    if (res.success) {
      setHistory((prev) => prev.filter((item) => item.id !== id));
      if (session?.id === id) setSession(null);
    }
  };

  const approvedActionableCount = session
    ? session.suggestions.filter(
        (s) => s.status === "approved" && Boolean(customTexts[s.id] || s.suggested_text)
      ).length
    : 0;

  const badgeForType = (type: OptimizationSuggestion["suggestion_type"]) => {
    switch (type) {
      case "bullet_rewrite":
        return "Bullet Rewrite";
      case "skill_surfacing":
        return "Skill Surfacing";
      case "summary_tailoring":
        return "Summary Tailoring";
      case "section_reorder":
        return "Section Reordering";
      case "evidence_prompt":
        return "Missing Evidence Prompt";
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-7xl mx-auto space-y-8">
        {/* Page Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-6">
          <div>
            <div className="flex items-center space-x-2 text-emerald-600 dark:text-emerald-400 font-semibold text-xs tracking-wider uppercase">
              <Wand2 className="w-4 h-4" />
              <span>Phase 6 • Module 7 — Resume Optimization</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-1">
              Fact-Grounded Optimization & Approval Studio
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 max-w-2xl">
              Generates bullet rewrites, skill surfacing, and section reordering grounded strictly in your
              verified profile. Zero invented metrics, and every change requires your explicit approval.
            </p>
          </div>

          <div className="inline-flex items-center space-x-2 px-3.5 py-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/50 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
            <Lock className="w-4 h-4" />
            <span>Human Approval Gate Active</span>
          </div>
        </div>

        {/* Inputs Panel */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Resume Source */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <FileText className="w-4 h-4 text-emerald-500" />
                <span className="font-bold text-sm">Source Resume</span>
              </div>
              {resumes.length > 0 && (
                <select
                  value={selectedResumeId}
                  onChange={(e) => setSelectedResumeId(e.target.value)}
                  className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                >
                  <option value="">Use Pasted Text Below</option>
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title} (v{r.version_number})
                    </option>
                  ))}
                </select>
              )}
            </div>

            {!selectedResumeId ? (
              <textarea
                value={rawResumeText}
                onChange={(e) => setRawResumeText(e.target.value)}
                rows={9}
                placeholder="Paste resume text..."
                className="w-full p-3 rounded-xl text-xs font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
            ) : (
              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs text-slate-600 dark:text-slate-300">
                Using saved resume document. Original version snapshot is preserved automatically before any approved edits are applied.
              </div>
            )}
          </div>

          {/* Target JD Source */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Briefcase className="w-4 h-4 text-emerald-500" />
                <span className="font-bold text-sm">Target Job Description</span>
              </div>
              {jds.length > 0 && (
                <select
                  value={selectedJdId}
                  onChange={(e) => setSelectedJdId(e.target.value)}
                  className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                >
                  <option value="">Use Pasted Text Below</option>
                  {jds.map((j) => (
                    <option key={j.id} value={j.id}>
                      {j.title} {j.company ? `• ${j.company}` : ""}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {!selectedJdId ? (
              <textarea
                value={rawJdText}
                onChange={(e) => setRawJdText(e.target.value)}
                rows={9}
                placeholder="Paste target job description..."
                className="w-full p-3 rounded-xl text-xs font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
            ) : (
              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs text-slate-600 dark:text-slate-300">
                Using saved Job Description requirements for targeted optimization.
              </div>
            )}
          </div>
        </div>

        {/* Generate CTA */}
        <div className="flex justify-end">
          <button
            onClick={handleGenerate}
            disabled={isGenerating}
            className="inline-flex items-center space-x-2 px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm shadow-md transition-all disabled:opacity-50"
          >
            {isGenerating ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Generating Verified Optimizations...</span>
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                <span>Generate Fact-Grounded Optimizations</span>
              </>
            )}
          </button>
        </div>

        {errorMessage && (
          <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 flex items-start space-x-3 text-rose-700 dark:text-rose-300 text-sm">
            <AlertTriangle className="w-5 h-5 flex-shrink-0 mt-0.5" />
            <div>{errorMessage}</div>
          </div>
        )}

        {applyResult && (
          <div className="p-5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 text-sm flex items-start space-x-3">
            <CheckCircle2 className="w-5 h-5 flex-shrink-0 mt-0.5 text-emerald-600" />
            <div>
              <div className="font-bold">
                Approved Optimizations Applied (Version {applyResult.new_version_number})
              </div>
              <p className="text-xs mt-1">
                Applied {applyResult.applied_suggestion_ids.length} approved change(s). Previous version (v
                {applyResult.preserved_previous_version}) remains preserved in your revision history.
              </p>
            </div>
          </div>
        )}

        {/* Active Optimization Session */}
        {session && (
          <div className="space-y-6">
            {/* Integrity Audit Summary */}
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start space-x-3">
                <ShieldCheck className="w-6 h-6 text-emerald-500 flex-shrink-0 mt-0.5" />
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="font-bold text-base">AI Integrity Verification Report</h2>
                    <span className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 font-semibold">
                      {session.integrity_report.all_suggestions_grounded
                        ? "100% Fact-Grounded"
                        : "Review Required"}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    {session.integrity_report.verified_count}/{session.integrity_report.total_suggestions}{" "}
                    suggestions traced to candidate evidence •{" "}
                    {session.integrity_report.hallucinations_blocked} unverified claim(s) blocked • Provider:{" "}
                    <span className="font-mono">{session.llm_provider}</span>
                  </p>
                </div>
              </div>

              {session.integrity_report.prompt_injection_detected && (
                <span className="text-xs px-3 py-1.5 rounded-xl bg-amber-100 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border border-amber-300 dark:border-amber-800 font-medium">
                  Prompt Injection Neutralized
                </span>
              )}
            </div>

            {/* Section Reordering Plan */}
            {session.reordering_plan.recommended_section_order.length > 0 && (
              <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
                <div className="flex items-center space-x-2 font-bold text-sm">
                  <Layers className="w-4 h-4 text-emerald-500" />
                  <span>Section & Bullet Priority Plan</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700">
                    <span className="font-semibold text-slate-500 block mb-1">Current Order</span>
                    <span className="font-mono">
                      {session.reordering_plan.current_section_order.join(" → ")}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800">
                    <span className="font-semibold text-emerald-700 dark:text-emerald-300 block mb-1">
                      Recommended JD-Salience Order
                    </span>
                    <span className="font-mono font-semibold">
                      {session.reordering_plan.recommended_section_order.join(" → ")}
                    </span>
                  </div>
                </div>
                {session.reordering_plan.bullet_priority_hints.length > 0 && (
                  <ul className="text-xs text-slate-600 dark:text-slate-400 list-disc list-inside space-y-1">
                    {session.reordering_plan.bullet_priority_hints.map((hint, idx) => (
                      <li key={idx}>{hint}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {/* Suggestions List with Diff & Explicit Approve/Reject Controls */}
            <div className="space-y-4">
              <h3 className="font-bold text-base">
                Proposed Changes ({session.suggestions.length})
              </h3>

              {session.suggestions.map((s) => {
                const isApproved = s.status === "approved";
                const isRejected = s.status === "rejected";
                const isApplied = s.status === "applied";

                return (
                  <div
                    key={s.id}
                    className={`p-5 rounded-2xl border shadow-sm transition-all space-y-3 ${
                      isApproved
                        ? "bg-emerald-50/40 dark:bg-emerald-950/20 border-emerald-400 dark:border-emerald-700"
                        : isRejected
                        ? "bg-slate-100/70 dark:bg-slate-900/40 border-slate-200 dark:border-slate-800 opacity-65"
                        : isApplied
                        ? "bg-slate-50 dark:bg-slate-900 border-emerald-500/40"
                        : "bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800"
                    }`}
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[11px] px-2.5 py-0.5 rounded-full font-semibold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                          {badgeForType(s.suggestion_type)}
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded-full font-mono uppercase bg-slate-100 dark:bg-slate-800 text-slate-500">
                          {s.target_section}
                        </span>
                        <span className="font-bold text-sm">{s.title}</span>
                      </div>

                      <div className="flex items-center space-x-2">
                        {isApplied ? (
                          <span className="text-xs px-3 py-1 rounded-lg bg-emerald-600 text-white font-semibold">
                            Applied
                          </span>
                        ) : (
                          <>
                            <button
                              onClick={() => handleDecision(s.id, isApproved ? "pending" : "approved")}
                              className={`inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                                isApproved
                                  ? "bg-emerald-600 text-white border-emerald-600"
                                  : "bg-white dark:bg-slate-800 text-emerald-600 border-emerald-300 dark:border-emerald-700 hover:bg-emerald-50"
                              }`}
                            >
                              <Check className="w-3.5 h-3.5" />
                              <span>{isApproved ? "Approved" : "Approve"}</span>
                            </button>
                            <button
                              onClick={() => handleDecision(s.id, isRejected ? "pending" : "rejected")}
                              className={`inline-flex items-center space-x-1 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                                isRejected
                                  ? "bg-rose-600 text-white border-rose-600"
                                  : "bg-white dark:bg-slate-800 text-slate-500 border-slate-300 dark:border-slate-700 hover:text-rose-600"
                              }`}
                            >
                              <X className="w-3.5 h-3.5" />
                              <span>{isRejected ? "Rejected" : "Reject"}</span>
                            </button>
                          </>
                        )}
                      </div>
                    </div>

                    {/* Side-by-side Original vs Suggested */}
                    {(s.original_text || s.suggested_text) && (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        {s.original_text && (
                          <div className="p-3 rounded-xl bg-rose-50/50 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900/50">
                            <span className="font-semibold text-rose-700 dark:text-rose-400 block mb-1">
                              Original Content (Preserved)
                            </span>
                            <p className="font-mono text-slate-700 dark:text-slate-300">
                              {s.original_text}
                            </p>
                          </div>
                        )}

                        <div className="p-3 rounded-xl bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-900/50">
                          <span className="font-semibold text-emerald-700 dark:text-emerald-400 block mb-1">
                            Suggested / Candidate-Edited Text
                          </span>
                          <textarea
                            rows={2}
                            disabled={isApplied}
                            value={
                              customTexts[s.id] !== undefined
                                ? customTexts[s.id]
                                : s.suggested_text || ""
                            }
                            onChange={(e) =>
                              setCustomTexts((prev) => ({ ...prev, [s.id]: e.target.value }))
                            }
                            placeholder={
                              s.suggested_text
                                ? ""
                                : "Supply your own verified fact/metric here if applicable..."
                            }
                            className="w-full p-2 rounded-lg font-mono text-xs bg-white dark:bg-slate-950 border border-slate-200 dark:border-slate-700 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                          />
                        </div>
                      </div>
                    )}

                    <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1">
                      <p>
                        <strong className="text-slate-800 dark:text-slate-200">Rationale:</strong>{" "}
                        {s.rationale}
                      </p>
                      <p>
                        <strong className="text-slate-800 dark:text-slate-200">
                          Verified Source Evidence:
                        </strong>{" "}
                        <span className="font-mono text-[11px]">{s.source_evidence}</span>
                      </p>
                      {s.missing_evidence_prompt && (
                        <p className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/50 text-amber-800 dark:text-amber-300 mt-1">
                          <strong>Candidate Action Prompt:</strong> {s.missing_evidence_prompt}
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Human Approval Apply Bar */}
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-md flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-2">
                <div className="text-sm font-bold">
                  Human Approval Gate: {approvedActionableCount} actionable suggestion(s) approved
                </div>
                <label className="flex items-center space-x-2 text-xs text-slate-600 dark:text-slate-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={createNewBranch}
                    onChange={(e) => setCreateNewBranch(e.target.checked)}
                    className="rounded border-slate-300 text-emerald-600"
                  />
                  <span className="flex items-center space-x-1">
                    <CopyPlus className="w-3.5 h-3.5" />
                    <span>Save as a new tailored Resume copy (keep master untouched)</span>
                  </span>
                </label>
                {createNewBranch && (
                  <input
                    type="text"
                    value={newResumeTitle}
                    onChange={(e) => setNewResumeTitle(e.target.value)}
                    placeholder={`e.g. Tailored - ${session.target_role}`}
                    className="w-full sm:w-80 px-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                  />
                )}
              </div>

              <button
                onClick={handleApplyApproved}
                disabled={isApplying || approvedActionableCount === 0}
                className="inline-flex items-center justify-center space-x-2 px-6 py-2.5 rounded-xl bg-slate-900 dark:bg-emerald-600 hover:bg-slate-800 dark:hover:bg-emerald-500 text-white text-sm font-semibold shadow-md transition-all disabled:opacity-40"
              >
                {isApplying ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Creating New Resume Version...</span>
                  </>
                ) : (
                  <>
                    <span>Apply Approved Changes</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* History */}
        {token && history.length > 0 && (
          <div className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
            <h3 className="font-bold text-sm flex items-center space-x-2">
              <Clock className="w-4 h-4 text-slate-500" />
              <span>Optimization History</span>
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {history.map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleLoadHistory(item.id)}
                  className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 hover:border-emerald-500 cursor-pointer transition-all flex items-center justify-between group"
                >
                  <div>
                    <div className="font-bold text-xs text-slate-900 dark:text-white">
                      {item.target_role}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      {item.approved_count}/{item.total_suggestions} approved •{" "}
                      <span className="capitalize">{item.status.replace("_", " ")}</span>
                      {item.applied_resume_version ? ` (v${item.applied_resume_version})` : ""}
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDeleteHistory(e, item.id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 opacity-0 group-hover:opacity-100 transition-opacity"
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
