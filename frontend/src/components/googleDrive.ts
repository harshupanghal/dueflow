// Choosing one file from Google Drive. The person picks it in Google's own window, and the access
// Google gives covers only files picked this way (scope drive.file). The access ends with the
// choice: it is not kept, so the next person at this computer cannot use it.

import { ApiError, driveFile } from '../api/client'
import { googleClientId, loadGoogleAccess, loadScript } from './googleIdentity'

const PICKER_URL = 'https://apis.google.com/js/api.js'
const SCOPE = 'https://www.googleapis.com/auth/drive.file'
const MOST = 10 * 1024 * 1024

/** Google's own documents have no file; each kind is asked for as one that DueFlow reads. */
const EXPORTS: Record<string, { type: string; ending: string }> = {
  'application/vnd.google-apps.document': { type: 'application/pdf', ending: '.pdf' },
  'application/vnd.google-apps.presentation': { type: 'application/pdf', ending: '.pdf' },
  'application/vnd.google-apps.spreadsheet': { type: 'text/csv', ending: '.csv' },
}

interface Picked {
  id: string
  name: string
  mimeType: string
  sizeBytes?: number | string
}

interface Builder {
  addView(view: unknown): Builder
  setOAuthToken(token: string): Builder
  setDeveloperKey(key: string): Builder
  setAppId(id: string): Builder
  setCallback(done: (answer: { action?: string; docs?: Picked[] }) => void): Builder
  build(): { setVisible(visible: boolean): void; dispose?(): void }
}

interface PickerApi {
  PickerBuilder: new () => Builder
  DocsView: new () => { setIncludeFolders(include: boolean): unknown }
}

type PickerWindow = Window & {
  gapi?: { load(name: string, ready: { callback: () => void; onerror: () => void }): void }
  google?: { picker?: PickerApi }
}

export class DriveProblem extends Error {}

const apiKey = () => (import.meta.env.VITE_GOOGLE_API_KEY ?? '').trim()

export const driveIsSetUp = () => Boolean(googleClientId() && apiKey())

async function loadPicker(): Promise<PickerApi> {
  const here = window as PickerWindow
  if (!here.google?.picker) {
    await loadScript(PICKER_URL)
    await new Promise<void>((callback, onerror) => {
      if (here.gapi) here.gapi.load('picker', { callback, onerror })
      else onerror()
    })
  }
  if (!here.google?.picker) throw new Error('The file window of Google did not load')
  return here.google.picker
}

/** Null when the person closed Google's window or said no. */
async function askAccess(): Promise<string | null> {
  const access = await loadGoogleAccess()
  return new Promise((resolve, reject) => {
    access
      .initTokenClient({
        client_id: googleClientId(),
        scope: SCOPE,
        callback: (r) => resolve(r.access_token ?? null),
        error_callback: ({ type }) =>
          type === 'popup_failed_to_open'
            ? reject(
                new DriveProblem(
                  'Your browser blocked the window of Google. Allow it and try again.',
                ),
              )
            : resolve(null),
      })
      .requestAccessToken()
  })
}

function pick(picker: PickerApi, token: string): Promise<Picked | null> {
  return new Promise((resolve) => {
    const shown = new picker.PickerBuilder()
      .addView(new picker.DocsView().setIncludeFolders(true))
      .setOAuthToken(token)
      .setDeveloperKey(apiKey())
      .setAppId(googleClientId().split('-')[0])
      .setCallback(({ action, docs }) => {
        if (action !== 'picked' && action !== 'cancel') return
        resolve(action === 'picked' ? (docs?.[0] ?? null) : null)
        shown.dispose?.()
      })
      .build()
    shown.setVisible(true)
  })
}

async function download(token: string, picked: Picked): Promise<File> {
  const asFile = EXPORTS[picked.mimeType]
  if (!asFile && picked.mimeType.startsWith('application/vnd.google-apps.'))
    throw new DriveProblem('That kind of Google file cannot be used here.')
  if (Number(picked.sizeBytes ?? 0) > MOST) throw new DriveProblem('A file can have up to 10 MB.')
  const data = await driveFile(token, picked.id, asFile?.type)
  if (data.size > MOST) throw new DriveProblem('A file can have up to 10 MB.')
  return new File([data], picked.name + (asFile?.ending ?? ''), {
    type: asFile?.type ?? picked.mimeType,
  })
}

/** The file a person chose in their Drive, or null when they chose none. */
export async function chooseFromDrive(): Promise<File | null> {
  try {
    const picker = await loadPicker()
    const token = await askAccess()
    const picked = token && (await pick(picker, token))
    return token && picked ? await download(token, picked) : null
  } catch (problem) {
    if (problem instanceof DriveProblem || problem instanceof ApiError) throw problem
    throw new DriveProblem('Google Drive could not be opened. Try again in a moment.')
  }
}
