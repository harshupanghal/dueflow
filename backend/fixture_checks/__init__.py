"""Checks that keep the golden set of invented invoice packs (U14) honest.

Pure rule modules (``money``, ``dates``, ``groundtruth``, ``packset``, ``review``, ``identifiers``,
``pdfpolicy``, ``imagepolicy``, ``uploads``, ``register``, ``repoguard``) decide over plain values and
touch no file, clock or library. The reader modules (``readers``, ``pdfreader``) read files and PDFs and
return plain data; they decide nothing. Not part of the running application.
"""
