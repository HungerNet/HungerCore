# Architecture

This page is for contributors.

## Layout

```
src/hungercore/
├── __init__.py        MessageRouter, email, webhook, utils, __version__
├── messagerouter.py   MessageRouter, daily log files, cleaning of values
├── webhook/
│   ├── server.py      WebhookServer (FastAPI + uvicorn), HTTPSWebhookServer
│   └── client.py      WebhookClient (requests) and its async and HTTPS versions
├── email/
│   ├── message.py     Email: data only
│   ├── client.py      EmailClient: a sender
│   ├── manager.py     EmailManager: Cloudflare account, templates, sending
│   └── email_templates/   HTML templates, shipped with the package
└── utils/             Buffer, convert, methods, schedules, Snapshot, exceptions
```

HungerCore is the layer shared by HungerNet's programs. It must not depend on a panel or a game:

- Servers are duck-typed. `MessageRouter` and `Snapshot` call a few methods of what they are given
  ([list](getting-started.md#working-with-servers)) and never import CalagoAPI or HungerBridgePy.
- The parts do not import each other, except that `MessageRouter` uses `utils`.

## Design decisions

**Logging must not fail, or be fooled, because of a message.** `MessageRouter._format()` adds a map
that keeps unknown tokens, and returns the text unchanged if it cannot be resolved. Values go through
`_clean()`, which makes control characters visible, and MapRes never resolves tokens inside values.
`_log_file()` indents further lines, so a message cannot forge an entry.

**The webhook server fails closed.** It refuses to exist without a token, compares tokens in constant
time, checks them before it reads the body, and serves no API docs. uvicorn waits forever for a request
to arrive, so `_TimedProtocol` closes connections that take longer than `REQUEST_TIMEOUT`.

**Clients protect the token.** They do not follow redirects, and the HTTPS ones check the URL before every
send, because `url` can be reassigned.

**Normal handlers run in threads**, so a blocking one cannot hold up the event loop it shares with, for
example, a Discord bot.

**Emails escape values** in templates. Queued email counts as sent: reporting it as failed would invite
sending it twice.

## Conventions

- Public methods and the arguments of the webhook classes are camelCase (`addEndpoint()`, `certFile`).
  The email classes and most other arguments use snake_case (`log_path`, `template_ctx`).
- Single quotes, f-strings, and `'''` docstrings.
- Python 3.9 has to work: no `match`, and `X | Y` types only with `from __future__ import annotations`.

## Tests

```bash
pip install -e '.[test]'
python -m pytest
```

Everything runs offline, on Python 3.9 to 3.13 in CI. `test_examples.py` runs every script in
`examples/`, and `test_docs.py` checks the links and the Python code blocks of the documentation.

## Documentation

Behavior changes belong in the matching guide in `docs/`. Each tutorial has an example with the same number
in `examples/`: change them together.

## Releases

A push to `main` publishes the `version` in `version.yaml` to PyPI and GitHub, with its `description` as
release notes. Nothing is released if `run` is `false` or the version has a tag already, so changes to the
documentation alone need no new version.
