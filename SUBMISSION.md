# Round 2 evaluator quick start

Run from the repository root:

```sh
docker compose up --build
```

Open http://localhost:3000. No `.env` or API key is required to start. The port is bound to the local host for this synthetic-data demo. The Docker smoke test runs on GitHub Actions on pushes and can also be run manually.

## Keyless demo
Choose Sunita Patil (Marathi), start a consultation and load the sample conversation. Prepare consultation, confirm the speaker roles and extract. Prepare the patient explanation, verify both checkboxes and approve. Open delivery and view the prescription PDF and patient portal. Live Sarvam speech and AI require optional credentials; keyless speech uses browser voice availability, and WhatsApp is simulated. No real patient data should be entered.

## Optional live features
See README.md and .env.example. Never commit an actual .env, tokens, local recordings or databases. Live WhatsApp delivery is not required for the keyless demo.

## Validation
58 backend tests passed in the development environment. Docker execution is not verified until the GitHub Actions run succeeds. The smoke test checks startup, not live AI accuracy or browser interaction.
