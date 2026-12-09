# Font for the golden-set generator

`NotoSansDevanagari-Regular.ttf` is Noto Sans Devanagari, Regular, hinted TrueType, from the Noto project
(https://github.com/notofonts/notofonts.github.io, path
`fonts/NotoSansDevanagari/hinted/ttf/NotoSansDevanagari-Regular.ttf`), downloaded once on 2026-12-08.
Licence: SIL Open Font License 1.1, in `OFL.txt`. Its SHA-256 is in `NotoSansDevanagari-Regular.ttf.sha256`;
the generator and a test refuse to run when the file does not match it.

The font covers Devanagari, digits and common punctuation but not Latin letters, so Latin text in the
documents uses the PDF built-in Helvetica (text PDFs) or Pillow's bundled font (scans and images).
