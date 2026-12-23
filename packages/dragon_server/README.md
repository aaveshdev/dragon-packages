# dragon_server

An HTTP API server for Dragon, so that apps do not connect to a database directly.

```dragon
import "package:dragon_server" as *

var app = Server()
app.get("/hello/:name", func(req) { return json_reply({"hello": req["params"]["name"]}) })
app.listen(8080)
```

## Routes and requests

`app.get`, `post`, `put`, `patch` and `delete` take a path and a handler. `:name` matches one part of the
path and `*name` matches the rest. A handler receives the request as a map with `method`, `path`,
`params`, `query`, `headers` (lower-case names), `cookies`, `body`, `json` and `ip`.

A handler returns a string, a map or list (sent as JSON), or one of `text_reply`, `html_reply`,
`json_reply`, `error_reply` and `redirect`. `app.use(step)` runs before every route; `app.cors(origin)`
lets web pages from that origin call the API.

## Sign-in

- `hash_password(password)` and `verify_password(password, stored)`: PBKDF2-HMAC-SHA256 with a random salt.
- `jwt_sign(claims, secret, seconds)`, `jwt_verify(token, secret)` and `bearer(req)`: HS256 tokens for
  phone apps. The secret needs at least 32 characters.
- `Sessions(seconds)`: `start(reply, data)`, `read(req)` and `end(req, reply)` with an HttpOnly cookie, for
  browsers. Pass `Sessions(3600, False)` only when testing over plain HTTP.
- `RateLimit(most, seconds)`: `allow(key)` limits repeated attempts.

## Deploying

- The server speaks plain HTTP. Put it behind a reverse proxy such as Caddy or nginx for HTTPS, and keep it
  listening on `127.0.0.1`.
- It handles one request at a time. A slow client can hold it for up to the timeout, so let the proxy
  buffer requests.
- Sessions and rate limits are held in memory and are lost on restart. Behind a proxy, `req["ip"]` is the
  proxy's address.
- Request bodies are text of up to 1 MiB by default (`Server(max_body)`); file uploads are not supported.
