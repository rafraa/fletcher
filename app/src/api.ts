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
  const { headers, data } = await requestFile('/api/audio', { pattern, tempo }, signal)
  return { data, start: Number(headers.get('X-Loop-Start')), end: Number(headers.get('X-Loop-End')) }
}

/** Ask for a pattern as a MIDI file. */
export async function requestMidi(pattern: Pattern): Promise<Blob> {
  const { data } = await requestFile('/api/midi', pattern)
  return new Blob([data], { type: 'audio/midi' })
}

async function requestFile(path: string, content: unknown, signal?: AbortSignal) {
  let response: Response
  let detail: unknown
  try {
    response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(content),
      signal,
    })
    if (response.ok) return { headers: response.headers, data: await response.arrayBuffer() }
    detail = (await response.json()).detail
  } catch (cause) {
    throw new Error(UNREACHABLE, { cause })
  }
  throw new Error(typeof detail === 'string' ? detail : UNREACHABLE)
}
