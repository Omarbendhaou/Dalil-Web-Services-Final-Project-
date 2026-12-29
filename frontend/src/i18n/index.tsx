import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { arMessages } from "./ar";
import { enMessages } from "./en";
import { esMessages } from "./es";
import { frMessages } from "./fr";
import { itMessages } from "./it";

export type LanguageCode = "en" | "fr" | "ar" | "es" | "it";

type DeepStringify<T> = T extends string
  ? string
  : { [K in keyof T]: DeepStringify<T[K]> };

export type MessageCatalog = DeepStringify<typeof enMessages>;

type NestedKeyOf<T> = T extends string
  ? never
  : {
      [K in keyof T & string]: T[K] extends string
        ? K
        : `${K}.${NestedKeyOf<T[K]>}`;
    }[keyof T & string];

export type TranslationKey = NestedKeyOf<typeof enMessages>;

export const SUPPORTED_LANGUAGES: {
  code: LanguageCode;
  label: string;
  nativeName: string;
}[] = [
  { code: "en", label: "English", nativeName: "English" },
  { code: "fr", label: "French", nativeName: "Français" },
  { code: "ar", label: "Arabic", nativeName: "العربية" },
  { code: "es", label: "Spanish", nativeName: "Español" },
  { code: "it", label: "Italian", nativeName: "Italiano" },
];

const CATALOGS: Record<LanguageCode, MessageCatalog> = {
  en: enMessages,
  fr: frMessages,
  ar: arMessages,
  es: esMessages,
  it: itMessages,
};

const LANG_STORAGE_KEY = "dalil_lang";

interface I18nContextValue {
  lang: LanguageCode;
  dir: "ltr" | "rtl";
  setLang: (lang: LanguageCode) => void;
  t: (key: TranslationKey, vars?: Record<string, string | number>) => string;
}

function isSupportedLanguage(value: string | null): value is LanguageCode {
  return (
    value === "en" ||
    value === "fr" ||
    value === "ar" ||
    value === "es" ||
    value === "it"
  );
}

function detectInitialLang(): LanguageCode {
  try {
    const stored = window.localStorage.getItem(LANG_STORAGE_KEY);
    if (isSupportedLanguage(stored)) {
      return stored;
    }
    const rawUser = window.localStorage.getItem("dalil_user");
    if (rawUser) {
      const parsed = JSON.parse(rawUser) as { preferred_lang?: string };
      if (parsed?.preferred_lang && isSupportedLanguage(parsed.preferred_lang)) {
        return parsed.preferred_lang;
      }
    }
  } catch {
    // Fallback to English
  }
  return "en";
}

function lookup(obj: Record<string, unknown>, path: string): string {
  const parts = path.split(".");
  let current: unknown = obj;
  for (const part of parts) {
    if (current && typeof current === "object" && part in current) {
      current = (current as Record<string, unknown>)[part];
    } else {
      return path;
    }
  }
  return typeof current === "string" ? current : path;
}

function interpolate(
  template: string,
  vars?: Record<string, string | number>
): string {
  if (!vars) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_match, key: string) =>
    key in vars ? String(vars[key]) : `{{${key}}}`
  );
}

