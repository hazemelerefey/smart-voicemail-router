import React from 'react'

function renderInline(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = []
  const tokenRe = /(\*\*[^*]+\*\*|`[^`]+`)/g
  let lastIndex = 0
  let match: RegExpExecArray | null
  let keyIdx = 0

  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    if (token.startsWith('**') && token.endsWith('**')) {
      parts.push(
        <strong key={`b-${keyIdx++}`} className='font-semibold text-foreground'>
          {token.slice(2, -2)}
        </strong>
      )
    } else if (token.startsWith('`') && token.endsWith('`')) {
      parts.push(
        <code
          key={`c-${keyIdx++}`}
          className='rounded bg-surface-2 px-1.5 py-0.5 font-mono text-xs text-foreground'
        >
          {token.slice(1, -1)}
        </code>
      )
    }
    lastIndex = match.index + token.length
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex))
  }
  return parts
}

export function ChatMarkdown({ content }: { content: string }) {
  const lines = content.replace(/\r\n/g, '\n').split('\n')
  const blocks: React.ReactNode[] = []
  let i = 0
  let blockKey = 0

  while (i < lines.length) {
    const rawLine = lines[i]
    const trimmed = rawLine.trim()

    if (!trimmed) {
      i += 1
      continue
    }

    // Ordered list block
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''))
        i += 1
      }
      blocks.push(
        <ol key={`ol-${blockKey++}`} className='ms-5 list-decimal space-y-1.5'>
          {items.map((item, idx) => (
            <li key={idx} className='leading-relaxed'>
              {renderInline(item)}
            </li>
          ))}
        </ol>
      )
      continue
    }

    // Unordered list block
    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push(
        <ul key={`ul-${blockKey++}`} className='ms-5 list-disc space-y-1.5'>
          {items.map((item, idx) => (
            <li key={idx} className='leading-relaxed'>
              {renderInline(item)}
            </li>
          ))}
        </ul>
      )
      continue
    }

    // Markdown heading (render cleanly as medium-weight subhead without giant scale shift)
    if (/^#{1,3}\s+/.test(trimmed)) {
      const headingText = trimmed.replace(/^#{1,3}\s+/, '')
      blocks.push(
        <p key={`h-${blockKey++}`} className='font-semibold text-foreground'>
          {renderInline(headingText)}
        </p>
      )
      i += 1
      continue
    }

    // Paragraph lines merged until blank line or list
    const paraLines: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() !== '' &&
      !/^\d+\.\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^#{1,3}\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim())
      i += 1
    }
    blocks.push(
      <p key={`p-${blockKey++}`} className='leading-relaxed'>
        {renderInline(paraLines.join(' '))}
      </p>
    )
  }

  return (
    <div className='max-w-prose space-y-2.5 text-sm leading-relaxed text-chat-assistant-fg' dir='auto'>
      {blocks}
    </div>
  )
}
