import type { CSSProperties } from 'react'
import { STEPS_PER_BAR, VOICES, type Hit, type Pattern } from './pattern'

const STEPS = Array.from({ length: STEPS_PER_BAR }, (_, step) => step)

/** Every hit sits where it is played: on its step's line, or slightly before or after it. */
function hitStyle(hit: Hit, row: number) {
  return {
    left: `${(((hit.step % STEPS_PER_BAR) + 0.5 + hit.microtiming) / STEPS_PER_BAR) * 100}%`,
    top: `${((row + 0.5) / VOICES.length) * 100}%`,
    '--force': hit.velocity / 127,
  } as CSSProperties
}

function Mark({ hit }: { hit: Hit }) {
  const row = VOICES.findIndex((voice) => voice.name === hit.voice)
  const { metal } = VOICES[row]
  return (
    <svg className={metal ? 'hit metal' : 'hit drum'} style={hitStyle(hit, row)} viewBox="0 0 20 20">
      {metal ? <path d="M3 3 17 17M17 3 3 17" /> : <circle cx="10" cy="10" r="9" />}
      {hit.voice === 'open hi-hat' && <circle className="open" cx="10" cy="10" r="8.5" />}
    </svg>
  )
}

function Bar({ index, hits }: { index: number; hits: Hit[] }) {
  return (
    <div className="bar">
      <span className="bar-number">{index + 1}</span>
      <div className="lanes">
        {STEPS.map((step) => (
          <i
            key={step}
            className={step % 4 === 0 ? 'step beat' : 'step'}
            style={{ left: `${((step + 0.5) / STEPS_PER_BAR) * 100}%` }}
          />
        ))}
        {hits.map((hit, index) => (
          <Mark key={index} hit={hit} />
        ))}
      </div>
    </div>
  )
}

/** The same pattern in words, for screen readers. */
function PatternInWords({ pattern }: { pattern: Pattern }) {
  return (
    <ul className="visually-hidden">
      {VOICES.map(({ name, label }) => {
        const places = pattern.hits
          .filter((hit) => hit.voice === name)
          .map((hit) => `bar ${Math.floor(hit.step / STEPS_PER_BAR) + 1} step ${(hit.step % STEPS_PER_BAR) + 1}`)
        return (
          <li key={name}>
            {label}: {places.length ? places.join(', ') : 'no hits'}
          </li>
        )
      })}
    </ul>
  )
}

interface Props {
  /** Without a pattern, the grid is an empty chart. */
  pattern: Pattern | null
  barsPerLine: number
}

export function PatternGrid({ pattern, barsPerLine }: Props) {
  const bars = Array.from({ length: pattern?.bars ?? 4 }, (_, bar) => bar)
  // Softest last, so that a soft hit stays visible on top of a louder one.
  const hits = pattern?.hits.toSorted((a, b) => b.velocity - a.velocity) ?? []
  const lines = bars.filter((bar) => bar % barsPerLine === 0).map((bar) => bars.slice(bar, bar + barsPerLine))
  return (
    <>
      {pattern && <PatternInWords pattern={pattern} />}
      <div className="chart" aria-hidden="true" style={{ '--bars': barsPerLine } as CSSProperties}>
        {lines.map((line) => (
          <div className="line" key={line[0]}>
            <div className="voices">
              {VOICES.map(({ name, label }) => (
                <span key={name}>{label}</span>
              ))}
            </div>
            {line.map((bar) => (
              <Bar
                key={bar}
                index={bar}
                hits={hits.filter((hit) => Math.floor(hit.step / STEPS_PER_BAR) === bar)}
              />
            ))}
          </div>
        ))}
      </div>
    </>
  )
}
