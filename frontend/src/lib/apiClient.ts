import type {
  AdminUserListResponse,
  AiRecommendResponse,
  ApiCreatePayload,
  ApiEntry,
  ApiErrorEnvelope,
  ApiListResponse,
  ApiStatus,
  ApiUpdatePayload,
  AskApiResponse,
  AuthMethod,
  AuthTokensResponse,
  CheckListResponse,
  DataGovTnSearchResponse,
  DebugAnalysisResponse,
  DefinitionFormat,
  FilterMetadata,
  GoalRecipeResponse,
  RatingEntry,
  RatingListResponse,
  RestDoctorReport,
  SearchRequestItem,
  SearchRequestListResponse,
  SortOption,
  User,
} from "../types/api";

const API_BASE = (() => {
  const explicit = import.meta.env.VITE_API_BASE_URL?.trim();
  if (explicit) return explicit.replace(/\/+$/, "");
  const host = import.meta.env.VITE_API_HOST?.trim();
  if (host) {
    const origin = host.startsWith("http") ? host : `https://${host}`;
    return `${origin.replace(/\/+$/, "")}/api/v1`;
  }
  return "/api/v1";
})();
const ACCESS_TOKEN_KEY = "dalil_access_token";
const REFRESH_TOKEN_KEY = "dalil_refresh_token";
const USER_KEY = "dalil_user";
let inMemoryAccessToken: string | null = null;
let refreshInFlight: Promise<boolean> | null = null;

export class ApiRequestError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function isSafeHttpUrl(rawUrl: string | null | undefined): boolean {
  if (!rawUrl) return false;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

export function isHttpsUrl(rawUrl: string | null | undefined): boolean {
  if (!rawUrl) return false;
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" && Boolean(parsed.hostname);
  } catch {
    return false;
  }
}

export function getStoredUser(): User | null {
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function storeAuthSession(payload: AuthTokensResponse): void {
  inMemoryAccessToken = payload.access_token;
  // Security: keep tokens out of localStorage; session persistence relies on the HttpOnly cookie.
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
  window.localStorage.setItem(USER_KEY, JSON.stringify(payload.user));
}

export function clearAuthSession(): void {
  inMemoryAccessToken = null;
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

function getAccessToken(): string | null {
  return inMemoryAccessToken ?? window.localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function hasAccessToken(): boolean {
  return Boolean(getAccessToken());
}

function getRefreshToken(): string | null {
  return window.localStorage.getItem(REFRESH_TOKEN_KEY);
}

function formatValidationDetails(message: string, details: unknown): string {
  if (!Array.isArray(details) || details.length === 0) {
    return message;
  }
  const items = details
    .map((entry) => {
      if (!entry || typeof entry !== "object") return null;
      const rec = entry as { loc?: unknown[]; msg?: string };
      const locParts = Array.isArray(rec.loc)
        ? rec.loc.filter((part) => part !== "body").map(String)
        : [];
      const field = locParts.length > 0 ? locParts.join(".") : "field";
      return rec.msg ? `${field}: ${rec.msg}` : null;
    })
    .filter((v): v is string => Boolean(v));
  return items.length > 0 ? `${message} (${items.join("; ")})` : message;
}

async function parseErrorResponse(resp: Response): Promise<ApiRequestError> {
  let code = "http_error";
  let message = `Request failed with HTTP ${resp.status}.`;
  let details: unknown;

  try {
    const data = (await resp.json()) as ApiErrorEnvelope;
    if (data?.error) {
      code = data.error.code || code;
      message = formatValidationDetails(
        data.error.message || message,
        data.error.details
      );
      details = data.error.details;
    }
  } catch {
    // Non-JSON error body
  }

  return new ApiRequestError(resp.status, code, message, details);
}

export async function tryRefreshSession(): Promise<boolean> {
  if (refreshInFlight) {
    return refreshInFlight;
  }
  const refreshToken = getRefreshToken();

  refreshInFlight = (async () => {
    try {
      const resp = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-Requested-With": "Dalil-SPA",
        },
        body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {}),
      });
      if (!resp.ok) {
        clearAuthSession();
        return false;
      }
      const tokens = (await resp.json()) as AuthTokensResponse;
      storeAuthSession(tokens);
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & { auth?: boolean; retryOn401?: boolean } = {}
): Promise<T> {
  const { auth = true, retryOn401 = true, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers || {});
  if (!mergedHeaders.has("Content-Type") && rest.body) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getAccessToken();
    if (token) {
      mergedHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      ...rest,
      credentials: "include",
      headers: mergedHeaders,
    });
  } catch {
    throw new ApiRequestError(
      0,
      "network_error",
      "Could not reach the Dalil API server. Please check your connection and try again."
    );
  }

  if (resp.status === 401 && auth && retryOn401 && (getRefreshToken() || getStoredUser())) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return apiFetch<T>(path, { ...options, retryOn401: false });
    }
  }

  if (!resp.ok) {
    throw await parseErrorResponse(resp);
  }

  if (resp.status === 204) {
    return undefined as T;
  }

  return (await resp.json()) as T;
}

