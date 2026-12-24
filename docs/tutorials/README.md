# HungerCore tutorials

Ten tutorials in three tracks. Each one builds a small, complete program and then explains the part of
HungerCore that makes it work. Every tutorial uses what the previous ones introduced, so work through them in
order. The [reference guides](../README.md) list every option; the tutorials teach how the pieces fit together.

```
Track 1: logging                     Track 2: webhooks             Track 3: running servers

01 First router                      05 First webhook              08 Monitoring
02 Levels and routes          ──►    06 Events and handlers  ──►   09 Email alerts
03 Templates and player text         07 Going HTTPS                10 Capstone: restart service
04 Logging to servers
```

The code of each tutorial is also a script in [examples/](../../examples/README.md) that runs offline, with
stand-ins for servers and email. The test suite runs all of them.

## Track 1: logging

One message, formatted for the terminal, a log file, server logs and in-game chat.

| # | Tutorial | You build | You learn |
| --- | --- | --- | --- |
| 01 | [First router](logging/01-first-router.md) | a script that logs to the terminal and a file | `MessageRouter`, values, colors, log files |
| 02 | [Levels and routes](logging/02-levels-and-routes.md) | a deploy log with its own levels | `registerLevel()`, routes, prefixes, the buffer |
| 03 | [Templates and player text](logging/03-templates-and-player-text.md) | a chat logger that players cannot trick | maps, `common_maps`, why values are safe |
| 04 | [Logging to servers](logging/04-logging-to-servers.md) | alerts that reach admins and players | `destination()`, `broadcast()`, servers that are offline |

## Track 2: webhooks

How one program tells another that something happened.

| # | Tutorial | You build | You learn |
| --- | --- | --- | --- |
| 05 | [First webhook](webhooks/05-first-webhook.md) | a backup script that reports to a bot | `WebhookServer`, `WebhookClient`, tokens, errors |
| 06 | [Events and handlers](webhooks/06-events-and-handlers.md) | a receiver with a function per event | `addHandler()`, async and threads, slow work |
| 07 | [Going HTTPS](webhooks/07-going-https.md) | the same over the internet | certificates, `caFile`, reverse proxies |

## Track 3: running servers

Requires a server object with the usual getters. The tutorials use
[CalagoAPI](https://github.com/HungerNet/CalagoAPI) with `calagoapi-minecraft`.

| # | Tutorial | You build | You learn |
| --- | --- | --- | --- |
| 08 | [Monitoring](operations/08-monitoring.md) | a health check | `Snapshot`, averages, outliers, `convert` |
| 09 | [Email alerts](operations/09-email-alerts.md) | crash emails | `EmailManager`, `EmailClient`, templates, escaping |
| 10 | [Capstone: restart service](operations/10-restart-service.md) | a service that restarts a server on request | every track together, `snapSchedule()` |

## Conventions used in the tutorials

- Code uses 4-space indentation, single quotes and f-strings, like HungerCore itself.
- Replace `https://panel.example.com`, `c7sp_...`, `abc123` and `change-me` with your panel URL, API key,
  server id and token. Read real ones from the environment or a config file, not from the code.
