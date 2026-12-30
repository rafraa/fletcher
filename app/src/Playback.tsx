import { useEffect, useRef, useState } from 'react'
import { requestMidi } from './api'
import type { Pattern } from './pattern'
import { Player } from './player'

const SLOWEST = 30
const FASTEST = 300

/** Play, stop, tempo and MIDI download for one pattern. Give it a new key for a new pattern. */
export function Playback({ pattern }: { pattern: Pattern }) {
  const [state, setState] = useState<'stopped' | 'loading' | 'playing'>('stopped')
  const [typed, setTyped] = useState(String(pattern.tempo))
  const [error, setError] = useState('')
  const player = useRef<Player>(null)
  const tempoDelay = useRef(0)

  useEffect(
    () => () => {
      window.clearTimeout(tempoDelay.current)
      player.current?.close()
      player.current = null
    },
    [],
  )

  const tempo = Number(typed)
  const usable = tempo >= SLOWEST && tempo <= FASTEST

  async function play(at: number) {
    setError('')
    player.current ??= new Player(pattern)
    try {
      if (await player.current.play(at)) setState('playing')
    } catch (problem) {
      player.current?.stop()
      setState('stopped')
      setError((problem as Error).message)
    }
  }

  function toggle() {
    window.clearTimeout(tempoDelay.current)
    if (state === 'stopped') {
      const at = settle()
      setState('loading')
      void play(at)
    } else {
      player.current?.stop()
      setState('stopped')
    }
  }

  async function downloadMidi() {
    const at = settle()
    setError('')
    try {
      const address = URL.createObjectURL(await requestMidi({ ...pattern, tempo: at }))
      const link = document.createElement('a')
      link.href = address
      link.download = `fletcher-pattern-${at}-bpm.mid`
      link.click()
      // Give the browser time to start the download before the address stops working.
      window.setTimeout(() => URL.revokeObjectURL(address), 10_000)
    } catch (problem) {
      setError((problem as Error).message)
    }
  }

  function changeTempo(value: string) {
    setTyped(value)
    window.clearTimeout(tempoDelay.current)
    const next = Number(value)
    if (state === 'stopped' || next < SLOWEST || next > FASTEST) return
    // Wait for a pause in typing or dragging before asking for new audio.
    tempoDelay.current = window.setTimeout(() => void play(next), 200)
  }

  /** Bring a tempo that can't be played to the nearest one that can. */
  function settle() {
    if (usable) return tempo
    const nearest = typed === '' ? pattern.tempo : Math.min(FASTEST, Math.max(SLOWEST, tempo))
    changeTempo(String(nearest))
    return nearest
  }

  return (
    <div className="playback">
      <button type="button" onClick={toggle}>
        {state === 'stopped' ? 'Play' : state === 'loading' ? 'Loading…' : 'Stop'}
      </button>
      <label htmlFor="tempo">BPM</label>
      <input
        id="tempo"
        type="number"
        step="any"
        min={SLOWEST}
        max={FASTEST}
        value={typed}
        onChange={(event) => changeTempo(event.target.value)}
        onBlur={settle}
      />
      <input
        type="range"
        aria-label="BPM slider"
        min={SLOWEST}
        max={FASTEST}
        value={usable ? tempo : pattern.tempo}
        onChange={(event) => changeTempo(event.target.value)}
      />
      <button type="button" className="plain" onClick={downloadMidi}>
        Download MIDI
      </button>
      <p className="problem" role="alert">
        {error}
      </p>
    </div>
  )
}
