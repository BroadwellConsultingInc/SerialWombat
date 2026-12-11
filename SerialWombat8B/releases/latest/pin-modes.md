# Serial Wombat 8B latest pin modes

Generated from `firmware-catalog.json`. A dash means that a pin mode is absent from that prebuilt image.

| Pin mode | Default 2.2.6 | Front Panel 2.2.6 | TM1637 2.2.6 | Keypad 2.2.6 | Communications 2.2.6 | Ultrasonic Distance 2.2.6 | Brushed Motor 2.2.6 | IR 2.2.6 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Digital I/O | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Analog Input | Yes | Yes | Yes | - | - | Yes | Yes | Yes |
| Servo Output | Yes | - | - | - | - | Yes | - | Yes |
| Throughput Consumer | - | - | - | - | Yes | - | - | - |
| Quadrature Encoder | Yes | Yes | Yes | - | - | - | Yes | - |
| H Bridge | Yes | - | - | - | - | - | Yes | - |
| Watchdog | - | - | - | - | - | - | - | - |
| Protected Output | - | - | - | - | - | - | - | - |
| Counter | - | - | - | - | - | - | - | - |
| Debounced Input | - | Yes | Yes | Yes | - | - | Yes | - |
| TM1637 Display | - | - | Yes | - | - | - | - | - |
| Software UART | - | - | - | - | Yes | - | - | - |
| Input Processor | Yes | Yes | - | - | - | Yes | Yes | - |
| Matrix Keypad | - | - | - | Yes | - | - | - | - |
| PWM Output | Yes | Yes | - | - | - | Yes | Yes | Yes |
| Hardware UART | - | - | - | - | Yes | - | - | - |
| Pulse Timer | - | - | - | - | - | Yes | Yes | - |
| Pulse On Change | - | Yes | Yes | - | - | - | - | - |
| Ultrasonic Distance | - | - | - | - | - | Yes | - | - |
| Character LCD | - | - | - | - | - | - | - | - |
| PS/2 Keyboard | - | - | - | - | - | - | - | - |
| Queued Pulse Output | - | - | - | - | Yes | - | - | - |
| MAX7219 Matrix | - | - | - | - | - | - | - | - |
| Frequency Output | Yes | Yes | - | - | - | - | - | - |
| IR Receive | - | - | - | - | - | - | - | Yes |
| IR Transmit | - | - | - | - | - | - | - | Yes |
| Blink | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| SPI | - | - | - | - | Yes | - | - | - |
| Random Blink | - | Yes | - | - | - | - | - | - |
| Charlieplex | - | - | - | - | - | - | - | - |

Modes absent from every image require a custom build. Combinations must fit in SW8B flash.

[Custom firmware build tutorial](https://youtu.be/cxfktizCmNE)
