# 6. The API trusts only this computer

Date: 2026-12-25

The API can change state and has no login. It listens on 127.0.0.1, which does not stop a website open in the same browser from calling it. So every request must have:

- a `Host` of `127.0.0.1` or `localhost`, which stops DNS rebinding;
- an `Origin`, when there is one, equal to `Host`;
- a `Sec-Fetch-Site`, when there is one, of `same-origin` or `none`.

Vite's proxy must therefore pass `Host` on unchanged (`changeOrigin: false`).
