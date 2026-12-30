# Mail server (SMTP)

`connectors/smtp.py` (`SmtpNotifier`) sends plain-text messages; the simulator
is `sim/mail/server.py` (port 8125, messages at `/mail/messages` of the
simulators). The real server is an owner setting, from the environment:

| Variable | Default | Meaning |
| --- | --- | --- |
| GRIDOWL_SMTP_HOST | 127.0.0.1 | empty: no mail, the list in the app only |
| GRIDOWL_SMTP_PORT | 8125 | usually 587 with `starttls`, 465 with `tls` |
| GRIDOWL_SMTP_SECURITY | none | `none`, `starttls`, `tls`; certificates are checked |
| GRIDOWL_SMTP_USER, GRIDOWL_SMTP_PASSWORD | empty | refused without encryption unless the server is local |
| GRIDOWL_SMTP_SENDER | gridowl@localhost | address in "From" |

A server that is away is asked again every half minute for two hours; then the
news is old and the row is marked failed. If the app stops between sending
and storing, a message can arrive twice. `starttls` and `tls` have not been
tried against a server yet: the simulator has no encryption.
