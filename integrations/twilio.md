# Twilio — Integration Setup

## What this does for Restauro
Sends SMS messages for three workflows: (a) post-visit NPS survey links sent within 2 hours of
a dining visit, (b) waitlist status notifications when a table is ready, and (c) reservation
confirmations and reminders. All SMS is outbound from Restauro to diners; no inbound SMS
handling is required in the initial implementation.

## First needed in
Build 9 — Guest Experience & Reviews

## Lead time to get access
- Trial account: Immediate. Can send SMS to verified numbers in trial.
- Verified Twilio number: 1–2 minutes.
- **A2P 10DLC registration: 2–4 weeks. This is the biggest gotcha. Start immediately.**
  A2P 10DLC (Application-to-Person 10-digit long code) is required by US carriers for any
  business SMS. Without it, messages are filtered or blocked by carriers. The registration
  process involves Brand Registration, Campaign Registration, and carrier approval — each step
  has processing delays outside Twilio's control.

## Estimated cost
- Phone number: ~$1/month per Twilio number
- SMS outbound (US): $0.0079/segment (~160 characters per segment)
- A2P 10DLC Brand registration: $4 one-time fee
- A2P 10DLC Campaign registration: $10–15/month per campaign
- For 1,000 NPS surveys/month: ~$8 in SMS + ~$15 in campaign fee = ~$23/month per brand
- At scale: one Twilio number per restaurant brand (not per location) is sufficient

## Setup steps
1. Create a Twilio account: https://www.twilio.com/try-twilio.
2. Add a credit card and purchase a phone number (US local number, SMS-capable):
   Console → Phone Numbers → Manage → Buy a Number.
3. Note the phone number (E.164 format: `+15551234567`).
4. In Console → Account → Keys & Credentials: note the `Account SID` and `Auth Token`.
5. Install SDK: `pip install twilio`.
6. Test SMS: send to a verified number (trial accounts restrict unverified recipients).
7. **Start A2P 10DLC registration immediately:**
   a. Console → Messaging → Regulatory Compliance → US A2P Compliance.
   b. Register your Brand: business legal name, EIN, website, business type.
      Brand registration takes 1–5 business days.
   c. Create a Messaging Service: Console → Messaging → Services → Create.
      Add your Twilio number to the Service.
   d. Register a Campaign under the Messaging Service. Campaign type: "Mixed" covers NPS
      surveys and notifications. Describe the use case accurately — vague descriptions
      are rejected. Include sample messages.
   e. Wait for carrier approval: 2–4 weeks. TCR (The Campaign Registry) and each carrier
      (AT&T, Verizon, T-Mobile) must approve independently.
8. After A2P approval: all messages should be sent via the Messaging Service SID, not
   directly from the phone number, to ensure the carrier throughput limits apply correctly.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `TWILIO_ACCOUNT_SID` | Account SID from Twilio Console (starts with `AC...`) |
| `TWILIO_AUTH_TOKEN` | Auth token from Twilio Console |
| `TWILIO_PHONE_NUMBER` | Your Twilio number in E.164 format, e.g. `+15551234567` |
| `TWILIO_MESSAGING_SERVICE_SID` | Messaging Service SID (starts with `MG...`) for A2P |

## .env additions
```
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=+15551234567
TWILIO_MESSAGING_SERVICE_SID=MGxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

## Gotchas / known issues
- **A2P 10DLC is the #1 risk for Build 9 SMS.** US carriers began enforcing this in 2021 and
  now actively filter unregistered traffic. Trial-period SMS (to verified numbers only) works
  fine for development, but you cannot send production SMS at scale without registration.
  Start the Brand + Campaign registration process the day you start Build 9 development —
  you cannot rush the carrier approval queue.
- If a Campaign is rejected, you can appeal but it adds another 1–2 weeks. Common rejection
  reasons: vague use-case description, missing opt-in language, sample messages don't match
  declared use case.
- US carriers limit SMS throughput on 10DLC numbers to 25–75 messages per second depending
  on your Trust Score. For high-volume NPS blasts, consider a short code (5-6 digit number)
  instead — higher throughput but $500–1,000/month.
- Always honor opt-outs: Twilio automatically handles STOP/HELP replies if you send through a
  Messaging Service. Store opt-out status per diner phone number in your database.
- Phone number formatting: always store and send in E.164 format. Normalize numbers at input
  time using Twilio's Lookup API or the `phonenumbers` Python library.
- NPS survey SMS must include opt-out language by carrier rules (e.g., "Reply STOP to opt out").
- Twilio trial accounts prepend "Sent from a Twilio trial account" to every message. Upgrade
  to a paid account before any user-facing demo.

## Alternatives considered
AWS SNS — cheaper per message but no A2P management tooling and harder to manage opt-outs.
MessageBird / Vonage — viable alternatives but smaller ecosystem and docs. Chosen Twilio for
best-in-class developer experience and A2P 10DLC tooling in the console.

## Docs
https://www.twilio.com/docs/sms
https://www.twilio.com/docs/sms/a2p-10dlc
https://www.twilio.com/docs/messaging/services
https://help.twilio.com/articles/1260803965530-What-is-A2P-10DLC
