import { clean } from './debates'

type Json = null | boolean | number | string | Json[] | { [key: string]: Json }

/** Short facts that make the heading of an item, in this order. */
const HEAD = ['id', 'critique_id', 'category', 'severity', 'status']

/** Fields that are the item's main text and need no label. */
const BODY = ['description', 'summary', 'resolution']

/** Fields that the roles are told to answer with: they tell an answer from an example. */
const ROLE = ['critiques', 'resolutions', 'veto', 'alignment_score', 'need_new_agent']

const VERDICT = ['approved', 'rejected', 'conditional']

const isObject = (v: Json): v is { [key: string]: Json } =>
  typeof v === 'object' && v !== null && !Array.isArray(v)

const label = (key: string) => {
  const words = key.replace(/_/g, ' ').trim()

  return words.charAt(0).toUpperCase() + words.slice(1)
}

const scalar = (v: Json) =>
  v === true ? 'yes' : v === false ? 'no' : v === null ? 'none' : String(v)

/** Text of a value; a code fence left open would swallow all that follows. */
const textOf = (v: Json): string => {
  const value = scalar(v)
  const last = split(value).pop()!

  return last.code && !last.closed
    ? `${value}\n${FENCE.exec(last.lines[0]!)![1]}`
    : value
}

/** A list of Markdown paragraphs. */
const paragraphs = (value: Json): string[] => {
  if (Array.isArray(value)) {
    if (value.length === 0) return ['none']

    return value.some(v => typeof v === 'object' && v !== null)
      ? value.flatMap(paragraphs)
      : [value.map(v => `- ${textOf(v).replace(/\n/g, '\n  ')}`).join('\n')]
  }
  if (!isObject(value)) return [textOf(value)]

  const facts = HEAD.filter(k => typeof value[k] === 'string' && value[k])
  const head = facts.map(k => scalar(value[k]!))

  if (typeof value.accepted === 'boolean') {
    head.push(value.accepted ? 'accepted' : 'not accepted')
  }

  const rest = Object.entries(value).filter(
    ([k, v]) =>
      !facts.includes(k) && !(k === 'accepted' && typeof v === 'boolean'),
  )

  return [
    ...(head.length > 0 ? [`**${head.join(' · ')}**`] : []),
    ...rest.flatMap(([k, v]) => {
      if (typeof v !== 'object' || v === null) {
        const own = textOf(v)

        if (BODY.includes(k)) return [own]

        // Several lines can hold a code block, which needs lines of its own.
        return own.includes('\n')
          ? [`**${label(k)}:**`, own]
          : [`**${label(k)}:** ${own}`]
      }

      return [`**${label(k)}:**`, ...paragraphs(v)]
    }),
  ]
}

const parsed = (text: string, alone: boolean): string | null => {
  try {
    const value = JSON.parse(text) as Json

    if (typeof value !== 'object' || value === null) return null

    return alone || (isObject(value) &&
        (ROLE.some(k => k in value) || VERDICT.includes(String(value.status))))
      ? paragraphs(value).join('\n\n')
      : null
  } catch {
    return null
  }
}

/**
 * JSON cut in the middle, closed again. It is cut inside a text in most cases,
 * and that text is kept; otherwise only the unfinished name or number goes.
 */
const mended = (text: string, alone: boolean): string | null => {
  const open: string[] = []
  const closers = () => [...open].reverse().join('')
  let quoted = false
  let beforeComma = ''
  let end = text.length

  for (let i = 0; i < text.length; i++) {
    const c = text[i]!

    if (quoted) {
      if (c === '\\') {
        const length = text[i + 1] === 'u' ? 6 : 2

        if (i + length > text.length) {
          end = i
          break
        }
        i += length - 1
      } else if (c === '"') quoted = false
    } else if (c === '"') quoted = true
    else if (c === '{') open.push('}')
    else if (c === '[') open.push(']')
    else if (c === '}' || c === ']') open.pop()
    else if (c === ',') beforeComma = text.slice(0, i) + closers()
  }

  return (
    parsed(text.slice(0, end) + (quoted ? '"' : '') + closers(), alone) ??
    parsed(beforeComma, alone)
  )
}

