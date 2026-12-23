# dragon_mysql

MySQL and MariaDB from Dragon. The driver speaks the server's protocol itself, so there is no
client library to install.

```sh
dragon add dragon_mysql
```

```dragon
import "package:dragon_mysql" as *

func main() {
    var db = mysql_connect({host: "127.0.0.1", user: "app", password: "secret", database: "shop"})
    db.exec("CREATE TABLE IF NOT EXISTS items(id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100), price INT)")
    var id = db.insert("items", {name: "tea", price: 120})
    for row in db.query("SELECT * FROM items WHERE price > ?", [100]) {
        showln(row["name"], row["price"])
    }
    db.transaction(func() {
        db.exec("UPDATE items SET price = price + 10 WHERE id = ?", [id])
    })
    db.close()
}
main()
```

## Options

| Option | Default | Meaning |
|---|---|---|
| `host`, `port` | `127.0.0.1`, 3306 | |
| `user`, `password`, `database` | | |
| `timeout` | 10 | seconds to wait while connecting |
| `query_timeout` | 0 (none) | seconds to wait for a reply |
| `ssl` | `prefer` | `disable`, `prefer`, `require` or `verify-full` |
| `ssl_ca` | system certificates | CA file; giving it selects `verify-full` |
| `public_key` | | the server's RSA public key, as PEM text |
| `allow_public_key` | false | ask the server for its public key |

## Methods

| Method | Returns |
|---|---|
| `exec(sql, params)` | `{changes, lastId}` |
| `query(sql, params)` | list of rows |
| `one(sql, params)` | first row or null |
| `value(sql, params)` | first column of the first row or null |
| `insert(table, map)` | new id |
| `transaction(fn)` | result of `fn`; rolls back on error |
| `close()` | |

## Encryption

`prefer` encrypts when the server offers it and OpenSSL is present, **and otherwise connects without
encryption**. It does not check who the server is. Across a network use `ssl: "verify-full"`.

On Windows and macOS, TLS needs OpenSSL; see `dragon_wire`.

## MySQL 8 accounts

MySQL 8 accounts use `caching_sha2_password`. The first sign-in after a server restart needs an
encrypted connection. Without TLS, pass `public_key`, or set `allow_public_key: true` only on a
network you trust: someone in between could otherwise send their own key and read the password.

## Notes

- Pass values as `?` parameters. Do not build SQL by joining strings.
- The driver escapes parameters and sends one statement at a time.
- `DECIMAL` and dates come back as text so no precision is lost. Text stops at a zero byte.
- `LOAD DATA LOCAL INFILE` is refused.
- MariaDB's `ed25519` sign-in is not supported.
- One connection per thread. 64-bit systems only.
