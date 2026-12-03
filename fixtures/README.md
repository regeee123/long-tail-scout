# Fixtures — SYNTHETIC OFFLINE TEST DATA

Every JSON file in this folder is **hand-authored synthetic test data** shaped
like the documented CoinGecko Onchain API responses. The tokens (SOLPUP,
MOONCAT, RUGLET), addresses, holders and prices are invented for testing.

They are **not live market data** and must never be presented as such. Reports
generated in fixture mode say so on every page. The three tokens are designed
to exercise the scoring engine: one healthy discovery (SOLPUP), one mixed
watch candidate (MOONCAT), and one concentrated, thin-liquidity failure case
(RUGLET).

`meta.json` carries the fixture set's pinned reference time
(`reference_now`). In fixture mode the Scout stamps fetches and reports with
that timestamp and scores pool age against it instead of the wall clock, so a
fixture run is reproducible byte-for-byte at any real-world time and always
matches the committed sample output in `docs/sample-output/`.
