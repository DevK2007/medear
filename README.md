# Meďear V7.2 | WhatsApp-first patient delivery

Synthetic demonstration only. Not a certified medical device or production EHR. The primary purpose is helping a patient who cannot read understand the doctor-approved visit and medication instructions in their preferred language.

## Windows setup
1. Stop V6.1 (Ctrl+C). Extract this ZIP to a new folder `medear_v7` on the desktop. Keep the previous folder as backup.
2. Copy your working `.env` beside `server.py`. Never upload the key to GitHub. Rotate any previously exposed key.
3. Run `python -m pip install -r requirements.txt` then `python server.py` from that folder.
4. Open http://localhost:3000 in Chrome, press Ctrl+F5, and check the V7.2 badge.
5. A new SQLite database is created automatically. If you need earlier synthetic visit data, stop both servers and copy the old `data` folder. Old approved visits without a verified V6 explanation must be reviewed again; the history is still readable.

## Workflow
- Choose a synthetic patient. Record naturally with default auto-language detection (Sarvam), then finish recording. Speaker identification combines batch acoustic separation when eligible and contextual role suggestions. Confirm doctor/patient roles; unknown roles cannot provide treatment orders.
- Review the summary and explicit medication instructions. Correct transcription errors and clarify missing dosage units. Generate **Prepare patient explanation**: AI receives the entire clinical summary, medication list and follow-up, not just medicine fields. It is instructed to explain reported symptoms, duration, relevant findings, the recorded diagnosis with uncertainty preserved, each medication, investigations and next steps in the patient's language. It may still make mistakes: compare every detail to the source.
- Edit the voice script if needed, click **Save revised explanation**, and verify the revised text. Check both review boxes and approve. The server binds approval to the complete summary, medication rows, patient and language; changes invalidate the preview. Audio is generated from the exact approved script. No medication is necessary for a summary-only visit.
- Delivery puts audio first, with playback speed, WAV download (Sarvam), a printable and downloadable prescription and optional WhatsApp test delivery. **Open patient view** opens a simplified mobile-friendly demo page using an expiring random token. It contains the approved explanation, audio controls, PDF and recorded diagnosis summary. Revocation disables new portal requests; already downloaded audio cannot be recalled. The URL works only while the server is accessible. Demo mode sends no messages.
- Prescription settings allow fictional clinic/doctor details and standard, compact or detailed print layouts, saved on this browser. Compact layout omits secondary summary fields; the approved full voice explanation does not change. Review the printed output before sharing.
- Transcript recovery stores unfinished synthetic transcript text in this browser for up to 24 hours. Raw audio, speaker labels and approvals are not restored. Previous visit details are expandable, including prior medicines as reference only. Timing display uses only explicitly named time-of-day/meal timings; no schedule is inferred from frequency.

## Keyless test
Choose Sunita Patil (Marathi), start consultation, select Try demo, then Prepare consultation. Confirm speaker roles, extract, prepare patient explanation, verify both checkboxes, approve and open patient view. Controlled templates cover the supplied sample in Hindi/Marathi/English. Arbitrary regional translation requires Sarvam or a supported input; unsupported text is blocked rather than guessed. Browser voice availability varies. With no key, no downloadable generated audio is available. No secret key is required for app startup.

## Tests / deployment
`python -m unittest discover -s tests -v` — 48 tests passed, including full-summary token binding, no-medication explanation, portal revocation, and exact approved text passed to mocked TTS. Existing HTTP tests updated to enforce V6's mandatory voice review gate.

`node --check public/app.js` and `node --check public/patient.js` passed.

`docker compose up --build` then http://localhost:3000. Docker execution not tested here; live browser navigation was blocked by the environment. Live Sarvam accuracy and playback require on-device verification.

## Safety and remaining scope
No production authentication or access control: doctor API is unauthenticated and demo patient links are bearer tokens, not secure clinical sharing. Use only synthetic data on a trusted local machine. AI translation can omit or alter instructions; language-script checking is not semantic verification, and human review is mandatory. No interaction checking or independent diagnosis. No real patient data, actual messaging, reminders, ABHA integration or real clinical deployment. No full medical-history AI retrieval, real-time clinical extraction, raw-audio crash recovery, separate verified per-medicine audio or patient comprehension test yet. Sarvam STT uses existing automatic audio segments, not true streaming diarization. No extra dependencies beyond V5.1.

## V6.1 conversational language update
Live Sarvam voice drafts use explicit everyday Hindi, Marathi and Indian English speaking-style prompts. Familiar loanwords are written in Devanagari for regional languages. Known keyless sample phrases and medicine templates also use natural sentences; unsupported facts still require AI or manual correction. Approved voice text and review safeguards are unchanged. Live Sarvam output has not been verified in this environment.

## V7: WhatsApp-first delivery and patient portal

Use synthetic records only. This prototype is not a medical device, a signed prescription service, or a production-secure patient system.

