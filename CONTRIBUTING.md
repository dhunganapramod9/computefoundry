# Contributing

Follow the README setup. Discuss model changes first. Include the engineering boundary, a sourced formula, units and a minimal regression case. Mark synthetic values and keep unknown data separate. Avoid committing vendor documents without redistribution rights. Update model version, examples and documentation when results change.

```sh
source .venv/bin/activate
ruff check foundry tests benchmarks
ruff format --check foundry tests benchmarks
mypy foundry
pytest -q
python benchmarks/run.py
cd web
npm run lint
npm run build
npx playwright install chromium
npm test
```

Set CHROMIUM_PATH to an existing Chromium executable to skip browser installation. Playwright starts a production server on port 8077. For benchmarks compare repeated runs on identical machines. The Python harness discards a warmup and reports median search and maximum-design layout milliseconds across ten trials. The browser test times thirty pointer movements including automation overhead.

## Docker behind a TLS proxy

If the normal Compose build reports an unknown certificate issuer and the host already trusts your proxy, supply the host's public CA bundle as a build-only secret. Use a PEM bundle containing only public certificates. The mount is temporary. TLS verification remains enabled.

```sh
docker build --secret id=ca_bundle,src=/etc/ssl/certs/ca-certificates.crt -t computefoundry-studio .
docker compose up --no-build
```
