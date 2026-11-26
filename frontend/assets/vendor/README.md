# Vendored frontend libraries

Copied unmodified from npm so the app works offline (for example during a
demo without Wi-Fi) and so the Content-Security-Policy can stay `'self'`.

| File | Package | Licence |
|------|---------|---------|
| gsap.min.js, ScrollTrigger.min.js | gsap@3.13.0 | GSAP Standard "No Charge" License (https://gsap.com/standard-license) |
| chart.umd.min.js | chart.js@4.5.0 | MIT |

To update: `npm pack gsap@<version> chart.js@<version>` and copy the files from `dist/`.
