/**
 * Provider-agnostic OpenAI-compatible Chat Completions config for Pepper.
 *
 * Defaults to OpenAI (`OPENAI_API_KEY`, `gpt-5.2`) when unconfigured so existing
 * setups and tests keep working unchanged. Set `PEPPER_API_BASE` (e.g.
 * `https://openrouter.ai/api/v1`), `PEPPER_API_KEY`, and `PEPPER_MODEL`
 * (e.g. `deepseek/deepseek-v4.1-flash`) to run on OpenRouter, Gemini's
 * OpenAI-compatible endpoint, or any other compatible provider.
 */

export function apiBase(): string {
  return (Bun.env.PEPPER_API_BASE || 'https://api.openai.com/v1').replace(/\/+$/, '');
}

export function chatCompletionsUrl(): string {
  const base = apiBase();
  return base.endsWith('/chat/completions') ? base : `${base}/chat/completions`;
}

export function apiKey(): string {
  if (Bun.env.PEPPER_API_KEY) return Bun.env.PEPPER_API_KEY;
  if (apiBase().includes('openrouter.ai') && Bun.env.OPENROUTER_API_KEY) return Bun.env.OPENROUTER_API_KEY;
  return Bun.env.OPENAI_API_KEY || '';
}

export function isModelConfigured(): boolean {
  return !!apiKey();
}

export function chatModel(): string {
  return Bun.env.PEPPER_MODEL || 'gpt-5.2';
}

export function fastModel(): string {
  return Bun.env.PEPPER_FAST_MODEL || chatModel();
}

export function authHeaders(): Record<string, string> {
  const h: Record<string, string> = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${apiKey()}`,
  };
  if (apiBase().includes('openrouter.ai')) {
    h['HTTP-Referer'] = Bun.env.PUBLIC_BASE_URL || 'https://drose.io';
    h['X-Title'] = 'Pepper (drose.io)';
  }
  return h;
}

export function providerExtras(effort: 'none' | 'low' = 'low'): Record<string, unknown> {
  return apiBase().includes('openrouter.ai') ? { reasoning: { effort } } : {};
}

/** Parse a JSON object even if the model wrapped it in ```json fences or brief prose. */
export function extractJsonObject(raw: unknown): Record<string, any> | null {
  if (typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  try {
    const direct = JSON.parse(trimmed);
    if (direct && typeof direct === 'object' && !Array.isArray(direct)) return direct;
  } catch { /* try fence/brace extraction */ }

  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fenced) {
    try {
      const parsed = JSON.parse(fenced[1].trim());
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed;
    } catch { /* fall through */ }
  }

  const first = trimmed.indexOf('{');
  const last = trimmed.lastIndexOf('}');
  if (first >= 0 && last > first) {
    try {
      const parsed = JSON.parse(trimmed.slice(first, last + 1));
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed;
    } catch { /* invalid */ }
  }
  return null;
}
