import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import type { Library } from './types'
import { AUDIENCES, KINDS } from './words'

interface Props {
  audiences: Library['audiences']
  onSaved: (library: Library) => void
  onCancel: () => void
}

/** One company document. It is searched only after an Owner approved it. */
export function DocumentForm({ audiences, onSaved, onCancel }: Props) {
  return (
    <LineFileForm<Library>
      label="Add a company document"
      path="/v1/knowledge/documents"
      testId="document"
      fileLabel="File"
      fileHint="A PDF, PNG or JPEG up to 10 MB. Save a Word file as PDF first. A scan can have up to 5 pages and takes some seconds to read."
      saveLabel="Add document"
      onSaved={onSaved}
      onCancel={onCancel}
    >
      <Field
        label="Title"
        name="title"
        testId="document-title"
        placeholder="For example: Incoming inspection"
        helperText="A newer document of the same title takes the place of the old one once approved."
        required
      />
      <Field label="Kind" name="kind" testId="document-kind" select>
        {Object.entries(KINDS).map(([kind, label]) => (
          <option key={kind} value={kind}>
            {label}
          </option>
        ))}
      </Field>
      <Field label="Who may find and open it" name="audience" testId="document-audience" select>
        {audiences.map((audience) => (
          <option key={audience} value={audience}>
            {AUDIENCES[audience]}
          </option>
        ))}
      </Field>
    </LineFileForm>
  )
}