const FENCE = /^\s*(`{3,}|~{3,})\s*([^`]*)$/

type Part = { code: boolean; info: string; lines: string[]; closed: boolean }

/** The text split at its code fences; the fence lines stay in the code parts. */
const split = (text: string): Part[] => {
  const parts: Part[] = [{ code: false, info: '', lines: [], closed: true }]
  let fence = ''

  for (const line of text.split('\n')) {
    const [, marks = '', info = ''] = FENCE.exec(line) ?? []
    const last = parts[parts.length - 1]!

    if (!fence && marks) {
      fence = marks
      parts.push({ code: true, info: info.trim(), lines: [line], closed: false })
    } else {
      last.lines.push(line)
      if (fence && marks.startsWith(fence) && !info.trim()) {
        fence = ''
        last.closed = true
        parts.push({ code: false, info: '', lines: [], closed: true })
      }
    }
  }

  return parts
}

/** Where the object or list that starts at `from` ends; 0 if it does not. */
const endOf = (text: string, from: number): number => {
  let depth = 0
  let quoted = false

  for (let i = from; i < text.length; i++) {
    const c = text[i]!

    if (quoted) {
      if (c === '\\') i++
      else if (c === '"') quoted = false
    } else if (c === '"') quoted = true
    else if (c === '{' || c === '[') depth++
    else if ((c === '}' || c === ']') && --depth === 0) return i + 1
  }

  return 0
}

/** Prose, in which a role's object may take whole lines of its own. */
const prose = (text: string, only: boolean, cut: boolean): string => {
  const starts = [...text.matchAll(/^[ \t]*[{[]/gm)].slice(0, 20)

  let read = 0

  for (const { index } of starts) {
    if (index < read) continue // A part of an example.

    const alone = only && text.slice(0, index).trim() === ''
    const end = endOf(text, index)

    read = end

    const after = text.slice(end)
    const object =
      end === 0
        ? cut
          ? mended(text.slice(index), alone)
          : null
        : /^[ \t]*(\n|$)/.test(after)
          ? parsed(text.slice(index, end), alone && after.trim() === '')
          : null

    if (object) {
      return `${text.slice(0, index)}\n${object}\n${end === 0 ? '' : after}`
    }
  }

  return text
}

/**
 * Markdown in which no link hides its address: an invisible space parts the
 * brackets of links and link definitions, wherever they are, so that code looks
 * the same and nothing depends on where Markdown sees code.
 */
const unlinked = (markdown: string): string =>
  markdown.replace(/\](?=[(:])|<(?=a[\s/>])/gi, '$&\u200b')

/**
 * A model's answer as Markdown. Roles that must answer in JSON are read by a
 * script, so their JSON is turned into headings, paragraphs and lists. The rest
 * stays as written, also a JSON example inside a text.
 */
export const readable = (text: string, truncated = false): string => {
  const parts = split(text)
  const markdown = parts.map((part, i) => {
    const cut = truncated && i === parts.length - 1
    const whole = part.lines.join('\n')

    // Whether the rest of the answer is blank.
    const only = parts.every(p => p === part || !p.lines.join('').trim())

    if (!part.code) return prose(whole, only, cut)
    if (!/^(json)?$/i.test(part.info)) return whole

    const inside = part.lines.slice(1, part.closed ? -1 : undefined).join('\n')
    const object =
      parsed(inside, only) ?? (cut ? mended(inside, only) : null)

    return object ? `\n${object}\n` : whole
  })

  // JSON escapes can bring back control characters that `parse` removed.
  return unlinked(
    clean(markdown.join('\n')).replace(/^(\s*\n)+/, '').trimEnd(),
  )
}
