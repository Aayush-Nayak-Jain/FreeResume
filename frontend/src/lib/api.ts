import { HealthStatus, ReadinessStatus } from "../types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function fetchHealth(): Promise<HealthStatus> {
  try {
    const res = await fetch(`${API_BASE_URL}/health`, {
      cache: "no-store",
    });
    if (!res.ok) {
      throw new Error(`Health check failed with HTTP ${res.status}`);
    }
    return await res.json();
  } catch (err: any) {
    return {
      status: "unreachable",
      app_name: "FreeResume",
      version: "0.1.0",
      environment: "local",
      llm_provider: "ollama",
      llm_model: "offline",
      timestamp: new Date().toISOString(),
    };
  }
}

export async function fetchReadiness(): Promise<ReadinessStatus> {
  try {
    const res = await fetch(`${API_BASE_URL}/health/ready`, {
      cache: "no-store",
    });
    if (!res.ok) {
      throw new Error(`Readiness check failed with HTTP ${res.status}`);
    }
    return await res.json();
  } catch (err: any) {
    return {
      status: "offline",
      database_configured: false,
      redis_configured: false,
      ai_gateway_mode: "disconnected",
      checks: {
        database: "disconnected",
        redis: "disconnected",
        ai_gateway: {
          provider: "ollama",
          configured: false,
          timeout_seconds: 30,
          circuit_breaker_threshold: 3,
        },
        embeddings: {
          model: "all-MiniLM-L6-v2",
          dimension: 384,
        },
      },
      timestamp: new Date().toISOString(),
    };
  }
}

export async function parseResume(
  file: File,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${API_BASE_URL}/resumes/parse`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to parse document. Please check the file format.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while parsing resume document.",
    };
  }
}

export async function uploadAndCreateResume(
  file: File,
  title: string | undefined,
  isMaster: boolean,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const formData = new FormData();
    formData.append("file", file);
    if (title) formData.append("title", title);
    formData.append("is_master", String(isMaster));

    const res = await fetch(`${API_BASE_URL}/resumes/upload-and-create`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      body: formData,
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to upload and create resume.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while uploading resume document.",
    };
  }
}

// Module 5: Job Description API Methods
export async function analyzeJobDescription(
  rawText: string,
  title?: string,
  company?: string,
  weightsConfig?: any,
  token?: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const res = await fetch(`${API_BASE_URL}/jobs/analyze`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        raw_text: rawText,
        title: title || undefined,
        company: company || undefined,
        weights_config: weightsConfig || undefined,
      }),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to analyze job description.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while analyzing job description.",
    };
  }
}

export async function createJobDescription(
  rawText: string,
  title?: string,
  company?: string,
  weightsConfig?: any,
  token?: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const res = await fetch(`${API_BASE_URL}/jobs`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        raw_text: rawText,
        title: title || undefined,
        company: company || undefined,
        weights_config: weightsConfig || undefined,
      }),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to save job description.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while saving job description.",
    };
  }
}

export async function listJobDescriptions(
  token: string
): Promise<{ success: boolean; data?: any[]; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/jobs`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to list job descriptions.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching job descriptions.",
    };
  }
}

export async function getJobDescription(
  id: string,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/jobs/${id}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to get job description details.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching job description details.",
    };
  }
}

export async function deleteJobDescription(
  id: string,
  token: string
): Promise<{ success: boolean; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/jobs/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok && res.status !== 204) {
      const result = await res.json();
      return {
        success: false,
        error: result.detail || "Failed to delete job description.",
      };
    }

    return { success: true };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while deleting job description.",
    };
  }
}



// =============================================================================
// AI Evaluation Engine API Endpoints (Module 6 / Phase 5)
// =============================================================================

export async function evaluateResume(
  payload: any,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/evaluations/evaluate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "AI Evaluation failed. Please try again.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while running AI evaluation.",
    };
  }
}

export async function listEvaluations(
  token: string,
  limit: number = 20,
  offset: number = 0
): Promise<{ success: boolean; data?: any[]; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/evaluations?limit=${limit}&offset=${offset}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to fetch evaluations.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching evaluations.",
    };
  }
}

export async function getEvaluation(
  id: string,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/evaluations/${id}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to fetch evaluation report.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching evaluation report.",
    };
  }
}

export async function deleteEvaluation(
  id: string,
  token: string
): Promise<{ success: boolean; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/evaluations/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok && res.status !== 204) {
      const result = await res.json();
      return {
        success: false,
        error: result.detail || "Failed to delete evaluation report.",
      };
    }

    return { success: true };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while deleting evaluation report.",
    };
  }
}