### Run on Windows
1. Extract the V7 archive into a fresh `medear_v7` folder. Copy your working `.env` from V6.1 (do not commit it). The ZIP does not include keys or old patient records.
2. Open PowerShell in the folder, run `python -m pip install -r requirements.txt`, then `python server.py`. Visit http://localhost:3000 and press Ctrl+F5.
3. Select a fictional patient, record or load a sample consultation, verify speakers, prepare a voice explanation in the patient's preferred language, and verify both the summary and voice text. Approve. Open Delivery.
4. Download PDF or Open patient view. The patient view offers a large play/pause button, replay, slow playback, an audio download (with Sarvam), a prescription PDF and the recorded diagnosis/complaints/follow-up. The full regional-language explanation is readable and spoken; the separate summary preserves the original clinical record language. The new PDF is a standard full summary, independent of the browser print layout presets.
5. Choose Send via WhatsApp to preview the three-message workflow. Demo mode never calls Meta or sends any message. In demo mode, generate audio using your existing Sarvam key or use installed browser voices (browser voices are not downloadable).

### Connect a real Meta test number (optional; synthetic demo only)
- Create a Meta developer app with the WhatsApp product. In the WhatsApp API setup screen, find the test business phone number ID, the access token, the Graph API version displayed in the example request and add/verify your own test recipient number. Never paste the token into chat or source code. Use only a test recipient who has agreed to receive the demo.
- Install FFmpeg on Windows (e.g. `winget install --id Gyan.FFmpeg -e`, reopen PowerShell and run `ffmpeg -version`). Docker includes FFmpeg. Sarvam's WAV is converted to a mono Ogg/Opus voice message.
- To open a portal from another device you need an HTTPS hostname with an appropriate reverse proxy. A localhost link cannot work on the patient's phone. Do not expose the complete development server on the public internet. Have the proxy allow only `/patient.html`, `/patient.js`, `/style.css`, `/api/patient-view`, `/api/patient-audio`, `/api/patient-pdf` to the public; keep all doctor routes local. Preserve Host on proxy requests. Production access controls, rate limiting, privacy compliance and medical-data security require further engineering. Use only synthetic records even with this proxy.
- Add the following to your existing local `.env`, filling in your own values. The token and operator password must be kept secret. `MEDEAR_PUBLIC_URL` must be an HTTPS origin, with no trailing path. Set `WHATSAPP_LIVE=1` only when the proxy and Meta test account are ready.

```
WHATSAPP_LIVE=0
WHATSAPP_TOKEN=your_meta_test_access_token
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
WHATSAPP_GRAPH_VERSION=version_from_meta_dashboard
WHATSAPP_TEST_RECIPIENT=country_code_and_test_number
MEDEAR_PUBLIC_URL=https://your-configured-test-domain.example
MEDEAR_OPERATOR_PASSWORD=choose_a_long_unique_password
```

- Restart Medear. If a password is configured, the doctor workspace prompts for HTTP Basic credentials: username `medear`, password as configured. Use it only over localhost or a correctly secured HTTPS connection. The token-protected patient portal does not require that operator password.
- Before sending, the test recipient must message the business number to open the 24-hour customer service window; free-form audio/document/text messages cannot be used outside it. Approved template initiation and webhooks are not implemented in V7. The checkbox is an operator attestation, not automatic window verification.
- In Delivery, click Send via WhatsApp, enter the test recipient number, confirm number and consent and the messaging window, then Send 3 messages. The application uploads media to Meta and sends native voice (`voice: true`), prescription PDF and a personal portal link. Meta acceptance is not confirmation of receipt. A partial or unknown attempt is recorded and cannot be blindly resent; inspect Meta before any manual retry. Previously delivered media cannot be recalled by revoking a link.
- The portal token expires seven days after approval and revocation blocks new requests. Anyone with a valid link can access the synthetic visit; this is not patient identity authentication. Downloaded material and media already sent remain outside Medear's control. No real clinical records should be used.
- If the PDF contains non-Latin fields, configure `MEDEAR_PDF_FONT` to the path to a locally installed font with coverage for those fields (e.g. Nirmala UI for Devanagari on Windows). ReportLab shaping support is required for Devanagari. Unsupported content is blocked rather than silently corrupted. Browser Print / Save PDF remains available. The tested PDF uses Latin clinical fields; Indic PDF rendering needs local verification.

Official API references: https://www.postman.com/meta/whatsapp-business-platform/request/goznbg0/send-audio-message-by-id and https://developers.facebook.com/documentation/business-messaging/whatsapp/overview .

### Tests
`python -m unittest discover -s tests -v` (53 tests in this build). `node --check public/app.js` and `node --check public/patient.js` for syntax. The live Meta and Sarvam paths need your own credentials for real delivery tests. No actual messages were sent during automated tests. Docker runtime and full interactive browser flow not verified here.

## V7.2 localization hotfix
Common medical terms in Hindi/Marathi drafts are normalized into spoken equivalents. Sparse mixed-script words are accepted when regional prose predominates; English-heavy drafts remain blocked. This is a script heuristic, not proof of translation accuracy. Doctor review of the exact final text remains mandatory.
