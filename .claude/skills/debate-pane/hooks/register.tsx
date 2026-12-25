import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Debate, Run, Turn, View } from '../types'
import { clean, fakeReason, isProgram, kindName, parse } from './debates'
import { readable } from './readable'

const PANE = 'debates'
const LATEST = 'latest'
const view = atom(
  { plugin: 'debate-pane', key: 'view' } as const,
  { runs: [], debate: null } as View,
  { shape: 'view-1' },
)
const picked = atom({ plugin: 'debate-pane', key: 'picked' } as const, '', {
  shape: 'picked-1',
})
const opened = atom(
  { plugin: 'debate-pane', key: 'opened' } as const,
  [] as string[],
  { shape: 'opened-1' },
)

type Memory = {
  // A run's kind and topic never change: each file is read once for the list.
  heads: Map<string, Run>
  cwd: string
  busy: boolean
  shown: string
  // Runs from this UTC time on open the pane by themselves, each once.
  since: string
  announced: string
}

/** The bus of the repository the session is in, found from its folder up. */
async function folder($: EngineInterface, cwd: string) {
  // Windows takes "/" too; elsewhere "\\" can be part of a name and stays.
  const path = /^([A-Za-z]:|\\\\)/.test(cwd) ? cwd.replace(/\\/g, '/') : cwd
  const root = path.replace(/\/+$/, '')

  for (let dir = root; ; dir = dir.slice(0, dir.lastIndexOf('/'))) {
    try {
      await $.fs.stat(`${dir}/.agent`)

      return `${dir}/.agent/bus/debates`
    } catch {
      if (!dir.includes('/')) return `${root}/.agent/bus/debates`
    }
  }
}

/** The commands that start a debate: `/debates` only shows them. */
function startHint(topic: string) {
  return [
    'No debate was started: /debates only shows them. To start one, send:',
    `/hidden-war-room ${topic}`,
    '',
    'Or, with the same text: /council-of-sages to attack a plan, /agent-arena to choose between options, /true-arena to compare models.',
  ].join('\n')
}

async function load($: EngineInterface, dir: string, run: string) {
  try {
    return parse(await $.fs.read(`${dir}/${run}.jsonl`), await $.clock.now())
  } catch {
    return null
  }
}

async function refresh($: EngineInterface, memory: Memory) {
  if (memory.busy) return
  memory.busy = true
  try {
    const dir = await folder($, memory.cwd)
    let names: string[] = []

    try {
      names = (await $.fs.list(dir))
        .filter(f => f.kind === 'file' && f.name.endsWith('.jsonl'))
        .map(f => f.name.slice(0, -'.jsonl'.length))
        .sort()
        .reverse()
    } catch {
      // No debate has been recorded yet.
    }

    const runs: Run[] = []

    for (const run of names) {
      let head = memory.heads.get(run)

      if (!head) {
        const debate = await load($, dir, run)

        if (!debate) continue
        head = { run, kind: debate.kind, topic: debate.topic }
        memory.heads.set(run, head)
      }
      runs.push(head)
    }

    await announce($, memory, runs)

    const choice = await read($, picked)
    const current = runs.find(r => r.run === choice) ?? runs[0]
    const debate = current ? await load($, dir, current.run) : null
    const next: View = { runs, debate }
    const key = JSON.stringify(next)

    // Written only on a change, so an idle pane is not redrawn every second.
    if (key !== memory.shown) {
      await update($, view, () => next)
      memory.shown = key
    }
  } finally {
    memory.busy = false
  }
}

/** Opens the pane for a debate that began during this session, from anywhere. */
async function announce($: EngineInterface, memory: Memory, runs: Run[]) {
  const newest = runs[0]

  if (!memory.since || !newest || newest.run.slice(0, 15) < memory.since) return
  if (newest.run === memory.announced) return
  memory.announced = newest.run
  await update($, picked, () => '')
  try {
    const { isPlaced } = await $.ui.open({ id: PANE, title: 'Debates' })

    // A narrow terminal does not show a pane that the user did not ask for.
    if (!isPlaced) await $.ui.toast('A debate has started: /debates shows it.')
  } catch {
    // Nothing draws here: the debate goes on without its pane.
  }
}

