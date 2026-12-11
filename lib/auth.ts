// Общий модуль авторизации — используется и в middleware (edge runtime),
// и в server action /login. Поэтому никаких node: импортов.

export const AUTH_COOKIE = "onec-auth";
const DEV_PASS = "admin";
const DEV_SECRET = "onec-dev-secret-change-me";
const IS_PROD = process.env.NODE_ENV === "production";

export const AUTH_USER = process.env.BASIC_AUTH_USER || "admin";
export const AUTH_PASS = process.env.BASIC_AUTH_PASS || DEV_PASS;
const AUTH_SECRET = process.env.AUTH_SECRET || DEV_SECRET;
export const AUTH_DISABLED = process.env.BASIC_AUTH_DISABLED === "1";

// В продакшене пароль admin и секрет по умолчанию не принимаются: иначе
// войти мог бы любой, а куку можно было бы подделать по известному секрету.
// Пока BASIC_AUTH_PASS и AUTH_SECRET не заданы, вход закрыт (middleware
// отвечает 503 с понятным сообщением).
export function authMisconfigured(): string | null {
  if (!IS_PROD || AUTH_DISABLED) return null;
  if (AUTH_PASS === DEV_PASS) return "BASIC_AUTH_PASS is not set (or is 'admin')";
  if (AUTH_SECRET === DEV_SECRET) return "AUTH_SECRET is not set";
  if (AUTH_SECRET.length < 16) return "AUTH_SECRET is shorter than 16 characters";
  return null;
}

// HMAC-SHA256 → url-safe base64. Работает в edge (crypto.subtle).
async function hmac(payload: string, secret: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sigBuf = await crypto.subtle.sign("HMAC", key, enc.encode(payload));
  const bytes = new Uint8Array(sigBuf);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// Ожидаемый токен для текущих кред. Если поменять ENV — старые куки
// автоматически станут невалидными.
export async function expectedToken(): Promise<string> {
  return hmac(`${AUTH_USER}:${AUTH_PASS}`, AUTH_SECRET);
}

export function credsMatch(user: string, pass: string): boolean {
  if (authMisconfigured()) return false;
  // safeEq — сравнение за постоянное время, чтобы не утекал тайминг.
  return safeEq(user, AUTH_USER) && safeEq(pass, AUTH_PASS);
}

// ── Ограничение попыток входа: 5 неудач за 15 минут с одного IP.
// Хранится в памяти процесса (один инстанс Next за nginx), этого достаточно,
// чтобы пароль нельзя было перебирать.
const MAX_FAILS = 5;
const WINDOW_MS = 15 * 60 * 1000;
const fails = new Map<string, { count: number; since: number }>();

export function loginBlocked(ip: string, now = Date.now()): boolean {
  const f = fails.get(ip);
  if (!f) return false;
  if (now - f.since > WINDOW_MS) {
    fails.delete(ip);
    return false;
  }
  return f.count >= MAX_FAILS;
}

export function recordLoginFailure(ip: string, now = Date.now()): void {
  const f = fails.get(ip);
  if (!f || now - f.since > WINDOW_MS) fails.set(ip, { count: 1, since: now });
  else f.count += 1;
  if (fails.size > 10_000) fails.clear(); // защита памяти от потока разных IP
}

export function clearLoginFailures(ip: string): void {
  fails.delete(ip);
}

// Constant-time сравнение (чтобы не утекал тайминг).
export function safeEq(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}
