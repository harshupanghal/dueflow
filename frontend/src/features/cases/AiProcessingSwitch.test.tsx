import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { AiProcessingSwitch } from './AiProcessingSwitch'

afterEach(() => vi.unstubAllGlobals())

describe('AI processing switch', () => {
  it('shows the notice and records its version when turned on', async () => {
    const { calls } = mockApi({
      'PUT /v1/workspace/ai-processing': () => jsonResponse({ enabled: true }),
    })
    render(<AiProcessingSwitch initiallyOn={false} />)
    expect(screen.getByTestId('ai-processing')).toHaveTextContent('sent to a hosted AI provider')
    await userEvent.click(screen.getByTestId('ai-processing-switch'))
    await waitFor(() => expect(screen.getByTestId('ai-processing-switch')).toBeChecked())
    expect(JSON.parse(calls[0].init.body as string)).toEqual({
      enabled: true,
      consentNoticeVersion: 'v1',
    })
  })
})
