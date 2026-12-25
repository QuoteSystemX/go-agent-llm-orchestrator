export type Turn = {
  agent: string
  round: number
  done: boolean
  /** Whole seconds: how long the turn took, or has been running. */
  seconds: number
  error: string
  text: string
  truncated: boolean
  source: string
  model: string
}

export type Debate = {
  run: string
  kind: string
  topic: string
  agents: string[]
  turns: Turn[]
  state: 'running' | 'completed' | 'failed' | 'interrupted'
  error: string
  outcome: string
  summary: string
  confidence: string
  veto: boolean
}

export type Run = { run: string; kind: string; topic: string }

export type View = { runs: Run[]; debate: Debate | null }

declare module 'claude-code' {
  interface PluginState {
    'debate-pane': {
      view: Shaped<View>
      /** The run the person picked; empty follows the newest one. */
      picked: Shaped<string>
      /** `<run>/<turn index>` of the answers that are expanded. */
      opened: Shaped<string[]>
    }
  }
}
