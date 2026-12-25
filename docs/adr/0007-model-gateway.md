# 7. Model gateway

Date: 2026-12-25

- **One place calls models.** Modules see only `ModelGateway` from the SDK. LangChain stays inside the core. Handing its model object to agents is left for v0.2.0.
- **One connection at a time**, stored in `core.settings` without its key. Modules cannot choose the model.
- **Keys come only from `.env` or the environment.** Settings shows the variable's name and whether it is set.
- **`.env` can also set the type, name and address.** Each field that is set there wins over the saved one and is never written to the database, so emptying the line brings the saved value back. A mistake is shown in Settings and does not stop Jimi.
- **Each connection type has its own key variable**, and the providers' addresses are fixed in code and passed on explicitly. Changing the address in Settings, or a stray `OPENAI_BASE_URL`, therefore cannot send the real OpenAI key anywhere else.
- **A stream always ends with exactly one of `completed`, `failed` or `cancelled`.** Provider errors become a small set of codes. The provider's own text is neither shown nor logged, because it can quote the key or the conversation.
- **No automatic retries.** One run is one request, and the user decides on the next.
- **Three minutes of silence count as a timeout**, because models that think first can be quiet for long.
- **Tracing is off unless `JIMI_LANGSMITH_TRACING` is true**, so that `LANGSMITH_*` variables from another project cannot send conversations away.
- **Provider libraries load on first use.** Together they took about 17 of 22 seconds of start time.
- **The test model needs `JIMI_TEST_MODEL=true`** and is labelled wherever it is used.
- **An option that is not set is not sent.** The libraries set a temperature for some models by themselves, so they are told not to. Anthropic requires `max_tokens`, so there the library's value goes out.
- **No option is dropped in silence.** The body is compared with what was asked for just before it leaves. If the library left something out, the request is stopped and the option is named.
- **There is no list of which model accepts what**, because it would soon be out of date. Only the limits in the providers' API references are checked first. A refusal by the provider names the option when its error does.
- **A preview is a real request that is stopped before it leaves.** So it shows exactly what would go out. Its address leads nowhere, in case the stop ever fails.
