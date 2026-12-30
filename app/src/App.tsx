import { useState, useSyncExternalStore, type FormEvent, type KeyboardEvent } from 'react'
import { requestPattern } from './api'
import { PatternGrid } from './PatternGrid'
import { Playback } from './Playback'
import type { Pattern } from './pattern'

const wide = window.matchMedia('(min-width: 60rem)')

function useWideScreen() {
  return useSyncExternalStore(
    (onChange) => {
      wide.addEventListener('change', onChange)
      return () => wide.removeEventListener('change', onChange)
    },
    () => wide.matches,
  )
}

export default function App() {
  const [description, setDescription] = useState('')
  const [pattern, setPattern] = useState<Pattern | null>(null)
  const [written, setWritten] = useState(0)
  const [writing, setWriting] = useState(false)
  const [error, setError] = useState('')
  const barsPerLine = useWideScreen() ? 2 : 1

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (writing) return
    setWriting(true)
    setError('')
    try {
      setPattern(await requestPattern(description))
      setWritten((count) => count + 1)
    } catch (problem) {
      setError((problem as Error).message)
    } finally {
      setWriting(false)
    }
  }

  function submitOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
    event.preventDefault()
    event.currentTarget.form?.requestSubmit()
  }

  return (
    <main>
      <h1>Fletcher</h1>
      <form onSubmit={submit}>
        <label htmlFor="description">Describe a drum part</label>
        <textarea
          id="description"
          rows={2}
          placeholder="Busy hats, laid-back funk at 96 BPM"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          onKeyDown={submitOnEnter}
          aria-invalid={error !== ''}
          aria-describedby="problem"
        />
        <button type="submit" aria-disabled={writing}>
          {writing ? 'Writing pattern…' : 'Write pattern'}
        </button>
        <p id="problem" className="problem" role="alert">
          {error}
        </p>
      </form>

      <section aria-label="Pattern" aria-busy={writing}>
        <p className="facts" role="status">
          {writing && 'Writing pattern…'}
          {!writing && pattern && `${pattern.bars} ${pattern.bars === 1 ? 'bar' : 'bars'} of ${pattern.time_signature}, written at ${pattern.tempo} BPM`}
          {!writing && !pattern && 'Your pattern will appear here'}
        </p>
        <p className="reading">
          {writing && 'This can take a minute.'}
          {!writing && pattern && 'The model hasn’t been trained on drums yet, so expect rough results.'}
          {!writing && !pattern && 'Say a style and a feel. You can also give a tempo and a length of 1 to 8 bars.'}
        </p>
        {pattern && <Playback key={written} pattern={pattern} />}
        <PatternGrid pattern={pattern} barsPerLine={barsPerLine} />
        <p className="reading key">
          Each line is a step. Marks left of a line are played early, marks right of it late. Bigger marks are played
          harder.
        </p>
      </section>
    </main>
  )
}
