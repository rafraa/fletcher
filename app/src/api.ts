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

export interface LoopAudio {
  data: ArrayBuffer
  /** Where the part that repeats starts and ends, in samples. */
  start: number
  end: number
}

/** Ask for a pattern's audio at a tempo. */
export async function requestAudio(pattern: Pattern, tempo: number, signal: AbortSignal): Promise<LoopAudio> {
  let response: Response
  let detail: unknown
  try {
    response = await fetch('/api/audio', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pattern, tempo }),
      signal,
    })
    if (response.ok) {
      return {
        data: await response.arrayBuffer(),
        start: Number(response.headers.get('X-Loop-Start')),
        end: Number(response.headers.get('X-Loop-End')),
      }
    }
    detail = (await response.json()).detail
  } catch (cause) {
    throw new Error(UNREACHABLE, { cause })
  }
  throw new Error(typeof detail === 'string' ? detail : UNREACHABLE)
}
