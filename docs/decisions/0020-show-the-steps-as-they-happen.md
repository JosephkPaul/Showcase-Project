# Decision 20: show the steps as they happen

**Decision:** the agent service sends every step to the page at once, with server-sent events. nginx is the only door. It asks the case service who is signed in before it lets anyone start an investigation.

## The problem

An investigation takes about ten seconds, and sometimes more than a minute. A page that only shows a turning wheel looks broken. And each investigation costs calls to a model, so a stranger must not be able to start one.

## How the steps reach the page

- **Option A: the page asks again every second.** Simple, but the service must remember the state of every investigation, and most answers are "nothing new".
- **Option B: WebSockets.** Both sides can talk at any time. Here only the server has something to say.
- **Option C: server-sent events.** A normal HTTP answer that stays open. The server writes one event after the other.

We chose C. It passes through nginx like any other answer. FastAPI can send such events without extra packages.

The browser has a ready-made reader for them, `EventSource`. We do not use it, for two reasons. It can only send GET requests, and GET must not change anything, but an investigation writes a draft. And when the connection breaks, it calls again by itself, which would start a second investigation. So the page sends a POST and reads the events with a small library.

## Who checks the sign-in

- **Option A: the agent service has its own sign-in.** Then there are two places with passwords, and two places for mistakes.
- **Option B: the case service passes everything on.** Then it must hold every open connection for minutes, although it adds nothing.
- **Option C: nginx asks first.** For each start, nginx sends the cookie to the case service. The answer 200 opens the door, 401 or 403 closes it.

We chose C. The agent service never sees a cookie or a password of a person. To save its draft, it signs in to the case service with its own account.

## Why a cookie and no token in the page

The browser keeps the session in a cookie that JavaScript cannot read. A stolen script could therefore not carry it away. Cookies have another danger: a strange website could send a request in the name of a person who is signed in. Two things stop that. The cookie is never sent when another website starts the request, and each change needs a second value that only our own page can read.

## What it costs

- **One more setting that can be forgotten.** nginx usually collects an answer before it passes it on. Without `proxy_buffering off`, all steps would arrive together at the end.
- **If the connection breaks, the page misses the rest.** The investigation stops too, because nobody listens. The person starts again. For work of many minutes, a queue and a stored state would be better.

## When to choose differently

If people and agents talk in both directions during a run, use WebSockets. If a run takes longer than a few minutes or must survive a restart, put it into a queue, and let the page ask for the state.

## Sources

- MDN, [Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- nginx, [Module auth_request](https://nginx.org/docs/http/ngx_http_auth_request_module.html)
- Spring Security, [Protection against forged requests, for pages like ours](https://docs.spring.io/spring-security/reference/7.2/servlet/exploits/csrf.html)
