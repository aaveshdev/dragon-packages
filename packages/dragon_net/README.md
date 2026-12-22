# dragon_net

JSON over HTTPS, WebSocket clients and MessagePack.

```sh
dragon add dragon_net
```

```dragon
import "package:dragon_net" as *

res = http_json("GET", "https://example.com/api", {}, null, 5000)
if res.ok { showln(res.json) }
```

`ws_open`, `ws_send_json` and `ws_recv_json` cover WebSockets. `msgpack_encode` and
`msgpack_decode` work with lists of byte values.

Linux, Windows and macOS are supported. On Android and iOS your app has to supply libcurl
(`native/android/jniLibs/<abi>/libcurl.so`, `native/ios/libcurl.xcframework`).
