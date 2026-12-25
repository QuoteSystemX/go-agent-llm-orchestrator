import type { Debate, Turn } from '../types'

/** A run silent for this long, with no `debate_end`, was interrupted. */
export const STALE_MS = 10 * 60 * 1000

/** Sources that mark a text no model produced (wiki/knowledge/bus_protocol.md). */
const NOT_A_MODEL = ['stub', 'fallback', 'error', 'no-answer', 'dry-run']

/**
 * mcp-llm-broker answers a failed model call with this text in place of the
 * answer. `llm_client.py` now treats it as a failure; records written before
 * that, or by a repository with an older kit, keep it with `source: http-broker`.
 */
const BROKER_ERROR = '**[mcp-llm-broker Error]**'

/** Why a turn's text is not a model's answer; empty when it is one. */
export const fakeReason = (turn: Turn): string => {
  if (NOT_A_MODEL.includes(turn.source)) return `source: ${turn.source}`

  return turn.text.slice(0, 80).includes(BROKER_ERROR)
    ? `broker error text, source: ${turn.source}`
    : ''
}

/** `council-of-sages` as a title; the script keeps its own spelling in the file. */
export const kindName = (kind: string): string =>
  kind === 'dag'
    ? 'Task Graph'
    : kind
        .split('-')
        .map(word =>
          word === 'of' ? word : word.charAt(0).toUpperCase() + word.slice(1),
        )
        .join(' ')

/** Model and user text is drawn without them: control characters are dropped. */
export const clean = (value: unknown): string =>
  String(value ?? '')
    .replace(/\r\n?/g, '\n')
    .replace(/\t/g, '  ')
    .replace(/[\u0000-\u0009\u000b-\u001f\u007f-\u009f]/g, '')

/** Tests, git and the like: a real result that no model wrote. */
export const isProgram = (turn: Turn): boolean => turn.source === 'program'

type Event = Record<string, unknown>

/** The events of a file; a line still being written does not parse and waits. */
const events = (jsonl: string): Event[] =>
  jsonl.split('\n').flatMap(line => {
    try {
      const event: unknown = JSON.parse(line)

      return event && typeof event === 'object' && (event as Event).v === 1
        ? [event as Event]
        : []
    } catch {
      return []
    }
  })

export const parse = (jsonl: string, now: number): Debate | null => {
  const all = events(jsonl)
  const start = all.find(e => e.event === 'debate_start')

  if (!start) return null

  const debate: Debate = {
    run: clean(start.run),
    kind: clean(start.kind),
    topic: clean(start.topic),
    agents: Array.isArray(start.agents) ? start.agents.map(clean) : [],
    turns: [],
    state: 'running',
    error: '',
    outcome: '',
    summary: '',
    confidence: '',
    veto: false,
  }
  const startedAt: number[] = []

  for (const e of all) {
    const agent = clean(e.agent)
    const round = Number(e.round) || 1

    if (e.event === 'turn_start') {
      debate.turns.push({
        agent,
        round,
        done: false,
        seconds: 0,
        error: '',
        text: '',
        truncated: false,
        source: '',
        model: '',
      })
      startedAt.push(Date.parse(String(e.ts)) || now)
    } else if (e.event === 'turn_end') {
      const turn = debate.turns.find(
        t => !t.done && t.agent === agent && t.round === round,
      )

      if (!turn) continue

      Object.assign(turn, {
        done: true,
        seconds: Math.round(Number(e.seconds) || 0),
        error: clean(e.error),
        text: clean(e.text),
        truncated: e.truncated === true,
        source: clean(e.source),
        model: clean(e.model),
      })
    } else if (e.event === 'debate_end') {
      debate.state = e.status === 'completed' ? 'completed' : 'failed'
      debate.error = clean(e.error)
      debate.outcome = clean(e.outcome)
      debate.summary = clean(e.summary)
      debate.confidence = clean(e.confidence)
      debate.veto = e.veto === true
    }
  }

  const last = Date.parse(String(all[all.length - 1]?.ts)) || now

  if (debate.state === 'running' && now - last > STALE_MS) {
    debate.state = 'interrupted'
  }
  debate.turns.forEach((turn, i) => {
    if (!turn.done && debate.state === 'running') {
      turn.seconds = Math.max(0, Math.round((now - (startedAt[i] ?? now)) / 1000))
    }
  })

  return debate
}
