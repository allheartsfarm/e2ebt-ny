# E2 EBT as a custom GPT

A custom GPT lets anyone with a ChatGPT account use E2 EBT from a link, without GitHub. It has to be created in the maintainer's ChatGPT account (creating GPTs needs a paid plan), so this folder holds everything to paste in.

Build the files:

```sh
python3 chatgpt-app/gpt/build.py      # writes chatgpt-app/gpt/dist/
```

In ChatGPT, go to Explore GPTs, then Create, then Configure:

- **Name:** E2 EBT: New York Benefits Helper
- **Description:** Find the right New York benefits process, the forms it needs and the next step. Never asks for passwords or SSNs.
- **Instructions:** paste [INSTRUCTIONS.md](INSTRUCTIONS.md)
- **Conversation starters:**
  - I need food stamps. Where do I start?
  - My Cash Assistance case was closed. What can I do?
  - I got a letter from HRA. Can you help me understand it?
  - Help me fill out a form I was sent.
- **Knowledge:** upload every file in `dist/`
- **Capabilities:** turn on Web Search and Code Interpreter & Data Analysis. Leave image generation off.
- **Sharing:** "Anyone with the link" to start, or "GPT Store" once the builder profile is verified. The privacy policy link is `https://github.com/allheartsfarm/e2ebt-ny/blob/main/PRIVACY.md`.

Rebuild and re-upload `dist/` after the toolkit changes.