export interface ListApisParams {
  q?: string;
  category?: string;
  platform?: string;
  tag?: string;
  environment?: string;
  definitionFormat?: DefinitionFormat | "";
  authMethod?: AuthMethod | "";
  isOfficial?: boolean;
  verifiedOnly?: boolean;
  mine?: boolean;
  status?: ApiStatus | "all";
  sort?: SortOption;
  page?: number;
  pageSize?: number;
}

export const dalilApi = {
  getFilterMeta: () => apiFetch<FilterMetadata>("/meta/filters", { auth: false }),

  listApis: (params: ListApisParams = {}) => {
    const query = new URLSearchParams();
    if (params.q?.trim()) query.set("q", params.q.trim());
    if (params.category) query.set("category", params.category);
    if (params.platform) query.set("platform", params.platform);
    if (params.tag) query.set("tag", params.tag);
    if (params.environment) query.set("environment", params.environment);
    if (params.definitionFormat) query.set("definition_format", params.definitionFormat);
    if (params.authMethod) query.set("auth_method", params.authMethod);
    if (params.isOfficial !== undefined) query.set("is_official", String(params.isOfficial));
    if (params.verifiedOnly) query.set("verified_only", "true");
    if (params.mine) query.set("mine", "true");
    if (params.status) query.set("status", params.status);
    if (params.sort) query.set("sort", params.sort);
    if (params.page) query.set("page", String(params.page));
    if (params.pageSize) query.set("page_size", String(params.pageSize));
    const qs = query.toString();
    return apiFetch<ApiListResponse>(`/apis${qs ? `?${qs}` : ""}`);
  },

  getApiDetail: (slug: string) =>
    apiFetch<ApiEntry>(`/apis/${encodeURIComponent(slug)}`),

  listChecks: (slug: string, page = 1, pageSize = 12) =>
    apiFetch<CheckListResponse>(
      `/apis/${encodeURIComponent(slug)}/checks?page=${page}&page_size=${pageSize}`
    ),

  triggerCheck: (slug: string) =>
    apiFetch<{ check: unknown }>(`/apis/${encodeURIComponent(slug)}/checks`, {
      method: "POST",
    }),

  listRatings: (slug: string, page = 1, pageSize = 12) =>
    apiFetch<RatingListResponse>(
      `/apis/${encodeURIComponent(slug)}/ratings?page=${page}&page_size=${pageSize}`
    ),

  createRating: (slug: string, score: number, comment?: string) =>
    apiFetch<RatingEntry>(`/apis/${encodeURIComponent(slug)}/ratings`, {
      method: "POST",
      body: JSON.stringify({ score, comment: comment?.trim() || null }),
    }),

  updateMyRating: (slug: string, score: number, comment?: string) =>
    apiFetch<RatingEntry>(`/apis/${encodeURIComponent(slug)}/ratings/me`, {
      method: "PATCH",
      body: JSON.stringify({ score, comment: comment?.trim() || null }),
    }),

  deleteMyRating: (slug: string) =>
    apiFetch<void>(`/apis/${encodeURIComponent(slug)}/ratings/me`, {
      method: "DELETE",
    }),

  publishApi: (payload: ApiCreatePayload) =>
    apiFetch<ApiEntry>("/apis", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateApi: (slug: string, payload: ApiUpdatePayload) =>
    apiFetch<ApiEntry>(`/apis/${encodeURIComponent(slug)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteApi: (slug: string) =>
    apiFetch<void>(`/apis/${encodeURIComponent(slug)}`, {
      method: "DELETE",
    }),

  moderateApi: (slug: string, status: "approved" | "rejected") =>
    apiFetch<ApiEntry>(`/apis/${encodeURIComponent(slug)}/moderation`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  listAdminUsers: (page = 1, pageSize = 20) => {
    const qs = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    return apiFetch<AdminUserListResponse>(`/admin/users?${qs.toString()}`);
  },

  updateUserRole: (userId: string, role: "visitor" | "provider" | "admin") =>
    apiFetch<User>(`/admin/users/${encodeURIComponent(userId)}/role`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    }),

  updateUserStatus: (userId: string, isActive: boolean) =>
    apiFetch<User>(`/admin/users/${encodeURIComponent(userId)}/status`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    }),

  login: async (email: string, password: string) => {
    const tokens = await apiFetch<AuthTokensResponse>("/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email, password }),
    });
    storeAuthSession(tokens);
    return tokens;
  },

  register: async (email: string, password: string, fullName?: string) => {
    const tokens = await apiFetch<AuthTokensResponse>("/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify({
        email,
        password,
        full_name: fullName?.trim() || null,
        preferred_lang: "en",
      }),
    });
    storeAuthSession(tokens);
    return tokens;
  },

  logout: async () => {
    try {
      await apiFetch<void>("/auth/logout", { method: "POST", retryOn401: false });
    } catch {
      // Clear local session regardless of server response
    } finally {
      clearAuthSession();
    }
  },

  getMe: () => apiFetch<User>("/auth/me"),

  updateLanguage: (preferredLang: string) =>
    apiFetch<User>("/auth/me", {
      method: "PATCH",
      body: JSON.stringify({ preferred_lang: preferredLang }),
    }),

  changePassword: async (currentPassword: string, newPassword: string) => {
    const tokens = await apiFetch<AuthTokensResponse>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });
    storeAuthSession(tokens);
    return tokens;
  },

  deleteMyAccount: async (password?: string) => {
    await apiFetch<void>("/auth/me", {
      method: "DELETE",
      body: password ? JSON.stringify({ password }) : undefined,
    });
    clearAuthSession();
  },

  requestEmailVerification: () =>
    apiFetch<{ message: string }>("/auth/verify-email/request", {
      method: "POST",
    }),

  confirmEmailVerification: (token: string) =>
    apiFetch<User>("/auth/verify-email/confirm", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ token }),
    }),

  requestPasswordReset: (email: string) =>
    apiFetch<{ message: string }>("/auth/password-reset/request", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email }),
    }),

  confirmPasswordReset: (token: string, newPassword: string) =>
    apiFetch<{ message: string }>("/auth/password-reset/confirm", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ token, new_password: newPassword }),
    }),

  startOAuth: (provider: "google" | "github", redirectUri: string) => {
    const qs = new URLSearchParams({ redirect_uri: redirectUri });
    return apiFetch<{
      provider: string;
      authorization_url: string;
      state: string;
      code_challenge_method: string;
    }>(`/auth/oauth/${provider}/start?${qs.toString()}`, { auth: false });
  },

  completeOAuth: async (
    provider: "google" | "github",
    code: string,
    state: string,
    redirectUri: string
  ) => {
    const tokens = await apiFetch<AuthTokensResponse>(
      `/auth/oauth/${provider}/callback`,
      {
        method: "POST",
        auth: false,
        body: JSON.stringify({ code, state, redirect_uri: redirectUri }),
      }
    );
    storeAuthSession(tokens);
    return tokens;
  },

  recommendApis: (query: string) =>
    apiFetch<AiRecommendResponse>("/ai/recommendations", {
      method: "POST",
      body: JSON.stringify({ query }),
    }),

  createRecipe: (goal: string) =>
    apiFetch<GoalRecipeResponse>("/ai/recipes", {
      method: "POST",
      body: JSON.stringify({ goal }),
    }),

  getRecipe: (id: string) =>
    apiFetch<GoalRecipeResponse>(`/recipes/${encodeURIComponent(id)}`),

  askAboutApi: (slug: string, question: string) =>
    apiFetch<AskApiResponse>(`/ai/apis/${encodeURIComponent(slug)}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  debugRequest: (requestText: string, errorText: string, apiSlug?: string) =>
    apiFetch<DebugAnalysisResponse>("/ai/debug-analyses", {
      method: "POST",
      body: JSON.stringify({
        request_text: requestText,
        error_text: errorText,
        api_slug: apiSlug || null,
      }),
    }),

  searchDataGovTn: (query: string, rows = 8) => {
    const qs = new URLSearchParams({ q: query, rows: String(rows) });
    return apiFetch<DataGovTnSearchResponse>(`/data-gov-tn/datasets?${qs.toString()}`, {
      auth: false,
    });
  },

  runRestDoctor: (slug: string) =>
    apiFetch<{ slug: string; rest_doctor_report: RestDoctorReport }>(
      `/apis/${encodeURIComponent(slug)}/rest-doctor`,
      { method: "POST" }
    ),

  listSearchRequests: (
    statusFilter: "open" | "fulfilled" | "all" = "open",
    page = 1,
    pageSize = 20
  ) => {
    const qs = new URLSearchParams({
      status: statusFilter,
      page: String(page),
      page_size: String(pageSize),
    });
    return apiFetch<SearchRequestListResponse>(`/search-requests?${qs.toString()}`);
  },

  createSearchRequest: (queryText: string) =>
    apiFetch<SearchRequestItem>("/search-requests", {
      method: "POST",
      body: JSON.stringify({ query_text: queryText }),
    }),

  voteSearchRequest: (requestId: string) =>
    apiFetch<SearchRequestItem>(
      `/search-requests/${encodeURIComponent(requestId)}/votes`,
      { method: "POST" }
    ),

  updateSearchRequest: (
    requestId: string,
    status: "open" | "fulfilled",
    fulfilledApiSlug?: string
  ) =>
    apiFetch<SearchRequestItem>(
      `/search-requests/${encodeURIComponent(requestId)}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          status,
          fulfilled_api_slug: fulfilledApiSlug?.trim() || null,
        }),
      }
    ),
};
