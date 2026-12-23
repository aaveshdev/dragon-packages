# dragon_wire

The network layer shared by `dragon_mysql` and `dragon_postgres`: TCP sockets that carry raw bytes,
TLS, SHA-1, SHA-256, MD5, HMAC, PBKDF2, Base64 and RSA-OAEP. Everything is written in Dragon
except the encryption of TLS, which is done by OpenSSL.

You normally do not add this package yourself.

TLS needs the OpenSSL libraries:

- Linux and Android servers: normally already installed.
- Windows: `libssl-3-x64.dll` and `libcrypto-3-x64.dll` (or the `arm64` pair) beside the program or on `PATH`.
- macOS: `brew install openssl@3`

Connections without TLS need nothing.
