# Hold line: wait on hold for a person

Calling an agency line can mean an hour or more of hold music. The hold line waits for the applicant:

1. It calls the agency line (for example DSS OneNumber, 718-557-1399) and presses any menu digits you give it.
2. It listens through hold music and announcements. Speech is transcribed and sorted into recordings ("your call is important", "press 1", anything that repeats) and a person ("my name is", "how can I help", "hello?").
3. When it hears a person, it says: "Hi, this is an automated assistant holding the line for Sam. I can connect Sam in about ten seconds. Can you hold for them? Please say yes." A recording does not answer, so it goes back to listening. A person who says yes (or presses any key) is asked to hold.
4. It calls the applicant: "A person from DSS picked up and is waiting for you. Press 1 or say yes to join now." Voicemail does not press 1.
5. Everyone is joined in one call. The call ends when either side hangs up.

If the applicant doesn't pick up, it tries 3 times. If they still can't be reached, or they haven't joined 3 minutes after the agent agreed to hold, it tells the agent the applicant will call back and hangs up.

It always says it is automated. It never speaks for the applicant, gives information or answers questions.

## When to use it

Only start a hold call when the applicant asks for that specific call. It places a real phone call to an agency and to the applicant's phone. Confirm the agency number, the applicant's number and the name it should say first. Check the agency's hours: DSS OneNumber answers Monday to Friday, 8:30 AM to 5 PM, and its [On-Demand page](https://www.nyc.gov/site/hra/help/ondemandinfo.page) says waits are shortest on Thursday and Friday afternoons. Some lines offer a callback that keeps your place. That can be easier than holding.

## Set up (once)

You need a Twilio account with a voice number and a public HTTPS address for the webhooks.

```sh
export TWILIO_ACCOUNT_SID=AC...         # from the Twilio console
export TWILIO_AUTH_TOKEN=...            # never commit this
export TWILIO_FROM=+1...                # your Twilio voice number
export HOLDLINE_PUBLIC_URL=https://...  # where Twilio can reach the server below
node holdline.mjs serve --port 8787
```

For a quick public address on your own computer, a tunnel (Cloudflare Tunnel, ngrok) to port 8787 works. `src/holdline.mjs` also exports a Cloudflare Worker (`export default {fetch}`): set the same four values as Worker secrets and route `/hold/*` to it. No database is needed, because each call's state travels in the signed webhook URLs. Every webhook must carry a valid Twilio signature, or it is refused.

## Use

```sh
node holdline.mjs plan --agency 718-557-1399 --me 917-555-0188 --name Sam --label "DSS" --digits ww1
node holdline.mjs call --agency 718-557-1399 --me 917-555-0188 --name Sam --label "DSS" --digits ww1
node holdline.mjs cancel CA...
```

- `plan` checks everything and dials nothing.
- `--digits` is sent after the agency answers. Each `w` is a half-second pause, so `wwww1ww3` waits 2 seconds, presses 1, waits 1 second, presses 3. Menus change, so listen to the menu once first or leave it out.
- `--max-minutes` caps the hold (default 180, at most 240).

## Cost and limits

Twilio bills the agency call for every minute on hold, the applicant's call, and speech recognition for the whole hold. Check [Twilio's voice pricing](https://www.twilio.com/en-us/voice/pricing) before a long hold.

Detecting a person is based on words, so it can be fooled. A recording with unusual wording may get the assistant's question, and then it goes back to listening. A person who says nothing after the question is not bridged, but the next thing they say ("hello?") triggers the question again.

## In ChatGPT

A ChatGPT app or MCP server can offer one tool, `hold_for_me`, that takes the agency number, the applicant's number, a first name and optional digits, and calls `startHold`. The app's own Twilio account pays for calls and holds the credentials, so the applicant never sets anything up. Only start it after the applicant says yes to that call, and keep applicant phone numbers out of logs.