const I18nContext = createContext<I18nContextValue>({
  lang: "en",
  dir: "ltr",
  setLang: () => {},
  t: (key, vars) => interpolate(lookup(enMessages, key), vars),
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<LanguageCode>(() => detectInitialLang());
  const dir: "ltr" | "rtl" = lang === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    try {
      window.localStorage.setItem(LANG_STORAGE_KEY, lang);
    } catch {
      // Ignore storage failures
    }
  }, [lang, dir]);

  const setLang = useCallback((nextLang: LanguageCode) => {
    setLangState(nextLang);
  }, []);

  const t = useCallback(
    (key: TranslationKey, vars?: Record<string, string | number>) => {
      const catalog = CATALOGS[lang] ?? enMessages;
      return interpolate(
        lookup(catalog as unknown as Record<string, unknown>, key),
        vars
      );
    },
    [lang]
  );

  return (
    <I18nContext.Provider value={{ lang, dir, setLang, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useTranslation() {
  return useContext(I18nContext);
}

const CATEGORY_KEY_MAP: Record<string, TranslationKey> = {
  "Payments & FinTech": "categories.paymentsFintech",
  "Government & Open Data": "categories.governmentOpenData",
  "Transport & Maps": "categories.transportMaps",
  "Logistics & Delivery": "categories.logisticsDelivery",
  "Telecom & SMS": "categories.telecomSms",
  "Identity & KYC": "categories.identityKyc",
  "Weather & Environment": "categories.weatherEnvironment",
  "Commerce & Invoices": "categories.commerceInvoices",
  Other: "categories.other",
};

export function translateCategory(
  t: (key: TranslationKey) => string,
  category: string
): string {
  const key = CATEGORY_KEY_MAP[category];
  return key ? t(key) : category;
}

const STATUS_KEY_MAP: Record<string, TranslationKey> = {
  pending: "statuses.pending",
  approved: "statuses.approved",
  rejected: "statuses.rejected",
  open: "statuses.open",
  fulfilled: "statuses.fulfilled",
};

export function translateStatus(
  t: (key: TranslationKey) => string,
  status: string
): string {
  const key = STATUS_KEY_MAP[status];
  return key ? t(key) : status;
}

const PLATFORM_KEY_MAP: Record<string, TranslationKey> = {
  web: "platforms.web",
  mobile: "platforms.mobile",
  cloud: "platforms.cloud",
  iot: "platforms.iot",
  government: "platforms.government",
  all: "platforms.all",
};

export function translatePlatform(
  t: (key: TranslationKey) => string,
  platform: string
): string {
  const key = PLATFORM_KEY_MAP[platform];
  return key ? t(key) : platform;
}

const ENV_KEY_MAP: Record<string, TranslationKey> = {
  production: "environments.production",
  sandbox: "environments.sandbox",
  both: "environments.both",
};

export function translateEnvironment(
  t: (key: TranslationKey) => string,
  env: string
): string {
  const key = ENV_KEY_MAP[env];
  return key ? t(key) : env;
}

const FORMAT_KEY_MAP: Record<string, TranslationKey> = {
  openapi: "formats.openapi",
  blueprint: "formats.blueprint",
  raml: "formats.raml",
  wadl: "formats.wadl",
  discovery: "formats.discovery",
  other: "formats.other",
};

export function translateFormat(
  t: (key: TranslationKey) => string,
  fmt: string
): string {
  const key = FORMAT_KEY_MAP[fmt];
  return key ? t(key) : fmt;
}

const AUTH_METHOD_KEY_MAP: Record<string, TranslationKey> = {
  none: "authMethods.none",
  api_key: "authMethods.api_key",
  basic: "authMethods.basic",
  hmac: "authMethods.hmac",
  oauth2: "authMethods.oauth2",
};

export function translateAuthMethod(
  t: (key: TranslationKey) => string,
  method: string
): string {
  const key = AUTH_METHOD_KEY_MAP[method];
  return key ? t(key) : method;
}

const RESULT_KIND_KEY_MAP: Record<string, TranslationKey> = {
  live_api_responded: "proof.liveApiResponded",
  documentation_reachable: "proof.documentationReachable",
  reachable_auth_required: "proof.reachableAuthRequired",
  error: "proof.error",
  timeout: "proof.timeout",
  blocked: "proof.blocked",
};

export function translateProofResultKind(
  t: (key: TranslationKey) => string,
  kind: string | null | undefined
): string {
  if (!kind) return t("proof.unchecked");
  const key = RESULT_KIND_KEY_MAP[kind];
  return key ? t(key) : kind;
}

const REST_DOCTOR_RULE_MAP: Record<string, TranslationKey> = {
  https_only: "restDoctor.ruleHttps",
  status_codes: "restDoctor.ruleStatusCodes",
  content_type: "restDoctor.ruleContentType",
  no_action_verbs: "restDoctor.ruleNounPaths",
  safe_get_methods: "restDoctor.ruleSafeGets",
};

export function translateRestDoctorCheckLabel(
  t: (key: TranslationKey) => string,
  checkId: string,
  fallback: string
): string {
  const key = REST_DOCTOR_RULE_MAP[checkId];
  return key ? t(key) : fallback;
}
