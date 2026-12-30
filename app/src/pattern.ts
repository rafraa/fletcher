export const STEPS_PER_BAR = 16

/** The nine voices, top to bottom as on a drum chart. Metal is written with crosses, drums with round heads. */
export const VOICES = [
  { name: 'crash', label: 'Crash', metal: true },
  { name: 'ride', label: 'Ride', metal: true },
  { name: 'open hi-hat', label: 'Open hi-hat', metal: true },
  { name: 'closed hi-hat', label: 'Closed hi-hat', metal: true },
  { name: 'high tom', label: 'High tom', metal: false },
  { name: 'mid tom', label: 'Mid tom', metal: false },
  { name: 'low tom', label: 'Low tom', metal: false },
  { name: 'snare', label: 'Snare', metal: false },
  { name: 'kick', label: 'Kick', metal: false },
] as const

export type Voice = (typeof VOICES)[number]['name']

export interface Hit {
  voice: Voice
  /** Counts from 0 at the start of the pattern. */
  step: number
  /** Fraction of a step: negative is early, positive is late. */
  microtiming: number
  velocity: number
}

export interface Pattern {
  tempo: number
  time_signature: '4/4'
  bars: number
  hits: Hit[]
}
