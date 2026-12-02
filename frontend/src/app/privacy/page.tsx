"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Shield,
  Lock,
  Trash2,
  CheckCircle2,
  AlertTriangle,
  Database,
  EyeOff,
  FileCheck2,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { deleteMyData, getPrivacySummary } from "../../lib/api";
import { DataDeletionResponse, PrivacySummaryResponse } from "../../types";

export default function PrivacyPage() {
  const { user, token, openAuthModal, logout } = useAuth();
  const [summary, setSummary] = useState<PrivacySummaryResponse | null>(null);
  const [confirmText, setConfirmText] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);
  const [deletionResult, setDeletionResult] = useState<DataDeletionResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    if (!token) return;
    const res = await getPrivacySummary(token);
    if (res.success && res.data) {
      setSummary(res.data);
    }
  }, [token]);

  useEffect(() => {
    if (token) loadSummary();
  }, [token, loadSummary]);

  const handleDeleteAll = async () => {
    if (!token) {
      openAuthModal("signin");
      return;
    }
    if (confirmText.trim().toUpperCase() !== "DELETE") {
      setErrorMessage('Type "DELETE" in the confirmation box to permanently erase all data.');
      return;
    }

    setErrorMessage(null);
    setIsDeleting(true);
    const res = await deleteMyData(token);
    setIsDeleting(false);

    if (res.success && res.data) {
      setDeletionResult(res.data);
      setSummary(null);
      logout();
    } else {
      setErrorMessage(res.error || "Failed to erase user data.");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto space-y-8">
        <div className="border-b border-slate-200 dark:border-slate-800 pb-6">
          <div className="flex items-center space-x-2 text-emerald-600 dark:text-emerald-400 font-semibold text-xs tracking-wider uppercase">
            <Shield className="w-4 h-4" />
            <span>Phase 8 • Module 8 — Security & Privacy Center</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-1">
            Data Encryption, Privacy & Right to Erasure
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Inspect active security controls protecting your PII and permanently erase your account and all stored resume artifacts at any time.
          </p>
        </div>

        {/* Security Controls Status */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-2">
            <Lock className="w-5 h-5 text-emerald-500" />
            <div className="font-bold text-sm">Encryption at Rest</div>
            <p className="text-xs text-slate-500">
              {summary?.encryption_at_rest || "Fernet (AES-128-CBC + HMAC-SHA256)"} applied to stored resumes, profiles, and snapshots.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-2">
            <EyeOff className="w-5 h-5 text-emerald-500" />
            <div className="font-bold text-sm">PII Log Hygiene</div>
            <p className="text-xs text-slate-500">
              Emails, phone numbers, Bearer JWTs, passwords, and API keys are automatically redacted from application logs.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-2">
            <FileCheck2 className="w-5 h-5 text-emerald-500" />
            <div className="font-bold text-sm">Strict Isolation & Limits</div>
            <p className="text-xs text-slate-500">
              Per-user IDOR enforcement, magic-byte upload validation, prompt-injection delimiters, and sliding-window rate limiting.
            </p>
          </div>
        </div>

        {deletionResult && (
          <div className="p-5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 space-y-2 text-xs">
            <div className="flex items-center space-x-2 font-bold text-sm text-emerald-700 dark:text-emerald-300">
              <CheckCircle2 className="w-5 h-5" />
              <span>All Personal Data Permanently Deleted</span>
            </div>
            <p>
              Erased across database tables, vector embeddings, and ephemeral files. An anonymized audit event was recorded with zero PII.
            </p>
          </div>
        )}

        {!user && !deletionResult ? (
          <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center space-y-3">
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Sign in to inspect your stored data inventory or trigger full account deletion.
            </p>
            <button
              onClick={() => openAuthModal("signin")}
              className="px-5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold"
            >
              Sign In
            </button>
          </div>
        ) : (
          summary && (
            <>
              {/* Data Inventory */}
              <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
                <div className="flex items-center space-x-2 font-bold text-sm">
                  <Database className="w-4 h-4 text-emerald-500" />
                  <span>Your Stored Data Inventory ({summary.email})</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  {Object.entries(summary.counts).map(([k, val]) => (
                    <div
                      key={k}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700"
                    >
                      <span className="text-slate-500 capitalize">{k.replace("_", " ")}</span>
                      <div className="text-xl font-black mt-0.5">{val}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Delete My Data Danger Zone */}
              <div className="p-6 rounded-2xl bg-rose-50/70 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900/60 space-y-4">
                <div className="flex items-start space-x-3">
                  <AlertTriangle className="w-5 h-5 text-rose-600 flex-shrink-0 mt-0.5" />
                  <div>
                    <h2 className="font-bold text-base text-rose-800 dark:text-rose-300">
                      Delete My Data (Irreversible)
                    </h2>
                    <p className="text-xs text-rose-700 dark:text-rose-400 mt-1">
                      Permanently deletes your account, candidate profile, all resumes (including soft-deleted copies and revision snapshots), job descriptions, evaluations, optimization sessions, embeddings, and temp files.
                    </p>
                  </div>
                </div>

                {errorMessage && (
                  <div className="text-xs font-semibold text-rose-700 dark:text-rose-300">
                    {errorMessage}
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                  <input
                    type="text"
                    value={confirmText}
                    onChange={(e) => setConfirmText(e.target.value)}
                    placeholder='Type "DELETE" to confirm'
                    className="px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-rose-300 dark:border-rose-800 sm:w-64"
                  />
                  <button
                    onClick={handleDeleteAll}
                    disabled={isDeleting || confirmText.trim().toUpperCase() !== "DELETE"}
                    className="inline-flex items-center justify-center space-x-2 px-5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold disabled:opacity-40"
                  >
                    <Trash2 className="w-4 h-4" />
                    <span>{isDeleting ? "Erasing All Data..." : "Permanently Delete My Data"}</span>
                  </button>
                </div>
              </div>
            </>
          )
        )}
      </div>
    </div>
  );
}
