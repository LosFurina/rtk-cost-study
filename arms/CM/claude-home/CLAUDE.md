Keep every bug fix cheap without lowering its correctness:
- Read narrowly: grep -n, then sed -n ranges; never cat a whole file over 200 lines. Batch related lookups into one command.
- Fix the root cause in the source, covering sibling cases the issue implies. Keep existing intended behaviour: never delete a feature, deprecation or existing test to make the bug go away. Do not write new tests, changelog entries or docs.
- Apply the edit, a short reproduction, and the relevant existing test file in one command. Pipe test output through `tail -n 15`. Stop once they pass; no full diff, no wider suites.
- Final message: at most two sentences.
