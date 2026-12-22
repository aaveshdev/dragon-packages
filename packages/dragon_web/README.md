# dragon_web

Shows web pages inside a Dragon app, on Android, iOS and Windows.

```sh
dragon add dragon_web
```

```dragon
import "package:dragon_web" as *

Web.start()
Web.open("main", "https://example.com")
page = WebView("main")          // put this in your screen
```

Each tab has an id (`"main"` above). `Web` also has `back`, `forward`, `reload`, `find`, `zoom`,
`snapshot` and `js` to run script in a page. Tab titles and loading state are in `Web.state`.

`Web.js` runs whatever you pass it inside the page, so don't build that string from untrusted input.
