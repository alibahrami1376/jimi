# Changelog

## 0.1.0

The first version.

- **Shell:** a sidebar, tabs that survive a restart, light and dark themes, and a layout ready for right-to-left languages.
- **Home:** recent conversations, the latest model calls, and the state of the system.
- **Modules:** each one has its own page, API, database schema and tests in one folder. They are found automatically, can be switched off at once, and are created with `scripts/new_module.py`.
- **Models:** OpenAI, Anthropic, Google Gemini, or any OpenAI-compatible address, chosen in Settings or `.env`. Keys stay in `.env`. A test model works without a key.
- **Chat:** replies arrive as they are written and can be stopped. Conversations are kept, and can be renamed and deleted. Persian, English and code each get their own direction.
- **What is sent:** for each reply, the messages, the request fields and the JSON that went to the provider, and the common fields that did not.
- **Settings of a conversation:** system prompt, temperature, top P, maximum output tokens, stop sequences, and how many messages go out, with a preview of the next request.
- **Runs:** time, tokens, status and error of every model call, without its text.

Known limits:

- Jimi runs as a development server, for one person, on their own computer.
- The interface is in English only.
- The whole conversation is sent with every message, unless you set a limit.
- After a change to `.env`, Jimi must be restarted by hand.