export const register: Register = on => {
  const memory: Memory = { heads: new Map(), cwd: '.', busy: false, shown: '', since: '', announced: '' }

  on('session.start', async ($, e, next) => {
    memory.cwd = e.cwd
    if (e.isInteractive) {
      // The form of the time in a run id: 20261224T101500
      memory.since = new Date(await $.clock.now())
        .toISOString()
        .slice(0, 19)
        .replace(/[-:]/g, '')
    }
    await $.command.register({
      name: PANE,
      description: 'Show agent debates in a pane (/hidden-war-room starts one)',
      immediate: true,
    })
    $.clock.every(1000, () => void refresh($, memory))

    return next(e)
  })

  on('command.run', { command: PANE }, async ($, e) => {
    await refresh($, memory)
    const { isPlaced } = await $.ui.open({ id: PANE, title: 'Debates' })

    const text = isPlaced
      ? 'Debates pane opened.'
      : 'This surface cannot show the debates pane.'
    const topic = e.args.trim()

    return { text: topic ? `${text}\n\n${startHint(topic)}` : text }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Select, Markdown } = $.ui.resolve(e)
    const { runs, debate } = await read($, view)
    const choice = await read($, picked)
    const open = await read($, opened)

    if (!debate) {
      return (
        <Text dimColor>No debates recorded in .agent/bus/debates/ yet.</Text>
      )
    }

    const speaking =
      debate.state === 'running' ? debate.turns.filter(t => !t.done) : []
    const waiting = debate.agents.filter(
      a => !debate.turns.some(t => t.agent === a),
    )
    const rounds = [...new Set(debate.turns.map(t => t.round))].sort(
      (a, b) => a - b,
    )
    const fakes = debate.turns.filter(t => fakeReason(t) !== '').length

    const answer = (turn: Turn, id: string) => {
      const isOpen = open.includes(id)
      const status = !turn.done
        ? debate.state === 'running'
          ? `speaking now, ${turn.seconds}s`
          : 'never finished'
        : `${turn.seconds}s`

      return (
        <Box flexDirection="column">
          <Box flexDirection="row" gap={1}>
            <Text weight="semibold">
              {turn.done ? '' : '▶ '}
              {turn.agent}
            </Text>
            <Text dimColor>{status}</Text>
          </Box>
          {turn.done && turn.error === '' && (
            <Text dimColor>
              {isProgram(turn)
                ? 'a program, not a model'
                : `model: ${turn.model || 'not reported'}${turn.source && ` via ${turn.source}`}`}
            </Text>
          )}
          {fakeReason(turn) !== '' && (
            <Text color="error">
              ⚠ NOT A MODEL ANSWER ({fakeReason(turn)})
            </Text>
          )}
          {turn.error !== '' && <Text color="error">error: {turn.error}</Text>}
          {turn.text !== '' && (
            <Box flexDirection="row">
              <Button
                key={id}
                label={isOpen ? 'Hide answer' : 'Show answer'}
                onPress={() =>
                  update($, opened, list =>
                    list.includes(id)
                      ? list.filter(one => one !== id)
                      : [...list, id],
                  )
                }
              />
            </Box>
          )}
          {isOpen &&
            (isProgram(turn) ? (
              <Text>{turn.text}</Text>
            ) : (
              <Markdown text={readable(turn.text, turn.truncated)} />
            ))}
          {isOpen && turn.truncated && (
            <Text dimColor>(cut at 8000 characters)</Text>
          )}
        </Box>
      )
    }

    const verdict = (d: Debate) => (
      <Box flexDirection="column">
        <Text weight="bold">Verdict</Text>
        {d.state === 'running' && <Text dimColor>not issued yet</Text>}
        {d.state === 'interrupted' && (
          <Text color="warning">
            interrupted: no new events for over 10 minutes
          </Text>
        )}
        {d.state === 'failed' && (
          <Text color="error">debate failed: {d.error}</Text>
        )}
        {d.state === 'completed' && fakes > 0 && (
          <Text color="error">
            ⚠ NOT A REAL VERDICT: {fakes} of {d.turns.length} turns are not
            model answers
          </Text>
        )}
        {d.outcome !== '' && <Text weight="semibold">{d.outcome}</Text>}
        {d.confidence !== '' && <Text dimColor>confidence: {d.confidence}</Text>}
        {d.veto && <Text color="error">veto triggered</Text>}
        {d.summary !== '' && (
          // `arbitrator.py` cuts a verdict it cannot read at 300 characters.
          <Markdown text={readable(d.summary, d.summary.length >= 300)} />
        )}
      </Box>
    )

    return (
      <Box flexDirection="column" gap={1}>
        <Select
          key="run"
          label="Debate"
          value={runs.some(r => r.run === choice) ? choice : LATEST}
          options={[
            { value: LATEST, label: 'Latest (follow)' },
            ...runs.map(r => ({
              value: r.run,
              // A run id starts with its UTC time: 20261224T101500-...
              label: clean(
                `${r.run.slice(9, 11)}:${r.run.slice(11, 13)} UTC ${kindName(r.kind)}: ${r.topic}`,
              )
                .replace(/\n/g, ' ')
                .slice(0, 70),
            })),
          ]}
          onSelect={async value => {
            await update($, picked, () => (value === LATEST ? '' : value))
            await refresh($, memory)
          }}
        />
        <Box flexDirection="column">
          <Text weight="bold">{debate.topic}</Text>
          <Text dimColor>
            {kindName(debate.kind)} · {debate.state}
          </Text>
          <Text>
            Speaking now: {speaking.map(t => t.agent).join(', ') || 'nobody'}
          </Text>
        </Box>
        {rounds.map(round => (
          <Box flexDirection="column" gap={1}>
            <Text weight="bold">Round {round}</Text>
            {debate.turns.map((turn, i) =>
              turn.round === round ? answer(turn, `${debate.run}/${i}`) : null,
            )}
          </Box>
        ))}
        {waiting.length > 0 && (
          <Text dimColor>
            {debate.state === 'running' ? 'Not spoken yet' : 'Did not speak'}:{' '}
            {waiting.join(', ')}
          </Text>
        )}
        {verdict(debate)}
      </Box>
    )
  })
}
