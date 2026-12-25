const quoted = (text: string) => `"${text.replaceAll('"', '""')}"`

/** Rows a person checked, as a file of lines that the server reads and checks like any other. */
export function csvFile(titles: string[], rows: string[][], fileName: string): File {
  const lines = [titles.join(','), ...rows.map((row) => row.map(quoted).join(','))]
  return new File([lines.join('\n')], fileName, { type: 'text/csv' })
}
