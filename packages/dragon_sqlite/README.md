# dragon_sqlite

A thin layer over Dragon's `sqlite` module.

```sh
dragon add dragon_sqlite
```

```dragon
import "package:dragon_sqlite" as *

db = open_db(":memory:")
db.migrate(["CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT, done INTEGER DEFAULT 0)"])
db.insert("notes", {title: "Buy milk"})
rows = db.query("SELECT * FROM notes WHERE done = ?", [0])
```

In a UI app, `import "package:dragon_sqlite/app" as *` and use `app_db("notes.db")`, which keeps the
file in the app's documents folder.

Pass values as parameters (`?`). The `where` and `orderBy` arguments are put into the SQL as written,
so never build them from user input.

Blobs are not supported. Errors are raised.

On Android your app has to supply `libsqlite3.so` (`native/android/jniLibs/<abi>/`), so Android is
not listed as supported.
