# dragon_scanner

Live camera preview with QR code and barcode scanning on Android and iOS.

```
import "package:dragon_scanner" as *

Scanner(onScan: func(value, format) { showln(format + ": " + value) })
```

The widget asks for the camera permission itself. `width` and `height` set its size. The same code is
reported again after two seconds if it stays in view. Treat scanned text as untrusted input.

Android uses CameraX and ZXing. iOS uses AVFoundation. Other platforms show a message.
