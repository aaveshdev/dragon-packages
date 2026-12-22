# dragon_game

A small 2D game toolkit on the Dragon UI canvas: a fixed-step loop, a virtual screen size that
scales to fit, touch, mouse and keyboard input, collision helpers and particles. It is all Dragon
code.

```sh
dragon add dragon_game
```

```dragon
import "package:dragon_game" as *

class Ball extends Game {
    func init() { super.init(width: 360, height: 640, background: 0xFF87CEEB) }
    func start() { this.x = 180 }
    func update(dt) { this.x += 60 * dt }          // dt is in seconds
    func draw(g) { g.circle(this.x, 320, 20, 0xFFE53935) }
}

runApp(App(title: "Ball", home: Screen(body: GameView(Ball()))))
```

Override `tapDown(x, y)` for touch or mouse presses and `key(name, down)` for the keyboard.
