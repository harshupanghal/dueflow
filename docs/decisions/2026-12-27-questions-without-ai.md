# Questions in plain words, without AI

Decided on 2026-12-27, when the user asked to build every remaining part without calling AI (the
project is on a free Gemini plan).

| Way | Result |
|---|---|
| **Fixed rules over a closed set of questions (chosen)** | Costs nothing, always gives the same answer, sends nothing outside, and every figure comes from the code the screens use. It understands only what is in the set |
| AI turns the question into one of the same set | Understands more wordings. Needs an AI call per question and sends the question, with buyer names in it, to the provider |
| AI writes the answer or a database query | Can be wrong in ways nobody sees. Money must come from fixed code, so not acceptable |

Consequences:

- Every word must be accounted for. A question half understood is a wrong answer, so one unexpected
  word means no answer: the word is named and the possible questions are offered.
- "What do we owe" is refused, not answered with what customers owe.
- If AI may be used later, it can take the place of `ask/understand.py` only: it would pick one of the
  same kinds of question, and the answers stay as they are.
