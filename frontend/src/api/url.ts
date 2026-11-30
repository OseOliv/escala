const SAFE_PROTOCOLS = new Set(['http:', 'https:'])
const MAX_URL_LENGTH = 500
const FORBIDDEN_CHARS = /[\s\\\u0000-\u001f\u007f]/

/**
 * Normaliza uma URL externa para uso em `href`.
 *
 * Retorna `null` quando o valor não é uma URL absoluta http(s), evitando
 * esquemas perigosos como `javascript:` e `data:` mesmo que o backend
 * devolva um valor legado ou comprometido.
 */
export function safeHttpUrl(value: string | null | undefined): string | null {
  if (typeof value !== 'string') {
    return null
  }

  const candidate = value.trim()
  if (!candidate || candidate.length > MAX_URL_LENGTH || FORBIDDEN_CHARS.test(candidate)) {
    return null
  }

  try {
    const url = new URL(candidate)
    if (!SAFE_PROTOCOLS.has(url.protocol) || !url.hostname) {
      return null
    }
    return url.href
  } catch {
    return null
  }
}
