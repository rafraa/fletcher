import { requestAudio } from './api'
import type { Pattern } from './pattern'

const FADE = 0.02

interface Playing {
  source: AudioBufferSourceNode
  volume: GainNode
  /** When the first step sounds, on the audio clock. */
  firstStep: number
  /** How long one time round lasts, in seconds. */
  length: number
}

/** Plays one pattern in a loop. The tempo can change while it plays, without losing the place. */
export class Player {
  private context?: AudioContext
  private playing?: Playing
  private request?: AbortController
  private readonly pattern: Pattern

  constructor(pattern: Pattern) {
    this.pattern = pattern
  }

  /** Start, or carry on at a new tempo. Returns false if a later call replaced this one. */
  async play(tempo: number): Promise<boolean> {
    this.request?.abort()
    const request = new AbortController()
    this.request = request
    // At the server's sample rate, the loop points fall exactly on samples.
    this.context ??= new AudioContext({ sampleRate: 48000 })
    const context = this.context
    try {
      await context.resume()
      const { data, start, end } = await requestAudio(this.pattern, tempo, request.signal)
      const audio = await context.decodeAudioData(data)
      if (request.signal.aborted) return false
      this.swap(context, audio, start / audio.sampleRate, end / audio.sampleRate)
      return true
    } catch (problem) {
      if (request.signal.aborted) return false
      throw problem
    }
  }

  stop() {
    this.request?.abort()
    if (this.context) this.fadeOut(this.context.currentTime)
  }

  close() {
    this.stop()
    void this.context?.close()
    this.context = undefined
  }

  private swap(context: AudioContext, audio: AudioBuffer, loopStart: number, loopEnd: number) {
    const length = loopEnd - loopStart
    const now = context.currentTime + 0.01
    const before = this.playing
    const timesRound = before ? (now - before.firstStep) / before.length : -1
    this.fadeOut(now)

    const source = new AudioBufferSourceNode(context, { buffer: audio, loop: true, loopStart, loopEnd })
    const volume = new GainNode(context, { gain: 0 })
    source.connect(volume).connect(context.destination)
    let firstStep: number
    if (timesRound >= 0) {
      const place = (timesRound % 1) * length
      source.start(now, loopStart + place)
      volume.gain.setValueAtTime(0, now)
      volume.gain.linearRampToValueAtTime(1, now + FADE)
      firstStep = now - place
    } else {
      source.start(now)
      volume.gain.setValueAtTime(1, now)
      // The audio repeats a whole number of times before its loop starts.
      firstStep = now + (loopStart % length)
    }
    this.playing = { source, volume, firstStep, length }
  }

  private fadeOut(at: number) {
    if (!this.playing) return
    const { source, volume } = this.playing
    volume.gain.cancelScheduledValues(at)
    volume.gain.setValueAtTime(1, at)
    volume.gain.linearRampToValueAtTime(0, at + FADE)
    source.stop(at + FADE)
    this.playing = undefined
  }
}
