import type { InputHTMLAttributes } from 'react'

interface Props extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  testId: string
}

/** A labelled input; the label is tied to the control for screen readers. */
export function Field({ label, testId, id, ...rest }: Props) {
  const inputId = id ?? testId
  return (
    <div style={{ marginBottom: 8 }}>
      <label htmlFor={inputId} style={{ display: 'block' }}>
        {label}
      </label>
      <input id={inputId} data-testid={testId} {...rest} />
    </div>
  )
}

export function ErrorLine({ message }: { message: string | null }) {
  if (!message) return null
  return (
    <p role="alert" data-testid="error-message" style={{ color: '#b00020' }}>
      {message}
    </p>
  )
}
