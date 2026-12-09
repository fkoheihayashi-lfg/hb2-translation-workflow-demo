# HB2 Translation Workflow Demo

Portfolio project by **Kohei Hayashi**.

![Synthetic translation request preview with the reference number and price masked.](docs/demo.png)

*Rendered from the offline demo output; not a screenshot of the native app.*

**See what leaves your device before you approve a translation.** This offline demo uses a synthetic booking email. It masks a reference number and a price, shows the full outgoing request, then restores both values in the Japanese result.

## Try it in 30 seconds

Run these commands from the repository folder with Python 3.10 or later. The standard library is enough. No account, API key, or internet connection is needed.

```sh
python3 -B workflow.py
```

1. Compare the original email with the JSON preview. The preview shows the destination, system instruction, and masked email.
2. Type `send` and press Enter to approve. The simulator returns a fixed Japanese reply. The demo restores `REF-7824` and `$840.00` locally, including the blank lines shown in [the expected result](examples/expected-output.txt).
3. Run it again and press Enter without typing anything. Expect `Canceled. Simulator calls: 0.`

```sh
python3 -B -m unittest discover -s tests -v
```

## Design decisions

- **Approval covers the actual request.** The preview displays the exact JSON bytes handed to the simulator after an explicit `send`. Canceling or closing input makes zero calls.
- **Restore on the device.** The simulator receives placeholders in place of designated values. The value mapping stays in the workflow. Missing, duplicate, unknown, or malformed placeholders cause the demo to withhold the result.
- **Make the boundary testable.** The replayed translation is predictable, so the tests can inspect the outgoing bytes and compare the whole result, including paragraph breaks.

## What was verified

**This demo.** The regression tests cover preview-to-payload equality, cancellation, designated values staying out of the request, repeated and overlapping matches, restoration, paragraph breaks, and rejecting corrupted replies. The demo replays one fixture and does not assess translation quality or detect sensitive text automatically.

**Original HB2 application.** In a macOS VM, release `F7659BA2` received a live OpenAI chat response and translated a synthetic Word document into Japanese. It restored two protected values and saved a readable 25-point PDF. A Claude authentication check returned HTTP 401, so live Claude chat and translation success were unverified. This separate repository contains newly written demo code and synthetic fixtures. It does not include the native app, Word or PDF handling, or a live provider connection.

## Safe sharing

Use only the included synthetic email for demonstrations. The terminal prints the original and the restored translation; screenshots and saved transcripts can expose values that do not appear in the simulator request. The demo masks only the designated exact strings and never sends anything off-device. A matching placeholder count does not establish translation accuracy or preserve meaning, so review the final text before using it.
