import { StrictMode } from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";
import { I18nProvider } from "../i18n";
import type { ApiEntry, CheckEntry, FilterMetadata, User } from "../types/api";

const FILTER_META: FilterMetadata = {
  categories: ["Payments & FinTech", "Government & Open Data", "Logistics & Delivery"],
  definition_formats: ["openapi", "blueprint", "raml", "wadl", "discovery", "other"],
  platforms: ["web", "mobile", "cloud", "iot", "government", "all"],
  environments: ["production", "sandbox", "both"],
  auth_methods: ["none", "api_key", "basic", "hmac", "oauth2"],
  tags: ["ckan", "fintech", "payments"],
  languages: ["en", "fr", "ar", "es", "it"],
};

const LIVE_API: ApiEntry = {
  id: "api-1",
  owner_id: "owner-1",
  name: "Tunisia National Open Data Portal (CKAN)",
  slug: "tunisia-open-data-ckan",
  description:
    "Official national open data catalog of Tunisia (data.gov.tn) powered by CKAN v3. Search public datasets and read metadata via package_list.",
  base_url: "https://catalog.data.gov.tn",
  definition_url: "https://catalog.data.gov.tn/api/3/action/package_list",
  definition_format: "other",
  is_official: true,
  logo_url: null,
  category: "Government & Open Data",
  platform: "web",
  environment: "production",
  tags: ["ckan", "open data"],
  auth_method: "none",
  auth_passport: {
    method: "none",
    notes: "Public read-only CKAN Action API.",
    sample_code: {
      curl: 'curl -sS -X GET "https://catalog.data.gov.tn/api/3/action/package_list"',
      python: 'import httpx\nhttpx.get("https://catalog.data.gov.tn/api/3/action/package_list")',
    },
    warnings: ["No official machine-readable OpenAPI spec published."],
  },
  rest_doctor_report: {
    status: "analyzed",
    spec_version: "3.0.3",
    endpoint_count: 2,
    score: 80,
    max_score: 100,
    summary: "Score 80/100 across 5 static REST checks.",
    reasons: ["HTTPS Transport Security (20/20): All declared URLs use https://."],
    checks: [
      {
        id: "https_only",
        label: "HTTPS Transport Security",
        status: "pass",
        points: 20,
        max_points: 20,
        reason: "All declared URLs use https://.",
      },
      {
        id: "status_codes",
        label: "Explicit HTTP Status Codes",
        status: "fail",
        points: 0,
        max_points: 20,
        reason: "Missing explicit 4xx error responses.",
      },
    ],
  },
  status: "approved",
  is_verified_source: true,
  source_reference: "https://catalog.data.gov.tn/api/3/action/package_list",
  github_repo: null,
  github_activity: {},
  avg_rating: 4.5,
  rating_count: 2,
  uptime_pct: 100.0,
  avg_latency_ms: 420,
  check_count: 2,
  latest_result_kind: "live_api_responded",
  time_window: {
    first_checked_at: "2026-12-27T10:00:00+00:00",
    last_checked_at: "2026-12-27T12:00:00+00:00",
    window_seconds: 7200,
  },
  created_at: "2026-12-27T10:00:00+00:00",
  updated_at: "2026-12-27T12:00:00+00:00",
  _links: {},
};

const DOCS_API: ApiEntry = {
  ...LIVE_API,
  id: "api-2",
  name: "Flouci Payment API",
  slug: "flouci-payment-api",
  description:
    "Tunisian mobile wallet and card payment gateway licensed by the Central Bank of Tunisia for merchant payment links and verification.",
  base_url: "https://developers.flouci.com",
  definition_url: "https://flouci.mintlify.site/introduction",
  category: "Payments & FinTech",
  environment: "both",
  tags: ["payments", "fintech"],
  auth_method: "api_key",
  auth_passport: {
    method: "api_key",
    header: "Authorization: Bearer <PUBLIC_KEY>:<PRIVATE_KEY>",
    warnings: ["Keep PRIVATE_KEY strictly on your backend server."],
  },
  avg_rating: null,
  rating_count: 0,
  uptime_pct: null,
  avg_latency_ms: null,
  check_count: 1,
  latest_result_kind: "documentation_reachable",
};

const CHECK_SAMPLE: CheckEntry = {
  id: "chk-1",
  api_id: "api-1",
  target_url: "https://catalog.data.gov.tn/api/3/action/package_list",
  http_method: "GET",
  is_up: true,
  result_kind: "live_api_responded",
  status_code: 200,
  latency_ms: 420,
  content_type: "application/json",
  what_tested:
    "GET https://catalog.data.gov.tn/api/3/action/package_list returned HTTP 200 (application/json) in 420ms. Proves the live API responded over HTTPS.",
  error_message: null,
  checked_at: "2026-12-27T12:00:00+00:00",
};

function renderApp(initialPath = "/") {
  return render(
    <I18nProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </I18nProvider>
  );
}

function mockJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Dalil Frontend (Step 7)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders Dalil promise, loading state, honest proof/rating cards, grid/list toggle, filters & empty state", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith("/api/v1/meta/filters")) {
        return mockJsonResponse(FILTER_META);
      }
      if (url.startsWith("/api/v1/apis")) {
        if (url.includes("q=missingxyz")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        return mockJsonResponse({
          items: [LIVE_API, DOCS_API],
          total: 2,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      return mockJsonResponse({}, 404);
    });
    vi.stubGlobal("fetch", fetchMock);

    renderApp("/");

    // Loading skeleton renders initially
    expect(screen.getByRole("status", { name: /Loading Tunisian API catalog/i })).toBeInTheDocument();

    // Dalil core promise & API cards appear cleanly
    expect(
      await screen.findByRole("heading", {
        name: /Tell us what you want to build in Tunisia\. We give you the APIs, proof that they work, and a way for you to use them\./i,
      })
    ).toBeInTheDocument();

    expect(await screen.findByText("Tunisia National Open Data Portal (CKAN)")).toBeInTheDocument();
    expect(screen.getByText("Flouci Payment API")).toBeInTheDocument();

    // Honest proof & rating states: real uptime vs docs no-uptime vs "No ratings yet"
    expect(screen.getByText("100% uptime")).toBeInTheDocument();
    expect(screen.getByText("Documentation reachable")).toBeInTheDocument();
    expect(screen.getByText("No uptime % (docs only)")).toBeInTheDocument();
    expect(screen.getByText("No ratings yet")).toBeInTheDocument();
    expect(screen.getByText("4.5")).toBeInTheDocument();

    // Grid/List view toggle
    const resultsBox = screen.getByTestId("catalog-results");
    expect(resultsBox).toHaveAttribute("data-layout", "grid");
    await user.click(screen.getByRole("button", { name: /List view/i }));
    expect(screen.getByTestId("catalog-results")).toHaveAttribute("data-layout", "list");

    // Dropdown filters + sort trigger catalog queries
    await user.selectOptions(screen.getByLabelText("Category"), "Payments & FinTech");
    await user.selectOptions(screen.getByLabelText("Sort by"), "rating");
    await waitFor(() => {
      const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
      expect(
        calledUrls.some(
          (u) => u.includes("category=Payments") && u.includes("sort=rating")
        )
      ).toBe(true);
    });

    // Empty state + clear filters reset
    const searchInput = screen.getByRole("searchbox");
    await user.type(searchInput, "missingxyz");
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("No matching Tunisian APIs found")).toBeInTheDocument();
    const clearButtons = screen.getAllByRole("button", { name: /Clear filters/i });
    expect(clearButtons.length).toBeGreaterThanOrEqual(1);
    await user.click(clearButtons[clearButtons.length - 1]);
    expect(await screen.findByText("Flouci Payment API")).toBeInTheDocument();
  });

  it("shows accessible error banner with retry when catalog fetch fails", async () => {
    const user = userEvent.setup();
    let fail = true;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (fail) {
          return mockJsonResponse(
            { error: { code: "service_down", message: "Backend unavailable." } },
            503
          );
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unavailable.");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Tunisia National Open Data Portal (CKAN)")).toBeInTheDocument();
  });

  it("renders detail page with Proof history, copyable snippets, and rating submission", async () => {
    const user = userEvent.setup();
    const providerUser: User = {
      id: "user-2",
      email: "dev@dalil.tn",
      full_name: "Dev",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    window.localStorage.setItem("dalil_access_token", "tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(providerUser));

    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") return mockJsonResponse(providerUser);
      if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
      if (url === "/api/v1/apis/tunisia-open-data-ckan") return mockJsonResponse(LIVE_API);
      if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/checks")) {
        return mockJsonResponse({
          items: [CHECK_SAMPLE],
          total: 1,
          check_count: 1,
          latest_result_kind: "live_api_responded",
          time_window: LIVE_API.time_window,
          uptime_pct: 100.0,
          avg_latency_ms: 420,
          github_repo: null,
          github_activity: {},
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/ratings")) {
        if (init?.method === "POST") {
          return mockJsonResponse(
            {
              id: "rat-1",
              api_id: "api-1",
              user_id: "user-2",
              score: 5,
              comment: "Fast CKAN responses.",
              created_at: "2026-12-27T12:10:00+00:00",
            },
            201
          );
        }
        return mockJsonResponse({
          items: [],
          total: 0,
          rating_count: 0,
          avg_rating: null,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      return mockJsonResponse({}, 404);
    });
    vi.stubGlobal("fetch", fetchMock);

    renderApp("/apis/tunisia-open-data-ckan");

    expect(
      await screen.findByRole("heading", { name: "Tunisia National Open Data Portal (CKAN)" })
    ).toBeInTheDocument();
    expect(screen.getByText(/GET https:\/\/catalog\.data\.gov\.tn\/api\/3\/action\/package_list returned HTTP 200/i)).toBeInTheDocument();
    expect(screen.getAllByText("Live API verified").length).toBeGreaterThanOrEqual(2);
    expect(screen.queryByText("live_api_responded")).not.toBeInTheDocument();

    // Switch snippet tabs and copy
    await user.click(screen.getByRole("tab", { name: "Python (httpx)" }));
    expect(screen.getByText(/import httpx/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Copy snippet" }));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("import httpx"));
    expect(await screen.findByText("Copied!")).toBeInTheDocument();

    // Submit a rating
    await user.type(screen.getByLabelText("Comment (optional)"), "Fast CKAN responses.");
    await user.click(screen.getByRole("button", { name: "Submit rating" }));
    expect(await screen.findByText(/Your rating has been recorded/i)).toBeInTheDocument();
  });

  it("supports sign-in, publish validation/submission, and admin moderation", async () => {
    const user = userEvent.setup();
    const adminUser: User = {
      id: "admin-1",
      email: "admin@dalil.tn",
      full_name: "Admin",
      role: "admin",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };

    let moderatedStatus: "pending" | "approved" = "pending";
    const pendingApi: ApiEntry = {
      ...LIVE_API,
      id: "api-pending",
      name: "New Tunisian Payment API",
      slug: "new-tunisian-payment-api",
      status: "pending",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/v1/auth/login") {
          return mockJsonResponse({
            access_token: "adm-tok",
            refresh_token: "adm-ref",
            token_type: "bearer",
            expires_in: 900,
            user: adminUser,
            _links: {},
          });
        }
        if (url === "/api/v1/auth/me") return mockJsonResponse(adminUser);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/apis" && init?.method === "POST") {
          return mockJsonResponse(pendingApi, 201);
        }
        if (url.startsWith("/api/v1/apis?") && url.includes("status=pending")) {
          return mockJsonResponse({
            items: moderatedStatus === "pending" ? [pendingApi] : [],
            total: moderatedStatus === "pending" ? 1 : 0,
            page: 1,
            page_size: 50,
            total_pages: 1,
            _links: {},
          });
        }
        if (url === "/api/v1/apis/new-tunisian-payment-api/moderation") {
          moderatedStatus = "approved";
          return mockJsonResponse({ ...pendingApi, status: "approved" });
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    renderApp("/auth");

    await user.type(screen.getByLabelText("Email address"), "admin@dalil.tn");
    await user.type(screen.getByLabelText("Password"), "AdminSecurePass123");
    await user.click(screen.getByRole("button", { name: "Sign In" }));

    // Header now shows admin email & Admin Approval link
    expect(await screen.findByText("admin@dalil.tn")).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: /Publish API/i }));

    // Client-side validation rejects non-HTTPS URLs before hitting API
    await user.type(screen.getByLabelText("API name"), "New Tunisian Payment API");
    await user.type(
      screen.getByLabelText(/Definition or primary HTTPS endpoint URL/i),
      "http://insecure.example.tn/openapi.json"
    );
    await user.type(screen.getByLabelText(/Detailed description/i), "Too short");
    await user.click(screen.getByRole("button", { name: /Submit for Admin Approval/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/valid https:\/\//i);

    // Live 150-char counter rejects short description cleanly
    await user.clear(screen.getByLabelText(/Definition or primary HTTPS endpoint URL/i));
    await user.type(
      screen.getByLabelText(/Definition or primary HTTPS endpoint URL/i),
      "https://pay.example.tn/openapi.json"
    );
    await user.click(screen.getByRole("button", { name: /Submit for Admin Approval/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 150/i);

    // Valid >= 150 char description succeeds -> Pending admin approval
    const longDesc =
      "A comprehensive Tunisian merchant payment API offering instant mobile wallet checkout, card payments, refund webhooks, and full sandbox testing across Tunisia.";
    await user.clear(screen.getByLabelText(/Detailed description/i));
    await user.type(screen.getByLabelText(/Detailed description/i), longDesc);
    await user.click(screen.getByRole("button", { name: /Submit for Admin Approval/i }));
    expect(await screen.findByText(/API submitted for admin approval/i)).toBeInTheDocument();

    // Admin Approval workflow
    await user.click(within(nav).getByRole("link", { name: /Admin Approval/i }));
    expect(await screen.findByText("New Tunisian Payment API")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Approve" }));
    expect(await screen.findByText(/marked as approved/i)).toBeInTheDocument();
  });

  it("supports AI side panel Goal-to-Stack, data.gov.tn search, Ask-API, and redacted Debugger", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/apis/tunisia-open-data-ckan") return mockJsonResponse(LIVE_API);
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/checks")) {
          return mockJsonResponse({
            items: [CHECK_SAMPLE],
            total: 1,
            check_count: 1,
            latest_result_kind: "live_api_responded",
            time_window: LIVE_API.time_window,
            uptime_pct: 100.0,
            avg_latency_ms: 420,
            github_repo: null,
            github_activity: {},
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/ratings")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            rating_count: 0,
            avg_rating: null,
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        if (url === "/api/v1/ai/recipes") {
          return mockJsonResponse(
            {
              id: "rec-1",
              goal: "a delivery app with online payment",
              summary: "Ordered 2-step architecture from Dalil catalog.",
              steps: [
                {
                  step_number: 1,
                  title: "Integrate Tunisian Municipality API",
                  api_slug: "tunisia-open-data-ckan",
                  api_name: "Tunisia National Open Data Portal (CKAN)",
                  reason: "Live API verified (100.0% uptime).",
                  starter_code: 'curl -sS -X GET "https://catalog.data.gov.tn/api/3/action/package_list"',
                },
              ],
              generation_mode: "fallback",
              fallback_reason: "no_api_key",
              model: "deterministic-fallback",
              redacted_types: [],
              created_at: "2026-12-27T17:00:00+00:00",
              _links: {},
            },
            201
          );
        }
        if (url.startsWith("/api/v1/data-gov-tn/datasets")) {
          return mockJsonResponse({
            query: "transport",
            count: 1,
            source: "https://catalog.data.gov.tn/api/3/action/package_search",
            items: [
              {
                id: "ds-1",
                name: "transport-tunisia",
                title: "Public Transport Routes Tunisia",
                notes: "Official schedules dataset.",
                organization: "Ministry of Transport",
                tags: ["transport"],
                resources: [{ name: "routes.csv", format: "CSV", url: "https://catalog.data.gov.tn/routes.csv" }],
                portal_url: "https://catalog.data.gov.tn/dataset/transport-tunisia",
              },
            ],
          });
        }
        if (url === "/api/v1/ai/apis/tunisia-open-data-ckan/ask") {
          return mockJsonResponse(
            {
              api_slug: "tunisia-open-data-ckan",
              api_name: "Tunisia National Open Data Portal (CKAN)",
              question: "How do I authenticate?",
              answer: "Authentication method is `none`.",
              warnings: [],
              generation_mode: "fallback",
              fallback_reason: "no_api_key",
              model: "deterministic-fallback",
              redacted_types: [],
            },
            201
          );
        }
        if (url === "/api/v1/ai/debug-analyses") {
          return mockJsonResponse(
            {
              summary: "Analyzed sanitized request: found 1 likely cause(s).",
              likely_causes: ["Missing or invalid credentials."],
              suggested_fixes: ["Check Auth Passport headers."],
              redacted_request: 'curl -H "Authorization: Bearer [REDACTED_AUTH]"',
              redacted_error: "HTTP 401",
              redacted_types: ["authorization_header"],
              generation_mode: "fallback",
              fallback_reason: "no_api_key",
              model: "deterministic-fallback",
            },
            201
          );
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    renderApp("/apis/tunisia-open-data-ckan");

    // Ask about this API
    await user.click(await screen.findByRole("button", { name: "How do I authenticate?" }));
    expect(await screen.findByText(/Authentication method is `none`/i)).toBeInTheDocument();

    // Debug Assistant with secret redaction
    await user.type(
      screen.getByLabelText(/Request \(method, URL, headers, or payload\)/i),
      'curl -H "Authorization: Bearer secret123"'
    );
    await user.type(screen.getByLabelText(/Error status or message/i), "HTTP 401");
    await user.click(screen.getByRole("button", { name: /Analyze & Fix Error/i }));
    expect(await screen.findByText(/Redacted sensitive fields before analysis/i)).toBeInTheDocument();
    expect(screen.getByText(/authorization_header/i)).toBeInTheDocument();

    // Copy MCP Setup button on Detail page
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    await user.click(screen.getByRole("button", { name: "Copy MCP Setup" }));
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("/mcp"));
    expect(await screen.findByText("Copied!")).toBeInTheDocument();

    // Open AI & Open Data side panel
    await user.click(screen.getByRole("button", { name: /AI & Open Data/i }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: /Try: a delivery app with online payment/i }));
    expect(await within(dialog).findByText(/Integrate Tunisian Municipality API/i)).toBeInTheDocument();
    expect(within(dialog).getByText("Deterministic fallback")).toBeInTheDocument();

    // Switch to MCP Setup tab inside drawer
    await user.click(within(dialog).getByRole("tab", { name: /MCP Setup/i }));
    expect(within(dialog).getByText("Read-only")).toBeInTheDocument();

    // Switch to data.gov.tn tab
    await user.click(within(dialog).getByRole("tab", { name: /data\.gov\.tn/i }));
    await user.type(within(dialog).getByPlaceholderText(/transport, budget/i), "transport");
    await user.click(within(dialog).getByRole("button", { name: /Search datasets/i }));
    expect(await within(dialog).findByText("Public Transport Routes Tunisia")).toBeInTheDocument();
  });

  it("renders REST Doctor reasons, auto-captures zero-result searches, and supports Missing-API upvotes", async () => {
    const user = userEvent.setup();
    const providerUser: User = {
      id: "user-3",
      email: "board@dalil.tn",
      full_name: "Board User",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    window.localStorage.setItem("dalil_access_token", "tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(providerUser));

    let votes = 2;
    let voted = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") return mockJsonResponse(providerUser);
      if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
      if (url === "/api/v1/apis/tunisia-open-data-ckan") return mockJsonResponse(LIVE_API);
      if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/checks")) {
        return mockJsonResponse({
          items: [CHECK_SAMPLE],
          total: 1,
          check_count: 1,
          latest_result_kind: "live_api_responded",
          time_window: LIVE_API.time_window,
          uptime_pct: 100.0,
          avg_latency_ms: 420,
          github_repo: null,
          github_activity: {},
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/ratings")) {
        return mockJsonResponse({
          items: [],
          total: 0,
          rating_count: 0,
          avg_rating: null,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      if (url.startsWith("/api/v1/apis?") && url.includes("q=steg")) {
        return mockJsonResponse({
          items: [],
          total: 0,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      }
      if (url === "/api/v1/search-requests" && init?.method === "POST") {
        return mockJsonResponse(
          {
            id: "req-steg",
            query_text: "steg billing",
            votes: 1,
            status: "open",
            fulfilled_api_id: null,
            fulfilled_api_slug: null,
            fulfilled_api_name: null,
            user_has_voted: true,
            created_at: "2026-12-27T17:00:00+00:00",
            _links: {},
          },
          201
        );
      }
      if (url.startsWith("/api/v1/search-requests/req-1/votes") && init?.method === "POST") {
        votes += 1;
        voted = true;
        return mockJsonResponse(
          {
            id: "req-1",
            query_text: "Tunisair flight status",
            votes,
            status: "open",
            fulfilled_api_id: null,
            fulfilled_api_slug: null,
            fulfilled_api_name: null,
            user_has_voted: true,
            created_at: "2026-12-27T17:00:00+00:00",
            _links: {},
          },
          201
        );
      }
      if (url.startsWith("/api/v1/search-requests")) {
        return mockJsonResponse({
          items: [
            {
              id: "req-1",
              query_text: "Tunisair flight status",
              votes,
              status: "open",
              fulfilled_api_id: null,
              fulfilled_api_slug: null,
              fulfilled_api_name: null,
              user_has_voted: voted,
              created_at: "2026-12-27T17:00:00+00:00",
              _links: {},
            },
          ],
          total: 1,
          page: 1,
          page_size: 20,
          total_pages: 1,
          _links: {},
        });
      }
      return mockJsonResponse({
        items: [LIVE_API],
        total: 1,
        page: 1,
        page_size: 12,
        total_pages: 1,
        _links: {},
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    // 1. Detail page renders REST Doctor score + explicit reasons
    renderApp("/apis/tunisia-open-data-ckan");
    expect(await screen.findByText("80 / 100")).toBeInTheDocument();
    expect(screen.getByText("All declared URLs use https://.")).toBeInTheDocument();
    expect(screen.getByText("Missing explicit 4xx error responses.")).toBeInTheDocument();

    // 2. Zero-result search does NOT auto-submit; clicking "Request this API" records it cleanly
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: "Catalog" }));
    await user.type(await screen.findByRole("searchbox"), "steg billing");
    await user.click(screen.getByRole("button", { name: "Search" }));
    const reqBtn = await screen.findByRole("button", { name: "Request this API" });
    expect(
      fetchMock.mock.calls.some(
        ([callUrl, callInit]) =>
          String(callUrl) === "/api/v1/search-requests" &&
          (callInit as RequestInit | undefined)?.method === "POST"
      )
    ).toBe(false);
    await user.click(reqBtn);
    expect(
      await screen.findByText(/zero-result search was recorded on the Missing-API Board/i)
    ).toBeInTheDocument();

    // 3. Missing-API Board page upvoting
    await user.click(within(nav).getByRole("link", { name: "Missing APIs" }));
    expect(await screen.findByText("Tunisair flight status")).toBeInTheDocument();
    expect(screen.getByText("2 votes")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Upvote" }));
    expect(await screen.findByText("3 votes")).toBeInTheDocument();
  });

  it("switches across all 5 languages (including Arabic RTL) and supports OAuth PKCE callback", async () => {
    const user = userEvent.setup();
    const oauthUser: User = {
      id: "user-oauth",
      email: "oauth-dev@dalil.tn",
      full_name: "OAuth Dev",
      role: "provider",
      oauth_provider: "google",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/auth/oauth/google/callback" && init?.method === "POST") {
          return mockJsonResponse({
            access_token: "oauth-tok",
            refresh_token: "oauth-ref",
            token_type: "bearer",
            expires_in: 900,
            user: oauthUser,
            _links: {},
          });
        }
        if (url === "/api/v1/auth/me") return mockJsonResponse(oauthUser);
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    renderApp("/");

    const langSelect = await screen.findByLabelText("Language");

    // French
    await user.selectOptions(langSelect, "fr");
    expect(
      await screen.findByRole("heading", {
        name: /Dites-nous ce que vous voulez construire en Tunisie/i,
      })
    ).toBeInTheDocument();
    expect(document.documentElement).toHaveAttribute("dir", "ltr");

    // Arabic -> RTL enabled automatically + category/filter labels translated
    await user.selectOptions(screen.getByLabelText("Langue"), "ar");
    expect(document.documentElement).toHaveAttribute("dir", "rtl");
    expect(document.documentElement).toHaveAttribute("lang", "ar");
    expect(
      await screen.findByRole("heading", {
        name: /أخبرنا بما تريد بناءه في تونس/i,
      })
    ).toBeInTheDocument();
    expect(
      (await screen.findAllByText("الحكومة والبيانات المفتوحة")).length
    ).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("تصفية")).toBeInTheDocument();
    expect(screen.getByText("شبكة")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "الويب" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "الإنتاج" })).toBeInTheDocument();

    // Spanish
    await user.selectOptions(screen.getByLabelText("اللغة"), "es");
    expect(document.documentElement).toHaveAttribute("dir", "ltr");
    expect(
      await screen.findByRole("heading", {
        name: /Dinos qué quieres construir en Túnez/i,
      })
    ).toBeInTheDocument();

    // Italian
    await user.selectOptions(screen.getByLabelText("Idioma"), "it");
    expect(
      await screen.findByRole("heading", {
        name: /Dicci cosa vuoi costruire in Tunisia/i,
      })
    ).toBeInTheDocument();

    // Back to English
    await user.selectOptions(screen.getByLabelText("Lingua"), "en");
    expect(document.documentElement).toHaveAttribute("lang", "en");

    // OAuth callback completes sign-in cleanly
    renderApp("/auth/callback/google?code=google_code_1&state=valid_state_123456");
    expect(await screen.findByText("oauth-dev@dalil.tn")).toBeInTheDocument();
  });

  it("supports My Submissions page with status, edit link, and delete", async () => {
    const user = userEvent.setup();
    const ownerUser: User = {
      id: "user-mine",
      email: "mine@dalil.tn",
      full_name: "Mine Owner",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    window.localStorage.setItem("dalil_access_token", "mine-tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(ownerUser));

    let items: ApiEntry[] = [
      {
        ...LIVE_API,
        id: "api-mine-1",
        owner_id: "user-mine",
        name: "My Pending Tunisian API",
        slug: "my-pending-api",
        status: "pending",
      },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/v1/auth/me") return mockJsonResponse(ownerUser);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url.startsWith("/api/v1/apis?") && url.includes("mine=true")) {
          return mockJsonResponse({
            items,
            total: items.length,
            page: 1,
            page_size: 50,
            total_pages: 1,
            _links: {},
          });
        }
        if (url === "/api/v1/apis/my-pending-api" && init?.method === "DELETE") {
          items = [];
          return new Response(null, { status: 204 });
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    renderApp("/my-submissions");
    expect(await screen.findByText("My Pending Tunisian API")).toBeInTheDocument();
    expect(screen.getAllByText("Pending").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute(
      "href",
      "/apis/my-pending-api?edit=1"
    );

    await user.click(screen.getByRole("button", { name: "Delete" }));
    await user.click(screen.getByRole("button", { name: "Confirm delete" }));
    expect(
      await screen.findByText(/"My Pending Tunisian API" has been deleted/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/You have not submitted any APIs yet/i)
    ).toBeInTheDocument();
  });

  it("gates Missing-API requests behind sign-in", async () => {
    const user = userEvent.setup();

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url.startsWith("/api/v1/apis") && url.includes("q=nonexistent")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            page: 1,
            page_size: 12,
            total_pages: 0,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/search-requests")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            page: 1,
            page_size: 20,
            total_pages: 0,
            _links: {},
          });
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    // 1. Visitor cannot trigger "Request this API" without signing in
    renderApp("/");
    await user.type(await screen.findByRole("searchbox"), "nonexistent");
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("link", { name: "Sign in to request this API" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Request this API" })).not.toBeInTheDocument();

    // 2. Visitor on Missing-API board sees sign-in notice instead of submit form
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: "Missing APIs" }));
    expect(
      await screen.findByText("Sign in to submit or upvote missing Tunisian APIs.")
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Submit Request" })).not.toBeInTheDocument();
  });

  it("localizes pending review banner across languages", async () => {
    const user = userEvent.setup();
    const ownerUser: User = {
      id: "user-pending-owner",
      email: "owner@dalil.tn",
      full_name: "Owner",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    const pendingApi: ApiEntry = {
      ...LIVE_API,
      id: "api-pending-banner",
      owner_id: "user-pending-owner",
      name: "Pending Review Banner API",
      slug: "pending-review-banner-api",
      status: "pending",
    };
    window.localStorage.setItem("dalil_access_token", "owner-tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(ownerUser));

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url === "/api/v1/auth/me") return mockJsonResponse(ownerUser);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/apis/pending-review-banner-api") return mockJsonResponse(pendingApi);
        if (url.startsWith("/api/v1/apis/pending-review-banner-api/checks")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            check_count: 0,
            latest_result_kind: null,
            time_window: null,
            uptime_pct: null,
            avg_latency_ms: null,
            github_repo: null,
            github_activity: {},
            page: 1,
            page_size: 12,
            total_pages: 0,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/apis/pending-review-banner-api/ratings")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            rating_count: 0,
            avg_rating: null,
            page: 1,
            page_size: 12,
            total_pages: 0,
            _links: {},
          });
        }
        return mockJsonResponse({}, 404);
      })
    );

    renderApp("/apis/pending-review-banner-api");
    expect(
      await screen.findByText(
        "Moderation status: Pending — visible only to the owner and admins until approved."
      )
    ).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Language"), "ar");
    expect(
      await screen.findByText(
        "حالة المراجعة: قيد الانتظار — مرئية للمالك والمشرفين فقط حتى تتم الموافقة."
      )
    ).toBeInTheDocument();
  });

  it("syncs catalog filters in URL, targets base_url on docs APIs, and translates REST Doctor rules", async () => {
    const user = userEvent.setup();
    const docsApi: ApiEntry = {
      ...LIVE_API,
      id: "api-flouci-docs",
      name: "Flouci Payment API",
      slug: "flouci-payment-api",
      base_url: "https://developers.flouci.com",
      definition_url: "https://flouci.mintlify.site/introduction",
      definition_format: "other",
      auth_method: "api_key",
      auth_passport: {
        method: "api_key",
        header: "Authorization: Bearer <PUBLIC_KEY>:<PRIVATE_KEY>",
      },
      rest_doctor_report: {
        status: "analyzed",
        score: 80,
        max_score: 100,
        summary: "Score 80/100 across 5 static REST checks.",
        checks: [
          {
            id: "https_only",
            label: "HTTPS Transport Security",
            status: "pass",
            points: 20,
            max_points: 20,
            reason: "All URLs use https://.",
          },
        ],
      },
    };

    const requestedUrls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        requestedUrls.push(url);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/apis/flouci-payment-api") return mockJsonResponse(docsApi);
        if (url.startsWith("/api/v1/apis/flouci-payment-api/checks")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            check_count: 0,
            latest_result_kind: null,
            time_window: null,
            uptime_pct: null,
            avg_latency_ms: null,
            github_repo: null,
            github_activity: {},
            page: 1,
            page_size: 12,
            total_pages: 0,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/apis/flouci-payment-api/ratings")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            rating_count: 0,
            avg_rating: null,
            page: 1,
            page_size: 12,
            total_pages: 0,
            _links: {},
          });
        }
        return mockJsonResponse({
          items: [docsApi],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    // 1. Initial URL params drive list layout and API category query
    renderApp("/?category=Payments+%26+FinTech&view=list");
    expect(await screen.findByText("Flouci Payment API")).toBeInTheDocument();
    expect(screen.getByTestId("catalog-results")).toHaveAttribute("data-layout", "list");
    expect(
      requestedUrls.some((u) => u.includes("category=Payments") && u.includes("/api/v1/apis"))
    ).toBe(true);

    // 2. Detail snippets target base_url rather than HTML docs URL + French REST Doctor label
    await user.click(screen.getByRole("link", { name: /Inspect Proof & Use API/i }));
    expect(
      await screen.findByText(/curl -sS -X GET "https:\/\/developers\.flouci\.com"/)
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/curl -sS -X GET "https:\/\/flouci\.mintlify\.site/i)
    ).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Language"), "fr");
    expect(await screen.findByText("Sécurité de transport HTTPS")).toBeInTheDocument();
  });

  it("supports catalog format/auth/verified filters, rating update/delete, and account password change", async () => {
    const user = userEvent.setup();
    const reviewerUser: User = {
      id: "user-reviewer-1",
      email: "reviewer@dalil.tn",
      full_name: "Reviewer",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    window.localStorage.setItem("dalil_access_token", "rev-tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(reviewerUser));

    let currentScore = 3;
    let currentComment: string | null = "Initial note";
    let hasRating = true;
    const requestedUrls: string[] = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        requestedUrls.push(url);
        if (url === "/api/v1/auth/me") return mockJsonResponse(reviewerUser);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url === "/api/v1/auth/change-password" && init?.method === "POST") {
          return mockJsonResponse({
            access_token: "rev-tok-2",
            refresh_token: "rev-ref-2",
            token_type: "bearer",
            expires_in: 900,
            user: reviewerUser,
            _links: {},
          });
        }
        if (url === "/api/v1/apis/tunisia-open-data-ckan") {
          return mockJsonResponse({
            ...LIVE_API,
            avg_rating: hasRating ? currentScore : null,
            rating_count: hasRating ? 1 : 0,
          });
        }
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/checks")) {
          return mockJsonResponse({
            items: [CHECK_SAMPLE],
            total: 1,
            check_count: 1,
            latest_result_kind: "live_api_responded",
            time_window: LIVE_API.time_window,
            uptime_pct: 100.0,
            avg_latency_ms: 420,
            github_repo: null,
            github_activity: {},
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        if (url === "/api/v1/apis/tunisia-open-data-ckan/ratings/me") {
          if (init?.method === "PATCH") {
            currentScore = 5;
            currentComment = "Updated review";
            return mockJsonResponse({
              id: "rat-me",
              api_id: LIVE_API.id,
              user_id: reviewerUser.id,
              score: currentScore,
              comment: currentComment,
              created_at: "2026-12-27T12:10:00+00:00",
            });
          }
          if (init?.method === "DELETE") {
            hasRating = false;
            return new Response(null, { status: 204 });
          }
        }
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/ratings")) {
          return mockJsonResponse({
            items: hasRating
              ? [
                  {
                    id: "rat-me",
                    api_id: LIVE_API.id,
                    user_id: reviewerUser.id,
                    score: currentScore,
                    comment: currentComment,
                    created_at: "2026-12-27T12:10:00+00:00",
                  },
                ]
              : [],
            total: hasRating ? 1 : 0,
            rating_count: hasRating ? 1 : 0,
            avg_rating: hasRating ? currentScore : null,
            my_rating: hasRating
              ? {
                  id: "rat-me",
                  api_id: LIVE_API.id,
                  user_id: reviewerUser.id,
                  score: currentScore,
                  comment: currentComment,
                  created_at: "2026-12-27T12:10:00+00:00",
                }
              : null,
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    // 1. Catalog Format + Auth + Verified Only filters drive query params
    renderApp("/");
    await user.selectOptions(await screen.findByLabelText("Format"), "openapi");
    await user.click(screen.getByLabelText("Verified sources only"));
    expect(
      requestedUrls.some(
        (u) => u.includes("definition_format=openapi") && u.includes("verified_only=true")
      )
    ).toBe(true);

    // 2. Detail page supports updating and deleting user's own rating
    await user.click(screen.getByRole("link", { name: /Inspect Proof & Use API/i }));
    expect(
      await screen.findByRole("heading", { name: "Your rating (update or remove)" })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Update rating" }));
    expect(await screen.findByText("Your rating has been updated.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Delete rating" }));
    await user.click(screen.getByRole("button", { name: "Confirm removal" }));
    expect(await screen.findByText("Your rating has been removed.")).toBeInTheDocument();

    // 3. My Submissions supports Account Security password change
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: "My Submissions" }));
    await user.type(await screen.findByLabelText("Current password"), "InitialPass123");
    await user.type(screen.getByLabelText("New password"), "UpdatedPass456");
    await user.click(screen.getByRole("button", { name: "Change password" }));
    expect(
      await screen.findByText("Password updated and active sessions rotated.")
    ).toBeInTheDocument();
  });

  it("supports Admin Users & Roles management, detail pagination, rest_doctor sort, and AI drawer focus restore", async () => {
    const user = userEvent.setup();
    const adminUser: User = {
      id: "admin-1",
      email: "admin@dalil.tn",
      full_name: "Admin",
      role: "admin",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    let memberUser: User = {
      id: "user-member-2",
      email: "member@dalil.tn",
      full_name: "Member Dev",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    window.localStorage.setItem("dalil_access_token", "adm-tok");
    window.localStorage.setItem("dalil_user", JSON.stringify(adminUser));

    const requestedUrls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        requestedUrls.push(url);
        if (url === "/api/v1/auth/me") return mockJsonResponse(adminUser);
        if (url.startsWith("/api/v1/meta/filters")) return mockJsonResponse(FILTER_META);
        if (url.startsWith("/api/v1/admin/users?")) {
          return mockJsonResponse({
            items: [adminUser, memberUser],
            total: 2,
            page: 1,
            page_size: 20,
            total_pages: 1,
            _links: {},
          });
        }
        if (url === "/api/v1/admin/users/user-member-2/status" && init?.method === "PATCH") {
          memberUser = { ...memberUser, is_active: false };
          return mockJsonResponse(memberUser);
        }
        if (url === "/api/v1/apis/tunisia-open-data-ckan") return mockJsonResponse(LIVE_API);
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/checks")) {
          const isPage2 = url.includes("page=2");
          return mockJsonResponse({
            items: [
              {
                ...CHECK_SAMPLE,
                id: isPage2 ? "chk-page-2" : "chk-page-1",
                what_tested: isPage2 ? "Page 2 Proof row tested" : "Page 1 Proof row tested",
              },
            ],
            total: 2,
            check_count: 2,
            latest_result_kind: "live_api_responded",
            time_window: LIVE_API.time_window,
            uptime_pct: 100.0,
            avg_latency_ms: 420,
            github_repo: null,
            github_activity: {},
            page: isPage2 ? 2 : 1,
            page_size: 12,
            total_pages: 2,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/apis/tunisia-open-data-ckan/ratings")) {
          return mockJsonResponse({
            items: [],
            total: 0,
            rating_count: 0,
            avg_rating: null,
            my_rating: null,
            page: 1,
            page_size: 12,
            total_pages: 1,
            _links: {},
          });
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    // 1. Sort by REST Doctor + AI drawer focus management (moves inside on open, restores on Escape)
    renderApp("/");
    await user.selectOptions(await screen.findByLabelText("Sort by"), "rest_doctor");
    expect(requestedUrls.some((u) => u.includes("sort=rest_doctor"))).toBe(true);

    const openAiBtn = screen.getByRole("button", { name: "AI & Open Data" });
    await user.click(openAiBtn);
    const closeAiBtn = await screen.findByRole("button", { name: "Close assistant panel" });
    expect(document.activeElement).toBe(closeAiBtn);
    await user.keyboard("{Escape}");
    expect(document.activeElement).toBe(openAiBtn);

    // 2. Detail page Proof history pagination loads page 2
    await user.click(screen.getByRole("link", { name: /Inspect Proof & Use API/i }));
    expect(await screen.findByText("Page 1 Proof row tested")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 2 Proof row tested")).toBeInTheDocument();

    // 3. Admin Users & Roles tab allows suspending a non-self account
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: "Admin Approval" }));
    await user.click(await screen.findByRole("tab", { name: "Users & Roles" }));
    expect(await screen.findByText("member@dalil.tn")).toBeInTheDocument();
    const suspendButtons = screen.getAllByRole("button", { name: "Suspend" });
    expect(suspendButtons[0]).toBeDisabled();
    await user.click(suspendButtons[1]);
    expect(await screen.findByText(/Updated member@dalil\.tn/i)).toBeInTheDocument();
  });

  it("renders 404 fallback route, keeps login tokens out of localStorage, deduplicates OAuth StrictMode callback, and paginates admin users", async () => {
    const user = userEvent.setup();
    const adminUser: User = {
      id: "admin-p-1",
      email: "admin-p@dalil.tn",
      full_name: "Admin Pageable",
      role: "admin",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      email_verified: true,
      created_at: "2026-12-27T10:00:00+00:00",
    };
    const page2User: User = {
      id: "member-p-2",
      email: "page2-dev@dalil.tn",
      full_name: "Page Two Dev",
      role: "provider",
      oauth_provider: "local",
      preferred_lang: "en",
      is_active: true,
      email_verified: false,
      created_at: "2026-12-27T10:00:00+00:00",
    };

    let oauthCallbackCalls = 0;
    const authHeadersSeen: Array<string | null> = [];

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const headers = new Headers(init?.headers || {});
        if (headers.has("Authorization")) {
          authHeadersSeen.push(headers.get("Authorization"));
        }
        if (url === "/api/v1/auth/login" && init?.method === "POST") {
          return mockJsonResponse({
            access_token: "test-tok-1",
            refresh_token: "test-ref-1",
            token_type: "bearer",
            expires_in: 1800,
            user: adminUser,
            _links: {},
          });
        }
        if (url === "/api/v1/auth/password-reset/request" && init?.method === "POST") {
          return mockJsonResponse({ message: "Sent" }, 202);
        }
        if (url === "/api/v1/auth/oauth/google/callback" && init?.method === "POST") {
          oauthCallbackCalls += 1;
          return mockJsonResponse({
            access_token: "test-oa-1",
            refresh_token: "test-oc-1",
            token_type: "bearer",
            expires_in: 1800,
            user: adminUser,
            _links: {},
          });
        }
        if (url === "/api/v1/auth/me") {
          return mockJsonResponse(adminUser);
        }
        if (url.startsWith("/api/v1/admin/users")) {
          const isPage2 = url.includes("page=2");
          return mockJsonResponse({
            items: [isPage2 ? page2User : adminUser],
            total: 2,
            page: isPage2 ? 2 : 1,
            page_size: 1,
            total_pages: 2,
            _links: {},
          });
        }
        if (url.startsWith("/api/v1/meta/filters")) {
          return mockJsonResponse(FILTER_META);
        }
        return mockJsonResponse({
          items: [LIVE_API],
          total: 1,
          page: 1,
          page_size: 12,
          total_pages: 1,
          _links: {},
        });
      })
    );

    // 1. Unknown route renders 404 fallback + discoverable OpenAPI Docs footer link
    const { unmount } = renderApp("/route-that-does-not-exist");
    expect(await screen.findByText("Page not found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to catalog" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "OpenAPI Docs" })).toHaveAttribute("href", "/docs");
    unmount();

    // 2. AuthPage forgot-password + login never leaks tokens into localStorage
    const authRender = renderApp("/auth");
    await user.click(await screen.findByRole("button", { name: "Forgot password?" }));
    await user.type(screen.getByLabelText("Email address"), "forgetful@dalil.tn");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(
      await screen.findByText(/If a matching local account exists, a password reset link/i)
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Back to Sign In" }));

    await user.clear(screen.getByLabelText("Email address"));
    await user.type(screen.getByLabelText("Email address"), "admin-p@dalil.tn");
    await user.type(screen.getByLabelText("Password"), "AdminPass1122");
    await user.click(screen.getByRole("button", { name: "Sign In" }));
    await waitFor(() => {
      expect(window.localStorage.getItem("dalil_user")).toContain("admin-p@dalil.tn");
    });
    expect(window.localStorage.getItem("dalil_access_token")).toBeNull();
    expect(window.localStorage.getItem("dalil_refresh_token")).toBeNull();

    // Admin Users & Roles tab uses in-memory Bearer token and paginates to page 2
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    await user.click(within(nav).getByRole("link", { name: "Admin Approval" }));
    await user.click(await screen.findByRole("tab", { name: "Users & Roles" }));
    expect(
      await screen.findByRole("heading", { name: "admin-p@dalil.tn" })
    ).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(authHeadersSeen).toContain("Bearer test-tok-1");

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("page2-dev@dalil.tn")).toBeInTheDocument();
    authRender.unmount();

    // 2b. Visiting /auth while signed in renders active session card
    const signedInAuth = renderApp("/auth");
    expect(
      await screen.findByText("You are signed in as admin-p@dalil.tn")
    ).toBeInTheDocument();
    signedInAuth.unmount();

    // 3. OAuthCallbackPage under React StrictMode submits callback only once
    render(
      <StrictMode>
        <MemoryRouter initialEntries={["/auth/callback/google?code=c1&state=s1"]}>
          <I18nProvider>
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </I18nProvider>
        </MemoryRouter>
      </StrictMode>
    );
    await waitFor(() => {
      expect(oauthCallbackCalls).toBe(1);
    });
  });
});
