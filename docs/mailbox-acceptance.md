# Hope Mission — controlled mailbox submission acceptance

The website's public forms can store an enquiry even when outbound email is
disabled. A configured SMTP handoff and a published SPF/DMARC record are **not
evidence of actual inbox delivery**. A named, authorised mailbox owner must
perform controlled acceptance before activating outbound notifications or
claiming delivery success.

## Step 1 — Read-only sender and DNS review

On the canonical, authorised Hope Wagtail VPS checkout, run:

```bash
.venv/bin/python manage.py audit_mission_mail_dns --json
.venv/bin/python manage.py smoke_mission_mail
```

Both commands are read-only. The latter performs **no email connection or
submission by default**. It reports whether the configured Django mail backend,
approved sending switch, sender, recipient and TLS/local-relay requirements can
support a single test; it deliberately omits complete recipient addresses and
all credentials. Check mailbox ownership, provider-approved SPF, DKIM selector,
DMARC policy and the sender's organisational alignment with the nonprofit
domain before proceeding. Never add guessed DNS records.

## Step 2 — Optional single approved SMTP test

Only after the nonprofit owner authorises a real test and the intended recipient
has agreed to receive it, an authorised VPS operator can run:

```bash
.venv/bin/python manage.py smoke_mission_mail \
  --send --authorize-test \
  --confirm-recipient 'THE_ALREADY_CONFIGURED_HIM_NOTIFICATION_EMAIL'
```

The recipient argument **must exactly match** the existing private
`HIM_NOTIFICATION_EMAIL` setting. Arbitrary or mismatched recipients are
refused. The command requires `HIM_EMAIL_DELIVERY_ENABLED=true`, a valid
SMTP backend, valid sender/recipient and TLS or SSL for a remote mail host
(or a local loopback relay). Console/dummy/file mail backends, missing
authorisation and plaintext external SMTP are refused. It sends at most one
plain-text message, does not touch the CMS database, and never sends to
visitors, newsletter subscribers, donors or an arbitrary test address.

The message includes a random, non-identifying reference in the subject
and `X-Hope-Mail-Check` header. A successful command returns only
`smtp_accepted=true`; it **always** returns `inbox_verified=false`.
The SMTP result can still be accepted even when mail is placed into spam,
quarantined, bounced later or rejected by a downstream provider.

## Step 3 — Human-confirmed receipt and authentication

The designated mailbox owner must independently open the configured inbox,
confirm the exact test reference in a received message, note whether it arrived
in inbox/spam/quarantine, and inspect the message's full headers to confirm:

- SPF pass or justified provider route, DKIM signature and pass, and DMARC
  alignment for the expected organisational identity.
- Sending route, `From` domain and the authorised receiving mailbox.
- Actual recipient inbox arrival (not merely acceptance by the local SMTP hop).

Record the outcome privately in the owner's handover evidence and the production
acceptance issue without publishing recipient addresses, passwords, DKIM keys,
full email headers or personal correspondence. A failed or uncertain outcome
keeps outbound deliverability approval open. **Do not** enable mass
subscriptions or mail campaigns simply because the test command succeeds.

## Step 4 — Application verification

Only after owner approval and tested end-to-end email delivery, verify a
controlled, consented contact/volunteer/partnership enquiry is stored privately
and appears in the Growth follow-up queue. Validate its SMTP handoff status
separately from actual inbox receipt. Never fabricate production enquiries or
claim delivered status from provider acceptance alone.

The command itself is tested in CI using mocks: the GitHub workflows cannot
send a real mail, edit DNS or mutate production records. The live deployment,
including this command, requires the separate backup-first guarded release
process and a matching production revision.
