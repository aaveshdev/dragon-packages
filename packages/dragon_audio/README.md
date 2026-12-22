# dragon_audio

Music and video playback for Dragon apps, using a native player on Android, iOS and Windows.

```sh
dragon add dragon_audio
```

```dragon
import "package:dragon_audio" as *

MusicLibrary.requestAccess(func(granted) {
    MusicLibrary.scan(func(tracks, error) {
        AudioPlayer.setQueue(tracks)
    })
})
```

- `AudioPlayer` handles the queue, seeking, shuffle, repeat, speed, sleep timer and equalizer. Its
  current state is in `AudioPlayer.state`.
- `Media` picks and scans files, loads subtitles and switches audio tracks. `Media.surface()` is the
  video view.

On Android the package asks for media and foreground-service permissions, and adds a playback
service that other apps (lock screen, headsets) can talk to.