// =============================================================================
// Resume Optimization API Endpoints (Module 7 / Phase 6)
// =============================================================================

export async function generateOptimizations(
  payload: any,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations/generate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to generate optimization suggestions.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while generating optimizations.",
    };
  }
}

export async function listOptimizations(
  token: string,
  limit: number = 20,
  offset: number = 0
): Promise<{ success: boolean; data?: any[]; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations?limit=${limit}&offset=${offset}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to fetch optimization sessions.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching optimization sessions.",
    };
  }
}

export async function getOptimization(
  id: string,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations/${id}`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to fetch optimization session.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching optimization session.",
    };
  }
}

export async function reviewOptimizations(
  id: string,
  decisions: Array<{ suggestion_id: string; decision: string; custom_text?: string }>,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations/${id}/review`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ decisions }),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to record review decisions.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while recording review decisions.",
    };
  }
}

export async function applyOptimizations(
  id: string,
  payload: {
    approved_suggestion_ids?: string[];
    custom_texts?: Record<string, string>;
    create_new_resume?: boolean;
    new_resume_title?: string;
  },
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations/${id}/apply`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to apply optimizations.",
      };
    }

    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while applying optimizations.",
    };
  }
}

export async function deleteOptimization(
  id: string,
  token: string
): Promise<{ success: boolean; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/optimizations/${id}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!res.ok && res.status !== 204) {
      const result = await res.json();
      return {
        success: false,
        error: result.detail || "Failed to delete optimization session.",
      };
    }

    return { success: true };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while deleting optimization session.",
    };
  }
}

export async function listResumes(
  token: string
): Promise<{ success: boolean; data?: any[]; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/resumes`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });
    const result = await res.json();
    if (!res.ok) {
      return {
        success: false,
        error: result.detail || "Failed to list resumes.",
      };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return {
      success: false,
      error: err.message || "Network error while fetching resumes.",
    };
  }
}

// =============================================================================
// Multi-Version Resume Intelligence API Endpoints (Module 10 / Phase 7)
// =============================================================================

export async function generateRoleVersion(
  payload: {
    target_role: string;
    title?: string;
    job_description_id?: string;
    raw_jd_text?: string;
    master_resume_id?: string;
  },
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/versions/generate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to generate role version." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error generating version." };
  }
}

export async function compareVersions(
  payload: {
    job_description_id?: string;
    raw_jd_text?: string;
    resume_ids?: string[];
    fit_threshold?: number;
  },
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/versions/compare`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to compare versions." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error comparing versions." };
  }
}

export async function checkVersionsConsistency(
  resumeIds: string[] | undefined,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/versions/consistency-check`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ resume_ids: resumeIds }),
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Consistency check failed." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error during consistency check." };
  }
}

export async function getResumeHistory(
  resumeId: string,
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/versions/${resumeId}/history`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to load version history." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error loading version history." };
  }
}

export async function diffVersions(
  payload: {
    left_resume_id: string;
    right_resume_id?: string;
    left_version_number?: number;
    right_version_number?: number;
  },
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/versions/diff`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to diff versions." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error computing diff." };
  }
}

// =============================================================================
// Privacy & Data Erasure API Endpoints (Module 8 / Phase 8)
// =============================================================================

export async function getPrivacySummary(
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/users/me/privacy`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to fetch privacy summary." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error fetching privacy summary." };
  }
}

export async function deleteMyData(
  token: string
): Promise<{ success: boolean; data?: any; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/users/me`, {
      method: "DELETE",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ confirm_permanent_deletion: true }),
    });
    const result = await res.json();
    if (!res.ok) {
      return { success: false, error: result.detail || "Failed to delete user data." };
    }
    return { success: true, data: result };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error deleting user data." };
  }
}

// =============================================================================
// ATS-Safe Resume Export API Endpoints (Module 9 / Phase 9)
// =============================================================================

export async function exportResumePreview(
  format: "pdf" | "docx" | "print",
  payload: Record<string, any>,
  token: string
): Promise<{ success: boolean; blob?: Blob; html?: string; error?: string }> {
  try {
    const res = await fetch(`${API_BASE_URL}/resumes/export-preview?format=${format}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errJson = await res.json().catch(() => ({}));
      return { success: false, error: errJson.detail || "Export failed." };
    }

    if (format === "print") {
      return { success: true, html: await res.text() };
    }
    return { success: true, blob: await res.blob() };
  } catch (err: any) {
    return { success: false, error: err.message || "Network error during export." };
  }
}
