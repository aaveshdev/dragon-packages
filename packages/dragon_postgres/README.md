# dragon_postgres

PostgreSQL from Dragon. The driver speaks the server's protocol itself, so there is no client
library to install.

```sh
dragon add dragon_postgres
```

```dragon
import "package:dragon_postgres" as *

func main() {
    var db = pg_connect({host: "127.0.0.1", user: "app", password: "secret", database: "shop"})
    db.exec("CREATE TABLE IF NOT EXISTS items(id SERIAL PRIMARY KEY, name TEXT, price INT)")
    var item = db.insert("items", {name: "tea", price: 120})
    for row in db.query("SELECT * FROM items WHERE price > $1", [100]) {
        showln(row["name"], row["price"])
    }
    db.transaction(func() {
        db.exec("UPDATE items SET price = price + 10 WHERE id = $1", [item["id"]])
    })
    db.close()
}
main()
```

## Options

| Option | Default | Meaning |
|---|---|---|
| `host`, `port` | `127.0.0.1`, 5432 | |
| `user` | required | |
| `password`, `database` | database = user | |
| `timeout` | 10 | seconds to wait while connecting |
| `query_timeout` | 0 (none) | seconds to wait for a reply |
| `sslmode` | `prefer` | `disable`, `prefer`, `require` or `verify-full` |
| `sslrootcert` | system certificates | CA file; giving it selects `verify-full` |
| `allow_cleartext` | false | send a clear-text password on an unencrypted connection |

## Methods

| Method | Returns |
|---|---|
| `exec(sql, params)` | `{changes}` |
| `query(sql, params)` | list of rows |
| `one(sql, params)` | first row or null |
| `value(sql, params)` | first column of the first row or null |
| `insert(table, map)` | the stored row |
| `transaction(fn)` | result of `fn`; rolls back on error |
| `close()` | |

## Encryption

`prefer` encrypts when the server offers it and OpenSSL is present, **and otherwise connects without
encryption**. It does not check who the server is. Across a network use `sslmode: "verify-full"`.

On Windows and macOS, TLS needs OpenSSL; see `dragon_wire`.

## Notes

- Parameters are `$1`, `$2` and travel separately from the SQL.
- Sign-in: SCRAM-SHA-256, MD5 and clear text. Client certificates are not supported.
- `NUMERIC` and dates come back as text so no precision is lost.
- `COPY` is not supported. One connection per thread. 64-bit systems only.
