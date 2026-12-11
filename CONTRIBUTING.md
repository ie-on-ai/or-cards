# Contributing

Corrections are welcome. Open an issue with the card number and what looks wrong; for a wrong number, include the
command you ran and what it printed.

If you send a change:

- Run `python3 -m unittest discover -s tests` and `python3 check_examples.py --only <NN>` for every card you touched;
  both must pass.
- If an answer changes on purpose, update the card's `output.txt`, its `VERIFY.md` (how the new answer was checked)
  and its summary together.
- Use synthetic or textbook-style numbers only: no company data, names or documents.
- By contributing you agree that your code is licensed under the Apache License 2.0 and your text under CC BY 4.0,
  like the rest of the repository.

## How this was made

The examples, checks and text were written with AI coding assistants (Claude Code and OpenCode) under Kay Park's
direction, and Kay Park approved each card's summary before release. Each stored answer comes from a recorded run and
was confirmed by an independent check described in the card's `VERIFY.md`. Mistakes are still possible; please
report them.
