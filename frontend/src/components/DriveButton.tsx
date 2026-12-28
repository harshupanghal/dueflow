import IconButton from '@mui/material/IconButton'
import InputAdornment from '@mui/material/InputAdornment'
import Tooltip from '@mui/material/Tooltip'
import { useRef, useState } from 'react'
import { errorText } from '../api/client'
import { chooseFromDrive, DriveProblem } from './googleDrive'
import { Icon } from './Icon'

interface Props {
  disabled?: boolean
  onProblem: (message: string | null) => void
}

/** Puts a file from Google Drive into the file field it sits in, as if it had been chosen there. */
export function DriveButton({ disabled, onProblem }: Props) {
  const button = useRef<HTMLButtonElement>(null)
  const [busy, setBusy] = useState(false)

  async function choose() {
    const input = button.current
      ?.closest('.MuiInputBase-root')
      ?.querySelector<HTMLInputElement>('input[type="file"]')
    if (!input) return
    setBusy(true)
    onProblem(null)
    try {
      const file = await chooseFromDrive()
      if (!file) return
      const chosen = new DataTransfer()
      chosen.items.add(file)
      input.files = chosen.files
      input.dispatchEvent(new Event('change', { bubbles: true }))
    } catch (e) {
      onProblem(e instanceof DriveProblem ? e.message : errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <InputAdornment position="end">
      <Tooltip title="Choose from Google Drive" describeChild>
        <span>
          <IconButton
            ref={button}
            size="small"
            aria-label="Choose from Google Drive"
            disabled={disabled || busy}
            onClick={() => void choose()}
          >
            <Icon name="drive" fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
    </InputAdornment>
  )
}
