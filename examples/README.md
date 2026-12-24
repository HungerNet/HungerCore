# Examples

One script per [tutorial](../docs/tutorials/README.md), with the same number. All of them run offline:

```bash
pip install hungercore
python examples/logging/01_first_router.py
```

| Script | Shows | Tutorial |
| --- | --- | --- |
| [logging/01_first_router.py](logging/01_first_router.py) | terminal and log file, values, colors | [01](../docs/tutorials/logging/01-first-router.md) |
| [logging/02_levels_and_routes.py](logging/02_levels_and_routes.py) | `registerLevel()`, routes, the buffer | [02](../docs/tutorials/logging/02-levels-and-routes.md) |
| [logging/03_templates_and_player_text.py](logging/03_templates_and_player_text.py) | maps, and text players control | [03](../docs/tutorials/logging/03-templates-and-player-text.md) |
| [logging/04_logging_to_servers.py](logging/04_logging_to_servers.py) | `destination()`, `broadcast()`, an unreachable server | [04](../docs/tutorials/logging/04-logging-to-servers.md) |
| [webhooks/05_first_webhook.py](webhooks/05_first_webhook.py) | a server, a client, a wrong token | [05](../docs/tutorials/webhooks/05-first-webhook.md) |
| [webhooks/06_events_and_handlers.py](webhooks/06_events_and_handlers.py) | async and normal handlers, slow work | [06](../docs/tutorials/webhooks/06-events-and-handlers.md) |
| [webhooks/07_https.py](webhooks/07_https.py) | HTTPS with a throwaway certificate (`pip install trustme`) or your own | [07](../docs/tutorials/webhooks/07-going-https.md) |
| [operations/08_monitoring.py](operations/08_monitoring.py) | `Snapshot`, averages, `convert` | [08](../docs/tutorials/operations/08-monitoring.md) |
| [operations/09_email_alerts.py](operations/09_email_alerts.py) | text, templates, escaping. Sends for real if you set the variables it lists. | [09](../docs/tutorials/operations/09-email-alerts.md) |
| [operations/10_restart_service.py](operations/10_restart_service.py) | everything together | [10](../docs/tutorials/operations/10-restart-service.md) |

The webhook examples listen on `127.0.0.1`. Set `PORT` if theirs is taken. Log files go to a temporary folder.

`tests/test_examples.py` runs every script here.
