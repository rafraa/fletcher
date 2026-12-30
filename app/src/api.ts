import type { Pattern } from './pattern'

const UNREACHABLE = "Can't reach Fletcher's server. Check that it's running, then try again."

/** Ask for a pattern. Failures are thrown with a message that can be shown as it is. */
export async function requestPattern(description: string): Promise<Pattern> {
  let response: Response
  let body: { pattern?: Pattern; detail?: unknown }
  try {
    response = await fetch('/api/patterns', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ description }),
    })
    body = await response.json()
  } catch (cause) {
    throw new Error(UNREACHABLE, { cause })
  }
  if (response.ok && body.pattern) return body.pattern
  throw new Error(typeof body.detail === 'string' ? body.detail : UNREACHABLE)
}
